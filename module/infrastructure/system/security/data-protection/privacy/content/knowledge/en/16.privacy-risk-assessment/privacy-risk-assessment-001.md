# Privacy risk là gì

> **Chương:** Đánh giá rủi ro privacy  
> **Phạm vi:** Hiểu rủi ro quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: mục đích, thu thập, sử dụng, chia sẻ, lưu giữ, xóa và thực hiện quyền của chủ thể. Từ đó biết nhận diện, phân tích, giảm thiểu và theo dõi rủi ro theo Privacy by Design, data minimization, transparency và phương pháp đánh giá tác động PIA/DPIA.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa **privacy risk** từ góc nhìn **người có dữ liệu bị xử lý**, không chỉ từ góc nhìn tổn thất của tổ chức.
2. Phân biệt privacy risk với **security threat, security risk, compliance risk, data breach, vulnerability, risk factor, adverse consequence** và **impact**.
3. Phát biểu một rủi ro cụ thể theo cấu trúc **hoạt động xử lý → nguyên nhân/tình huống → sự kiện bất lợi → hậu quả lên cá nhân**.
4. Phân tích rủi ro trên các chiều **mục đích, loại dữ liệu, khả năng liên kết, quy mô, thời gian, bên nhận, nhóm chủ thể và khả năng thực hiện quyền**.
5. Đánh giá **khả năng xảy ra và mức độ nghiêm trọng** theo một phương pháp minh bạch, giải thích được các bất định, phân biệt rủi ro ban đầu và rủi ro còn lại.
6. Chọn các biện pháp giảm rủi ro như **không thu thập, giới hạn mục đích, giới hạn quyền truy cập, rút ngắn thời hạn lưu, minh bạch, tách hệ thống và kiểm soát chia sẻ**.
7. Lập risk register, chỉ định chủ sở hữu, theo dõi bằng chứng kiểm soát và nhận biết trường hợp cần **Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** theo điều kiện áp dụng.
8. Liên hệ đánh giá rủi ro với API và dịch vụ Java/Spring Boot: data flow, DTO, logging, authorization, retention và kiểm thử kỹ thuật.

## 1. Privacy risk là gì?

**Privacy risk** là khả năng một hoạt động xử lý dữ liệu, một thiết kế hệ thống hoặc cách dữ liệu được sử dụng dẫn đến **hệ quả bất lợi đối với quyền, lợi ích hoặc đời sống của cá nhân**, xét cả khả năng xuất hiện tình huống đó và mức độ hậu quả khi xảy ra.

Định nghĩa này cần được áp dụng theo khung đánh giá đang dùng. Trong các bối cảnh pháp luật, phạm vi có thể được mô tả là rủi ro đối với **quyền và tự do của thể nhân**; trong nghiên cứu quản trị privacy, hậu quả còn được xem theo các dạng tổn hại thực tế đối với cá nhân hoặc cộng đồng.

**Ví dụ:** Ứng dụng cần mã khu vực để tìm điểm phục vụ gần nhất, nhưng lại bật GPS chính xác liên tục, giữ lịch sử nhiều năm và chia sẻ với SDK quảng cáo.

Ngay cả khi:

- Hệ thống có HTTPS và mã hóa dữ liệu khi lưu.
- Không có hacker nào xâm nhập.
- Không có sự cố làm rò rỉ database.

…người dùng vẫn có thể bị **theo dõi vị trí quá mức, suy ra nơi ở hoặc lịch sinh hoạt, liên kết hành vi giữa nhiều dịch vụ, giảm khả năng tự quyết về thông tin của mình**. Đây là những **privacy risks** có thể phát sinh từ hoạt động xử lý được tổ chức chủ động thiết kế, không cần chờ một cuộc tấn công mạng.

### 1.1. Câu hỏi quan trọng nhất

> “Nếu hoạt động xử lý này diễn ra như dự kiến, hoặc sai lệch một cách hợp lý có thể dự đoán, điều bất lợi nào có thể xảy ra cho *người có dữ liệu*, vì sao và nghiêm trọng đến mức nào?”

Nếu chỉ hỏi “Công ty có bị phạt không?” hay “Hệ thống có bị hack không?”, đánh giá sẽ bỏ sót nhiều rủi ro quyền riêng tư.

### 1.2. Không đồng nhất rủi ro với một vi phạm đã xảy ra

Một rủi ro có thể được ghi nhận **trước khi có sự kiện bất lợi**. Ví dụ, dự án mới có ý định công khai danh sách học sinh và tiến độ học theo mặc định. Chưa ai bị lộ dữ liệu cũng không làm rủi ro biến mất. Đánh giá sớm để **đổi thiết kế trước khi triển khai** chính là giá trị lớn của Privacy by Design.

Ngược lại, nếu dữ liệu đã bị lộ thực tế, đó là **sự kiện/sự cố đã xảy ra** và có thể cần ứng phó, khắc phục và đánh giá nghĩa vụ thông báo theo pháp luật áp dụng; không nên chỉ đưa vào danh sách rủi ro tương lai rồi bỏ qua xử lý sự cố.

## 2. Privacy risk khác security risk và compliance risk thế nào?

| Khái niệm | Điều chủ yếu cần bảo vệ/đánh giá | Ví dụ | Điểm cần nhớ |
| --- | --- | --- | --- |
| **Privacy risk** | Quyền, lợi ích, quyền tự quyết và tác động bất lợi đối với cá nhân | Theo dõi vị trí nhiều hơn cần thiết, dùng dữ liệu ngoài kỳ vọng, tạo hồ sơ phân biệt đối xử | Có thể tồn tại ngay cả khi hệ thống không bị tấn công |
| **Security threat** | Tác nhân/tình huống có thể gây mất bảo mật, toàn vẹn hoặc khả dụng | Kẻ tấn công dùng thông tin xác thực đánh cắp | Là nguồn nguy cơ, không phải toàn bộ hậu quả privacy |
| **Security risk** | Tác động và khả năng xảy ra sự kiện an ninh với tài sản/hệ thống/dữ liệu | Rò rỉ database do cấu hình bucket công khai | Có thể gây privacy harm, nhưng không phải mọi security risk đều là privacy risk |
| **Compliance risk** | Nguy cơ không đáp ứng luật, quy định, hợp đồng hoặc chính sách | Không đáp ứng nghĩa vụ thông báo hoặc hạn lưu | Tổ chức có thể bị xử phạt dù chưa đo được tổn hại cá nhân; privacy harm cũng có thể phát sinh ngoài điều luật mô tả tường minh |
| **Data breach** | Sự cố vi phạm an toàn dữ liệu trong phạm vi định nghĩa áp dụng | Dữ liệu khách bị truy cập trái phép | Có thể là sự hiện thực hóa một rủi ro; không phải điều kiện bắt buộc để privacy risk tồn tại |
| **Privacy impact** | Hệ quả, thay đổi hoặc ảnh hưởng tới cá nhân | Mất quyền kiểm soát hồ sơ; không được nhận dịch vụ vì dữ liệu sai | Một tác động có thể là thành phần để đánh giá mức độ nghiêm trọng |

**Ví dụ so sánh:** Tổ chức thu và công khai số điện thoại người tham gia sự kiện trên một trang mà ai cũng xem được.

- **Privacy risk:** người tham gia có thể bị liên hệ ngoài ý muốn, quấy rối hoặc liên kết danh tính.
- **Security risk:** crawler lấy dữ liệu hàng loạt hoặc một cấu hình công khai khiến quy mô tiếp cận rộng hơn dự định.
- **Compliance risk:** thông báo, mục đích hoặc căn cứ xử lý có thể không đáp ứng quy định áp dụng.
- **Risk treatment:** giảm trường công khai, mặc định riêng tư, phân quyền, thông báo/lựa chọn khi cần và kiểm soát tìm kiếm.

Các khía cạnh liên quan nhưng **không thể thay thế cho nhau**. Một checklist mã hóa và firewall chưa đủ để kết luận rủi ro privacy thấp.

## 3. Các thành phần của một phát biểu rủi ro

Một mô tả tốt không nên chỉ là “lộ PII”, “không tuân thủ GDPR” hoặc “rủi ro cao”. Hãy trả lời bốn lớp.

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Hoạt động xử lý (processing activity)** | Hệ thống đang làm gì với loại dữ liệu nào, trong bối cảnh nào? | Thu vị trí chính xác để hiển thị cửa hàng |
| **Nguồn hoặc yếu tố rủi ro (source/risk factor)** | Điều kiện nào làm rủi ro có thể xuất hiện? | SDK bên ngoài, thu liên tục, giữ lâu, quyền truy cập rộng |
| **Sự kiện/tình huống bất lợi (problematic event)** | Điều gì có thể xảy ra? | Lịch sử vị trí được liên kết giữa các dịch vụ |
| **Hậu quả đối với cá nhân (adverse consequence)** | Người dùng bị ảnh hưởng thế nào? | Bị theo dõi thói quen, suy ra nơi ở hoặc địa điểm nhạy cảm |

**Mẫu viết:**

> “Khi [hoạt động xử lý] sử dụng [loại dữ liệu] trong [bối cảnh], do [nguyên nhân hoặc thiết kế], [tình huống bất lợi] có thể xảy ra, khiến [nhóm chủ thể] chịu [hậu quả cụ thể].”

**Ví dụ đầy đủ:**

> “Khi ứng dụng di động thu vị trí chính xác liên tục để phục vụ tính năng tìm cửa hàng, do SDK phân tích nhận dữ liệu kèm định danh thiết bị và dữ liệu được giữ lâu, lịch sử di chuyển có thể bị liên kết với hồ sơ cá nhân, khiến người dùng bị suy ra nơi ở, lịch sinh hoạt hoặc địa điểm nhạy cảm và mất khả năng kiểm soát việc sử dụng dữ liệu.”

Phát biểu này hữu ích hơn “Risk: privacy / Severity: high” vì người đọc biết **điều gì cần thay đổi trong thiết kế**.

### 3.1. Phân biệt nguyên nhân, sự kiện và hậu quả

Một số câu thường bị trộn:

- “Bucket public” là **điều kiện kỹ thuật** có thể tạo rủi ro.
- “Người không được phép tải ảnh giấy tờ” là **sự kiện bất lợi**.
- “Nạn nhân bị giả mạo danh tính hoặc đe dọa” là **hậu quả**.
- “Không có IAM policy” là **lỗ hổng/điều kiện góp phần**.
- “Công ty bị phạt” là **hệ quả tuân thủ của tổ chức**, không thay cho phân tích tác động lên nạn nhân.

