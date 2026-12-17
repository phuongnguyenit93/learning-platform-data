# Chuẩn bị bộ hồ sơ được phép bàn giao cho cơ sở tiếp nhận

> **Trọng tâm bài học:** thiết kế gói hồ sơ tối thiểu mà từng vai trò ở cơ sở nhận được phép tiếp cận và đối chiếu đúng chủ thể, lượt nguồn, phiên bản. **Nguyên tắc cốt lõi:** chỉ phát hành khi mục đích, thẩm quyền và phạm vi từng thành phần còn phù hợp; đóng bàn giao dựa trên xác nhận nghiệp vụ đúng gói, không dựa riêng vào tín hiệu truyền thành công.

## Mục tiêu học tập

- Phân biệt sáu loại đối tượng thường bị trộn vào một “bộ hồ sơ chuyển tiếp”.
- Lập ma trận mục đích – người nhận – phạm vi – bằng chứng cho phép đối với từng thành phần.
- Thiết kế danh mục bàn giao có mã tài liệu, phiên bản, trạng thái và nguồn gốc.
- Tách xác nhận vận chuyển kỹ thuật khỏi xác nhận nhận đủ, nhận đúng và tiếp nhận người bệnh.
- Xử lý thay thế tài liệu, thu hồi quyền truy cập và ngoại lệ mà không xóa lịch sử hoặc chuyển sai trách nhiệm tài chính.

## 1. Bàn giao đủ cho mục đích, không bàn giao toàn bộ vì thuận tiện

Trong chuyển tiếp phục vụ, cơ sở gửi cần chuẩn bị một bộ hồ sơ mà bên nhận **được phép tiếp cận, có thể hiểu và có thể đối chiếu đúng phiên bản**. Việc có thể xuất toàn bộ hồ sơ từ hệ thống không có nghĩa toàn bộ nội dung đó được phép gửi đi. Ngược lại, một tập tin ngắn nhưng thiếu mã lượt khám, thời điểm chốt hoặc tài liệu thay thế cũng có thể khiến bên nhận nối sai luồng nghiệp vụ.

Bài học tập trung vào phân tích vận hành: xác định mục đích, phạm vi được duyệt, danh mục tài liệu tối thiểu, người chịu trách nhiệm, phiên bản và bằng chứng bàn giao. Không hướng dẫn lựa chọn cơ sở theo tình trạng sức khỏe, đánh giá kết quả chuyên môn, chẩn đoán hoặc điều trị. Nếu cần tài liệu chuyên môn, BA mô tả cách kiểm tra người có thẩm quyền đã phê duyệt tài liệu đó; BA không tự viết hoặc thay đổi nội dung chuyên môn.

**Toàn bộ cơ sở, người bệnh, mã định danh, thời điểm và số tiền trong bài đều giả lập.** Bài không yêu cầu tìm, tải, chia sẻ hay gửi hồ sơ thật. Các điều kiện thẩm quyền dưới đây là mô hình yêu cầu nghiệp vụ cho bài tập, không phải kết luận pháp lý. Khi triển khai, đơn vị phụ trách pháp chế, bảo vệ dữ liệu và quản trị hồ sơ phải xác nhận chính sách áp dụng.

## 2. Chốt đúng đối tượng trước khi chọn tài liệu

Một hồ sơ người bệnh có thể liên quan nhiều lịch hẹn, nhiều lượt khám và nhiều đợt bàn giao. Không dùng một mã duy nhất thay cho mọi quan hệ.

| Đối tượng | Câu hỏi nghiệp vụ | Thông tin cần nhận diện trong bộ bàn giao |
|---|---|---|
| Hồ sơ người bệnh | Thông tin thuộc chủ thể nào? | Mã tại cơ sở gửi, cơ quan cấp mã, thuộc tính đối chiếu được phép dùng; ánh xạ mã bên nhận nếu đã xác minh |
| Lịch hẹn | Dự kiến phục vụ khi nào, ở đâu? | Mã lịch, cơ sở, thời gian, trạng thái; không suy ra đã đến hoặc đã được phục vụ |
| Lượt khám | Đợt phục vụ nào đang được chuyển tiếp? | Mã lượt, phạm vi thời gian, đơn vị phụ trách, trạng thái hành chính |
| Chỉ định/yêu cầu dịch vụ | Việc gì đã được yêu cầu trong lượt đó? | Mã yêu cầu, quan hệ với lượt, trạng thái thực hiện hoặc hủy; không tự biến thành yêu cầu hợp lệ tại cơ sở nhận |
| Kết quả/tài liệu | Bản nào đã được phát hành và bản nào còn hiện hành? | Mã tài liệu, phiên bản, trạng thái phát hành, quan hệ thay thế, người phê duyệt phù hợp |
| Đợt bàn giao | Gói nào được gửi cho ai, để làm gì? | Mã yêu cầu chuyển tiếp, mã gói, phiên bản gói, bên nhận và phạm vi được duyệt |

Ví dụ, `APPT-DEMO-B-07` là lịch hẹn dự kiến ở cơ sở B, không phải mã lượt khám ở B. Gói hồ sơ đã được B xác nhận nhận đủ cũng chưa chứng minh người bệnh đã tới B. Tương tự, một kết quả được đính kèm để đối chiếu tài liệu không đồng nghĩa cơ sở nhận được phép thực hiện lại dịch vụ liên quan.

Nếu phát hiện hai hồ sơ nghi trùng, không tự gộp theo tên giống nhau. Phải chuyển sang quy trình xác minh của người có thẩm quyền. Khi được phê duyệt gộp, lưu quyết định, mã nguồn, mã đích và quan hệ tài liệu trước/sau gộp; sau đó kiểm tra lại danh mục bàn giao. Không đổi hàng loạt mã trong gói đã phát hành như thể chưa từng có sai khác.

## 3. “Được phép bàn giao” là kết quả của nhiều kiểm tra

### 3.1. Mô hình kiểm tra theo từng thành phần

Với mỗi tài liệu dự kiến đưa vào gói, BA cần mô tả ít nhất:

1. **Mục đích cụ thể:** hỗ trợ tiếp nhận hành chính, đối chiếu phần việc còn mở hay đối chiếu công nợ nào?
2. **Chủ thể và phạm vi dữ liệu:** người bệnh nào, lượt nào, khoảng thời gian nào, nhóm trường nào?
3. **Bằng chứng thẩm quyền:** quyết định/phê duyệt nào cho phép công bố phần thông tin đó; ai kiểm tra hiệu lực?
4. **Bên nhận xác định:** cơ sở, đơn vị, vai trò và tài khoản hoặc điểm nhận được xác minh.
5. **Hành động được phép:** chỉ xem, tải bản đã duyệt hay nhập vào hệ thống tiếp nhận? Có được chuyển tiếp tiếp hay không?
6. **Giới hạn thời gian và kênh:** bắt đầu, hết hạn, kênh được tổ chức chấp thuận và điều kiện xử lý sau khi hết hạn.
7. **Điều kiện nội dung:** tài liệu đã được phê duyệt đúng loại, không chứa dữ liệu người khác, không vượt phạm vi đã duyệt.

Không có quy tắc chung “người bệnh đồng ý thì mọi nhân viên được gửi mọi tài liệu”. Bản ghi sự đồng ý, nếu chính sách yêu cầu, phải được đặt trong bối cảnh mục đích, người nhận, hành động và thời hạn. Một biểu mẫu hoặc trường `consent = true` không tự thực thi được quyền truy cập và không thay thế việc xác minh thẩm quyền.

Có thể biểu diễn điều kiện cho phép trong đặc tả như sau. Đây là quy tắc bài tập, không phải công thức xác định căn cứ pháp lý:

```text
Cho phép một thành phần được phát hành khi:
  đúng chủ thể và lượt liên quan
  AND mục đích đã được phê duyệt
  AND bằng chứng thẩm quyền phù hợp và còn hiệu lực
  AND người nhận, vai trò và hành động nằm trong phạm vi
  AND trường dữ liệu nằm trong tập được duyệt
  AND phiên bản nội dung đạt điều kiện phát hành
  AND kênh và thời hạn truy cập phù hợp
  AND không có chặn hoặc xung đột chưa giải quyết.

Một điều kiện chưa xác định → chờ xác minh, không mặc định cho phép.
```

### 3.2. Ma trận phân quyền không chỉ theo tên chức danh

| Vai trò giả lập | Việc được làm trong bài tập | Giới hạn |
|---|---|---|
| Điều phối chuyển tiếp A | Tạo yêu cầu, chọn thành phần từ danh mục cho phép, theo dõi phản hồi | Không tự phê duyệt mở rộng phạm vi; không tự sửa tài liệu nguồn |
| Quản trị hồ sơ A | Đối chiếu chủ thể, phạm vi công bố, hiệu lực phê duyệt, danh mục và phiên bản | Chỉ xử lý trong thẩm quyền được tổ chức giao |
| Người phụ trách tài liệu nguồn | Xác nhận trạng thái tài liệu thuộc trách nhiệm của mình | Không mặc nhiên có quyền công bố toàn bộ hồ sơ |
| Tài chính A | Xác nhận bảng đối chiếu tiền và trách nhiệm thanh toán | Không phê duyệt nội dung chuyên môn hoặc quyền truy cập nhóm khác |
| Đầu mối tiếp nhận B | Xác nhận đúng đơn vị, đúng gói, đủ thành phần theo phạm vi | Không nhận thay một đơn vị khác khi chưa được xác minh |
| Tài chính B | Xem phần đối chiếu tài chính cần cho nhiệm vụ đã được duyệt | Không tự mở toàn bộ tài liệu trong gói |
| Quản trị nền tảng | Vận hành kênh, phân quyền, nhật ký và trạng thái truyền | Quyền kỹ thuật không đồng nghĩa quyền sử dụng nội dung |

