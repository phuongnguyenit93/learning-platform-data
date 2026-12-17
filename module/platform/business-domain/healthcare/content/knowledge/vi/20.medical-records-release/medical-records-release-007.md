# Đường dẫn tải hết hạn và xác nhận đúng người trước khi cung cấp

> **Trọng tâm bài học:** Đặc tả việc cung cấp đúng gói hồ sơ cho đúng người nhận tại đúng thời điểm, kể cả khi đường dẫn chưa hết hạn nhưng quyền hoặc phiên bản đã thay đổi. **Nguyên tắc cốt lõi:** Nhận diện chủ thể hồ sơ, xác minh người nhận và phê duyệt phạm vi là các quyết định riêng; phải kiểm tra đủ điều kiện ngay trước khi giao dữ liệu, giữ lịch sử cấp lại và không suy quyền từ việc thanh toán.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Tách ít nhất ba quyết định: xác định đúng hồ sơ, xác nhận danh tính người nhận và kiểm tra quyền nhận gói cụ thể.
- Viết quy tắc thời hạn có điểm bắt đầu, điểm kết thúc và cách xử lý ngay tại ranh giới hết hạn.
- Mô tả đầy đủ việc cấp, sử dụng, thu hồi và cấp lại đường dẫn mà không làm thay đổi lịch sử cung cấp.
- Xác định phản ứng khi phát hiện hồ sơ trùng, thay đổi người nhận, kết quả được điều chỉnh hoặc tải bị gián đoạn.
- Xây dựng tiêu chí nghiệm thu bằng dữ liệu giả lập và bằng chứng kiểm toán không chứa bí mật truy cập.

## 1. Bối cảnh và những đối tượng không được đánh đồng

Một gói hồ sơ đã được duyệt đúng nội dung vẫn có thể bị giao sai nếu người mở đường dẫn không phải người được phép nhận. Ngược lại, xác nhận đúng người nhận cũng chưa đủ nếu gói tải chứa nhầm hồ sơ, phiên bản kết quả cũ hoặc tài liệu ngoài phạm vi đã duyệt. Vì vậy, khi phân tích nghiệp vụ cung cấp hồ sơ, BA cần mô tả đồng thời **đúng chủ thể hồ sơ, đúng người nhận, đúng phạm vi và đúng thời điểm**.

Bài học tập trung vào luồng cung cấp hồ sơ điện tử qua đường dẫn có thời hạn trong vận hành cơ sở y tế. Toàn bộ mã, mốc thời gian, số tiền và chính sách bên dưới là giả lập. Các mã đường dẫn chỉ là nhãn nghiệp vụ, không phải URL hay thông tin truy cập sử dụng được. Bài không sử dụng hồ sơ thật, không hướng dẫn chẩn đoán, điều trị hoặc xác định quyền theo pháp luật. Đơn vị triển khai phải có chính sách cung cấp hồ sơ đã được người có thẩm quyền xác nhận trước khi cấu hình hệ thống.

| Đối tượng | Ý nghĩa trong luồng cung cấp | Không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Tập thông tin gắn với một chủ thể đã được định danh trong hệ thống | Có cùng họ tên là cùng người |
| Lịch hẹn | Cam kết bố trí thời gian, nơi tiếp nhận và nguồn lực | Người biết mã lịch hẹn có quyền nhận hồ sơ |
| Lượt khám | Đợt tương tác nghiệp vụ thực tế, liên kết với hồ sơ người bệnh | Một lượt khám đại diện cho mọi tài liệu trong lịch sử |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ và trạng thái thực hiện của nó | Có chỉ định là chắc chắn đã có kết quả được duyệt |
| Kết quả và phiên bản | Tài liệu đầu ra có mã, trạng thái và quan hệ phiên bản | Tệp có cùng tên luôn là cùng nội dung |
| Yêu cầu cung cấp | Yêu cầu lấy một phạm vi tài liệu vì một mục đích xác định | Người yêu cầu luôn là người nhận cuối cùng |
| Người nhận | Cá nhân hoặc tài khoản tổ chức cụ thể được duyệt nhận | Người trả tiền luôn được nhận toàn bộ hồ sơ |
| Quyền cung cấp | Quyết định cho phép theo chủ thể, người nhận, mục đích, tài liệu và thời hạn | Đã duyệt một lần thì mọi lần sau đều được phép |
| Gói cung cấp | Bản chụp tập tài liệu được duyệt, kèm danh mục phiên bản | Gói tự thêm tài liệu mới phát sinh sau khi duyệt |
| Lần cấp đường dẫn | Một phương tiện truy cập cho một người nhận và một gói | Hết hạn đường dẫn đồng nghĩa xóa hồ sơ gốc |

Một yêu cầu có thể do nhân viên tiếp nhận nhập hộ, nhưng người nhận được duyệt là người bệnh. Trong tình huống khác, người nhận là một người đại diện đã được đơn vị xác minh quyền nhận theo quy trình riêng. Hệ thống cần giữ ba vai trò riêng: **người nhập yêu cầu, chủ thể hồ sơ, người nhận**. Không dùng trường “người liên hệ” thay cho cả ba.

