# Yêu cầu chức năng, chất lượng và bối cảnh sử dụng

Một đội phát triển nhận đề bài: “Làm ứng dụng đặt lịch khám cho bệnh nhân.” Nhóm kỹ thuật có thể lập tức nghĩ đến màn hình lịch, API tạo lịch hẹn và cơ sở dữ liệu. Nhưng **đề bài một câu chưa đủ để xây một hệ thống đúng**. Nếu bệnh nhân đặt cùng một giờ với người khác thì sao? Người lớn tuổi dùng điện thoại nhỏ có đọc được không? Khi mạng chập chờn, ứng dụng phải xử lý thế nào? Có được tiết lộ lịch khám của bệnh nhân A cho bệnh nhân B không? Phòng khám có thể hủy ca và thông báo cho người đã đặt chứ?

Các câu hỏi ấy thuộc ba góc nhìn liên quan:

1. **Yêu cầu chức năng (*functional requirements*):** hệ thống phải cung cấp hành vi, quy tắc, dữ liệu và phản hồi nào?
2. **Yêu cầu chất lượng (*quality requirements*):** hành vi ấy cần đạt mức hiệu năng, độ tin cậy, bảo mật, khả dụng, khả năng sử dụng, bảo trì… nào, với tiêu chí kiểm chứng gì?
3. **Bối cảnh sử dụng (*context of use*):** ai sử dụng, để đạt mục tiêu gì, bằng thiết bị nào, trong môi trường và ràng buộc thực tế ra sao?

Trong chương **Phát triển phần mềm** của nền tảng **COMPUTER_SCIENCE_FUNDAMENTALS**, bài học này kết nối tư duy phân rã vấn đề, logic điều kiện, mô hình trạng thái, thiết kế thuật toán, cấu trúc dữ liệu, hệ điều hành, mạng và cơ sở dữ liệu. Mục tiêu không chỉ là viết một danh sách tính năng; đó là học cách **biến nhu cầu còn mơ hồ thành những mệnh đề rõ ràng, khả thi và có thể kiểm thử**.

**Sau bài học, bạn có thể:**

- Phân biệt **mục tiêu kinh doanh, nhu cầu người dùng, yêu cầu chức năng, yêu cầu chất lượng, ràng buộc và quyết định thiết kế**.
- Mô tả **stakeholder, người dùng, tác vụ, thiết bị, môi trường vật lý/xã hội/kỹ thuật** trong một bối cảnh sử dụng.
- Viết user story, use case, quy tắc nghiệp vụ, yêu cầu về dữ liệu và tình huống lỗi cụ thể.
- Biến các từ mơ hồ như “nhanh”, “an toàn”, “dễ dùng”, “ổn định” thành **kịch bản đo lường có ngưỡng và điều kiện**.
- Chọn **acceptance criteria, test cases, traceability** và phương pháp xác nhận phù hợp.
- Đánh giá xung đột yêu cầu, ưu tiên, giả định, rủi ro, mức thay đổi và phạm vi sản phẩm.
- Áp dụng toàn bộ quy trình vào các ví dụ đặt lịch, thương mại điện tử, nền tảng học tập và hệ thống xử lý dữ liệu.

**Lưu ý phạm vi:** Các ngưỡng hiệu năng và con số trong bài là **giả định minh họa**, không phải tiêu chuẩn áp dụng cho mọi sản phẩm. Quy định pháp luật, bảo mật, quyền riêng tư, khả năng tiếp cận, SLA và hệ thống nghiệp vụ thực tế phải được xác định theo hoàn cảnh triển khai. Bài này tập trung vào **kỹ thuật xác định và kiểm chứng yêu cầu**, không thay thế một vòng đánh giá chất lượng sản phẩm hoàn chỉnh.

## 1. Phần mềm đúng là phần mềm giải quyết đúng vấn đề

Một chương trình có thể chạy không lỗi, tất cả unit test đều xanh, nhưng vẫn **không đáp ứng nhu cầu**. Ví dụ ứng dụng đặt lịch không cho đặt trùng về mặt kỹ thuật, nhưng lại không cho người dùng chọn bác sĩ, trong khi đó là điều kiện quan trọng nhất đối với phòng khám. Ngược lại, một danh sách yêu cầu rất dài có thể mô tả mọi nút bấm nhưng bỏ qua việc hệ thống mất dữ liệu khi mạng ngắt.

Ta cần phân biệt hai câu hỏi:

- **Are we building the product right?** Cách triển khai có đúng với đặc tả và chất lượng được yêu cầu không?
- **Are we building the right product?** Đặc tả/sản phẩm có giải quyết đúng nhu cầu và bối cảnh thực không?

Trong thực hành, hai câu hỏi liên hệ với **verification** (kiểm tra sự phù hợp với yêu cầu/đặc tả) và **validation** (xác nhận sản phẩm phù hợp nhu cầu sử dụng), dù cách dùng thuật ngữ có thể chi tiết khác nhau tùy quy trình.

### Ví dụ ngắn

```text
Phát biểu ban đầu:
    "Ứng dụng phải cho đặt lịch khám."

Sau khi tìm hiểu:
    - Người dùng có thể chọn cơ sở, chuyên khoa, bác sĩ và giờ.
    - Mỗi slot chỉ có sức chứa được định nghĩa.
    - Hệ thống trả mã lịch hẹn khi giao dịch thành công.
    - Khi hai người đặt cạnh tranh, không vượt sức chứa.
    - Người dùng có thể xem hoặc hủy theo chính sách.
    - Người dùng trên điện thoại, mạng yếu vẫn nhận phản hồi rõ.
```

Những điểm bổ sung không chỉ là “thêm tính năng”; chúng biến lời đề nghị ban đầu thành **một bài toán có điều kiện đúng/sai quan sát được**.

### Yêu cầu là hợp đồng giao tiếp

Yêu cầu tốt tạo sự hiểu chung giữa người dùng, người quyết định sản phẩm, người phát triển, kiểm thử, vận hành và bảo mật. Nó phải đủ rõ để:

1. Thiết kế giải pháp phù hợp.
2. Ước lượng chi phí, rủi ro và sự phụ thuộc.
3. Viết kiểm thử xác nhận.
4. Nhận biết khi nào công việc được coi là hoàn tất.
5. Phát hiện tác động của thay đổi.

Yêu cầu không phải “sự thật bất biến”. Chúng có thể thay đổi khi khám phá nhu cầu mới, nhưng thay đổi cần được **ghi nhận và đánh giá tác động**, không chỉ nói miệng rồi để từng người hiểu khác.

## 2. Sáu lớp cần tách: mục tiêu, nhu cầu, yêu cầu, chất lượng, ràng buộc và thiết kế

Một câu chuyện sản phẩm thường chứa nhiều lớp:

| Lớp | Câu hỏi | Ví dụ đặt lịch khám |
| --- | --- | --- |
| **Mục tiêu** | Tại sao tổ chức đầu tư? | Giảm cuộc gọi đặt lịch thủ công |
| **Nhu cầu người dùng** | Người dùng đang cố hoàn thành việc gì? | Tìm giờ khám phù hợp, không phải gọi nhiều lần |
| **Yêu cầu chức năng** | Hệ thống phải thực hiện hành vi nào? | Cho tìm slot trống và xác nhận một cuộc hẹn |
| **Yêu cầu chất lượng** | Hành vi phải tốt đến mức nào, trong điều kiện gì? | 95% lượt tìm slot phản hồi dưới 1,5 s ở tải mục tiêu |
| **Ràng buộc** | Phạm vi/điều kiện nào không được vi phạm? | Phải tích hợp với hệ quản lý lịch đang dùng |
| **Quyết định thiết kế** | Xây như thế nào để đáp ứng? | Dùng cache theo bác sĩ và transaction DB khi đặt |

Không nên coi sáu lớp là hoàn toàn tách rời: một cơ chế xác thực có thể vừa là **chức năng cần cung cấp**, vừa phục vụ một **thuộc tính bảo mật**; một ràng buộc có thể ảnh hưởng trực tiếp kiến trúc.

### Một lỗi giao tiếp thường gặp

Stakeholder nói:

> “Tôi cần Redis.”

Đây có thể là **đề xuất giải pháp** chứ chưa phải nhu cầu gốc. Các câu hỏi tiếp theo:

- Có vấn đề gì đang xảy ra: phản hồi chậm, quá tải DB hay cần session chia sẻ?
- Tác vụ nào chậm, vào thời điểm nào?
- Mục tiêu độ trễ và tải là bao nhiêu?
- Có ràng buộc công nghệ bắt buộc thật không?

Nếu Redis là công nghệ tổ chức **bắt buộc sử dụng**, nó có thể trở thành **ràng buộc kiến trúc**. Nếu không, nên giữ quyền chọn giải pháp cho bước thiết kế và đo lường.

### Tránh đảo ngược quan hệ nhân quả

```mermaid
flowchart LR
    A["Vấn đề trong bối cảnh thực"] --> B["Nhu cầu + mục tiêu"]
    B --> C["Yêu cầu kiểm chứng được"]
    C --> D["Thiết kế và triển khai"]
    D --> E["Đo, kiểm thử, quan sát thực tế"]
    E --> F["Phản hồi và điều chỉnh"]
    F --> B
```

Điểm bắt đầu của một giải pháp tốt thường là **bằng chứng về vấn đề và kết quả mong muốn**, không nhất thiết là công nghệ hấp dẫn nhất.

## 3. Ai là stakeholder, ai là người dùng, ai là người quyết định?

**Stakeholder** là cá nhân/nhóm có lợi ích, bị ảnh hưởng hoặc có thẩm quyền đối với sản phẩm. Không phải mọi stakeholder đều trực tiếp dùng giao diện.

Trong hệ thống đặt lịch:

| Nhóm | Quan tâm chính | Điều có thể bị bỏ sót |
| --- | --- | --- |
| Bệnh nhân | Tìm và giữ chỗ thuận tiện | Thiết bị cũ, chữ nhỏ, mạng yếu |
| Lễ tân | Điều phối thay đổi lịch | Chuyển lịch, xử lý ngoại lệ |
| Bác sĩ | Lịch chính xác, đủ thời gian khám | Slot trùng, lịch bị cập nhật muộn |
| Quản lý phòng khám | Công suất, chi phí vận hành | Báo cáo và quyền phê duyệt |
| Bộ phận an toàn thông tin | Kiểm soát danh tính và dữ liệu | Quyền người dùng, audit |
| Vận hành kỹ thuật | Giám sát, phục hồi, triển khai | Backup, cảnh báo, lỗi tích hợp |
| Đối tác tích hợp | API và hợp đồng dữ liệu | Phiên bản API, retry, consistency |

### Người trả tiền có thể không phải người sử dụng

Một doanh nghiệp mua phần mềm cho nhân viên. Người mua muốn báo cáo quản lý, nhưng người dùng hằng ngày cần thao tác nhanh và rõ. Nếu chỉ phỏng vấn người mua, thiết kế có thể đạt mục tiêu báo cáo nhưng làm quy trình nhân viên chậm hơn.

### Người quyết định và người chịu tác động

Người quản trị có thể quyết định chính sách mật khẩu; người dùng phổ thông chịu tác động của bước đăng nhập. Bộ phận bảo mật có thể muốn session ngắn; bộ phận hỗ trợ cần giảm việc người dùng phải đăng nhập lại quá thường xuyên. Đây là **xung đột yêu cầu hợp lệ** cần được làm rõ và ra quyết định, không phải bên nào “sai”.

### Stakeholder map

Một cách tổ chức hữu ích:

- **Direct users:** người thao tác sản phẩm.
- **Indirect users:** người nhận kết quả/báo cáo hoặc bị ảnh hưởng.
- **Decision makers:** người duyệt ngân sách, phạm vi, mức rủi ro.
- **Domain experts:** người hiểu quy tắc nghiệp vụ.
- **Operational stakeholders:** người chạy, bảo trì, hỗ trợ, giám sát.
- **External stakeholders:** đối tác, nhà cung cấp, cơ quan/quy tắc áp dụng.

Đừng gom tất cả thành một persona tên “User”. Những nhóm khác nhau thường có **mục tiêu và quyền hạn khác nhau**.

## 4. Bối cảnh sử dụng (*context of use*) gồm những gì?

**Bối cảnh sử dụng** là tập điều kiện mà sản phẩm được sử dụng: người dùng, mục tiêu, nhiệm vụ, tài nguyên, môi trường kỹ thuật/vật lý/xã hội và những ràng buộc khác.

Có thể khảo sát theo bộ câu hỏi:

- **Ai?** Trình độ, kinh nghiệm, khả năng tiếp cận, trách nhiệm và quyền.
- **Làm gì?** Tác vụ, tần suất, độ phức tạp, hậu quả nếu sai.
- **Ở đâu?** Văn phòng, nhà, bệnh viện, phương tiện di chuyển, ngoài trời.
- **Khi nào?** Giờ cao điểm, ca trực, khẩn cấp, bị gián đoạn.
- **Bằng gì?** Thiết bị, màn hình, bàn phím, cảm ứng, mạng, hệ điều hành.
- **Với ai/cái gì?** Người phối hợp, hệ thống tích hợp, dữ liệu hoặc quy trình giấy.
- **Điều gì được coi là thành công?** Hoàn tất tác vụ, thời gian, tỷ lệ lỗi, độ tin cậy và mức hài lòng được đo đúng cách.

### Ví dụ: cùng một chức năng, bối cảnh khác nhau

| Bối cảnh | Cách đặt lịch cần chú ý |
| --- | --- |
| Bệnh nhân ngồi ở nhà với Wi-Fi ổn định | Luồng tìm kiếm và xác nhận rõ |
| Người lớn tuổi dùng điện thoại có chữ lớn | Mục tiêu chạm, tương phản, trợ năng |
| Lễ tân ở quầy nhiều khách đang chờ | Thao tác bằng bàn phím, tốc độ, đối chiếu |
| Người dùng trên mạng 3G chập chờn | Loading/retry, không tạo lịch trùng |
| Bác sĩ xem lịch trong ca trực | Thông tin mới, cảnh báo thay đổi, quyền riêng tư |

Yêu cầu “giao diện trực quan” chưa nói được những điều trên. **Bối cảnh chính là phần điều kiện kiểm chứng** của nhiều yêu cầu chất lượng.

### Môi trường không chỉ là thiết bị

Một nhân viên kho dùng tablet với găng tay và ánh sáng mạnh có điều kiện khác người dùng cùng tablet tại bàn làm việc. Một app được sử dụng khi cần thao tác **khẩn cấp**, trong môi trường nhiều tiếng ồn hoặc với khả năng vận động khác nhau, cần những tiêu chí có thể khác.

## 5. Cách viết kịch bản sử dụng từ bối cảnh

Một **usage scenario** mô tả một chủ thể trong tình huống cụ thể đang cố hoàn thành mục tiêu:

```text
Người dùng:
    Bệnh nhân lần đầu, sử dụng điện thoại Android màn hình nhỏ.

Bối cảnh:
    Đi xe buýt, mạng di động gián đoạn, chỉ có 3 phút.

Mục tiêu:
    Đặt cuộc hẹn tại cơ sở gần nhà vào sáng thứ Hai.

Luồng mong đợi:
    Lọc cơ sở -> chọn bác sĩ -> chọn giờ -> xác nhận -> nhận mã hẹn.

Ngoại lệ:
    Mất mạng sau khi nhấn Xác nhận.

Tiêu chí thành công:
    Người dùng xác định được hẹn đã được tạo hay chưa,
    không phải tạo thêm một cuộc hẹn do bấm lại.
```

### Từ scenario sang yêu cầu

- **Chức năng:** tìm slot theo cơ sở/bác sĩ/ngày, tạo và tra cứu trạng thái hẹn.
- **Chất lượng:** giao diện dễ thao tác trên màn hình nhỏ, có tín hiệu đang xử lý.
- **Tính đúng:** không tạo hai lịch do retry trong cùng ý định đặt lịch.
- **Bối cảnh:** mất mạng có thể xảy ra sau khi server đã ghi thành công.
- **Thiết kế tiềm năng:** idempotency key và endpoint truy vấn trạng thái, nhưng quyết định này cần được đánh giá kỹ thuật.

### Kịch bản bất lợi cũng quan trọng

Người dùng không chỉ đi theo “happy path”. Họ có thể đổi ý, quay lại trang trước, đóng trình duyệt, hết phiên đăng nhập, nhập ngày sai hoặc nhấn nút hai lần. Yêu cầu đầy đủ cần mô tả **những tình huống thực sự có khả năng xảy ra**, không chỉ luồng trình diễn thành công.

## 6. Yêu cầu chức năng là gì?

Một **yêu cầu chức năng** chỉ rõ hành vi hoặc dịch vụ mà hệ thống phải cung cấp, phản hồi với đầu vào/sự kiện, thao tác trên dữ liệu, quy tắc xử lý, hoặc tương tác với bên ngoài.

Ví dụ:

> FR-001: Khi một bệnh nhân đã xác thực chọn một slot còn chỗ và xác nhận đặt lịch hợp lệ, hệ thống phải tạo một cuộc hẹn gắn với bệnh nhân, bác sĩ, cơ sở và thời điểm đã chọn; phản hồi phải gồm mã hẹn và trạng thái xác nhận.

Mệnh đề này rõ hơn “Có chức năng đặt lịch”, vì chỉ ra **điều kiện, thao tác, kết quả và dữ liệu**. Nhưng để triển khai và test, còn cần hiểu thế nào là “còn chỗ”, các trạng thái hợp lệ, khi nào được coi là tạo thành công và xử lý cạnh tranh.

### Mô hình đầu vào → xử lý → đầu ra

```mermaid
flowchart LR
    I["Đầu vào + trạng thái hiện tại"] --> R["Quy tắc nghiệp vụ / thuật toán"]
    R --> O["Đầu ra + trạng thái mới"]
    R --> E["Lỗi / ngoại lệ có kiểm soát"]
```

Yêu cầu chức năng nên giúp trả lời:

1. **Trigger:** sự kiện nào bắt đầu hành vi?
2. **Precondition:** điều kiện trước là gì?
3. **Input:** dữ liệu nào được chấp nhận; kiểu và miền giá trị?
4. **Processing rule:** nghiệp vụ tính/quyết định gì?
5. **Output:** phản hồi, thông báo hoặc sản phẩm nào được tạo?
6. **Postcondition:** trạng thái được thay đổi thế nào khi thành công?
7. **Failure behavior:** lỗi đầu vào, cạnh tranh, không đủ quyền, phụ thuộc ngoài có phản hồi gì?

### Hành vi không nhất thiết phải có màn hình

Chức năng có thể là:

- Worker tính tổng chi phí và xuất báo cáo.
- Hệ thống tự động hủy giữ chỗ hết hạn.
- API từ chối yêu cầu không có quyền.
- Tiến trình đồng bộ dữ liệu với đối tác.
- Hệ thống phát sự kiện sau khi transaction commit.

Một danh sách màn hình không đủ mô tả toàn bộ yêu cầu chức năng của sản phẩm.

### Quy tắc nghiệp vụ là thành phần chức năng

“Mỗi bệnh nhân không được có hai lịch hẹn trùng giờ ở cùng dịch vụ” là ràng buộc logic có thể được thực thi bởi chương trình. Nó không đơn thuần là tiêu chí chất lượng “không có bug”; cần mô tả chính xác điều kiện trùng và ngoại lệ.

## 7. Các mức yêu cầu: business → user → system

Một mục tiêu có thể được tinh chỉnh qua nhiều mức:

```text
BR-01 [Business]:
    Giảm thời gian xử lý cuộc gọi đặt lịch và sai sót nhập tay.

UR-01 [User]:
    Bệnh nhân tìm được lịch trống và tự đặt lịch.

FR-01 [System]:
    API trả các slot còn khả dụng theo cơ sở, bác sĩ và ngày.

FR-02 [System]:
    API tạo lịch hẹn nếu slot còn sức chứa tại thời điểm commit.

QR-01 [Quality]:
    95% yêu cầu tìm slot hoàn tất dưới 1,5 giây tại tải thiết kế
    và môi trường thử nghiệm đã xác định.
```

### Vì sao cần nhiều mức?

Nếu đội triển khai FR-01, FR-02 đúng nhưng không giảm được cuộc gọi, cần xem lại **nghiên cứu người dùng, khả năng sử dụng, truyền thông sản phẩm hoặc phạm vi mục tiêu**, chứ không thể chỉ tuyên bố thành công vì hai endpoint hoạt động.

### Không biến mục tiêu thành yêu cầu kỹ thuật mơ hồ