Cùng một người có thể giữ nhiều vai trò trong đơn vị nhỏ. Khi đó phải ghi vai trò đang thực hiện và thẩm quyền tương ứng; không bỏ qua bước kiểm tra chỉ vì một tài khoản có nhiều quyền. Mức phân tách người lập và người duyệt là yêu cầu cần được chủ quy trình xác nhận, không tự gán thành quy định pháp luật.

## 4. Thiết kế bộ hồ sơ tối thiểu theo mục đích

“Tối thiểu” là đủ cho một mục đích đã xác định và không có phần dư không giải thích được. Không có một danh sách tài liệu cố định phù hợp cho mọi ca chuyển tiếp.

### 4.1. Ba lớp của gói

**Lớp điều phối:** định danh gói, chủ thể, lượt nguồn, cơ sở gửi/nhận, mục đích, thời điểm chốt và người phụ trách. Lớp này giúp bên nhận biết họ đang nhận cái gì.

**Lớp nội dung được duyệt:** chỉ các bản tài liệu, trích xuất hoặc tham chiếu nằm trong phạm vi. Một trang tóm tắt do người có thẩm quyền duyệt có thể phù hợp hơn toàn bộ lịch sử. Bản trích xuất phải có định danh và nguồn gốc riêng để không bị hiểu nhầm là toàn văn bản gốc.

**Lớp kiểm soát:** danh mục, phiên bản, bằng chứng phê duyệt, giới hạn sử dụng, quy tắc xác nhận và cách xử lý khi có bản thay thế. Bằng chứng nội bộ có thể chỉ được giữ ở bên gửi; bên nhận chỉ nhận siêu dữ liệu chứng minh phạm vi cần thiết. Không mặc định gửi cả biểu mẫu gốc có thông tin ngoài mục đích.

### 4.2. Danh mục thành phần và tiêu chí đưa vào

| Thành phần | Đưa vào khi nào? | Cách giới hạn |
|---|---|---|
| Thông tin định danh tối thiểu | Cần đối chiếu đúng người và đúng lượt | Chỉ trường đã được duyệt; ghi cơ quan cấp mã; tránh đính kèm giấy tờ gốc nếu không cần |
| Phiếu điều phối chuyển tiếp | Cần nhận diện yêu cầu, đầu mối và trạng thái | Không chèn lịch sử ngoài lượt hoặc nhận xét chưa xác minh |
| Tóm tắt phần việc còn mở | Cần tiếp tục xử lý hành chính hoặc theo dõi một kết quả chưa phát hành | Ghi chủ sở hữu, hạn phản hồi và trạng thái; không suy diễn nội dung chưa có |
| Danh mục chỉ định/kết quả liên quan | Mục đích đã duyệt cần các tài liệu đó | Chỉ đúng mã và phiên bản; bản chưa phát hành không được gắn nhãn đã hoàn tất |
| Thông tin lịch hẹn tiếp theo | Đã được xác nhận hoặc cần B xác minh lịch dự kiến | Phân biệt dự kiến, đang giữ chỗ, xác nhận và hủy; không gửi mọi lịch lịch sử |
| Đối chiếu chi phí, thanh toán và hoàn tiền | Bên nhận có nhiệm vụ tài chính được duyệt | Chỉ số liệu cần đối chiếu; không gửi số thẻ, thông tin tài khoản hoặc chứng từ dư thừa |
| Hạn chế sử dụng và đầu mối xử lý | Cần thực thi phạm vi và tiếp nhận thay đổi | Dùng đầu mối theo vai trò; không lộ thông tin cá nhân không cần thiết |

Trường không có dữ liệu và tài liệu không được phép cung cấp phải được phân biệt. Ví dụ:

- `không phát sinh`: trong phạm vi đã kiểm tra không có tài liệu loại đó.
- `đang chờ phát hành`: tài liệu chưa đủ điều kiện phát hành; có người theo dõi và mốc phản hồi.
- `ngoài phạm vi`: không thuộc đợt/lượt hoặc mục đích của gói.
- `không được phép cung cấp`: có tài liệu nhưng chưa đáp ứng quyền công bố; chỉ hiển thị lý do chi tiết cho vai trò được phép biết.

Không dùng một ô “thiếu” cho cả bốn trường hợp. Ngay cả tên hoặc sự tồn tại của một tài liệu cũng có thể tiết lộ thông tin, nên danh mục gửi ra ngoài phải được kiểm tra phạm vi như nội dung.

## 5. Danh mục bàn giao là cam kết về một ảnh chụp dữ liệu

### 5.1. Trường dữ liệu cốt lõi

| Nhóm | Trường gợi ý | Ý nghĩa kiểm soát |
|---|---|---|
| Định danh gói | `packageId`, `packageVersion`, `handoffRequestId` | Tách đợt bàn giao khỏi từng lần phát hành |
| Chủ thể và bối cảnh | `sourcePatientId`, `identifierAuthority`, `sourceEncounterId` | Không nối chỉ theo tên hoặc theo mã không rõ cơ quan cấp |
| Mục đích và đích | `purpose`, `recipientOrganization`, `recipientUnit`, `recipientRole` | Chặn gửi đúng tài liệu nhưng sai nơi hoặc sai nhiệm vụ |
| Thẩm quyền | `approvalRef`, `approvalVersion`, `checkedAt`, `scopeSummary` | Truy ngược quyết định cho phép; không thay bằng một cờ chung |
| Thời gian | `snapshotAt`, `releasedAt`, `accessExpiresAt` | Phân biệt thời điểm dữ liệu, thời điểm phát hành và hạn truy cập |
| Tài liệu | `documentId`, `documentVersion`, `documentStatus`, `sourceRef` | Nhận diện đúng bản đã được duyệt |
| Quan hệ thay thế | `replacesDocumentVersion`, `replacesPackageVersion` | Không trộn bản cũ với bản mới mà mất dấu |
| Toàn vẹn | Số lượng thành phần, định dạng, kích thước; giá trị kiểm tra toàn vẹn theo thiết kế | Phát hiện thiếu, đổi hoặc hỏng nội dung; không tự chứng minh thẩm quyền |
| Trách nhiệm | Người lập, người duyệt, đơn vị sở hữu từng thành phần | Biết ai xử lý sai khác |
| Phản hồi | Mã phản hồi, phiên bản được xác nhận, mức xác nhận, người và thời điểm xác nhận | Chứng minh bên nhận xác nhận đúng gói, không chỉ một đường dẫn |

Danh mục phải chốt **phiên bản nội dung**, không chỉ chốt tên tập tin. Một địa chỉ luôn trả “bản mới nhất” không chứng minh bên nhận đã xem bản nào. Nếu dùng tham chiếu thay vì đính kèm, cần bảo đảm tham chiếu định vị được bản đã duyệt, còn khả năng truy cập theo phạm vi và không tự trượt sang bản mới chưa được duyệt.

Bản băm hoặc kiểm tra toàn vẹn giúp đối chiếu đúng chuỗi nội dung. Nó không xác nhận người gửi có quyền công bố, không thay xác thực bên nhận và không chứng minh nội dung nghiệp vụ đúng.

### 5.2. Phiên bản gói khác phiên bản tài liệu

Ví dụ độc lập với ca ở mục 7: gói `PKG-VERSION-DEMO` phiên bản `1` gồm các tài liệu `DOC-A v1`, `DOC-B v2`, `DOC-C v1`. Khi `DOC-B` được sửa và phát hành `v3`, không thay âm thầm nội dung tại vị trí `DOC-B v2` trong gói cũ.

Quy trình bài tập là:

1. Nguồn tài liệu phát hành `DOC-B v3`, chỉ rõ thay thế `v2` và có phê duyệt phù hợp.
2. Đánh giá lại phạm vi: bản sửa có thêm trường hoặc loại dữ liệu mới không?
3. Nếu còn được phép, lập gói phiên bản `2`, ghi thay thế phiên bản `1`, chốt danh mục mới.
4. Thông báo bản thay thế qua quy trình được phép; không đưa nội dung nhạy cảm vào thông báo rộng.
5. Theo dõi bên nhận xác nhận đã nhận phiên bản `2` và xử lý bản trước theo chính sách.

“Đã gửi bản mới” và “bên nhận đã chuyển sang bản mới” là hai sự kiện khác nhau. Giữ cả hai trên màn hình theo dõi.

## 6. Luồng chuẩn bị, phát hành và xác nhận

