# Giới hạn của hệ thống vận hành khi có yêu cầu thay thuốc hoặc thay liều

> **Trọng tâm bài học:** Thiết kế luồng tiếp nhận, giữ tác vụ số và bàn giao yêu cầu xem xét đến đúng đầu mối mà không xử lý nội dung chuyên môn. **Nguyên tắc cốt lõi:** Hoàn tất bàn giao chỉ chứng minh trách nhiệm trao đổi; không cho phép hệ thống quyết định, đề xuất, phê duyệt hay thực hiện thay đổi thuốc hoặc liều, kể cả khi đã nhận tham chiếu kết quả.

## Mục tiêu học tập

- Phân biệt yêu cầu xem xét với đơn thuốc có giá trị trong quy trình chuyên môn.
- Vẽ được đường bàn giao đến vai trò có thẩm quyền mà không mở đường sửa nội dung chuyên môn ở hệ thống vận hành.
- Xác định dữ liệu tham chiếu, phạm vi giữ, điều kiện đối chiếu phong bì kết quả và quyền truy cập cần thiết.
- Phát hiện việc đóng phiếu, nhận kết quả, thu tiền hoặc hết thời hạn chờ đang bị dùng sai thành quyền thay đổi đơn.
- Viết tiêu chí nghiệm thu cho gửi lặp, sai phiên bản và hết quyền truy cập mà vẫn bảo toàn đơn nguồn và dấu bàn giao.

## 1. Ranh giới của bài học

Khi một yêu cầu liên quan đến thay thuốc hoặc thay liều đi vào quầy tiếp nhận, cổng người bệnh hay hàng đợi hỗ trợ, hệ thống vận hành cần trả lời: **yêu cầu thuộc hồ sơ nào, đang tham chiếu phiên bản nào, ai có thẩm quyền tiếp nhận, tác vụ nào đang được giữ và bằng chứng bàn giao nằm ở đâu?** Hệ thống không trả lời nên thay đổi nội dung chuyên môn ra sao.

Trong bài này, chức năng vận hành chỉ **tiếp nhận tối thiểu → giữ tác vụ yêu cầu thay đổi → chuyển đúng vai trò được phân quyền → theo dõi bàn giao → ghi nhận tham chiếu kết quả được niêm phong**. Hệ thống không lựa chọn, đề xuất, xác nhận tính phù hợp hay thực hiện thay đổi thuốc hoặc liều. Việc nhận được kết quả không tự động mở giữ, không tạo đơn mới và không làm phát sinh hành động cấp phát.

“Giữ” ở đây là trạng thái kiểm soát tác vụ số thuộc phạm vi yêu cầu thay đổi. Nó không phải lệnh dừng sử dụng thuốc, dừng chăm sóc hoặc chỉ dẫn xử trí cho người bệnh. Không được dùng màn hình vận hành để truyền đạt những chỉ dẫn đó.

Toàn bộ mã đối tượng trong bài là giả lập. Không có tên thuốc, thông số sử dụng, tiêu chí thay thế, hướng dẫn điều trị hoặc nội dung quyết định chuyên môn. Các tên trạng thái và trường dữ liệu là thiết kế minh họa, không phải bộ mã bắt buộc của một tiêu chuẩn.

## 2. Phân biệt các đối tượng trước khi thiết kế

| Đối tượng | Ý nghĩa trong luồng vận hành | Không được suy diễn thành |
|---|---|---|
| Hồ sơ người bệnh | Định danh chủ thể và phạm vi quyền xem | Một lịch hẹn, một lượt khám hay quyền tự sửa đơn |
| Lịch hẹn | Sắp xếp thời gian tiếp cận dịch vụ | Bằng chứng đã diễn ra lượt khám hoặc đã có quyết định chuyên môn |
| Lượt khám | Ngữ cảnh nghiệp vụ của một lần tiếp nhận thực tế | Toàn bộ lịch sử người bệnh hoặc mọi đơn liên quan |
| Đơn thuốc và phiên bản | Đối tượng do phân hệ chuyên môn quản lý, hệ thống vận hành chỉ giữ tham chiếu được phép | Một bản nháp mà hỗ trợ viên có thể chỉnh |
| Phiếu yêu cầu xem xét | Đề nghị chuyển tới người có thẩm quyền | Quyết định chấp thuận yêu cầu hoặc một đơn thuốc thay thế |
| Phiếu công việc bàn giao | Theo dõi người nhận, trạng thái nhận việc và thời gian chờ | Nội dung chuyên môn hay giấy phép cấp phát |
| Kết quả chuyên môn được niêm phong | Nội dung nằm trong miền có quyền chuyên môn, chỉ lộ tham chiếu và siêu dữ liệu tối thiểu ra ngoài | Dữ liệu để hệ thống vận hành suy luận hoặc áp dụng thay đổi |
| Chứng từ tài chính | Chứng minh giao dịch, trách nhiệm thanh toán và điều chỉnh đã được phê duyệt riêng | Thẩm quyền chuyên môn hoặc bằng chứng có thể thực hiện yêu cầu thay đổi |

Một phiếu gửi từ tài khoản người bệnh chỉ chứng minh kênh gửi đã được xác thực theo thiết kế. Nó không chứng minh quyền yêu cầu thay cho người khác, không chứng minh nội dung đúng và không biến yêu cầu thành chỉ định. Cần kiểm tra quan hệ đại diện và mục đích truy cập theo chính sách được cơ sở phê duyệt.