“Tăng hiệu suất” là mục tiêu, không đủ để làm test. “Tạo lịch hẹn với đúng người/giờ/bác sĩ” là chức năng. “p95 dưới ngưỡng” là tiêu chí chất lượng. Các tầng có thể liên kết bằng ID truy vết để không mất lý do của việc xây tính năng.

### Đối tượng chịu trách nhiệm khác nhau

Người phụ trách sản phẩm thường quyết định **giá trị và ưu tiên**; người hiểu domain xác định **quy tắc nghiệp vụ**; kỹ thuật đánh giá **khả thi và cách đo**; QA xây phép kiểm chứng; vận hành xác định **điều kiện thực tế và khả năng phục hồi**. Việc xác nhận yêu cầu nên có người chịu trách nhiệm rõ.

## 8. User story: diễn đạt nhu cầu, không thay đặc tả đầy đủ

Mẫu thường dùng:

> Là một **[vai trò]**, tôi muốn **[hành động/khả năng]**, để **[lợi ích]**.

Ví dụ:

> Là một bệnh nhân, tôi muốn hủy lịch trước thời hạn quy định, để có thể thay đổi kế hoạch và nhường chỗ cho người khác.

Một story tốt giúp nhóm đặt câu hỏi và tạo cuộc hội thoại. Tuy nhiên, story **chưa tự nói hết**:

- Thời hạn hủy tính từ khi nào?
- Được hủy khi đang khám không?
- Có yêu cầu xác thực không?
- Lịch hẹn bị hủy có hoàn tiền không?
- Lễ tân có thể hủy thay bệnh nhân trong trường hợp nào?
- Cần ghi nhận ai đã hủy và lý do gì?

### Story có thể tách thành acceptance criteria

```gherkin
Feature: Hủy lịch hẹn

  Scenario: Bệnh nhân hủy lịch còn đủ thời hạn
    Given bệnh nhân đã đăng nhập
      And lịch hẹn thuộc bệnh nhân
      And lịch đang ở trạng thái CONFIRMED
      And thời điểm hủy còn trước ngưỡng cho phép
    When bệnh nhân yêu cầu hủy lịch
    Then trạng thái lịch chuyển thành CANCELLED
      And slot được giải phóng theo chính sách
      And bệnh nhân nhận xác nhận hủy
```

Đây là cú pháp kiểu **Gherkin**, nhưng vẫn cần định nghĩa cụ thể “ngưỡng cho phép” (ví dụ 12 giờ hay 24 giờ), đồng hồ nguồn, điều kiện cạnh tranh và hành vi khi thông báo thất bại.

### Story không nhất thiết là task lập trình

“Thêm cột `status` vào DB” thường là **công việc triển khai**, còn “Bệnh nhân biết cuộc hẹn đã được xác nhận hay chưa” là nhu cầu/khả năng người dùng. Việc tách hai loại giúp nhóm không mất mục tiêu khi thay đổi cách triển khai.

## 9. Use case: luồng chính và luồng ngoại lệ

**Use case** mô tả tương tác giữa actor và hệ thống để đạt một kết quả có ý nghĩa. Với thao tác đặt lịch:

| Thành phần | Mô tả |
| --- | --- |
| ID | UC-BOOK-01 |
| Actor chính | Bệnh nhân đã xác thực |
| Mục tiêu | Đặt một slot khám còn khả dụng |
| Trigger | Nhấn “Xác nhận đặt lịch” |
| Precondition | Đã chọn cơ sở, dịch vụ, bác sĩ, giờ; credential hợp lệ |
| Luồng chính | Validate input → kiểm khả dụng → tạo lịch → xác nhận |
| Postcondition thành công | Lịch được commit với trạng thái CONFIRMED và mã hẹn duy nhất |
| Ngoại lệ A | Slot vừa hết chỗ → báo không khả dụng, gợi ý chọn slot khác |
| Ngoại lệ B | Session hết hạn → yêu cầu xác thực lại, không tạo lịch |
| Ngoại lệ C | Client timeout sau commit → tra kết quả qua khóa yêu cầu, không tạo trùng |

### Cần mô tả bất biến khi nhiều người dùng cùng thao tác

Giả sử một slot có sức chứa `capacity=1`. Hai bệnh nhân cùng nhấn xác nhận. Nếu cả hai lần tạo lịch đều thành công thì:

\[
\operatorname{confirmedCount}(slot)=2>\operatorname{capacity}(slot)=1.
\]

Đây là **vi phạm bất biến**. Yêu cầu không chỉ “kiểm tra slot trống trước khi ghi”, vì hai request có thể cùng đọc thấy còn 1 chỗ rồi cùng ghi. Phải nêu **điều kiện đúng tại điểm commit**, sau đó kiến trúc chọn transaction/lock/unique constraint hoặc cơ chế phù hợp.

### Use case có thể liên quan nhiều hệ

Một lần đặt lịch có thể qua:

- Client xác thực.
- API kiểm quy tắc.
- Database lưu cuộc hẹn.
- Hàng đợi gửi thông báo.
- Hệ thống lịch của bác sĩ.

Use case cần chỉ rõ **điểm thành công nghiệp vụ** và điều gì là việc theo sau bất đồng bộ. Email chưa tới không nhất thiết khiến transaction tạo lịch thất bại, tùy hợp đồng.

## 10. Quy tắc nghiệp vụ, dữ liệu và mô hình trạng thái

Một yêu cầu chức năng thường chứa những quy tắc cần biểu diễn bằng **logic** và **trạng thái**.

### Quy tắc miền giá trị

```text
duration_minutes ∈ {15, 30, 45, 60}
appointment_start là thời điểm có timezone/UTC convention rõ.
doctor_id phải tham chiếu bác sĩ còn hoạt động tại cơ sở được chọn.
patient_id phải là principal hoặc đại diện hợp pháp được xác thực/ủy quyền.
```

### Quy tắc trạng thái

Một state machine đơn giản:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CONFIRMED: Xác nhận thành công
    PENDING --> EXPIRED: Hết thời hạn giữ
    CONFIRMED --> CANCELLED: Hủy hợp lệ
    CONFIRMED --> CHECKED_IN: Bệnh nhân đến
    CHECKED_IN --> COMPLETED: Khám xong
    CONFIRMED --> NO_SHOW: Qua hạn không đến
```

Từ sơ đồ có thể đặt test:

- Có được chuyển `COMPLETED→CANCELLED` không? Mặc định không nếu policy chưa cho.
- Có được `PENDING→CHECKED_IN` không? Phải xác nhận theo nghiệp vụ.
- Đã hủy rồi nhận retry yêu cầu hủy nữa trả gì?
- Ai có quyền thực hiện từng transition?

### Quy tắc điều kiện logic

Một điều kiện đặt lịch có thể là:

\[
\operatorname{MayBook}(u,s)=
\operatorname{Authenticated}(u)
\land\operatorname{Eligible}(u,s)
\land\operatorname{SlotActive}(s)
\land\operatorname{CapacityAvailable}(s).
\]

Mô hình này hữu ích cho suy luận, nhưng giá trị `CapacityAvailable` phải được đảm bảo **tại điểm cập nhật có hiệu lực**. Một biểu thức logic đúng trên snapshot cũ vẫn có thể gây lỗi concurrency khi triển khai.

### Yêu cầu dữ liệu

Yêu cầu nên xác định:

- Trường cần lưu: `appointment_id`, `patient_id`, `doctor_id`, `start_at`, `status`.
- Ý nghĩa, kiểu, đơn vị, nullability và quan hệ của từng trường.
- Dữ liệu nào mang tính nhạy cảm, retention và quyền truy cập.
- Hệ thống nào là nguồn sự thật (*source of truth*).
- Cần lịch sử thay đổi hay chỉ trạng thái hiện hành.

**Thiết kế bảng DB** là bước sau; trước tiên phải làm rõ **dữ liệu mang nghĩa gì** và điều gì không được sai.

## 11. Yêu cầu giao diện và tích hợp với hệ thống khác

Phần mềm hiếm khi đứng một mình. Nó nhận input từ người dùng và kết nối API, cơ sở dữ liệu, hàng đợi, thiết bị, hệ điều hành hoặc hệ thống đối tác.

### Yêu cầu giao diện bên ngoài

Ví dụ một service đặt lịch tích hợp với hệ thống lịch của phòng khám:

```text
IF-01:
    Hệ thống phải tra danh sách bác sĩ đang hoạt động
    từ dịch vụ danh mục theo hợp đồng phiên bản đã thống nhất.

IF-02:
    Khi tạo lịch hẹn thành công, hệ thống phát một sự kiện
    AppointmentConfirmed với appointment_id và version.

IF-03:
    Khi dịch vụ thông báo không sẵn sàng, lịch đã commit
    vẫn tồn tại, và thông báo được xử lý lại theo chính sách.
```

### Hợp đồng HTTP minh họa

```http
POST /api/appointments
Content-Type: application/json
Authorization: Bearer <token>
Idempotency-Key: <unique-intent-id>

{
  "doctor_id": "D-12",
  "slot_id": "S-250",
  "service_id": "CONSULT"
}
```

Phản hồi khi thành công:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "appointment_id": "A-7001",
  "status": "CONFIRMED"
}
```

Để hợp đồng có thể được kiểm thử đầy đủ, phải bổ sung:

- Các trạng thái lỗi: `400` invalid input, `401` unauthenticated, `403` unauthorized, `409` slot không khả dụng hoặc xung đột.
- Quy tắc response khi yêu cầu được lặp lại cùng idempotency key.
- Thời hạn/giới hạn của token/key, phân quyền và validation.
- Version của API, schema và tương thích.
- Mức độ đảm bảo của việc phát event sau commit.

Đoạn HTTP chỉ là **ví dụ thiết kế**, không tự định nghĩa API production. Mã trạng thái cụ thể phải phù hợp semantics của endpoint và hợp đồng công bố.

### Không nhầm endpoint với nhu cầu

“Có endpoint `POST /appointments`” là mô tả giao diện. “Bệnh nhân có thể đặt một slot hợp lệ mà không vượt sức chứa” là **kết quả chức năng**. Có thể dùng nhiều cách triển khai khác nhau; yêu cầu nên giữ khả năng đo đúng mục tiêu.

## 12. Hành vi lỗi, tình huống biên và ngoại lệ là một phần yêu cầu

Những mô tả chỉ có “khi mọi thứ đúng” thường không đủ để xây phần mềm đáng tin. Hãy nêu những trường hợp đầu vào và trạng thái không bình thường.

### Ví dụ các lớp lỗi

| Tình huống | Phản hồi/hành vi cần xác định |
| --- | --- |
| Thiếu `doctor_id` | Từ chối với lỗi validation có mã rõ |
| `slot_id` không tồn tại | Trả trạng thái không tìm thấy/không khả dụng theo hợp đồng |
| Người dùng chưa xác thực | Không tạo lịch; yêu cầu login |
| Người dùng không có quyền | Không lộ dữ liệu nhạy cảm về slot/bệnh nhân |
| Slot hết chỗ bởi request cạnh tranh | Chỉ một thao tác hợp lệ thành công theo capacity |
| Client gửi lại cùng yêu cầu | Trả kết quả trước hoặc trạng thái phù hợp, không tạo trùng |
| Database không sẵn sàng | Không báo “đã tạo” nếu chưa xác định commit |
| Hệ thống gửi SMS lỗi sau commit | Không tự làm mất lịch; retry/giám sát theo policy |
| Clock hệ thống lệch | Không tự tính sai deadline hủy theo quy ước thời gian |

### Cùng một lỗi, nhiều trạng thái có thể xảy ra

Ví dụ client timeout sau khi gửi yêu cầu tạo lịch:

```text
Client thấy: không có response đúng hạn.

Server thực tế có thể:
    - Chưa nhận request.
    - Nhận nhưng reject trước commit.
    - Commit thành công nhưng response bị mất.
```

Nếu đặc tả nói “timeout thì tạo lại lịch mới”, hệ thống có thể tạo **hai cuộc hẹn**. Một yêu cầu chức năng cần nói rõ **cách nhận diện cùng một ý định** và truy vấn kết quả trước đó.

### Negative requirements

Một số yêu cầu mô tả điều hệ thống **không được làm**:

> FR-NEG-01: Hệ thống không được xác nhận hơn một lịch hẹn cho cùng slot có sức chứa 1, kể cả khi có nhiều yêu cầu đặt đồng thời.

> FR-NEG-02: Hệ thống không được trả thông tin bệnh nhân khác tenant cho người dùng không có quyền.

Những mệnh đề **phủ định** rất quan trọng; chúng thường chính là **bất biến cần bảo vệ**, và có thể biến thành kiểm thử đồng thời, kiểm thử quyền và property-based test.

## 13. Viết yêu cầu rõ bằng mẫu có điều kiện

Từ “Hệ thống phải…” dễ viết nhưng vẫn có thể mơ hồ. Có thể sử dụng cách diễn đạt theo **sự kiện/điều kiện**, gần với những mẫu thường dùng trong kỹ thuật yêu cầu:

| Loại | Mẫu diễn đạt |
| --- | --- |
| Mọi lúc | Hệ thống phải … |
| Khi sự kiện xảy ra | Khi [trigger], hệ thống phải [response] |
| Trong trạng thái | Trong khi [state], hệ thống phải [behavior] |
| Nếu điều kiện đúng | Nếu [condition], hệ thống phải [behavior] |
| Chức năng tùy chọn | Khi [feature enabled], hệ thống phải [behavior] |
| Theo trình tự | Sau [event], hệ thống phải [behavior] |

### So sánh câu mơ hồ và câu kiểm chứng được

| Câu ban đầu | Câu được làm rõ |
| --- | --- |
| “Hệ thống nên nhanh” | “Ở tải T và môi trường E, p95 tìm slot dưới 1,5 s trong cửa sổ đo W” |
| “App phải dễ dùng” | “Ít nhất 85% người dùng mục tiêu hoàn thành tác vụ X mà không cần trợ giúp trong bài test Y” |
| “Lưu dữ liệu an toàn” | “User không có quyền đọc hồ sơ R bị từ chối ở API; các lần truy cập nhạy cảm được audit theo chính sách Z” |
| “Thông báo lịch hẹn” | “Sau commit một lịch mới, tạo yêu cầu gửi thông báo với ID và trạng thái theo workflow” |
| “Không mất dữ liệu” | “Sau một sự cố thuộc failure model F, RPO tối đa 5 phút và RTO tối đa 30 phút” |

Các số 85%, 5 phút, 30 phút chỉ là **giả định minh họa** để chỉ hình thức đo, không phải khuyến nghị mặc định.

### Tránh đồng nhất “shall” với tính kiểm chứng

Thêm từ `must` hay `shall` không làm câu “The system shall be user-friendly” trở nên có thể kiểm thử. Phải có **điều kiện, kết quả, mức đo và phương pháp xác nhận**.

### Một yêu cầu nên có một ý chính

Câu:

> “Hệ thống phải cho đăng nhập, xuất báo cáo, chạy nhanh, gửi email, bảo mật, và hỗ trợ tất cả thiết bị.”

chứa quá nhiều cam kết khác loại. Tách thành từng requirement ID để có:

- Người sở hữu và ưu tiên riêng.
- Kiểm thử và bằng chứng riêng.
- Thảo luận tradeoff riêng.
- Truy vết tác động thay đổi.

## 14. Yêu cầu chất lượng là gì?

**Yêu cầu chất lượng** mô tả những thuộc tính mà hệ thống cần đạt khi thực hiện chức năng trong điều kiện nhất định: hiệu năng, độ tin cậy, mức sẵn sàng, khả năng sử dụng, bảo mật, tương thích, khả năng bảo trì, portability, khả năng quan sát và những phẩm chất khác theo mô hình chất lượng được áp dụng.

Các nhóm trên tương ứng với những chủ đề thường xuất hiện trong mô hình chất lượng sản phẩm phần mềm như **ISO/IEC 25010**, nhưng **không nên dùng tên nhóm làm thay tiêu chí đo**, cũng không mặc định tất cả tài liệu/phiên bản tiêu chuẩn có cùng tên phân loại.

### Hai chiều của một chức năng

Chức năng:

> “Hệ thống cho phép người dùng tìm slot còn trống.”

Chất lượng:

> “Tại tối đa 500 người dùng đồng thời theo workload W, p95 thời gian trả kết quả tìm slot từ API dưới 1,5 giây, không quá 1% request thất bại vì lỗi server, trong môi trường kiểm thử E.”

Một hệ thống có thể **thực hiện chức năng đúng** nhưng trả kết quả sau 30 giây, khiến người dùng bỏ cuộc. Ngược lại, phản hồi trong 50 ms nhưng trả slot sai là **sai chức năng**.

### Chất lượng không nhất thiết là “phi chức năng” tuyệt đối

Đôi khi người ta gọi chung là *non-functional requirements (NFR)*. Thuật ngữ tiện lợi nhưng có thể gây hiểu lầm:

- “Có chức năng đăng nhập” là hành vi chức năng.
- “Mọi thao tác quản trị phải được xác thực bổ sung” vừa chứa hành vi kiểm soát vừa phục vụ **security quality**.
- “Ghi audit mỗi lần thay đổi quyền” là một chức năng có liên quan bảo mật/khả năng kiểm toán.

Hãy phân loại theo **mục đích và cách kiểm chứng**, đừng dành thời gian tranh luận rằng yêu cầu thuộc đúng một hộp duy nhất.

## 15. Những nhóm chất lượng cần cân nhắc

| Thuộc tính | Câu hỏi chính | Ví dụ điều kiện đo |
| --- | --- | --- |
| **Hiệu năng** | Tốc độ, thông lượng, tài nguyên | p95 latency ở 500 concurrent users |
| **Khả năng mở rộng** | Khi tải tăng, hệ có giữ được mức dịch vụ? | Tăng từ 100 lên 1000 request/s trong cấu hình cho phép |
| **Khả dụng/sẵn sàng** | Có thể phục vụ khi cần? | Tỷ lệ phút phục vụ trong một kỳ báo cáo |
| **Độ tin cậy** | Có tiếp tục đúng khi lỗi xảy ra? | Số giao dịch thất bại/vi phạm bất biến |
| **Khôi phục** | Mất bao lâu để hoạt động lại, mất bao nhiêu dữ liệu? | RTO/RPO với failure model rõ |
| **Bảo mật** | Chống truy cập/sửa trái phép? | Kiểm thử BOLA, MFA, quyền theo tenant |
| **Quyền riêng tư** | Dữ liệu được thu/lưu/chia sẻ đúng mục đích? | Chính sách minimization/retention |
| **Khả năng sử dụng** | Người mục tiêu hoàn thành việc hiệu quả? | Task success rate và lỗi thao tác |
| **Khả năng tiếp cận** | Người có khả năng khác nhau sử dụng được? | Test keyboard, screen reader, tương phản |
| **Tương thích/tích hợp** | Hệ khác có kết nối/trao đổi được? | Contract tests giữa phiên bản API |
| **Khả năng bảo trì** | Có sửa và đánh giá tác động thay đổi được? | Modular tests, đo lead time/change failure |
| **Khả năng kiểm thử** | Có xác minh được trạng thái/hành vi? | Interface quan sát, deterministic test hooks |
| **Portability** | Chạy trên môi trường mục tiêu? | Matrix OS/browser/device được xác định |
| **Khả năng quan sát** | Điều tra lỗi và chất lượng thế nào? | Logs/metrics/traces không lộ secret |

### Tính khả dụng không đồng nghĩa dễ dùng

Trong tiếng Việt, “khả dụng” đôi khi được dùng cho **availability** (hệ thống sẵn sàng phục vụ), còn “khả năng sử dụng” cho **usability** (dễ hoàn thành tác vụ). Nên ghi rõ thuật ngữ tiếng Anh khi có nguy cơ nhầm.

### Chất lượng phụ thuộc phạm vi vận hành

“99,9% uptime” có thể được đo ở load balancer, API health, hoặc **giao dịch đặt lịch thành công**; ba kết quả không tự giống nhau. Muốn nghiệm thu, phải quy định **đơn vị đo, điểm đo, kỳ đo, các loại lỗi và các khoảng loại trừ nếu có**.

## 16. Yêu cầu hiệu năng: độ trễ, thông lượng, tải và tài nguyên

**Hiệu năng** không phải một giá trị duy nhất. Ít nhất cần phân biệt:

- **Latency/response time:** một request hoàn tất mất bao lâu theo điểm đo.
- **Throughput:** có bao nhiêu thao tác hoàn tất trong một đơn vị thời gian.
- **Concurrency:** bao nhiêu công việc/người dùng/request đồng thời hoạt động.
- **Resource utilization:** CPU, RAM, disk I/O, network bandwidth, connection, pool.
- **Tail latency:** những request chậm ở phần đuôi phân phối, như p95/p99.
- **Error rate:** tỷ lệ request không đạt tiêu chí thành công.