Một risk statement đầy đủ nên nối những thành phần này để người ra quyết định thấy quan hệ nhân quả.

## 4. Ai là người bị ảnh hưởng?

Risk assessment cần xác định **data subjects** và những người liên quan, thay vì chỉ gọi chung là “user”.

Có thể là:

- Khách hàng có tài khoản và khách chưa đăng nhập.
- Học sinh, phụ huynh, giáo viên hoặc người tham gia khảo sát.
- Nhân viên, ứng viên tuyển dụng và đối tác cá nhân.
- Người bệnh, người chăm sóc hoặc người có dữ liệu trong hồ sơ y tế.
- Người được nhắc tới trong dữ liệu của người khác, như danh bạ, ảnh nhóm hoặc ticket hỗ trợ.
- Người không trực tiếp sử dụng dịch vụ nhưng bị camera, cảm biến hoặc SDK thu dữ liệu.
- Người thuộc nhóm dễ bị tổn thương hoặc thiếu quyền lựa chọn thực tế trong một dịch vụ thiết yếu.

**Vì sao quan trọng?** Cùng một sự kiện có thể có hậu quả rất khác theo bối cảnh.

Ví dụ công khai lịch hẹn của một người đang dùng dịch vụ sức khỏe có thể gây tổn hại khác với công khai một số liệu tổng hợp không định danh. Với trẻ em, việc công khai trường học, lớp học hoặc tiến độ có thể có tác động lâu dài và tăng nguy cơ bị nhắm tới.

### 4.1. Không chỉ xem thiệt hại tài chính

Privacy harms có thể bao gồm:

| Nhóm tác động | Ví dụ |
| --- | --- |
| **Mất quyền tự quyết** | Cá nhân không biết hoặc không thể kiểm soát dữ liệu được sử dụng cho mục đích mới |
| **Giám sát/theo dõi** | Lịch sử vị trí hoặc tương tác cho phép tái tạo hoạt động đời sống |
| **Phân biệt đối xử, loại trừ** | Mô hình suy luận hồ sơ sai hoặc thiên lệch làm giảm cơ hội tiếp cận dịch vụ |
| **Danh tiếng và quan hệ xã hội** | Hồ sơ nhạy cảm được công khai dẫn tới kỳ thị hoặc xung đột |
| **Thiệt hại kinh tế** | Gian lận, giả mạo, định giá bất lợi dựa trên hồ sơ |
| **An toàn thể chất** | Lộ vị trí của người cần bảo vệ hoặc thông tin di chuyển nhạy cảm |
| **Tâm lý và phẩm giá** | Cảm giác bị quan sát, xấu hổ, lo lắng, mất niềm tin vào dịch vụ |
| **Cản trở thực hiện quyền** | Không thể xem, sửa hoặc xóa dữ liệu sai; không có đầu mối giải trình |
| **Tổn hại dài hạn** | Dữ liệu trẻ em hoặc thông tin sức khỏe bị lưu và dùng lại nhiều năm |
| **Ảnh hưởng tập thể** | Liên kết dữ liệu về một nhóm tạo nguy cơ kỳ thị hoặc nhắm mục tiêu |

Không cần đợi thiệt hại đã được tòa án xác nhận mới ghi nhận rủi ro. Tuy nhiên, khi đánh giá mức độ, cần nêu **cơ chế tác động thực tế hợp lý**, tránh giả định cực đoan không có căn cứ.

## 5. Vì sao một hoạt động có thể hợp pháp vẫn tạo privacy risk?

Một hoạt động xử lý có thể có cơ sở pháp lý được đánh giá nhưng vẫn cần các biện pháp giảm rủi ro.

**Ví dụ:** Tổ chức có căn cứ để gửi dữ liệu đơn hàng đến nhà vận chuyển được phân công. Dù vậy, nếu API gửi thêm lịch sử mua hàng, đánh giá gian lận và mọi địa chỉ cũ thì mức thu và chia sẻ có thể vượt nhu cầu giao hàng.

Tương tự:

- Có **đồng ý** không có nghĩa được thu mọi dữ liệu liên quan tới mọi mục đích tương lai.
- Có **hợp đồng** không có nghĩa mọi hoạt động phân tích, quảng cáo hoặc liên kết dữ liệu đều cần cho hợp đồng.
- Có **nhiệm vụ công** không đồng nghĩa mọi bộ phận được xem mọi hồ sơ.
- Có **cơ sở lưu giữ** không đồng nghĩa được giữ mọi trường và mọi bản sao vô thời hạn.
- Có **mã hóa** không có nghĩa hoạt động theo dõi quá mức sẽ trở nên ít xâm lấn.

**Privacy risk assessment** giúp nhận diện những tác động còn lại và đặt câu hỏi về tính cần thiết, tương xứng, giới hạn người nhận, độ chính xác và vòng đời, **ngoài** việc kiểm tra căn cứ xử lý.

## 6. Vòng đời dữ liệu và các điểm phát sinh rủi ro

Một sơ đồ chỉ vẽ database sẽ bỏ sót nhiều nguồn rủi ro. Hãy theo toàn bộ **data lifecycle**.

```mermaid
flowchart TD
    PURPOSE[Xác định mục đích và căn cứ] --> COLLECT[Thu thập / nhận từ nguồn khác]
    COLLECT --> TRANSFORM[Kiểm tra, liên kết, suy luận]
    TRANSFORM --> STORE[(Database / file / cache)]
    STORE --> USE[API / thuật toán / nhân viên xử lý]
    USE --> SHARE[Đối tác / SDK / các hệ thống khác]
    USE --> NOTICE[Minh bạch và cơ chế quyền]
    SHARE --> ARCHIVE[Archive / backup / log]
    STORE --> ARCHIVE
    ARCHIVE --> DISPOSE[Xóa / giảm dữ liệu / lưu đúng hạn]
    NOTICE --> DISPOSE
    PURPOSE -.-> REVIEW[Risk assessment / PIA-DPIA]
    COLLECT -.-> REVIEW
    USE -.-> REVIEW
    SHARE -.-> REVIEW
    DISPOSE -.-> REVIEW
```

### 6.1. Rủi ro từ xác định mục đích

- Mục đích quá mơ hồ như “phục vụ mọi nhu cầu kinh doanh”.
- Một dự án bắt đầu với mục đích giao hàng nhưng dự định sử dụng lại dữ liệu để xếp hạng rủi ro người mua mà chưa đánh giá.
- Không có owner chịu trách nhiệm quyết định loại dữ liệu cần.

### 6.2. Rủi ro từ thu thập

- Form bắt buộc lấy giấy tờ định danh khi chỉ cần email.
- GPS chính xác được thu khi mã khu vực đã đủ cho chức năng.
- SDK thu dữ liệu ngay khi mở app trước khi điều kiện xử lý được đáp ứng.
- Dữ liệu về người không dùng ứng dụng bị thu từ danh bạ hoặc ảnh.

### 6.3. Rủi ro từ kết hợp và suy luận

- Kết hợp lịch sử mua với vị trí để suy ra thói quen nhạy cảm.
- Điểm đánh giá tự động có sai lệch hoặc thiếu khả năng giải thích.
- Dữ liệu được cho là “ẩn danh” có thể nhận diện lại qua nguồn công khai.
- Một mã định danh giả danh vẫn cho phép theo dõi lâu dài.

### 6.4. Rủi ro từ lưu trữ và quyền truy cập

- Nhân viên thấy hồ sơ ngoài nhiệm vụ.
- DB, file hoặc bucket bị cấu hình công khai.
- Log/APM lưu nguyên request body, tài liệu hoặc token.
- Tệp nháp, cache, queue và archive không có lịch hủy.

### 6.5. Rủi ro từ chia sẻ và sử dụng tiếp

- Đối tác nhận nhiều trường hơn cần.
- Bên nhận dùng dữ liệu cho mục đích độc lập chưa được đánh giá.
- Nhà thầu phụ hoặc truy cập xuyên biên giới chưa được kiểm kê.
- SDK tải ngay trên client và gửi thông tin tới nhiều bên không rõ.

### 6.6. Rủi ro từ thiếu minh bạch và khó thực hiện quyền

- Người dùng không biết ai nhận dữ liệu, lưu bao lâu hoặc liên hệ ai.
- Việc rút đồng ý chỉ đổi giao diện nhưng worker vẫn gửi bản tin.
- Yêu cầu xóa được đánh dấu hoàn thành khi bên nhận chưa xử lý.
- Thông tin sai không thể sửa trong hệ thống quyết định tự động.

### 6.7. Rủi ro cuối vòng đời

- Dữ liệu hết mục đích vẫn tồn tại trong archive.
- Legal hold bị áp dụng quá rộng và không có ngày rà soát.
- Restore backup làm sống lại dữ liệu đã được xóa hợp lệ.
- Hợp đồng nhà cung cấp kết thúc nhưng bản sao không được trả hoặc xóa đúng phạm vi.

Privacy risk có thể **được tạo ra bởi quyết định thiết kế bình thường**, không chỉ từ sự cố bất thường.

## 7. Những yếu tố làm tăng hoặc giảm rủi ro

Tác động privacy không thể được suy ra chỉ bằng kích thước database. Một tập nhỏ dữ liệu sức khỏe được công khai có thể gây hậu quả nghiêm trọng; một số liệu tổng hợp có thể ít rủi ro hơn, tùy khả năng tái nhận diện.

| Yếu tố | Câu hỏi đánh giá | Tác động có thể có |
| --- | --- | --- |
| **Mức nhạy cảm và ngữ cảnh** | Dữ liệu tiết lộ sức khỏe, vị trí, trẻ em hoặc quan hệ riêng tư? | Có thể tăng mức hậu quả |
| **Độ chính xác/chi tiết** | GPS liên tục hay chỉ thành phố? Ngày sinh đầy đủ hay nhóm tuổi? | Chi tiết cao có thể tăng khả năng suy luận |
| **Khả năng liên kết** | Có ID bền vững để ghép nhiều nguồn? | Tăng theo dõi, tái nhận diện, profiling |
| **Quy mô** | Bao nhiêu người, bản ghi, hệ thống và địa bàn? | Tăng phạm vi tác động; không thay thế mức nghiêm trọng với từng người |
| **Thời gian** | Dữ liệu giữ bao lâu; ai có thể dùng trong tương lai? | Retention dài tạo nhiều cơ hội sử dụng sai |
| **Người nhận và onward transfer** | Bên nào nhận, ai được dùng tiếp, có thầu phụ? | Khó kiểm soát và tăng khả năng phát tán |
| **Khả năng người dùng lựa chọn** | Có thể từ chối chức năng tùy chọn mà vẫn dùng dịch vụ chính? | Thiếu tự chủ, nguy cơ ép buộc |
| **Khả năng sửa sai** | Dữ liệu có thể sửa/xóa/đính chính và ngăn dùng lại không? | Khó khắc phục tăng hậu quả dài hạn |
| **Tự động hóa** | Thuật toán có ảnh hưởng đáng kể tới quyết định? | Sai dữ liệu hoặc thiên lệch có thể tăng hậu quả |
| **Tính minh bạch** | Người dùng có hiểu và biết cách thực hiện quyền? | Giảm khả năng phát hiện/khắc phục sai |
| **Biện pháp kỹ thuật** | Authz, field restriction, encryption, monitoring, retention có hiệu quả? | Có thể giảm khả năng hoặc mức tác động |
| **Bối cảnh quyền lực** | Người dùng có thật sự có lựa chọn hoặc phụ thuộc dịch vụ thiết yếu? | Có thể làm tác động mất quyền tự quyết lớn hơn |

