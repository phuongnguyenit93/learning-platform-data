# Phát hành chứng từ thu và xử lý yêu cầu thông tin hóa đơn

> **Trọng tâm bài học:** Phân tích hai luồng độc lập: tạo chứng từ thu mô phỏng từ sự kiện thu đã xác nhận và xử lý yêu cầu thông tin hóa đơn theo từng phiên bản. **Nguyên tắc cốt lõi:** Mỗi bản chứng từ phải truy về đúng lần thu, đúng bên trả và đúng phạm vi quyền; mỗi lần bàn giao phải gắn phiên bản được rà soát, không đồng nhất “đã nhận” với “đã hoàn tất”.

## Mục tiêu học tập

1. Tách được chứng từ thu mô phỏng, sự kiện thu, nghĩa vụ chi trả và yêu cầu thông tin hóa đơn trong một tình huống.
2. Truy ngược mỗi chứng từ tới đúng sự kiện thu và phần tiền của đúng bên, không lấy tổng giá trị lượt khám làm số đã thu.
3. Mô tả luồng phát hành mô phỏng không tạo trùng khi thao tác được gửi lại hoặc màn hình báo lỗi.
4. Theo dõi phiên bản yêu cầu, người đổi, lý do đổi và phiên bản được bàn giao; phân biệt bàn giao với hoàn tất công việc.
5. Xác định quyền xem, sửa, phê duyệt và xem lịch sử, kể cả khi gộp hồ sơ, hủy dịch vụ hoặc điều chỉnh kết quả.

## 1. Phạm vi bài học

Trong vận hành cơ sở y tế, người bệnh có thể hỏi hai việc ngay tại quầy: “Khoản vừa thu được ghi nhận thế nào?” và “Tôi muốn cung cấp hoặc đổi thông tin cho yêu cầu hóa đơn”. Hai việc này liên quan nhưng có đối tượng, quyền xử lý và bằng chứng hoàn tất khác nhau. Nếu dùng chung một nút “xong”, hệ thống dễ ghi nhận nhầm đã thu tiền, phát sinh bản chứng từ trùng hoặc đóng một yêu cầu còn thiếu thông tin.

Bài học tập trung vào phân tích nghiệp vụ của hai luồng:

- Ghi nhận **chứng từ thu mô phỏng** dựa trên một sự kiện thu đã được xác nhận trong dữ liệu học tập.
- Tiếp nhận, kiểm tra, bổ sung, chuyển xử lý và theo dõi **yêu cầu thông tin hóa đơn** dưới dạng hồ sơ công việc nội bộ giả lập.

> **Giới hạn thực hành:** Mọi mã, vai trò, số tiền và diễn biến dưới đây đều giả lập. “Phát hành” trong bài chỉ có nghĩa là tạo bản chứng từ thu mô phỏng có nhãn **MẪU HỌC TẬP – KHÔNG CÓ GIÁ TRỊ GIAO DỊCH**. Không tạo hóa đơn thực, không kết nối hệ thống hóa đơn, không gửi thông tin ra ngoài, không thu hoặc hoàn tiền thực. Bài không thiết kế trường thuế, không hướng dẫn pháp lý hoặc hạch toán, không sử dụng dữ liệu người bệnh thật và không hướng dẫn chẩn đoán hay điều trị.

Kiến thức BA nền tảng đã có ở BUSINESS_ANALYSIS. Ở đây, người học cần áp dụng chúng vào các ranh giới đặc thù: hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định dịch vụ, kết quả và trách nhiệm chi trả.

## 2. Phân biệt các đối tượng trước khi phân tích màn hình

| Đối tượng | Trả lời câu hỏi gì? | Không được suy diễn thành |
|---|---|---|
| Hồ sơ người bệnh | Đang nói đến chủ thể giả lập nào? | Một lịch hẹn, một lần thu hoặc quyền xem mọi dữ liệu liên quan |
| Lịch hẹn | Dự kiến tiếp nhận lúc nào, tại đâu? | Bằng chứng dịch vụ đã thực hiện hay đã thu tiền |
| Lượt khám | Đợt vận hành nào đang tập hợp dịch vụ và hoạt động tiếp nhận? | Chứng từ thu duy nhất cho toàn bộ đợt |
| Chỉ định dịch vụ | Dịch vụ nào được yêu cầu và có trạng thái nghiệp vụ nào? | Kết quả dịch vụ hoặc sự kiện thanh toán |
| Kết quả có phiên bản | Bản kết quả nào được quản lý và bản nào đang hiện hành? | Bằng chứng đã thu, quyền tự đổi số tiền hay quyền tải chứng từ |
| Nghĩa vụ chi trả | Theo phân bổ giả lập, người bệnh và bên bảo hiểm mỗi bên chịu bao nhiêu? | Tiền từng bên đã chuyển hoặc đã được xác nhận thu |
| Sự kiện thu | Một khoản tiền giả lập đã được xác nhận với số tiền, bên trả và mã đối chiếu nào? | Tất cả nghĩa vụ trong lượt khám đã được tất toán |
| Chứng từ thu mô phỏng | Bản thể hiện khoản thu giả lập nào đã được tạo, với phiên bản mẫu nào? | Hóa đơn, chứng nhận quyền lợi bảo hiểm hoặc hồ sơ chuyên môn |
| Yêu cầu thông tin hóa đơn | Ai đang đề nghị thông tin gì, cho phạm vi giao dịch nào, đang chờ ai xử lý? | Hóa đơn đã được tạo, bên nhận đề nghị đã trả tiền hoặc được quyền xem kết quả |

Một lượt khám có thể có nhiều lần thu, nhiều bên chịu tiền và nhiều bản tải lại của cùng một chứng từ. Một người có thể có nhiều lượt khám. Vì vậy, chỉ tìm chứng từ bằng tên hiển thị hoặc mã người bệnh là chưa đủ. Phải xác định cả mã giao dịch thu và phạm vi được quyền xem.

**Điểm BA cần chốt:** Một yêu cầu có thể tham chiếu nhiều giao dịch, nhưng từng giao dịch phải được liệt kê và kiểm tra độc lập. Bài thực hành dưới đây giới hạn một yêu cầu gắn với một giao dịch thu để tránh hiểu nhầm rằng cứ trùng người bệnh là có thể gộp mọi khoản.

## 3. Tách số phải chịu, số đã thu và số hoàn giả lập

Với một tập dòng dịch vụ có cùng phạm vi và phiên bản phân bổ:

```text
Giá trị dịch vụ còn hiệu lực
  = phần người bệnh chịu + phần bảo hiểm chịu + phần bên khác chịu (nếu có)

Tiền thu ròng của một bên
  = các sự kiện thu đã xác nhận của bên đó
    - các sự kiện hoàn đã xác nhận của bên đó
```

Số còn phải thu chỉ được đối chiếu sau khi đã cập nhật đầy đủ phân bổ, hủy dịch vụ và các sự kiện điều chỉnh liên quan. Không tự chuyển phần bảo hiểm chịu sang người bệnh chỉ vì bảo hiểm chưa trả. Không coi số dư âm hoặc lệch là quyền tự động tạo thêm lần thu hoặc hoàn; chuyển sang kiểm tra ngoại lệ.

Chứng từ thu mô phỏng bám vào **sự kiện thu gốc**. Nếu sau đó có hoàn giả lập, chứng từ cũ vẫn phản ánh khoản đã thu tại thời điểm đó. Màn hình tổng hợp có thể hiển thị liên kết tới sự kiện hoàn và số thu ròng hiện tại, nhưng không viết đè số tiền gốc thành số ròng.