### Ví dụ yêu cầu rõ

> QR-PERF-01: Với dữ liệu 100.000 bác sĩ/slot giả lập theo bộ thử D, 500 client đồng thời thực hiện hỗn hợp 80% tìm slot, 15% xem lịch và 5% đặt lịch, API tìm slot phải có p95 thời gian từ khi gateway nhận request đến lúc gửi xong response dưới 1,5 giây trong phép thử tải 30 phút trên hạ tầng cấu hình E; server error rate dưới 1%.

Điều cần thống nhất thêm:

- 500 **client đồng thời** không có nghĩa tự động bằng 500 request/s.
- “Tìm slot” có phân trang/lọc thế nào?
- Test dữ liệu đã được warm cache hay cold cache?
- Kết nối tới DB/đối tác có đang giả lập hay thật?
- Có tính thời gian chờ ở browser/mạng người dùng không?
- Một request báo `404` vì không tìm thấy dữ liệu có được tính là error của hệ thống không?

### p95 không phải thời gian lớn nhất

Nếu có 100 request, p95 xấp xỉ vị trí mà 95% thời lượng không vượt mức tương ứng theo quy ước percentile được dùng. Nó **không nói** request chậm nhất chỉ 1,5 s. Vì vậy ứng dụng có deadline nghiêm ngặt có thể cần thêm **giới hạn timeout/max hoặc phần trăm vượt ngưỡng**.

### Quan hệ tải–thời gian–hệ đang xử lý

Trong mô hình ổn định với điều kiện của **Little's Law**, số công việc trung bình trong hệ:

\[
L=\lambda W,
\]

trong đó `L` là số công việc trung bình, `\lambda` là throughput arrival/completion dài hạn (công việc/giây), `W` là thời gian trung bình công việc nằm trong hệ (giây).

Ví dụ nếu hệ xử lý 100 request/s và mỗi request nằm trong hệ trung bình 0,2 s:

\[
L=100\times0.2=20\ \text{request trung bình}.
\]

Đây là công cụ ước lượng **dưới các giả định phù hợp**, không phải công thức bảo đảm từ “100 user” ra latency. Queue, tải biến động và lỗi làm số liệu thực khác.

### Không chọn ngưỡng chỉ vì số tròn

Ngưỡng 1 giây hay 2 giây nên dựa trên **tác vụ, kỳ vọng người dùng, mức cạnh tranh, dữ liệu đo thực tế và chi phí đạt mục tiêu**. Các request thao tác khẩn cấp, tính tiền hay xử lý batch có kỳ vọng khác nhau.

## 17. Phân biệt SLI, SLO, SLA và error budget

Khi mô tả chất lượng vận hành, các khái niệm thường gặp:

- **SLI (Service Level Indicator):** chỉ số đo một khía cạnh dịch vụ.
- **SLO (Service Level Objective):** mục tiêu định lượng trên SLI trong phạm vi/kỳ xác định.
- **SLA (Service Level Agreement):** thỏa thuận dịch vụ có cam kết và hậu quả khi không đạt theo hợp đồng.
- **Error budget:** phần mức không đạt được cho phép theo một mục tiêu SLO và kỳ đo, dùng để cân bằng thay đổi và độ tin cậy.

### Ví dụ SLO

SLI:

\[
\text{availability}=
\frac{\text{số lượt đặt lịch hợp lệ được xử lý thành công}}
{\text{tổng lượt đặt lịch hợp lệ trong phạm vi đo}}.
\]

SLO minh họa:

> Trong mỗi chu kỳ 30 ngày, ít nhất 99,9% lượt đặt lịch hợp lệ gửi tới endpoint trong giờ phục vụ, theo định nghĩa đo M, phải nhận được kết quả hợp lệ trong thời gian tối đa T.

Nếu SLO là 99,9%, error budget theo **tỷ lệ** là:

\[
1-0.999=0.001=0.1\%.
\]

Với 1.000.000 lượt yêu cầu thuộc mẫu đo, budget tương ứng khoảng **1.000 lượt không đạt**. Điều này chỉ có nghĩa theo **định nghĩa mẫu đo và mục tiêu**, không tự cam kết chính xác một nghìn lỗi sẽ được chấp nhận về nghiệp vụ.

### Availability kiểu “thời gian uptime”

Nếu giả định một kỳ 30 ngày liên tục, 99,9% thời gian khả dụng tương ứng ngân sách gián đoạn:

\[
30\times24\times60\times0.001=43.2\ \text{phút}.
\]

Nhưng **43,2 phút không có ý nghĩa** nếu yêu cầu thực tế đo theo tỷ lệ giao dịch thành công, loại trừ bảo trì, hoặc chỉ có lịch làm việc nhất định. Hãy ghi đúng đơn vị và cách đo.

### Không lấy SLO làm thay thiết kế nghiệp vụ

Một hệ đặt vé có thể đạt 99,99% availability nhưng bán vượt một chỗ cuối. Độ tin cậy vận hành không thay bất biến **không overbooking**. Chất lượng tốt cần đi cùng **tính đúng chức năng**.

## 18. Độ tin cậy, khôi phục và tính đúng sau sự cố

**Reliability** quan tâm khả năng tiếp tục cung cấp hành vi đúng dưới điều kiện và thời gian được xét; **recoverability** quan tâm khả năng quay lại hoạt động sau lỗi. Chúng liên quan nhưng không đồng nghĩa.

### Các chỉ số cần định nghĩa

- **MTTR:** thời gian phục hồi trung bình theo cách đo đã chọn.
- **RTO (Recovery Time Objective):** mục tiêu thời gian để khôi phục dịch vụ tới mức đã thỏa thuận sau sự cố.
- **RPO (Recovery Point Objective):** mục tiêu mức dữ liệu có thể mất, thường biểu diễn theo thời gian so với thời điểm sự cố trong một kịch bản.
- **Failure rate:** tỷ lệ lỗi theo sự kiện, request hoặc thời gian.
- **Integrity invariants:** điều kiện nghiệp vụ không được vi phạm, như tổng số ghế bán không vượt số ghế thật.

### Một kịch bản rõ

> QR-REC-01: Với sự cố mất hoàn toàn một node ứng dụng đơn lẻ trong cụm N, hệ phải tiếp tục phục vụ yêu cầu đọc trong tối đa 30 giây, không mất các giao dịch đã được DB xác nhận commit, theo failure model và cấu hình E.

Khác với:

> “Hệ thống phải hoạt động liên tục trong mọi trường hợp.”

Mệnh đề thứ hai gần như không có giới hạn vật lý/rủi ro để nghiệm thu. Cần nói rõ **sự cố nào nằm trong phạm vi**, mức phục vụ bị giảm có chấp nhận không, điều gì được coi là phục hồi.

### Đồng bộ dữ liệu và kết quả “không rõ”

Một client timeout sau khi gửi thao tác thanh toán không thể kết luận server đã rollback. Yêu cầu cần quy định **idempotency**, trạng thái truy vấn và reconciliation. “Không làm mất giao dịch” phải có một **định nghĩa commit/durability**, không chỉ một nút “Thử lại”.

### Backup chưa phải khả năng phục hồi

Có file backup không chứng minh restore sẽ thành công. Nếu yêu cầu RTO là 30 phút, phải **thử quy trình phục hồi** với dung lượng dữ liệu, quyền truy cập, khóa mã hóa và cơ sở hạ tầng đủ gần thực tế.

### Độ tin cậy và thiết kế trạng thái

Mỗi bước nghiệp vụ nên có trạng thái rõ:

```text
PENDING -> CONFIRMED -> COMPLETED
        -> CANCELLED

UNKNOWN/RETRYING là trạng thái xử lý kỹ thuật cần có hợp đồng riêng,
không nên tự quy thành FAILED khi server chưa trả lời.
```

Việc mô hình hóa trạng thái là cầu nối từ **yêu cầu chức năng** sang **độ tin cậy**.

## 19. Bảo mật và quyền riêng tư phải có yêu cầu kiểm chứng được

“Hệ thống phải bảo mật” không xác định **tài sản, đối thủ, khả năng, quyền và biện pháp kiểm chứng**.

### Từ bối cảnh tới threat model

Với ứng dụng đặt lịch:

- **Tài sản:** thông tin bệnh nhân, thông tin cuộc hẹn, credential, lịch bác sĩ.
- **Chủ thể:** bệnh nhân, lễ tân, bác sĩ, admin, service tích hợp.
- **Ranh giới tin cậy:** browser, API, dịch vụ nội bộ, DB, thông báo.
- **Rủi ro:** user A đọc lịch user B, session bị đánh cắp, nhân viên xem vượt quyền, thông báo gửi sai người.

### Ví dụ yêu cầu

```text
QR-SEC-01:
    Mọi API đọc/sửa cuộc hẹn phải xác thực request và kiểm tra
    quyền theo principal, action, resource và tenant ở server.

FR-SEC-02:
    Hệ thống phải ghi audit khi quyền truy cập dữ liệu bệnh nhân
    được cấp, từ chối hoặc thay đổi theo taxonomy đã định.

QR-SEC-03:
    Secret như password, session cookie, access token
    không được xuất vào application logs theo chính sách logging.
```

Các yêu cầu trên cần thêm **test matrix, scope và policy** nhưng ít nhất đã chỉ được hành vi/rủi ro phải kiểm tra.

### Quyền riêng tư không phải chỉ mã hóa

Privacy còn liên quan:

- Dữ liệu được thu vì mục đích gì.
- Ai được xem/ghi/chia sẻ và theo điều kiện nào.
- Thời hạn lưu và quy trình xóa/ẩn danh.
- Giới hạn thông tin trong export/log/backup.
- Dữ liệu có rời quốc gia/tổ chức/tenant không.
- Người dùng được cung cấp quyền và thông tin gì theo quy định áp dụng.

Mã hóa bảo vệ một số khía cạnh **bí mật và toàn vẹn**, nhưng không tự sửa việc thu quá nhiều dữ liệu hoặc cấp quyền đọc sai.

### Ràng buộc pháp lý không nên tự đoán

Nếu sản phẩm xử lý dữ liệu y tế/tài chính hoặc người dùng ở nhiều quốc gia, nhóm cần chuyên gia pháp chế/bảo mật xác định **quy định áp dụng và bằng chứng tuân thủ**. Không ghi “tuân thủ tất cả luật” làm acceptance criterion; hãy chuyển thành những nghĩa vụ, điều kiện kiểm chứng và người chịu trách nhiệm cụ thể.

## 20. Usability: đo khả năng hoàn thành tác vụ, không chỉ vẻ đẹp giao diện

Một hệ thống có thể đẹp và thống nhất màu sắc, nhưng người dùng vẫn không biết nút nào cần nhấn. **Usability** quan tâm mức người dùng mục tiêu hoàn thành nhiệm vụ có hiệu quả, hiệu suất và mức hài lòng như thế nào **trong bối cảnh xác định**.

### Ví dụ kịch bản kiểm thử

> QR-USE-01: Trong nghiên cứu usability có ít nhất 20 người đại diện nhóm bệnh nhân lần đầu sử dụng smartphone ở điều kiện thử U, ít nhất 85% hoàn thành tác vụ “tìm slot và đặt một lịch hợp lệ” mà không cần hướng dẫn từng bước trong tối đa 5 phút; nhóm nghiên cứu ghi nhận lỗi thao tác, điểm bị mắc và mức tự tin.

Con số **20, 85%, 5 phút** chỉ minh họa một yêu cầu có thể đo. Để dùng thực tế cần xem **độ tin cậy của mẫu**, cách chọn đối tượng, nhiệm vụ và rủi ro sản phẩm.

### Ba kiểu số liệu

| Loại đo | Ví dụ | Hạn chế |
| --- | --- | --- |
| **Effectiveness** | Tỷ lệ hoàn thành đúng tác vụ | Cần định nghĩa “hoàn thành” |
| **Efficiency** | Thời gian/số thao tác để hoàn thành | Phụ thuộc người dùng và thiết bị |
| **Satisfaction** | Đánh giá mức dễ hiểu, mức tin tưởng | Có tính chủ quan, cần dùng thang và cách hỏi phù hợp |

### Không chỉ hỏi “Bạn có thích giao diện này không?”

Người dùng có thể nói thích nhưng vẫn không tìm được nút hủy lịch. Quan sát tác vụ thực tế, thời gian, lỗi và phỏng vấn sau nhiệm vụ thường có ích hơn một câu hỏi cảm nhận đơn lẻ.

### Error prevention và recovery

Một yêu cầu usability có thể là:

- Hiển thị rõ bác sĩ, cơ sở, ngày giờ trước xác nhận.
- Cảnh báo khi người dùng sắp hủy lịch không hoàn tiền.
- Khi mạng lỗi, nói rõ dữ liệu đã/đang/chưa được lưu hay còn chưa biết.
- Sau lỗi nhập trường, giữ lại những trường hợp lệ, tránh bắt nhập lại tất cả.
- Cung cấp khả năng quay lại/sửa nếu workflow cho phép.

Usability liên hệ chặt với **yêu cầu chức năng và tính đúng dữ liệu**, không phải lớp trang trí sau cùng.

## 21. Accessibility: bối cảnh gồm người dùng có khả năng khác nhau

**Accessibility (khả năng tiếp cận)** là khả năng người có những nhu cầu/khả năng khác nhau sử dụng được sản phẩm, bao gồm người dùng bàn phím, trình đọc màn hình, độ tương phản khác nhau, thiết bị hỗ trợ và tình huống hạn chế tạm thời.

### Ví dụ một form đặt lịch

Yêu cầu có thể bao gồm:

- Có **nhãn chương trình** đúng cho trường nhập liệu.
- Điều khiển có thể thao tác bằng bàn phím, thứ tự focus hợp lý.
- Trạng thái lỗi/tiến trình được thông báo theo cách công nghệ hỗ trợ có thể nhận biết.
- Kích thước mục tiêu chạm đáp ứng tiêu chí đã chọn.
- Không dùng **màu sắc đơn lẻ** để biểu đạt trạng thái đã đặt/chưa đặt.
- Cung cấp thông tin thời hạn và các giới hạn thời gian theo chính sách khả năng tiếp cận.

### Ví dụ yêu cầu được chỉ rõ tiêu chuẩn

> QR-ACC-01: Những màn hình thuộc luồng đặt/hủy lịch trong danh sách S phải được đánh giá theo tập tiêu chí WCAG, phiên bản và mức tuân thủ đã thống nhất cho sản phẩm; các kiểm thử bàn phím và screen-reader theo matrix M phải đạt trước phát hành.

Không nên ghi “tương thích 100% mọi công nghệ hỗ trợ”, vì điều kiện này khó định nghĩa và kiểm thử. Cần danh sách **platform/browser/assistive technology/phiên bản** cùng tiêu chí áp dụng, không nhầm kiểm tra tự động với đánh giá tiếp cận đầy đủ.

### Accessibility hỗ trợ nhiều bối cảnh khác

Tương phản tốt giúp người dùng ngoài trời nắng; thao tác bàn phím thuận tiện cho lễ tân xử lý liên tục; thông báo lỗi rõ ràng giúp người dùng đang mệt hoặc bị phân tâm. Vì vậy khả năng tiếp cận thường có ích vượt ra ngoài một nhóm người nhất định.

## 22. Compatibility, portability, maintainability và testability

Không phải mọi thuộc tính chất lượng đều nhìn thấy ngay trên màn hình.

### Compatibility và interoperability

Hệ thống có thể cần làm việc với:

- Nhiều trình duyệt và hệ điều hành.
- API đối tác có phiên bản khác nhau.
- Thiết bị máy quét hoặc máy in hóa đơn.
- Hệ thống quản lý bệnh án, thanh toán, lịch khám.

Ví dụ:

> QR-COMP-01: API tạo lịch phải tương thích với consumer phiên bản V1 và V2 trong khoảng nâng cấp 30 ngày, theo contract tests đã công bố; một thay đổi schema phá vỡ khả năng giải mã phải có version/migration được phê duyệt.

### Portability

Nếu phần mềm phải chạy trên Windows/Linux hoặc trên thiết bị Android/iOS trong danh sách xác định, cần ghi **phiên bản hỗ trợ**, dependency phần cứng, mạng và môi trường. “Chạy trên mọi thiết bị” không thể nghiệm thu.

### Maintainability

Khả năng bảo trì là khả năng hiểu, sửa, kiểm tra và triển khai thay đổi với rủi ro/chi phí hợp lý. Yêu cầu như:

> “Nhóm phải thay đổi quy tắc thời hạn hủy lịch bằng cấu hình đã kiểm soát, không cần sửa trực tiếp mã nguồn ở nhiều dịch vụ, và thay đổi phải có test xác nhận.”

cụ thể hơn “code sạch”. Tuy nhiên việc chọn module/class/config chính xác thường là **giải pháp thiết kế**, cần được thảo luận với nhóm kỹ thuật.

### Testability

Một hệ thống có thể rất khó test nếu:

- Không có cách tạo dữ liệu/định danh test riêng.
- Phụ thuộc thời gian thật không điều khiển được.
- Không thể giả lập lỗi mạng/tải.
- Không có trạng thái/trace để xác nhận kết quả.
- Mọi logic nằm trong một endpoint không tách được.

Yêu cầu về khả năng kiểm thử có thể gồm **contract test environment, seed dữ liệu, fault injection và timestamp abstraction**, với ranh giới không làm suy yếu môi trường production.

## 23. Quan sát, vận hành và khả năng hỗ trợ người dùng

Một tính năng thường không được coi là hoàn tất nếu vận hành không thể **phát hiện và điều tra** khi nó thất bại trên production.

### Observability

Ba nhóm tín hiệu thường dùng:

- **Metrics:** tỷ lệ thành công, latency, queue depth, DB pool, số lịch đặt/hủy.
- **Logs:** sự kiện có cấu trúc, mã lỗi, context cần thiết.
- **Traces:** chuỗi hoạt động của một request qua các dịch vụ.

Không nên bắt hệ thống log toàn bộ request/response có chứa dữ liệu bệnh nhân hoặc credential. Cần **data minimization, quyền xem log, retention và correlation IDs**.

### Một yêu cầu quan sát được

> QR-OPS-01: Khi tỷ lệ tạo lịch lỗi do server vượt 2% trong cửa sổ 5 phút theo công thức SLI đã định, hệ giám sát phát cảnh báo tới nhóm trực với dashboard hiển thị request rate, error reason, latency và dependency status; event không chứa dữ liệu bệnh nhân nguyên văn.

Khi vận hành thực tế cần tránh nhầm **thiếu dữ liệu giám sát** với **hệ thống khỏe**: collector có thể hỏng, dữ liệu đến chậm, clock giữa server lệch.

### Supportability

Bộ phận hỗ trợ cần được phép tra cứu trạng thái hẹn theo ID và phạm vi ủy quyền, nhưng không nhất thiết được đọc toàn bộ dữ liệu sức khỏe. Yêu cầu hỗ trợ cần có **công cụ điều tra, quy trình escalation, quyền giới hạn và audit**, thay vì cấp quyền admin chung.

### Triển khai và rollback

Đưa tính năng mới lên production có thể cần:

- Health checks có ý nghĩa nghiệp vụ, không chỉ port mở.
- Database migration tương thích hai phiên bản.
- Feature flag và rollback được kiểm chứng.
- Giới hạn tác động khi một dependency gặp lỗi.
- Backup/restore theo policy.

Đây là **yêu cầu vận hành/chất lượng**, không nhất thiết là user story người dùng cuối.

## 24. Yêu cầu dữ liệu: đúng nghĩa, đúng phạm vi và đúng thời điểm

Một yêu cầu có thể liên quan đến dữ liệu mà không nói rõ schema. Ví dụ “hệ thống lưu ngày khám” chưa nói:

- Ngày giờ thuộc **timezone** nào?
- Bác sĩ ở cơ sở khác giờ địa phương có thể tạo lịch?
- Có dùng ngày theo cơ sở, bệnh nhân hay UTC?
- Khi lịch đổi giờ, cần giữ lịch sử hay chỉ trạng thái mới?
- Sau bao lâu được xóa dữ liệu?
- Ai được đọc thông tin bệnh nhân?

### Tách bốn trách nhiệm

| Trách nhiệm | Câu hỏi |
| --- | --- |
| **Data definition** | Field có ý nghĩa và đơn vị nào? |
| **Integrity** | Bất biến nào không được sai? |
| **Access/privacy** | Principal nào có thể xem/sửa và giữ dữ liệu bao lâu? |
| **Consistency/freshness** | Người dùng nhìn thấy bản nào, trễ tối đa bao lâu? |

### Ví dụ tính đúng timestamp