Không dùng bảng như phép cộng máy móc. **Sự tương tác giữa các yếu tố** rất quan trọng: GPS chính xác + ID quảng cáo bền vững + thời hạn dài có thể tạo nguy cơ suy luận cao hơn từng yếu tố riêng lẻ.

## 8. Tách threat, vulnerability, problematic event và harm

Đây là một cách tư duy phù hợp để kết nối đánh giá kỹ thuật với quyền riêng tư, không phải định dạng pháp lý bắt buộc.

```mermaid
flowchart LR
    ACT[Hoạt động xử lý] --> EXP[Điều kiện / cách thiết kế]
    EXP --> EVENT[Problematic event]
    EVENT --> HARM[Tác động bất lợi lên cá nhân]
    CONTROL[Biện pháp giảm rủi ro] -.-> EXP
    CONTROL -.-> EVENT
    CONTROL -.-> HARM
    HARM --> RISK[Đánh giá khả năng và mức nghiêm trọng]
```

**Ví dụ 1 — rò rỉ do lỗi an ninh**

- Hoạt động: lưu hồ sơ định danh.
- Điều kiện: cấu hình bucket sai và thiếu kiểm soát tải.
- Sự kiện: người ngoài tải bản scan giấy tờ.
- Hậu quả: gian lận danh tính, quấy rối, mất an toàn.
- Kiểm soát: private storage, IAM tối thiểu, chống public access, mã hóa, audit và hạn lưu.

**Ví dụ 2 — xử lý đúng theo code nhưng xâm lấn quá mức**

- Hoạt động: hiển thị tiến độ học tập của học sinh.
- Điều kiện: toàn bộ tiến độ được công khai mặc định.
- Sự kiện: bạn học hoặc người lạ truy cập và so sánh dữ liệu cá nhân.
- Hậu quả: kỳ thị, gây áp lực, mất quyền kiểm soát thông tin.
- Kiểm soát: mặc định private, chia sẻ có phạm vi, chỉ xem người liên quan, thông báo và quyền thay đổi.

**Ví dụ 3 — quyết định dựa trên dữ liệu sai**

- Hoạt động: chấm điểm tự động để xác định mức hỗ trợ một dịch vụ.
- Điều kiện: dữ liệu lịch sử thiên lệch, khó sửa và không có xem xét con người phù hợp.
- Sự kiện: kết quả đánh giá sai ảnh hưởng quyết định.
- Hậu quả: bị loại trừ, khó thực hiện quyền hoặc chịu bất lợi không tương xứng.
- Kiểm soát: đánh giá tính cần của dữ liệu, chất lượng, công bằng, giải thích, cơ chế phản hồi và kiểm tra của người có trách nhiệm.

Các biện pháp **security** thường tập trung ngăn truy cập trái phép; các biện pháp **privacy** còn phải giảm tác động của việc xử lý dự kiến, dùng quá mức hoặc đưa ra quyết định thiếu công bằng.

## 9. Ví dụ xuyên suốt: nền tảng học tập có phân tích hành vi

Giả sử một nền tảng học tập lưu:

- Tài khoản học viên, thông tin liên hệ và khóa học.
- Bài đã hoàn thành, điểm kiểm tra và lịch sử tương tác.
- Log bảo mật, dữ liệu truy cập web/app.
- Công cụ phân tích bên thứ ba và chức năng đề xuất nội dung.
- Một bảng xếp hạng tiến độ mà Product đề xuất công khai.

**Mục đích gốc:** cung cấp nội dung học, lưu tiến độ và giúp người học tiếp tục. **Các mục đích mới:** thống kê sản phẩm, quảng cáo khóa học, xếp hạng công khai và mô hình dự đoán học viên có nguy cơ bỏ học.

### 9.1. Bản đồ data flow

```mermaid
flowchart TD
    STUDENT[Học viên] --> FRONT[Web / Mobile]
    FRONT --> API[Learning API]
    API --> DB[(Profile & Progress DB)]
    API --> LOG[(Log / APM)]
    DB --> RANK[Leaderboard tùy chọn]
    DB --> MODEL[Recommendation / prediction]
    FRONT --> SDK[Analytics SDK bên ngoài]
    DB --> BACKUP[(Backup / archive)]
    DB --> DSAR[Quyền truy cập / sửa / xóa]
    DB --> EXPORT[Export tới bên nhận đã duyệt]
    REG[Data inventory + risk register] -.-> API
    REG -.-> MODEL
    REG -.-> SDK
    REG -.-> RANK
    REG -.-> BACKUP
```

Rủi ro **không chỉ nằm tại `DB`**. Frontend có thể gửi dữ liệu trước khi backend biết; `MODEL` có thể tạo dữ liệu suy luận mới; `RANK` có thể công khai dữ liệu; `BACKUP` có thể giữ bản ghi quá lâu.

### 9.2. Ma trận nhận diện

| Hoạt động | Tình huống bất lợi | Tác động lên học viên | Biện pháp ban đầu |
| --- | --- | --- | --- |
| Lưu tiến độ | Nhân viên ngoài nhiệm vụ xem lịch sử | Mất quyền kiểm soát, lộ thông tin cá nhân | Role + object authorization, log hạn chế |
| Công khai leaderboard mặc định | Kết quả học bị người khác xem hoặc so sánh | Kỳ thị, áp lực, ảnh hưởng danh tiếng | Mặc định private; chỉ mở theo điều kiện phù hợp |
| SDK phân tích gửi ID và URL | Nhà cung cấp liên kết nhiều phiên học | Theo dõi ngoài kỳ vọng | Data minimization, SDK gate, xem mục đích/căn cứ |
| Mô hình dự đoán bỏ học | Kết luận thiếu chính xác ảnh hưởng cơ hội | Định kiến hoặc tiếp cận hỗ trợ không công bằng | Kiểm tra dữ liệu, tính giải thích, giám sát và quyền sửa |
| Backup giữ mọi dữ liệu vô hạn | Bản sao tiếp tục tồn tại khi hết mục đích | Tăng thời gian phơi nhiễm, khó thực hiện quyền | Lịch lưu, xóa, kiểm tra sau restore |
| Export báo cáo cho đối tác | Gửi tên/email khi chỉ cần số lượng | Người học bị liên hệ không mong muốn | Tổng hợp và data contract theo consumer |
| Từ chối yêu cầu xóa không lý do | Chủ thể không kiểm soát dữ liệu không còn cần | Kéo dài tác động, khó thực hiện quyền | DSAR workflow và xét ngoại lệ từng tập |

### 9.3. Viết risk statement cho leaderboard

> “Khi tiến độ học và thứ hạng được mở công khai ngay sau khi tài khoản được tạo, người khác có thể tra cứu kết quả và so sánh học viên ngoài kỳ vọng, dẫn đến áp lực tâm lý, kỳ thị hoặc tổn hại danh tiếng, đặc biệt với học viên nhỏ tuổi.”

**Từ risk statement đến control:**

- Không tự tạo public profile khi đăng ký.
- Giới hạn trường nếu có bảng xếp hạng: cân nhắc tên hiển thị không nhận diện, thứ hạng theo nhóm hoặc kết quả tổng hợp.
- Đánh giá mục đích, cơ sở và lựa chọn theo luật áp dụng; không chỉ dùng toggle mở mà bỏ qua điều kiện khác.
- Có phân quyền người xem và cơ chế thu hồi/ẩn.
- Kiểm thử tài khoản mới, người lạ, tìm kiếm và cache.
- Rà soát rủi ro cho học viên nhỏ tuổi và khả năng suy luận danh tính dù dùng nickname.

## 10. Xác định rủi ro ban đầu (inherent) và rủi ro còn lại (residual)

**Rủi ro ban đầu/inherent risk** là mức đánh giá trước khi tính đến hiệu quả của các kiểm soát được đề xuất hoặc đang áp dụng theo phương pháp của tổ chức. **Rủi ro còn lại/residual risk** là mức sau khi xem xét biện pháp đã **được triển khai và có bằng chứng hiệu quả**.

Phải nêu rõ phạm vi giả định. Chẳng hạn có tổ chức định nghĩa inherent là “khi bỏ qua kiểm soát hiện hữu”, tổ chức khác xét mức hiện trạng trước biện pháp bổ sung. Nếu không ghi phương pháp, hai điểm số sẽ không thể so sánh.

### 10.1. Ví dụ thay đổi thiết kế làm giảm rủi ro

**Ban đầu:**

- Thu GPS chính xác mỗi phút.
- Lưu lịch sử 24 tháng theo đề xuất kinh doanh.
- Dùng ID cố định, chia sẻ cho nhiều SDK.
- Người dùng không biết cách tắt.

**Thiết kế sau:**

- Chỉ thu vị trí gần đúng khi người dùng chọn tìm điểm dịch vụ.
- Không lưu lịch sử di chuyển nếu mục đích chỉ cần kết quả tại thời điểm truy vấn.
- Hạn chế hoặc bỏ SDK không cần.
- Thông báo đúng ngữ cảnh và kiểm soát quyền truy cập.
- Đo kết quả bằng số lượng tổng hợp khi phù hợp.

Biện pháp đầu tiên — **không thu và không giữ dữ liệu không cần** — thường giảm phạm vi gây hại mạnh hơn việc chỉ mã hóa tập dữ liệu quá lớn. Mã hóa vẫn quan trọng nhưng không làm việc giám sát hợp lệ về mặt kỹ thuật trở nên ít xâm lấn nếu hệ thống tiếp tục lưu theo dõi chi tiết.

### 10.2. Phải kiểm tra biện pháp đã hoạt động

Một control được đánh dấu `PLANNED` không thể mặc nhiên làm giảm residual risk. Cần bằng chứng:

- API thực sự không trả trường dư.
- SDK không gửi trước khi đủ điều kiện.
- Người lạ không xem được tiến độ học.
- Data retention job đã chạy và xử lý lỗi.
- Dữ liệu đã xóa không trở lại sau backup restore.
- Vendor nhận đúng field và có giới hạn sử dụng tiếp.

Nếu chưa có kiểm thử hoặc vẫn còn lỗ hổng, ghi rõ bất định thay vì giả định rủi ro đã giảm.

## 11. Đánh giá khả năng và mức nghiêm trọng

Nhiều tổ chức dùng thang định tính `Thấp / Trung bình / Cao / Rất cao` hoặc thang số 1–5. **Không có một bảng điểm duy nhất tự động chứng minh đáp ứng pháp luật.**

### 11.1. Khả năng xảy ra (likelihood)

Đây có thể là khả năng một **tình huống bất lợi** sẽ xảy ra trong phạm vi và thời gian được đánh giá. Nó có thể chịu ảnh hưởng bởi:

- Luồng xử lý có chạy mặc định và liên tục không?
- Dữ liệu có dễ liên kết/công khai và nhiều người nhận không?
- Có kiểm soát thực tế ngăn sự kiện không?
- Có lịch sử sự cố hoặc kết quả kiểm thử nào liên quan?
- Người dùng có thể phát hiện và ngăn hoặc sửa sai không?
- Dữ liệu giữ bao lâu và quy mô triển khai thế nào?

**Không dùng công thức “ít hacker quan tâm nên privacy risk thấp”** cho tình huống mà chính sản phẩm chủ động công khai dữ liệu.

### 11.2. Mức nghiêm trọng (severity/impact)

Mức nghiêm trọng cần xem xét **hậu quả đối với chủ thể**, không chỉ chi phí vận hành:

- Loại tổn hại và khả năng phục hồi.
- Mức nhạy cảm của thông tin và bối cảnh.
- Mức độ kéo dài hoặc khó đảo ngược.
- Tác động lên quyền lợi thiết yếu, cơ hội, danh tiếng và an toàn.
- Đặc điểm nhóm dễ bị tổn thương.
- Quy mô cá nhân bị ảnh hưởng và mức độ với từng cá nhân.

Một dữ liệu không nhạy cảm khi đứng riêng có thể trở nên nhạy cảm khi kết hợp nhiều nguồn. Vì vậy **loại dữ liệu trên schema không phải biến duy nhất** quyết định impact.

### 11.3. Thang định tính minh họa

| Điểm | Likelihood (minh họa) | Severity đối với cá nhân (minh họa) |
| --- | --- | --- |
| **1** | Hiếm trong điều kiện và thời gian đánh giá, có kiểm soát mạnh được chứng minh | Hạn chế, dễ khắc phục, ít ảnh hưởng lâu dài |
| **2** | Khả năng thấp nhưng hợp lý có thể xảy ra | Bất tiện hoặc mất kiểm soát ở phạm vi hẹp, có thể sửa |
| **3** | Có khả năng xảy ra trong một số điều kiện thực tế | Ảnh hưởng đáng kể đến cá nhân/nhóm, cần nỗ lực khắc phục |
| **4** | Dễ xảy ra do thiết kế hoặc phạm vi xử lý rộng | Tác động nghiêm trọng, kéo dài hoặc ảnh hưởng quyền lợi quan trọng |
| **5** | Rất dễ xảy ra/đã được quan sát lặp lại trong bối cảnh tương ứng | Tác động đặc biệt nghiêm trọng hoặc khó đảo ngược |

Đây là **thang tham khảo để học cách lập luận**, không phải chuẩn luật, xác suất thống kê hay thang được mọi tổ chức sử dụng. Từ ngữ “hiếm” hoặc “nghiêm trọng” phải được **định nghĩa trong risk methodology** và hiệu chỉnh cho lĩnh vực, nhóm chủ thể, thời gian và bối cảnh.

### 11.4. Ma trận điểm số minh họa

Một phép tính phổ biến để thảo luận là:

```text
Illustrative score = Likelihood (1..5) × Severity (1..5)
```

Ví dụ risk của leaderboard công khai mặc định có thể được **giả định để luyện tập**:

- Likelihood = 4, vì người lạ có thể xem khi không có quyền hạn chế.
- Severity = 3, do tác động tới quyền riêng tư và danh tiếng của nhóm học viên trong kịch bản giả định.
- Điểm minh họa = `4 × 3 = 12`.

Sau khi đổi thành mặc định private, kiểm thử quyền và giới hạn tìm kiếm:

- Likelihood có thể tạm đánh giá = 1.
- Severity vẫn = 3 nếu một lần lộ vẫn có tác động tương tự.
- Điểm minh họa = `1 × 3 = 3`.

**Cảnh báo về phép nhân điểm:** `4 × 3 = 12` **không có nghĩa 12% hoặc xác suất toán học**; thang 1–5 thường là thang thứ bậc (ordinal), phép nhân chỉ là cách ưu tiên nội bộ đã được định nghĩa. Nó không tự xác định ngưỡng DPIA, quyền xử lý, mức phạt hoặc mức chấp nhận rủi ro. Điểm thấp cũng không cho phép bỏ qua nghĩa vụ pháp lý hoặc một hậu quả rất nghiêm trọng có khả năng thấp.

### 11.5. Không trộn likelihood của sự kiện với hậu quả

Nếu event xảy ra gần như chắc chắn nhưng hậu quả thường nhẹ, cách ưu tiên có thể khác với sự kiện hiếm nhưng hậu quả đặc biệt nghiêm trọng. Đừng rút ra quyết định chỉ từ một tích số. **Ghi nhận riêng likelihood, severity, bất định, tình huống tác động lớn nhất hợp lý và mức rủi ro còn lại.**

## 12. Không có dữ liệu để tính xác suất thì đánh giá thế nào?

Trong privacy risk assessment, thường không có số liệu lịch sử về tác hại tinh thần, mất quyền tự quyết hay nguy cơ liên kết thông tin. Không nên bịa một xác suất `0,012%` để báo cáo có vẻ chính xác.

Các nguồn bằng chứng hữu ích:

- Sơ đồ data flow và kết quả kiểm tra network thực tế.
- API schema, danh sách field trong response, quyền truy cập và số bên nhận.
- Loại data subject, mức nhạy cảm và kịch bản đời sống hợp lý.
- Kết quả thử nghiệm user journey, khả năng hiểu notice và thực hiện quyền.
- Kết quả privacy/security review, pen test hoặc kiểm thử authorization khi phù hợp.
- Hợp đồng và giới hạn xử lý với nhà cung cấp.
- Lịch sử sự cố, lỗi dữ liệu, khiếu nại và kết quả DSAR.
- Thời hạn lưu, chính sách archive/backup và kết quả kiểm tra disposition.
- Giả định có ghi nguồn và **mức độ tin cậy** của người đánh giá.

Có thể dùng nhận định **định tính kèm lý do rõ ràng**; điều quan trọng là phương pháp nhất quán và người có thẩm quyền hiểu được bất định.

### 12.1. Ví dụ báo cáo không tạo ảo giác chính xác

**Không tốt:**

> “Privacy risk = 0,03421; tác động gần như bằng 0 vì không có sự cố trong tháng này.”

**Tốt hơn:**

> “Likelihood hiện đánh giá mức trung bình vì SDK gửi ID bền vững ở mỗi lần mở ứng dụng; chưa có bằng chứng về giới hạn sử dụng tiếp của nhà cung cấp. Severity có thể cao vì dữ liệu cho phép liên kết lịch sử tương tác lâu dài. Mức tin cậy đánh giá thấp–trung bình do chưa kiểm tra mạng trong phiên bản mobile. Cần chặn SDK tới khi hoàn tất review, kiểm thử network và đánh giá lại.”

Đánh giá đúng cần chỉ ra **những điều chưa biết ảnh hưởng quyết định**, không chỉ chọn số.

## 13. PIA, DPIA và privacy risk assessment có gì khác?

Các thuật ngữ liên quan nhưng không hoàn toàn đồng nhất.

| Thuật ngữ | Cách hiểu thực hành | Lưu ý |
| --- | --- | --- |
| **Privacy risk assessment** | Hoạt động xác định và phân tích rủi ro quyền riêng tư của một mục đích, tính năng, hệ thống hoặc thay đổi | Có thể là một phần của quản lý rủi ro thường kỳ |
| **Privacy Impact Assessment (PIA)** | Quá trình có cấu trúc nhằm xem xét tác động quyền riêng tư và biện pháp giảm thiểu của hoạt động xử lý | Định nghĩa, mẫu và nghĩa vụ có thể tùy tổ chức/pháp luật |
| **Data Protection Impact Assessment (DPIA)** | Loại đánh giá tác động theo quy định pháp luật bảo vệ dữ liệu trong những điều kiện tương ứng | Ở GDPR, DPIA gắn với dự kiến xử lý có khả năng gây rủi ro cao theo Điều 35; khuôn khổ khác có điều kiện riêng |
| **Security risk assessment** | Xem xét nguy cơ đối với tài sản, hệ thống, tính bảo mật, toàn vẹn, khả dụng | Là đầu vào quan trọng, nhưng không bao phủ mọi tác động privacy |
| **Vendor risk assessment** | Xem rủi ro của nhà cung cấp, hợp đồng, khả năng kiểm soát và xử lý tiếp | Cần nối về quyền và tác động của người có dữ liệu |

Một dự án có thể thực hiện privacy risk screening trước, rồi quyết định cần PIA/DPIA đầy đủ theo **ngưỡng và yêu cầu áp dụng**. Không khẳng định mọi form đều bắt buộc DPIA, cũng không coi kết quả “không cần DPIA” là giấy phép bỏ qua quản trị rủi ro.

### 13.1. Các dấu hiệu thường cần rà soát kỹ

- Thu hoặc liên kết dữ liệu nhạy cảm ở quy mô lớn.
- Theo dõi hành vi, vị trí hoặc giám sát có tính hệ thống.
- Chấm điểm/profiling hoặc quyết định tự động ảnh hưởng đáng kể đến cá nhân.
- Dữ liệu trẻ em hoặc nhóm dễ bị tổn thương trong bối cảnh nhiều rủi ro.
- Chuyển hoặc chia sẻ dữ liệu sang bên nhận mới với mục đích độc lập.
- Kết hợp nhiều bộ dữ liệu để suy luận thông tin không được cung cấp trực tiếp.
- Mở công khai dữ liệu hoặc cho phép tra cứu hàng loạt.
- Dự án khiến chủ thể khó thực hiện quyền, khó rút lựa chọn hoặc không có lựa chọn thực tế.
- Mở rộng thời gian lưu, địa bàn xử lý hoặc nhóm người có quyền truy cập.