Người đề nghị bên nhận thông tin hóa đơn cũng có thể khác người trực tiếp thanh toán. Thay đổi bên nhận đề nghị không làm đổi chủ thể đã trả tiền, không đổi phân bổ bảo hiểm và không tự mở quyền xem dữ liệu y tế cho bên nhận mới.

## 4. Quyền xử lý theo từng công việc

Bảng dưới đây là chính sách **giả định riêng cho bài tập**, không phải một bộ vai trò bắt buộc cho mọi cơ sở.

| Vai trò giả lập | Được thực hiện trong phạm vi được giao | Không được thực hiện chỉ nhờ vai trò này |
|---|---|---|
| Người yêu cầu đã được xác minh phạm vi | Xem bản chứng từ được phép; tạo, bổ sung hoặc rút yêu cầu của mình trước khi bàn giao | Sửa sự kiện thu, đổi bên trả, đọc hồ sơ người khác hoặc tự duyệt yêu cầu |
| Thu ngân | Kiểm tra sự kiện thu; đề nghị tạo chứng từ mô phỏng; xem kết quả tạo và lịch sử tải lại thuộc quầy được phân công | Tự sửa số tiền gốc, sửa kết quả, gộp hồ sơ hoặc cấp quyền cho bên nhận mới |
| Nhân viên tiếp nhận yêu cầu | Kiểm tra đủ dữ liệu tối thiểu; ghi nhận phiên bản bổ sung; chuyển yêu cầu nội bộ | Tạo hóa đơn thực, xác nhận đã thu chỉ từ lời khai, thay đổi phân bổ chi trả |
| Người rà soát được phân công | Chấp nhận hoặc trả lại đúng phiên bản yêu cầu; kiểm tra mâu thuẫn với giao dịch | Tự phê duyệt thay đổi do chính mình lập trong tình huống yêu cầu tách người lập và duyệt |
| Nhóm xử lý thông tin hóa đơn giả lập | Nhận gói thông tin tối thiểu đã được rà soát; phản hồi mã tiếp nhận và kết quả công việc giả lập | Truy cập toàn bộ bệnh án hoặc tạo giao dịch tài chính trong bài tập |
| Nhân viên quản lý định danh | Xem xét liên kết hồ sơ trùng theo quy trình riêng có phê duyệt và lịch sử | Dùng quyền gộp hồ sơ để đổi người đã trả tiền hoặc chứng từ gốc |
| Người kiểm tra có quyền đọc lịch sử | Đối chiếu chứng từ, phiên bản yêu cầu và nhật ký theo mục đích được giao | Sửa lịch sử, tự mở quyền tải hàng loạt hoặc dùng quyền đọc để giao dịch |

Các nguyên tắc truy cập cần thể hiện trong yêu cầu:

- Kiểm tra quyền lúc mở danh sách, xem chi tiết, tải bản mô phỏng, xem phiên bản cũ và bàn giao. Có quyền thấy một dòng trong danh sách không đương nhiên có quyền đọc mọi thông tin của dòng đó.
- Xác minh tư cách người yêu cầu bằng kết quả kiểm tra quyền trong môi trường giả lập. Biết mã chứng từ, cầm một bản chụp hoặc được điền làm bên nhận đề nghị chưa đủ để được xem dữ liệu.
- Tách quyền sửa nội dung yêu cầu khỏi quyền rà soát và quyền điều chỉnh tài chính ở quy trình khác.
- Thu hồi quyền phải có hiệu lực với lần truy cập kế tiếp. Không dùng đường dẫn cũ hoặc bản tải lại như cách vượt kiểm soát.
- Gói thông tin công việc không chứa nội dung kết quả, lý do khám hoặc chẩn đoán. Với bài này, chỉ dùng mã giả lập và bí danh; không thu thập giấy tờ, thông tin liên hệ thật hay dữ liệu nhạy cảm trong tệp đính kèm.