```json
{
  "appointment_id": "A-7001",
  "start_at": "2026-12-07T09:00:00+07:00",
  "clinic_timezone": "Asia/Ho_Chi_Minh",
  "status": "CONFIRMED"
}
```

Ví dụ có timestamp kèm offset và vùng thời gian của cơ sở. Vùng thời gian dạng tên có thể hữu ích cho lịch tương lai và quy tắc lịch, nhưng phải thống nhất **hợp đồng serialize, quy tắc chuyển múi giờ và nguồn dữ liệu timezone**; một offset tại một thời điểm không tự mô tả mọi quy tắc DST trong tương lai ở mọi khu vực.

### Dữ liệu cũ không phải lỗi parser

Replica ở hệ phân tán có thể trả trạng thái `PENDING` trong khi primary đã `CONFIRMED`. Nếu yêu cầu UI **đọc sau ghi thấy kết quả của chính mình**, cần một session guarantee, đọc từ nguồn phù hợp hoặc chờ tới phiên bản đã commit. Đây là **quality requirement về độ mới/consistency**, không chỉ kiểu field trong JSON.

### Xóa hoặc sửa dữ liệu cũng là chức năng

“Cho người dùng yêu cầu xóa tài khoản” cần định nghĩa dữ liệu nào bị xóa, dữ liệu nào phải giữ vì nghĩa vụ chính đáng, thời hạn xử lý, hệ thống backup/log và cách xác nhận kết quả. Chỉ xóa hàng `users` trong DB chưa chắc đáp ứng toàn bộ yêu cầu.

## 25. Bối cảnh thực tế: mạng yếu, ngoại tuyến, thiết bị hạn chế và người dùng bị gián đoạn

Bối cảnh sử dụng còn ảnh hưởng đến những yêu cầu **không thấy ở mô hình tác vụ bình thường**.

### Mạng không đáng tin

Một app phục vụ bác sĩ tại vùng mạng yếu có thể bị mất kết nối khi đang lưu ghi chú. Cần định nghĩa:

- Khi nào hiển thị “Đã lưu”?
- Có lưu bản nháp cục bộ không? Bản nháp có chứa dữ liệu nhạy cảm không?
- Khi kết nối lại, app đồng bộ bằng thứ tự nào?
- Nếu người khác sửa cùng hồ sơ trong lúc offline, xung đột được xử lý thế nào?
- Có thể kiểm tra người dùng còn quyền sửa tại lúc sync không?

Không nên viết “hoạt động offline” như một yêu cầu duy nhất: **chức năng nào hoạt động, dữ liệu nào được lưu, hạn lưu, cách đồng bộ, bảo vệ và phục hồi** cần được mô tả.

### Thiết bị giới hạn

Một máy tính bảng cũ có:

- RAM/CPU thấp.
- Dung lượng lưu trữ gần đầy.
- Pin yếu.
- Màn hình nhỏ hoặc độ phân giải khác.
- Hệ điều hành/công cụ hỗ trợ khác phiên bản.

Một yêu cầu như “app nhẹ” phải thay bằng **ma trận thiết bị hỗ trợ**, thao tác đo, giới hạn bộ nhớ/dung lượng/battery impact khi có khả năng đo phù hợp.

### Bối cảnh con người

Người dùng có thể bị gián đoạn bởi cuộc gọi, phải rời màn hình để lấy tài liệu, hoặc chuyển thiết bị giữa chừng. Yêu cầu giữ trạng thái tác vụ và thời hạn session phải cân bằng **usability với privacy/security**.

### Chênh lệch giờ và văn hóa

Ứng dụng đa ngôn ngữ/địa phương cần quan tâm:

- Bản dịch đủ chỗ trên màn hình.
- Định dạng số, tiền tệ, ngày giờ và địa chỉ.
- Quy ước số điện thoại.
- Múi giờ, lịch nghỉ và ngày theo địa phương.
- Nội dung trợ giúp phù hợp người dùng.

Không được nhầm việc **dịch chuỗi UI** với việc đã đáp ứng toàn bộ yêu cầu **localization/internationalization**.

## 26. Nghiên cứu và khai thác yêu cầu (*elicitation*)

Nhu cầu hiếm khi nằm sẵn trong một tài liệu hoàn chỉnh. Cần phương pháp thu thập bằng chứng từ nhiều nguồn.

| Phương pháp | Hữu ích để tìm gì? | Rủi ro hoặc giới hạn |
| --- | --- | --- |
| **Phỏng vấn** | Mục tiêu, nỗi đau, ngoại lệ nghiệp vụ | Người trả lời có thể nhớ sai/quên trường hợp hiếm |
| **Quan sát tác vụ tại chỗ** | Quy trình thực, gián đoạn, workaround | Có hiệu ứng người bị quan sát |
| **Workshop liên vai trò** | Mâu thuẫn, luồng xuyên nhóm | Người có thẩm quyền có thể lấn át người dùng |
| **Khảo sát** | Mẫu xu hướng rộng | Câu hỏi dẫn dắt hoặc mẫu không đại diện |
| **Phân tích log/số liệu** | Điểm rơi, hành vi hiện tại | Dữ liệu có thể thiếu nguyên nhân và bias |
| **Prototype/usability test** | Người dùng hiểu gì, thao tác được không | Prototype không chứng minh kiến trúc production |
| **Phân tích tài liệu/quy trình cũ** | Quy tắc và tích hợp hiện có | Tài liệu có thể lạc hậu |
| **Phân tích sự cố/support tickets** | Những lỗi và ngoại lệ thực tế | Tập trung quá mức vào nhóm gặp lỗi và có báo cáo |

### Một cuộc phỏng vấn hiệu quả

Thay vì:

> “Bạn muốn có nút Hủy lịch đúng không?”

hãy hỏi:

> “Lần gần nhất bạn phải thay đổi lịch khám, bạn đã làm gì từ đầu đến cuối? Bước nào khiến bạn phải gọi hỗ trợ? Nếu không thực hiện được, điều gì xảy ra?”

Cách hỏi về **hành vi/tình huống cụ thể** thường cung cấp thông tin sâu hơn câu hỏi dẫn dắt chỉ xác nhận một giải pháp có sẵn.

### Tìm workaround

Một phòng khám đang dùng bảng tính riêng để đánh dấu lịch đã hủy, vì hệ hiện tại không hiển thị nguyên nhân hủy. Đó là tín hiệu:

- Hệ thống thiếu dữ liệu cần thiết.
- Quy trình thật khác quy trình được tài liệu hóa.
- Nhân viên tạo một cơ chế bù bên ngoài hệ thống.

Nhưng đừng vội xây “một bảng tính trong ứng dụng” mà chưa hiểu **vấn đề gốc**: họ cần phân loại lý do, theo dõi khôi phục chỗ trống hay đối chiếu thanh toán?

### Tam giác hóa bằng chứng

Nếu quản lý nói “mọi người đều đặt trong 2 phút”, log cho thấy median 4 phút và quan sát thấy người dùng thường gọi lễ tân, phải xem xét **sự khác biệt giữa lời kể, dữ liệu và hành vi thực**. Không có một nguồn duy nhất luôn đúng.

## 27. Persona và Jobs-To-Be-Done không phải nhãn trang trí

**Persona** là một mô hình đại diện cho một nhóm người dùng có mục tiêu, hành vi và nhu cầu tương đồng, lý tưởng được xây từ dữ liệu nghiên cứu. **Jobs-To-Be-Done (JTBD)** tập trung vào công việc/kết quả người dùng cố đạt trong hoàn cảnh cụ thể.

### Persona có ích

```text
Persona: Người bệnh lần đầu đặt khám qua điện thoại
Mục tiêu: tìm được slot phù hợp trong vòng vài phút.
Kỹ năng: sử dụng ứng dụng cơ bản, ít kinh nghiệm đặt lịch y tế.
Bối cảnh: điện thoại nhỏ, có thể kết nối mạng không ổn định.
Rủi ro: không hiểu trạng thái xác nhận, sợ bị đặt trùng/thu phí hai lần.
```

Đây là **persona minh họa**, không phải kết quả nghiên cứu thực. Không nên suy ra mọi người lớn tuổi/nhóm địa lý đều có một khả năng cố định; persona cần kiểm chứng và tránh định kiến.

### JTBD

> “Khi cần sắp xếp một buổi khám trước giờ đi làm, tôi muốn biết nhanh slot nào chắc chắn còn trống và việc đặt đã thành công hay chưa, để chủ động kế hoạch.”

Câu này kết nối **tình huống → động lực → kết quả**, giúp tìm chức năng cần thiết:

- Tìm slot theo thời gian.
- Hiển thị khả dụng đáng tin.
- Xác nhận có mã hẹn.
- Khả năng kiểm tra lại khi mạng lỗi.

### Dùng persona để kiểm tra, không dùng để thay quyết định quyền

Persona không phải role bảo mật. “Người hỗ trợ” trong nghiên cứu UX có thể gồm nhiều principal với quyền khác nhau. Hệ thống vẫn phải xác định **role, tenant, policy** chính xác cho authorization.

## 28. Phân biệt sự thật, giả định, giả thuyết và quyết định

Trong giai đoạn khám phá, nhóm thường trộn lẫn bốn loại phát biểu:

| Loại | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Sự thật quan sát** | Trong 50 session đã ghi nhận, 14 người bỏ dở ở bước thanh toán | Ghi nguồn và điều kiện đo |
| **Giả định** | Đa số người dùng có mạng ổn định | Cần kiểm chứng trước khi phụ thuộc |
| **Giả thuyết** | Nếu hiển thị phí trước bước cuối, tỷ lệ bỏ dở sẽ giảm | Thiết kế thí nghiệm/đo |
| **Quyết định** | Phiên bản đầu chỉ hỗ trợ thanh toán tại quầy | Ghi người duyệt, lý do và phạm vi |

### Assumption log

Một bảng giả định hữu ích:

| ID | Giả định | Hậu quả nếu sai | Cách xác minh | Chủ sở hữu |
| --- | --- | --- | --- | --- |
| A-01 | Người dùng luôn có email | Không gửi được xác nhận | Kiểm tra dữ liệu và phỏng vấn | Product |
| A-02 | Mọi bác sĩ có slot 30 phút | Sai lịch/giới hạn khám | Workshop bác sĩ | Domain |
| A-03 | API đối tác xử lý request dưới 500 ms | SLO end-to-end không đạt | Đo/contract với đối tác | Tech |

### Giả định nhiều rủi ro cần làm rõ sớm

Nếu mọi kế hoạch dựa vào một tích hợp API chưa được kiểm chứng, hãy làm prototype/spike trước khi cam kết thời hạn đầy đủ. Điều đó giảm nguy cơ xây xong phần mềm rồi phát hiện đối tác **không có dữ liệu hoặc mức dịch vụ cần thiết**.

### Không “làm sạch” sự mơ hồ bằng cách tự đoán

Nếu stakeholder nói “dữ liệu phải được giữ lâu”, người viết requirement không nên tự thay bằng “giữ 7 năm” khi chưa được xác nhận. Ghi **OPEN QUESTION**, người quyết định và deadline; chỗ chưa biết cần được làm lộ chứ không phải bịa số có vẻ chuyên nghiệp.

## 29. Đánh giá chất lượng của một yêu cầu

Một yêu cầu tốt thường nên:

1. **Chính xác:** phản ánh đúng nhu cầu/quy tắc đã được xác nhận.
2. **Rõ ràng:** người đọc hiểu ít mơ hồ nhất có thể.
3. **Đơn nhất:** có một ý định chính để kiểm tra.
4. **Có thể kiểm chứng:** có phương pháp đánh giá kết quả.
5. **Khả thi:** không trái giới hạn kỹ thuật/vật lý/nguồn lực đã biết.
6. **Cần thiết:** đóng góp vào mục tiêu hoặc nghĩa vụ.
7. **Có thể truy vết:** biết nguồn, lý do, test và thay đổi liên quan.
8. **Nhất quán:** không mâu thuẫn yêu cầu khác khi cùng điều kiện.
9. **Đủ điều kiện/ngoại lệ:** nêu những trường hợp quan trọng.
10. **Được ưu tiên và sở hữu:** biết ai có quyền chấp thuận/thay đổi.

### Hai yêu cầu có thể mâu thuẫn

```text
QR-A: Mọi request phải hoàn tất dưới 100 ms.
QR-B: Mọi request phải đồng bộ xác nhận qua ba data center trên các lục địa.
```

Nếu yêu cầu thời gian 100 ms là **giới hạn tuyệt đối bao gồm mạng** và ba data center xa nhau, cần đánh giá độ trễ vật lý thực tế và khả năng đạt; hai yêu cầu có thể bất khả thi cùng lúc. Phải sửa **phạm vi điều kiện hoặc mục tiêu**, không chỉ nhắc developer “tối ưu thêm”.

### “Complete” là đủ cho mục tiêu hiện tại

Không cần mô tả mọi byte của mọi giao thức ngay ở bản thảo đầu. Độ chi tiết phải đủ cho **quyết định cần đưa ra**, rủi ro và giai đoạn triển khai. Nhưng không được bỏ trống những bất biến an toàn hoặc tiêu chí nghiệm thu cốt lõi.

## 30. Acceptance criteria: biến yêu cầu thành bằng chứng đạt/không đạt

**Acceptance criteria** là những điều kiện xác định một hạng mục có được chấp nhận hay không. Một chức năng có thể có nhiều tiêu chí cho các nhánh trạng thái.

Ví dụ story “bệnh nhân hủy lịch”:

| Mã | Điều kiện kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| AC-01 | Lịch CONFIRMED, đúng bệnh nhân, còn trước hạn hủy | Chuyển sang CANCELLED; trả xác nhận |
| AC-02 | Lịch của bệnh nhân khác, user không được ủy quyền | Từ chối; không sửa trạng thái |
| AC-03 | Lịch COMPLETED | Không được chuyển sang CANCELLED |
| AC-04 | Hủy cùng lịch hai lần liên tiếp | Kết quả được định nghĩa, không nhân đôi hoàn tiền/thông báo |
| AC-05 | Mất kết nối sau khi DB commit | Có cách lấy lại trạng thái, không sinh tác động trùng |
| AC-06 | Giao diện điện thoại nhỏ thuộc matrix M | Trạng thái và lỗi được nhận biết trong thử nghiệm |

### Given–When–Then

```gherkin
Scenario: Từ chối hủy lịch đã hoàn tất
  Given cuộc hẹn A-102 đang ở trạng thái COMPLETED
    And người dùng đã được xác thực hợp lệ
  When người dùng gửi yêu cầu hủy cuộc hẹn A-102
  Then trạng thái cuộc hẹn vẫn là COMPLETED
    And không có yêu cầu hoàn tiền mới được tạo
    And API trả mã lỗi nghiệp vụ APPOINTMENT_NOT_CANCELLABLE
```

Đây không phải bản thiết kế database; nó mô tả **đầu vào và kết quả có thể quan sát**. Nếu người viết test và người dùng hiểu khác nhau, cần chỉnh acceptance criteria trước khi thực hiện.

### Test oracle

Một **test oracle** là cách xác định kết quả nào đúng. Ví dụ:

- Trạng thái DB sau thao tác theo transaction.
- Event đã được commit vào outbox.
- Response body/HTTP status.
- Số lượng lịch đã xác nhận so với capacity.
- Log audit có metadata cho thao tác bị từ chối.

Không nên chỉ test “nút hiển thị thông báo thành công”, vì UI có thể báo đúng kiểu thông báo nhưng database không lưu kết quả.

### Kiểm thử không phải lúc nào cũng tự động hoàn toàn

Yêu cầu về usability/accessibility có thể cần **quan sát con người và đánh giá chuyên gia**, ngoài automated tests. Yêu cầu chất lượng vận hành cần load, resilience, chaos, backup-restore hoặc threat-based testing theo phạm vi.

## 31. Quality attribute scenario: mẫu đo chất lượng có ngữ cảnh

Đối với nhiều thuộc tính chất lượng, một mẫu viết hiệu quả gồm:

1. **Source of stimulus:** ai/cái gì tạo tác động?
2. **Stimulus:** tình huống nào xảy ra?
3. **Environment:** hệ đang trong trạng thái/tải nào?
4. **Artifact:** thành phần/ranh giới nào bị tác động?
5. **Response:** hệ phải hành động ra sao?
6. **Response measure:** đo kết quả bằng gì, đạt ngưỡng nào?

### Ví dụ performance

```text
Source: 500 client giả lập theo hành vi workload W.
Stimulus: yêu cầu tìm slot trống.
Environment: dữ liệu D, server E, cache warm-up theo quy tắc.
Artifact: API search endpoint.
Response: trả danh sách slot có phân trang chính xác.
Measure: p95 latency ≤ 1500 ms; error rate < 1%.
```

### Ví dụ availability

```text
Source: node ứng dụng bị dừng đột ngột.
Stimulus: không thể kết nối tới một node trong cụm.
Environment: cluster 3 nodes, 1 DB healthy, load 200 req/s.
Artifact: API tìm slot.
Response: các node còn lại tiếp tục phục vụ.
Measure: trong vòng 30 giây phục hồi mức thành công S,
         dữ liệu đã commit không mất theo failure model đã định.
```

### Ví dụ security

```text
Source: user thuộc tenant B đã đăng nhập hợp lệ.
Stimulus: GET /appointments/{id} của tenant A.
Environment: hệ thống hoạt động bình thường.
Artifact: API đọc chi tiết lịch hẹn.
Response: từ chối không lộ nội dung đối tượng;
          ghi audit theo chính sách.
Measure: 100% case của bộ test cross-tenant đã xác định
         không trả dữ liệu ngoài phạm vi.
```

Lưu ý “100% test cases được chọn đạt” **không chứng minh** mọi trạng thái có thể của hệ thống đều an toàn; cần đánh giá rủi ro và mở rộng bộ kiểm tra khi có thay đổi.

### Ví dụ usability

```text
Source: người dùng mục tiêu lần đầu.
Stimulus: cần đặt lịch mới trên điện thoại màn hình nhỏ.
Environment: thiết bị và điều kiện mạng trong test plan U.
Artifact: luồng tìm/chọn/xác nhận.
Response: hoàn thành đúng mà không được người quan sát chỉ bước.
Measure: task success ≥ 85% và không có lỗi nghiêm trọng
         thuộc danh sách lỗi cần chặn phát hành.
```

Mẫu này buộc nhóm nói rõ **hệ thống phải đáp lại điều gì**, thay vì chỉ chép tên một thuộc tính trong bảng yêu cầu.

## 32. Truy vết yêu cầu (*requirements traceability*)

Khi phần mềm phát triển qua nhiều phiên bản, cần biết **vì sao một chức năng tồn tại**, **được thực hiện ở đâu**, và **test nào xác minh**.

Một ma trận truy vết đơn giản:

| Nguồn/nhu cầu | Yêu cầu | Thiết kế/điểm thực thi | Kiểm thử |
| --- | --- | --- | --- |
| Người dùng không muốn đặt trùng | FR-BOOK-02 | Transaction tạo lịch + idempotency protocol | T-BOOK-07, T-BOOK-08 |
| Lễ tân cần cập nhật nhanh | QR-PERF-01 | Search query/cache strategy | T-PERF-01 |
| Hồ sơ chỉ đúng người đọc | QR-SEC-01 | Auth middleware + object policy | T-SEC-01..T-SEC-12 |
| Bệnh nhân dùng mạng yếu | UR-MOBILE-03 | UI trạng thái + truy vấn kết quả | T-OFFLINE-01 |

### Truy vết hai chiều

- **Forward traceability:** từ nhu cầu/yêu cầu đến thiết kế, code và test.
- **Backward traceability:** từ chức năng/code/test về yêu cầu/giá trị lý giải vì sao tồn tại.

Nếu một thay đổi xóa FR-BOOK-02, ma trận giúp phát hiện những test/đối tượng liên quan; nếu code có một cơ chế phức tạp mà không có yêu cầu nào giải thích, cần hỏi nó phục vụ mục tiêu gì.

### Không phải mọi dòng code phải gắn trực tiếp một requirement ID

Traceability không nên biến thành nghi thức gắn ID vào từng dòng nhỏ. Gắn ở **mức đủ để phân tích tác động**: epic, feature, interface, policy, test plan, kiến trúc quyết định. Quan trọng là có đường dẫn điều tra thực tế.

### Truy vết yêu cầu chất lượng

Một chất lượng như “p95 under 1.5 s” có thể liên quan **database indexes, cache, API pagination và test tải**. Truy vết theo **scenario và kết quả đo** tốt hơn chỉ ghi “NFR performance → tất cả module”.