Danh sách là **trigger để xem xét**, không phải kết luận pháp lý tự động. Khi thực tế đáp ứng điều kiện phải đánh giá theo luật, cần thực hiện đầy đủ trước khi bắt đầu xử lý ở thời điểm quy định yêu cầu.

### 13.2. Phạm vi thời gian và pháp luật áp dụng

Nghĩa vụ đánh giá và biểu mẫu có thể khác theo quốc gia, ngành, vai trò của tổ chức và luật đang có hiệu lực. Ví dụ tham khảo GDPR Điều 35 chỉ giúp giải thích cách luật dùng khái niệm **rủi ro cao đối với quyền và tự do của cá nhân**; **không áp dụng máy móc vào Việt Nam** hoặc khẳng định một ngưỡng điểm số học tập tương đương tiêu chí luật.

Khi có nghi vấn, đánh giá cùng Legal/Privacy/DPO hoặc đầu mối tương ứng. Bài học nhằm dạy **phương pháp nhận diện và xử lý rủi ro**, không đưa ra kết luận pháp lý cho một tổ chức cụ thể.

## 14. Quy trình đánh giá privacy risk theo từng bước

### Bước 1 — Xác định hoạt động và quyết định cần đưa ra

Không đánh giá mơ hồ “rủi ro của hệ thống CRM”. Hãy xác định:

- Tính năng hoặc thay đổi: ví dụ thêm leaderboard hay analytics SDK.
- Mục đích và căn cứ xử lý đã được đánh giá hoặc còn chờ xác minh.
- Loại dữ liệu: thu, tạo, suy luận, lưu và chia sẻ.
- Đối tượng dữ liệu: học viên, khách hàng, người ngoài dịch vụ.
- Phạm vi thời gian, địa bàn, quy mô, dữ liệu lịch sử.
- Điểm cần quyết định: **bật/tạm dừng/thiết kế lại/giới hạn thử nghiệm**.

### Bước 2 — Vẽ data flow và kiểm kê bản sao

Bao gồm:

- Điểm thu trực tiếp và dữ liệu nhận từ bên khác.
- Frontend SDK, backend API, database, object storage và search.
- Log/APM, cache, message queue, analytics, export, archive và backup.
- Nhân viên, đối tác, nhà thầu phụ và đường truy cập từ xa.
- Quá trình sử dụng tiếp cho mục đích mới, tự động hóa và suy luận.
- Con đường thực hiện quyền truy cập, sửa, xóa, phản đối/rút đồng ý khi áp dụng.

**Nếu không biết dữ liệu đang đi đâu, không thể đánh giá đầy đủ rủi ro privacy.** Đó là một phát hiện cần ghi trong risk register, không nên đoán là “chỉ ở DB chính”.

### Bước 3 — Xác định những tình huống bất lợi

Có thể brainstorm theo câu hỏi:

- Thu thập có vượt nhu cầu chức năng không?
- Người dùng có biết và có lựa chọn thực tế trong hoạt động tùy chọn?
- Ai có thể xem hoặc suy ra thông tin mà chủ thể không kỳ vọng?
- Có thể liên kết với nguồn khác để nhận diện hoặc tạo hồ sơ?
- Có dữ liệu sai, thiên lệch hoặc thiếu cơ chế sửa dẫn tới quyết định bất lợi?
- Dữ liệu có thể tồn tại lâu hơn và được dùng tiếp ngoài mục đích không?
- Bên nhận có thể giữ hoặc chia sẻ tiếp theo cách nào?
- Nếu chủ thể rút đồng ý, yêu cầu xóa hoặc đóng tài khoản, những hệ thống nào còn xử lý?

### Bước 4 — Phân tích hậu quả đối với nhóm người cụ thể

Với mỗi sự kiện, xác định:

- Ai bị ảnh hưởng?
- Cần dữ liệu hoặc năng lực gì để tác hại xảy ra?
- Hậu quả thực tế/hợp lý, mức kéo dài và khó khắc phục?
- Nhóm dễ bị tổn thương có chịu ảnh hưởng lớn hơn không?
- Có nguy cơ cộng gộp khi dữ liệu từ nhiều nơi được liên kết?
- Có ngoại lệ hoặc điều kiện pháp lý độc lập cần được xác minh?

Tránh “impact = công ty mất uy tín” nếu mục tiêu là đánh giá quyền riêng tư của chủ thể. Có thể ghi thêm tác động tổ chức **ở mục riêng** để hỗ trợ quyết định quản trị.

### Bước 5 — Ước lượng và ưu tiên rủi ro

Chọn phương pháp định tính hoặc thang điểm được quy định trong dự án, ghi:

- Likelihood, severity và cơ sở đánh giá.
- Hạn chế dữ liệu/bất định.
- Inherent risk theo định nghĩa nội bộ.
- Các kiểm soát hiện hữu và bằng chứng kiểm tra.
- Residual risk sau biện pháp được thực hiện.
- Mức rủi ro cần quyết định và phạm vi phê duyệt.

Đừng suy rằng điểm số thấp nghĩa là xử lý hợp pháp hoặc được miễn các nghĩa vụ bắt buộc.

### Bước 6 — Xử lý rủi ro bằng thay đổi thiết kế

Ưu tiên theo hướng:

1. **Tránh (avoid):** bỏ mục đích, trường hoặc tính năng không cần.
2. **Giảm tại nguồn (minimize):** bớt trường, độ chính xác, tần suất và thời gian thu.
3. **Giới hạn sử dụng/chia sẻ:** DTO, data contract, purpose gate, recipient allowlist.
4. **Bảo vệ truy cập:** phân quyền, mã hóa phù hợp, giám sát và hạn chế log.
5. **Bảo đảm quyền và minh bạch:** notice, preference, consent nếu áp dụng, DSAR.
6. **Quản lý vòng đời:** retention, xóa, archive, backup và nhà cung cấp.
7. **Kiểm tra hiệu lực:** test tích hợp, network, authz, hành vi người dùng, restore.

**“Transfer risk” sang nhà cung cấp không xóa quyền và tác động của chủ thể.** Hợp đồng có thể phân chia trách nhiệm, nhưng vẫn phải bảo đảm hoạt động xử lý và các biện pháp thực tế phù hợp.

### Bước 7 — Phê duyệt và theo dõi rủi ro còn lại

Rủi ro còn lại có thể cần:

- Thay đổi phạm vi pilot.
- Giới hạn loại người dùng hoặc tắt với nhóm dễ bị tổn thương.
- Tạm dừng phát hành để thực hiện đánh giá bổ sung.
- Biện pháp kiểm soát và ngày hoàn thành có owner.
- Chấp nhận rủi ro theo phân quyền, **nhưng không chấp nhận thay cho việc đáp ứng luật**.
- Rà soát sau thay đổi mục đích, data flow, vendor, retention hoặc công nghệ.

**Risk acceptance không phải “miễn trách nhiệm pháp lý”.** Nếu xử lý không đáp ứng điều kiện bắt buộc, phải khắc phục/dừng trong phạm vi tương ứng thay vì chỉ ký chấp nhận một điểm số.

## 15. Risk register: biến đánh giá thành công việc có thể theo dõi

Một risk register nên cho thấy **điều gì có thể gây hại, cho ai, vì sao, kiểm soát nào, ai chịu trách nhiệm và trạng thái hiện hành**.

| Trường | Ý nghĩa |
| --- | --- |
| `risk_id` | Mã ổn định để theo dõi qua các lần review |
| `processing_activity_id` | Hoạt động xử lý gắn với rủi ro |
| `data_subject_groups` | Nhóm chủ thể có thể bị ảnh hưởng |
| `data_categories` | Loại dữ liệu, gồm dữ liệu suy luận/liên kết khi liên quan |
| `risk_scenario` | Câu mô tả điều kiện → sự kiện → hậu quả |
| `risk_source` | Thiết kế, vendor, công nghệ, dữ liệu, con người, điều kiện vận hành |
| `likelihood`/`severity` | Đánh giá và cơ sở, không chỉ số |
| `inherent_risk` | Mức theo cách định nghĩa được công bố |
| `existing_controls` | Biện pháp đã có và bằng chứng hoạt động |
| `treatment_plan` | Hành động giảm rủi ro, ai làm, mốc hoàn thành |
| `residual_risk` | Mức còn lại sau khi kiểm chứng các biện pháp |
| `risk_owner` | Người chịu trách nhiệm về quyết định và theo dõi |
| `legal_privacy_review` | Kết luận/điều kiện pháp lý và tham chiếu cần thiết |
| `review_trigger` | Khi nào phải đánh giá lại |
| `decision_status` | DRAFT / IN_REVIEW / MITIGATING / VERIFIED / SUSPENDED… |
| `evidence_refs` | Link tới kiểm thử, data flow và policy đã được xác nhận |

### 15.1. YAML minh họa một rủi ro chưa được duyệt

```yaml
risk_id: PR-LEARN-001
processing_activity_id: public-learning-leaderboard
data_subject_groups:
  - learners
  - potentially-minor-learners
data_categories:
  - learning_progress
  - leaderboard_display_name
risk_scenario: >-
  Nếu bảng xếp hạng công khai kết quả theo mặc định,
  người không có nhiệm vụ có thể so sánh hoặc liên kết
  học viên, dẫn đến kỳ thị, áp lực hoặc mất kiểm soát dữ liệu.
risk_source: default-public-visibility
assessment_scope: initial-feature-design
likelihood:
  value: 4
  rationale: public endpoint planned for all new accounts
severity:
  value: 3
  rationale: significant potential social impact in example scenario
inherent_score_example: 12
existing_controls: []
treatment:
  - private-by-default
  - role-and-object-authorization
  - limit-displayed-fields
  - review-choice-and-notice
control_evidence: pending-integration-tests
residual_risk: NOT_YET_VALIDATED
risk_owner: learning-product-owner
legal_privacy_review: required
approval_status: DRAFT
review_triggers:
  - public-profile-feature-change
  - new-recipient
  - handling-minors
```

Đây là **dữ liệu giảng dạy**, không phải kết quả PIA/DPIA thực tế hoặc tuyên bố một hoạt động có rủi ro 12 theo chuẩn chung. `approval_status: DRAFT` và `residual_risk: NOT_YET_VALIDATED` cố ý ngăn hiểu lầm rằng kiểm soát đã được triển khai.