```mermaid
flowchart TD
    A[Yêu cầu chuyển tiếp có mục đích rõ] --> B[Đối chiếu chủ thể, lượt và bên nhận]
    B --> C{Định danh và thẩm quyền rõ?}
    C -- Không --> H[Giữ chờ và giao người xử lý]
    C -- Có --> D[Chọn thành phần tối thiểu và phiên bản nguồn]
    D --> E[Kiểm tra nội dung, quyền từng thành phần, danh mục]
    E --> F{Đủ điều kiện phát hành?}
    F -- Không --> H
    F -- Có --> G[Phê duyệt, chốt ảnh chụp và phát hành gói]
    G --> I[Truyền qua kênh được duyệt]
    I --> J[Nhận phản hồi kỹ thuật]
    J --> K[Đối chiếu xác nhận nghiệp vụ theo phiên bản]
    K --> L{Đúng và đủ theo phạm vi?}
    L -- Không --> M[Mở sai khác hoặc gói bổ sung có liên kết]
    L -- Có --> N[Đóng đợt bàn giao hồ sơ]
    G --> O[Theo dõi thay thế, hết hạn hoặc thu hồi]
```

### 6.1. Trước khi phát hành

- Xác minh đích nhận bằng danh bạ/đầu mối theo quy trình của tổ chức, không chỉ dựa vào địa chỉ vừa được nhập.
- Đối chiếu chủ thể và lượt; nếu chưa chắc chắn, giữ chờ toàn gói liên quan.
- Kiểm tra quyền tại thời điểm phát hành, không chỉ ở lúc lập yêu cầu. Nếu phạm vi thay đổi, quay lại bước lựa chọn thành phần.
- Rà soát tập tin đính kèm, trang phụ lục, nhận xét, lịch sử chỉnh sửa hoặc liên kết có thể mở rộng quyền xem ngoài dự kiến.
- Kiểm tra các dịch vụ đã hủy, kết quả đã thay thế và lịch hẹn bị trùng để không biến thông tin cũ thành việc phải thực hiện.
- Chốt danh mục và phiên bản sau khi nội dung được duyệt. Nếu có thay đổi sau bước này, phải đánh giá và duyệt lại phần bị ảnh hưởng.

### 6.2. Bốn mức xác nhận cần tách riêng

| Mức | Chứng minh điều gì? | Không chứng minh điều gì? |
|---|---|---|
| Kênh đã tiếp nhận | Hệ thống đích/đường truyền đã nhận thông điệp hoặc gói | Người có thẩm quyền đã xem, đủ tài liệu hoặc đúng người bệnh |
| Đầu mối đã nhận gói | Vai trò nhận đã xác nhận mã gói và phiên bản | Đã kiểm hết nội dung hoặc đã nhập đúng vào hồ sơ |
| Đã đối chiếu nghiệp vụ | Chủ thể, danh mục, phiên bản và các hạn chế đã được kiểm tra; nêu rõ phần chấp nhận/thiếu/từ chối | Người bệnh đã đến, được tiếp nhận lượt mới hay đã hoàn tất thanh toán |
| Đã tiếp nhận người bệnh/lượt | Có sự kiện tiếp nhận riêng theo quy trình của B | Mọi tranh chấp hồ sơ hoặc tài chính đều đã được giải quyết |

Chỉ đóng đợt bàn giao hồ sơ khi đạt mức nghiệp vụ đã thỏa thuận. Nếu quy trình cho phép nhận một phần, phản hồi phải nêu chính xác tài liệu/phiên bản chấp nhận, phần thiếu, trách nhiệm bổ sung và hạn xử lý. Không đổi “nhận một phần” thành “đủ” để đạt chỉ số đúng hạn.

### 6.3. Trạng thái gợi ý

Nên tách ba chiều trạng thái thay vì gom một nhãn “đã chuyển”:

- **Soạn/phát hành:** `DRAFT → UNDER_REVIEW → APPROVED → RELEASED`; có nhánh `ON_HOLD` hoặc `CANCELLED` trước khi phát hành.
- **Giao nhận:** `NOT_SENT → SENT → TECHNICALLY_RECEIVED → BUSINESS_ACCEPTED`; có nhánh `PARTIALLY_ACCEPTED`, `REJECTED`, `ACK_OVERDUE`.
- **Quyền/hiệu lực bản:** `ACTIVE`, `EXPIRED`, `ACCESS_REVOKED`, `SUPERSEDED`, `WITHDRAWN_IN_ERROR` theo điều kiện riêng.

Đây là nhãn thiết kế nội bộ của bài tập, không phải bộ mã FHIR chuẩn. Gói đã được xác nhận nhận đủ vẫn có thể hết hạn truy cập sau đó; hết hạn không xóa sự kiện đã nhận. Tài liệu bị thay thế cũng không làm lịch sử bản cũ biến mất.

## 7. Sản phẩm mẫu: bộ hồ sơ đầu-cuối của hai cơ sở giả lập A và B

### 7.1. Dữ kiện đầu vào

Ngày `15/06/2030`, cơ sở giả lập A chuẩn bị hồ sơ cho B. Mọi mốc giờ trong ca dùng `UTC+07:00`.

- Người bệnh giả lập: `PAT-DEMO-A-005`; cơ quan cấp mã giả lập `FACILITY-A-DEMO`; lượt nguồn `ENC-DEMO-A-005`.
- Yêu cầu chuyển tiếp: `TR-DEMO-005`, mục đích **đối chiếu tiếp nhận hành chính và phần việc chưa đóng của lượt nguồn**.
- Điểm nhận đã xác minh: đơn vị tiếp nhận B có các vai trò `RECEIVING_COORDINATOR_DEMO` (điều phối), `RECORD_REVIEWER_DEMO` (đối chiếu tài liệu) và `FINANCE_DEMO` (tài chính). Từng tài khoản thực hiện phải được xác minh tương ứng; tài chính B chỉ được xem thành phần tài chính đã duyệt.
- Phê duyệt giả lập `AUTH-DEMO-005 v1` cho phép các thành phần trong danh mục bên dưới; quyền truy cập từ `09:00` đến `17:00` cùng ngày. Không cho phép tự chuyển tiếp cho cơ sở C.
- Thời điểm chốt dữ liệu dự kiến: `09:15`; gói phát hành: `09:25`. Kiểm tra lại hiệu lực tại thời điểm phát hành.
- Hai lịch dự kiến `APPT-DEMO-B-07` và `APPT-DEMO-B-08` trùng cùng khung giờ cho cùng người bệnh. B chưa xác nhận lịch nào.
- Một yêu cầu dịch vụ `SR-DEMO-CANCEL-01` đã hủy. Khoản thu giả lập `200.000 đồng` đã được hoàn đủ, có mã đối chiếu hoàn tiền.
- Tài liệu kết quả giả lập `RES-DEMO-01 v2` đã được người có thẩm quyền tại A phát hành để thay thế `v1` vì sửa thông tin liên kết hành chính. Không có nội dung chuyên môn trong bài tập.
- Chi phí còn hiệu lực của lượt A là `1.200.000 đồng`; phần người bệnh chịu `400.000 đồng`, phần bên chi trả giả lập chịu `800.000 đồng`. A đã thu ròng của người bệnh `400.000 đồng`, nhận từ bên chi trả `300.000 đồng`; còn phải thu từ bên chi trả `500.000 đồng`. Đây là phân bổ đã xác nhận cho bài tập, không phải kết luận về quyền lợi bảo hiểm thực tế.

Hai khoản dịch vụ bị hủy và chi phí còn hiệu lực được tách riêng. Không cộng `200.000 đồng` bị hủy vào `1.200.000 đồng` còn hiệu lực.

### 7.2. Danh mục gói tối thiểu được duyệt

Gói `PKG-DEMO-005 v1` gồm sáu thành phần nội dung. Danh mục và siêu dữ liệu kiểm soát là lớp bao của gói, không tính thành một tài liệu thứ bảy trong phép đếm này.

| STT | Mã thành phần và phiên bản | Nội dung tối thiểu | Người nhận theo nhiệm vụ |
|---|---|---|---|
| 1 | `ID-DEMO-005 v1` | Mã người bệnh A, cơ quan cấp mã, trường đối chiếu giả lập đã duyệt; mã lượt nguồn | Đầu mối tiếp nhận B |
| 2 | `HANDOFF-DEMO-005 v1` | Mục đích, mã yêu cầu, đầu mối A/B, thời điểm chốt, giới hạn phạm vi | Đầu mối tiếp nhận B |
| 3 | `OPENWORK-DEMO-005 v1` | Hai lịch trùng đang chờ B xử lý; A theo dõi phản hồi; không coi là lịch xác nhận | Đầu mối tiếp nhận B |
| 4 | `RES-DEMO-01 v2` | Bản tài liệu giả lập hiện hành; chỉ rõ thay thế `v1`, liên kết đúng lượt | `RECORD_REVIEWER_DEMO` tại B |
| 5 | `CANCEL-DEMO-01 v1` | Dịch vụ đã hủy, thu `200.000`, hoàn `200.000`, còn phải hoàn `0`; không được tiếp tục như yêu cầu mở | Đầu mối tiếp nhận B xem trạng thái; tài chính B xem phần tiền nếu thuộc phạm vi |
| 6 | `FIN-DEMO-005 v1` | Chi phí hiệu lực, phần từng bên chịu, tiền đã nhận và phải thu; phân biệt A/B | Tài chính B; vai trò khác chỉ xem phần tối thiểu được duyệt |