## 33. Ưu tiên yêu cầu: giá trị, rủi ro, chi phí và sự phụ thuộc

Không phải mọi yêu cầu đều có thể triển khai trong một phiên bản. Cần ưu tiên dựa trên:

- **Giá trị người dùng/nghiệp vụ** khi có tính năng.
- **Thiệt hại khi thiếu** một chức năng/chất lượng.
- **Rủi ro bảo mật, pháp lý và tính đúng dữ liệu**.
- **Mức độ tin cậy của thông tin** (đã đo hay chỉ giả định).
- **Chi phí và năng lực thực hiện**.
- **Phụ thuộc kỹ thuật/ngoài tổ chức**.
- **Thời điểm cần bàn giao**.

### MoSCoW như công cụ thảo luận

| Nhóm | Ý nghĩa thường dùng | Ví dụ |
| --- | --- | --- |
| **Must** | Không có thì phiên bản không đạt mục tiêu tối thiểu | Không đặt vượt sức chứa |
| **Should** | Rất quan trọng nhưng có thể có giải pháp tạm | Nhắc lịch tự động theo chính sách |
| **Could** | Có giá trị nhưng không thiết yếu ở phiên bản đầu | Lịch sử đề xuất bác sĩ yêu thích |
| **Won't (this time)** | Không nằm trong phạm vi phiên bản | Tự động gợi ý chẩn đoán |

MoSCoW là **kỹ thuật phân loại**, không phải công thức ra quyết định đúng tuyệt đối. Nếu mọi thứ đều được gắn Must thì phương pháp không giúp cắt phạm vi.

### Một số yêu cầu chất lượng là điều kiện không được thương lượng

Ví dụ:

- Không lộ dữ liệu bệnh nhân giữa tenant.
- Không bán quá số chỗ được phép nếu bất biến này bắt buộc.
- Không ghi mật khẩu vào log.

Không nên hạ những điều kiện an toàn cốt lõi thành “Could” chỉ vì khó ước lượng. Nếu dự án không đủ nguồn lực đáp ứng, cần **thay đổi phạm vi sản phẩm hoặc kế hoạch**, không tự phát hành với lỗ hổng đã biết.

### Prioritization không chỉ xem ROI

Một yêu cầu cần cho **tuân thủ, an toàn hoặc tránh rủi ro lớn** có thể không tạo doanh thu trực tiếp. Mức ưu tiên phải tính cả tác động nếu thất bại và nghĩa vụ, không chỉ số người bấm nút.

## 34. Tradeoff giữa các yêu cầu chất lượng

Nhiều yêu cầu hợp lệ có thể cạnh tranh tài nguyên hoặc tác động lẫn nhau:

| Cặp tradeoff | Lý do có thể xung đột | Câu hỏi quyết định |
| --- | --- | --- |
| Hiệu năng ↔ độ mới dữ liệu | Cache nhanh nhưng có thể stale | Chấp nhận chậm tối đa bao lâu? |
| Availability ↔ nhất quán mạnh | Khi partition, hệ phải phối hợp để giữ bất biến | Có thể từ chối một số thao tác ghi? |
| Bảo mật ↔ tiện dụng | Step-up tăng bảo vệ nhưng tăng thao tác | Với hành động nào cần bước xác thực bổ sung? |
| Tính năng ↔ bảo trì | Thêm tùy biến làm policy phức tạp | Giá trị có đáng chi phí lâu dài? |
| Chi tiết audit ↔ quyền riêng tư | Ghi nhiều có thể hỗ trợ điều tra nhưng tăng dữ liệu nhạy cảm | Metadata tối thiểu đủ là gì? |
| Tốc độ phát hành ↔ phạm vi kiểm thử | Gấp có thể bỏ qua kiểm chứng rủi ro cao | Rủi ro nào phải chặn phát hành? |

### Không phải mọi tradeoff là phép đánh đổi ngang giá

Một hệ thống xử lý quyền bệnh nhân không thể nói “bỏ kiểm tra tenant để tiết kiệm 20 ms” nếu đó là bất biến bắt buộc. Trong trường hợp ấy, cần **tối ưu thiết kế hoặc giảm phạm vi yêu cầu khác**, không được tự nới lỏng điều kiện an toàn.

### Tradeoff có thể lượng hóa

Một thiết kế cache có:

- Không cache: p95 = 1,2 s; dữ liệu mới nhất theo nguồn.
- Cache 30 s: p95 = 150 ms; dữ liệu có thể trễ tối đa khoảng 30 s trong giả định cache đơn giản.

Các con số chỉ là ví dụ; cần biết **đường invalidation, đồng bộ replica, workload và nguồn timestamp**. Nếu màn hình danh sách lịch cho phép trễ 30 s thì cache có thể phù hợp; nếu đang bán **một chỗ cuối**, quyết định tạo hẹn phải dùng điều kiện nhất quán tại điểm commit.

### Tài liệu hóa quyết định

Khi chọn giải pháp, ghi:

1. Yêu cầu nào bị tác động.
2. Những phương án đã xét.
3. Bằng chứng đo/giả định.
4. Quyết định và người chấp thuận.
5. Hậu quả và kế hoạch đo sau triển khai.

Điều này giúp nhóm sau hiểu **vì sao đã chấp nhận một mức chất lượng** thay vì coi mọi lựa chọn cũ là chân lý bất biến.

## 35. Khả thi, prototype và technical spike

Trước khi cam kết một requirement, cần đánh giá xem nó **có thể thực hiện** trong giới hạn thực tế hay không:

- **Khả thi kỹ thuật:** giao thức/hạ tầng có hỗ trợ? Có giới hạn vật lý?
- **Khả thi kinh tế:** chi phí phát triển, vận hành, tích hợp và rủi ro có phù hợp?
- **Khả thi vận hành:** đội hỗ trợ, đào tạo, bảo trì và phục hồi được không?
- **Khả thi tổ chức/pháp lý:** ai cho phép truy cập dữ liệu, có nghĩa vụ nào?
- **Khả thi theo lịch:** có phụ thuộc bên ngoài không, ngày cam kết có cơ sở?

### Prototype và spike giải quyết kiểu câu hỏi khác nhau

- **Prototype** có thể kiểm tra người dùng hiểu và tương tác với luồng nào, trước khi xây toàn bộ backend.
- **Technical spike** là một hoạt động giới hạn thời gian nhằm tìm bằng chứng về khả năng tích hợp, đo hiệu năng hoặc giải quyết một rủi ro kỹ thuật.

Ví dụ:

```text
Rủi ro:
    API lịch của đối tác không hỗ trợ truy vấn/giữ slot nguyên tử.

Spike:
    Trong một môi trường được phép, thử tình huống hai request
    cùng giữ slot, đo phản hồi và tài liệu hóa kết quả.

Đầu ra:
    Đường gọi API, giới hạn, giả định, các phương án thay thế,
    mức rủi ro còn lại và quyết định liên quan tới FR-BOOK-02.
```

### Prototype không chứng minh production readiness

Một prototype giao diện nhanh có thể dùng dữ liệu giả và không có transaction. Kết quả usability tốt **không chứng minh** khả năng giữ bất biến khi hàng nghìn người đặt đồng thời. Ngược lại, một spike chứng minh API chịu 100 request/s **không chứng minh** người dùng hiểu được màn hình.

### Dùng bằng chứng để cập nhật yêu cầu

Nếu đối tác chỉ cung cấp lịch làm mới mỗi 15 phút, yêu cầu “mọi slot hiển thị luôn chính xác tức thời” có thể bất khả thi. Các lựa chọn:

1. Thay hợp đồng với đối tác.
2. Chuyển xác nhận slot sang bước cuối có kiểm tra lại.
3. Hiển thị mức **khả dụng dự kiến** và nói rõ chưa chắc chắn.
4. Đổi phạm vi hoặc thời điểm ra mắt.

Đây là quyết định sản phẩm/kinh doanh với bằng chứng, không chỉ “tối ưu code”.

## 36. Quản lý thay đổi yêu cầu và phiên bản đặc tả

Sau khi nhóm thống nhất một tập yêu cầu, thực tế có thể thay đổi: quy định mới, kết quả nghiên cứu người dùng, hạ tầng đối tác đổi API, hay thị trường thay đổi.

### Thay đổi có tác động lan rộng

Ví dụ: thời hạn hủy lịch thay từ **24 giờ** sang **12 giờ**.

Cần xem:

- UI hiển thị chính sách.
- API validation và policy tại commit.
- Nhắc lịch/scheduled jobs.
- Refund/fee logic.
- Tính toán timezone.
- Test trường hợp đúng ranh giới.
- Tài liệu/help center.
- Dữ liệu các lịch đã tạo trước ngày đổi chính sách.

Chỉ sửa hằng số `24` thành `12` không tự giải quyết những vấn đề trên.

### Một change request nên chứa

| Trường | Nội dung |
| --- | --- |
| Change ID | CR-017 |
| Yêu cầu gốc | FR-CANCEL-03 |
| Đề xuất | Đổi deadline hủy 24h → 12h |
| Lý do | Kết quả nghiên cứu/quy định/quyết định nghiệp vụ |
| Người đề xuất/duyệt | Vai trò và trách nhiệm |
| Tác động | UX, API, DB, tests, vận hành, hỗ trợ |
| Cách triển khai | Phiên bản, migration, feature flag nếu cần |
| Cách kiểm chứng | Test biên 11h59/12h00/12h01 theo quy ước |
| Rollback | Điều kiện và kế hoạch |

### Baseline không có nghĩa đóng băng vĩnh viễn

**Baseline** là một phiên bản đặc tả được chấp thuận làm mốc cho thiết kế, kiểm thử hoặc nghiệm thu. Thay đổi có thể được duyệt, nhưng nên có **lịch sử, tác động và nguồn quyết định** để biết sản phẩm phiên bản nào đang đáp ứng yêu cầu phiên bản nào.

### Một yêu cầu “done” không đồng nghĩa đã đo production

Một tính năng có thể qua acceptance test trong staging nhưng chưa được đo dưới tải thật. Cần phân biệt:

- **Implementation complete:** mã triển khai hoàn tất theo tiêu chí.
- **Verification passed:** test trong môi trường đã định đạt.
- **Release ready:** các điều kiện phát hành đủ.
- **Production outcome validated:** số liệu thực tế đạt mục tiêu/người dùng.

Mỗi trạng thái có người quyết định và bằng chứng riêng.

## 37. Bộ tài liệu yêu cầu: tối thiểu nhưng đủ sử dụng

Không nhất thiết mọi dự án phải dùng một mẫu tài liệu hàng trăm trang. Một bộ artifact có thể gồm:

| Artifact | Dùng để | Ghi chú |
| --- | --- | --- |
| **Problem statement** | Mục tiêu và tác động cần cải thiện | Không phải danh sách công nghệ |
| **Stakeholder/context map** | Ai dùng, ở đâu, với ràng buộc gì | Cập nhật theo nghiên cứu |
| **User journeys/scenarios** | Tác vụ thực tế và các nhánh | Bao gồm trường hợp bất lợi |
| **User stories/use cases** | Hành vi và kết quả chức năng | Không thay toàn bộ rule/data contracts |
| **Business rules/state model** | Bất biến, điều kiện và transition | Quan trọng với concurrency |
| **Data/API contracts** | Giao tiếp và ý nghĩa dữ liệu | Version, error, auth và compatibility |
| **Quality scenarios** | Thuộc tính đo bằng tải/môi trường/mức | Nêu method và boundary |
| **Acceptance criteria/tests** | Bằng chứng điều kiện đạt/không đạt | Có positive/negative/boundary |
| **Assumption/risk log** | Chỗ chưa biết và mức rủi ro | Có owner và deadline |
| **Decision/change log** | Vì sao chọn một tradeoff | Liên kết requirement ID |
| **Traceability map** | Liên kết nhu cầu → kiểm thử | Dùng ở mức phù hợp quy mô |

### Một yêu cầu có metadata hữu ích

```yaml
id: FR-BOOK-02
title: Confirm an available appointment
source: "Workshop clinic operations + patient interviews"
owner: "Product owner"
priority: Must
status: Approved
version: 2
context:
  actor: authenticated_patient
  trigger: confirm_selected_slot
statement: >
  The system shall confirm an appointment only when
  capacity is available at the commit boundary.
acceptance_tests:
  - T-BOOK-07
  - T-BOOK-08
related_quality_requirements:
  - QR-PERF-01
  - QR-SEC-01
open_questions: []
```

Đây là **ví dụ cấu trúc metadata**. Trường `status: Approved` trong ví dụ không liên quan tới YAML trạng thái của bài học; nó là lifecycle của một requirement trong một hệ quản lý giả định.

### Chất lượng tài liệu là khả năng được dùng

Một trang ngắn có use case, bất biến, câu hỏi chưa rõ và test tốt có thể hữu ích hơn 50 trang copy mẫu. Yêu cầu tốt giúp **người khác đưa ra quyết định nhất quán**; chỉ có độ dài không phải bằng chứng đầy đủ.

## 38. Case study 1: hệ thống đặt lịch khám tại phòng khám

### Vấn đề ban đầu

Phòng khám đang nhận lịch qua điện thoại. Vào giờ cao điểm, lễ tân phải kiểm tra sổ lịch nhiều lần, đôi lúc nhập trùng giờ; bệnh nhân không biết chắc cuộc gọi đã giữ chỗ hay chưa.

Một mục tiêu có thể là:

> Trong ba tháng sau triển khai, giảm tỷ lệ lịch bị trùng và giảm thời gian lễ tân xử lý việc đặt lại lịch, với baseline đo từ quy trình cũ.

Trước khi cam kết tỷ lệ giảm cụ thể, phải đo baseline và hiểu nguồn dữ liệu; tránh tự ghi “giảm 80%” chỉ vì muốn có một con số đẹp.

### Stakeholder và bối cảnh

| Nhóm | Nhu cầu | Bối cảnh |
| --- | --- | --- |
| Bệnh nhân | Tìm giờ phù hợp, xác nhận rõ | Mobile, có thể mạng yếu |
| Lễ tân | Xem/sửa/hủy lịch nhanh | Máy tính quầy, nhiều khách |
| Bác sĩ | Lịch chính xác, không trùng | Ca trực, thay đổi đột xuất |
| Quản lý | Biết công suất và tỷ lệ hủy | Báo cáo tổng hợp |
| Bảo mật/vận hành | Giữ riêng tư, phục hồi sau lỗi | Hệ nhiều người dùng và tích hợp |

### Yêu cầu chức năng

| ID | Yêu cầu | Trường hợp đặc biệt |
| --- | --- | --- |
| FR-CLINIC-01 | Tìm slot theo cơ sở, bác sĩ, ngày | Kết quả cần chỉ rõ phiên bản/thời điểm khả dụng nếu stale |
| FR-CLINIC-02 | Tạo lịch hẹn hợp lệ không vượt sức chứa | Hai người cạnh tranh một slot |
| FR-CLINIC-03 | Bệnh nhân xem/hủy lịch thuộc quyền mình | Từ chối lịch của người khác |
| FR-CLINIC-04 | Lễ tân thay đổi lịch theo role và chính sách | Có lịch đã hoàn tất/khóa |
| FR-CLINIC-05 | Ghi và gửi thông báo sau khi tạo/hủy | SMS/email có thể thất bại |
| FR-CLINIC-06 | Tra cứu kết quả tạo lịch theo request ID | Response bị mất sau commit |

### Yêu cầu chất lượng minh họa

| ID | Kịch bản | Mức đo giả định |
| --- | --- | --- |
| QR-CLINIC-01 | Tìm slot với workload/môi trường đã định | p95 dưới 1,5 s |
| QR-CLINIC-02 | Một application node crash | Read/search phục hồi trong 30 s |
| QR-CLINIC-03 | Người dùng ở tenant A đọc lịch tenant B | 100% test được định nghĩa phải từ chối |
| QR-CLINIC-04 | Người dùng mới đặt lịch trên matrix thiết bị U | Tỷ lệ hoàn tất tác vụ đạt ngưỡng nghiên cứu |
| QR-CLINIC-05 | Backup mất một node DB theo failure model F | RPO/RTO được thử nghiệm |

### Một mô hình transaction

```mermaid
sequenceDiagram
    participant U as Bệnh nhân
    participant API as Appointment API
    participant DB as Database
    participant N as Notification worker
    U->>API: Confirm(slot, request_id)
    API->>API: Verify identity + policy + input
    API->>DB: Conditional booking + idempotency record
    DB-->>API: Commit success, appointment_id
    API-->>U: CONFIRMED + appointment_id
    API-->>N: Event qua cơ chế đáng tin theo hợp đồng
    N-->>U: Notification khi thành công
```

Sơ đồ thể hiện **ý định thiết kế**, không tự đảm bảo phát event sau commit không mất. Với yêu cầu đủ mạnh, có thể cần outbox trong cùng transaction, rồi publisher và consumer có idempotency.

### Acceptance tests cần có

1. Một người đặt slot hợp lệ: tạo đúng một lịch, trả ID.
2. Hai người cạnh tranh slot capacity=1: chỉ một lịch được confirm theo invariant.
3. Client retry sau timeout: không tạo lịch thứ hai cho cùng ý định.
4. User A dùng ID lịch của B: không xem/sửa được.
5. SMS fail sau DB commit: lịch vẫn tồn tại, có cơ chế retry/điều tra.
6. Trình duyệt di động mạng yếu: UI không kết luận “thất bại” khi chỉ chưa nhận response.

### Ranh giới ra quyết định

Có cho phép giữ slot tạm thời không? Trong bao lâu? Có thanh toán trước không? Một cuộc hẹn bị hủy phải hoàn tiền theo quy tắc nào? Đây là những **câu hỏi nghiệp vụ chưa được giải bởi việc chọn database**, phải được stakeholder xác nhận.

## 39. Case study 2: thương mại điện tử, thanh toán và tính nhất quán

### Vấn đề

Một cửa hàng muốn “thêm mua hàng nhanh”. Đội kỹ thuật có thể tập trung giảm số bước checkout mà quên **đặt lại sau mất phản hồi** và **tồn kho giới hạn**.

### Bối cảnh sử dụng

- Khách trên điện thoại, kết nối yếu.
- Nhiều khách mua cùng sản phẩm trong đợt giảm giá.
- Hệ thống thanh toán ngoài có latency/availability riêng.
- Kho quản lý số lượng tồn và việc giữ chỗ.
- Hỗ trợ khách hàng cần đối soát đơn hàng/hoàn tiền.

### Phân rã yêu cầu

```text
BR-01:
  Giảm tỷ lệ bỏ giỏ tại bước thanh toán.

UR-01:
  Khách cần biết đơn đã được tạo và thanh toán thành công hay chưa.

FR-01:
  Cho phép xem tổng tiền, phí, địa chỉ và phương thức thanh toán
  trước khi xác nhận.

FR-02:
  Tạo một order cho một ý định checkout hợp lệ;
  retry không tạo order duplicate theo chính sách idempotency.

FR-03:
  Chỉ xác nhận bán vượt số lượng không quá quy tắc tồn kho đã định.

FR-04:
  Lưu trạng thái order/payment theo state machine rõ.

QR-01:
  Hiển thị kết quả theo độ trễ mục tiêu trên tải/môi trường xác định.

QR-02:
  Không ghi payment credential nhạy cảm vào application log.
```

### Trạng thái thanh toán

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAYMENT_PENDING
    PAYMENT_PENDING --> PAID: Payment confirmed
    PAYMENT_PENDING --> PAYMENT_FAILED: Definitive failure
    PAYMENT_PENDING --> RECONCILING: Response unknown/timeout
    RECONCILING --> PAID: Verified success
    RECONCILING --> PAYMENT_FAILED: Verified failure
    PAID --> REFUNDED: Refund completed