### 15.2. Một hàng risk register đầy đủ cần “risk to whom?”

Nếu cùng một rủi ro được viết là “công ty có thể bị phạt”, hãy bổ sung một risk statement khác mô tả **hậu quả cho cá nhân**. Risk register về quyền riêng tư có thể tham chiếu tới compliance/legal register nhưng không nên biến thành bảng quản lý mức phạt đơn thuần.

## 16. Chọn biện pháp theo nguyên nhân chứ không chạy theo điểm số

### 16.1. Ma trận control → loại rủi ro

| Rủi ro chủ đạo | Biện pháp có tác dụng trực tiếp | Biện pháp không đủ nếu dùng riêng |
| --- | --- | --- |
| Thu quá mức | Bỏ field, progressive collection, giảm độ chính xác | Mã hóa mọi trường nhưng vẫn thu đủ |
| Dùng ngoài mục đích | Purpose catalog, review mục đích, tách pipeline | Chỉ ghi “mục đích hợp pháp” trong policy |
| Công khai quá rộng | Privacy by Default, phân quyền, giới hạn search/export | Ẩn nút frontend nhưng endpoint vẫn public |
| Truy cập trái phép | IAM, object-level authz, audit, encryption phù hợp | Chỉ có privacy notice |
| Theo dõi và tái nhận diện | Giảm định danh, hạn chế liên kết, tổng hợp, hạn lưu, kiểm soát SDK | Thay email bằng UUID rồi gọi là vô danh |
| Chia sẻ ngoài phạm vi | Recipient contract, allowlist fields, policy gate, vendor review | Chỉ ký NDA hoặc chuyển qua HTTPS |
| Sai dữ liệu ảnh hưởng quyết định | Data quality, correction, human oversight và giải thích | Chỉ tăng chính xác mô hình tổng thể |
| Không thực hiện được quyền | Data inventory, DSAR workflow, metadata, propagation và testing | Chỉ tạo một email tiếp nhận yêu cầu |
| Lưu quá lâu | Retention/disposition job, archive policy, backup lifecycle | Chỉ ghi hạn lưu trên tài liệu |
| Thiếu minh bạch | Layered notice, just-in-time notice, cập nhật bên nhận, kênh liên hệ | Hộp kiểm “đã đọc” nhưng thông tin không rõ |

**Một biện pháp có thể giảm likelihood mà không giảm severity.** Ví dụ mã hóa giảm khả năng người ngoài đọc dữ liệu bị đánh cắp; nhưng nếu sự kiện xâm lấn là chính tổ chức dùng GPS để lập hồ sơ theo dõi, mã hóa không giải quyết nguyên nhân chính.

### 16.2. Test tính hiệu quả của control

Với `private-by-default`, cần thực sự tạo tài khoản mới rồi kiểm tra:

- Người ngoài có thấy hồ sơ ở search và URL trực tiếp không?
- API hoặc GraphQL có trả trường nhạy cảm qua query khác không?
- Mobile cache có lưu dữ liệu được công khai trước đó không?
- Đối tác hoặc SDK có nhận dữ liệu ngoài phạm vi không?
- Khi migration sang bản mới, default private còn được giữ không?

Chỉ có `privacy.visibility=private` trong config không chứng minh kiểm soát hoạt động.

## 17. Java/Spring Boot: cấu trúc dữ liệu cho risk assessment

Mục tiêu của code ở đây là **quản lý các đánh giá đã được con người xem xét**, không viết một thuật toán tự xác định quyền cá nhân hoặc kết luận pháp lý.

Các đoạn minh họa dùng Java 17 và Spring Boot; những thành phần registry/repository/authorization được mô tả như **giao diện ứng dụng giả định**, không phải thư viện có sẵn.

### 17.1. Kiểu dữ liệu có lý do và trạng thái review

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public enum RiskDecisionStatus {
    DRAFT, UNDER_REVIEW, MITIGATION_REQUIRED,
    VERIFIED, SUSPENDED
}

public record RiskDimension(
    int value,
    String rationale
) {}

public record PrivacyRiskRecord(
    UUID riskId,
    String processingActivityId,
    String affectedSubjectGroup,
    String adverseConsequence,
    RiskDimension likelihood,
    RiskDimension severity,
    List<String> plannedControls,
    String controlEvidenceReference,
    String accountableOwner,
    RiskDecisionStatus status,
    Instant reviewedAt
) {}
```

Không nên lưu `score=HIGH` mà thiếu scenario và rationale. `reviewedAt` chỉ thể hiện thời điểm kiểm tra; chính sách quản trị phải xác minh **người có thẩm quyền và nội dung phê duyệt** khi chuyển trạng thái.

### 17.2. Hàm tính điểm minh họa và kiểm tra khoảng

```java
public final class RiskScore {

    public static int illustrativeScore(
            RiskDimension likelihood,
            RiskDimension severity) {
        validate(likelihood, "likelihood");
        validate(severity, "severity");
        return likelihood.value() * severity.value();
    }

    private static void validate(
            RiskDimension dimension, String name) {
        if (dimension == null
                || dimension.value() < 1
                || dimension.value() > 5
                || dimension.rationale() == null
                || dimension.rationale().isBlank()) {
            throw new IllegalArgumentException(
                "Missing or invalid " + name + " assessment");
        }
    }

    private RiskScore() {}
}
```

**Giới hạn thiết kế:** Phép nhân chỉ hữu ích nếu phương pháp nội bộ đã chọn nó để **ưu tiên thảo luận**. Hàm không thể xác định severity thực, rủi ro cao theo luật, điều kiện cần DPIA hoặc việc có được chấp nhận rủi ro hay không.

### 17.3. Gate: không đánh dấu residual risk đã kiểm chứng khi chưa có evidence

```java
public final class RiskReviewGuard {

    public void requireEvidenceBeforeVerified(
            PrivacyRiskRecord record) {

        if (record.status() == RiskDecisionStatus.VERIFIED) {
            if (record.controlEvidenceReference() == null
                    || record.controlEvidenceReference().isBlank()
                    || record.accountableOwner() == null
                    || record.accountableOwner().isBlank()
                    || record.reviewedAt() == null) {
                throw new IllegalStateException(
                    "Verified risk requires owner and control evidence");
            }
        }
    }
}
```

Đây chỉ là **kiểm tra metadata tối thiểu**. Một chuỗi `"test-done"` không chứng minh test đã chạy hoặc kết quả đạt; cần liên kết bằng chứng có kiểm soát, xác minh quyền duyệt và điều kiện hiệu lực. Không cho code tự cập nhật `VERIFIED` vì một job build thành công.

### 17.4. Không gửi bản ghi rủi ro chứa PII rộng vào API

Risk register có thể chứa mô tả vụ việc, nhóm người bị ảnh hưởng và tham chiếu dữ liệu. Nó **cũng có thể là dữ liệu nhạy cảm** nếu viết cụ thể tên học viên/người bệnh.

Một DTO cho dashboard nội bộ:

```java
import java.util.UUID;

public record PrivacyRiskSummaryResponse(
    UUID riskId,
    String processingActivityId,
    String status,
    String accountableTeam
) {}
```

Không mặc định mở API cho mọi nhân viên. Rủi ro liên quan trẻ em hoặc dữ liệu y tế có thể đòi quyền riêng đối với hồ sơ chi tiết; dashboard chỉ hiển thị tập trường cần cho việc theo dõi.

### 17.5. Không tự suy “consent=true” làm risk bằng 0

Nếu một luồng xử lý được đánh giá dựa vào sự đồng ý, việc ghi nhận trạng thái `GRANTED` chỉ là **một điều kiện có thể cần**. Rủi ro vẫn có thể đến từ lượng dữ liệu quá lớn, bên nhận mới, mặc định chia sẻ, thiếu cơ chế rút lại hoặc profiling không tương xứng.

Tương tự, `HTTPS_ENABLED` hay `DATA_ENCRYPTED` không phải lá cờ `privacyRiskZero`. Risk review phải đánh giá **dòng dữ liệu và tác động con người**.

## 18. SQL cho risk register và lịch kiểm soát

Ví dụ PostgreSQL cho phép theo dõi rủi ro, biện pháp và hành động kiểm chứng. Đây là **schema minh họa**, chưa bao gồm đầy đủ ràng buộc role, tenant, policy, lịch sử phiên bản và retention.

```sql
CREATE TABLE privacy_risk (
    risk_id UUID PRIMARY KEY,
    processing_activity_id TEXT NOT NULL,
    scenario TEXT NOT NULL,
    affected_subject_group TEXT NOT NULL,
    likelihood SMALLINT CHECK (likelihood BETWEEN 1 AND 5),
    severity SMALLINT CHECK (severity BETWEEN 1 AND 5),
    likelihood_rationale TEXT,
    severity_rationale TEXT,
    accountable_owner TEXT NOT NULL,
    assessment_status TEXT NOT NULL,
    last_reviewed_at TIMESTAMPTZ,
    next_review_at TIMESTAMPTZ
);

CREATE TABLE privacy_risk_control (
    control_id UUID PRIMARY KEY,
    risk_id UUID NOT NULL REFERENCES privacy_risk(risk_id),
    control_name TEXT NOT NULL,
    implementation_status TEXT NOT NULL,
    evidence_reference TEXT,
    control_owner TEXT NOT NULL,
    verified_at TIMESTAMPTZ
);

CREATE TABLE privacy_risk_review (
    review_id UUID PRIMARY KEY,
    risk_id UUID NOT NULL REFERENCES privacy_risk(risk_id),
    assessed_at TIMESTAMPTZ NOT NULL,
    reviewer_reference TEXT NOT NULL,
    notes TEXT NOT NULL,
    decision_status TEXT NOT NULL
);
```

### 18.1. Truy vấn tìm kiểm soát còn thiếu bằng chứng

```sql
SELECT r.risk_id, r.processing_activity_id,
       c.control_name, c.implementation_status
FROM privacy_risk AS r
JOIN privacy_risk_control AS c
  ON c.risk_id = r.risk_id
WHERE c.implementation_status = 'IMPLEMENTED'
  AND (c.evidence_reference IS NULL OR c.verified_at IS NULL);
```

Truy vấn nhắc rằng một control **được khai là đã triển khai** vẫn chưa có dấu vết kiểm chứng. Việc có `verified_at` không tự bảo đảm kiểm soát đúng; reviewer cần kiểm tra kết quả test, phạm vi và thời hạn hiệu lực.

### 18.2. Truy vấn rủi ro quá hạn rà soát

```sql
SELECT risk_id, processing_activity_id,
       accountable_owner, next_review_at