Cách tổ chức gói phải cho phép hạn chế thành phần theo vai trò. Không gửi một tập tin tổng hợp cho mọi người nếu không thể thực thi các giới hạn trên. Có thể dùng các phần được phân quyền hoặc các gói con liên kết cùng đợt; danh mục người nhận nào chỉ hiển thị thành phần người đó được phép biết.

Không đưa vào gói: toàn bộ lịch sử các lượt khác, biểu mẫu có dữ liệu người khác, bản `RES-DEMO-01 v1` như tài liệu hiện hành, thông tin tài khoản thanh toán, tài liệu chưa được duyệt hoặc bản sao toàn bộ bằng chứng thẩm quyền không cần thiết. Lịch sử bản `v1` vẫn lưu tại A và chỉ được cung cấp riêng nếu có mục đích/phạm vi phù hợp.

### 7.3. Phần đối chiếu tiền không chuyển trách nhiệm thanh toán

Bảng được gửi có nhãn rõ: **đối chiếu nghĩa vụ và dòng tiền tại A tại thời điểm chốt**, không phải bảng giá tại B và không phải cam kết B nhận nợ.

| Nội dung giả lập | Người bệnh | Bên chi trả giả lập | Tổng |
|---|---:|---:|---:|
| Phần chịu của dịch vụ còn hiệu lực | 400.000 | 800.000 | 1.200.000 |
| Tiền đã nhận ròng cho phần còn hiệu lực | 400.000 | 300.000 | 700.000 |
| Còn phải thu | 0 | 500.000 | 500.000 |

Dòng tiền tách cho dịch vụ đã hủy: đã thu `200.000`, đã hoàn `200.000`, tiền ròng `0`. Nếu kiểm toàn bộ khoản thu trong ca: tổng thu trước hoàn là `900.000` gồm `700.000` của phần còn hiệu lực và `200.000` của phần hủy; trừ hoàn `200.000` còn tiền ròng `700.000`.

Các phương trình đối chiếu:

```text
1.200.000 = 400.000 người bệnh chịu + 800.000 bên chi trả chịu
800.000 = 300.000 đã nhận từ bên chi trả + 500.000 còn phải thu
1.200.000 = 700.000 tiền ròng của phần hiệu lực + 500.000 còn phải thu
200.000 thu dịch vụ hủy - 200.000 hoàn = 0 tiền ròng dịch vụ hủy
900.000 tổng thu trước hoàn - 200.000 hoàn = 700.000 tổng tiền ròng
```

Chuyển hồ sơ không tự chuyển `500.000 đồng` phải thu của A thành khoản B phải chịu. Nếu có thỏa thuận chuyển nghĩa vụ hoặc đối soát giữa hai cơ sở, đó là yêu cầu riêng cần phê duyệt và bằng chứng, không suy ra từ trạng thái gói hồ sơ.

### 7.4. Điểm kiểm soát và kết quả mong đợi

1. **Trước `09:25`:** xác minh chủ thể, đích nhận, phạm vi và sáu phiên bản. Hai lịch trùng được đánh dấu chờ xử lý, không xuất thành hai lịch xác nhận. `SR-DEMO-CANCEL-01` không nằm trong danh sách yêu cầu cần tiếp tục.
2. **Khi phát hành:** chốt `PKG-DEMO-005 v1`, ghi sáu thành phần, người duyệt, bản phê duyệt và hạn truy cập; bảo đảm quyền theo vai trò như danh mục.
3. **Sau truyền:** phản hồi kỹ thuật gắn đúng mã gói/phiên bản; chưa đóng đợt bàn giao chỉ vì phản hồi thành công.
4. **B đối chiếu:** từng vai trò kiểm tra phần được phép; điều phối tổng hợp các xác nhận mà không cần mở mọi nội dung. Phản hồi tổng hợp xác nhận đúng chủ thể, đủ sáu thành phần theo phạm vi được phân quyền, phiên bản kết quả là `v2`; ghi rõ phần lịch vẫn chờ B quyết định.
5. **B xử lý lịch:** giữ một lịch theo quy trình của B, hủy lịch trùng với lý do và lịch sử. Sự kiện này cập nhật phần việc mở nhưng không sửa lịch sử nội dung gói đã chốt.
6. **Đóng bàn giao hồ sơ:** chỉ khi phản hồi nghiệp vụ đáp ứng thỏa thuận. Tình trạng người bệnh tới B, lượt tiếp nhận ở B và công nợ A vẫn được quản lý riêng.

Một tiêu chí nghiệm thu cụ thể: khi kiểm gói, người được phép phải xác định được tài liệu kết quả hiện hành là `RES-DEMO-01 v2`, bản nó thay thế là `v1`, và gói đã gửi chứa chính `v2`; không cần mở toàn bộ lịch sử hồ sơ để suy ra điều này.

### 7.5. Sản phẩm đầu ra và bằng chứng kết thúc ca

Danh mục sáu thành phần ở mục 7.2, bảng tiền ở mục 7.3 và bản ghi kiểm soát dưới đây tạo thành sản phẩm mẫu. Bảng kiểm soát là bản tổng hợp cho người kiểm thử được phép, không phải màn hình mở chung cho mọi vai trò tại B.

| Trường kiểm soát | Giá trị của bản phát hành mẫu |
|---|---|
| Đợt và gói | `TR-DEMO-005`; `PKG-DEMO-005 v1` |
| Chủ thể và lượt nguồn | `PAT-DEMO-A-005`, cơ quan cấp `FACILITY-A-DEMO`; `ENC-DEMO-A-005` |
| Mục đích và đích | Đối chiếu tiếp nhận hành chính/phần việc chưa đóng; đơn vị tiếp nhận B và ba vai trò đã xác minh ở mục 7.1 |
| Ảnh chụp / phát hành / hết hạn truy cập | `15/06/2030 09:15` / `09:25` / `17:00`, cùng ngày, `UTC+07:00` |
| Thẩm quyền công bố | `AUTH-DEMO-005 v1`, đã kiểm còn hiệu lực lúc `09:25`; người lập thuộc điều phối A, người duyệt thuộc quản trị hồ sơ A theo phân công giả lập |
| Nội dung được chốt | Đúng sáu mã/phiên bản ở mục 7.2; tài liệu nguồn do A quản lý; `RES-DEMO-01 v2` thay `v1`; không có yêu cầu tiếp tục dịch vụ đã hủy |
| Phân phối theo vai trò | Điều phối B nhận phần điều phối; đối chiếu tài liệu B nhận `RES-DEMO-01 v2` cùng tham chiếu nối lượt tối thiểu được duyệt; tài chính B nhận phần tiền được duyệt. Không vai trò nào tự có quyền mở mọi thành phần |
| Điều kiện xác nhận | Phản hồi phải gắn mã gói/phiên bản, kết quả đối chiếu từng phần, vai trò xác nhận, thời điểm và sai khác nếu có |

**Kết quả của nhánh thành công giả lập:** kênh xác nhận đúng gói, sau đó các vai trò B xác nhận phần được giao. Điều phối tổng hợp phản hồi `BUSINESS_ACCEPTED` cho đủ sáu thành phần, lưu liên kết các xác nhận thành phần thay vì sao chép nội dung của mọi vai trò. B giữ và xác nhận `APPT-DEMO-B-07`, hủy lịch trùng `APPT-DEMO-B-08` với lý do “trùng lịch”, lưu người thực hiện và lịch sử. A ghi nhận phần việc lịch đã được B xử lý nhưng không sửa ảnh chụp gói `v1`.

Đợt bàn giao hồ sơ được đóng sau xác nhận nghiệp vụ hợp lệ; trạng thái quyền vẫn là `ACTIVE` đến điều kiện thay đổi hoặc hết hạn. Không tạo sự kiện người bệnh đã đến hay lượt khám tại B chỉ từ phản hồi này. Sổ tài chính A vẫn có `500.000 đồng` phải thu từ bên chi trả; dịch vụ hủy có khoản phải hoàn bằng `0`. Nhật ký lưu quyết định phát hành, danh mục bản chốt, từng lần truyền, phản hồi thành phần và phản hồi tổng hợp trong phạm vi phân quyền.

### 7.6. Vì sao chọn thiết kế này và kiểm thử như thế nào?

1. **Danh mục phiên bản bất biến:** gói chốt `RES-DEMO-01 v2`, không trỏ động vào “bản mới nhất”. Nhờ vậy có thể tái lập chính xác B đã xác nhận bản nào sau khi nguồn có bản điều chỉnh.
2. **Phạm vi đến từng thành phần và vai trò:** tài chính B cần đối chiếu tiền, không cần đọc nội dung tài liệu kết quả. Tách các phần được cấp quyền tránh việc một tập tin tổng hợp làm mất giới hạn đã duyệt; siêu dữ liệu danh mục cũng được giới hạn tương ứng.
3. **Xác nhận kỹ thuật tách nghiệp vụ:** bên nhận phải đối chiếu chủ thể, số lượng và phiên bản trước khi đóng. Điều phối tổng hợp bằng chứng theo vai trò giúp kiểm đủ mà không phải được cấp quyền toàn bộ.
4. **Tài chính và tiếp nhận là luồng độc lập:** bàn giao thông tin không tự chuyển nợ, khôi phục dịch vụ đã hủy hoặc tạo lượt mới. Sự tách biệt ngăn thu trùng và giúp xác định đúng đơn vị còn phải theo dõi.