```

`PAYMENT_PENDING` hoặc `RECONCILING` **không được tùy tiện chuyển sang thất bại** chỉ vì client không nhận response. Cần hiểu khả năng callback đến trễ và cách đối soát với nhà cung cấp thanh toán.

### Chất lượng và tradeoff

Cache danh sách sản phẩm có thể tốt cho tốc độ nhưng **đếm tồn kho tại bước commit** cần quy tắc đủ mạnh. Sẵn sàng tiếp nhận order dưới network partition có thể xung đột với bất biến “không bán quá tồn kho”.

Các lựa chọn hệ thống:

- Từ chối/chờ xác nhận khi nguồn tồn kho không sẵn sàng.
- Phân bổ quota bán trước cho từng vùng.
- Cho phép oversell có chính sách bù trừ, nếu nghiệp vụ chấp nhận.

Đây là **quyết định về yêu cầu và rủi ro**, không phải một cấu hình cache mặc định.

### Test quan trọng

| Test | Điều cần chứng minh |
| --- | --- |
| Double click checkout | Một ý định không tạo side effect trùng |
| Gateway thanh toán timeout sau charge | Không charge lần hai khi retry |
| Hai khách tranh một sản phẩm cuối | Kết quả phù hợp invariant tồn kho |
| Refund sau giao hàng | Chỉ trạng thái/role hợp lệ được thực hiện |
| Thanh toán thất bại thật | Không báo PAID |
| Export đơn hàng | Không lộ dữ liệu người mua giữa tenant |

### Điểm học được

Chức năng “mua hàng” chỉ đúng khi **workflow, các trạng thái không chắc chắn và bất biến** được xác định. Chất lượng “nhanh, sẵn sàng” phải được đánh giá cùng **tính đúng giao dịch** và hạn chế thực tế của dịch vụ thanh toán.

## 40. Case study 3: nền tảng học tập cho người dùng nhiều thiết bị

### Yêu cầu ban đầu

“Người học xem bài và làm bài tập trên nền tảng học tập.”

Nếu bỏ qua bối cảnh, nhóm có thể xây một website desktop tốt nhưng người học thường:

- Dùng smartphone trong thời gian ngắn.
- Mất mạng khi đang xem video/bài đọc.
- Chuyển từ điện thoại sang laptop.
- Cần tiếp tục ở bài vừa học.
- Dùng screen reader hoặc điều khiển bằng bàn phím.
- Có quyền truy cập khác nhau theo khóa học hoặc tổ chức.

### Tác vụ người dùng

```text
As a learner,
I want to resume an unfinished lesson on another device,
so that I don't lose my progress.
```

### Phân tách yêu cầu

| Nhóm | ID | Yêu cầu |
| --- | --- | --- |
| Chức năng | FR-LRN-01 | Lưu điểm hoàn thành bài theo user/course/lesson |
| Chức năng | FR-LRN-02 | Khi mở lại, hiển thị tiến độ đã được lưu theo phiên bản |
| Chức năng | FR-LRN-03 | Cho tải nội dung được phép để xem offline theo policy |
| Chức năng | FR-LRN-04 | Đồng bộ tiến độ phát sinh offline khi có mạng |
| Chức năng | FR-LRN-05 | Chỉ người có quyền với course mới được xem nội dung hạn chế |
| Chất lượng | QR-LRN-01 | Luồng đọc bài hoạt động trên matrix thiết bị/trình duyệt |
| Chất lượng | QR-LRN-02 | Hỗ trợ điều hướng bàn phím và screen reader theo test plan |
| Chất lượng | QR-LRN-03 | Đồng bộ không làm mất tiến độ đã được xác nhận theo conflict policy |
| Chất lượng | QR-LRN-04 | API tiếp tục bài đáp ứng p95 latency theo workload đã định |

### Câu hỏi phải xác nhận

Khi hai thiết bị đồng thời học một bài:

- “Tiến độ” là vị trí trang, phần trăm nội dung, số bài đúng hay dấu **completed**?
- Có cho điểm completed quay về incomplete không?
- Nếu người học sửa câu trả lời offline sau khi đã nộp online, chính sách nào áp dụng?
- Có cần chứng cứ thời gian học thực tế hay chỉ trạng thái hoàn thành?
- Dữ liệu offline có hết hiệu lực khi hết quyền truy cập khóa học không?

### Cần mô hình hóa dữ liệu và thứ tự

Ví dụ schema logic:

```json
{
  "learner_id": "U-42",
  "course_id": "CS-101",
  "lesson_id": "L-02",
  "progress_version": 7,
  "completed": true,
  "last_observed_at": "2026-11-29T09:00:00Z"
}
```

Trường `last_observed_at` tự nó **không phải** một cơ chế giải quyết xung đột hoàn chỉnh khi đồng hồ hai thiết bị lệch. Cần xác định version, cách merge, source of truth và trạng thái nào được phép thay đổi.

### Kiểm thử theo bối cảnh

1. Người học dùng smartphone màn hình nhỏ, đọc bài và nộp quiz.
2. Mất mạng khi hoàn thành bài; UI có trạng thái `LOCAL_PENDING_SYNC` rõ.
3. Chuyển sang laptop sau khi đồng bộ; tiến độ được phản ánh theo quy tắc.
4. Hai thiết bị offline tạo thay đổi xung đột; hệ thống áp chính sách đã định, không âm thầm mất dữ liệu.
5. Khóa học bị thu hồi quyền; app không tự để nội dung hạn chế sẵn có được dùng trái policy.
6. Người dùng điều hướng không dùng chuột; các trường/điều khiển có nhãn và focus phù hợp.

### Mục tiêu thực sự

Không chỉ “có progress bar”. Mục tiêu là **người học tiếp tục được hành trình học một cách đáng tin**, ngay khi môi trường và thiết bị thay đổi. Yêu cầu chức năng, chất lượng và bối cảnh cùng tạo ra giải pháp.

## 41. Case study 4: hệ thống ghi nhận cảm biến ở nơi mạng không ổn định

### Bài toán

Một đơn vị vận hành đặt cảm biến trong kho, gửi nhiệt độ về server định kỳ. Người quản lý cần xem biểu đồ và nhận cảnh báo khi vượt ngưỡng.

### Nguồn yêu cầu

- Quản lý vận hành muốn nhận cảnh báo đúng lúc.
- Kỹ thuật viên cần biết sensor đang offline hay chỉ mạng chậm.
- Nhóm dữ liệu cần lịch sử đo để phân tích.
- Bảo mật cần xác thực nguồn message và quyền xem theo cơ sở.
- Hạ tầng thực tế có băng thông thấp và thiết bị có RAM nhỏ.

### Bộ yêu cầu chức năng

```text
FR-IOT-01: Mỗi mẫu đo phải có sensor_id, sequence/epoch,
           measured_at, unit, value và quality flags.

FR-IOT-02: Gateway nhận bản ghi hợp lệ, xác thực nguồn
           và lưu theo giao thức dữ liệu được định nghĩa.

FR-IOT-03: Dashboard hiển thị nhiệt độ và độ mới dữ liệu,
           phân biệt giá trị stale với giá trị hiện hành.

FR-IOT-04: Hệ thống phát cảnh báo khi một phép đo hợp lệ
           thỏa điều kiện ngưỡng và chính sách thời gian.

FR-IOT-05: Khi sensor gửi lại bản ghi do mất ACK,
           pipeline không nhân đôi kết quả theo dedup policy.
```

### Bộ yêu cầu chất lượng

```text
QR-IOT-01: Một message không vượt mức bytes được quy định
           cho link/protocol trong cấu hình đã chọn.

QR-IOT-02: Khi mất mạng tối đa X giờ trong failure model F,
           sensor/gateway phải giữ được ít nhất Y mẫu hợp lệ
           và xử lý khi nối lại theo retention policy.

QR-IOT-03: Cảnh báo cho event hợp lệ được gửi trong hạn T
           với giả định nguồn có clock và mạng trong bounds B.

QR-IOT-04: Giao diện đánh dấu cảm biến STALE nếu không nhận
           dữ liệu mới theo chính sách W, không giả định giá trị cũ là mới.