FROM privacy_risk
WHERE next_review_at IS NOT NULL
  AND next_review_at < CURRENT_TIMESTAMP
  AND assessment_status NOT IN ('RETIRED', 'CLOSED');
```

Phải có quy tắc cập nhật khi luồng dữ liệu hoặc mục đích thay đổi, **không chỉ theo lịch cố định**. Không giữ vô hạn tên hoặc thông tin cá nhân trong risk register; thông tin giảng dạy và bằng chứng phải tuân thủ chính sách quyền truy cập, lưu và xóa.

## 19. Kiểm thử Java/JUnit cho các quy tắc kỹ thuật

Unit test có thể đảm bảo các rule **không âm thầm nhận dữ liệu thiếu hoặc đánh dấu hoàn thành thiếu bằng chứng**.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class PrivacyRiskAssessmentTest {

    @Test
    void illustrativeScoreIsDeterministic() {
        var likelihood = new RiskDimension(
            4, "Public by default in proposed design");
        var severity = new RiskDimension(
            3, "Significant adverse impact in example");

        assertEquals(12,
            RiskScore.illustrativeScore(likelihood, severity));
    }

    @Test
    void missingRationaleIsRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> RiskScore.illustrativeScore(
                new RiskDimension(4, ""),
                new RiskDimension(3, "Impact described")));
    }

    @Test
    void cannotClaimVerifiedWithoutEvidence() {
        var risk = new PrivacyRiskRecord(
            UUID.randomUUID(),
            "learning-leaderboard",
            "learners",
            "Progress could be disclosed publicly",
            new RiskDimension(4, "Public endpoint"),
            new RiskDimension(3, "Social pressure"),
            List.of("private-by-default"),
            null,
            "learning-team",
            RiskDecisionStatus.VERIFIED,
            Instant.parse("2026-11-30T00:00:00Z")
        );

        assertThrows(IllegalStateException.class,
            () -> new RiskReviewGuard()
                .requireEvidenceBeforeVerified(risk));
    }
}
```

Các unit test chỉ kiểm tra một **lát cắt code**. Chúng không chứng minh phép chấm điểm phù hợp về mặt khoa học, nghĩa vụ pháp lý đã được đáp ứng, hoặc hệ thống thật không làm lộ dữ liệu. Cần test API, IAM, network, retention, bên nhận, quyền chủ thể và các tình huống sử dụng sai.

## 20. Khi nào cần đánh giá lại một rủi ro?

Một risk register không nên là tài liệu ký một lần rồi cất.

Các trigger hữu ích:

- Thay đổi **mục đích** hoặc căn cứ xử lý.
- Thêm trường dữ liệu, dữ liệu suy luận hoặc tính năng theo dõi.
- Đổi đối tác, nhà thầu phụ, vùng xử lý hoặc công nghệ SDK.
- Tăng số người dùng, nhóm dữ liệu hoặc phạm vi tự động hóa.
- Cho phép công khai, export hoặc tra cứu với quyền rộng hơn.
- Thay đổi thời hạn lưu hoặc cách backup/restore.
- Thêm người dùng trẻ em hoặc một nhóm có nguy cơ đặc biệt.
- Có sự cố, khiếu nại, phát hiện quyền truy cập sai hoặc lỗi DSAR.
- Kiểm soát bị gỡ bỏ, test thất bại hoặc bằng chứng quá cũ.
- Luật/chính sách có liên quan thay đổi và được xác minh.

**Rủi ro có thể tăng dù không thêm một field mới.** Ví dụ cùng một tập dữ liệu trước đây chỉ dùng nội bộ nhưng nay được chia sẻ cho đối tác có khả năng liên kết hàng triệu hồ sơ.

### 20.1. Risk owner, control owner và người duyệt

- **Risk owner:** chịu trách nhiệm kết quả, lựa chọn và giám sát rủi ro trong nghiệp vụ.
- **Control owner:** vận hành một biện pháp cụ thể, ví dụ kiểm thử phân quyền hay retention job.
- **Privacy/Legal:** đánh giá nghĩa vụ và điều kiện luật, chất lượng phân tích quyền của cá nhân.
- **Security:** xem các threat/vulnerability và kiểm soát an ninh cần thiết.
- **Data Steward/Architecture:** data flow, bản sao, nguồn, bên nhận và vòng đời.
- **QA/SRE:** bằng chứng kiểm thử, kết quả thực tế và rủi ro vận hành.
- **Approver có thẩm quyền:** quyết định phát hành, trì hoãn hoặc phạm vi xử lý theo chính sách và nghĩa vụ.

Không nên giao toàn bộ privacy risk cho Security vì “có dữ liệu”. Những rủi ro từ **mục đích, trải nghiệm người dùng, chính sách chia sẻ và quyết định thuật toán** đòi Product, Legal, Privacy, Data và các chủ sở hữu liên quan tham gia.

## 21. Đánh giá rủi ro với dữ liệu thu từ bên thứ ba

Privacy risk có thể phát sinh khi tổ chức **không trực tiếp thu dữ liệu từ chủ thể**, ví dụ mua/nhận danh sách, kết hợp nguồn công khai hoặc sử dụng dữ liệu do nhà cung cấp tạo ra.

Cần xem:

1. Nguồn và điều kiện chia sẻ có được xác minh không?
2. Người có dữ liệu có thể kỳ vọng việc xử lý này không?
3. Có đủ thông tin để giải thích mục đích và nguồn theo nghĩa vụ áp dụng không?
4. Bên nhận có thực sự cần dữ liệu định danh, hay chỉ cần số liệu tổng hợp?
5. Dữ liệu có sai lệch, cũ hoặc không có cơ chế sửa không?
6. Có khả năng suy luận thuộc tính nhạy cảm ngoài dữ liệu được khai báo không?
7. Chủ thể có kênh thực hiện quyền khi không có tài khoản ở hệ thống này không?
8. Các bên nhận tiếp theo và thời hạn lưu có được giới hạn không?

**Dữ liệu công khai không đồng nghĩa không còn rủi ro quyền riêng tư.** Tổng hợp và tái sử dụng công khai ở quy mô lớn có thể dẫn đến tác động không lường trước, đặc biệt khi có khả năng định danh hoặc profiling.

## 22. Phân tích ba tình huống để luyện tư duy

### Tình huống A — Mã hóa tốt nhưng thu thập quá mức

Một ứng dụng chỉ cần mã quận để gợi ý địa điểm nhưng thu GPS mỗi phút. Dữ liệu được mã hóa rất mạnh và không từng bị rò rỉ.

**Risk statement:** thu vị trí quá chi tiết và lâu làm tăng khả năng tái tạo hành trình, theo dõi thói quen nếu dữ liệu được khai thác trong nội bộ hoặc chia sẻ cho mục đích khác.

**Treatment:** giảm độ chính xác, chỉ truy vấn vị trí khi người dùng mở chức năng, tránh giữ lịch sử, giới hạn SDK và xem cơ sở/mục đích xử lý.

**Bài học:** an ninh kỹ thuật tốt **không triệt tiêu rủi ro của thiết kế quá xâm lấn**.

### Tình huống B — Dữ liệu ẩn tên nhưng vẫn có thể liên kết

Một tổ chức thay email bằng UUID cố định nhưng chia sẻ lịch sử tìm kiếm kèm timestamp cho đối tác. Đối tác có nhiều tập dữ liệu khác để đối chiếu.

**Risk statement:** định danh giả danh hóa kết hợp chuỗi hành vi và nguồn ngoài có thể dẫn đến nhận diện lại hoặc liên kết hồ sơ, khiến cá nhân bị theo dõi ngoài phạm vi kỳ vọng.

**Treatment:** giới hạn dữ liệu, thời gian, ID bền vững và bên nhận; xem kết quả tổng hợp/ẩn danh hóa đúng nghĩa hoặc phương án tính toán tại nguồn; kiểm tra khả năng nhận diện lại theo bối cảnh.

**Bài học:** `UUID` hoặc `hash(email)` không mặc định biến dữ liệu thành vô danh.

### Tình huống C — Consent được ghi nhưng quyền rút không có hiệu lực

Người dùng chọn nhận bản tin, sau đó rút lại trong ứng dụng. DB cập nhật `WITHDRAWN`, nhưng worker email vẫn đọc danh sách cũ và gửi thêm.

**Risk statement:** việc đồng bộ trạng thái chậm và thiếu kiểm tra tại thời điểm gửi có thể dẫn đến tiếp tục xử lý dữ liệu ngoài phạm vi lựa chọn có hiệu lực, làm cá nhân mất khả năng kiểm soát thông tin.

**Treatment:** transactional outbox, event version, consumer idempotent, sender kiểm tra consent đủ mới, cảnh báo và đối soát bên nhận.

**Bài học:** privacy risk không chỉ là giao diện thiếu thông báo mà là **hành vi thực tế của toàn bộ hệ thống phân tán**.

## 23. Những sai lầm phổ biến khi đánh giá privacy risk

| Sai lầm | Vì sao sai? | Cách khắc phục |
| --- | --- | --- |
| Chỉ liệt kê hacker và database breach | Bỏ qua processing harms xảy ra theo thiết kế | Xem cả sử dụng bình thường, liên kết dữ liệu và tự động hóa |
| Chỉ tính tiền phạt hoặc tổn thất công ty | Không phản ánh quyền và tác hại lên cá nhân | Viết risk statement và impact theo data subject |
| Một điểm số cho toàn bộ sản phẩm | Che mất rủi ro cụ thể từng tính năng | Đánh giá theo hoạt động, trường và luồng |
| “Có consent nên risk = 0” | Consent không thay data minimization/điều kiện khác | Xem mục đích, dữ liệu, khả năng rút, bên nhận |
| “Mã hóa rồi nên hết risk privacy” | Encryption không giải quyết dùng quá mức | Bỏ/giảm thu, hạn chế mục đích và retention |
| Điểm likelihood và severity không có lý do | Không thể so sánh hoặc kiểm tra | Ghi giả định, nguồn và bất định |
| Nhân điểm số như xác suất thật | Tạo ảo giác chính xác | Nêu chỉ là phương pháp ưu tiên minh họa |
| Tự đặt ngưỡng DPIA bằng score 15 | Không phản ánh tiêu chí luật áp dụng | Xem quy định và đặc điểm xử lý thực tế |
| Chỉ ghi planned controls rồi giảm residual risk | Chưa biết biện pháp hoạt động | Kiểm thử và lưu bằng chứng trước khi đánh giá lại |
| Bỏ dữ liệu ở SDK và vendor | Data flow thiếu người nhận | Kiểm kê thực tế, log/network/contract |
| Coi hash là dữ liệu vô danh | Vẫn có thể tái liên kết | Đánh giá khả năng nhận diện lại |
| Không xem nhóm dễ bị tổn thương | Có thể đánh giá thấp hậu quả | Phân tích nhóm chủ thể và quyền lựa chọn |
| Gọi mọi mục đích là “cải thiện dịch vụ” | Không xác định được tính cần | Tách purpose và mapping field |
| Rủi ro được ghi nhưng không có owner | Không ai triển khai/đánh giá lại | Risk owner, control owner, due date, status |
| Ký chấp nhận rủi ro để bỏ qua luật | Risk acceptance không thay điều kiện pháp lý | Khắc phục hoặc dừng xử lý nếu không hợp lệ |
| Không đánh giá lại khi đổi vendor hoặc SDK | Rủi ro có thể tăng dù schema giữ nguyên | Review trigger gắn với release và data flow |
| Chỉ hỏi Product, không hỏi người dùng bị ảnh hưởng | Dễ bỏ sót kỳ vọng và tổn hại thực | Tham vấn, usability và đánh giá tác động khi phù hợp |
| Đánh dấu “đã xóa” khi chỉ gửi job | Bên nhận/backup có thể vẫn xử lý | Theo dõi xác nhận và test sau restore |