| Mã | Given (điều kiện) | When (sự kiện) | Then (kết quả kiểm chứng được) |
|---|---|---|---|
| AC-01 | `AUTH-DEMO-005 v1` còn hiệu lực, đúng chủ thể và sáu thành phần đã duyệt | A phát hành lúc `09:25` | Chốt đúng danh mục `PKG-DEMO-005 v1`; từng vai trò chỉ mở được phần đã cấp, gồm cả giới hạn siêu dữ liệu |
| AC-02 | Chỉ nhận phản hồi kỹ thuật đúng mã gói | Điều phối kiểm trạng thái | Giao nhận là `TECHNICALLY_RECEIVED`, chưa đóng nghiệp vụ và không tạo lượt tiếp nhận B |
| AC-03 | Các vai trò đã đối chiếu đủ sáu thành phần, đúng chủ thể và `RES-DEMO-01 v2` | B gửi phản hồi tổng hợp hợp lệ | Ghi `BUSINESS_ACCEPTED`, đóng bàn giao; lưu người/giờ xác nhận và các xác nhận thành phần |
| AC-04 | B thiếu `RES-DEMO-01 v2`, chỉ nhận được năm thành phần | B đối chiếu danh mục | Không báo nhận đủ; liệt kê thành phần thiếu, giao A bổ sung và giữ bàn giao mở theo quy trình |
| AC-05 | B đã nhận `PKG-DEMO-005 v1`; nguồn sau đó duyệt `RES-DEMO-01 v3` thay `v2` | A chuẩn bị gửi điều chỉnh | Kiểm lại quyền, chốt `PKG-DEMO-005 v2` liên kết thay gói `v1`, yêu cầu B xác nhận bản mới; giữ nguyên gói cũ |
| AC-06 | Dịch vụ `SR-DEMO-CANCEL-01` đã hủy và hoàn đủ | B nhập phần việc mở và đối chiếu tiền | Không khởi tạo việc tiếp tục cho dịch vụ hủy; hoàn còn lại `0`, khoản `500.000` vẫn phải thu tại A |

Nhánh ngoại lệ AC-04 không có điều kiện đóng giống nhánh thành công. Nếu tổ chức cho phép nhận một phần, phải ghi rõ quyết định, phần được chấp nhận và nghĩa vụ bổ sung; không đổi số đếm từ năm thành sáu. Nếu phát hiện sai chủ thể hoặc quyền bị thu hẹp trước phát hành, giữ gói chờ xác minh/duyệt lại, không cố hoàn tất AC-01.

## 8. Thu hồi, hết hạn và ngoại lệ sau phát hành

### 8.1. Thu hồi là quy trình, không phải nút “xóa ở mọi nơi”

Cần phân biệt:

- **Hủy yêu cầu chưa phát hành:** dừng gói nháp; vẫn lưu sự kiện hủy theo chính sách.
- **Thu hồi quyền truy cập:** chặn truy cập mới qua kênh do tổ chức kiểm soát; ghi thời điểm và phạm vi.
- **Rút lại bản phát hành sai:** đánh dấu không còn được dùng theo quy trình, liên kết sự cố và thông báo cho bên nhận được phép.
- **Thay thế bằng bản mới:** giữ quan hệ bản cũ/bản mới, yêu cầu xác nhận chuyển sang bản được phát hành lại.
- **Hết hạn truy cập:** quyền theo đường dẫn hết hiệu lực; không có nghĩa bản bên nhận đã tải bị xóa hoặc mọi trách nhiệm lưu giữ kết thúc.

Nếu B đã tải hoặc nhập tài liệu, A không được báo “đã thu hồi hoàn toàn” chỉ vì khóa đường dẫn. Phải ghi phạm vi thực tế đã chặn, yêu cầu B xử lý bản đã nhận theo quy trình được phê duyệt và theo dõi xác nhận. Việc lưu giữ, hạn chế sử dụng hoặc xử lý bản sao do đơn vị có thẩm quyền xác định; không tự xóa hồ sơ gốc hay nhật ký để làm đẹp trạng thái.

### 8.2. Bảng ngoại lệ cần đưa vào đặc tả

| Ngoại lệ | Hành vi cần có | Bằng chứng đóng |
|---|---|---|
| Không rõ người nhận hoặc thay đổi địa chỉ/đơn vị | Dừng phát hành; xác minh lại đích và phạm vi, không tự chuyển tiếp theo lời nhắn chưa kiểm chứng | Đích nhận được xác minh, quyết định phạm vi được cập nhật |
| Nghi sai người hoặc gộp hồ sơ chưa được duyệt | Chặn gói liên quan; giao quản trị hồ sơ xác minh | Quyết định đối chiếu/gộp của người có thẩm quyền và danh mục đã kiểm lại |
| Hết hiệu lực hoặc thu hẹp quyền trước phát hành | Không dùng phê duyệt cũ; loại phần không còn được phép, đánh giá lại gói | Phạm vi hiện hành, bản duyệt và danh mục mới |
| Đang truyền nhưng quyền bị thu hồi | Chặn các bước truy cập mới kiểm soát được; xác định phần đã phát lộ và xử lý theo quy trình | Thời điểm chặn, phạm vi đã nhận, đầu mối xử lý và xác nhận theo dõi |
| Thiếu tài liệu bắt buộc trong phạm vi | Không báo đủ; chờ bổ sung hoặc xử lý nhận một phần nếu quy trình đã cho phép | Danh mục phần thiếu, trách nhiệm, hạn xử lý và phản hồi của B |
| Tài liệu điều chỉnh sau khi B nhận | Phát hành bản/gói thay thế sau kiểm tra quyền; không ghi đè âm thầm | Chuỗi thay thế và xác nhận đúng phiên bản mới |
| Gửi lại do mất phản hồi | Tra theo mã gói và mã lần truyền; tránh tạo đợt mới hoặc nhập trùng | Một kết quả nghiệp vụ cho đúng gói, lịch sử các lần truyền vẫn giữ |
| B từ chối vì sai phạm vi hoặc sai định dạng | Ghi rõ từng thành phần bị từ chối; sửa qua gói mới hoặc gói bổ sung có liên kết | Phản hồi chấp nhận mới gắn phiên bản chính xác |
| Chưa có xác nhận nghiệp vụ đến hạn | Chuyển `ACK_OVERDUE`, giao người theo dõi; không tự coi đã nhận | Xác nhận hợp lệ hoặc quyết định xử lý ngoại lệ được phê duyệt |
| Phát hiện gửi nhầm sau khi đã tải | Chặn truy cập tiếp, mở quy trình sự cố và thông báo đúng đầu mối theo thẩm quyền | Hồ sơ sự cố, phạm vi lộ và kết quả xử lý; không hứa xóa được mọi bản sao |
| Yêu cầu mở rộng sang cơ sở C | Lập đánh giá mục đích, quyền và đích mới; không coi B có quyền chuyển tiếp tự động | Phê duyệt phù hợp cho đích mới nếu được phép |

Đường đi ngoại lệ phải có chủ sở hữu. Nhãn “khẩn” hoặc “cần gấp” không tự sinh quyền vượt phạm vi. Nếu tổ chức có cơ chế ngoại lệ đã được phê duyệt, BA mô tả điều kiện kích hoạt, người được quyết định, mức dữ liệu, thời hạn và kiểm tra sau đó; không tự tạo cơ chế bỏ qua kiểm soát.

## 9. Nhật ký cần trả lời được câu hỏi nào?

Một chuỗi bàn giao có thể được hỏi lại sau nhiều thay đổi của hồ sơ nguồn. Nhật ký phải giúp người có quyền trả lời:

- Ai yêu cầu, ai chuẩn bị, ai duyệt và theo vai trò nào?
- Mục đích, người nhận và phạm vi nào đã được kiểm tra lúc phát hành?
- Ảnh chụp dữ liệu ở thời điểm nào; từng tài liệu thuộc phiên bản nào?
- Từng lần truyền thành công/thất bại ra sao; bên nhận đã xác nhận mức nào?
- Ai đã xem/tải khi kênh có khả năng ghi nhận; phần nào không thể quan sát sau khi xuất ra ngoài?
- Khi thay thế hoặc thu hồi, ai quyết định, phạm vi thực thi được đến đâu và B đã xác nhận việc gì?

Không ghi nguyên nội dung hồ sơ, đường dẫn truy cập có bí mật hoặc dữ liệu ngoài nhu cầu vào nhật ký thông báo chung. Nhật ký kiểm toán, dữ liệu nguồn và bằng chứng thẩm quyền có quyền truy cập riêng. Thay đổi hồ sơ nguồn không được làm mất khả năng tái lập danh mục của gói đã gửi.