```

Các biến `X, Y, T, B, W` là **câu hỏi mở phải có người sở hữu xác nhận** trước nghiệm thu; không nên tự điền bằng những con số không có căn cứ.

### Thứ tự thời gian

Một sensor có thể phát bản ghi measured_at sớm hơn nhưng gửi sau do mạng gián đoạn. Nếu dashboard chỉ sort theo thời điểm nhận, lịch sử nhiệt độ có thể sai về thời gian đo. Ngược lại, nếu tin tuyệt đối đồng hồ sensor bị lệch, biểu đồ cũng sai.

Vì vậy hệ thống cần định nghĩa:

- **Event time và ingestion time**.
- Chính sách clock skew và late events.
- Dedup key theo sensor/epoch/sequence.
- Watermark/retention hoặc phép cập nhật cửa sổ.
- Độ mới hiển thị và mức trễ cảnh báo.

### Câu hỏi bất biến

Một yêu cầu quan trọng có thể là “cảnh báo vượt ngưỡng không bị bỏ sót trong phạm vi failure model”, nhưng muốn kiểm thử phải định nghĩa **độ trễ tối đa, xử lý khi thiết bị offline, trường hợp sensor hỏng và cảnh báo trùng**. “Không bao giờ mất dữ liệu trong mọi tình huống” là phát biểu quá tuyệt đối nếu không có giới hạn tài nguyên và failure model.

### Điểm học được

Chỉ nói “thu thập dữ liệu nhiệt độ” chưa đủ. Cần hiểu **bối cảnh phần cứng/mạng**, đúng schema và đơn vị, mức tin cậy của đồng hồ, quy tắc phát cảnh báo và khả năng phục hồi. Những yếu tố này trực tiếp thay đổi thiết kế, bộ nhớ, giao thức và cách nghiệm thu.

## 42. Những ngộ nhận thường gặp

### “Yêu cầu là danh sách màn hình”

Không. Hành vi hệ thống còn có API, job nền, quy tắc nghiệp vụ, dữ liệu, ngoại lệ và tương tác với bên ngoài. Màn hình chỉ thể hiện một phần.

### “Người dùng yêu cầu công nghệ X thì mặc định phải dùng X”

Không nếu X chỉ là đề xuất giải pháp. Phải hiểu vấn đề, mục tiêu và ràng buộc thật. Nếu X là công nghệ bắt buộc theo hợp đồng, ghi rõ đó là **ràng buộc**.

### “Bản mô tả càng dài càng đúng”

Không. Độ dài không thay sự rõ ràng, tính cần thiết, nhất quán và khả năng kiểm chứng.

### “Functional và non-functional luôn chia rời tuyệt đối”

Không. Một chức năng ghi audit vừa là hành vi cụ thể vừa phục vụ an toàn/khả năng kiểm toán; việc phân loại không thay chất lượng kiểm chứng.

### “Yêu cầu chức năng chỉ cần mô tả happy path”

Không. Lỗi input, mất mạng, cạnh tranh, thiếu quyền, trạng thái sai và retry thường là những phần quyết định tính đúng.

### “Nếu unit test xanh thì chắc chắn xây đúng sản phẩm”

Không. Unit test có thể chứng minh code đáp ứng cách hiểu đã triển khai, nhưng chưa chứng minh nhu cầu của người dùng đã được khám phá đúng.

### “Một user story đủ thay use case, rule và API contract”

Không. User story tốt tạo cuộc hội thoại và nêu giá trị; các quy tắc chi tiết và điều kiện nghiệm thu vẫn có thể cần tài liệu bổ sung.

### “Người mua sản phẩm là người dùng duy nhất”

Không. Nhân viên, khách hàng cuối, vận hành, kiểm toán và những người bị ảnh hưởng có nhu cầu khác nhau.

### “Cùng chức năng thì mọi người dùng có cùng bối cảnh”

Không. Mạng, thiết bị, môi trường, khả năng tiếp cận, mục tiêu, tần suất và hậu quả lỗi khác nhau.

### “Dễ dùng là một cảm nhận, không thể kiểm thử”

Có thể kiểm bằng nhiệm vụ xác định, tỷ lệ hoàn thành, thời gian, lỗi và nghiên cứu người dùng; cần nêu nhóm người và điều kiện.

### “Giao diện đẹp đồng nghĩa có usability tốt”

Không. Người dùng có thể thấy đẹp nhưng vẫn mắc lỗi hoặc không hoàn thành tác vụ.

### “Accessibility chỉ dành cho một nhóm rất nhỏ”

Không. Nhiều tiêu chí còn giúp người dùng trong môi trường khó, dùng bàn phím hoặc thiết bị khác; cần kiểm chứng theo nhóm mục tiêu và công nghệ hỗ trợ.

### “NFR chỉ cần ghi ‘hệ thống nhanh, an toàn, ổn định’”

Không. Cần điểm đo, workload, failure model, threshold và điều kiện chấp nhận.

### “500 users đồng thời = 500 requests mỗi giây”

Không. Concurrency và throughput là đại lượng khác nhau; còn phụ thuộc thời gian xử lý và hành vi gửi yêu cầu.

### “p95 = 1 s nghĩa là mọi request đều dưới 1 s”

Không. Các request ở phần đuôi có thể chậm hơn nhiều; phải xem thêm timeout, p99 hoặc giới hạn khác khi cần.

### “Lấy p99 của từng service cộng lại là p99 của toàn request”

Không nói chung. Percentile của tổng phụ thuộc phân phối và tương quan; đo end-to-end trên request thật mới xác định được theo mô hình.

### “99,9% uptime nghĩa là đúng 43,2 phút downtime cho mọi sản phẩm”

Không. Con số 43,2 phút chỉ đúng cho **30 ngày liên tục và SLI theo thời gian**, không thay các SLO theo request, giờ phục vụ hoặc điều khoản loại trừ.

### “SLO và SLA giống nhau”

Không. SLO là mục tiêu chất lượng định lượng; SLA là thỏa thuận cam kết có điều khoản/hậu quả theo hợp đồng.

### “Có backup thì đã đáp ứng RTO”

Không. Phải kiểm tra thời gian restore, khóa, quyền, dữ liệu, thiết bị và các phụ thuộc cần cho dịch vụ hoạt động.

### “Bảo mật chỉ là bật HTTPS”

Không. Còn authentication, authorization theo resource, quản lý credential, audit, data minimization, retention và nhiều ranh giới khác.

### “Dữ liệu đã mã hóa thì chắc chắn tuân thủ privacy”

Không. Hệ vẫn có thể thu/giữ dữ liệu quá mức, dùng sai mục đích hoặc cho sai người có quyền giải mã.

### “Một app đã có bản dịch thì đã localization hoàn chỉnh”

Không. Cần ngày giờ, số, tiền tệ, quy trình, độ dài chuỗi, địa chỉ và ngữ cảnh văn hóa/hệ thống.

### “Chạy được trên laptop của developer thì portable”

Không. Cần ma trận môi trường mục tiêu và test phù hợp, nhất là OS/browser/device và thiết bị phụ trợ.

### “Có log đủ nhiều là observability tốt”

Không. Log không có correlation, có nhiều secret hoặc không đủ để điều tra có thể làm tăng rủi ro mà không giải quyết được vấn đề.

### “Người dùng nói gì cũng là fact”

Không. Lời kể có thể chứa giả định hoặc cách nhớ lại; cần quan sát, số liệu và đối chiếu.

### “Requirement mơ hồ thì cứ tự điền số để kịp code”

Không. Việc tự điền “99,99%” hoặc “7 năm retention” không có người duyệt tạo ra một cam kết giả. Ghi câu hỏi mở và xác minh.

### “Role trong persona là role bảo mật”

Không. Persona mô tả nhóm nhu cầu/hành vi; permission nghiệp vụ phải được đặc tả trong policy riêng.

### “Chỉ cần test response 200 là API đúng”

Không. Phải kiểm tra postcondition, transaction, side effect, dữ liệu, quyền và trường hợp không thành công.

### “Client timeout tức là server không tạo dữ liệu”

Không. Server có thể đã commit trước khi response mất. Cần idempotency và truy vấn trạng thái theo hợp đồng.

### “Đọc thấy slot còn trống thì luôn có thể đặt”

Không. Trạng thái có thể đổi vì nhiều người đặt; điều kiện capacity phải được giữ đúng tại điểm commit.

### “Đủ quorum/tên công nghệ thì tự đáp ứng bất biến”

Không. Cần protocol đúng, dữ liệu/điều kiện cập nhật và test concurrency/failure model.

### “Yêu cầu nào được ghi thành ticket cũng có cùng độ ưu tiên”

Không. Phải đánh giá giá trị, rủi ro, nghĩa vụ, phụ thuộc, chi phí và mục tiêu phiên bản.

### “Mọi thứ đều Must sẽ an toàn nhất”

Không. Không phân biệt ưu tiên sẽ khiến đội không chọn được phạm vi khả thi, làm tăng rủi ro trễ hoặc bỏ sót test quan trọng.

### “Một thay đổi requirement chỉ tác động một hàm”

Không. Chính sách hủy lịch có thể ảnh hưởng UI, API, DB, scheduler, data migration, support, docs và tests.

### “Acceptance test ở staging thay thế hoàn toàn đo production”

Không. Môi trường staging có thể khác về tải, dữ liệu, sự cố và hành vi người dùng. Cần quan sát kết quả thực tế và cơ chế phát hiện sai lệch sau triển khai.

### “Có traceability nghĩa là phải gắn ID vào từng dòng code”

Không. Cần đủ đường liên kết ở mức hữu ích cho quản lý thay đổi/rủi ro, không tạo chi phí hành chính vô nghĩa.

### “Prototype chạy được tức là hệ thống có thể scale”

Không. Prototype có thể giả lập DB, bỏ authentication, không có concurrency hoặc dữ liệu nhỏ; technical feasibility cần kiểm chứng riêng.

### “Requirement được duyệt là không được thay đổi nữa”

Không. Baseline giúp kiểm soát thay đổi; thay đổi có thể cần thiết nếu có bằng chứng mới hoặc bối cảnh khác, với tác động được phê duyệt.

## 43. Bài tập thực hành

Các bài tập sau củng cố ba lớp **chức năng – chất lượng – bối cảnh sử dụng** và sự liên kết với logic, dữ liệu, hiệu năng, mạng, cơ sở dữ liệu. Với bài tập mở, có thể có nhiều cách trả lời hợp lý nếu nêu đúng giả định và điều kiện kiểm chứng. Hãy làm trước khi đọc lời giải.

**Bài 1 — Phân loại.** Cho ba câu: (A) “Cho phép tìm sản phẩm theo từ khóa”; (B) “p95 API tìm kiếm dưới 1 s tại workload W”; (C) “Người mua chủ yếu dùng điện thoại có mạng di động yếu”. Mỗi câu là lớp yêu cầu/bối cảnh nào?

**Bài 2 — Mục tiêu vs tính năng.** “Giảm số cuộc gọi đến lễ tân” và “Có nút hủy lịch” khác nhau ở tầng mô tả nào? Vì sao không thể kết luận mục tiêu đạt chỉ vì có nút?

**Bài 3 — Stakeholder.** Nêu năm nhóm stakeholder của phần mềm kho vận và một nhu cầu có thể khác nhau giữa họ.

**Bài 4 — Context.** Một công cụ quét mã vạch dùng ngoài trời dưới ánh nắng và bằng tay đeo găng. Nêu ba yêu cầu có thể thay đổi so với dùng tại bàn làm việc.

**Bài 5 — User story.** Viết một user story cho nhân viên hỗ trợ muốn tra trạng thái yêu cầu của khách; chỉ ra điều story chưa làm rõ.

**Bài 6 — Use case.** Một bệnh nhân đặt slot khám. Hãy nêu trigger, precondition, postcondition và hai nhánh lỗi.

**Bài 7 — Business rule.** Hệ đặt vé có mỗi slot một chỗ. Viết bất biến toán học phải giữ kể cả khi hai request đến đồng thời.

**Bài 8 — State machine.** Một order đã `COMPLETED` nhận lệnh `CANCEL`. Vì sao không nên tự cho phép transition nếu chưa có policy? Viết một acceptance criterion.

**Bài 9 — API contract.** Endpoint tạo lịch hẹn nhận `slot_id` và idempotency key. Ngoài phản hồi 201, hãy nêu ít nhất bốn trường hợp cần định nghĩa.

**Bài 10 — Negative requirement.** Viết một yêu cầu phủ định về việc user tenant A đọc tài liệu tenant B.

**Bài 11 — Câu mơ hồ.** Sửa “Hệ thống phải chạy nhanh” thành một quality requirement có thể đo, với các giả định cần xác nhận.

**Bài 12 — Concurrency và throughput.** Vì sao 300 client đồng thời không tự đồng nghĩa 300 request/s? Nêu một yếu tố liên hệ hai đại lượng.

**Bài 13 — Little's Law.** Trong mô hình ổn định, throughput trung bình 200 request/s và thời gian trung bình trong hệ 0,15 s. Tính số request trung bình đang ở trong hệ.

**Bài 14 — p95.** SLO p95 dưới 500 ms có nghĩa không request nào quá 500 ms không? Để đảm bảo trải nghiệm ở phần đuôi cần thêm loại đo gì?

**Bài 15 — Error budget.** Nếu có 500.000 request thuộc SLI và SLO success rate 99,9%, số request không đạt tương ứng ngân sách 0,1% là bao nhiêu?

**Bài 16 — Uptime.** Với một kỳ 30 ngày liên tục, availability 99,95% tương ứng khoảng bao nhiêu phút downtime theo mô hình thời gian? Giải thích khi nào phép tính không áp dụng.

**Bài 17 — RTO/RPO.** Sự cố mất toàn bộ một node và phải phục hồi từ bản sao. Phân biệt RTO 20 phút và RPO 5 phút theo cách hiểu mục tiêu.

**Bài 18 — Bảo mật.** Một API có xác thực đúng nhưng trả đơn hàng theo ID không kiểm owner/tenant. Đây là lỗi loại gì? Viết một acceptance test deny.

**Bài 19 — Privacy.** “Mọi dữ liệu được mã hóa” có đủ để nói sản phẩm tuân thủ quyền riêng tư không? Nêu ba câu hỏi bổ sung.

**Bài 20 — Usability.** “Giao diện dễ dùng” chưa thể kiểm thử. Viết một tình huống nghiên cứu người dùng có task, nhóm người, mức đo và điều kiện.

**Bài 21 — Accessibility.** Nêu bốn điểm cần kiểm tra khi form đặt lịch được điều khiển chỉ bằng bàn phím và screen reader.

**Bài 22 — Localization.** Một ứng dụng đã dịch chuỗi sang tiếng Việt. Nêu bốn thứ khác vẫn cần xem xét để phù hợp bối cảnh sử dụng.

**Bài 23 — Maintainability.** Vì sao “code phải sạch” là câu mơ hồ? Đề xuất một tiêu chí cụ thể hơn gắn với thay đổi quy tắc hủy lịch.

**Bài 24 — Observability.** Khi API tìm slot có lỗi ở production, nêu ba loại telemetry cần có và một dữ liệu không nên log.

**Bài 25 — Data meaning.** Một field `timestamp=1700000000` thiếu những quy ước gì để hai hệ thống hiểu thống nhất?

**Bài 26 — Offline.** Người học hoàn thành bài khi offline rồi đồng bộ trên thiết bị khác. Nêu ít nhất ba quyết định yêu cầu bắt buộc, không chỉ “có offline”.

**Bài 27 — Elicitation.** Stakeholder nói “Tất cả người dùng muốn tự động gợi ý bác sĩ”. Nêu hai cách kiểm chứng trước khi đưa vào phạm vi.

**Bài 28 — Assumption.** Đội sản phẩm giả định tất cả bệnh nhân có email. Viết một dòng assumption log gồm rủi ro nếu sai và cách xác minh.

**Bài 29 — Requirement quality.** Câu “Ứng dụng vừa phải chạy cực nhanh trên mọi thiết bị, vừa dùng rất ít tài nguyên, vừa an toàn tuyệt đối” vi phạm những tiêu chí gì?

**Bài 30 — Acceptance criteria.** Viết hai trường hợp Given–When–Then cho hủy lịch: một thành công và một bị từ chối vì quá hạn.

**Bài 31 — Quality scenario.** Viết sáu thành phần của scenario về service tìm kiếm bị mất một node ứng dụng.

**Bài 32 — Traceability.** Vì sao cần liên kết `UR-01→FR-02→T-07`? Nếu thay quy tắc FR-02, phải kiểm tra gì?

**Bài 33 — MoSCoW.** Phân loại ba yêu cầu cho hệ đặt vé: không overbooking, đề xuất ghế yêu thích, gửi email nhắc. Giải thích vì sao ưu tiên phụ thuộc mục tiêu.

**Bài 34 — Tradeoff.** Cache làm p95 từ 1 s xuống 100 ms nhưng có thể hiển thị dữ liệu cũ 20 s. Có thể dùng cache cho màn hình liệt kê và quyết định bán vé cuối như nhau không?

**Bài 35 — Technical spike.** API đối tác chưa chứng minh khả năng giữ slot nguyên tử. Định nghĩa câu hỏi spike, kết quả mong muốn và rủi ro cần báo.

**Bài 36 — Change impact.** Chính sách hủy lịch đổi 24 giờ thành 12 giờ. Nêu ít nhất năm phần hệ thống/tài liệu cần rà soát.

**Bài 37 — Test scope.** Unit test quy tắc đủ thời hạn hủy lịch pass, nhưng production vẫn có lịch bị hủy sau hạn vì race. Cần loại kiểm thử/bảo đảm nào thêm?

**Bài 38 — Case study e-commerce.** Client timeout sau khi payment gateway đã charge. Viết một yêu cầu chức năng giúp retry không trừ tiền hai lần và một requirement về trạng thái kết quả.

**Bài 39 — Case study learning platform.** Hai thiết bị offline cùng thay progress; đồng hồ mỗi thiết bị lệch. Vì sao last-write-wins theo wall-clock không phải giải pháp mặc định đúng?

**Bài 40 — Tổng hợp.** Một tổ chức yêu cầu “Xây ứng dụng xem kết quả xét nghiệm trên điện thoại cho bệnh nhân”. Phác thảo ba stakeholder, bốn chức năng, bốn chất lượng có điều kiện đo/bối cảnh, ba câu hỏi mở và hai acceptance tests quan trọng.

## 44. Đáp án và lời giải

### Bài 1 — Ba lớp

- **A:** yêu cầu chức năng — hệ thống cung cấp tìm kiếm theo từ khóa.
- **B:** yêu cầu chất lượng hiệu năng — giới hạn p95 trong workload W.
- **C:** bối cảnh sử dụng — người dùng, loại thiết bị và mạng thực tế.

Ba mệnh đề cần liên kết: chức năng tìm kiếm phải đạt mức chất lượng **trong bối cảnh phù hợp**, không phải một chất lượng vô điều kiện.

### Bài 2 — Goal vs feature

“Giảm cuộc gọi” là **mục tiêu/tác động nghiệp vụ**; “nút hủy lịch” là một tính năng/biểu hiện giao diện. Người dùng có thể không tìm thấy nút, không dùng, hoặc vẫn gọi để xác nhận. Cần đo **lượt gọi thực tế, tỷ lệ tự phục vụ thành công và lý do người dùng liên hệ hỗ trợ**.

### Bài 3 — Stakeholder kho vận

Ví dụ:

1. Nhân viên kho: quét nhanh, không nhập thủ công.
2. Quản lý kho: tồn kho chính xác và báo cáo.
3. Bộ phận mua hàng: biết thiếu hàng sớm.
4. Đội giao hàng: trạng thái đóng gói/hàng đã xuất.
5. IT/bảo mật: phân quyền, backup, thiết bị và tích hợp.

Người dùng trực tiếp và người ra quyết định có thể có ưu tiên khác nhau; cần phỏng vấn **nhiều nhóm**.

### Bài 4 — Găng tay và ánh nắng

Có thể cần **mục tiêu chạm lớn**, **tương phản/độ sáng đủ đọc trong ánh sáng mạnh**, **quét được khi thiết bị rung/gián đoạn**, và **phản hồi âm thanh/haptic** nếu điều kiện môi trường cho phép. Các điểm này cần được kiểm tra trên **thiết bị thật** theo scenario, không chỉ trên desktop.

### Bài 5 — User story

> Là một nhân viên hỗ trợ, tôi muốn tra trạng thái xử lý yêu cầu theo mã tham chiếu, để có thể giải thích tiến độ cho khách.

Cần làm rõ: ai được tra, phân quyền/tenant, có thể thấy dữ liệu riêng không, trạng thái nào, độ mới tối đa, có được xem lịch sử hoặc sửa nội dung không.

### Bài 6 — Use case

- **Trigger:** bệnh nhân nhấn xác nhận slot đã chọn.
- **Precondition:** đã xác thực, có slot hợp lệ và đủ thông tin.
- **Postcondition:** tạo lịch với ID duy nhất/trạng thái xác nhận, không vượt capacity.
- **Ngoại lệ:** (1) slot hết chỗ; (2) session hết hạn hoặc mạng timeout sau commit.

Trường hợp timeout cần giao thức tra kết quả/idempotency vì không chứng minh request thất bại.

### Bài 7 — Bất biến slot

Với mỗi slot `s`:

\[
0\le \operatorname{confirmedCount}(s)\le \operatorname{capacity}(s).
\]

Nếu capacity=1, confirmedCount không bao giờ vượt 1 tại các trạng thái commit hợp lệ. Việc **check trước write** trên snapshot cũ không đủ bảo vệ race; cần transaction/điều kiện đồng bộ.

### Bài 8 — State machine

Không được tự chuyển `COMPLETED→CANCELLED` vì có thể phá logic thanh toán, hồ sơ và audit. Acceptance criterion:

> Given order ở trạng thái COMPLETED; When người dùng yêu cầu hủy; Then hệ thống từ chối theo mã lỗi quy định, không đổi trạng thái và không tạo refund.

Nếu chính sách thực tế cho phép hoàn trả sau hoàn tất, đó thường là **workflow refund riêng**, cần đặc tả.

### Bài 9 — API contract

Ít nhất:

1. Slot không tồn tại.
2. Slot hết capacity hoặc request cạnh tranh.
3. User thiếu authentication/authorization.
4. Body thiếu/sai kiểu `slot_id`.
5. Retry cùng idempotency key và payload.
6. Cùng key nhưng payload khác.
7. Phụ thuộc DB lỗi hoặc kết quả commit chưa rõ.

Mỗi trường hợp cần **response/status và postcondition**, không chỉ một mã HTTP.

### Bài 10 — Negative requirement

> FR-SEC-01: Với mọi user đã xác thực thuộc tenant A nhưng không có quyền được ủy quyền tới tenant B, API không được trả nội dung tài liệu thuộc tenant B qua endpoint detail, list, search hoặc export, theo bộ chính sách và test matrix đã xác định.

Nêu **action, resource scope và ranh giới** rõ hơn “Không lộ dữ liệu”.

### Bài 11 — Performance measurable

> Tại workload 70% search, 30% detail với 300 client đồng thời, dataset D và môi trường E, p95 latency search đo từ API gateway phải dưới 1,2 giây trong bài test 20 phút, error rate dưới 1%.

Cần xác minh số liệu giả định, tải/arrival pattern, môi trường, cache state và điểm đo. **Không tự lấy 1,2 giây làm chuẩn** nếu chưa nghiên cứu mục tiêu thực.

### Bài 12 — Concurrency khác throughput

300 client có thể mỗi người gửi một request sau 10 giây hoặc liên tục 10 request/s; số request/s khác nhau. Throughput còn phụ thuộc **thời gian trong hệ, request pattern, think time và bottleneck**. Dưới giả định ổn định, quan hệ trung bình có thể xem bằng Little's Law.

### Bài 13 — Little's Law

\[
L=\lambda W=200\times0.15=\boxed{30\ \text{request trung bình}}.
\]

Điều kiện quan trọng: hệ ở trạng thái ổn định/thống kê phù hợp và đại lượng được đo trên cùng boundary.

### Bài 14 — p95

**Không.** p95 dưới 500 ms không bảo đảm mọi request dưới 500 ms; phần đuôi có thể cao hơn. Có thể cần p99, tỷ lệ vượt ngưỡng, deadline/timeout hoặc giá trị maximum được định nghĩa và đo thích hợp.

### Bài 15 — Error budget

\[
500000\times(1-0.999)
=500000\times0.001
=\boxed{500\ \text{request không đạt}}.
\]

Đó là ngân sách theo **tỷ lệ request của SLI**, không phải quota lỗi nghiệp vụ được phép tùy ý.

### Bài 16 — Availability kiểu thời gian

\[
30\times24\times60\times(1-0.9995)
=43200\times0.0005
=\boxed{21.6\ \text{phút}}.
\]

Chỉ đúng với **30 ngày liên tục, SLI đo theo thời gian** và định nghĩa mẫu đo như giả định. Không áp dụng trực tiếp cho SLI theo giao dịch hoặc kỳ chỉ tính giờ làm việc.

### Bài 17 — RTO/RPO

**RTO 20 phút:** mục tiêu khôi phục dịch vụ tới trạng thái đã xác định không quá khoảng thời gian đó sau sự cố thuộc phạm vi. **RPO 5 phút:** mức dữ liệu có thể mất theo thang thời gian phục hồi không vượt mục tiêu tương ứng trong mô hình đã định. Không thay kiểm thử backup/restore thật và định nghĩa điểm sự cố.

### Bài 18 — Object authorization

Đây là lỗi **Broken Object Level Authorization/IDOR**. Acceptance test:

> Given user A đã xác thực và record R thuộc user B/tenant B; When user A gửi GET /records/R; Then API không trả dữ liệu R, không có side effect trái phép và audit kết quả theo policy.

### Bài 19 — Privacy

**Không.** Cần hỏi: dữ liệu được thu cho mục đích nào, ai được quyền đọc/chia sẻ, lưu bao lâu và xóa bằng cách nào? Có sao chép sang log/export/backup hoặc đối tác ngoài không? Encryption không tự giải quyết data minimization, authorization và retention.

### Bài 20 — Usability scenario

Ví dụ:

> Nhóm bệnh nhân dùng smartphone lần đầu, được yêu cầu tìm và xác nhận một lịch hẹn trong test plan U trên thiết bị/mạng được định nghĩa; tỷ lệ hoàn thành đúng không cần hướng dẫn đạt ít nhất 85% trong tối đa 5 phút.

Các ngưỡng là **minh họa**; trước triển khai phải xác nhận cỡ mẫu, cách chọn người, điều kiện test, tiêu chí “thành công” và mức độ tin cậy.

### Bài 21 — Accessibility

Bốn ví dụ:

1. Mọi điều khiển có thể thao tác bằng bàn phím, không kẹt focus.
2. Thứ tự focus theo luồng hợp lý.
3. Trường input có nhãn và liên kết với lỗi để screen reader đọc được.
4. Trạng thái cập nhật, lỗi và xác nhận được thông báo mà không chỉ dùng màu sắc.

Cần kiểm trên matrix browser/screen reader và những tiêu chí khả năng tiếp cận được áp dụng, không dựa hoàn toàn vào kiểm thử tự động.

### Bài 22 — Localization

Ngoài dịch nội dung, cần xét **định dạng ngày giờ/múi giờ**, định dạng số và tiền tệ, độ dài chuỗi/giao diện, quy ước địa chỉ/số điện thoại, lịch nghỉ, đơn vị đo và phương thức thanh toán phù hợp địa phương.

### Bài 23 — Maintainability

“Code sạch” là nhận xét chủ quan thiếu điều kiện đo. Một yêu cầu cụ thể hơn:

> Quy tắc thời hạn hủy lịch phải có một nguồn policy được kiểm soát phiên bản; thay từ 24 giờ sang 12 giờ không cần chỉnh logic rải rác qua nhiều service; bộ test ranh giới và hồi quy phải đạt trong pipeline trước release.

Đây vẫn là một điều kiện thiết kế/chất lượng cần thảo luận với team, không phải mọi phần mềm đều bắt buộc có cách cấu hình giống nhau.

### Bài 24 — Observability

Cần **metrics** như error rate/latency/queue depth, **structured logs** với error code và request ID, **distributed traces** qua các dependency. Không log mật khẩu, session token, nội dung hồ sơ nhạy cảm hoặc dữ liệu riêng tư không cần thiết.

### Bài 25 — Timestamp

Cần quy định **epoch** (ví dụ Unix epoch), **đơn vị** (second/millisecond), kiểu signed/unsigned và khoảng giá trị, **timezone/UTC convention**, nguồn clock và ý nghĩa (`created_at`, `measured_at` hay `ingested_at`). Một con số đơn lẻ có thể được giải mã đúng kiểu nhưng sai ý nghĩa.

### Bài 26 — Offline tiến độ học

Cần xác nhận:

1. Nội dung/tác vụ nào được phép dùng offline.
2. Dữ liệu lưu ở thiết bị có bảo vệ và retention thế nào.
3. Khi nào xem kết quả là saved local hay committed trên server.
4. Cách xử lý thay đổi concurrent/duplicate/out-of-order.
5. Quyền xem nội dung khi enrollment bị thu hồi.
6. Cách thông báo pending sync và lỗi cho user.

“Có offline” không định nghĩa các chính sách này.

### Bài 27 — Kiểm chứng mong muốn người dùng

Có thể phỏng vấn/quan sát các tác vụ đặt lịch thật và kiểm tra **tần suất nhu cầu gợi ý**, sau đó dùng prototype usability test hoặc thí nghiệm có đo **task success, thời gian và tỷ lệ chọn gợi ý**. Cần xem mẫu có đại diện không; không xem câu nói “tất cả” là dữ liệu thống kê.

### Bài 28 — Assumption log

| ID | Giả định | Rủi ro khi sai | Cách kiểm chứng |
| --- | --- | --- | --- |
| A-EMAIL-01 | Tất cả bệnh nhân có email dùng được | Không nhận xác nhận, bỏ dở đăng ký, không đáp ứng nhóm không có email | Khảo sát dữ liệu đăng ký thực, phỏng vấn người dùng và lễ tân |

Có owner và deadline xử lý; nếu sai, cần lựa chọn xác nhận bằng SMS, giấy hoặc phương thức khác với policy thích hợp.

### Bài 29 — Các tiêu chí bị vi phạm

Câu quá mơ hồ về “cực nhanh”, “mọi thiết bị”, “rất ít” và “an toàn tuyệt đối”; không có **điểm đo, ngưỡng, workload, bối cảnh hay threat model**. Các điều kiện có thể mâu thuẫn về tài nguyên/chi phí, và khả thi chưa được chứng minh. Cần tách nhiều yêu cầu có scope và người duyệt.

### Bài 30 — Given–When–Then

```gherkin
Scenario: Hủy lịch trong thời hạn
  Given cuộc hẹn A thuộc người dùng đã xác thực
    And cuộc hẹn CONFIRMED
    And còn hơn 12 giờ theo clock/policy đã định
  When người dùng yêu cầu hủy A
  Then A chuyển thành CANCELLED
    And không có thao tác hoàn tiền trùng

Scenario: Từ chối hủy lịch quá hạn
  Given cuộc hẹn B thuộc người dùng đã xác thực
    And cuộc hẹn CONFIRMED
    And còn 2 giờ trước khi khám
  When người dùng yêu cầu hủy B
  Then API từ chối với APPOINTMENT_CANCELLATION_WINDOW_CLOSED
    And B vẫn CONFIRMED