## 24. Bài tập thực hành

### Bài tập 1 — Phân biệt rủi ro

**Bối cảnh:** Một ứng dụng di động thu GPS mọi phút, có mã hóa dữ liệu và không có lịch sử tấn công. App chỉ cần vị trí để tìm điểm giao dịch gần nhất.

**Yêu cầu:** Nêu privacy risk, security risk và compliance risk **riêng biệt**, viết một risk statement theo cấu trúc bốn phần.

**Gợi ý:** Rủi ro privacy có thể đến từ chính việc thu liên tục và suy ra hành vi; an ninh chỉ là một chiều. Đánh giá mục đích, độ chính xác, thời hạn, bên nhận và quyền lựa chọn.

### Bài tập 2 — Bảng xếp hạng học tập

**Bối cảnh:** Học viên mới được đưa vào leaderboard công khai theo mặc định. Có người học dưới tuổi trưởng thành và một số nhóm không có khả năng từ chối dễ dàng.

**Yêu cầu:** Xác định nhóm chủ thể, nguyên nhân, problematic event, adverse consequence, ba biện pháp giảm rủi ro và cách xác nhận residual risk.

**Gợi ý:** Không chỉ kiểm tra nút “Hide profile”; thử API/search, cache, nickname và sự kiện công khai trước khi người dùng đổi cài đặt.

### Bài tập 3 — Tính điểm và giải thích

**Bối cảnh:** Nhóm định nghĩa likelihood=4, severity=3 cho một kịch bản giả định, sau đó đề xuất kiểm soát giảm likelihood về 1.

**Yêu cầu:** Tính điểm theo phép nhân minh họa, giải thích vì sao đây không phải xác suất, và nêu các bằng chứng cần có trước khi công nhận mức mới.

**Gợi ý:** 12 và 3 là chỉ số ưu tiên nội bộ, không có ý nghĩa 12% hoặc 3%. Kiểm tra control thực tế, ngữ cảnh, hậu quả còn lại và các nghĩa vụ độc lập.

### Bài tập 4 — Cơ sở dữ liệu giả danh hóa

**Bối cảnh:** Dataset `user_uuid, timestamp, route, purchase_category` được chia sẻ cho bên quảng cáo. Không có tên hoặc email trực tiếp.

**Yêu cầu:** Phân tích nguy cơ liên kết/tái nhận diện, yếu tố tăng rủi ro và các phương án ít xâm lấn hơn.

**Gợi ý:** ID ổn định, chuỗi thời gian và nhiều nguồn ngoài có thể liên kết về cá nhân; giảm ID, thời hạn, độ chi tiết, dùng thống kê/tính toán tại nguồn.

### Bài tập 5 — Risk register và control evidence

**Bối cảnh:** Nhóm ghi rủi ro “lộ dữ liệu”, likelihood thấp, severity cao; control “đã có encryption”, không có data flow hoặc bằng chứng test.

**Yêu cầu:** Viết lại scenario, bổ sung trường register và phân biệt inherent/residual risk.

**Gợi ý:** Phải chỉ rõ dữ liệu, người bị ảnh hưởng, event, consequence và control thực tế; encryption không giải quyết mọi rủi ro từ mục đích/quyền.

### Bài tập 6 — Quyền rút đồng ý không lan truyền

**Bối cảnh:** Người dùng rút bản tin, trạng thái trong app đúng nhưng nhà cung cấp gửi SMS và email vẫn có bản danh sách cũ.

**Yêu cầu:** Nêu privacy harm, data flow cần kiểm tra, biện pháp chặn và các integration tests.

**Gợi ý:** Event/outbox/consumer, quyền theo purpose, kiểm tra trước lúc gửi, idempotency, đối soát và phản hồi trung thực về trạng thái.

### Bài tập 7 — Hạn lưu và restore

**Bối cảnh:** Dữ liệu người dùng đã xóa khỏi DB theo yêu cầu hợp lệ. Một bản backup cũ được restore để khắc phục lỗi và đưa dữ liệu trở lại analytics.

**Yêu cầu:** Xác định rủi ro, hệ quả, control trong thiết kế backup/restore và cách kiểm chứng.

**Gợi ý:** Có lịch lưu, quản trị bản sao, trạng thái quyết định xóa được tái áp dụng trước sử dụng, kiểm thử restore và data lineage.

### Bài tập 8 — Quyết định tự động

**Bối cảnh:** Một nền tảng dùng dữ liệu tương tác và lịch sử sử dụng để dự đoán “người không phù hợp” với một chương trình hỗ trợ, kết quả được dùng để loại hồ sơ mà không có giải thích.

**Yêu cầu:** Nêu ít nhất ba tác động privacy ngoài rò rỉ dữ liệu, điều kiện đánh giá cần xem và các biện pháp giảm rủi ro.

**Gợi ý:** Tính chính xác, thiên lệch, suy luận vượt mục đích, cơ chế sửa và con người rà soát; đánh giá tác động và quyền liên quan theo pháp luật áp dụng.

## 25. Checklist đánh giá privacy risk trước phát hành

- [ ] Đã xác định đúng **hoạt động xử lý, mục đích và căn cứ/điều kiện cần xem xét**.
- [ ] Biết nhóm người bị ảnh hưởng, gồm người không có tài khoản và nhóm dễ bị tổn thương khi có.
- [ ] Kiểm kê nguồn, loại dữ liệu, dữ liệu suy luận, các bản sao, người nhận và địa bàn xử lý.
- [ ] Data flow bao gồm web/mobile SDK, API, DB, cache, queue, log/APM, analytics, vendor, archive và backup.
- [ ] Mỗi risk statement nói rõ **hoạt động → nguyên nhân → sự kiện → hậu quả với cá nhân**.
- [ ] Không đồng nhất privacy risk với an ninh mạng hoặc tiền phạt của tổ chức.
- [ ] Đã đánh giá rủi ro từ xử lý **đúng theo thiết kế** lẫn sự cố/đi sai mục đích.
- [ ] Phân biệt khả năng, mức độ, phạm vi, thời gian, độ nhạy và khả năng liên kết.
- [ ] Likelihood/severity có phương pháp, giả định, nguồn bằng chứng và mức tin cậy.
- [ ] Không coi score minh họa là xác suất, ngưỡng pháp lý hoặc phép miễn DPIA.
- [ ] Kiểm tra **phương án không thu/không chia sẻ**, không chỉ thêm mã hóa.
- [ ] Có biện pháp theo purpose, field, recipient, access, retention, transparency và rights.
- [ ] Phân biệt biện pháp `PLANNED` với biện pháp đã `VERIFIED` và có bằng chứng.
- [ ] Residual risk được đánh giá lại sau kiểm soát thực tế, nêu bất định còn tồn tại.
- [ ] Có risk owner, control owner, trạng thái, due date, approver và trigger rà soát.
- [ ] Có screening PIA/DPIA theo quy định và mức rủi ro, không tự xác lập ngưỡng điểm luật.
- [ ] Các thay đổi vendor, SDK, phạm vi dữ liệu, công nghệ, quyền, retention có trigger review.
- [ ] Kênh thực hiện quyền của chủ thể và bên nhận được đưa vào kế hoạch giảm rủi ro.
- [ ] Nếu xử lý không đáp ứng điều kiện bắt buộc, không dùng risk acceptance thay cho khắc phục.
- [ ] Có kiểm thử thực tế: network, exact-field DTO, object authorization, consent/choice, xóa/restore và vendor.
- [ ] Risk register và tài liệu đánh giá cũng được phân quyền, giảm dữ liệu và có hạn lưu phù hợp.

## 26. Tổng kết

1. **Privacy risk là nguy cơ gây hệ quả bất lợi cho cá nhân từ hoạt động xử lý dữ liệu**, không chỉ là nguy cơ hacker xâm nhập hoặc công ty bị phạt.
2. **Rủi ro có thể xuất hiện khi hệ thống vận hành đúng theo thiết kế** — chẳng hạn thu thập quá mức, mặc định công khai, theo dõi liên tục, dữ liệu sai ảnh hưởng quyết định hoặc thiếu đường thực hiện quyền.
3. **Đánh giá tốt bắt đầu từ con người và data flow**: ai bị ảnh hưởng, dữ liệu đi qua đâu, sự kiện gì có thể gây hại, hậu quả thế nào.
4. **Likelihood và severity cần giải thích, không chỉ tính điểm**. Inherent và residual phải phân biệt; planned control chưa thể tự giảm rủi ro.
5. **Biện pháp mạnh nhất thường là đổi thiết kế**: bỏ dữ liệu không cần, tách mục đích, giảm trường, giới hạn người nhận/truy cập, rút ngắn lưu và thực thi quyền.
6. **PIA/DPIA gắn với rủi ro và điều kiện pháp luật**, không phải thao tác chấm điểm để hợp thức hóa sản phẩm.
7. **Risk assessment là quy trình sống**: cập nhật khi mục đích, công nghệ, bên nhận, nhóm người dùng, dữ liệu hoặc hệ thống thay đổi.

> **Câu hỏi tự kiểm tra:** “Nếu tính năng này chạy từ ngày đầu với người dùng không biết cấu hình gì, *dữ liệu nào được xử lý, ai có thể dùng, hậu quả bất lợi hợp lý nào có thể xảy ra cho cá nhân, biện pháp nào đã thật sự được kiểm thử và những rủi ro nào vẫn còn?*”