Trong FHIR R4, `MedicationRequest` là tài nguyên yêu cầu liên quan đến thuốc; `Task` phục vụ theo dõi công việc. Hai đối tượng có vai trò khác nhau. Cách tách phiếu bàn giao khỏi tham chiếu đơn trong bài là một **lựa chọn thiết kế vận hành**, không phải khẳng định FHIR cấp quyền chuyên môn cho bất kỳ vai trò nào. [HL7: MedicationRequest](https://hl7.org/fhir/R4/medicationrequest.html), [HL7: Task](https://hl7.org/fhir/R4/task.html).

## 3. Phân luồng hành chính, không phân loại hay quyết định chuyên môn

“Phân luồng” trong bài nghĩa là xác định nơi nhận theo cơ sở, phạm vi phân quyền, mối liên hệ với phiên bản hồ sơ và danh sách trực đã được phê duyệt. Nó không phải đánh giá mức độ an toàn của yêu cầu hoặc xác định phương án chuyên môn.

### 3.1 Hệ thống vận hành được làm gì?

- Xác thực người gửi và quyền gửi yêu cầu trong phạm vi hồ sơ liên quan.
- Cho chọn nhãn chung “yêu cầu được người có thẩm quyền xem xét”, không yêu cầu nhập nội dung thuốc hay thông số sử dụng vào phiếu hành chính.
- Gắn tham chiếu phiên bản từ nguồn quản lý đơn có quyền; không sao chép nội dung đơn sang trường mô tả.
- Tạo mã tiếp nhận, đặt giữ tác vụ thay đổi và chuyển thông báo tối thiểu đến hàng đợi được phân công.
- Kiểm tra có người nhận việc, có quá hạn phản hồi vận hành hoặc có lỗi kết nối không.
- Nhận phong bì kết quả và đối chiếu nguồn gửi, phạm vi, tính toàn vẹn, mã yêu cầu, tham chiếu phiên bản.
- Lưu tham chiếu kết quả ở miền có kiểm soát và bằng chứng đã chuyển tới đầu mối được phép.
- Ghi dấu mọi lần xem, bàn giao, từ chối truy cập, phát lại thông điệp và đối chiếu thất bại.

### 3.2 Hệ thống vận hành không được làm gì?

- Đề xuất lựa chọn thay thế, tự so sánh nội dung chuyên môn hoặc tự sửa đơn.
- Tính toán, quy đổi hay diễn giải thông số sử dụng.
- Dùng mô hình dự đoán hoặc trợ lý sinh nội dung để điền lời khuyên, tóm tắt thành chỉ dẫn hay đoán kết luận trong tài liệu niêm phong.
- Cho hỗ trợ viên, thu ngân hoặc quản trị kỹ thuật ký thay vai trò chuyên môn bằng quyền quản trị phần mềm.
- Suy ra quyền thực hiện từ trạng thái “đã thanh toán”, “đã nhận việc”, “đã có tài liệu” hoặc “đã đóng phiếu”.
- Tự tạo đơn mới, hủy đơn nguồn, đổi trạng thái chuyên môn của đơn hoặc phát thông điệp cấp phát từ phiếu yêu cầu này.
- Dùng yêu cầu do người bệnh hoặc người đại diện nhập làm nội dung lệnh thực thi.

Nếu kênh hỗ trợ nhận nội dung nhạy cảm ngoài dự kiến, không chép nội dung đó vào phiếu, thông báo hoặc log. Thực hiện luồng chuyển kênh bảo mật đã được phê duyệt, chỉ ghi tham chiếu chuyển giao cần thiết. Bài không mô tả nội dung trao đổi chuyên môn ở kênh đó.

## 4. Vai trò và quyền hạn tách biệt

Tên chức danh không tự đủ để chứng minh thẩm quyền. Cơ sở cần quản lý danh mục vai trò, phạm vi hành nghề áp dụng, quan hệ với hồ sơ, phân công tại thời điểm nhận việc và cơ chế ủy quyền hợp lệ. BA ghi nhận các điều kiện kiểm tra từ chính sách đã được phê duyệt; không tự đặt ra quyền chuyên môn.

| Vai trò | Quyền trong hệ thống vận hành | Ranh giới phải giữ |
|---|---|---|
| Người gửi hợp lệ | Tạo yêu cầu, theo dõi trạng thái bàn giao thuộc phạm vi được phép | Không sửa đơn hoặc xem hồ sơ ngoài quyền |
| Tiếp nhận/hỗ trợ | Xác minh liên kết hồ sơ, chuyển hàng đợi, giải thích trạng thái hành chính | Không đọc nội dung niêm phong, tư vấn thay đổi hay chọn phương án |
| Điều phối được phân công | Giao việc cho đầu mối phù hợp với danh mục quyền hiện hành | Không lấy việc phân công thay cho thẩm quyền chuyên môn |
| Vai trò có thẩm quyền chuyên môn | Nhận yêu cầu tại miền chuyên môn theo quyền được kiểm tra tại thời điểm truy cập | Việc xem xét và ghi nội dung nằm ngoài chức năng vận hành của bài |
| Hệ thống vận hành | Giữ tác vụ số, kiểm tra phong bì, lưu tham chiếu, ghi dấu | Không giải mã, diễn giải hoặc áp dụng kết quả chuyên môn |
| Thu ngân/đối soát | Xem mã giao dịch và nghĩa vụ thanh toán trong phạm vi tài chính được giao | Không thấy nội dung niêm phong, không lấy chứng từ làm quyền sửa đơn |
| Quản trị kỹ thuật | Duy trì dịch vụ, khôi phục kết nối, quản lý cấu hình theo kiểm soát thay đổi | Không tự cấp quyền chuyên môn cho mình hoặc mở giữ để bỏ qua quy trình |
| Kiểm tra có thẩm quyền | Tra cứu nhật ký theo phạm vi được duyệt | Không có quyền sửa nội dung nguồn hoặc xóa dấu vết |

Quyền truy cập phải được kiểm tra khi thao tác xảy ra, không chỉ lúc tạo phiếu. Người được giao việc có thể đã đổi phân công trước khi mở liên kết. Việc tái phân công phải có dấu vết, không chuyển tiếp tài liệu nhạy cảm bằng cách mở rộng người xem hàng loạt.

## 5. Mô hình trạng thái có giữ và có chủ sở hữu

Nên tách ba trục thay vì dồn mọi việc vào một trường `status`:

1. **Trạng thái bàn giao:** đang xác minh, đã vào hàng đợi, đã có người nhận, đang chờ phong bì, đã ghi nhận tham chiếu, đã hoàn tất bàn giao.
2. **Trạng thái giữ:** tác vụ yêu cầu thay đổi bị giữ; có xung đột hoặc lỗi đối chiếu thì tiếp tục giữ và gắn nhãn cần xử lý.
3. **Trạng thái đơn nguồn:** thuộc miền chuyên môn, phiếu vận hành không được ghi lên trục này.

```mermaid
flowchart TD
    A[Tiếp nhận yêu cầu tối thiểu] --> B{Xác minh liên kết và quyền gửi}
    B -->|Chưa đủ| C[Chờ xác minh hoặc chuyển đầu mối hỗ trợ]
    B -->|Đủ| D[Giữ tác vụ yêu cầu thay đổi]
    D --> E[Phân công đúng hàng đợi có thẩm quyền]
    E --> F[Theo dõi xác nhận nhận việc]
    F --> G[Chờ phong bì kết quả từ miền chuyên môn]
    G --> H{Đối chiếu phong bì và tham chiếu}
    H -->|Không khớp hoặc chưa kiểm chứng được| I[Tiếp tục giữ và chuyển xử lý sai lệch]
    I --> G
    H -->|Khớp siêu dữ liệu hợp lệ| J[Lưu tham chiếu kết quả niêm phong]
    J --> K[Ghi nhận hoàn tất bàn giao hành chính]
    K --> L[Tác vụ thay đổi vẫn bị giữ trong phân hệ này]
```

Không có nhánh “hết thời gian chờ → tự chấp thuận”. Hết thời hạn phản hồi chỉ tạo nhắc việc hoặc chuyển lên đầu mối điều phối theo quy trình đã duyệt. Không tự phát sinh lời khuyên hay suy luận một yêu cầu không được phản hồi là có thể thực hiện.

Không có nhánh “đã ghi nhận tham chiếu → cấp phát”. Bằng chứng tiếp nhận phong bì là bằng chứng trao đổi, không phải quyền thực thi chuyên môn. Nếu toàn hệ thống có quy trình thực hiện khác, quy trình đó phải nhận đầu vào có thẩm quyền tại miền chuyên môn và áp dụng kiểm soát riêng. Phiếu trong bài không cung cấp lối tắt hoặc cơ chế mở giữ thay quy trình đó.

Phạm vi giữ cần nhìn thấy rõ: giữ phiếu yêu cầu và tác vụ tự động định sửa nội dung từ phiếu đó. Không khóa toàn bộ hồ sơ, không vô tình chặn mọi dịch vụ khác, không thay đổi đơn nguồn. BA phải chốt phạm vi giữ với chủ quy trình, bao gồm cách báo lỗi khi hạ tầng không bảo đảm được trạng thái giữ.

## 6. Dữ liệu tối thiểu và kết quả niêm phong

### 6.1 Hợp đồng dữ liệu của phiếu vận hành

| Trường | Mục đích | Kiểm soát |
|---|---|---|
| `requestRef` | Định danh duy nhất phiếu yêu cầu | Dùng để đối chiếu và chống tạo trùng |
| `personRef` | Tham chiếu chủ thể trong phạm vi quyền | Không chứa thông tin nhận dạng trực tiếp trong thông báo |
| `encounterRef` | Liên kết lượt khám nếu đã được xác minh | Không suy từ lịch hẹn; thiếu thì chuyển xác minh |
| `sourceVersionRef` | Tham chiếu chính xác phiên bản đơn nguồn | Chỉ đọc từ nguồn có thẩm quyền; không lưu nội dung thuốc |
| `requestCategory` | Nhãn yêu cầu xem xét chuyên môn | Không chứa phương án, thông số hay kết luận |
| `routingPolicyRef` | Phiên bản quy tắc phân công áp dụng | Có người chịu trách nhiệm ban hành |
| `ownerRoleRef` | Vai trò/đầu mối đang nhận trách nhiệm bàn giao | Kiểm tra quyền hiện hành, không chỉ tin nhãn gửi đến |
| `holdScope` và `holdState` | Phạm vi tác vụ số đang được giữ | Không được diễn giải là trạng thái điều trị |
| `handoffState` | Tiến độ nhận và chuyển việc | Tách khỏi trạng thái đơn nguồn |
| `sealedOutcomeRef` | Tham chiếu mờ tới kết quả trong miền có quyền | Không nhúng nội dung, không là liên kết công khai |
| `envelopeVerification` | Đã kiểm chứng siêu dữ liệu hay đang chờ | Không mang nghĩa thẩm định nội dung chuyên môn |
| `correlationRef` | Nối chuỗi thông điệp và sự kiện kiểm tra | Không thay thế xác thực nguồn gửi |
| `createdAt`, `receivedAt` | Theo dõi thời gian chờ và bàn giao | Đồng hồ và định nghĩa sự kiện nhất quán |

Không có trường phương án thay đổi, liều cũ/mới, nội dung hướng dẫn hoặc kết luận chuyên môn. Không giấu các dữ liệu đó trong `notes`, nhãn trạng thái, tên tệp hay bản xem trước. Danh sách và báo cáo vận hành chỉ hiển thị phần cần thiết cho công việc.

### 6.2 Niêm phong có ý nghĩa gì?

Trong thiết kế bài này, “niêm phong” là ranh giới quyền truy cập: nội dung được quản lý ở miền chuyên môn có cơ chế bảo vệ riêng, hệ thống vận hành không có quyền đọc hay diễn giải. Từ “niêm phong” không đồng nghĩa chỉ đặt một biểu tượng khóa hoặc giấu một cột trên giao diện.

Phong bì bên ngoài chỉ cung cấp tham chiếu và thông tin đủ để kiểm chứng người gửi, phạm vi, liên kết phiên bản, thời điểm và tính toàn vẹn. Cần chặn rò rỉ qua xem trước tệp, công cụ tìm kiếm, thông báo, bản xuất, nhật ký, bộ nhớ đệm và công cụ phân tích. Liên kết phải kiểm tra quyền ở máy chủ mỗi lần truy cập; biết mã tham chiếu không đồng nghĩa được đọc nội dung.

Mã kiểm tra toàn vẹn chỉ giúp phát hiện nội dung không khớp với dấu kiểm tra dự kiến. Nó không tự chứng minh người gửi có thẩm quyền. Kết quả đối chiếu phong bì cần kết hợp nguồn tin cậy, quyền hiện hành, phạm vi và liên kết phiên bản. Nếu dịch vụ kiểm tra không sẵn sàng, ghi “chưa kiểm chứng”, không ghi “hợp lệ”.

Ngay cả phong bì hợp lệ cũng không cho hệ thống vận hành biết kết luận bên trong. Vì vậy mô hình chỉ dùng trạng thái **đã ghi nhận tham chiếu**, không đặt cờ “được đổi”, “không cần xem xét” hay bất kỳ mã nào mã hóa kết luận chuyên môn.

## 7. Bàn giao, lỗi và cạnh tranh cập nhật

### 7.1 Bàn giao phải có xác nhận

Gửi thành công thông báo chưa phải có người nhận trách nhiệm. Cần phân biệt thông điệp đã đến cổng tích hợp, hàng đợi đã tiếp nhận và vai trò được phân công đã nhận việc. Mỗi điểm có dấu thời gian, nguồn xác nhận và cơ chế nhắc việc riêng.

Màn hình tiếp nhận chỉ thông báo “đã tiếp nhận yêu cầu”, “đang chuyển đầu mối phù hợp” hoặc “đã ghi nhận tham chiếu phản hồi”. Không hiển thị câu có thể bị hiểu là đã được thay đổi nội dung đơn.

### 7.2 Trường hợp cần giữ nguyên ranh giới

| Sự kiện | Cách xử lý vận hành | Việc không được làm |
|---|---|---|
| Gửi lặp cùng yêu cầu | Đối chiếu khóa chống lặp và trả về mã phiếu đã có; ghi sự kiện phát lại | Tạo thêm hành động chuyên môn hoặc thêm giao dịch tài chính |
| Phong bì đến trước xác nhận nhận việc | Lưu ở vùng chờ đối chiếu có kiểm soát; kiểm chứng chuỗi liên kết | Bỏ qua kiểm tra chủ thể và nguồn gửi |
| Nguồn báo có phiên bản đơn mới | Gắn xung đột phiên bản, tiếp tục giữ, chuyển đầu mối kiểm tra liên kết | Tự chuyển kết quả cũ sang phiên bản mới |
| Sai chủ thể hoặc sai phiếu | Cách ly thông điệp theo quyền và chuyển xử lý sai lệch | Gắn vào hồ sơ gần giống hoặc thử đọc nội dung để đoán |
| Vai trò nhận đã hết quyền | Chặn truy cập, chuyển điều phối phân công lại, giữ dấu lần thử | Duy trì quyền bằng bản sao tài liệu |
| Hết thời hạn phản hồi | Nhắc việc hoặc chuyển cấp điều phối theo chính sách | Tự kết luận hoặc tự mở giữ |
| Không xác thực được phong bì | Ghi nhận chưa kiểm chứng; giữ nguyên tác vụ | Tin tên tệp, hình ảnh chữ ký hoặc trường tự khai |
| Có phong bì đính chính | Lưu tham chiếu mới cùng liên kết phiên bản trước, kiểm chứng lại | Ghi đè hoặc xóa dấu tham chiếu đã nhận |
| Người gửi rút yêu cầu | Ghi nhận rút phiếu hành chính và thông báo đầu mối đã nhận theo quy trình | Hủy hay phục hồi đơn nguồn bằng việc rút phiếu |
| Mất kết nối khi lưu tham chiếu | Tra cứu bằng mã tương quan, phát lại an toàn và đối chiếu trạng thái | Giả lập hoàn tất để làm sạch hàng đợi |

Cơ chế chống lặp không chỉ ở giao diện. Cổng tiếp nhận và bộ xử lý thông điệp phải nhận biết cùng một sự kiện được gửi lại. Việc ghi phiếu và ghi sự kiện bàn giao cần có cơ chế phát hiện thiếu một phía để vận hành đối chiếu, không làm mất trách nhiệm chỉ vì kết nối gián đoạn.

## 8. Liên kết với viện phí nhưng không biến tiền thành thẩm quyền

Yêu cầu xem xét không tự làm thay đổi khoản phải thu, quyền lợi bảo hiểm, chứng từ đã phát hành hoặc nghĩa vụ thanh toán. Thu ngân chỉ được nhìn phần liên kết chứng từ thuộc phạm vi tài chính và trạng thái xử lý hành chính cần thiết.

Nếu sau này có nghiệp vụ tài chính được cấp có thẩm quyền cho phép, cần một quy trình riêng với chứng từ và căn cứ phù hợp. Không lấy việc tạo phiếu hoặc nhận phong bì làm lệnh tự động hủy thu, hoàn tiền, điều chỉnh yêu cầu bảo hiểm hay phân bổ lại chi phí.

BA cần tách rõ:

- Phần người bệnh chịu và trạng thái thực thu từ người bệnh.
- Phần bên chi trả hoặc bảo hiểm được xác nhận chịu, cùng trạng thái đối soát và công nợ tương ứng.
- Khoản chưa xác định trách nhiệm hoặc còn chờ căn cứ; không mặc định chuyển sang người bệnh.
- Mọi điều chỉnh tài chính được phê duyệt riêng, liên kết chứng từ trước đó và dấu người thực hiện.

Lịch hẹn bị trùng, yêu cầu gộp hồ sơ, hủy dịch vụ đã thu tiền hoặc điều chỉnh kết quả ở phân hệ khác không được tự động đổi chủ thể hay phiên bản của phiếu đang giữ. Chúng là sự kiện liên quan cần xác minh liên kết. Gộp hồ sơ phải có quy trình phê duyệt và lưu vết riêng; không thay tham chiếu bằng so khớp tên. Hủy dịch vụ đã thu tiền phải qua đối soát và hoàn/điều chỉnh theo thẩm quyền riêng; không suy ra từ trạng thái phiếu này.

## 9. Sản phẩm mẫu: hoàn tất bàn giao nhưng không thực hiện thay đổi

### 9.1 Dữ kiện

Cơ sở giả lập `CS-DEMO` có hồ sơ `HS-DEMO`, lịch hẹn `LH-DEMO` và lượt khám đã được xác minh `LK-DEMO`. Tham chiếu đơn nguồn là `RX-DEMO/rev-A`. Phiếu yêu cầu có mã `YC-DEMO`; nội dung duy nhất ở phiếu hành chính là nhãn yêu cầu xem xét chuyên môn. Không có nội dung thuốc hoặc thông số sử dụng trong dữ liệu tình huống.

Danh mục quyền đã được cơ sở giả lập phê duyệt xác định hàng đợi `HD-DEMO` và vai trò nhận việc `ROLE-DEMO`. Phân hệ vận hành không được ghi vào đơn nguồn, không có khóa đọc nội dung kết quả và không được tạo lệnh cấp phát. Trạng thái giữ chỉ bao phủ tác vụ thay đổi từ `YC-DEMO`.

Kết quả chuyên môn, nếu được miền có quyền tạo ra, chỉ được biết qua tham chiếu mờ `KQ-DEMO/rev-A`. Tình huống không cung cấp và không yêu cầu người học đưa ra bất kỳ quyết định chuyên môn nào.

### 9.2 Dòng sự kiện cần phân tích

- Kênh tiếp nhận xác minh quyền gửi và liên kết hồ sơ, lượt khám, phiên bản; không dùng riêng lịch hẹn làm bằng chứng.
- Hệ thống tạo `YC-DEMO`, ghi phạm vi giữ và bàn giao đến `HD-DEMO`.
- Đầu mối xác nhận nhận việc. Phiếu chuyển sang chờ phong bì; trạng thái giữ không đổi.
- Một thông điệp chứa tham chiếu `KQ-DEMO/rev-A` đến từ cổng tích hợp. Bộ kiểm chứng đối chiếu siêu dữ liệu và quyền, không đọc nội dung niêm phong.
- Khi việc đối chiếu thành công, hệ thống lưu tham chiếu cùng dấu nhận và xác nhận đã chuyển tới kênh có quyền. Phiếu có thể hoàn tất phần bàn giao hành chính; tác vụ thay đổi trong phân hệ này vẫn bị giữ.

Không có sự kiện lựa chọn phương án, sửa đơn hoặc thực hiện cấp phát trong dòng sự kiện trên. Không được tự thêm sự kiện đó để làm tình huống có vẻ “kết thúc trọn vẹn”.

### 9.3 Các nhánh kiểm chứng độc lập

**Nhánh gửi lại:** Cổng tích hợp gửi lại cùng thông điệp. Hệ thống nhận biết phát lại, liên kết về sự kiện đã ghi và không tạo thêm tác vụ hoặc chứng từ. Đây là kiểm tra tính nhất quán vận hành, không phải kiểm tra nội dung chuyên môn.

**Nhánh sai phiên bản:** Nguồn chuyên môn báo tham chiếu hiện hành đã khác `RX-DEMO/rev-A` trong khi phong bì vẫn gắn phiên bản đó. Hệ thống ghi xung đột, duy trì giữ và chuyển đầu mối xác minh. Không tự thay tham chiếu nguồn để làm cho phong bì khớp.

**Nhánh thu ngân hỏi tiến độ:** Thu ngân được thấy mã phiếu và trạng thái bàn giao cần thiết, không thấy tài liệu niêm phong. Chứng từ đang có giữ nguyên cho tới khi có quy trình tài chính riêng đủ căn cứ. Không có kết luận về khoản thu mới, hoàn tiền hay phần bảo hiểm trong tình huống này.

### 9.4 Bằng chứng chấp nhận của tình huống

- Truy được liên kết `HS-DEMO` → `LK-DEMO` → `RX-DEMO/rev-A` → `YC-DEMO` trong đúng phạm vi quyền.
- Có bằng chứng nhận việc, mã tương quan và kết quả kiểm chứng phong bì; không có bản sao nội dung chuyên môn ở phiếu hay log.
- Ghi nhận tham chiếu không làm thay đổi đơn nguồn, không tạo hành động cấp phát và không phát sinh chứng từ tài chính.
- Tác vụ thay đổi giữ nguyên; nhánh sai phiên bản không được coi là đã đối chiếu hợp lệ.
- Đóng phần bàn giao hành chính không bị các hệ thống khác diễn giải thành quyền thực hiện thay đổi.

### 9.5 Phiếu bàn giao đầu ra hoàn chỉnh

Sau luồng chính ở mục 9.2, phiếu hành chính được đọc lại như sau. Đây là bộ dữ liệu và quy tắc minh họa, không phải tài nguyên FHIR đã triển khai; các nhãn trạng thái chỉ mô tả chức năng giới hạn của bài.

| Thành phần đầu ra | Giá trị giả lập / bằng chứng phải có |
|---|---|
| Chủ thể và ngữ cảnh đã đối chiếu | `personRef=HS-DEMO`, `encounterRef=LK-DEMO`; `LH-DEMO` chỉ là lịch hẹn liên quan |
| Phiếu và phiên bản nguồn | `requestRef=YC-DEMO`, `sourceVersionRef=RX-DEMO/rev-A`; không có bản sao nội dung đơn |
| Nhãn yêu cầu | “Yêu cầu được người có thẩm quyền xem xét”; không chứa phương án hoặc kết luận |
| Đường bàn giao | `HD-DEMO` → `ROLE-DEMO`, kèm tham chiếu phiên bản chính sách phân công đã dùng và bằng chứng xác nhận nhận việc |
| Tiến độ cuối luồng chính | `handoffState=hoàn tất bàn giao hành chính`; có dấu nhận và xác nhận chuyển tới kênh có quyền |
| Phạm vi và trạng thái giữ | `holdScope=tác vụ thay đổi từ YC-DEMO`, `holdState=đang giữ`; đơn nguồn không bị sửa và dịch vụ không liên quan không bị khóa |
| Kết quả ở miền riêng | `sealedOutcomeRef=KQ-DEMO/rev-A`; `envelopeVerification=đã đối chiếu siêu dữ liệu`, không có nội dung hay mã hóa kết luận |
| Chuỗi bằng chứng | Mã tương quan `COR-DEMO`, dấu thời gian thực tế của từng sự kiện nhận/giao, nguồn gửi đã xác minh và kết quả kiểm tra quyền tại lúc thao tác |
| Tác động ngoài phạm vi | Không ghi đơn nguồn, không tạo tác vụ cấp phát, không phát sinh điều chỉnh chứng từ hoặc nghĩa vụ thanh toán |

Phiếu chỉ được ghi hoàn tất bàn giao khi có đủ bằng chứng ở luồng chính. Mục 9.3 là các nhánh độc lập: không ghép nhánh sai phiên bản vào phiếu mẫu rồi vẫn giữ nhãn “đã đối chiếu”. Nếu phiên bản xung đột, đầu ra tương ứng phải là “chờ xử lý sai lệch”, không hoàn tất đối chiếu phong bì, giữ nguyên tác vụ và lưu dấu chuyển xác minh.

### 9.6 Vì sao chọn thiết kế này?

1. **Tách tiến độ khỏi quyền thực thi:** Hai trường bàn giao và giữ cho phép chứng minh đã làm xong phần hành chính mà không tạo quyền sửa đơn. Hợp đồng sự kiện với bên nhận phải ghi rõ sự kiện hoàn tất không phải lệnh thực hiện.
2. **Khóa liên kết vào phiên bản cụ thể:** `RX-DEMO/rev-A` là căn cứ đối chiếu, không phải tham chiếu luôn chạy theo bản mới nhất. Điều này giúp phát hiện kết quả gắn bản cũ thay vì âm thầm đổi liên kết để hợp thức hóa.
3. **Chỉ trao đổi tham chiếu mờ:** Phiếu đủ khả năng chứng minh đã chuyển đúng đầu mối nhưng không đủ dữ liệu để suy ra nội dung bên trong. Cùng ranh giới này phải được áp dụng cho tìm kiếm, thông báo và xuất báo cáo, không chỉ màn hình chi tiết.
4. **Phân biệt tính toàn vẹn và thẩm quyền:** Dấu kiểm tra khớp không thay thế kiểm tra quyền hiện hành và nguồn gửi. Một liên kết đúng mã nhưng người truy cập đã hết quyền vẫn phải bị từ chối.

### 9.7 Tiêu chí nghiệm thu Given–When–Then

| Mã | Given — điều kiện | When — sự kiện | Then — đầu ra kiểm chứng được |
|---|---|---|---|
| AC-01 | `YC-DEMO` đang giữ, đúng chủ thể và phiên bản, đầu mối đã nhận việc | Phong bì đến từ nguồn được tin cậy và đối chiếu siêu dữ liệu thành công | Lưu `KQ-DEMO/rev-A` và dấu bàn giao; tác vụ vẫn giữ, không ghi đơn nguồn hoặc chứng từ |
| AC-02 | Mã sự kiện và `COR-DEMO` đã được ghi thành công | Cổng gửi lại chính sự kiện đó | Trả liên kết về lần xử lý trước, lưu dấu phát lại; không thêm phiếu, tác vụ hoặc chứng từ |
| AC-03 | Phong bì gắn `RX-DEMO/rev-A`, nguồn xác nhận bản hiện hành đã khác | Bộ đối chiếu phát hiện lệch phiên bản | Ghi xung đột, giữ tác vụ, chuyển xác minh; không tự đổi tham chiếu và không báo đối chiếu thành công |
| AC-04 | Vai trò từng được phân công nhưng quyền hiện hành đã hết | Người đó mở tham chiếu | Từ chối truy cập, ghi dấu theo quyền, chuyển điều phối; không mở nội dung niêm phong hoặc cấp lại quyền ngầm |
| AC-05 | Đơn nguồn và chứng từ chưa có thay đổi nào trong luồng này | Bên nhận đọc sự kiện hoàn tất bàn giao | Chỉ cập nhật tiến độ trao đổi được phép; kiểm tra trước/sau chứng minh không có lệnh chuyên môn hay điều chỉnh tài chính |

## 10. Nhật ký và chỉ số vận hành

Nhật ký nên trả lời ai gửi, ai được phân công, ai nhận việc, tác vụ nào bị giữ, tham chiếu phiên bản nào được dùng, nguồn phong bì nào được kiểm chứng và lần đối chiếu nào thất bại. Nhật ký không cần chứa nội dung chuyên môn để chứng minh những việc đó.

Tách hai mục đích:

- **Nguồn gốc và phiên bản:** ai tạo/cập nhật phong bì hoặc tham chiếu, nó liên quan đến bản nào trước đó, hoạt động nào tạo ra bản ghi hiện tại.
- **Kiểm tra truy cập và sự kiện:** ai thử xem hoặc thao tác, quyền có được chấp nhận không, lúc nào, trên phạm vi nào.

FHIR R4 `Provenance` mô tả nguồn gốc của tài nguyên và hoạt động liên quan đến phiên bản; `AuditEvent` phục vụ dấu sự kiện kiểm tra, bao gồm mục đích bảo mật. Bài sử dụng sự phân biệt này để thiết kế hai loại bằng chứng, không coi việc có một nhật ký là đã có đầy đủ mọi kiểm soát. [HL7: Provenance](https://hl7.org/fhir/R4/provenance.html), [HL7: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Nhật ký cần cơ chế bảo vệ khỏi sửa/xóa trái phép, phân quyền tra cứu và chính sách lưu giữ do cơ sở phê duyệt. Nếu cần sửa thông tin hành chính, lưu sự kiện đính chính gắn bản trước thay vì xóa dấu cũ. Không ghi token truy cập hoặc liên kết cho phép đọc trực tiếp tài liệu vào nhật ký rộng quyền.

Chỉ số phù hợp với phạm vi bài:

| Chỉ số | Dùng để nhìn thấy | Không dùng để suy ra |
|---|---|---|
| Thời gian từ tiếp nhận đến có người nhận việc | Điểm nghẽn bàn giao | Mức độ phù hợp của nội dung chuyên môn |
| Tỷ lệ yêu cầu thiếu liên kết phiên bản | Chất lượng dữ liệu đầu vào | Đơn nguồn có sai nội dung hay không |
| Số phiếu đang giữ theo lý do vận hành | Hàng đợi cần điều phối | Cần lựa chọn hay thay đổi thuốc gì |
| Tỷ lệ phong bì chưa kiểm chứng hoặc sai liên kết | Vấn đề tích hợp và phân quyền | Kết luận bên trong phong bì |
| Số lần thử truy cập trái quyền | Hiệu lực kiểm soát truy cập | Quyền chuyên môn của người dùng chỉ từ chức danh |

Không đặt chỉ tiêu “đóng càng nhanh càng tốt” mà thiếu điều kiện đối chiếu và bảo toàn giữ. Chỉ số năng suất không được thưởng cho việc bỏ qua ranh giới quyền hạn.

## 11. Những yêu cầu BA cần chốt với chủ quy trình

Trước khi nghiệm thu chức năng, cần có câu trả lời được phê duyệt cho các điểm sau:

- Ai sở hữu hàng đợi, ai nhận trách nhiệm khi chưa có người nhận việc và cơ chế chuyển cấp hành chính là gì?
- Quyền được xác minh từ nguồn nào, vào thời điểm nào, cho cơ sở và hồ sơ nào?
- Chính xác tác vụ nào bị giữ? Cách chứng minh giữ không ghi vào đơn nguồn hoặc chặn nhầm dịch vụ không liên quan là gì?
- Dữ liệu tối thiểu nào được nhận ở phiếu, và phần phát sinh ngoài phạm vi được chuyển sang kênh bảo mật ra sao?
- Phong bì nào được tin cậy, liên kết phiên bản nào phải khớp, lỗi nào buộc chờ kiểm chứng?
- “Hoàn tất bàn giao” có hợp đồng sự kiện rõ ràng để không bị dùng làm tín hiệu thực thi không?
- Trường hợp đổi phân công, rút yêu cầu, phát lại, sai phiên bản và mất kết nối được xử lý mà không làm mất dấu như thế nào?
- Phân hệ tài chính nhìn thấy phần nào, và điều gì ngăn trạng thái phiếu làm phát sinh điều chỉnh thu hoặc quyền lợi bảo hiểm?

Điểm cốt lõi là **đủ khả năng theo dõi trách nhiệm nhưng không vượt sang quyền quyết định**. Một hệ thống vận hành tốt chứng minh được yêu cầu đã đến đúng nơi, được giữ đúng phạm vi và có dấu tham chiếu đúng quyền. Nó không cần biết, không được đoán và không được thực hiện nội dung chuyên môn trong yêu cầu đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng “đã đóng phiếu” để mở giữ hoặc ghi lên đơn | Gộp tiến độ hành chính với quyền thực thi; hệ thống vượt phạm vi dù không có căn cứ chuyên môn | Tách `handoffState` khỏi `holdState`, bỏ mọi quyền ghi đơn của luồng này; kiểm thử đóng phiếu vẫn giữ tác vụ |
| Tự sửa tham chiếu sang phiên bản mới nhất để phong bì khớp | Không lưu căn cứ phiên bản ban đầu; làm mất khả năng phát hiện phản hồi gắn bản cũ | Giữ tham chiếu gốc, ghi xung đột và chuyển xác minh; nếu có liên kết được xác nhận lại phải lưu bằng chứng riêng, không ghi đè lịch sử |
| Chỉ ẩn cột tài liệu nhưng vẫn cho tìm kiếm hoặc xuất nội dung niêm phong | Phân quyền chỉ ở giao diện; người không có quyền vẫn thu được nội dung qua kênh khác | Không nhận nội dung vào miền vận hành, kiểm tra quyền tại máy chủ, kiểm thử cả thông báo, tìm kiếm, log và xuất dữ liệu |
| Tin chữ ký hiển thị hoặc dấu toàn vẹn là đủ để kết luận phong bì hợp lệ | Nhầm dữ liệu không bị sửa với người gửi có thẩm quyền; có thể gắn phản hồi sai nguồn hoặc sai phạm vi | Đối chiếu nguồn tin cậy, quyền hiện hành, chủ thể, phiếu và phiên bản; dịch vụ kiểm chứng lỗi thì ghi “chưa kiểm chứng” |
| Gửi lại thông điệp sau lỗi mạng và tạo phiếu mới mỗi lần | Không có khóa chống lặp tại nơi xử lý; trách nhiệm bị chia ra nhiều phiếu, báo cáo bị đếm trùng | Dùng mã sự kiện ổn định, trả kết quả đã lưu cho phát lại và ghi dấu lần nhận; đối chiếu sau mất kết nối trước khi báo hoàn tất |
| Lấy “đã thanh toán” hoặc “đã nhận kết quả” làm căn cứ hoàn/đổi khoản thu | Nối thẳng trạng thái bàn giao sang tài chính; làm sai nghĩa vụ người bệnh và bên chi trả | Không phát sinh điều chỉnh từ phiếu này; tách chứng từ, căn cứ và phê duyệt tài chính riêng, giữ phần chưa rõ trách nhiệm ở trạng thái chờ xác minh |

## Bài thực hành

Các bài độc lập dùng dữ liệu giả lập và chỉ yêu cầu sản phẩm phân tích vận hành. Không mở, mô tả hoặc đoán nội dung chuyên môn trong bất kỳ tham chiếu nào.

### Bài 1 — Lập bộ tham chiếu tối thiểu

**Đầu vào:** `HS-01` là hồ sơ đã xác minh; `LH-11` là lịch hẹn; `LK-21` là lượt khám đã xác minh thuộc `HS-01`; `RX-31/rev-1` là tham chiếu phiên bản nguồn liên kết với `LK-21` do nguồn có quyền cung cấp. Người gửi có quyền tạo `YC-41`. Chính sách giao việc và hàng đợi đã được xác nhận riêng.

**Đầu ra:** Lập bảng giá trị cho `requestRef`, `personRef`, `encounterRef`, `sourceVersionRef`, `requestCategory`; giải thích vì sao không dùng `LH-11` thay lượt khám. Nêu hai loại dữ liệu không được thêm vào phiếu hành chính.

### Bài 2 — Phát lại và xung đột phiên bản

**Đầu vào:** `YC-52` tham chiếu `RX-52/rev-A`, đang giữ và đã có đầu mối nhận việc. Sự kiện `E-52` với mã tương quan `COR-52` đã lưu thành công tham chiếu mờ `KQ-52/rev-A`, nhưng phản hồi về cổng bị mất; chưa có xác nhận bàn giao cuối. Cổng gửi lại nguyên `E-52`. Sau đó nguồn tin cậy báo bản hiện hành là `RX-52/rev-B`; phong bì mới `E-53` vẫn gắn bản A.

**Đầu ra:** Viết bảng hai lần xử lý cho `E-52` phát lại và `E-53`: số phiếu hành chính, trạng thái đối chiếu, dấu cần lưu, phạm vi giữ và việc có được tự đổi tham chiếu không. Không ghép hai phong bì thành một kết luận.

### Bài 3 — Quyền xem và trách nhiệm tài chính

**Đầu vào:** `YC-63` đã hoàn tất bàn giao nhưng tác vụ vẫn giữ. Chính sách giả lập cho hỗ trợ xem tiến độ tối thiểu, thu ngân xem chứng từ và tiến độ cần thiết, kiểm tra viên xem nhật ký theo phạm vi; một điều phối viên đã hết quyền. Chứng từ dịch vụ độc lập `CT-63` có tổng nghĩa vụ 1.200.000 đồng: người bệnh chịu 300.000 đồng và đã nộp đủ; bảo hiểm đã xác nhận chịu 900.000 đồng nhưng chưa thanh toán. Không có căn cứ điều chỉnh tài chính mới. Không vai trò nào trong bài được đọc nội dung niêm phong qua phân hệ vận hành.

**Đầu ra:** Lập ma trận bốn vai trò trên với phần được xem và phần bị chặn; tính công nợ từng bên còn lại. Kết luận việc hoàn tất bàn giao có làm phát sinh hoàn tiền, chuyển nợ sang người bệnh hoặc sửa đơn không, kèm lý do.

### Bài 4 — Đặc tả nghiệm thu khi kiểm chứng gián đoạn

**Đầu vào:** `YC-74` đã vào hàng đợi nhưng chưa có người xác nhận nhận việc. Phong bì `E-74` đến trước, dịch vụ kiểm chứng quyền tạm không sẵn sàng. Sau đó dịch vụ phục hồi và đầu mối được phân công nhận việc, nhưng chưa có kết quả đối chiếu siêu dữ liệu. Đồng thời có thông báo cần xem xét gộp `HS-74` với hồ sơ khác; chưa có phê duyệt gộp.

**Đầu ra:** Viết bốn tiêu chí Given–When–Then lần lượt cho: tiếp nhận phong bì sớm, lỗi dịch vụ kiểm chứng, khôi phục và nhận việc, thông báo gộp chưa được duyệt. Nêu trạng thái bàn giao cuối đoạn dữ kiện, bất biến về giữ tác vụ và hai bằng chứng phải lưu. Không tự bổ sung kết quả kiểm chứng thành công hoặc quyết định gộp.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** `requestRef=YC-41`, `personRef=HS-01`, `encounterRef=LK-21`, `sourceVersionRef=RX-31/rev-1`, `requestCategory=yêu cầu được người có thẩm quyền xem xét`. `LH-11` chỉ tổ chức thời gian, không chứng minh ngữ cảnh lượt khám hay quan hệ với phiên bản nguồn. Không thêm nội dung đơn và không thêm kết luận/phương án chuyên môn, kể cả ở ghi chú tự do, vì phiếu chỉ phục vụ chuyển giao tối thiểu.

**Bài 2.** Kết quả mong đợi:

| Lần xử lý | Số phiếu | Đối chiếu và dấu phải lưu | Giữ và liên kết |
|---|---|---|---|
| Nhận lại `E-52` | Vẫn một phiếu `YC-52` | Nhận diện phát lại, liên kết bản ghi đã lưu cùng `COR-52`, không tạo thêm tham chiếu kết quả; chưa tuyên bố hoàn tất khi thiếu xác nhận cuối | Tác vụ vẫn giữ, `sourceVersionRef` không đổi |
| Nhận `E-53` sau thông báo bản B | Vẫn một phiếu `YC-52` | Ghi xung đột phiên bản và sự kiện chuyển đầu mối xác minh; không đánh dấu phong bì mới đã đối chiếu hợp lệ | Tiếp tục giữ, không tự đổi bản A thành B và không xóa `KQ-52/rev-A` đã nhận |

Phát lại là lần nhận lại cùng sự kiện, còn `E-53` là sự kiện khác phải kiểm tra độc lập. Hai việc không cho phép nhân bản công việc hoặc hợp thức hóa liên kết mới.

**Bài 3.** Ma trận tối thiểu:

| Vai trò | Được xem | Bị chặn trong phân hệ vận hành |
|---|---|---|
| Hỗ trợ | Mã phiếu và tiến độ thuộc hồ sơ được giao | Nội dung niêm phong, chứng từ ngoài quyền, mọi thao tác sửa đơn |
| Thu ngân | `CT-63`, nghĩa vụ từng bên và tiến độ cần thiết | Nội dung niêm phong, mở giữ, thay đổi đơn |
| Kiểm tra viên | Nhật ký được phê duyệt trong phạm vi kiểm tra | Sửa/xóa dấu và dùng quyền kiểm tra để mở tài liệu chuyên môn |
| Điều phối viên đã hết quyền | Không truy cập phiếu bằng phân công cũ; hệ thống ghi dấu từ chối theo chính sách | Nội dung phiếu và thao tác điều phối bằng quyền đã hết hiệu lực |

Người bệnh còn nợ `300.000 − 300.000 = 0` đồng; bảo hiểm còn nợ `900.000 − 0 = 900.000` đồng. Tổng chưa thu là 900.000 đồng, không phải khoản tự chuyển cho người bệnh. Hoàn tất bàn giao không tạo hoàn tiền, đổi bên chịu phí hoặc sửa đơn, vì không có căn cứ và quy trình riêng được phê duyệt cho những việc đó.

**Bài 4.** Bốn tiêu chí chấp nhận mẫu:

1. **Given** chưa có xác nhận nhận việc, **When** nhận `E-74`, **Then** giữ ở vùng chờ đối chiếu có kiểm soát và ghi nguồn/mã tương quan, không báo hoàn tất bàn giao.
2. **Given** dịch vụ kiểm chứng quyền không sẵn sàng, **When** thử đối chiếu, **Then** ghi “chưa kiểm chứng” và lỗi dịch vụ, không dùng lần thử làm bằng chứng quyền hợp lệ.
3. **Given** dịch vụ đã phục hồi và đầu mối xác nhận nhận việc, **When** cập nhật tiến độ, **Then** lưu bằng chứng nhận việc, lập việc đối chiếu lại; chưa ghi đối chiếu thành công khi chưa có kết quả.
4. **Given** thông báo gộp hồ sơ chưa được phê duyệt, **When** hệ thống nhận thông báo, **Then** ghi sự kiện cần xác minh liên kết, không đổi chủ thể hoặc phiên bản tham chiếu của `YC-74`.

Trạng thái cuối là đã có người nhận việc, đang chờ đối chiếu phong bì, chưa hoàn tất bàn giao. Tác vụ từ yêu cầu luôn bị giữ và đơn nguồn không đổi. Ít nhất phải lưu dấu nhận/nhận việc và chuỗi lần kiểm chứng lỗi/chờ kiểm chứng; dấu thông báo gộp là bằng chứng bổ sung, không phải bằng chứng gộp thành công. Không suy ra kết quả chỉ từ việc hạ tầng đã hoạt động trở lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã vào hàng đợi” khác “đã có người nhận trách nhiệm”?
2. “Giữ tác vụ số” có mang nghĩa thay đổi việc sử dụng thuốc hay dừng chăm sóc không?
3. Phong bì hợp lệ về siêu dữ liệu có cho phép hệ thống suy ra hoặc tóm tắt kết luận niêm phong không?
4. Tại sao phải kiểm tra quyền khi mở tham chiếu, dù người đó từng nhận việc?
5. Bằng chứng nguồn gốc phiên bản khác bằng chứng truy cập bị từ chối ở điểm nào?
6. Vì sao biết mã tham chiếu hoặc có dấu toàn vẹn khớp chưa đủ để được truy cập nội dung?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Vào hàng đợi chỉ xác nhận hạ tầng đã tiếp nhận; nhận trách nhiệm cần dấu xác nhận của đầu mối được phân công. Nếu gộp hai mốc, yêu cầu có thể bị bỏ quên dù màn hình trông như đã giao xong.
2. Không. Nó chỉ ngăn tác vụ số thuộc yêu cầu thay đổi trong phân hệ vận hành; không có nội dung hoặc thẩm quyền để phát chỉ dẫn chuyên môn cho người bệnh.
3. Không. Kiểm chứng bên ngoài chứng minh các liên kết và nguồn theo chính sách, không trao quyền đọc hay diễn giải nội dung. Ngay cả nhãn tóm tắt kết luận cũng có thể vượt ranh giới đã thiết kế.
4. Phân công và quyền có thể hết hiệu lực hoặc đổi phạm vi sau lúc nhận việc. Kiểm tra tại thời điểm truy cập ngăn phân công cũ trở thành quyền truy cập kéo dài ngoài ý muốn.
5. Bằng chứng nguồn gốc mô tả ai/hoạt động nào tạo hoặc sửa một phiên bản và quan hệ với bản trước; bằng chứng truy cập ghi một sự kiện thử thao tác cùng kết quả kiểm tra quyền. Cần cả hai mục đích, không lấy lịch sử tạo bản ghi thay log kiểm soát truy cập.
6. Mã tham chiếu giúp tìm đúng đối tượng, dấu toàn vẹn giúp phát hiện sai khác, nhưng không tự chứng minh danh tính hay quyền của người đang mở. Truy cập vẫn phải được xác thực và cho phép đúng phạm vi ở miền quản lý nội dung; phân hệ vận hành không được mở nội dung này.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt được hồ sơ, lịch hẹn, lượt khám, phiên bản đơn và phiếu yêu cầu trong từng liên kết minh họa.
- [ ] Sơ đồ không có đường từ nhận phong bì, quá hạn hoặc đóng phiếu sang mở giữ, sửa đơn hay thực hiện cấp phát.
- [ ] Phạm vi giữ chỉ rõ tác vụ từ yêu cầu; kiểm thử không khóa dịch vụ không liên quan và không ghi đơn nguồn.
- [ ] Bộ trường hành chính không chứa nội dung thuốc, thông số sử dụng, phương án hoặc mã hóa kết luận chuyên môn.
- [ ] Phân công có chủ sở hữu và bằng chứng nhận việc riêng, không dùng xác nhận cổng nhận thay xác nhận trách nhiệm.
- [ ] Phong bì được đối chiếu nguồn, quyền hiện hành, chủ thể, phiếu và phiên bản; lỗi dịch vụ không được báo là hợp lệ.
- [ ] Gửi lặp, phản hồi mất kết nối và sai phiên bản có kết quả mong đợi cụ thể, không nhân bản hoặc tự đổi liên kết.
- [ ] Quyền được thử lại khi truy cập; tìm kiếm, thông báo, xuất dữ liệu và log không làm lộ nội dung niêm phong.
- [ ] Nhật ký phân biệt nguồn gốc phiên bản với sự kiện truy cập; bản đính chính không xóa dấu bản trước.
- [ ] Hoàn tất bàn giao không tự đổi phần người bệnh/bảo hiểm chịu, không điều chỉnh chứng từ hoặc tạo giao dịch hoàn tiền.
- [ ] Bốn bài thực hành và sáu câu hỏi có đáp án khớp số trong phần thu gọn, không yêu cầu quyết định chuyên môn.
- [ ] Nguồn tham khảo dẫn đúng tài liệu chính thức; mô hình giữ và niêm phong được nhận diện là thiết kế học tập, không gán thành quy tắc bắt buộc của HL7.

## Tài liệu tham khảo

Các trang dưới đây là tài liệu chính thức, được dùng ở phiên bản FHIR R4 cố định. Chúng hỗ trợ phân biệt tài nguyên, công việc và bằng chứng; không thay thế quy định pháp luật áp dụng, chính sách cơ sở hoặc xác nhận thẩm quyền chuyên môn. Mô hình giữ và kết quả niêm phong trong bài là thiết kế giới hạn phạm vi cho tình huống học tập, không phải quy tắc bắt buộc do HL7 ban hành.

- [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): công việc và trạng thái thực hiện công việc.
- [HL7 FHIR R4 — MedicationRequest](https://hl7.org/fhir/R4/medicationrequest.html): phân biệt đối tượng yêu cầu chuyên môn với phiếu vận hành.
- [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): nguồn gốc và liên kết phiên bản tài nguyên.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): sự kiện phục vụ kiểm tra và bảo mật.