```

Ngưỡng 12 giờ được giả định cho bài. Để triển khai phải xử lý đúng **thời điểm bằng ngưỡng**, timezone và hai request cạnh tranh.

### Bài 31 — Quality scenario khi mất node

Một lời giải:

- **Source:** failure injection do nhóm thử nghiệm.
- **Stimulus:** một application node bị kill.
- **Environment:** cụm 3 node, DB khỏe, 200 req/s theo workload W.
- **Artifact:** API tìm kiếm slot.
- **Response:** traffic được chuyển sang node còn lại, không trả dữ liệu sai.
- **Measure:** trong ≤30 giây error rate/latency quay về ngưỡng đã định theo test plan.

Mọi ngưỡng phải được thỏa thuận, và bài thử cần cho phép đo **thời gian từ lúc lỗi tới lúc phục hồi**.

### Bài 32 — Traceability

`UR-01→FR-02→T-07` nối **nhu cầu người dùng → yêu cầu hệ thống → bằng chứng test**. Khi FR-02 đổi, phải xem lại UX/domain rule, thiết kế/APIs, test T-07 và các test liên quan, requirement chất lượng phụ thuộc, compatibility và phê duyệt.

### Bài 33 — MoSCoW

Một phân loại minh họa:

- Không overbooking: **Must** nếu đó là invariant bắt buộc.
- Đề xuất ghế yêu thích: **Could** nếu phiên bản đầu cần đặt chỗ đúng là chủ yếu.
- Email nhắc: **Should** nếu giúp giảm no-show nhưng không phải điều kiện chấp nhận chính.

Trong sản phẩm khác, nhắc lịch có thể là Must nếu hợp đồng dịch vụ yêu cầu. Phân loại phụ thuộc **mục tiêu phiên bản/rủi ro/điều kiện pháp lý**, không phải tính năng tự có ưu tiên cố định.

### Bài 34 — Cache vs tính đúng tồn kho

Có thể dùng cache 20 s để **hiển thị danh sách dự kiến** nếu UX ghi rõ độ mới và sai lệch được chấp nhận. Nhưng quyết định **bán một chỗ cuối** phải giữ invariant ở điểm commit trong nguồn trạng thái được phối hợp. Không được dựa chỉ vào dữ liệu cache stale để xác nhận bán.

### Bài 35 — Technical spike

Câu hỏi: “API đối tác có cung cấp cách giữ một slot với khả năng không vượt capacity dưới hai request cạnh tranh và retry không?” Kết quả cần: hợp đồng API, thử race/failure, tốc độ, error semantics, điều kiện rollback và các hạn chế. Nếu không đạt, báo rủi ro và phương án đổi protocol/đối tác hoặc thay phạm vi chức năng.

### Bài 36 — Change impact

Ít nhất cần rà:

1. UI thông báo thời hạn.
2. Logic API validation/hủy lịch.
3. DB transaction/rule tại điểm commit.
4. Jobs/reminders và timezone.
5. Refund/fee policy.
6. Test ranh giới và hồi quy.
7. Tài liệu hỗ trợ khách hàng.
8. Lịch đã tạo trước ngày áp dụng, chính sách migration.

Người sở hữu cần quyết định khi nào **quy tắc mới có hiệu lực** và có áp cho lịch cũ không.

### Bài 37 — Unit test chưa đủ

Cần **integration/concurrency tests** chạy nhiều yêu cầu hủy/đổi trạng thái cạnh tranh và kiểm postcondition DB trong transaction; có thể cần **conditional update, optimistic locking/version hoặc cơ chế locking** phù hợp tại điểm commit. Một hàm `may_cancel` đúng ở đơn luồng vẫn có thể chạy trên trạng thái cũ.

### Bài 38 — Checkout timeout

Ví dụ:

> FR-PAY-01: Mỗi ý định thanh toán có idempotency key ổn định theo customer/order và hợp đồng; khi client retry cùng key, hệ phải trả trạng thái/kết quả đã được ghi bền hoặc đang xử lý, không tạo thêm lần charge độc lập.

> FR-PAY-02: Khi gateway response không xác định vì timeout, order phải có trạng thái `PAYMENT_RECONCILING` hoặc tương đương, có cơ chế đối soát với provider; không tự tuyên bố PAID hay FAILED khi thiếu bằng chứng.

Thiết kế còn phải giải quyết **provider idempotency, scope key, unique constraints và callbacks đến trễ**.

### Bài 39 — Xung đột tiến độ đa thiết bị

Hai đồng hồ có thể lệch, và timestamp phản ánh **giờ tại thiết bị**, không đảm bảo thao tác nào là mới nhất theo quan hệ nghiệp vụ. Dùng last-write-wins có thể xóa thay đổi hợp lệ. Cần quy tắc version/merge theo **loại progress**, chẳng hạn trạng thái completed có thể chỉ tăng trong một số workflow, nhưng câu trả lời quiz có thể cần giữ các phiên bản hoặc giải quyết xung đột riêng.

### Bài 40 — Ứng dụng kết quả xét nghiệm

Một phác thảo có thể gồm:

**Stakeholder:** bệnh nhân, nhân viên y tế/laboratory, bộ phận bảo mật/vận hành. Có thể thêm người đại diện hợp pháp, quản lý và nhóm hỗ trợ tiếp cận.

**Yêu cầu chức năng:**

1. Bệnh nhân đã xác thực xem danh sách kết quả thuộc quyền.
2. Mở chi tiết kết quả với đơn vị, khoảng tham chiếu và ngày đo.
3. Tải bản kết quả được phép theo chính sách.
4. Nhận thông báo khi kết quả được phát hành, không đưa dữ liệu y tế nhạy cảm vào notification ngoài quy định.

**Yêu cầu chất lượng/bối cảnh minh họa:**

1. Trên matrix smartphone M và mạng thử N, p95 tải danh sách dưới 1,5 s tại workload W.
2. Người dùng thuộc tài khoản A không thể truy cập kết quả của B qua đổi object ID; test cross-account/tenant trong phạm vi policy đạt.
3. Luồng xem kết quả có thể dùng bằng bàn phím/screen reader theo tiêu chí truy cập được chọn.
4. Trong failure model F, hệ có quy trình backup/restore đáp ứng RPO/RTO đã xác nhận; không ghi kết quả xét nghiệm nguyên văn vào logs.

Các ngưỡng/matrix là **đề xuất hình thức**, không tự là tiêu chuẩn cho phần mềm y tế.

**Câu hỏi mở:**

- Khi nào kết quả được phép công bố: ngay khi phòng lab có số đo hay sau khi bác sĩ duyệt?
- Người đại diện/phụ huynh được xem kết quả của người khác trong trường hợp nào?
- Kết quả đã phát hành có thể bị sửa/thu hồi không, và lịch sử thể hiện thế nào?

**Acceptance tests:**

1. Bệnh nhân A đã đăng nhập, tìm ID kết quả của B và yêu cầu đọc → API từ chối/không lộ dữ liệu B, ghi audit theo chính sách.
2. Một kết quả đã được phê duyệt và phát hành → bệnh nhân đúng quyền xem được giá trị/đơn vị/trạng thái có nguồn rõ; một kết quả chưa được công bố không bị lộ qua list, detail hay export.

Để làm hệ thống thật, cần nghiên cứu người dùng y tế, đánh giá quy định/quy trình công bố, kiểm thử bảo mật và những kiểm soát thích hợp với mức rủi ro. **“Có app xem kết quả” không đủ để định nghĩa một sản phẩm đúng và an toàn.**

**Tổng kết bài tập:** Khi phát biểu một yêu cầu, hãy chỉ ra **bài toán nào nó phục vụ, điều kiện áp dụng, hành vi hoặc thuộc tính cần đạt, mức đo và bằng chứng kiểm tra**. Nhờ vậy quyết định kỹ thuật được đánh giá theo kết quả thật thay vì trực giác.

## 45. Checklist xây dựng bộ yêu cầu đáng tin và có thể nghiệm thu

Một tài liệu yêu cầu chỉ có ích khi nó giúp **đưa ra quyết định và kiểm chứng**. Sử dụng checklist theo từng vòng khám phá, thiết kế, triển khai, nghiệm thu và vận hành.

### A. Vấn đề, mục tiêu và nguồn yêu cầu

1. **Vấn đề hiện tại là gì?** Có ví dụ hoặc bằng chứng về ảnh hưởng thực?
2. **Mục tiêu mong muốn là gì?** Phân biệt kết quả nghiệp vụ với một nút/API/giải pháp.
3. **Ai quyết định và ai chịu tác động?** Có đủ direct/indirect users, domain experts, QA, vận hành và bảo mật?
4. **Nguồn từng requirement là gì?** Phỏng vấn, số liệu, tài liệu hợp đồng hay assumption?
5. **Câu nào là fact, câu nào là giả định?** Assumption rủi ro cao có owner/deadline?
6. **Có phỏng vấn/quan sát người dùng thật không?** Không chỉ nghe cấp quản lý hoặc người mua.
7. **Có xác định tiêu chí thành công của sản phẩm không?** Không chỉ hoàn thành backlog.

### B. Bối cảnh sử dụng

8. **Ai sử dụng?** Kỹ năng, khả năng tiếp cận, vai trò, mục tiêu và nguy cơ nếu làm sai?
9. **Tác vụ thường diễn ra thế nào?** Có workflow thật, thao tác ngoài hệ thống và ngoại lệ?
10. **Người dùng ở đâu, khi nào?** Ánh sáng, tiếng ồn, áp lực thời gian, gián đoạn?
11. **Thiết bị/mạng nào nằm trong phạm vi?** Có matrix hỗ trợ và đo thực tế?
12. **Có trường hợp offline/slow network không?** Chức năng nào vẫn chạy, dữ liệu nào được sync?
13. **Có nhiều ngôn ngữ, timezone, locale không?** Đã xác định format và cách hiển thị?
14. **Một người có thể dùng nhiều thiết bị hoặc nhiều phiên không?** Có conflict/state policy?
15. **Có stakeholder không dùng UI nhưng phụ thuộc kết quả không?** API consumer, báo cáo, vận hành, đối tác?

### C. Yêu cầu chức năng

16. **Mỗi chức năng có actor/trigger/input/output không?**
17. **Precondition và postcondition rõ chưa?**
18. **Quy tắc nghiệp vụ có thể diễn đạt bằng logic/invariant không?**
19. **Các transition trạng thái có hợp lệ và đầy đủ không?**
20. **Có tách tài nguyên, thao tác và quyền cụ thể không?** Read không tự cho delete/export.
21. **Dữ liệu có schema/đơn vị/định danh/version không?**
22. **Tích hợp ngoài có contract và failure semantics không?**
23. **Đã mô tả trường hợp input sai, không đủ quyền, timeout, retry và đua tranh chưa?**
24. **Có cơ chế xác minh kết quả “unknown” không?** Không kết luận timeout là thất bại.
25. **Có negative requirements để giữ invariants không?**
26. **Một requirement có một ý chính, ID và người sở hữu không?**

### D. Yêu cầu chất lượng

27. **Performance đo tại đâu?** API, browser, end-to-end, DB hay hệ thống ngoài?
28. **Có workload/dataset/environment/cửa sổ đo không?** Tránh p95 không có ngữ cảnh.
29. **Có đủ latency, throughput, error và tài nguyên khi cần không?**
30. **Availability đo theo phút hay tỷ lệ giao dịch?** Có SLI/SLO và scope?
31. **Reliability/recoverability có failure model, RTO, RPO được thử không?**
32. **Security có assets, threat model và object-level policy không?**
33. **Privacy có data minimization, retention và quyền truy cập không?**
34. **Usability đo trên người dùng/task/bối cảnh nào?**
35. **Accessibility có tiêu chí/phiên bản, assistive technology và test matrix không?**
36. **Compatibility, portability có phạm vi OS/browser/API version không?**
37. **Maintainability/testability có tiêu chí phục vụ thay đổi và kiểm thử không?**
38. **Observability có metrics/logs/traces phù hợp nhưng không lộ dữ liệu không?**
39. **Mỗi quality scenario có stimulus, environment, response và measure không?**

### E. Kiểm tra mâu thuẫn và đánh đổi

40. **Hai yêu cầu có xung đột về độ trễ/nhất quán/bảo mật/chi phí không?**
41. **Những invariant bắt buộc đã được phân biệt với mục tiêu tối ưu chưa?**
42. **Tradeoff có bằng chứng đo và người chấp thuận không?**
43. **Có constraint không thể thay (hợp đồng, pháp lý, thiết bị, tích hợp) không?**
44. **Có giải pháp công nghệ được đưa vào yêu cầu quá sớm không?** Nếu có, nó thật sự là constraint hay chỉ đề xuất?
45. **Các giả định khả thi kỹ thuật đã được thử qua spike/prototype chưa?**
46. **Có khả năng rút phạm vi phiên bản mà không phá mục tiêu tối thiểu/an toàn không?**

### F. Nghiệm thu, truy vết và thay đổi

47. **Mỗi chức năng có acceptance criteria positive/negative/boundary không?**
48. **Test oracle là gì?** UI message hay DB transaction/outbox/business state thật?
49. **Các yêu cầu chất lượng có phép đo, data và môi trường test được tái tạo không?**
50. **Có test tải, security, usability, accessibility, resilience theo rủi ro không?**
51. **Có traceability từ nhu cầu đến test và thành phần hệ thống không?**
52. **Có người chịu trách nhiệm giải quyết câu hỏi mở không?**
53. **Version/baseline yêu cầu và change log có được quản lý không?**
54. **Khi requirement đổi, đã phân tích tác động lên UX, API, DB, tests, docs, vận hành chưa?**
55. **Có phân biệt test passed với product outcome validated không?**
56. **Có kế hoạch quan sát phản hồi sau release và điều chỉnh yêu cầu không?**

### Bảng tự đánh giá nhanh

| Nếu đề bài chỉ nói… | Hỏi thêm ngay |
| --- | --- |
| “Có chức năng tìm kiếm” | Tìm theo field nào, lọc/phân trang, input sai, kết quả không tìm thấy? |
| “Ứng dụng phải nhanh” | Latency của tác vụ nào, đo ở đâu, p95/p99, workload/môi trường nào? |
| “Không được mất dữ liệu” | Sau lỗi nào, commit khi nào, RPO/RTO là gì? |
| “Phải bảo mật” | Tài sản, principal, action, resource, tenant và threat model nào? |
| “Dễ dùng trên mobile” | Người dùng, thiết bị, mạng, tác vụ và tỷ lệ thành công nào? |
| “Hỗ trợ mọi trình duyệt” | Browser/version/matrix cụ thể được hỗ trợ? |
| “Chạy offline” | Chức năng offline nào, lưu gì, sync/conflict/retention/quyền ra sao? |
| “Đồng bộ theo thời gian thật” | Độ trễ tối đa, nguồn sự thật, clock/consistency model nào? |
| “Có báo cáo” | Người nhận, công thức số liệu, lọc tenant, freshness và export nào? |
| “Mọi yêu cầu đều quan trọng” | Mục tiêu phát hành, điều kiện Must, rủi ro và thứ tự phụ thuộc nào? |
| “Khi làm xong sẽ nghiệm thu” | Kịch bản Given–When–Then, test oracle và người chấp thuận ở đâu? |

### Một khung requirement dễ dùng

```text
ID:
Tên:
Nguồn / stakeholder:
Mục tiêu liên quan:
Actor / resource / context:
Điều kiện trước:
Trigger / hành động:
Kết quả và điều kiện sau:
Lỗi / ngoại lệ / bất biến:
Chất lượng / ngưỡng / môi trường áp dụng:
Phụ thuộc và ràng buộc:
Acceptance criteria / test oracle:
Ưu tiên / owner / trạng thái:
Giả định / câu hỏi mở:
Phiên bản / lịch sử thay đổi:
```

Không bắt buộc mọi dòng ở trên phải có trong mọi ticket. Hãy dùng mức chi tiết **tương xứng với rủi ro và quyết định cần đưa ra**.

## 46. Bảng thuật ngữ và bức tranh tổng kết

### Những thuật ngữ quan trọng

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Requirement** | Cam kết/hành vi/điều kiện mà hệ thống hoặc quá trình phải đáp ứng theo phạm vi |
| **Business goal** | Kết quả tổ chức muốn đạt, không phải một tính năng cụ thể |
| **User need** | Điều người dùng cần đạt trong hoàn cảnh nhất định |
| **Stakeholder** | Cá nhân/nhóm bị ảnh hưởng, có lợi ích hoặc quyền quyết định |
| **Context of use** | Người dùng, nhiệm vụ, môi trường, thiết bị và hoàn cảnh sử dụng |
| **Functional requirement** | Hành vi, dịch vụ, phản hồi và quy tắc mà hệ thống phải cung cấp |
| **Quality requirement** | Thuộc tính/mức chất lượng cần đạt trong điều kiện được xác định |
| **Non-functional requirement (NFR)** | Thuật ngữ thường dùng cho chất lượng/ràng buộc ngoài hành vi chức năng; ranh giới không luôn tuyệt đối |
| **Constraint** | Giới hạn bắt buộc về kỹ thuật, tổ chức, pháp lý hoặc môi trường |
| **Design decision** | Lựa chọn giải pháp/kiến trúc nhằm thỏa các yêu cầu |
| **User story** | Cách diễn đạt nhu cầu qua vai trò, khả năng và lợi ích |
| **Use case** | Tương tác actor–hệ thống để đạt một mục tiêu, với luồng/ngoại lệ |
| **Precondition / postcondition** | Điều kiện trước / trạng thái phải đúng sau thao tác |
| **Business rule** | Quy tắc logic/quy trình nghiệp vụ xác định hành vi hợp lệ |
| **Invariant** | Điều kiện phải luôn đúng ở những trạng thái/điểm kiểm tra được định nghĩa |
| **State machine** | Mô hình trạng thái và chuyển đổi hợp lệ của một đối tượng/quy trình |
| **API contract** | Hợp đồng giao tiếp, dữ liệu, lỗi, auth và semantics giữa thành phần |
| **Latency / throughput** | Thời gian hoàn tất một tác vụ / số tác vụ hoàn tất mỗi đơn vị thời gian |
| **p95 / p99** | Percentile biểu diễn phần đuôi phân phối latency theo cách tính đã chọn |
| **SLI / SLO / SLA** | Chỉ số dịch vụ / mục tiêu chỉ số / thỏa thuận cam kết dịch vụ |
| **Error budget** | Phần không đạt mục tiêu cho phép theo phạm vi/kỳ đo của SLO |
| **Reliability / availability** | Độ tin cậy hoạt động đúng / mức sẵn sàng cung cấp dịch vụ |
| **RTO / RPO** | Mục tiêu thời gian khôi phục / mục tiêu điểm dữ liệu phục hồi |
| **Usability** | Khả năng hoàn thành tác vụ hiệu quả, hiệu suất và hài lòng theo bối cảnh |
| **Accessibility** | Khả năng sử dụng sản phẩm với những nhu cầu/khả năng khác nhau |
| **Localization / internationalization** | Thích ứng sản phẩm cho địa phương / thiết kế hỗ trợ đa địa phương |
| **Maintainability / testability** | Khả năng sửa đổi/bảo trì / khả năng kiểm chứng hành vi |
| **Elicitation** | Thu thập và khai thác nhu cầu/yêu cầu từ stakeholder và bằng chứng |
| **Persona / JTBD** | Mô hình nhóm người dùng / công việc-kết quả cần đạt trong tình huống |
| **Acceptance criteria** | Điều kiện cụ thể để chấp nhận một yêu cầu/hạng mục |
| **Test oracle** | Cơ sở xác định kết quả kiểm thử đúng hay sai |
| **Quality attribute scenario** | Kịch bản stimulus–environment–response–measure để định lượng chất lượng |
| **Traceability** | Liên kết nguồn nhu cầu, yêu cầu, thiết kế và kiểm thử |
| **Technical spike / prototype** | Điều tra rủi ro kỹ thuật / mẫu thử để xác minh một số giả định |
| **MoSCoW** | Một cách nhóm mức ưu tiên Must/Should/Could/Won't |
| **Tradeoff** | Sự đánh đổi giữa mục tiêu/yêu cầu khi không thể tối ưu tất cả đồng thời |
| **Baseline / change request** | Phiên bản yêu cầu làm mốc / đề nghị thay đổi có quản lý |

### Một sơ đồ tổng thể

```mermaid
flowchart TD
    A["Vấn đề thực tế và mục tiêu"] --> B["Stakeholder + bối cảnh sử dụng"]
    B --> C["Nhu cầu người dùng / business rules"]
    C --> D["Yêu cầu chức năng"]
    C --> E["Yêu cầu chất lượng"]
    B --> F["Ràng buộc và giả định"]
    D --> G["Acceptance criteria / tests"]
    E --> G
    F --> H["Phương án thiết kế / prototype"]
    D --> H
    E --> H
    H --> I["Triển khai và quan sát"]
    G --> I
    I --> J["Kiểm chứng + xác nhận trong bối cảnh"]
    J --> K["Phản hồi, ưu tiên, thay đổi"]
    K --> C
```

### Năm nguyên tắc nên ghi nhớ

1. **Bắt đầu từ vấn đề, không bắt đầu từ công nghệ.** Cần hiểu ai bị ảnh hưởng, mục tiêu gì và tác vụ diễn ra như thế nào.
2. **Chức năng là hành vi có điều kiện đúng/sai.** Không chỉ mô tả màn hình, mà còn input, output, trạng thái, bất biến, quyền, lỗi và tình huống cạnh tranh.
3. **Chất lượng cần có điều kiện đo.** “Nhanh, an toàn, dễ dùng” chỉ có ích khi chỉ rõ workload, môi trường, người dùng, ngưỡng và phương pháp đánh giá.
4. **Bối cảnh quyết định ý nghĩa của “tốt”.** Một tác vụ trên mạng yếu, thiết bị nhỏ, khi gấp hoặc qua nhiều dịch vụ đòi những yêu cầu khác nhau.
5. **Yêu cầu là giả thuyết/hợp đồng có thể kiểm chứng và thay đổi có quản lý.** Acceptance tests, traceability, nghiên cứu người dùng và số liệu vận hành giúp đội liên tục kiểm tra mình có xây đúng sản phẩm không.

### Kết luận cuối bài

Một sản phẩm phần mềm có giá trị không chỉ vì nó **thực hiện một danh sách chức năng**. Nó còn phải đạt mức **chất lượng cần thiết**, ở **điều kiện sử dụng mà người dùng và hệ thống thực sự gặp**, với các quy tắc đúng đắn về dữ liệu, quyền, thời gian và lỗi.

Để đi từ lời đề nghị “hãy xây tính năng X” đến một sản phẩm có thể kiểm chứng, hãy bắt đầu bằng stakeholder và bối cảnh, mô hình hóa hành vi và bất biến, đặt tiêu chí chất lượng có phép đo, kiểm tra điều kiện bất lợi, rồi liên kết từng yêu cầu với thiết kế và bằng chứng nghiệm thu. Khi gặp điều chưa biết, ghi thành giả định/câu hỏi mở và **thu thập bằng chứng**, thay vì tự điền một con số có vẻ chính xác.

Đó là nền tảng để phát triển phần mềm **đúng chức năng, đủ chất lượng và phù hợp với người dùng trong thế giới thực**.