FHIR R4 mô tả `DocumentReference` là metadata tham chiếu một tài liệu và phân biệt thông tin nguồn gốc của tài liệu với nguồn gốc của bản tham chiếu. Đây là gợi ý để BA tách mã tài liệu, phiên bản và bản ghi cung cấp, thay vì quản lý bằng tên tệp. Mô hình trong bài là thiết kế nghiệp vụ minh họa, không phải ánh xạ FHIR bắt buộc. [HL7 FHIR R4 DocumentReference](https://hl7.org/fhir/R4/documentreference.html)

## 2. Ba cổng kiểm soát trước khi có quyền tải

### 2.1. Cổng A: Gói này có đúng chủ thể và đúng tài liệu không?

Nhân viên quản lý hồ sơ cần đối chiếu mã chủ thể đã xác định, phạm vi lượt khám, chỉ định liên quan, trạng thái tài liệu và phiên bản được phép cung cấp. Những việc sau phải đưa vào nhánh chờ xử lý thay vì đoán:

- Có hai hồ sơ nghi trùng nhưng chưa được người có thẩm quyền duyệt gộp.
- Tài liệu mang mã người bệnh khác với yêu cầu.
- Kết quả đang chờ xác nhận phiên bản hoặc có thông báo điều chỉnh chưa hoàn tất.
- Phạm vi ghi “lượt khám này” nhưng gói lại bao gồm lịch sử từ các lượt khác.

Nếu có gộp hồ sơ, lưu liên kết từ mã cũ sang mã chủ thể đã xác nhận, người phê duyệt và thời điểm quyết định. Không xóa các dấu vết nguồn gốc để làm cho gói trông như chưa từng có nhầm lẫn. Gộp hồ sơ đã được duyệt cũng không tự mở rộng quyền nhận sang mọi tài liệu vừa được liên kết.

### 2.2. Cổng B: Người đang yêu cầu tải có đúng danh tính được xác minh không?

NIST phân biệt việc xác định một danh tính trong tập người dùng, kiểm tra tính hợp lệ của bằng chứng và xác nhận người xuất hiện là chủ thể của bằng chứng đó. Bài vận dụng sự phân biệt này để tránh coi việc nhận được tin nhắn là toàn bộ quá trình xác minh. Không tự tuyên bố đạt một mức bảo đảm NIST chỉ vì đã thêm bước xác nhận. [NIST SP 800-63A-4, Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/)

Trong mô hình giả lập, người nhận dùng tài khoản đã được liên kết với danh tính theo quy trình của đơn vị, sau đó thực hiện bước xác thực bổ sung khi bắt đầu tải. BA cần hỏi rõ:

1. Ai đã xác minh liên kết giữa tài khoản và người nhận? Bằng chứng xác minh còn được chấp nhận không?
2. Kênh thông báo đã được xác nhận từ trước hay mới do người gọi cung cấp?
3. Nếu tài khoản có người sử dụng chung, hệ thống có xác định được cá nhân nhận không?
4. Khi thay đổi kênh liên hệ, quy trình nào xác minh độc lập thay vì tin ngay vào kênh mới?
5. Người không sử dụng được kênh số có tuyến hỗ trợ được phê duyệt nào?

Mã lịch hẹn, số tiền đã đóng, họ tên hoặc ngày sinh chỉ có thể là dữ kiện đối chiếu theo quy trình; không coi việc đọc đúng các dữ kiện đó là đủ để cấp quyền tải. Đặc biệt, hai hồ sơ trùng lịch hẹn có thể dùng chung số điện thoại gia đình. Một kênh liên hệ như vậy không giải quyết được câu hỏi ai là chủ thể hồ sơ.

Không thu thập thêm bản chụp giấy tờ hoặc dữ liệu nhận dạng chỉ vì “có thể cần”. BA xác định mục đích, đơn vị chịu trách nhiệm, dữ liệu tối thiểu cần lưu và thời hạn lưu theo chính sách đã duyệt. Bài thực hành chỉ lưu mã tham chiếu sự kiện xác minh, không chứa giấy tờ hoặc mã xác thực thật.

### 2.3. Cổng C: Người đó được nhận chính xác gói này vào lúc này không?

Xác thực và phân quyền là hai quyết định khác nhau. OWASP khuyến nghị đặc quyền tối thiểu, mặc định từ chối và kiểm tra quyền trên từng yêu cầu. Áp dụng ở mức nghiệp vụ: trước khi giao dữ liệu, cần kiểm tra lại người nhận, gói và hiệu lực quyết định cung cấp, không chỉ kiểm tra ở lúc gửi thông báo. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

Ví dụ: người nhận đã đăng nhập đúng tài khoản, nhưng quyền nhận thay đã hết thời hạn. Kết quả mong đợi là chưa cung cấp gói và chuyển xử lý quyền, không coi đăng nhập thành công là đủ. Tương tự, người chi trả viện phí chỉ được nhận tài liệu nằm trong phạm vi đã duyệt cho họ; trách nhiệm thanh toán không tạo ra quyền nhận mọi tài liệu.

## 3. Quy trình từ yêu cầu đến kết thúc lần cung cấp

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu cung cấp"] --> B{"Đúng chủ thể và phạm vi?"}
    B -- Chưa rõ --> H["Giữ yêu cầu để người có thẩm quyền xử lý"]
    B -- Đúng --> C["Xác minh người nhận và căn cứ quyền nhận"]
    C --> D{"Đủ điều kiện duyệt?"}
    D -- Chưa đủ --> H
    D -- Đủ --> E["Chốt gói và danh mục phiên bản"]
    E --> F["Cấp đường dẫn có thời hạn và gửi thông báo tối thiểu"]
    F --> G["Người nhận mở trang nhận hồ sơ"]
    G --> I["Xác thực bổ sung theo chính sách"]
    I --> J{"Đúng người, còn quyền, còn hạn, đúng phiên bản?"}
    J -- Không --> K["Từ chối giao dữ liệu và ghi lý do nội bộ"]
    J -- Có --> L["Ghi nhận bắt đầu một lần tải"]
    L --> M{"Kết quả truyền?"}
    M -- Hoàn tất --> N["Ghi nhận giao dữ liệu hoàn tất"]
    M -- Gián đoạn --> O["Ghi nhận không chắc đã nhận đủ"]
    O --> P["Xem xét cấp lại bằng lần cấp mới"]
    F -. Thu hồi hoặc tài liệu thay đổi .-> K
```

Việc gửi được thông báo, mở được trang, bắt đầu truyền, truyền hoàn tất và người nhận xác nhận đã nhận đủ là các sự kiện khác nhau. Không dùng một trạng thái “đã gửi” để đại diện cho tất cả. Một hệ thống chỉ quan sát được việc máy chủ đã hoàn tất truyền dữ liệu không được báo chắc rằng người nhận đã mở, đọc hoặc hiểu tài liệu.

Ở bước gửi thông báo, không đính kèm toàn bộ gói để “dự phòng” nếu luồng tải gặp lỗi. Cách đó tạo thêm một bản sao nằm ngoài cơ chế hết hạn và thu hồi vừa thiết kế.

## 4. Chính sách đường dẫn giả lập cần đặc tả đến mức kiểm chứng được

Các quy tắc `REL` dưới đây là **quyết định thiết kế cho bài thực hành**, không phải thời hạn do tiêu chuẩn, pháp luật hoặc mọi cơ sở y tế yêu cầu. Khi triển khai, BA cần đưa từng giá trị ra xác nhận với chủ quy trình và đội phụ trách an toàn thông tin.

### 4.1. Thời hạn và ranh giới hiệu lực

| Mã | Quy tắc của tình huống giả lập | Hệ quả cần nghiệm thu |
|---|---|---|
| REL-01 | Một lần cấp chỉ gắn một người nhận, một gói bất biến và một phạm vi đã duyệt | Không dùng chung lần cấp cho hai người nhận |
| REL-02 | Đường dẫn hết hạn sau 30 phút kể từ `issuedAt` | Gửi chậm không được tự tính lại 30 phút từ lúc đọc tin |
| REL-03 | Hiệu lực thực tế kết thúc ở thời điểm sớm nhất giữa hạn đường dẫn và hạn quyền nhận | Đường dẫn còn hạn không kéo dài quyền đã hết |
| REL-04 | Chỉ bắt đầu tải khi `issuedAt <= thời điểm máy chủ < effectiveExpiresAt` | Tại đúng thời điểm hết hạn phải từ chối bắt đầu tải |
| REL-05 | Bước xác thực bổ sung phải diễn ra chưa đủ 5 phút trước lúc bắt đầu tải và gắn cùng người nhận, cùng lần cấp | Đúng 5 phút phải xác thực lại nếu các điều kiện khác còn hợp lệ |
| REL-06 | Một lần cấp cho phép một lần bắt đầu truyền gói | Không tính việc mở trang thông báo là đã sử dụng |
| REL-07 | Hết hạn, thu hồi hoặc đã sử dụng không được quay lại khả dụng | Muốn tải lại phải tạo lần cấp mới sau khi kiểm tra điều kiện |
| REL-08 | Có sự kiện điều chỉnh tài liệu thuộc gói thì dừng cấp mới và thu hồi lần cấp chưa sử dụng của gói cũ | Chỉ tạo gói thay thế sau khi nguồn có thẩm quyền xác nhận phiên bản |

Ví dụ về REL-03: cấp lúc 09:00, hạn đường dẫn 09:30, quyền nhận kết thúc lúc 09:20. Mốc từ chối bắt đầu tải là 09:20. Bộ đếm trên giao diện chỉ hỗ trợ người dùng; quyết định dựa trên thời gian máy chủ đã thống nhất. Nhật ký lưu mốc thời gian có độ chính xác phù hợp và múi giờ rõ ràng. Các mốc trong bài đều dùng giờ Việt Nam, UTC+07:00, ngày 15/10/2026 giả lập.

Đừng chỉ viết “đường dẫn có hiệu lực trong thời gian ngắn”. Quy tắc đó không trả lời được sự khác biệt giữa 09:29:59 và 09:30:00. Cũng không để mỗi màn hình tự tính thời hạn bằng đồng hồ thiết bị của người nhận.

OWASP nêu các thuộc tính như hết hạn, dùng một lần và gắn với người dùng trong ngữ cảnh khôi phục mật khẩu. Bài chỉ tham khảo các thuộc tính vòng đời này để đề xuất thiết kế cung cấp hồ sơ; không xem quy trình khôi phục mật khẩu là tiêu chuẩn cung cấp hồ sơ y tế. Các giá trị 30 phút và 5 phút phía trên là giả định riêng. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

### 4.2. Ý nghĩa của “một lần tải” và tải gián đoạn

Trong bài này, “một lần” là **một lần máy chủ chấp nhận bắt đầu truyền cả gói**, không phải một lần nhấp chuột và không phải một lần bấm mở trang. Lần cấp được chuyển sang đã sử dụng tại quyết định chấp nhận đó. Hai yêu cầu đồng thời đối với cùng lần cấp chỉ được có một quyết định bắt đầu thành công.

Quy trình thực hành không hỗ trợ tiếp tục tải sau gián đoạn bằng cùng lần cấp. Nếu truyền lỗi:

1. Ghi kết quả gián đoạn hoặc chưa xác định, không gán là người nhận đã nhận đủ.
2. Không tự đưa lần cấp đã sử dụng về khả dụng, kể cả người nhận báo chưa thấy tệp.
3. Nhân viên xem xét yêu cầu cấp lại, kiểm tra lại quyền nhận và trạng thái phiên bản.
4. Tạo lần cấp mới, liên kết lý do với lần trước và cho người nhận thực hiện lại bước xác thực cần thiết.

Đây là một lựa chọn nghiệp vụ có đánh đổi: kiểm soát lịch sử rõ hơn nhưng có thể làm tăng hỗ trợ khi mạng yếu. Nếu sản phẩm cần tải theo phần hoặc tiếp tục tải, BA phải định nghĩa riêng phiên tải, giới hạn thời gian, cách ghi nhận các phần đã truyền và cơ chế thu hồi. Không áp dụng máy móc tiêu chí “mỗi yêu cầu là một lần tải” cho một sản phẩm có mô hình khác.

Trong mô hình giả lập, hết hạn theo đồng hồ ngăn **bắt đầu mới**; một phiên đã được chấp nhận trước hạn được phép hoàn tất trừ khi có lệnh thu hồi. Khi có lệnh thu hồi trong lúc đang truyền, hệ thống dừng truyền tiếp trong khả năng kỹ thuật và ghi lượng dữ liệu có thể đã giao. Không hứa thu hồi được phần đã tải, phần đã lưu hoặc bản sao đã tạo tại thiết bị nhận.

### 4.3. Cấp lại không phải gia hạn ngầm

Cấp lại là một sự kiện nghiệp vụ mới. Hồ sơ cấp lại cần có: lần cấp trước, lý do, người yêu cầu, người xét duyệt, kết quả kiểm tra lại và thời hạn mới. Đường dẫn cũ giữ nguyên trạng thái đã hết hạn, thu hồi hoặc đã sử dụng; không chỉnh lại ngày để tái sử dụng.

Nếu quyền nhận đã hết hạn, cấp lại đường dẫn là chưa đủ. Yêu cầu phải quay lại bước xử lý quyền. Nếu chỉ thay đổi người nhận hoặc kênh liên hệ, cũng không sửa trực tiếp lần cấp đang có để trỏ sang người khác. Cần dừng lần cấp cũ, xác minh theo quy trình và lập quyết định cung cấp phù hợp.

## 5. Dữ liệu tối thiểu và quyền thao tác

### 5.1. Bản ghi cần giữ

| Nhóm dữ liệu | Nội dung nghiệp vụ tối thiểu | Chú ý |
|---|---|---|
| Yêu cầu | Mã yêu cầu, chủ thể, mục đích, phạm vi và người nhập | Phân biệt người nhập với người nhận |
| Người nhận | Mã danh tính hoặc tài khoản, loại quan hệ nhận, tham chiếu xác minh | Không lưu mã xác thực trong biên bản hỗ trợ |
| Quyết định cung cấp | Người duyệt, phạm vi, thời hạn, trạng thái, phiên bản chính sách | Có thể thay đổi hiệu lực trước lúc tải |
| Gói | Mã gói, danh mục tài liệu, mã phiên bản, thời điểm chốt, liên kết gói thay thế | Không cập nhật nội dung âm thầm dưới cùng mã gói |
| Lần cấp | Mã lần cấp, người nhận, gói, mốc cấp và hết hạn, trạng thái, lý do thu hồi | Mã nghiệp vụ trong nhật ký không phải bí mật truy cập |
| Sự kiện xác thực | Người nhận, lần cấp, thời điểm, phương thức theo chính sách, kết quả | Lưu tham chiếu; không lưu bí mật hoặc bản sao dữ liệu không cần thiết |
| Kết quả giao | Thời điểm chấp nhận, hoàn tất hoặc gián đoạn; phạm vi có thể đã giao | Không suy từ đó rằng tài liệu đã được đọc |
| Lịch sử cấp lại | Lần trước, lần mới, lý do và người phê duyệt | Không ghi đè lịch sử lần trước |

Tài liệu và danh mục phải nhất quán: nếu danh mục là `DOC-SIM-11/v2` thì dữ liệu được giao cũng phải là v2 đó. Nếu gói không còn bảo đảm đúng phiên bản đã chốt, hệ thống tạm dừng, không tự lấy “bản mới nhất” rồi tiếp tục với quyết định cũ.

### 5.2. Phân công trách nhiệm mẫu

| Vai trò | Được làm trong tình huống giả lập | Giới hạn |
|---|---|---|
| Tiếp nhận | Nhập yêu cầu, thông báo tình trạng, hướng dẫn tuyến hỗ trợ | Không tự mở rộng phạm vi hoặc bỏ qua bước xác minh |
| Quản lý hồ sơ | Kiểm tra chủ thể, chốt danh mục, xử lý cấp lại theo quyền được giao | Không sửa nội dung kết quả nguồn |
| Người duyệt cung cấp | Duyệt người nhận, phạm vi và thời hạn | Không tự coi người chi trả là có quyền nhận toàn bộ |
| Bộ phận nguồn tài liệu | Xác nhận trạng thái và phiên bản được phát hành | Không tự đổi người nhận trong quyết định cung cấp |
| Thu ngân/đối soát | Xử lý thu, hoàn và phần các bên chịu | Không cấp quyền đọc hồ sơ chỉ vì có giao dịch tiền |
| Hỗ trợ kỹ thuật | Theo dõi trạng thái giao, sự cố và mã tham chiếu | Không yêu cầu người nhận gửi bí mật truy cập vào phiếu hỗ trợ |
| Kiểm tra nội bộ | Xem nhật ký theo phạm vi được giao | Không mặc nhiên tải toàn bộ nội dung gói |

Tổ chức có thể kiêm nhiệm vai trò theo quy mô nhưng vẫn phải giữ được người chịu trách nhiệm của từng quyết định. Khi chưa chứng minh được đủ điều kiện, tuyến xử lý là tạm dừng và chuyển người có thẩm quyền, không cấp đường dẫn dài hạn để giảm việc hỗ trợ.

## 6. Sản phẩm mẫu: đúng người nhưng gói đã thay phiên bản

### 6.1. Dữ kiện giả lập

Cơ sở `CS-SIM-01` nhận yêu cầu `REQ-SIM-007` từ người bệnh mô phỏng `NB-SIM-031`. Người nhận được duyệt là tài khoản cá nhân `REC-SIM-A`; không có người nhận thay. Yêu cầu chỉ gồm tài liệu kết quả đã được phép phát hành trong lượt `LK-SIM-052`, không gồm chứng từ viện phí.

Bối cảnh vận hành liên quan:

- Hai lịch hẹn `LH-SIM-01` và `LH-SIM-02` bị đặt trùng cho cùng nhu cầu. Nhân viên giữ một lịch sau đối chiếu. Việc xử lý lịch không phải bằng chứng xác minh người nhận hồ sơ.
- Có nghi trùng giữa `HS-SIM-031A` và `HS-SIM-031B`. Yêu cầu cung cấp bị giữ lúc 08:40. Đến 08:50, người có thẩm quyền mới xác nhận gộp về chủ thể `NB-SIM-031`, giữ liên kết mã cũ và lịch sử duyệt. Nhân viên sau đó kiểm tra lại phạm vi, không tự đưa toàn bộ tài liệu từ hai hồ sơ vào gói.
- Tổng phí dịch vụ dự kiến là 1.000.000 đồng. Một dịch vụ 200.000 đồng bị hủy sau thu; khoản này ban đầu do người bệnh chịu và chưa thực hiện. Sau điều chỉnh, phí thuần còn 800.000 đồng: người bệnh chịu 300.000 đồng, bên bảo hiểm giả lập chịu 500.000 đồng.
- Đã thu người bệnh 500.000 đồng, hoàn 200.000 đồng, còn ròng 300.000 đồng. Bên bảo hiểm đã trả 200.000 đồng và còn phải đối soát 300.000 đồng. Tổng tiền ròng đã nhận là 500.000 đồng; cộng 300.000 đồng còn phải thu bằng phí thuần 800.000 đồng.
- Các số tiền chỉ phục vụ đối chiếu vận hành. Quy trình giả lập không dùng trạng thái còn phải thu để tự cấp hay tự chặn quyền nhận; mọi điều kiện cung cấp phải nằm trong chính sách đã duyệt. Thu ngân không vì phụ trách phần tiền mà có quyền nhận gói kết quả.

Danh mục ban đầu của gói `PKG-SIM-01` gồm hai tài liệu mô phỏng: `DOC-SIM-11/v1` và `DOC-SIM-12/v1`. Bài không đưa ra nội dung chuyên môn của kết quả.

### 6.2. Diễn tiến và kết quả mong đợi

| Thời điểm | Sự kiện | Quyết định nghiệp vụ và dấu vết |
|---|---|---|
| 08:55 | Duyệt yêu cầu sau kiểm tra chủ thể và người nhận | Quyền `GRANT-SIM-01` kết thúc lúc 10:00; phạm vi đúng hai tài liệu |
| 09:00 | Cấp `LINK-SIM-01` cho `PKG-SIM-01` | Hạn đường dẫn 09:30; chưa có lần bắt đầu tải |
| 09:05 | Thông báo được gửi thành công | Chỉ ghi gửi thành công, chưa ghi đã nhận hồ sơ |
| 09:08 | Nguồn xác nhận `DOC-SIM-11/v1` được thay bởi v2 | Giữ quan hệ v2 thay thế v1; thu hồi `LINK-SIM-01`, dừng gói cũ cho các lần cấp mới |
| 09:09 | Người nhận mở thông báo cũ | Không giao tài liệu cũ; chuyển tới thông báo tối thiểu về việc cần kiểm tra lại |
| 09:10 | Quản lý hồ sơ và người duyệt hoàn tất kiểm tra lại | Lập `PKG-SIM-02` gồm `DOC-SIM-11/v2` và `DOC-SIM-12/v1`; ghi gói thay thế |
| 09:12 | Cấp `LINK-SIM-02` | Hạn 09:42 vì sớm hơn hạn quyền 10:00; liên kết lý do cấp lại với lần trước |
| 09:15 | `REC-SIM-A` hoàn thành xác thực bổ sung | Ghi tham chiếu sự kiện xác thực cho đúng lần cấp |
| 09:16 | Người nhận yêu cầu tải | Kiểm tra lại đầy đủ điều kiện; chấp nhận một lần bắt đầu truyền |
| 09:17 | Máy chủ hoàn tất truyền | Ghi truyền hoàn tất; không tự ghi đã đọc tài liệu |
| 09:18 | Có yêu cầu tải lại cùng lần cấp | Không tạo lần bắt đầu thứ hai; nếu cần thì xử lý yêu cầu cấp lại |

Điểm quan trọng của ca này là `LINK-SIM-01` bị từ chối dù chưa tới 09:30 và người nhận vẫn đúng. Lý do là trạng thái gói và phiên bản đã thay đổi. Với lần cấp mới, `DOC-SIM-12/v1` vẫn được giữ nguyên vì không bị điều chỉnh; không tăng phiên bản tất cả tài liệu chỉ để làm cho chúng trông đồng bộ.

Lịch sử phải trả lời được: phiên bản nào đã có khả năng được giao, phiên bản nào thực tế được chấp nhận bắt đầu truyền, ai duyệt gói thay thế và vì sao. Nếu v1 đã được tải trước khi điều chỉnh, chỉ thu hồi đường dẫn không giải quyết được bản đã nằm ngoài hệ thống. Khi đó cần luồng thông báo thay thế theo quy trình riêng, đồng thời giữ cả lịch sử lần giao cũ và lần giao mới.

### 6.3. Những quyết định thiết kế BA phải chốt

1. Sự kiện từ hệ thống nguồn nào đủ thẩm quyền làm dừng gói cũ? Ai chịu trách nhiệm xác nhận gói mới?
2. Nếu nhận tín hiệu có điều chỉnh nhưng chưa có phiên bản thay thế, yêu cầu ở trạng thái chờ nào?
3. Danh mục gói có được kiểm tra lại ngay trước lúc bắt đầu truyền không?
4. Cách chứng minh quyết định thu hồi đã có hiệu lực tại điểm giao dữ liệu là gì?
5. Khi không truy cập được trạng thái quyền hoặc phiên bản, kết quả là tạm dừng và hướng dẫn hỗ trợ nào?

Các câu hỏi trên không yêu cầu BA quyết định nội dung kết quả đúng hay sai về chuyên môn. BA xác định luồng trạng thái, nguồn có thẩm quyền, trách nhiệm và bằng chứng bàn giao.

### 6.4. Sản phẩm bàn giao và lý do thiết kế

Bảng chốt sau đây là phần đầu ra của ca mẫu tại 09:18. Kết hợp với REL-01–REL-08 và AC-01–AC-14, nó cho biết gói nào được giao, lần nào không còn dùng được và dấu vết nào phải bảo toàn; không chứa đường dẫn truy cập thực tế.

| Bản ghi giả lập | Phạm vi và liên kết | Trạng thái chốt tại 09:18 | Bằng chứng nghiệp vụ cần giữ |
|---|---|---|---|
| Yêu cầu `REQ-SIM-007` | Chủ thể `NB-SIM-031`, lượt `LK-SIM-052`, người nhận `REC-SIM-A` | Phạm vi đã duyệt không đổi | Phê duyệt gộp lúc 08:50, duyệt cung cấp lúc 08:55 và duyệt gói thay thế lúc 09:10 |
| `PKG-SIM-01` / `LINK-SIM-01` | `DOC-SIM-11/v1` và `DOC-SIM-12/v1` | Gói ngừng cấp mới; lần cấp bị thu hồi 09:08, chưa bắt đầu truyền | Lý do thay phiên bản và liên kết sang gói thay thế; không ghi thành đã giao v1 |
| `PKG-SIM-02` / `LINK-SIM-02` | `DOC-SIM-11/v2` và `DOC-SIM-12/v1`; thay gói trước | Lần cấp đã sử dụng; truyền hoàn tất 09:17 | Hạn 09:42; tham chiếu xác thực 09:15, chấp nhận 09:16; từ chối bắt đầu lần hai 09:18 |
| Đối soát độc lập của yêu cầu | Phí thuần 800.000 đồng; người bệnh chịu 300.000 đồng, bảo hiểm giả lập chịu 500.000 đồng | Ròng đã nhận 500.000 đồng; còn phải đối soát 300.000 đồng | Khoản hoàn 200.000 đồng; không sinh quyền nhận hồ sơ từ giao dịch |

Bốn điểm phân tích thiết kế giải thích bộ đầu ra:

1. **Giữ nguyên phạm vi sau gộp:** phê duyệt gộp xác nhận chủ thể, không phê duyệt thêm tài liệu. Cách tách này tránh đưa lịch sử ngoài lượt đã duyệt vào gói.
2. **Gói bất biến và thay thế có liên kết:** giữ hai danh mục cùng quan hệ thay thế thay vì đổi tệp dưới gói cũ. Nhờ vậy có thể chứng minh v1 chưa được giao trong ca này, còn v2 đã được chấp nhận bắt đầu truyền.
3. **Kiểm tra lại trước bàn giao:** lần cấp cũ bị thu hồi lúc 09:08 dù hạn danh nghĩa là 09:30. Điều kiện thời gian không được lấn át quyết định phiên bản hay quyền nhận hiện tại.
4. **Tách bằng chứng giao và tài chính:** sự kiện truyền hoàn tất không chứng minh đã đọc, còn số tiền phải thu không xác định người nhận. Mỗi kết luận cần đúng nguồn bằng chứng và đúng vai trò có thẩm quyền.

Nhánh ngoại lệ độc lập: thay cho sự kiện xác nhận v2 lúc 09:08, nguồn mới thông báo đang điều chỉnh. Nếu đến 09:10 nguồn chưa xác nhận được v2, yêu cầu ở trạng thái chờ xác nhận phiên bản, `LINK-SIM-01` vẫn bị thu hồi và chưa tạo lần cấp mới. Quản lý hồ sơ theo dõi người xử lý và lý do chờ; không dùng lại v1 hoặc tự lấy một bản chưa được chốt để đáp ứng thời gian xử lý.

## 7. Ngoại lệ cần có kết quả rõ ràng

| Ngoại lệ giả lập | Kết quả mong đợi | Không làm |
|---|---|---|
| Người nhận báo đường dẫn hết hạn | Kiểm tra lại quyền và phiên bản, lập lần cấp mới nếu đủ điều kiện | Sửa hạn của lần cũ hoặc gửi tệp qua kênh ngoài quy trình |
| Người thân có đường dẫn nhưng không phải người nhận được duyệt | Chưa giao gói; chuyển xử lý yêu cầu thay đổi người nhận | Coi việc cầm điện thoại người bệnh là đủ quyền nhận |
| Kênh liên hệ mới do người gọi cung cấp | Xác minh thay đổi qua quy trình độc lập trước khi gửi lại | Đồng thời đổi kênh và bỏ qua xác minh để xử lý nhanh |
| Người nhận không hoàn tất được bước xác thực số | Hỗ trợ theo tuyến đã được duyệt, giữ nguyên yêu cầu chứng minh danh tính và quyền | Mặc định từ chối mọi hỗ trợ hoặc tự bỏ bước kiểm soát |
| Thông báo bị trả lại | Ghi thất bại gửi; lần cấp vẫn tuân theo hạn ban đầu | Kéo dài hạn vô thời hạn do người nhận chưa đọc |
| Chưa xác nhận xong hồ sơ trùng | Giữ yêu cầu chờ người có thẩm quyền xử lý chủ thể | Chọn hồ sơ có tên giống nhất để xuất |
| Kết quả đã được điều chỉnh | Dừng cấp từ gói cũ, thu hồi lần chưa sử dụng, chốt lại gói | Thay tệp dưới đường dẫn cũ mà không ghi gói và phiên bản |
| Hủy dịch vụ sau thu tiền | Cập nhật trạng thái dịch vụ và đối chiếu hoàn tiền ở phân hệ thích hợp | Tạo tài liệu kết quả giả để làm đủ gói |
| Không xác định được dữ liệu đã truyền đủ chưa | Ghi trạng thái chưa xác định/gián đoạn, xử lý cấp lại có kiểm soát | Coi thiếu tín hiệu hoàn tất là chắc chắn chưa giao dữ liệu |
| Hệ thống kiểm tra quyền tạm thời không đáp ứng | Tạm dừng giao, ghi mã sự cố và hướng dẫn hỗ trợ | Mặc định cho tải vì trước đây đã duyệt |

Trang trước xác minh chỉ đưa thông tin tối thiểu. Thông báo ra ngoài không nên xác nhận sự tồn tại hay chi tiết hồ sơ cho một người chưa được xác minh. Nhật ký nội bộ vẫn cần lý do cụ thể để nhân viên xử lý. Hai mục tiêu này không mâu thuẫn: giao diện tối thiểu, dấu vết nội bộ đủ phân biệt nguyên nhân.

## 8. Tiêu chí nghiệm thu bằng tình huống giả lập

Chỉ kiểm tra trong môi trường học tập bằng các đối tượng mô phỏng. Bảng dưới mô tả quy tắc và đầu ra mong đợi, không hướng dẫn truy cập dữ liệu thật hoặc tái hiện hành vi vượt quyền.

| Mã | Điều kiện đầu vào | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Đúng người, đúng gói, quyền còn hạn, lần cấp khả dụng; xác thực bổ sung còn mới | Một lần bắt đầu truyền được chấp nhận và có dấu vết quyết định |
| AC-02 | Lần cấp lúc 09:00; quyền kết thúc sau 09:30; yêu cầu bắt đầu đúng 09:30:00 | Không bắt đầu truyền; ghi hết hạn |
| AC-03 | Hạn đường dẫn 09:30 nhưng quyền nhận hết lúc 09:20 | Yêu cầu bắt đầu đúng 09:20 bị từ chối |
| AC-04 | Người mở đã xác thực nhưng khác người nhận được duyệt | Không giao nội dung hoặc danh mục chi tiết của gói |
| AC-05 | Đường dẫn còn hạn nhưng quyền vừa bị thu hồi trước quyết định bắt đầu | Không bắt đầu truyền; ghi quyết định theo trạng thái quyền hiện tại |
| AC-06 | Gói chứa phiên bản đã có thông báo thay thế được xác nhận | Không giao gói cũ; đưa vào luồng kiểm tra và chốt lại |
| AC-07 | Xác thực bổ sung lúc 09:15, yêu cầu bắt đầu đúng 09:20 | Yêu cầu xác thực lại nếu lần cấp và quyền vẫn còn hiệu lực |
| AC-08 | Hai yêu cầu hợp lệ đến đồng thời cho cùng lần cấp | Tối đa một lần bắt đầu được chấp nhận |
| AC-09 | Trang nhận được mở nhưng chưa thực hiện xác thực hoặc yêu cầu tải | Không giao tài liệu và không đánh dấu đã sử dụng lần cấp |
| AC-10 | Truyền gián đoạn sau khi đã chấp nhận bắt đầu | Lần cấp không tự phục hồi; ghi gián đoạn và liên kết yêu cầu cấp lại nếu có |
| AC-11 | Cấp lại sau hết hạn khi quyền vẫn được xác nhận hợp lệ | Có mã lần cấp mới; lần cũ vẫn hết hạn; gói và người nhận được kiểm tra lại |
| AC-12 | Hồ sơ trùng chưa được phê duyệt gộp | Không chốt gói theo suy đoán; ghi trạng thái chờ và người xử lý |
| AC-13 | Thu ngân đối soát khoản hoàn 200.000 đồng | Chỉ thao tác trong phạm vi tài chính; không phát sinh quyền tải gói kết quả |
| AC-14 | Có sự kiện hoàn tất truyền nhưng không có xác nhận từ người nhận | Báo truyền hoàn tất, không báo đã đọc hoặc xác nhận nhận đủ |

Tại các ranh giới đồng thời, cần quy ước thứ tự có hiệu lực ở điểm quyết định giao dữ liệu. Nếu lệnh thu hồi đã được ghi nhận hiệu lực trước quyết định bắt đầu, phải từ chối. Nếu đã bắt đầu trước lệnh thu hồi, xử lý như phiên đang truyền, ghi rõ phần có thể đã giao. Không chỉ dùng thứ tự dòng hiển thị trên màn hình để kết luận.

## 9. Dấu vết, thông báo và chỉ số vận hành

### 9.1. Nhật ký phải trả lời được câu hỏi gì?

- Ai yêu cầu, ai duyệt và ai được phép nhận?
- Chủ thể hồ sơ nào, gói nào, danh mục và phiên bản nào?
- Quyền và lần cấp còn hiệu lực theo chính sách nào tại thời điểm quyết định?
- Đã gửi thông báo, đã xác thực, đã bắt đầu, hoàn tất hay gián đoạn?
- Lần cấp nào bị thu hồi, lý do gì, gói hoặc lần cấp nào thay thế?
- Ai thực hiện ngoại lệ, ai duyệt cấp lại và có thay đổi phạm vi hay không?

Không ghi URL truy cập đầy đủ, bí mật truy cập, mã xác thực, nội dung kết quả hoặc bản sao hồ sơ vào nhật ký hỗ trợ. Sử dụng mã tham chiếu nghiệp vụ và phân quyền xem nhật ký. Đội kỹ thuật cần kiểm chứng cả điểm giao dữ liệu, nơi lưu gói và các bản sao trung gian đều tuân theo quyết định cung cấp; chỉ làm hết hạn trang thông báo là chưa đủ.

### 9.2. Mẫu lời thông báo tối thiểu

Các câu sau là mẫu trong kịch bản học tập, không phải thông báo đã gửi:

- **Sẵn sàng nhận:** “Yêu cầu của bạn đã có cập nhật. Vui lòng vào kênh nhận hồ sơ đã đăng ký và hoàn tất bước xác nhận. Lần truy cập này có thời hạn.”
- **Không tiếp tục được:** “Hiện chưa thể cung cấp dữ liệu qua lần truy cập này. Vui lòng kiểm tra trạng thái tại kênh chính thức hoặc liên hệ bộ phận hỗ trợ.”
- **Sau xác minh hợp lệ:** “Lần truy cập trước đã hết hạn. Bạn có thể yêu cầu cấp lại để được kiểm tra điều kiện hiện tại.”

Trước xác minh, không đưa họ tên, loại kết quả hay lý do điều chỉnh chi tiết vào thông báo chỉ vì muốn hỗ trợ nhanh. Sau xác minh và kiểm tra quyền, giao diện có thể giải thích nguyên nhân phù hợp để người nhận biết bước tiếp theo.

### 9.3. Theo dõi chất lượng mà không tạo động cơ bỏ kiểm soát

Có thể theo dõi tỷ lệ lần cấp hết hạn trước khi bắt đầu, tỷ lệ tải gián đoạn, thời gian xử lý cấp lại và tỷ lệ yêu cầu chờ do chưa xác định chủ thể. Định nghĩa mẫu số rõ: “lần cấp” khác “yêu cầu cung cấp”, vì một yêu cầu có thể có nhiều lần cấp lại.

Ví dụ độc lập: trong 100 lần cấp giả lập, có 12 lần hết hạn trước lúc bắt đầu, tỷ lệ là 12%. Con số đó không tự chứng minh thời hạn 30 phút là sai. Cần xem độ trễ gửi, khả năng tiếp cận kênh và thời gian hỗ trợ trước khi đề xuất thay đổi. Không lấy mục tiêu giảm hết hạn làm lý do bỏ xác minh hoặc dùng đường dẫn không có thời hạn.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao làm hỏng luồng cung cấp | Cách sửa ở mức nghiệp vụ |
|---|---|---|
| “Biết đường dẫn là được tải” | Không ràng buộc đúng người nhận | Gắn lần cấp với người nhận đã duyệt và kiểm tra trước giao |
| Chỉ kiểm tra quyền lúc tạo gói | Quyền có thể thay đổi trước khi tải | Thêm điểm quyết định ở lúc bắt đầu giao dữ liệu |
| Dùng mã lịch hẹn làm bằng chứng duy nhất | Lịch có thể do người khác đặt hoặc bị đặt trùng | Tách dữ kiện lịch hẹn khỏi xác minh danh tính |
| Gắn người trả tiền thành người nhận hồ sơ | Trộn trách nhiệm tài chính với quyền nhận | Duyệt hai phạm vi độc lập và lưu căn cứ tương ứng |
| Đổi tệp phía sau cùng một mã gói | Mất khả năng biết người nhận đã lấy phiên bản nào | Gói bất biến, gói thay thế có mã và quan hệ rõ |
| Gửi lại rồi tăng hạn trên lần cấp cũ | Lịch sử không còn phản ánh quyết định ban đầu | Tạo lần cấp mới; giữ nguyên lịch sử lần cũ |
| Ghi “đã nhận” khi gửi thông báo | Che khuất lỗi giao hoặc người mở chưa xác minh | Tách trạng thái gửi, xác thực, truyền và xác nhận |
| Coi thu hồi là xóa được bản đã tải | Tạo bảo đảm sai về phạm vi kiểm soát | Ghi rõ không xóa được bản ngoài hệ thống; lập luồng thông báo thay thế, giữ lịch sử giao cũ và mới |
| Không có tuyến hỗ trợ ngoài kênh số | Người nhận hợp lệ có thể không hoàn thành được luồng | Chỉ rõ đầu mối hỗ trợ, bước xác minh theo chính sách và người duyệt ngoại lệ; không tự bỏ kiểm soát |

## Bài thực hành

Không cộng dồn các ca dưới đây với ca mẫu. Mỗi ca dùng dữ liệu mô phỏng và chỉ yêu cầu thiết kế nghiệp vụ.

### Bài 1: Phân biệt đúng người với đủ quyền

Yêu cầu `REQ-SIM-Q` chỉ duyệt người bệnh mô phỏng `REC-SIM-Q` nhận một tài liệu `DOC-SIM-Q/v1` trong `PKG-SIM-Q`. Nhân viên `NV-SIM-T` nhập hộ; `PAY-SIM-Q` thanh toán nhưng không được duyệt nhận. Hai tài khoản `REC-SIM-Q` và `PAY-SIM-Q` đều đã được xác minh danh tính theo chính sách học tập. Giả định gói đúng chủ thể, đúng phiên bản, quyền của `REC-SIM-Q` còn hiệu lực và bước xác thực bổ sung đã đạt. Lần cấp của gói còn hạn, khả dụng, chưa sử dụng và gắn với `REC-SIM-Q`.

Lập bảng ba vai trò người nhập, người nhận được duyệt và người chi trả; với hai nhánh độc lập người đang nhận là `REC-SIM-Q` hoặc `PAY-SIM-Q`, ghi kết quả cho phép/chưa cho phép cùng lý do. Nêu hai nhóm bằng chứng cần đối chiếu trước giao và một thông tin không được ghi vào phiếu hỗ trợ. Chỉ mô tả quyết định nghiệp vụ, không tạo phương tiện truy cập.

### Bài 2: Ranh giới thời gian

`LINK-SIM-A` được cấp lúc 14:00, hạn theo chính sách là 30 phút. Quyền nhận kết thúc lúc 14:18. Bước xác thực bổ sung hoàn tất lúc 14:12.

1. Xác định thời điểm kết thúc hiệu lực thực tế.
2. Quyết định kết quả cho yêu cầu bắt đầu lúc 14:16, 14:17 và 14:18. Giả định lần cấp chưa được sử dụng ở mỗi nhánh độc lập.
3. Phân biệt nguyên nhân cần xác thực lại với nguyên nhân không còn quyền nhận.
4. Đề xuất những mốc và mã lý do cần lưu, không ghi dữ liệu nhận dạng thật.

### Bài 3: Đổi người nhận và cấp lại

Một lần cấp chưa sử dụng còn hạn. Người gọi báo muốn chuyển sang tài khoản của người thân và cung cấp kênh liên hệ mới. Yêu cầu cung cấp ban đầu chỉ duyệt người bệnh nhận.

Viết nhánh xử lý gồm: trạng thái tạm thời, ai cần xác minh, ai duyệt người nhận mới, cách xử lý lần cấp cũ và điều kiện để có lần cấp mới. Chỉ ra vì sao không thể xử lý bằng việc đổi địa chỉ trong cùng lần cấp.

### Bài 4: Gói thay thế sau khi đã giao

Gói `PKG-SIM-C1` đã truyền hoàn tất. Sau đó một tài liệu trong gói được nguồn xác nhận có phiên bản thay thế; tài liệu còn lại không đổi. Hãy thiết kế quan hệ giữa hai gói, lịch sử phiên bản, giới hạn của thu hồi và các sự kiện cần có trước lần giao mới. Không phân tích nội dung chuyên môn của kết quả.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Người nhập là `NV-SIM-T`, người nhận được duyệt là `REC-SIM-Q`, người chi trả là `PAY-SIM-Q`. Nhánh `REC-SIM-Q` đủ điều kiện theo giả định đề; nhánh `PAY-SIM-Q` chưa được giao vì xác minh danh tính và đã trả tiền không tạo quyền nhận. Hai nhóm bằng chứng là liên kết danh tính với tài khoản đang nhận và quyết định cung cấp còn hiệu lực cho đúng người, gói, phạm vi; cả hai cần đối chiếu vì chúng trả lời hai câu hỏi khác nhau. Phiếu hỗ trợ không chứa mã xác thực hoặc bí mật truy cập, chỉ giữ mã tham chiếu sự kiện.

**Bài 2.** Hiệu lực thực tế kết thúc lúc 14:18, là mốc sớm hơn giữa 14:30 và 14:18. Mỗi nhánh độc lập cho kết quả:

| Lúc yêu cầu bắt đầu | Điều kiện quyết định | Kết quả |
|---|---|---|
| 14:16 | Xác thực đã qua 4 phút; quyền và lần cấp còn hiệu lực | Chấp nhận bắt đầu nếu các điều kiện khác vẫn đúng |
| 14:17 | Xác thực đã đúng 5 phút, chưa hết quyền | Chưa bắt đầu; yêu cầu xác thực bổ sung lại theo REL-05 |
| 14:18 | Đúng mốc kết thúc quyền nhận | Không bắt đầu; cần xử lý lại quyền, không chỉ xác thực lại |

Lưu mã lần cấp, mốc cấp 14:00, hạn danh nghĩa 14:30, hạn quyền 14:18, mốc xác thực 14:12, thời điểm quyết định và lý do tương ứng. Có thể dùng nhãn học tập “đủ điều kiện”, “cần xác thực lại”, “quyền đã hết”; không lưu bí mật. Nhãn lý do giúp hỗ trợ chọn đúng tuyến thay vì kéo dài đường dẫn cho mọi lỗi.

**Bài 3.** Giữ yêu cầu ở trạng thái chờ xác minh thay đổi người nhận và kênh liên hệ; tiếp nhận ghi yêu cầu nhưng không tự chuyển tài khoản. Người phụ trách xác minh kiểm tra độc lập danh tính, quan hệ nhận và kênh mới theo quy trình được duyệt; người duyệt cung cấp quyết định người nhận, phạm vi và thời hạn mới. Khi tiếp nhận thay đổi đã được xác nhận theo chính sách, dừng/thu hồi lần cấp cũ, giữ lịch sử và chỉ cấp lần mới sau khi đủ điều kiện. Một cuộc gọi chưa được xác minh không đủ để tự đổi quyền hoặc thu hồi thay người có thẩm quyền. Không sửa người nhận trong lần cấp cũ vì sẽ xóa dấu vết quyết định trước và có thể giao cho người chưa được duyệt. Nếu chưa xác minh được, chưa có lần cấp cho người thân và giao người có thẩm quyền xử lý.

**Bài 4.** Giữ `PKG-SIM-C1` cùng danh mục phiên bản và sự kiện truyền hoàn tất. Sau xác nhận điều chỉnh, ngừng cấp mới từ gói cũ; tạo `PKG-SIM-C2` có quan hệ thay thế C1, gồm bản thay thế được nguồn phê duyệt của tài liệu thay đổi và đúng phiên bản cũ của tài liệu không đổi. Ghi người xác nhận nguồn, thời điểm, lý do thay thế, người chốt danh mục và người duyệt phạm vi. Trước giao mới phải kiểm tra quyền, người nhận, phiên bản và tạo lần cấp mới với dấu vết xác thực tương ứng. Thu hồi chỉ ngăn truy cập tiếp trong phạm vi hệ thống, không xóa bản C1 đã nhận; vì thế cần luồng thông báo thay thế theo quy trình và giữ bằng chứng của cả hai lần giao, không ghi đè C1 thành C2.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao xác minh đúng tài khoản chưa chứng minh tài khoản đó được nhận mọi hồ sơ của người bệnh?
2. Hết hạn đường dẫn có làm mất hồ sơ gốc hoặc làm chấm dứt mọi quyền nhận về sau không?
3. Vì sao một thông báo gửi thành công không thể tự cập nhật thành “đã đọc hồ sơ”?
4. Gộp hai hồ sơ đã được duyệt có tự mở rộng danh mục của một gói đã chốt không? Vì sao?
5. Điều gì phải xảy ra nếu điểm quyết định giao không xác định được trạng thái quyền hiện tại?
6. Tại sao phải tách mã lần cấp với mã yêu cầu khi tính tỷ lệ hết hạn và theo dõi cấp lại?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. **Không đủ:** xác minh danh tính trả lời “ai”, còn quyết định cung cấp xác định người đó được nhận gói nào, trong phạm vi và thời hạn nào. Phải thỏa cả hai trước bàn giao.
2. **Không:** hết hạn kết thúc khả năng bắt đầu theo lần cấp đó, không xóa hồ sơ nguồn và không tự xác định quyền tương lai. Một lần cấp mới vẫn cần kiểm tra quyền hiện tại; không tự phục hồi lần cũ.
3. **Vì khác sự kiện:** gửi thành công chỉ phản ánh kênh thông báo. Bắt đầu truyền, truyền hoàn tất và xác nhận người nhận là những bằng chứng riêng; ngay cả hoàn tất truyền cũng không chứng minh đã đọc.
4. **Không:** quyết định gộp xác định liên kết chủ thể, còn danh mục gói là phạm vi tài liệu đã duyệt. Thêm tài liệu cần kiểm tra và chốt lại theo thẩm quyền thay vì mở rộng ngầm.
5. **Tạm dừng giao:** ghi sự cố bằng tham chiếu tối thiểu và chuyển tuyến hỗ trợ đã duyệt. Quyền từng hợp lệ không chứng minh quyền còn hiệu lực tại thời điểm mới.
6. **Vì một yêu cầu có nhiều lần cấp:** gộp hai loại mã sẽ đếm sai số lần hết hạn hoặc che các lần cấp lại. Dùng “lần cấp hết hạn trước bắt đầu / tổng lần cấp trong tập đo đã định nghĩa” và ghi rõ kỳ đo để so sánh được.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt chủ thể hồ sơ, người nhập yêu cầu, người nhận và người trả tiền.
- [ ] Có nhánh chờ xử lý hồ sơ trùng; gộp chỉ sau phê duyệt và giữ nguồn gốc.
- [ ] Phạm vi gói ghi tài liệu cùng phiên bản, không chỉ ghi tên tệp hoặc mã lượt khám.
- [ ] Có điểm kiểm tra danh tính và quyền ngay trước khi bắt đầu giao dữ liệu.
- [ ] Hạn đường dẫn, hạn quyền, hạn xác thực và ranh giới thời gian được tách rõ.
- [ ] “Một lần” có định nghĩa phù hợp với mô hình tải và có quy tắc xử lý đồng thời.
- [ ] Cấp lại tạo lịch sử mới; thay người nhận không sửa ngầm lần cấp cũ.
- [ ] Điều chỉnh kết quả làm phát sinh luồng dừng, chốt lại và thay thế có lưu vết.
- [ ] Không hứa thu hồi được dữ liệu đã giao ra ngoài.
- [ ] Tách trạng thái gửi thông báo, bắt đầu, hoàn tất, gián đoạn và xác nhận của người nhận.
- [ ] Nhật ký không chứa bí mật truy cập hoặc nội dung hồ sơ không cần thiết.
- [ ] Có tuyến hỗ trợ tiếp cận và người chịu trách nhiệm xử lý ngoại lệ.
- [ ] Các quy tắc tài chính không tự mở rộng quyền nhận hồ sơ.

## Tài liệu tham khảo

Các nguồn chính thức đã được mở để đối chiếu khi soạn bài:

1. [NIST SP 800-63A-4, Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/): tham khảo sự phân biệt các bước xác minh danh tính; không dùng để tự kết luận quyền nhận hồ sơ.
2. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): tham khảo nguyên tắc phân quyền. Bài chỉ mô tả quyết định và kết quả nghiệp vụ.
3. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): tham khảo có giới hạn về vòng đời phương tiện truy cập; không phải quy trình y tế.
4. [HL7 FHIR R4 DocumentReference](https://hl7.org/fhir/R4/documentreference.html): tham khảo cách quản lý metadata tài liệu. Đây là bản R4 được cố định trong tài liệu, không khẳng định là phiên bản FHIR mới nhất.

Các mã trạng thái, vai trò, thời hạn, chính sách tải một lần và số tiền trong bài đều là cấu hình học tập. Chúng cần được xác nhận lại cho bối cảnh triển khai cụ thể; bài không đưa ra kết luận pháp lý, không xác định chỉ định chuyên môn và không thay thế quy trình cung cấp hồ sơ đã được đơn vị phê duyệt.