FHIR nêu rõ mô hình trao đổi dữ liệu không thay thế hệ thống xác thực và phân quyền. Khi tham khảo FHIR, BA vẫn phải mô tả chính sách truy cập cụ thể cho sản phẩm. [HL7 FHIR R4 – Security](https://hl7.org/fhir/R4/security.html)

## 5. Dữ liệu tối thiểu và lịch sử cần giữ

### 5.1. Chứng từ thu mô phỏng

| Nhóm dữ liệu | Ví dụ giả lập | Mục đích |
|---|---|---|
| Mã chứng từ và nhãn mẫu | `CT-DEMO-28011`, `MOCK_ONLY` | Phân biệt bản mô phỏng với giao dịch thực |
| Sự kiện thu gốc | `THU-DEMO-28011` | Truy ngược về một lần thu cụ thể |
| Phạm vi vận hành | `LK-DEMO-28`; liên kết phân bổ `PB-DEMO-28-v1` | Đối chiếu lượt khám và các dòng tiền thuộc lần thu |
| Chủ thể và bên trả ở thời điểm thu | `NB-DEMO-28`; `BEN-TRA-NB` | Không nhầm người bệnh, bên trả và bên nhận đề nghị |
| Số tiền và đơn vị | `500000 VND` | Diễn đạt đúng khoản thu giả lập |
| Dấu vết tạo | Thời điểm giả lập, mã vai trò tạo, phiên bản mẫu | Giải thích bản mô phỏng được tạo trong bối cảnh nào |
| Tình trạng và liên kết | `MOCK_RELEASED`; tham chiếu bản thay thế nếu có | Ngăn sử dụng nhầm bản và không mất lịch sử |

Dòng phân bổ chi tiết có thể được giữ bằng tham chiếu tới bản chụp phân bổ đúng phiên bản, không cần sao chép toàn bộ danh mục dịch vụ vào mọi bản chứng từ. Lưu cả tham chiếu gốc tại thời điểm thu và liên kết định danh hiện hành nếu sau này có gộp hồ sơ được phê duyệt.

### 5.2. Yêu cầu thông tin hóa đơn

Một yêu cầu tối thiểu gồm:

- Mã yêu cầu, số phiên bản và phạm vi giao dịch được tham chiếu.
- Mã người yêu cầu giả lập, vai trò và kết quả xác minh phạm vi. Không lưu thêm bản sao giấy tờ trong bài.
- Bí danh bên nhận đề nghị, chẳng hạn `DON-VI-DEMO-A`; tùy chọn nhận kết quả qua hộp thư **nội bộ mô phỏng**, không có địa chỉ liên hệ thật.
- Trạng thái công việc, nhóm đang chịu trách nhiệm, thời điểm giả lập và mã lý do khi yêu cầu bị trả lại, rút hoặc đổi.
- Phiên bản đã được rà soát, mã bàn giao nội bộ giả lập và tham chiếu phản hồi tương ứng.

Đây là dữ liệu quản lý **yêu cầu thông tin**, không phải cấu trúc hóa đơn. Không bổ sung trường thuế hoặc suy đoán thành phần bắt buộc của hóa đơn thực.

### 5.3. Hai lớp lịch sử khác nhau

1. **Lịch sử thay đổi nội dung:** phiên bản nào tạo từ phiên bản nào; trường nào đổi; giá trị trước/sau trong phạm vi dữ liệu giả lập; ai đề nghị, ai rà soát; lý do và giao dịch tham chiếu. Ví dụ `YC-DEMO-28-v2` đổi bí danh bên nhận từ A sang B, không đổi số tiền của giao dịch thu.
2. **Nhật ký hành động:** ai đã xem, tải, tạo, gửi lại, chấp nhận, từ chối hoặc bị chặn; thao tác tác động đối tượng nào; khi nào; kết quả gì. Nhật ký không cần chép lại toàn bộ nội dung yêu cầu hoặc kết quả y tế.

Một bản yêu cầu mới không thay thế cho nhật ký truy cập. Ngược lại, dòng “đã sửa yêu cầu” không đủ để biết phiên bản đã bàn giao chứa nội dung gì. Có thể tham khảo sự phân biệt giữa nguồn gốc phiên bản trong Provenance và sự kiện phục vụ kiểm tra trong AuditEvent; mô hình bài tập không tự nhận là hồ sơ FHIR hoàn chỉnh. [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html), [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html)

## 6. Luồng phát hành chứng từ thu mô phỏng

```mermaid
flowchart TD
    A["Đề nghị chứng từ mô phỏng"] --> B{"Có quyền và đúng phạm vi?"}
    B -->|Không| C["Chặn và ghi nhật ký tối thiểu"]
    B -->|Có| D{"Sự kiện thu giả lập đã xác nhận?"}
    D -->|Chưa hoặc mâu thuẫn| E["Chờ kiểm tra giao dịch"]
    D -->|Có| F{"Đã có chứng từ cho sự kiện này?"}
    F -->|Có| G["Trả lại tham chiếu bản đã có"]
    F -->|Chưa| H["Chốt dữ liệu nguồn và phiên bản mẫu"]
    H --> I["Tạo bản có nhãn MOCK_ONLY"]
    I --> J{"Đã lưu và đọc lại được?"}
    J -->|Chưa| K["Hiển thị đang xử lý hoặc lỗi có thể tra cứu"]
    J -->|Có| L["Ghi trạng thái MOCK_RELEASED"]
    L --> M["Cho phép xem hoặc tải trong phạm vi quyền"]
```

### 6.1. Điều kiện đầu vào

Thu ngân phải nhìn thấy một sự kiện thu giả lập đã xác nhận, số tiền dương, đúng bên trả, đúng đơn vị và liên kết được tới phân bổ đang được sử dụng. Ảnh màn hình “đang chờ” hoặc lời người yêu cầu kể lại không được dùng thay sự kiện nguồn.

Nếu có mâu thuẫn định danh hoặc phạm vi giao dịch chưa rõ, yêu cầu được giữ ở trạng thái chờ kiểm tra. Không chọn giao dịch gần nhất theo tên, không tự chuyển sang người bệnh khác và không tạo bản tạm có hình thức giống đã hoàn tất.

### 6.2. Chống tạo trùng và xử lý lỗi không rõ kết quả

Trong mô hình bài tập, khóa nghiệp vụ cho một chứng từ gốc là **mã sự kiện thu + loại bản mô phỏng gốc**. Hai lần bấm, hai nhân viên thao tác đồng thời hoặc lần thử lại sau lỗi mạng phải quy về cùng khóa. Việc kiểm tra và dành quyền tạo cần có hiệu lực tại điểm ghi nhận chung, không chỉ khóa nút trên một màn hình.

Nếu màn hình mất phản hồi sau khi đề nghị tạo:

1. Tra cứu trạng thái theo mã đề nghị hoặc mã sự kiện thu.
2. Nếu đã tạo, trả lại cùng mã chứng từ; lần tải thêm là sự kiện truy cập, không phải một lần thu hoặc một chứng từ gốc mới.
3. Nếu còn xử lý, giữ trạng thái chờ và cho biết cách tra cứu lại.
4. Nếu đã thất bại và được phép thử lại, dùng cùng mã đề nghị để hệ thống phân biệt thử lại với yêu cầu mới.

Khi dữ liệu nguồn sai, thu ngân không sửa trực tiếp vào bản đã tạo. Một quy trình điều chỉnh riêng phải xác định nguyên nhân, người phê duyệt và liên kết bản bị ảnh hưởng. Bài học chỉ yêu cầu giữ được lịch sử và hiển thị rõ tình trạng; không hướng dẫn xử lý chứng từ hoặc hóa đơn thực.

### 6.3. Mẫu hiển thị dùng cho kiểm thử

```text
MẪU HỌC TẬP – KHÔNG CÓ GIÁ TRỊ GIAO DỊCH
Loại: Chứng từ thu mô phỏng
Mã: CT-DEMO-28011
Giao dịch thu giả lập: THU-DEMO-28011
Lượt khám giả lập: LK-DEMO-28
Bên trả: BEN-TRA-NB
Số tiền của lần thu: 500000 VND
Trạng thái: MOCK_RELEASED
Không phải hóa đơn. Không chứng minh bảo hiểm đã thanh toán.
```

Mẫu không chứa tên thật, dữ liệu lâm sàng, trường thuế, số tài khoản, mã thanh toán hoặc liên kết tới một hệ thống giao dịch thật. Phần tổng hợp sau này có thể liên kết sự kiện hoàn giả lập, nhưng số `500000 VND` trong bản gốc không bị ghi đè.

## 7. Luồng yêu cầu thông tin hóa đơn

Các nhãn sau là trạng thái nội bộ đề xuất cho bài tập, không phải trạng thái hóa đơn hay trạng thái chuẩn FHIR:

```text
DRAFT -> SUBMITTED -> UNDER_REVIEW
UNDER_REVIEW -> NEEDS_INFO -> SUBMITTED
UNDER_REVIEW -> READY_FOR_HANDOFF -> HANDED_OFF
HANDED_OFF -> ACKNOWLEDGED -> CLOSED_MOCK
DRAFT / SUBMITTED / NEEDS_INFO -> WITHDRAWN
```

| Bước | Người chịu trách nhiệm | Bằng chứng cần có trước khi chuyển bước |
|---|---|---|
| Lập yêu cầu | Người yêu cầu hoặc nhân viên tiếp nhận được quyền | Đúng giao dịch; phạm vi đã xác minh; bí danh bên nhận và tùy chọn nhận trong môi trường mô phỏng |
| Nộp yêu cầu | Người được phép nộp | Nội dung đủ theo bộ trường tối thiểu; không có dữ liệu thật hoặc nội dung y tế thừa |
| Rà soát | Người rà soát được phân công | Chỉ rõ phiên bản đang xem; kiểm tra giao dịch và các thay đổi tài chính liên quan |
| Yêu cầu bổ sung | Người rà soát | Mã lý do rõ: thiếu phạm vi, thiếu bí danh hoặc giao dịch đang có ngoại lệ; không trả về thông báo chung chung |
| Sẵn sàng bàn giao | Người rà soát | Phiên bản cụ thể đã chấp nhận; không còn mâu thuẫn đang chặn; quyền người nhận nội bộ còn hiệu lực |
| Bàn giao giả lập | Nhân viên được phân công | Gói tối thiểu gắn mã yêu cầu và phiên bản; mã bàn giao để thử lại không tạo hai hồ sơ công việc |
| Xác nhận đã nhận | Nhóm xử lý giả lập | Phản hồi chỉ rõ cùng mã yêu cầu, cùng phiên bản và mã bàn giao |
| Đóng công việc mô phỏng | Người được quyền đóng | Có phản hồi kết quả xử lý giả lập cho đúng phiên bản, không chỉ có xác nhận “đã nhận” |

### 7.1. Thay đổi thông tin trong khi xử lý

- **Trước bàn giao:** tạo phiên bản mới từ bản trước, lưu lý do; mọi chấp nhận cũ không được tự áp dụng cho nội dung đã đổi. Nếu hai người cùng sửa từ v1, hệ thống phải phát hiện bản nền đã cũ, không để bản ghi sau âm thầm xóa bản ghi trước.
- **Sau bàn giao:** không sửa âm thầm gói đã gửi. Tạo yêu cầu thay đổi gắn phiên bản đã bàn giao, chờ rà soát và phối hợp với nhóm nhận trong mô phỏng. Trạng thái hiển thị rõ “có thay đổi chờ xử lý”; phản hồi về v1 không đóng thay đổi ở v2.
- **Khi rút yêu cầu:** quyền rút trực tiếp chỉ áp dụng các trạng thái đã nêu. Sau bàn giao, ghi đề nghị rút và chờ xác nhận xử lý của nhóm nhận giả lập; không xóa lịch sử hoặc khẳng định bên nhận đã ngừng xử lý.
- **Khi đổi bên nhận đề nghị:** kiểm tra lại phạm vi được phép chia sẻ; thay đổi này không cấp quyền cho bên nhận mới trên hồ sơ người bệnh.

### 7.2. Điều không được tự động suy ra

`HANDED_OFF` chỉ chứng minh bước bàn giao trong bài tập. `ACKNOWLEDGED` chỉ chứng minh bên nhận giả lập đã xác nhận nhận gói. `CLOSED_MOCK` là hoàn tất công việc giả lập theo tiêu chí đã định. Không trạng thái nào chứng minh một hóa đơn thực đã được phát hành.

Tương tự, thông báo về trạng thái thanh toán không nên được xem như bằng chứng cho tất cả các việc tài chính khác. PaymentNotice của FHIR có phạm vi thông báo trạng thái thanh toán và phân biệt với phản hồi phân bổ quyền lợi cũng như đối chiếu khoản trả. Bài này chỉ tham khảo cách tách khái niệm đó, không ánh xạ chứng từ thu nội bộ thành PaymentNotice. [HL7 FHIR R4 – PaymentNotice](https://hl7.org/fhir/R4/paymentnotice.html)

## 8. Ví dụ hoàn chỉnh: một lần thu, một yêu cầu và các thay đổi liên quan

### 8.1. Dữ kiện đầu vào giả lập

Chủ thể `NB-DEMO-28` có lịch hẹn hợp lệ `LH-DEMO-28-A`. Lịch `LH-DEMO-28-B` được xác định là lịch trùng và đã hủy trước khi tạo hoạt động tài chính. Chỉ có một lượt khám `LK-DEMO-28` trong phạm vi ca này.

Lượt khám có hai chỉ định dịch vụ phi lâm sàng hóa về nội dung, chỉ đặt tên A và B để học luồng vận hành:

| Dòng giả lập | Giá trị dịch vụ | Người bệnh chịu | Bảo hiểm chịu |
|---|---:|---:|---:|
| `CD-DEMO-A` | 300.000 VND | 200.000 VND | 100.000 VND |
| `CD-DEMO-B` | 500.000 VND | 300.000 VND | 200.000 VND |
| **Tổng trước hủy** | **800.000 VND** | **500.000 VND** | **300.000 VND** |

Đây là phân bổ giả lập được đề bài cho sẵn, không phải hướng dẫn xác định quyền lợi bảo hiểm. Bảo hiểm chưa trả khoản nào. Một sự kiện thu `THU-DEMO-28011` xác nhận giả lập người bệnh đã trả `500.000 VND`, phân bổ `200.000` cho A và `300.000` cho B. Không có lần thu nào từ lịch hẹn trùng.

### 8.2. Diễn biến và quyết định nghiệp vụ

| Mốc giả lập | Diễn biến | Quyết định và dấu vết cần giữ |
|---|---|---|
| T1 | Thu ngân đề nghị chứng từ dựa trên `THU-DEMO-28011` | Tạo `CT-DEMO-28011` với số `500.000 VND`, tham chiếu phân bổ v1; không ghi `800.000` hoặc `300.000` là số đã thu |
| T2 | Màn hình báo mất phản hồi; nhân viên bấm lại | Tra theo khóa nghiệp vụ và trả lại cùng chứng từ; không tạo thêm khoản thu hoặc mã chứng từ gốc |
| T3 | Người yêu cầu nộp `YC-DEMO-28-v1`, bên nhận đề nghị `DON-VI-DEMO-A` | Gắn đúng giao dịch, ghi quyền đã kiểm tra; trạng thái `SUBMITTED`, chưa có bằng chứng bàn giao |
| T4 | Đề nghị đổi bên nhận thành `DON-VI-DEMO-B` trước bàn giao | Tạo v2, ghi giá trị trước/sau và lý do; v1 được giữ; v2 phải được rà soát lại, không thay bên trả trong sự kiện thu |
| T5 | Quy trình vận hành riêng xác nhận hủy B khi chưa thực hiện; quy trình hoàn riêng cung cấp sự kiện hoàn giả lập `HOAN-DEMO-28-B`, `300.000 VND` cho người bệnh | Giữ chứng từ gốc `500.000`; liên kết sự kiện hoàn với lần thu và dòng B; phân bổ mới loại phần B của cả người bệnh và bảo hiểm |
| T6 | Yêu cầu đang chờ rà soát bị ảnh hưởng bởi thay đổi tại T5 | Tạo v3 tham chiếu hiện trạng mới và lịch sử v2; không tự đổi số tiền trong chứng từ gốc; người rà soát chấp nhận đúng v3 |
| T7 | Bàn giao v3 trong hộp công việc mô phỏng | Lưu `BG-DEMO-28-v3`; phản hồi phải khớp v3. Phản hồi trễ về v2 không được đóng v3 |
| T8 | Nhóm xử lý giả lập xác nhận nhận và sau đó trả kết quả công việc giả lập cho v3 | Ghi hai sự kiện riêng; chỉ đóng `CLOSED_MOCK` khi có phản hồi kết quả đúng phiên bản |

Tại T5, bài tập giả định **sự kiện hoàn đã được xác nhận trong dữ liệu nguồn**. Người học không thực hiện hoàn tiền. Nếu mới có đề nghị hoàn hoặc còn chờ xác nhận, phải hiển thị trạng thái chờ, không ghi như đã hoàn thành.

### 8.3. Đối chiếu sau hủy và hoàn giả lập

| Khoản kiểm tra | Số đúng sau T5 |
|---|---:|
| Giá trị dịch vụ còn hiệu lực | 300.000 VND |
| Người bệnh chịu | 200.000 VND |
| Bảo hiểm chịu | 100.000 VND |
| Người bệnh đã trả theo sự kiện thu gốc | 500.000 VND |
| Đã hoàn giả lập cho người bệnh | 300.000 VND |
| Thu ròng từ người bệnh | 200.000 VND |
| Người bệnh còn phải trả | 0 VND |
| Bảo hiểm đã trả | 0 VND |
| Phần bảo hiểm còn chưa trả | 100.000 VND |

Kiểm tra chéo: `300.000 = 200.000 + 100.000`; thu ròng `500.000 - 300.000 = 200.000`; `200.000` thu ròng cộng `100.000` còn chưa trả bằng `300.000` giá trị còn hiệu lực. Các số này chỉ thuộc một ca giả lập, không cộng vào các bài tập độc lập ở cuối bài.

### 8.4. Hai thay đổi phi tài chính cần kiểm soát

**Gộp hồ sơ trùng:** Sau T8, nhóm định danh phát hiện `NB-DEMO-28-DUP` có thể là hồ sơ trùng. Chỉ sau khi có quyết định gộp được người có quyền phê duyệt, hệ thống mới ghi liên kết về hồ sơ chuẩn `NB-DEMO-28`. Không xóa tham chiếu cũ của chứng từ, không nhân đôi `THU-DEMO-28011`, không tự chia sẻ chứng từ cho tài khoản từng gắn với hồ sơ trùng. Quyền truy cập phải được đánh giá lại theo liên kết hiện hành. Trong lúc chưa rõ định danh, chặn việc phát hành hoặc chia sẻ bản mới đang phụ thuộc vào kết luận đó và chuyển người phụ trách kiểm tra.

**Điều chỉnh kết quả:** Dịch vụ A có đối tượng kết quả `KQ-DEMO-A-v1`; nhóm được quyền quản lý kết quả tạo v2 vì đính chính mã tệp hiển thị trong mô phỏng. Không có nội dung chuyên môn y tế trong ca. Lưu quan hệ v2 thay thế v1 và dấu vết phê duyệt theo quy trình kết quả riêng. Việc này không tự tạo lần thu, lần hoàn hoặc yêu cầu thông tin hóa đơn mới. Nhân viên tiếp nhận yêu cầu chỉ cần biết có hay không tác động đến phạm vi công việc được giao, không cần đọc nội dung kết quả. Nếu thực sự có thay đổi tài chính ở quy trình khác, phải nhận sự kiện điều chỉnh riêng đã được phép, không suy từ kết quả v2.

### 8.5. Sản phẩm đầu ra: hồ sơ kiểm thử đầu-cuối

Bộ đầu ra dưới đây kết hợp mẫu hiển thị tại mục 6.3, các dấu vết T1–T8 và số đối chiếu tại mục 8.3. Tất cả nằm trong hộp công việc mô phỏng; không tạo hoặc gửi hóa đơn thực.

| Thành phần đầu ra | Giá trị hoặc điều kiện hoàn tất trong ca |
|---|---|
| Chứng từ gốc | `CT-DEMO-28011`, nhãn mẫu học tập, `MOCK_RELEASED`, tham chiếu `THU-DEMO-28011`, bên trả `BEN-TRA-NB`, khoản thu gốc `500000 VND`, phân bổ tại thời điểm thu `PB-DEMO-28-v1` |
| Lịch sử yêu cầu | v1: bên nhận A; v2: đổi thành B với lý do và người đổi; v3: giữ bên nhận B, cập nhật phạm vi sau hủy B, liên kết v2 và sự kiện `HOAN-DEMO-28-B`; mọi bản cũ vẫn tra cứu được trong phạm vi quyền |
| Hiện trạng sau hủy | Dịch vụ A còn hiệu lực `300000 VND`; người bệnh chịu và thu ròng `200000 VND`; bảo hiểm chịu nhưng chưa trả `100000 VND`; bản chứng từ gốc vẫn là `500000 VND` |
| Rà soát và bàn giao | Dấu vết người rà soát chấp nhận v3; `BG-DEMO-28-v3` chỉ mang v3 và tham chiếu tối thiểu, không kèm nội dung kết quả |
| Phản hồi | Một sự kiện xác nhận nhận v3 và một sự kiện trả kết quả công việc giả lập v3; mỗi sự kiện cùng tham chiếu mã bàn giao, có vai trò thực hiện và mốc giả lập |
| Trạng thái kết thúc | `CLOSED_MOCK` cho v3 sau phản hồi kết quả hợp lệ; chứng từ, khoản thu và các bản v1/v2 không bị tạo thêm hoặc ghi đè |

Các tiêu chí Given–When–Then sau kiểm chứng riêng những điểm dễ sai; bộ tiêu chí đầy đủ còn có ở mục 10:

| Mã | Given: Điều kiện đã có | When: Hành động giả lập | Then: Kết quả quan sát được |
|---|---|---|---|
| AC-01 | `CT-DEMO-28011` đã lưu nhưng màn hình mất phản hồi | Hai đề nghị tạo lại cùng tham chiếu `THU-DEMO-28011` | Cùng trả `CT-DEMO-28011`; vẫn một chứng từ gốc và một sự kiện thu; lần truy cập được ghi riêng |
| AC-02 | Hủy B và hoàn `300000 VND` đã được xác nhận ở quy trình riêng | Mở đối chiếu và chứng từ gốc | Thu ròng người bệnh `200000 VND`, bảo hiểm còn chưa trả `100000 VND`; chứng từ gốc giữ `500000 VND` và có liên kết sự kiện hoàn |
| AC-03 | v3 đã được rà soát và bàn giao bằng `BG-DEMO-28-v3` | Nhận thông điệp tự ghi phiên bản đích là v2 | Không xem thông điệp là xác nhận cho v3; ghi ngoại lệ để kiểm tra, giữ trạng thái v3 hiện có |
| AC-04 | Nhóm nhận đã xác nhận nhận đúng v3 | Người được quyền đóng thử đóng trước khi có kết quả công việc giả lập | Không đóng `CLOSED_MOCK`; hiển thị đang chờ kết quả; chỉ cho đóng sau phản hồi kết quả khớp mã yêu cầu, v3 và mã bàn giao |

Trong diễn biến T1–T8, chỉ v3 có bằng chứng bàn giao. Vì vậy, thông điệp tự ghi v2 ở AC-03 còn thiếu bằng chứng khớp bàn giao của v2; không được coi là phản hồi hợp lệ của một gói đã gửi. Đây là nhánh kiểm thử thông điệp sai tham chiếu, không phải thêm một lần bàn giao v2 vào ca.

### 8.6. Vì sao chọn các ranh giới thiết kế này?

1. **Khóa chứng từ theo sự kiện thu, không theo người bệnh hoặc lượt khám:** một lượt khám có thể có nhiều lần thu. Khóa này ngăn thử lại tạo trùng mà vẫn không gộp nhầm hai khoản thu thật sự khác nhau trong dữ liệu giả lập.
2. **Tách bản gốc với tổng hợp hiện hành:** bản gốc giải thích điều đã được ghi nhận tại thời điểm thu; tổng hợp giải thích tình trạng sau hủy và hoàn. Tách hai góc nhìn giúp kiểm chứng chênh lệch mà không xóa bằng chứng cũ.
3. **Rà soát và phản hồi gắn đúng phiên bản:** đổi phạm vi ở v3 có thể khiến chấp nhận v2 không còn phù hợp. Tham chiếu phiên bản và mã bàn giao ngăn một xác nhận cũ đóng sai nội dung mới.
4. **Quyền theo công việc, không theo quan hệ dữ liệu:** biết mã chứng từ, cùng bí danh hoặc được ghi làm bên nhận không đủ để tải. Chính sách này giữ việc gộp hồ sơ và đính chính kết quả ở đúng nhóm có trách nhiệm, tránh mở rộng dữ liệu cho nhân viên chỉ tiếp nhận yêu cầu.

## 9. Ngoại lệ cần đặc tả rõ

| Ngoại lệ | Phản hồi nghiệp vụ | Không được làm |
|---|---|---|
| Sự kiện thu đang chờ hoặc bị đánh dấu mâu thuẫn | Giữ yêu cầu chứng từ chờ kiểm tra; nêu nhóm chịu trách nhiệm | Dùng lời khai để phát hành mô phỏng như đã xác nhận |
| Tải thất bại sau khi đã tạo | Tra lại chứng từ cùng mã, kiểm tra quyền ở lần tải mới, ghi kết quả tải | Tạo thêm sự kiện thu để “khớp” màn hình |
| Hai đề nghị tạo đồng thời | Chỉ một chứng từ gốc cho cùng khóa; đề nghị còn lại nhận tham chiếu đã có | Chỉ dựa vào nút bị vô hiệu hóa ở máy thứ nhất |
| Giao dịch hoàn mới đang chờ | Hiển thị “chờ xác nhận hoàn”; chưa trừ khỏi thu ròng đã xác nhận | Gọi yêu cầu hoàn là tiền đã hoàn |
| Có chênh lệch tổng phân bổ | Chặn kết luận tất toán, chuyển kiểm tra đúng phiên bản nguồn | Tự chuyển phần chênh lệch sang người bệnh |
| Yêu cầu bổ sung sau bàn giao | Tạo thay đổi có liên kết, ghi phiên bản đích; chờ rà soát và phản hồi giả lập | Sửa nội dung đã bàn giao mà không lưu vết |
| Bên nhận đề nghị khác bên trả | Kiểm tra quyền chia sẻ và giữ hai khái niệm tách biệt | Tự thay bên trả hoặc cấp quyền hồ sơ y tế |
| Người dùng không còn quyền | Từ chối lần truy cập mới, ghi nhật ký tối thiểu | Dùng đường dẫn cũ để vượt quyền |
| Phản hồi trùng hoặc sai phiên bản | Ghi nhận đã nhận phản hồi; không chuyển trạng thái lần hai; chuyển kiểm tra nếu không khớp | Đóng mọi phiên bản của cùng mã yêu cầu |
| Có dữ liệu thật hoặc nội dung y tế trong phần ghi chú | Không tiếp tục đưa vào mẫu; yêu cầu thay bằng dữ liệu giả lập tối thiểu | Sao chép toàn bộ vào nhật ký, tệp xuất hoặc gói bàn giao |

## 10. Tiêu chí nghiệm thu ở mức nghiệp vụ

Các tiêu chí sau dùng để kiểm thử trên bộ dữ liệu giả lập, không thực hiện giao dịch thật.

1. **Đúng số tiền của lần thu:** Với ca ở mục 8, bản mô phỏng thể hiện `500.000 VND`, không thể hiện `800.000 VND` như số đã thu và không ghi bảo hiểm đã trả.
2. **Thử lại không nhân đôi:** Khi hai đề nghị cùng tham chiếu `THU-DEMO-28011`, chỉ có một chứng từ gốc; cả hai kết quả truy vấn chỉ tới cùng mã. Số sự kiện thu không đổi.
3. **Không thành công giả:** Nếu chưa lưu và đọc lại được bản mô phỏng, trạng thái không được công bố là `MOCK_RELEASED`; người dùng thấy trạng thái chờ hoặc lỗi có thể tra cứu.
4. **Giữ lịch sử nội dung:** Khi v1 đổi bí danh bên nhận để thành v2, truy xuất được cả hai phiên bản, lý do đổi và người thực hiện; không thay bên trả trong sự kiện thu.
5. **Duyệt đúng phiên bản:** Nếu v2 đã được rà soát nhưng phát sinh v3 vì thay đổi phạm vi, không bàn giao v3 bằng chấp nhận của v2. Nhận phản hồi về v2 không đóng v3.
6. **Hoàn không sửa khoản thu gốc:** Sau sự kiện hoàn giả lập `300.000 VND`, chứng từ gốc vẫn ghi `500.000 VND`; tổng hợp hiện hành hiển thị thu ròng `200.000 VND` và bảo hiểm còn chưa trả `100.000 VND`.
7. **Giới hạn dữ liệu:** Người xử lý yêu cầu xem được gói mã giả lập tối thiểu nhưng không xem nội dung kết quả. Bí danh bên nhận không tự tạo quyền truy cập.
8. **Đúng liên kết khi thay đổi hồ sơ:** Sau quyết định gộp hồ sơ giả lập, tra được nguồn tham chiếu cũ và hồ sơ chuẩn hiện hành; số khoản thu, chứng từ và yêu cầu không tự tăng.
9. **Kiểm tra quyền sau thay đổi:** Với người bị thu hồi quyền, mở lại đường dẫn chứng từ hoặc phiên bản cũ bị từ chối; nhật ký ghi hành động và kết quả mà không lộ toàn bộ nội dung.
10. **Đúng nghĩa hoàn tất:** Xác nhận nhận gói chỉ chuyển tới `ACKNOWLEDGED`; muốn đóng `CLOSED_MOCK` phải có phản hồi kết quả công việc giả lập khớp mã và phiên bản.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Thiết kế một trạng thái “đã xuất” cho mọi đối tượng | Nhầm đối tượng và bằng chứng; yêu cầu vừa được tiếp nhận có thể bị báo đã hoàn tất | Tách sự kiện thu, bản chứng từ mô phỏng, yêu cầu và bàn giao; ghi điều kiện chuyển trạng thái riêng. `ACKNOWLEDGED` không thay `CLOSED_MOCK` |
| Lấy tổng giá dịch vụ làm số trên chứng từ thu | Lẫn nghĩa vụ chi trả với khoản đã thu; có thể thông báo người bệnh đã trả cả phần bảo hiểm chưa trả | Truy về giao dịch thu và phân bổ của đúng bên. Trong ca mục 8, ghi khoản đã thu `500000`, không ghi `800000`; phần bảo hiểm chưa trả hiển thị riêng ở đối chiếu |
| Coi tải lại là phát hành mới | Mất phản hồi màn hình bị hiểu là chưa tạo; đếm trùng chứng từ hoặc bỏ qua quyền đã thu hồi | Giữ một chứng từ gốc cho khóa nghiệp vụ; tra lại cùng mã, ghi sự kiện tải riêng và tái kiểm tra quyền ở lần tải mới |
| Sửa số tiền trên bản đã tạo để khớp số ròng | Không phân biệt lịch sử với hiện trạng; mất khả năng giải thích lần thu gốc và sự kiện hoàn | Giữ chứng từ gốc, liên kết sự kiện hoàn hoặc điều chỉnh đã xác nhận. Bản gốc `500000` vẫn giữ nguyên khi tổng hợp hiện hành còn `200000` |
| Đổi bên nhận đề nghị đồng nghĩa đổi bên trả | Gộp hai thuộc tính khác mục đích; lịch sử bên đã trả bị thay và bên nhận có thể được chia sẻ quá phạm vi | Mô hình hóa hai thuộc tính ở hai đối tượng khác nhau, với quyền sửa khác nhau; rà soát quyền chia sẻ khi đổi bí danh bên nhận, không sửa bên trả của sự kiện thu |
| Lưu lịch sử nhưng không ghi phiên bản được bàn giao | Chỉ giữ mã yêu cầu chung; xác nhận cũ có thể đóng nội dung mới chưa được kiểm tra | Mỗi bàn giao và phản hồi tham chiếu phiên bản cụ thể và mã bàn giao; phản hồi v2 không đóng v3, chấp nhận v2 không tự áp dụng cho v3 |
| Gửi toàn bộ hồ sơ người bệnh để “đủ thông tin” | Không xác định dữ liệu tối thiểu theo công việc; lộ nội dung ngoài quyền của nhóm tiếp nhận | Chỉ dùng gói mã giả lập tối thiểu phục vụ yêu cầu; kết quả và hồ sơ chuyên môn ở ngoài phạm vi, ghi chú có dữ liệu thật phải được thay trước khi tiếp tục |

## Bài thực hành

Mỗi bài dưới đây là một ca độc lập với dữ liệu giả lập riêng, không cộng số tiền giữa các bài hoặc với ví dụ mục 8. Chỉ tạo bảng phân tích, tiêu chí và bản nhãn học tập; không thực hiện giao dịch hay gửi thông tin ra ngoài.

### Bài thực hành 1: Chọn đúng nguồn cho bản mô phỏng

Ca `LK-X0` có tổng giá trị còn hiệu lực `700000 VND`, phân bổ cho sẵn: người bệnh chịu `400000 VND`, bảo hiểm chịu `300000 VND`. Sự kiện `THU-X0` xác nhận đã thu giả lập của người bệnh `250000 VND`; bảo hiểm chưa trả, không có hoàn. Vai trò `TN-X0` có quyền đề nghị bản mô phỏng cho sự kiện này. Một lịch hẹn trùng `LH-X0-B` đã bị hủy trước khi tạo lượt khám và không có sự kiện thu.

Đầu ra: lập bảng gồm mã sự kiện nguồn, số tiền của bản mô phỏng, bên trả, phần mỗi bên còn chưa trả và cách xử lý nếu được yêu cầu tạo chứng từ chỉ từ `LH-X0-B`. Nêu nhãn bắt buộc trên bản mô phỏng.

<details>
<summary>Đáp án gợi ý bài thực hành 1</summary>

| Trường đối chiếu | Kết quả |
|---|---|
| Sự kiện nguồn | `THU-X0` |
| Số tiền bản mô phỏng | `250000 VND`, vì đây là số đã thu được xác nhận, không phải tổng giá trị hay toàn bộ phần phải chịu |
| Bên trả | Người bệnh giả lập của ca `LK-X0` |
| Người bệnh còn chưa trả | `400000 - 250000 = 150000 VND` |
| Bảo hiểm còn chưa trả | `300000 VND`, không chuyển sang người bệnh |
| Đề nghị dựa riêng vào lịch trùng | Không tạo bản như đã thu; giải thích thiếu sự kiện thu đã xác nhận và chuyển kiểm tra nếu có tranh chấp |

Bản mô phỏng phải có nhãn **MẪU HỌC TẬP – KHÔNG CÓ GIÁ TRỊ GIAO DỊCH** và nêu không phải hóa đơn. Lịch hẹn đã hủy không chứng minh đã phát sinh thu; ngay cả lịch hợp lệ cũng không thay thế được sự kiện thu.

</details>

### Bài thực hành 2: Chứng từ có cần tạo lại?

Giao dịch giả lập `THU-X1` đã xác nhận `450.000 VND`. `CT-X1` đã được lưu thành công với nhãn mẫu. Người dùng không nhận được phản hồi nên đề nghị tạo lần nữa. Sau đó, cùng người này bị thu hồi quyền xem trước khi bấm tải.

Hãy xác định: số chứng từ gốc, cách trả lời đề nghị lần hai, quyền tải tại thời điểm cuối và các sự kiện cần có trong nhật ký.

<details>
<summary>Đáp án gợi ý bài thực hành 2</summary>

Chỉ có một chứng từ gốc cho `THU-X1`. Đề nghị lần hai được đối chiếu cùng khóa và nhận lại trạng thái hoặc tham chiếu `CT-X1`, không tạo lần thu mới. Lần tải sau thu hồi quyền bị từ chối dù bản đã được tạo trước đó. Nhật ký phân biệt đề nghị ban đầu, lần thử lại, kết quả tra cứu và lần tải bị chặn; không chép nội dung chứng từ vào mọi dòng nhật ký.

</details>

### Bài thực hành 3: Số ròng và bên nhận đề nghị

Một ca độc lập có dịch vụ X `400.000 VND`, người bệnh chịu `250.000`, bảo hiểm chịu `150.000`. Dịch vụ Y `200.000 VND` do người bệnh chịu toàn bộ. Người bệnh đã trả giả lập `450.000`; bảo hiểm chưa trả. Sau đó Y bị hủy theo quy trình riêng và có sự kiện hoàn giả lập đã xác nhận `200.000` cho người bệnh. Yêu cầu v1 đã bàn giao, nhưng người yêu cầu muốn đổi bí danh bên nhận ở v2.

Hãy tính số thu ròng, phần còn chưa trả, số tiền cần giữ trên chứng từ gốc và cách xử lý v2.

<details>
<summary>Đáp án gợi ý bài thực hành 3</summary>

Giá trị còn hiệu lực `400.000`; người bệnh chịu `250.000`, bảo hiểm chịu `150.000`. Thu ròng người bệnh `450.000 - 200.000 = 250.000`; người bệnh còn phải trả `0`; bảo hiểm chưa trả `150.000`. Chứng từ gốc giữ khoản thu `450.000`, liên kết sự kiện hoàn thay vì sửa còn `250.000`. v2 là thay đổi sau bàn giao, phải có liên kết v1, lý do, rà soát lại và phản hồi giả lập tương ứng; không ghi đè gói v1, không tự đổi bên trả, không coi phản hồi v1 là kết quả cho v2.

</details>

### Bài thực hành 4: Hồ sơ trùng và kết quả có phiên bản

Hai hồ sơ giả lập có cùng bí danh hiển thị nhưng chưa được phê duyệt gộp. Nhân viên tiếp nhận yêu cầu muốn tải chứng từ của hồ sơ thứ hai để đưa vào yêu cầu của hồ sơ thứ nhất. Cùng lúc, một kết quả chuyển từ v1 sang v2 nhưng không có sự kiện điều chỉnh tài chính.

Hãy chỉ ra hai hành động không được suy diễn và nhóm cần xử lý phần định danh.

<details>
<summary>Đáp án gợi ý bài thực hành 4</summary>

Không suy từ bí danh giống nhau ra quyền tải hoặc gộp chứng từ; giữ yêu cầu chờ làm rõ nếu phụ thuộc kết luận định danh. Chuyển nhóm quản lý định danh có quyền xem xét và phê duyệt theo quy trình riêng. Không suy từ kết quả v2 ra quyền đổi khoản thu, hoàn tiền hoặc bên nhận đề nghị; chỉ tiếp nhận thay đổi tài chính qua sự kiện riêng đã được phép. Không cần mở nội dung kết quả để xử lý hai câu hỏi này.

</details>

### Bài thực hành 5: Thiết kế kiểm soát bàn giao và đóng công việc

Ca độc lập `YC-X4` tham chiếu một giao dịch thu giả lập hợp lệ; không có thay đổi tài chính. v1 đã bàn giao bằng `BG-X4-v1` và đã có xác nhận nhận khớp phiên bản, mã yêu cầu và mã bàn giao. Người yêu cầu đề nghị đổi bí danh bên nhận, tạo nội dung v2 nhưng chưa được rà soát; vai trò tiếp nhận không có quyền tự rà soát nội dung mình lập. Nhóm nhận gửi hai lần cùng một phản hồi kết quả công việc giả lập cho v1. Sau đó v2 được người khác có quyền chấp nhận và bàn giao bằng `BG-X4-v2`; nhóm nhận mới xác nhận đã nhận v2, chưa trả kết quả cho v2.

Đầu ra: viết bảng xử lý ba loại phản hồi (kết quả v1 lần đầu, kết quả v1 lặp, xác nhận nhận v2), chỉ rõ công việc nào được đóng và công việc nào còn chờ. Bổ sung hai tiêu chí Given–When–Then để chặn bàn giao v2 chưa được rà soát và chặn đóng v2 chỉ từ xác nhận nhận. Mỗi dòng nêu bằng chứng và vai trò chịu trách nhiệm; không sửa gói v1.

<details>
<summary>Đáp án gợi ý bài thực hành 5</summary>

| Phản hồi | Kiểm tra và kết quả | Trách nhiệm trong mô phỏng |
|---|---|---|
| Kết quả v1 lần đầu | Khớp `YC-X4`, v1 và `BG-X4-v1`, từ nhóm nhận được phép: ghi kết quả cho gói v1; người có quyền có thể đóng công việc của gói v1 theo tiêu chí. Thay đổi v2 vẫn chờ riêng | Nhóm nhận cung cấp bằng chứng; người được quyền đóng kiểm tra và ghi việc đóng gói v1 |
| Kết quả v1 lặp | Nhận diện cùng phản hồi đã xử lý, ghi lần nhận lặp nhưng không tạo thêm kết quả hoặc đóng thay đổi v2 | Người hoặc luồng tiếp nhận phản hồi đối chiếu mã, phiên bản và mã bàn giao |
| Xác nhận nhận v2 | Khớp `BG-X4-v2`: ghi `ACKNOWLEDGED` cho v2; công việc hiện hành v2 chờ kết quả, không `CLOSED_MOCK` | Nhóm nhận xác nhận; người theo dõi giữ công việc chờ kết quả |

1. **Given** v2 do nhân viên tiếp nhận lập nhưng chưa có người rà soát độc lập chấp nhận, **When** đề nghị bàn giao v2, **Then** từ chối chuyển `HANDED_OFF`, hiển thị chờ người rà soát có quyền và ghi hành động bị chặn. Việc v1 đã được chấp nhận không bao phủ nội dung v2.
2. **Given** v2 đã bàn giao và chỉ có xác nhận nhận đúng v2, **When** người có quyền đóng đề nghị `CLOSED_MOCK`, **Then** không đóng và nêu thiếu phản hồi kết quả công việc v2. Có quyền thực hiện hành động không thay thế bằng chứng đầu vào của hành động đó.

Nếu giao diện chỉ hiện một dòng cho `YC-X4`, dòng hiện hành phải vẫn cho biết v2 đang chờ kết quả; lịch sử đóng gói v1 không được che mất thay đổi chưa xong.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trường “bảo hiểm chịu” không đủ để đánh dấu “bảo hiểm đã trả”?
2. Một nhật ký chỉ ghi “đã sửa yêu cầu” có thay được lịch sử phiên bản không? Vì sao?
3. Có quyền thấy mã chứng từ trong danh sách có đủ để xem bản cũ hoặc tải tệp không?
4. Vì sao việc dùng cấu trúc dữ liệu FHIR không tự bảo đảm quyền truy cập? Các trạng thái giả lập trong bài có phải trạng thái chuẩn FHIR không?
5. Một người đề nghị rút yêu cầu sau khi đã bàn giao. Có thể xóa yêu cầu và báo bên nhận đã ngừng xử lý ngay không?
6. Vì sao không được công bố `MOCK_RELEASED` ngay khi màn hình vừa nhận lệnh tạo bản mô phỏng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Không đủ:** “chịu” mô tả phần trách nhiệm theo phân bổ giả lập, còn “đã trả” cần sự kiện thu tương ứng đã được xác nhận. Lẫn hai điều sẽ báo sai tình trạng thu và số còn chưa trả của từng bên.
2. **Không thay được:** dòng hành động cho biết có thao tác, nhưng không chỉ ra đầy đủ nội dung trước/sau, bản nền và phiên bản đã bàn giao. Cần lịch sử phiên bản bên cạnh nhật ký hành động để tái hiện đúng gói đã xử lý.
3. **Không đủ:** quyền được kiểm tra cho từng hành động và phạm vi, gồm xem chi tiết, bản cũ và tải. Danh sách chỉ cung cấp khả năng nhìn thấy dòng; quyền hiện tại có thể khác lúc bản được tạo.
4. **FHIR không thay chính sách truy cập:** mô hình dữ liệu cần được dùng cùng kiểm soát xác thực và phân quyền phù hợp. Các vai trò và trạng thái `MOCK_RELEASED`, `HANDED_OFF`, `CLOSED_MOCK` ở đây là thiết kế học tập, không phải trạng thái do FHIR quy định. [HL7 FHIR R4 – Security](https://hl7.org/fhir/R4/security.html)
5. **Không:** sau bàn giao phải ghi đề nghị rút, liên kết đúng phiên bản và chờ phối hợp/xác nhận từ nhóm nhận giả lập. Xóa hoặc báo đã ngừng ngay sẽ làm mất dấu vết và khẳng định một điều chưa có bằng chứng.
6. **Vì nhận lệnh chưa phải tạo thành công:** cần lưu và đọc lại bản mô phỏng trước khi công bố trạng thái này. Nếu chưa rõ kết quả, phải hiển thị chờ hoặc lỗi có thể tra cứu theo mã, tránh tạo trùng khi người dùng thử lại.

</details>

## Checklist trước khi xuất bản

- [ ] Bản chứng từ và mọi đầu ra thử nghiệm đều có nhãn mẫu học tập; không có hóa đơn thực, trường thuế, thông tin liên hệ hay dữ liệu người bệnh thật.
- [ ] Phân biệt được hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả; lịch trùng bị hủy không sinh bằng chứng đã thu.
- [ ] Mỗi chứng từ truy về đúng sự kiện thu đã xác nhận, đúng bên trả, số tiền, đơn vị và phân bổ tại thời điểm thu.
- [ ] Đối chiếu tách phần từng bên chịu, đã thu, đã hoàn được xác nhận và còn chưa trả; không chuyển phần bảo hiểm chưa trả sang người bệnh.
- [ ] Thử lại sau mất phản hồi và hai đề nghị đồng thời đều trả cùng chứng từ gốc, không tạo sự kiện thu mới.
- [ ] Chỉ công bố `MOCK_RELEASED` sau khi lưu và đọc lại được bản; lỗi chưa rõ kết quả có mã tra cứu và nhóm chịu trách nhiệm.
- [ ] Sau hủy hoặc hoàn giả lập, bản gốc không bị sửa số tiền; tổng hợp hiện hành có liên kết đúng sự kiện và phiên bản nguồn.
- [ ] Mỗi thay đổi yêu cầu giữ bản nền, giá trị trước/sau, lý do, vai trò thực hiện và bản được rà soát; bản mới không dùng chấp nhận cũ.
- [ ] Bàn giao, xác nhận nhận và phản hồi kết quả cùng khớp mã yêu cầu, phiên bản và mã bàn giao; phản hồi lặp/sai phiên bản không đóng việc hiện hành.
- [ ] Các lần xem, tải, xem bản cũ và bàn giao đều kiểm tra quyền hiện tại; thử thu hồi quyền phải chặn lần truy cập kế tiếp.
- [ ] Gộp hồ sơ chỉ dựa trên quyết định có phê duyệt; giữ tham chiếu cũ, không nhân đôi khoản thu; điều chỉnh kết quả không tự làm đổi tài chính.
- [ ] Nhật ký hành động tách lịch sử nội dung; gói công việc chỉ có dữ liệu giả lập tối thiểu, không kèm nội dung kết quả hoặc quyền xem bệnh án.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng để tham khảo ranh giới dữ liệu, lịch sử và truy cập; không quy định mẫu chứng từ thu hoặc quy trình hóa đơn của một quốc gia:

- [HL7 FHIR R4 – PaymentNotice](https://hl7.org/fhir/R4/paymentnotice.html): phạm vi thông báo trạng thái thanh toán và quan hệ với các đối tượng tài chính khác. Không dùng nguồn này làm căn cứ gọi chứng từ thu nội bộ là hóa đơn.
- [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo cách liên kết hoạt động, tác nhân, nguồn và phiên bản đích khi mô tả lịch sử thay đổi.
- [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo nhật ký hành động và việc bảo vệ tính toàn vẹn lịch sử.
- [HL7 FHIR R4 – Security](https://hl7.org/fhir/R4/security.html): nhắc việc xác thực, phân quyền và kiểm tra truy cập cần thiết kế riêng; dùng cấu trúc dữ liệu không tự bảo đảm người dùng có quyền.

Tên trạng thái, khóa nghiệp vụ, vai trò và tiêu chí ở bài này là thiết kế giáo dục giả lập để người học phân tích và kiểm thử. Không xem chúng là triển khai chuẩn FHIR, quy định pháp lý, hướng dẫn kế toán hay hướng dẫn tạo hóa đơn thực.