## 10. Gợi ý dùng chuẩn trao đổi mà không nhầm chuẩn với sự cho phép

Các yêu cầu ở trên là mô hình nghiệp vụ của bài. Nếu dự án chọn HL7 FHIR, có thể khảo sát các khái niệm sau để ánh xạ, nhưng phải thống nhất phiên bản và hồ sơ triển khai giữa hai bên:

- **DocumentReference:** mô tả siêu dữ liệu và tham chiếu đến tài liệu; cần phân biệt phiên bản tài liệu được tham chiếu với phiên bản bản ghi tham chiếu. Đây không phải bằng chứng tự động cho phép công bố. [HL7 FHIR R4 – DocumentReference](https://hl7.org/fhir/R4/documentreference.html).
- **Composition và tài liệu FHIR:** `Composition` cung cấp cấu trúc tài liệu; riêng nó chưa thành tài liệu FHIR. Với dạng tài liệu này, nó đứng đầu `Bundle` có `type = document` cùng các tài nguyên theo yêu cầu của chuẩn. Một gói PDF hoặc danh mục nội bộ không mặc nhiên là tài liệu FHIR. [HL7 FHIR R4 – Composition](https://hl7.org/fhir/R4/composition.html).
- **Consent:** biểu diễn lựa chọn cho phép/hạn chế theo ngữ cảnh, mục đích, người nhận và thời gian. Vẫn cần thiết kế cơ chế áp dụng chính sách và được tổ chức xác nhận thẩm quyền; không suy ra tính hợp lệ pháp lý chỉ từ việc có tài nguyên này. [HL7 FHIR R4 – Consent](https://hl7.org/fhir/R4/consent.html).
- **AuditEvent:** hỗ trợ ghi sự kiện kiểm toán liên quan truy cập và an toàn thông tin. Lưu sự kiện đã gửi/đã truy cập không thay cho xác nhận nghiệp vụ nhận đủ tài liệu. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Các nguồn trên là tài liệu chuẩn kỹ thuật chính thức cho những khái niệm được nêu, không phải quy định pháp luật Việt Nam hay hướng dẫn chẩn đoán, điều trị. Trạng thái và tên trường gói trong bài chỉ là ví dụ để BA làm rõ yêu cầu; không được chép chúng thành giao diện tích hợp và tuyên bố tuân thủ FHIR khi chưa có đặc tả phù hợp.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Một nút “xuất tất cả hồ sơ” cho mọi ca | Chọn theo khả năng kỹ thuật thay vì mục đích; vượt phạm vi, lộ dữ liệu ngoài nhu cầu | Chọn mẫu theo mục đích và lọc từng thành phần/trường; yêu cầu toàn bộ lịch sử phải được đánh giá riêng |
| Chỉ lưu tên tập tin và đường dẫn bản mới nhất | Đường dẫn thay đổi đích khiến không chứng minh được đã gửi bản nào | Chốt mã tài liệu, phiên bản và ảnh chụp; Sai: “mở bản mới nhất” → Đúng: tham chiếu đúng bản đã duyệt và quan hệ thay thế |
| Dùng một nhãn “đã chuyển” | Lẫn truyền thành công, nhận đủ và tiếp nhận người bệnh; đóng việc khi B còn thiếu | Tách trạng thái soạn, giao nhận, quyền/hiệu lực; chỉ đóng khi đủ xác nhận nghiệp vụ theo phiên bản |
| Bỏ dịch vụ hủy mà không giữ dấu liên quan | B có thể hiểu nhầm còn việc phải làm hoặc còn tiền phải hoàn | Gửi tóm tắt hủy/hoàn trong phạm vi; đánh dấu không tiếp tục, nêu thu/hoàn/còn phải hoàn thay vì đưa lại vào phần việc mở |
| Trộn công nợ với quyền lợi đã được bảo đảm | Thu trùng hoặc gán khoản A phải thu sang B mà không có thỏa thuận | Tách phần chịu, đã nhận, còn phải thu và chủ nợ; ghi rõ chuyển hồ sơ không tự chuyển nghĩa vụ |
| Thu hồi bằng cách xóa lịch sử hoặc chỉ khóa đường dẫn rồi báo đã xóa hết | Mất bằng chứng nhưng không kiểm soát được bản B đã tải | Chặn truy cập mới có thể chặn; giữ vết, ghi phạm vi đã tải và theo dõi B xử lý theo quyết định được duyệt |
| Cho rằng kênh an toàn đủ để gửi mọi dữ liệu | Đúng kênh nhưng sai người, mục đích hoặc phạm vi; một tập tin tổng hợp còn vượt quyền từng vai trò | Kiểm đích, quyền, nội dung và thời điểm độc lập với kênh; tách phần cấp quyền, thử bằng vai trò tài chính B không có quyền mở kết quả |

## Bài thực hành

Chỉ dùng dữ liệu giả lập dưới đây; không mở hồ sơ thật và không gửi gói ra ngoài. Sáu bài độc lập, không cộng dồn số tiền hay trạng thái. Mỗi bài đều là một đặc tả trên giấy hoặc trong môi trường học tập, không phải thao tác bàn giao thực.

### Bài 1. Chọn phạm vi tối thiểu

**Đầu vào:** đợt giả lập `TR-EX1` chỉ phục vụ xác nhận lịch hành chính cho `PAT-EX1`. Phê duyệt `AUTH-EX1 v1` cho điều phối B đã xác minh xem mã chủ thể, mã lượt và lịch của lượt `ENC-EX1` đến `17:00` ngày giả lập `20/06/2030`; không cho tải hoặc chuyển tiếp. Bốn tài liệu ứng viên: `ID-EX1 v1` chứa mã chủ thể/lượt; `APPT-EX1 v1` chứa lịch dự kiến chưa xác nhận; `FIN-EX1 v1` chứa số dư tiền; `HIST-EX1 v1` chứa lịch sử các lượt khác. B đề nghị gửi thêm lịch sử cho tiện.

**Đầu ra:** ma trận bốn dòng gồm đưa vào/loại, mục đích, vai trò, hành động, bằng chứng và hạn. Nêu cách gắn nhãn lịch và quyết định với yêu cầu mở rộng của B.

### Bài 2. Lập danh mục chốt đúng bản

**Đầu vào:** `PKG-EX2 v1` cho `PAT-EX2`, cơ quan cấp mã `FACILITY-A-DEMO`, lượt `ENC-EX2`, yêu cầu `TR-EX2`. Ba thành phần bắt buộc là `ID-EX2 v1`, `HANDOFF-EX2 v1` và tài liệu kết quả giả lập `RES-EX2`. Nguồn A có `RES-EX2 v2` đã bị thay và `v3` hiện hành, được phê duyệt nội dung, chỉ sửa liên kết hành chính. Phê duyệt công bố `AUTH-EX2 v1` cho đơn vị đối chiếu tài liệu B nhận đúng ba thành phần và các trường không thay đổi, được quản trị hồ sơ A kiểm hợp lệ cho `v3`. Chốt dữ liệu `21/06/2030 10:00`, phát hành dự kiến `10:10`, hết hạn `18:00`, cùng ngày `UTC+07:00`. Điều phối A lập, quản trị hồ sơ A duyệt phát hành.

**Đầu ra:** bản kiểm soát gói và danh mục ba dòng có mã/bản, nguồn, trạng thái, quan hệ thay thế, đích nhận; kèm yêu cầu phản hồi. Giải thích vì sao phê duyệt nội dung `v3` và phê duyệt công bố là hai bước.

### Bài 3. Thiết kế nhánh thiếu và chặn trước phát hành

**Đầu vào:** ba biến thể độc lập của `PKG-EX3 v1`, cùng quy trình yêu cầu sáu thành phần bắt buộc, không cho đóng nhận một phần. Quản trị hồ sơ A xử lý phạm vi và chủ thể, B đối chiếu tài liệu, điều phối A theo dõi phản hồi.

- A: gói đã phát hành, B xác nhận kỹ thuật thành công nhưng đối chiếu chỉ có năm thành phần, thiếu `DOC-EX3-06 v1`.
- B: gói chưa phát hành, quyền với `DOC-EX3-06 v1` vừa bị thu hẹp nên không còn được gửi; tài liệu này vẫn bắt buộc theo quy trình hiện tại.
- C: gói chưa phát hành, một thành phần mang tên giống nhưng mã chủ thể khác; chưa có quyết định xác minh hoặc gộp hồ sơ.

**Đầu ra:** bảng cho từng biến thể gồm trạng thái soạn/giao nhận, hành động bị chặn, người xử lý, bằng chứng và điều kiện đi tiếp. Không tự bỏ thành phần bắt buộc để giải quyết xung đột.

### Bài 4. Điều chỉnh sau xác nhận nhận đủ

**Đầu vào:** B đã xác nhận nghiệp vụ `PKG-EX4 v1` gồm sáu thành phần, trong đó có `RES-EX4 v2`. Sau đó A duyệt `RES-EX4 v3` thay `v2` để sửa liên kết hành chính; năm thành phần khác không đổi. Người nhận không đổi, quyền còn hiệu lực và quản trị hồ sơ A phải kiểm lại nội dung bản sửa trước phát hành.

**Đầu ra:** thiết kế bản gói kế tiếp, danh mục sáu thành phần ở mức phiên bản (năm phần không đổi có thể ghi theo nhóm), chuỗi thay thế và hai sự kiện “đã gửi mới” / “B đã xác nhận mới”. Nêu xử lý khi chỉ có phản hồi kỹ thuật cho gói mới.

### Bài 5. Thu hồi khi đã có bản tải

**Đầu vào:** `PKG-EX5 v1` đã được B tải qua đường dẫn do A quản lý. A nhận quyết định thu hồi quyền hợp lệ lúc `14:00` ngày giả lập `22/06/2030`; đường dẫn vẫn hoạt động. Chưa biết B đã nhập hay chuyển bản tải đi đâu; không có quyền chuyển tiếp sang C trong phạm vi ban đầu. Quản trị hồ sơ A điều phối xử lý; quản trị nền tảng A chặn truy cập; đầu mối B xác minh phạm vi bản đã nhận.

**Đầu ra:** năm bước xử lý, mẫu dòng nhật ký tối thiểu và câu mô tả kết quả được phép hiển thị khi mới khóa đường dẫn, chưa có phản hồi B. Nêu bằng chứng nào còn phải thu thập trước khi đóng việc thu hồi.

### Bài 6. Tổng hợp lịch, tài liệu và đối chiếu tiền

**Đầu vào:** `TR-EX6` có hai lịch dự kiến trùng `APPT-EX6-01/02` chưa được B xác nhận; tài liệu `RES-EX6 v2` đã duyệt thay `v1`. Chi phí còn hiệu lực tại A là `1.800.000 đồng`: người bệnh chịu và đã trả `600.000`, bên chi trả giả lập chịu `1.200.000` và đã trả `500.000`. Một dịch vụ khác đã hủy, thu `300.000` và hoàn đủ `300.000`; khoản này nằm ngoài `1.800.000`. Không có thỏa thuận chuyển nợ sang B. Phạm vi được duyệt cho điều phối B xem lịch/trạng thái hủy, người đối chiếu tài liệu B xem `RES-EX6 v2` và tài chính B xem bảng tiền; tham chiếu nối đúng chủ thể/lượt tối thiểu được phép đi cùng từng phần.

**Đầu ra:** bảng đối chiếu phần chịu/đã nhận/phải thu, tổng thu trước hoàn và tiền ròng toàn ca; danh sách phần việc mở và phần không được tiếp tục. Viết hai tiêu chí Given–When–Then: một về quyền từng vai trò/phiên bản, một về đóng gói nhưng không chuyển nợ hay xác nhận tiếp nhận người bệnh.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

**Bài 1.** Ma trận tối thiểu:

| Thành phần | Quyết định và mục đích | Vai trò / hành động | Bằng chứng / hạn |
|---|---|---|---|
| `ID-EX1 v1` | Chọn trường mã chủ thể và lượt để đối chiếu | Điều phối B / chỉ xem | `AUTH-EX1 v1` / `20/06/2030 17:00` |
| `APPT-EX1 v1` | Chọn lịch của lượt; nhãn “dự kiến, chưa xác nhận” | Điều phối B / chỉ xem | Cùng phê duyệt và hạn trên |
| `FIN-EX1 v1` | Loại vì không phục vụ nhiệm vụ lịch được duyệt | Không cấp quyền trong đợt này | Không có thẩm quyền cho phần tiền trong phạm vi đã cho |
| `HIST-EX1 v1` | Loại vì ngoài lượt và mục đích | Không cấp quyền trong đợt này | Không có phê duyệt mở rộng |

Không thêm lịch sử chỉ vì B đề nghị. Ghi nhận đề nghị để đánh giá mục đích/thẩm quyền riêng; khi chưa có quyết định, giữ phạm vi cũ. Ngay cả tên tài liệu ngoài phạm vi cũng không tự được hiện trên danh mục gửi B. Đây là cách giới hạn cả nội dung và siêu dữ liệu.

**Bài 2.** Bản kiểm soát phải ghi `TR-EX2`, `PKG-EX2 v1`, `PAT-EX2` / `FACILITY-A-DEMO` / `ENC-EX2`; đích là đơn vị đối chiếu tài liệu B; `AUTH-EX2 v1`; thời điểm chốt `10:00`, phát hành `10:10`, hết hạn `18:00` ngày `21/06/2030 UTC+07:00`. Người lập là điều phối A, người duyệt phát hành là quản trị hồ sơ A. Danh mục:

| Thành phần | Nguồn / trạng thái | Thay thế | Đích |
|---|---|---|---|
| `ID-EX2 v1` | A / bản được duyệt trong phạm vi | Không có bản trước được nêu | Đơn vị đối chiếu tài liệu B |
| `HANDOFF-EX2 v1` | A / bản được duyệt trong phạm vi | Không có bản trước được nêu | Cùng đích trên |
| `RES-EX2 v3` | A / bản hiện hành đã duyệt | `RES-EX2 v2` | Cùng đích trên |

Phản hồi nêu mã gói/bản, chủ thể/lượt, đối chiếu đủ ba thành phần, xác nhận đúng `v3`, vai trò/người/giờ xác nhận và phần thiếu hoặc từ chối. Không đưa `v2` thành thành phần hiện hành thứ tư. Duyệt nội dung xác định bản tài liệu đủ điều kiện nguồn; duyệt công bố xác định được gửi phần đó cho đích cụ thể vào thời điểm cụ thể. Cần cả hai vì đúng nội dung chưa bảo đảm đúng người nhận.

**Bài 3.**

| Biến thể | Trạng thái và chặn | Người xử lý / bằng chứng để đi tiếp |
|---|---|---|
| A | Soạn `RELEASED`; đã nhận kỹ thuật, ghi kết quả đối chiếu `PARTIALLY_ACCEPTED` và thiếu đúng `DOC-EX3-06 v1`; không đóng | Điều phối A giao chủ tài liệu bổ sung theo gói liên kết/phiên bản đã duyệt; B đối chiếu rồi xác nhận đủ sáu đúng bản. Phản hồi kỹ thuật không thay bằng chứng này |
| B | Soạn `ON_HOLD`, giao nhận `NOT_SENT`; chặn phát hành vì thiếu quyền cho thành phần vẫn bắt buộc | Quản trị hồ sơ A và chủ quy trình giải quyết xung đột. Chỉ đi tiếp khi có phạm vi hợp lệ và gói được duyệt lại đáp ứng quy trình; nếu không thể đáp ứng thì không phát hành, xử lý hủy theo quyết định |
| C | Soạn `ON_HOLD`, giao nhận `NOT_SENT`; chặn gói nghi sai chủ thể | Quản trị hồ sơ A xác minh, thu quyết định đối chiếu/gộp nếu cần, kiểm lại liên kết và danh mục. Không tự sửa mã để vượt kiểm tra |

Các nhánh độc lập: không dùng kết quả xác minh ở C để mặc định quyền ở B đã được khôi phục.

**Bài 4.** Sau kiểm lại phạm vi và duyệt phát hành, lập `PKG-EX4 v2` thay `v1`; danh mục vẫn sáu thành phần, gồm năm phần đúng phiên bản cũ và `RES-EX4 v3` thay `v2`. Giữ ảnh chụp gói cũ; ghi hai quan hệ thay thế ở cấp gói và tài liệu. Nhật ký “đã gửi `PKG-EX4 v2`” khác với “B xác nhận nghiệp vụ `PKG-EX4 v2` có `RES-EX4 v3`”. Khi chỉ có xác nhận kỹ thuật, giữ việc theo dõi bản thay thế mở, không nói B đã chuyển sang bản mới. Phản hồi của `v1` vẫn hợp lệ như lịch sử, không dùng nó để xác nhận thay cho `v2`.

**Bài 5.** Năm bước: (1) ghi quyết định, phạm vi và thời điểm thu hồi; (2) quản trị nền tảng chặn truy cập mới trong khả năng A, ghi giờ thực thi và kiểm tra chặn thành công; (3) xác định bản B đã tải/nhập và phạm vi không thể quan sát, không suy đoán B đã chuyển C; (4) quản trị hồ sơ phối hợp đúng đầu mối B theo quy trình được duyệt để xử lý bản đã nhận; (5) theo dõi xác nhận cụ thể và quyết định đóng của người có thẩm quyền, giữ lịch sử.

Dòng nhật ký gồm `PKG-EX5 v1`, tham chiếu quyết định, giờ nhận `22/06/2030 14:00`, người/vai trò thực thi, giờ chặn thực tế, phạm vi chặn, tình trạng “B đã tải; chưa rõ đã nhập”, chủ sở hữu và trạng thái chờ phản hồi. Không tự điền giờ chặn bằng giờ quyết định nếu chưa đo được. Câu hiển thị phù hợp: “Đã chặn truy cập mới qua đường dẫn của A; bản B đã tải đang chờ xác nhận xử lý.” Cần bằng chứng B đã xử lý phạm vi bản nhận theo quyết định và ghi rõ phần chưa giải quyết trước khi đóng; khóa đường dẫn không chứng minh đã xóa mọi bản sao.

**Bài 6.**

| Khoản hiệu lực tại A | Người bệnh | Bên chi trả | Tổng |
|---|---:|---:|---:|
| Phần chịu | 600.000 | 1.200.000 | 1.800.000 |
| Đã nhận ròng cho phần hiệu lực | 600.000 | 500.000 | 1.100.000 |
| Còn phải thu | 0 | 700.000 | 700.000 |

Dịch vụ hủy có tiền ròng `300.000 - 300.000 = 0`, phải hoàn còn lại `0`. Tổng thu trước hoàn `1.100.000 + 300.000 = 1.400.000`; trừ hoàn `300.000` còn `1.100.000`. Đối chiếu `1.800.000 = 1.100.000 + 700.000`. Khoản phải thu `700.000` vẫn thuộc A; không cộng dịch vụ hủy vào chi phí hiệu lực.

Phần việc mở: B xử lý hai lịch dự kiến trùng và phản hồi lịch được giữ theo quy trình, không ghi cả hai đã xác nhận; dùng đúng tài liệu `RES-EX6 v2`. Không đưa dịch vụ đã hủy vào việc cần tiếp tục. Hai tiêu chí mẫu:

- Given các quyền theo đề, When thử bằng từng vai trò B, Then điều phối chỉ xem phần lịch/trạng thái hủy được duyệt, tài chính chỉ xem tiền, người đối chiếu nhận đúng `RES-EX6 v2`; tham chiếu nối lượt cũng không vượt phạm vi.
- Given các vai trò đã xác nhận đúng và đủ gói, When đóng bàn giao hồ sơ, Then lưu bằng chứng phiên bản, vẫn ghi A phải thu `700.000` từ bên chi trả và không tạo sự kiện người bệnh đã đến hoặc lượt B nếu chưa có sự kiện riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã lịch hẹn tại B không thể thay mã lượt khám tại B trong danh mục bàn giao?
2. Bản băm nội dung giúp kiểm điều gì và không chứng minh được điều gì về quyền công bố?
3. Vì sao siêu dữ liệu “có tài liệu bị giữ lại” cũng cần kiểm tra phạm vi trước khi hiện cho bên nhận?
4. Phiên bản bản ghi tham chiếu tài liệu khác phiên bản nội dung tài liệu như thế nào?
5. Nếu đã xác nhận nghiệp vụ nhưng đường dẫn hết hạn, có phải xóa trạng thái đã nhận không? Vì sao?
6. Vì sao một cờ `consent = true` không đủ làm điều kiện phát hành duy nhất?
7. Vì sao phần chịu của bên chi trả không thể được coi luôn là tiền đã nhận hoặc cam kết B nhận nợ?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Lịch là dự kiến phục vụ, còn lượt là sự kiện/đợt tiếp nhận theo quy trình của B. Chưa có lượt thì không tự tạo mã lượt từ mã lịch; như vậy tránh ghi nhận người bệnh đã đến khi chỉ mới đặt lịch.
2. Bản băm hỗ trợ phát hiện chuỗi nội dung khác với bản đã chốt. Nó không xác minh chủ thể, thẩm quyền, đích nhận hay tính đúng của nghiệp vụ; vẫn phải kiểm các điều kiện này riêng.
3. Tên, loại hoặc sự tồn tại của tài liệu có thể tiết lộ thông tin ngoài mục đích. Danh mục gửi B chỉ được hiển thị phần siêu dữ liệu B được biết, không mặc định liệt kê mọi thứ bị loại.
4. Bản ghi tham chiếu có thể được cập nhật siêu dữ liệu mà nội dung đích không đổi; tài liệu đích cũng có vòng đời phiên bản riêng. Vì vậy phải lưu bản nội dung đã chốt, không suy ra nó từ mỗi số phiên bản của bản ghi tham chiếu.
5. Không. Xác nhận đã nhận là lịch sử giao nhận, hết hạn là trạng thái quyền truy cập theo kênh; hai chiều độc lập. Hết hạn cũng không chứng minh bản B đã tải bị xóa.
6. Cờ không biểu diễn đủ người nhận, mục đích, dữ liệu, hành động, thời gian và chính sách; cũng không tự thực thi quyền. Phải kiểm thẩm quyền phù hợp và còn hiệu lực tại phát hành, áp dụng các giới hạn cụ thể.
7. Phần chịu là phân bổ nghĩa vụ đã xác nhận trong bài, tiền đã nhận là dòng tiền, phần phải thu là chênh lệch cần theo dõi. Bàn giao hồ sơ không tạo thỏa thuận chuyển nghĩa vụ nên không biến khoản phải thu của A thành nợ của B.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ mục đích, cơ sở/đơn vị nhận và tài khoản/vai trò đã được xác minh; không gửi theo địa chỉ mới chưa kiểm chứng.
- [ ] Đối chiếu mã chủ thể kèm cơ quan cấp và mã lượt nguồn; nghi trùng/sai người phải chặn chờ quyết định có thẩm quyền.
- [ ] Mỗi thành phần có lý do cần thiết, trường được duyệt, người nhận và hành động; loại lịch sử ngoài phạm vi, kể cả siêu dữ liệu không được phép biết.
- [ ] Bằng chứng cho phép phù hợp và còn hiệu lực tại thời điểm phát hành, không chỉ tại lúc tạo nháp.
- [ ] Kiểm thử phân quyền thực tế: vai trò tài chính không mở tài liệu kết quả ngoài nhiệm vụ; tập tin tổng hợp và liên kết không làm mở rộng quyền.
- [ ] Danh mục chốt mã/bản tài liệu, nguồn, ảnh chụp và quan hệ thay thế; tham chiếu không trượt sang bản mới chưa duyệt.
- [ ] Tài liệu nguồn đã được người có thẩm quyền duyệt; việc duyệt nội dung tách khỏi quyết định công bố cho B.
- [ ] Rà soát phụ lục, nhận xét, lịch sử chỉnh sửa, dữ liệu người khác và liên kết có thể lộ thêm nội dung.
- [ ] Lịch trùng ghi là đang xử lý, dịch vụ hủy không biến thành yêu cầu mở; tiền thu/hoàn và phải thu đối chiếu được, không tự chuyển nợ sang B.
- [ ] Phản hồi kỹ thuật và nghiệp vụ tách riêng; xác nhận nêu đúng mã gói/bản và từng phần chấp nhận/thiếu/từ chối, chưa đủ thì chưa đóng sai quy trình.
- [ ] Có nhánh tài liệu điều chỉnh, thu hồi, hết hạn, gửi lại và quá hạn phản hồi; mỗi nhánh có chủ sở hữu, bằng chứng và giới hạn kiểm soát bản đã tải.
- [ ] Lưu nhật ký được phân quyền để tái lập gói đã gửi mà không ghi toàn văn hồ sơ hoặc bí mật truy cập vào thông báo chung; chỉ dùng dữ liệu giả lập trong bài học.

## Ghi nhớ

Một bộ hồ sơ bàn giao tốt không được đánh giá chỉ bằng số trang hay tốc độ xuất tập tin. Nó cho biết rõ **vì sao được bàn giao, ai được nhận phần nào, bản nào là bản đã chốt, bên nhận đã xác nhận điều gì và phải làm gì khi điều kiện thay đổi**. Khi chưa rõ chủ thể, quyền hoặc phiên bản, giữ chờ và giao người xử lý thay vì tự hợp thức hóa.

## Tài liệu tham khảo

Các trang sau đã được mở đối chiếu khi biên tập. Bài chủ động dùng bộ đặc tả HL7 FHIR R4 (v4.0.1) để nhất quán ví dụ; không coi R4 là phiên bản mới nhất hoặc coi mô hình gói giả lập là một triển khai FHIR đã chứng nhận.

1. [HL7 FHIR R4 – DocumentReference](https://hl7.org/fhir/R4/documentreference.html): tra siêu dữ liệu tài liệu, tình trạng, quan hệ tài liệu và phân biệt nguồn gốc bản ghi tham chiếu với nội dung được tham chiếu, phục vụ chốt danh mục bàn giao.
2. [HL7 FHIR R4 – Composition](https://hl7.org/fhir/R4/composition.html): tra cấu trúc và ngữ cảnh tài liệu, yêu cầu Composition đứng đầu Bundle dạng document; dùng để phân biệt gói nội bộ với tài liệu FHIR.
3. [HL7 FHIR R4 – Consent](https://hl7.org/fhir/R4/consent.html): tra cách biểu diễn lựa chọn cho phép/hạn chế theo người nhận, vai trò, mục đích, hành động và thời gian khi phân tích phạm vi công bố.
4. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra mô hình sự kiện nhật ký an toàn thông tin và kiểm soát truy cập, hỗ trợ thiết kế dấu vết phát hành/thu hồi nhưng không thay cho xác nhận nghiệp vụ nhận đủ.

Các quy tắc quyền, lưu giữ và trách nhiệm tài chính trong bài là yêu cầu vận hành giả lập; cần đơn vị có thẩm quyền xác nhận khi triển khai, không dùng làm tư vấn pháp lý hay chuyên môn y tế.
