# Quyền truy cập hồ sơ giữa các chi nhánh và phạm vi được chia sẻ

> **Trọng tâm bài học:** Phân tích phạm vi chia sẻ hồ sơ giữa chi nhánh theo đúng người nhận, nhiệm vụ, tài nguyên, hành động và thời hạn; không biến liên thông thành quyền xem toàn bộ lịch sử người bệnh. **Nguyên tắc cốt lõi:** Định danh chung không cấp quyền nội dung, quyền đọc không cấp quyền xuất, và mọi thay đổi phạm vi phải có quyết định cùng dấu vết kiểm chứng được.

## Mục tiêu học tập

- Phân biệt định danh chung với hồ sơ chi nhánh, lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ để gán đúng phạm vi truy cập.
- Thiết kế ma trận quyền có vai trò, nhiệm vụ, tài nguyên, hành động, hạn chế và thời hạn thay cho một cờ “được xem hồ sơ”.
- Xác định dữ liệu tối thiểu cần chia sẻ cho tiếp nhận, thực hiện dịch vụ, trả kết quả và đối chiếu viện phí.
- Mô tả vòng đời cấp, từ chối, mở rộng và thu hồi quyền, kể cả khi có phiên đang mở hoặc bản sao đã xuất.
- Viết tiêu chí nghiệm thu cho đặt trùng lịch, gộp hồ sơ trùng, hủy dịch vụ đã thu tiền và điều chỉnh kết quả mà không mở rộng quyền ngoài nhiệm vụ.

## 1. Bài toán nghiệp vụ: cùng hệ thống không có nghĩa là cùng quyền

Một cơ sở y tế có nhiều chi nhánh thường muốn người bệnh không phải khai lại thông tin và nhân viên không phải tạo hồ sơ mới mỗi lần chuyển địa điểm. Tuy nhiên, nhu cầu liên thông không đồng nghĩa với việc mọi nhân viên của mọi chi nhánh được xem toàn bộ lịch sử của một người bệnh.

Phân tích nghiệp vụ cần trả lời đồng thời hai câu hỏi:

1. Dữ liệu nào cần liên thông để quy trình đặt lịch, tiếp nhận, thực hiện dịch vụ và thanh toán không bị đứt đoạn?
2. Ai được dùng phần dữ liệu đó, cho công việc nào, tại thời điểm nào và trong bao lâu?

Bài học này tập trung vào phân tích vận hành và kiểm soát chia sẻ dữ liệu trong một mạng lưới cơ sở y tế. Các chính sách, mã và tình huống dưới đây đều là **giả lập để học tập**, không phải quy định pháp luật hoặc hướng dẫn chẩn đoán, điều trị. Khi triển khai thật, cơ sở phải có bên có thẩm quyền xác nhận chính sách truy cập, lưu trữ và chia sẻ áp dụng cho mình.

## 2. Phân biệt đúng đối tượng trước khi phân quyền

Quyền giữa các chi nhánh sẽ sai nếu mô hình coi tất cả thông tin là một “hồ sơ bệnh nhân” duy nhất. Một tài khoản có thể được tra cứu thông tin định danh nhưng không có quyền mở lượt khám; được xem trạng thái chỉ định nhưng không được đọc nội dung kết quả.

| Đối tượng | Câu hỏi nghiệp vụ mà đối tượng trả lời | Quan hệ và điểm cần giữ riêng |
|---|---|---|
| Định danh người bệnh toàn mạng lưới | Đây có phải cùng một người trong hệ thống không? | Mã người bệnh dùng chung liên kết với các mã hồ sơ tại chi nhánh; bản thân liên kết không cấp quyền đọc toàn bộ nội dung |
| Hồ sơ người bệnh tại chi nhánh | Chi nhánh đang quản lý thông tin và tài liệu nào của người bệnh? | Có chi nhánh quản lý, lịch sử cập nhật và các liên kết nghiệp vụ; không đồng nhất với một lượt khám |
| Lịch hẹn | Đã dự kiến tiếp nhận ai, ở đâu, khi nào? | Có chi nhánh, khung giờ, trạng thái; lịch hẹn có thể bị hủy hoặc không phát sinh lượt khám |
| Lượt khám | Một lần tiếp nhận thực tế đang diễn ra hoặc đã kết thúc như thế nào? | Có nơi tiếp nhận, nhóm phụ trách và trạng thái riêng; một người có nhiều lượt khám |
| Chỉ định dịch vụ | Đã yêu cầu thực hiện dịch vụ gì trong lượt khám nào? | Gắn lượt khám và đơn vị thực hiện; quyền xem yêu cầu không tự động bao gồm toàn bộ hồ sơ nguồn |
| Kết quả | Đã có đầu ra nào của một chỉ định, ở phiên bản nào? | Có trạng thái phát hành, đơn vị chịu trách nhiệm, phiên bản và quan hệ thay thế khi điều chỉnh |
| Chứng từ và phân bổ viện phí | Khoản nào đã thu, bên nào chịu, khoản nào cần điều chỉnh? | Gắn dịch vụ, bên thanh toán và chứng từ; không cần chứa toàn bộ nội dung chuyên môn của kết quả |

### Hai phạm vi phải mô tả riêng

- **Phạm vi nhận diện:** đủ để xác định đúng người, đối chiếu mã và tránh tạo trùng.
- **Phạm vi nội dung:** những trường, tài liệu, chỉ định, kết quả hoặc khoản phí mà một nhiệm vụ cụ thể cần dùng.

Ví dụ, nhân viên tiếp nhận tại chi nhánh B có thể thấy rằng mã giả lập `NB-DEMO-041` đã có định danh toàn mạng lưới. Điều đó không có nghĩa người này được xem tài liệu của lượt khám tại chi nhánh A. Hệ thống có thể cho chọn định danh dùng chung và tạo lịch hẹn tại B mà vẫn giữ nội dung lượt khám tại A ngoài phạm vi truy cập.

Không dùng mã toàn mạng lưới làm bằng chứng đủ về việc hai hồ sơ là cùng một người nếu quan hệ liên kết còn đang chờ xác minh. Cũng không suy diễn rằng “không thấy hồ sơ tại A” nghĩa là “người bệnh chưa từng đến A”.

## 3. Tình huống giả lập xuyên suốt

Mạng lưới giả lập `YT-DEMO` có hai chi nhánh:

- `CN-A`: nơi tiếp nhận lượt khám ban đầu.
- `CN-B`: nơi người bệnh đặt lịch tiếp theo và nơi được giao thực hiện một dịch vụ liên chi nhánh.

Tập dữ liệu học tập chỉ dùng mã tổng hợp, không dùng tên, số điện thoại, giấy tờ định danh hoặc dữ liệu người bệnh thật.

| Mã giả lập | Dữ kiện dùng trong bài |
|---|---|
| `NB-DEMO-041` | Định danh người bệnh toàn mạng lưới đã được xác nhận |
| `HS-A-041` | Hồ sơ tại `CN-A`, đã liên kết với `NB-DEMO-041` |
| `HS-B-882` | Hồ sơ tại `CN-B`, đang là ứng viên trùng, chưa được xác nhận liên kết |
| `LH-B-019` | Lịch hẹn tại `CN-B`, khung giờ giả lập `T1`, trạng thái đã xác nhận |
| `LK-A-118` | Lượt khám tại `CN-A`, có nhóm phụ trách và dịch vụ được chuyển thực hiện ở B |
| `CD-A-077` | Chỉ định thuộc `LK-A-118`; `CN-B` là đơn vị thực hiện được giao |
| `KQ-A-077-v1` | Phiên bản kết quả đã phát hành cho `CD-A-077` |
| `KQ-A-077-v2` | Phiên bản điều chỉnh thay thế v1 sau quy trình phê duyệt giả lập |
| `PV-AB-014` | Phạm vi chia sẻ nội bộ đã phê duyệt cho nhiệm vụ thực hiện `CD-A-077` |

`PV-AB-014` cho nhóm được giao tại B xem phần yêu cầu dịch vụ và tài liệu liên quan được duyệt, cập nhật trạng thái thực hiện, nộp đầu ra theo luồng phát hành. Phạm vi này không cho mở mọi lượt khám khác tại A, gộp hồ sơ, xuất danh sách người bệnh hoặc sửa chứng từ thu tiền.

Mọi lần mở rộng phạm vi trong ví dụ phải có yêu cầu, người phê duyệt, thời hạn và dấu vết riêng. Không lấy một lịch hẹn tại B làm quyền mặc định để xem nội dung tại A.

## 4. Thiết kế chính sách truy cập theo công việc

### 4.1 Một quyền cần nhiều hơn tên vai trò

Quyết định truy cập nên xét tối thiểu:

| Chiều kiểm soát | Ví dụ câu hỏi BA cần chốt |
|---|---|
| Chủ thể | Tài khoản nào, đang làm việc với vai trò và chi nhánh nào? |
| Nhiệm vụ | Đang tiếp nhận, thực hiện chỉ định, trả kết quả hay đối chiếu viện phí? |
| Quan hệ công việc | Có được phân công vào lượt khám hoặc chỉ định cụ thể không? |
| Tài nguyên | Đang xin mở hồ sơ, lịch hẹn, kết quả, chứng từ hay bản xuất? |
| Hành động | Tra cứu tối thiểu, đọc chi tiết, tạo, sửa, phát hành, tải xuống hay chia sẻ tiếp? |
| Phạm vi | Chi nhánh, người bệnh, lượt khám, trường dữ liệu và tài liệu nào? |
| Trạng thái và thời hạn | Nhiệm vụ còn hiệu lực không; kết quả đã phát hành chưa; quyền đã hết hạn chưa? |
| Điều kiện hạn chế | Có giới hạn do chính sách, yêu cầu của người bệnh đã được xử lý, hoặc quyết định thu hồi nào không? |

Vai trò là điều kiện cần, không phải điều kiện đủ. Cùng là nhân viên thực hiện dịch vụ tại B, người được phân công vào `CD-A-077` và người không được phân công phải có kết quả truy cập khác nhau.

Quyền quản trị kỹ thuật cũng không được hiểu mặc nhiên là quyền đọc nội dung người bệnh. Nếu công việc hỗ trợ cần tiếp cận dữ liệu, phạm vi và phê duyệt phải được mô tả riêng, ưu tiên dùng dữ liệu đã che hoặc dữ liệu giả lập.

### 4.2 Ma trận quyền minh họa

Ma trận sau thể hiện chính sách nội bộ giả lập, không phải bộ quyền áp dụng sẵn cho mọi cơ sở.

| Vai trò và bối cảnh | Được truy cập tối thiểu | Không được suy rộng thành |
|---|---|---|
| Tiếp nhận B, đang xác minh định danh | Thuộc tính đối chiếu cần thiết, mã toàn mạng lưới, trạng thái xác minh | Xem lịch sử khám, kết quả hoặc toàn bộ hồ sơ tại A |
| Tiếp nhận B, đang xử lý lịch hẹn B | Lịch hẹn tại B và thông tin cần cho tiếp nhận | Sửa hoặc hủy lịch hẹn tại A khi chưa có quyền điều phối tương ứng |
| Nhóm được giao thực hiện `CD-A-077` tại B | Yêu cầu dịch vụ và phần tài liệu liên quan trong `PV-AB-014` | Đọc mọi chỉ định, mọi lượt khám của cùng người bệnh |
| Nhóm phụ trách lượt khám tại A | Trạng thái thực hiện tại B và kết quả đã phát hành đúng phạm vi | Sửa bản kết quả do đơn vị khác chịu trách nhiệm phát hành |
| Thu ngân B | Mã dịch vụ, số tiền, trạng thái thu và phân bổ bên chịu phí theo nhiệm vụ | Đọc chi tiết kết quả chỉ vì kết quả thuộc dịch vụ đang thu tiền |
| Nhân viên đối chiếu quyền lợi bảo hiểm được giao | Danh mục hồ sơ chứng minh đã duyệt, mã dịch vụ, phần đề nghị chi trả và trạng thái đối chiếu | Nhận toàn bộ hồ sơ hoặc gửi tiếp cho bên khác không thuộc phạm vi đã duyệt |
| Người quản lý quyền | Cấp, thu hồi, xem tình trạng phạm vi chia sẻ theo thẩm quyền | Tự cấp quyền nội dung cho mình hoặc sửa nội dung hồ sơ nguồn |
| Người kiểm tra truy cập được giao | Nhật ký và thông tin tối thiểu để kiểm tra | Dùng quyền kiểm tra để xem lại nội dung không liên quan |

“Chỉ đọc” vẫn là một quyền nhạy cảm. Xem trên màn hình, tải tài liệu, in, xuất bảng và gửi bản sao là các hành động khác nhau. Cho phép đọc không tự động cho phép xuất, in hoặc chia sẻ tiếp.

### 4.3 Thứ tự ưu tiên khi quy tắc xung đột

BA cần có bảng quyết định rõ ràng, tránh để mỗi màn hình tự diễn giải. Trong chính sách giả lập của bài học:

1. Nếu chủ thể, tài nguyên hoặc nhiệm vụ không xác định được thì từ chối, không dùng dữ liệu rộng hơn để “cho chạy tiếp”.
2. Nếu có hạn chế đang hiệu lực áp dụng cho yêu cầu thì từ chối phần bị hạn chế.
3. Nếu quyền đã hết hạn, bị thu hồi hoặc không khớp nhiệm vụ thì từ chối.
4. Chỉ cho phép khi tất cả điều kiện bắt buộc cùng thỏa mãn và trả về đúng phần dữ liệu được phép.

Hệ thống không được đổi câu trả lời từ “không được xem” thành một bản xem tóm tắt vẫn chứa nội dung bị hạn chế. Thông báo lỗi cũng không nên tiết lộ tên tài liệu, loại kết quả hoặc lịch sử tồn tại ngoài quyền của người nhận.

## 5. Chia sẻ cái gì: dữ liệu tối thiểu theo mục đích

### 5.1 Gói chia sẻ không phải bản sao toàn hồ sơ

Một gói chia sẻ giữa chi nhánh nên có phạm vi có thể kiểm chứng:

- Chi nhánh nguồn, chi nhánh nhận và đơn vị chịu trách nhiệm dữ liệu.
- Người bệnh hoặc tài nguyên được liên kết bằng mã nội bộ.
- Nhiệm vụ, mục đích sử dụng và người hoặc nhóm nhận được duyệt.
- Danh sách đối tượng, trường, tài liệu và phiên bản được phép dùng.
- Hành động được phép: xem, cập nhật trạng thái, nộp đầu ra hoặc thao tác khác được chỉ rõ.
- Thời điểm hiệu lực, thời điểm kết thúc và sự kiện khiến quyền bị thu hồi.
- Quy tắc tải xuống, in, chuyển tiếp và xử lý bản sao đã tạo hợp lệ.
- Tham chiếu quyết định phê duyệt và trạng thái yêu cầu chia sẻ liên quan.

Nếu dữ liệu bổ sung không cần cho nhiệm vụ thì loại khỏi gói ngay từ nguồn. Không dựa riêng vào lời nhắc “người nhận chỉ đọc phần cần thiết”.

### 5.2 Bảng tối thiểu hóa theo luồng vận hành

| Luồng | Phần cần liên thông | Phần không mặc định chia sẻ |
|---|---|---|
| Đặt lịch liên chi nhánh | Mã người bệnh đã xác minh, chi nhánh, khung giờ, trạng thái và dữ liệu đặt lịch cần thiết | Toàn bộ lượt khám hoặc nội dung kết quả cũ |
| Kiểm tra xung đột lịch | Tín hiệu xung đột, lịch hẹn cần điều phối trong phạm vi cho phép | Nội dung dịch vụ chi tiết nếu nhân viên không có quyền đó |
| Tiếp nhận tại B | Thông tin đối chiếu và dữ liệu tiếp nhận được duyệt | Tất cả tài liệu tại A chỉ vì người bệnh có cùng mã |
| Chuyển thực hiện dịch vụ | Chỉ định cụ thể, trạng thái, yêu cầu nghiệp vụ và tài liệu liên quan đã duyệt | Lượt khám không liên quan hoặc bản nháp không thuộc phạm vi |
| Theo dõi trả kết quả | Trạng thái đã có kết quả, mã và phiên bản đã phát hành cho người có quyền | Nội dung kết quả trong một thông báo gửi rộng |
| Cấp phát thuốc theo luồng đã duyệt | Thông tin thực hiện cấp phát cần thiết, tham chiếu yêu cầu và trạng thái hoàn tất | Mọi tài liệu trong hồ sơ hoặc quyền sửa chỉ định nguồn |
| Thu tiền và đối chiếu | Mã dịch vụ, số tiền, bên chịu phí, trạng thái thu, điều chỉnh và chứng từ cần thiết | Toàn bộ mô tả chuyên môn không cần cho nghiệp vụ thanh toán |
| Báo cáo quản trị | Số liệu tổng hợp theo chi nhánh, thời kỳ và trạng thái | Danh sách nhận diện từng người bệnh nếu báo cáo không cần |

Ngay cả báo cáo tổng hợp cũng cần đánh giá nguy cơ nhận ra một người từ nhóm quá nhỏ. “Đã bỏ tên” chưa chắc đã đủ để chia sẻ rộng nếu còn mã, mốc thời gian hoặc tổ hợp thuộc tính có thể nhận diện.

### 5.3 Quyền lợi bảo hiểm và trách nhiệm viện phí là phạm vi riêng

Quyền xem dữ liệu không quyết định bên nào phải trả tiền. Nơi thực hiện dịch vụ, nơi thu tiền và nơi đối chiếu quyền lợi có thể khác nhau. BA phải tách ít nhất:

- Tổng giá trị dịch vụ.
- Phần người bệnh dự kiến chịu và phần đã thực thu.
- Phần bên bảo hiểm dự kiến chi trả, đang chờ đối chiếu hoặc đã xác nhận.
- Phần do cơ sở hoặc nguồn hỗ trợ khác chịu, nếu có.
- Điều chỉnh, hoàn tiền và điều chuyển nội bộ giữa các chi nhánh.

Ví dụ giả lập cho dịch vụ `DV-DEMO-210`: giá trị 600.000 đồng, phân bổ dự kiến gồm người bệnh 200.000 đồng và bảo hiểm 400.000 đồng. Tổng phân bổ dự kiến bằng 600.000 đồng, nhưng **400.000 đồng dự kiến không phải khoản đã được bên bảo hiểm chấp nhận**. Thu ngân cần phân biệt trạng thái này thay vì coi “được xem thông tin quyền lợi” là “đã được bảo đảm thanh toán”.

Đơn vị đối chiếu chỉ nhận phần chứng minh cần thiết trong phạm vi được duyệt. Chia sẻ với một tổ chức bảo hiểm bên ngoài mạng lưới phải là một luồng riêng, có bên nhận, dữ liệu và thẩm quyền riêng; không kế thừa tự động quyền chia sẻ nội bộ giữa A và B.

## 6. Vòng đời một phạm vi chia sẻ giữa chi nhánh

### 6.1 Các trạng thái có ý nghĩa nghiệp vụ

```mermaid
flowchart TD
    A["Lập yêu cầu theo nhiệm vụ"] --> B["Xác minh chủ thể, tài nguyên và phạm vi"]
    B --> C{"Phạm vi phù hợp?"}
    C -->|Không| D["Từ chối và lưu quyết định tối thiểu"]
    C -->|Có| E["Phê duyệt phiên bản phạm vi"]
    E --> F{"Đủ điều kiện bắt đầu?"}
    F -->|Chưa| G["Chờ nhiệm vụ bắt đầu, chưa cấp truy cập"]
    G --> F
    F -->|Có| H["Đang hiệu lực, kiểm tra từng yêu cầu truy cập"]
    H --> I["Yêu cầu mở rộng được xét riêng"]
    I --> B
    H --> J["Hoàn tất, hết hạn hoặc bị thu hồi"]
    J --> K["Ngừng truy cập mới, xử lý bản sao theo chính sách"]
    K --> L["Đối chiếu dấu vết và kết thúc nhiệm vụ"]
```

“Được phê duyệt” và “đang hiệu lực” có thể khác nhau: một quyết định được duyệt trước nhưng chỉ có hiệu lực khi nhiệm vụ bắt đầu. Trạng thái “hoàn tất” không có nghĩa bản ghi được xóa; bằng chứng về quyết định và truy cập vẫn cần được quản lý theo chính sách đã duyệt.

Nhánh mở rộng tạo yêu cầu/phiên bản được xét riêng; trong lúc chờ, phạm vi cũ chỉ tiếp tục đúng phần còn hiệu lực. Việc gửi yêu cầu mới không gia hạn, khôi phục hoặc mở rộng quyền cũ.

### 6.2 Luồng nghiệp vụ chuẩn

1. **Xác định đúng người và đối tượng.** Kiểm tra quan hệ giữa định danh toàn mạng lưới, hồ sơ chi nhánh, lượt khám và chỉ định. Nếu còn nghi ngờ trùng hồ sơ thì đưa vào luồng xác minh, không tự hợp nhất.
2. **Lập yêu cầu chia sẻ.** Ghi rõ nhiệm vụ, nơi nhận, đối tượng, trường cần dùng, hành động và thời hạn. Không chấp nhận lý do chung chung như “để tiện theo dõi”.
3. **Đánh giá phạm vi.** Đơn vị có thẩm quyền kiểm tra nhiệm vụ, hạn chế đang hiệu lực, sự phù hợp của người nhận và phần cần loại bỏ.
4. **Phê duyệt hoặc từ chối.** Lưu quyết định cùng phiên bản phạm vi. Người yêu cầu không tự phê duyệt phần mở rộng của mình theo chính sách giả lập này.
5. **Thực thi quyền.** Khi mở màn hình hoặc gọi chức năng, hệ thống đánh giá lại quyền hiện tại; không chỉ kiểm tra tại thời điểm gửi đường dẫn.
6. **Thực hiện nhiệm vụ.** B chỉ thấy và thao tác phần được giao. Nội dung tại A vẫn thuộc nguồn quản lý đã xác định.
7. **Kết thúc và thu hồi.** Quyền kết thúc theo thời hạn hoặc sự kiện nghiệp vụ đã chốt; các phiên sử dụng, bản lưu tạm và bản sao được xử lý theo quy tắc đã duyệt.
8. **Đối chiếu dấu vết.** Có thể trả lời ai đã dùng dữ liệu gì, khi nào, theo quyết định nào và kết quả truy cập ra sao.

Một đường dẫn đến tài liệu không phải là quyền. Người nhận chuyển tiếp đường dẫn cho người khác không được làm người thứ hai thừa hưởng quyền của người gửi.

### 6.3 Yêu cầu hoặc thay đổi lựa chọn của người bệnh

Trong quy trình thực tế có thể có yêu cầu chia sẻ, giới hạn hoặc thay đổi lựa chọn của người bệnh. BA cần ghi nhận rõ phạm vi, người tiếp nhận, cách xác minh, thời điểm và người có thẩm quyền xử lý. Không nên dùng một ô đồng ý duy nhất để đại diện cho mọi loại nội dung, mọi chi nhánh, mọi mục đích và mọi thời hạn.

Không kết luận rằng chỉ cần có một ô đồng ý là mọi truy cập đều hợp lệ; cũng không mặc định mọi dữ liệu đều có thể bị xóa khi có yêu cầu ngừng chia sẻ. Việc dừng truy cập tương lai, xử lý bản sao đã chia sẻ và giữ chứng từ hoặc dấu vết là các quyết định khác nhau, phải theo chính sách được cơ sở xác nhận.

Khi quyền không đủ nhưng công việc đang cần tiếp tục, người dùng đi theo luồng yêu cầu người có thẩm quyền xử lý hoặc điều phối công việc. Bài học không thiết kế cách bỏ qua kiểm soát quyền.

## 7. Nguồn dữ liệu, phiên bản và trách nhiệm cập nhật

### 7.1 Mỗi loại dữ liệu cần một nguồn chịu trách nhiệm

Không nhất thiết mọi dữ liệu đều nằm trong một hệ thống, nhưng phải biết nguồn nào quyết định trạng thái nghiệp vụ.

| Dữ liệu | Trách nhiệm cần phân định |
|---|---|
| Liên kết định danh toàn mạng lưới | Ai xác minh cùng người, ai phê duyệt liên kết hoặc xử lý liên kết sai? |
| Lịch hẹn tại một chi nhánh | Ai có quyền tạo, đổi, hủy; nơi khác nhận trạng thái bằng cách nào? |
| Lượt khám | Chi nhánh nào quản lý trạng thái; ai được phân công và kết thúc lượt? |
| Chỉ định và thực hiện | Ai tạo yêu cầu, ai nhận thực hiện, ai xác nhận hoàn tất hoặc hủy? |
| Kết quả | Đơn vị nào phát hành và điều chỉnh; ai được đọc bản nháp, bản phát hành và lịch sử? |
| Thu tiền và điều chỉnh phí | Ai lập chứng từ, ai phê duyệt điều chỉnh, ai xác nhận hoàn hoặc đối chiếu? |
| Phạm vi chia sẻ | Ai cấp, thay đổi, thu hồi và kiểm tra việc thực thi? |

Một chi nhánh cần dữ liệu không đồng nghĩa chi nhánh đó trở thành chủ thể được sửa dữ liệu nguồn. Nếu dữ liệu nguồn sai, nên có yêu cầu sửa gửi đúng đơn vị chịu trách nhiệm, thay vì tạo một bản sửa riêng rồi làm hai nơi có hai sự thật khác nhau.

### 7.2 Đồng bộ và bản lưu tạm

BA cần nêu các trạng thái mà người dùng thực sự gặp:

- Đã cập nhật tại nguồn nhưng chi nhánh nhận chưa đồng bộ.
- Nguồn đang không truy cập được.
- Quyền đã thu hồi nhưng bản lưu tạm chưa được xử lý.
- Kết quả đã có phiên bản mới nhưng một màn hình còn giữ bản cũ.

Không hiển thị “không có dữ liệu” khi thực tế là “không đủ quyền” hoặc “chưa lấy được dữ liệu”. Cách thông báo vẫn phải tránh làm lộ sự tồn tại của nội dung không được phép.

Quy định mức trễ chấp nhận được, cách hiển thị độ mới và thời hạn áp dụng thay đổi quyền phải được chủ sở hữu nghiệp vụ chốt. Trong ca nghiệm thu thu hồi của bài học, các lần truy cập mới phải bị từ chối ngay khi trạng thái thu hồi có hiệu lực; nếu thiết kế thực tế không bảo đảm được điều đó, phải ghi nhận chênh lệch và giải pháp được phê duyệt, không coi là đã đạt yêu cầu.

Thu hồi quyền không thể bảo đảm lấy lại một bản giấy hoặc bản tải xuống đã được tạo hợp lệ trước đó. Vì vậy, cần hạn chế việc xuất từ đầu và có quy trình xử lý bản sao, thay vì hứa rằng một nút thu hồi sẽ xóa mọi bản trên mọi thiết bị.

## 8. Bốn tình huống kiểm chứng quan trọng

### 8.1 Đặt trùng lịch nhưng không làm lộ lịch sử liên chi nhánh

**Dữ kiện:** `NB-DEMO-041` đã có `LH-B-019` tại B ở khung `T1`. Nhân viên tại A tạo thêm lịch hẹn cùng khung. Quy tắc giả lập yêu cầu cảnh báo khi các lịch đang có hiệu lực của cùng định danh giao nhau; hệ thống không tự hủy một lịch để giữ lịch còn lại.

**Điều cần phân tích:**

- Kiểm tra theo định danh toàn mạng lưới đã xác minh, không chỉ theo mã hồ sơ của A.
- Chỉ tính các trạng thái lịch được quy tắc xác định là đang chiếm chỗ; không mặc định lịch đã hủy vẫn gây xung đột.
- Nếu người đặt không có quyền xem chi tiết lịch tại B, trả thông báo tối thiểu về xung đột và luồng điều phối được phép. Không trả toàn bộ dịch vụ hoặc lượt khám tại B.
- Cần kiểm tra lại khi xác nhận lưu, không chỉ khi mở biểu mẫu, vì hai chi nhánh có thể thao tác đồng thời.
- Nếu `HS-B-882` chưa liên kết với định danh đã xác minh, không tuyên bố rằng đã kiểm tra đầy đủ mọi xung đột của người đó. Trạng thái cần xác minh phải được chuyển cho đúng nhóm.

**Kết quả mong đợi:** phát hiện xung đột theo quy tắc, không tự tiết lộ nội dung ngoài quyền và không tự điều chỉnh lịch tại chi nhánh khác.

### 8.2 Gộp hồ sơ trùng không gộp luôn quyền truy cập

**Dữ kiện:** sau xác minh được phê duyệt, `HS-B-882` được xác nhận thuộc `NB-DEMO-041`. Trước đó một tài khoản ở B chỉ có quyền xử lý hồ sơ tại B.

**Điều cần phân tích:**

- Giữ mã cũ và quan hệ ánh xạ để các lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ vẫn truy được nguồn gốc.
- Không đổi chi nhánh quản lý hoặc tác giả dữ liệu chỉ vì định danh được hợp nhất.
- Đánh giá lại quyền với từng tài nguyên. Quyền tại B không được trở thành quyền xem toàn bộ A do hai mã nay cùng trỏ đến một người.
- Các hạn chế, phạm vi đang hiệu lực và yêu cầu chia sẻ phải được rà soát; không bỏ qua hạn chế bằng phép hợp các quyền cũ.
- Nếu dữ liệu nhận diện mâu thuẫn, cần quy trình xác minh quyết định thuộc tính nào được dùng; không tự lấy bản cập nhật gần nhất làm đúng.
- Nếu phát hiện gộp sai, phải có quy trình phân tách và khôi phục liên kết có kiểm soát, giữ dấu vết và rà soát ảnh hưởng đến các nhiệm vụ đang chạy.

**Kết quả mong đợi:** liên kết đúng người nhưng ranh giới quyền theo chi nhánh, nhiệm vụ và tài nguyên vẫn được giữ. Nhật ký nêu mã trước, mã sau, người phê duyệt và tham chiếu quyết định, không chép toàn bộ nội dung hồ sơ vào nhật ký.

### 8.3 Hủy dịch vụ đã thu tiền cần tách quyền dữ liệu và quyền tài chính

**Dữ kiện:** dịch vụ `DV-DEMO-210` thuộc một chỉ định được xử lý giữa A và B có giá trị 600.000 đồng. Người bệnh đã trả 200.000 đồng tại A; 400.000 đồng còn lại mới là phần dự kiến đề nghị bảo hiểm. Dịch vụ được phê duyệt hủy trước khi thực hiện. Trong tình huống này, chính sách giả lập cho phép hoàn đủ phần người bệnh đã nộp và rút đề nghị bảo hiểm chưa được chấp nhận.

**Điều cần phân tích:**

- Người tại B được cập nhật trạng thái thực hiện không mặc nhiên có quyền phê duyệt hủy chỉ định hoặc hoàn tiền đã thu tại A.
- Hủy chỉ định, dừng thực hiện, điều chỉnh khoản phí và hoàn tiền là những chuyển trạng thái khác nhau, cần người có thẩm quyền tương ứng.
- Trước hoàn tiền: hồ sơ ghi nhận nghĩa vụ hoàn 200.000 đồng cho người bệnh. Chỉ sau khi giao dịch hoàn được xác nhận mới ghi trạng thái đã hoàn.
- Không ghi “hoàn 600.000 đồng”, vì chỉ có 200.000 đồng đã thực thu trong ca này. Phần 400.000 đồng là việc rút hoặc điều chỉnh đề nghị, không phải hoàn một khoản đã nhận.
- Chỉ chia sẻ mã dịch vụ, chứng từ, số tiền và trạng thái cần thiết cho đối chiếu; không chuyển toàn bộ nội dung lượt khám cho thu ngân B.
- Một yêu cầu hủy gửi lặp không được tạo nhiều khoản hoàn. Các nơi phải đối chiếu cùng mã giao dịch điều chỉnh và trạng thái nguồn.

**Kết quả mong đợi:** không còn nhiệm vụ thực hiện dịch vụ đã hủy; khoản hoàn có đúng thẩm quyền và dấu vết; không lẫn phần dự kiến bảo hiểm với tiền thực thu. Chứng từ cũ được bảo toàn theo quy trình, không bị xóa để làm sạch lịch sử.

### 8.4 Điều chỉnh kết quả đã chia sẻ phải giữ phiên bản và thông báo đúng người

**Dữ kiện:** `KQ-A-077-v1` đã phát hành và được nhóm có quyền tại A xem. Đơn vị phát hành thực hiện quy trình điều chỉnh nghiệp vụ và phát hành `KQ-A-077-v2`. Không xét nội dung chuyên môn của điều chỉnh.

**Điều cần phân tích:**

- Không ghi đè v1 theo cách mất nội dung và dấu vết phiên bản cũ. Lưu quan hệ v2 thay thế v1, người thực hiện, người phê duyệt, lý do và thời điểm.
- Màn hình dành cho người có quyền phải chỉ rõ phiên bản hiện hành; quyền xem lịch sử phiên bản được quy định riêng.
- Gửi thông báo tối thiểu tới nhóm nhận còn quyền và có nhiệm vụ liên quan. Không phát tán nội dung kết quả trong thông báo hoặc gửi lại cho toàn bộ người từng có quyền.
- Nếu quyền của một người nhận đã bị thu hồi, việc có phiên bản mới không tự kích hoạt lại quyền cũ.
- Bản in hoặc bản tải xuống đã phát hành trước đó phải có thông tin phiên bản đủ để đối chiếu; quy trình xử lý bản cũ cần được quy định, không giả định mọi bản sao tự đổi thành v2.
- Nếu phí phụ thuộc trạng thái dịch vụ, đối chiếu tác động tài chính bằng luồng riêng; không tự sửa tiền chỉ vì kết quả đổi phiên bản.

**Kết quả mong đợi:** người có quyền và nhiệm vụ liên quan nhận biết bản hiện hành, lịch sử được giữ, người hết quyền không được nhận lại nội dung, nguồn phát hành chịu trách nhiệm điều chỉnh.

## 9. Hồ sơ yêu cầu và dấu vết cần thiết

### 9.1 Cấu trúc yêu cầu nghiệp vụ minh họa

```text
Mã yêu cầu: YC-CS-DEMO-014
Nguồn: CN-A
Nơi nhận: CN-B / nhóm được giao thực hiện
Nhiệm vụ: thực hiện CD-A-077 thuộc LK-A-118
Phạm vi dữ liệu: CD-A-077 và danh sách tài liệu liên quan đã duyệt
Hành động: xem yêu cầu; cập nhật trạng thái; nộp đầu ra theo luồng phát hành
Không bao gồm: lượt khám khác; xuất danh sách; sửa chứng từ; gộp hồ sơ
Hiệu lực: từ lúc nhận nhiệm vụ đến điều kiện kết thúc đã phê duyệt
Chia sẻ tiếp: không được phép nếu chưa có quyết định riêng
Phê duyệt: tham chiếu QD-DEMO-014
Trạng thái: đang hiệu lực
```

Không đưa một danh sách toàn bộ thuộc tính người bệnh vào yêu cầu chỉ để người phê duyệt “có đủ thông tin”. Yêu cầu cũng phải được tối thiểu hóa và có quyền xem riêng.

### 9.2 Nhật ký trả lời được câu hỏi nào?

Nhật ký cần đủ để kiểm tra và đối chiếu:

- Chủ thể nào, vai trò và chi nhánh nào đã thực hiện hành động?
- Hành động gì, trên đối tượng nào, trong nhiệm vụ nào?
- Quyết định cho phép hoặc từ chối dựa trên phiên bản phạm vi nào?
- Truy cập lúc nào, qua chức năng nào, đã thành công hay thất bại?
- Có xuất, in, chuyển tiếp, cấp quyền, thu hồi, gộp hồ sơ hoặc điều chỉnh phiên bản không?
- Sự kiện liên chi nhánh được đối chiếu bằng tham chiếu giao dịch nào?

Nhật ký không nên chứa nguyên văn kết quả, tài liệu đính kèm, thông tin nhận diện dư thừa hoặc bí mật xác thực. Bản thân nhật ký phải có quyền truy cập, thời hạn quản lý và kiểm soát thay đổi. Nếu ai cũng đọc được nhật ký chi tiết, nó có thể trở thành một kênh lộ dữ liệu khác.

## 10. Chuyển chính sách thành yêu cầu có thể nghiệm thu

### 10.1 Ví dụ yêu cầu chức năng

| Mã | Yêu cầu |
|---|---|
| QT-01 | Hệ thống tách tra cứu nhận diện toàn mạng lưới khỏi mở nội dung hồ sơ của một chi nhánh. |
| QT-02 | Truy cập liên chi nhánh phải khớp nhiệm vụ, tài nguyên, hành động và thời hạn đang có hiệu lực. |
| QT-03 | Các chức năng đọc, tìm kiếm, xem trước, tải tệp, in, xuất và truy cập qua liên kết phải áp dụng cùng chính sách phạm vi tương ứng. |
| QT-04 | Gộp định danh không tự mở rộng quyền đối với các tài nguyên đã liên kết. |
| QT-05 | Thay đổi phân công, kết thúc nhiệm vụ hoặc thu hồi phải cập nhật quyền theo quy tắc đã chốt, kể cả trong phiên đang mở. |
| QT-06 | Điều chỉnh kết quả phải tạo phiên bản có quan hệ thay thế và dấu vết, không xóa lịch sử để thay nội dung. |
| QT-07 | Hủy dịch vụ và điều chỉnh khoản phí phải giữ tham chiếu lẫn nhau nhưng kiểm tra thẩm quyền riêng. |
| QT-08 | Người quản lý nghiệp vụ được theo dõi trạng thái đồng bộ và lỗi chia sẻ mà không cần xem nội dung ngoài nhiệm vụ. |

### 10.2 Bộ ca nghiệm thu tối thiểu

Các ca sau dùng hoàn toàn tập mã giả lập ở phần 3. Trước khi chạy, cần thiết lập tài khoản thử theo vai trò và phạm vi, không dùng tài khoản hoặc dữ liệu người bệnh thật.

| Ca | Điều kiện và thao tác | Kết quả cần quan sát |
|---|---|---|
| AC-01 | Tiếp nhận B tra cứu `NB-DEMO-041` nhưng không có phạm vi nội dung tại A | Chỉ thấy phần nhận diện được phép; không mở được lượt khám và kết quả tại A |
| AC-02 | Người được giao `CD-A-077` tại B mở đúng chỉ định khi `PV-AB-014` có hiệu lực | Đọc được yêu cầu và tài liệu trong danh sách; không thấy các lượt khám khác |
| AC-03 | Người cùng vai trò ở B nhưng không được giao nhiệm vụ thực hiện cùng thao tác | Bị từ chối; không lộ nội dung trong kết quả tìm kiếm hoặc xem trước |
| AC-04 | Người chỉ được đọc thử tải xuống, in hoặc chuyển tiếp ngoài phạm vi đã duyệt | Không được thực hiện; quyền đọc không biến thành quyền xuất |
| AC-05 | Thu hồi `PV-AB-014`, sau đó dùng lại đường dẫn và phiên đang mở để yêu cầu dữ liệu | Các yêu cầu mới bị từ chối theo hiệu lực thu hồi; có dấu vết xử lý; bản sao đã xuất trước đó được xử lý theo quy trình riêng |
| AC-06 | Gộp `HS-B-882` với định danh đã xác minh | Liên kết nguồn được bảo toàn; tài khoản B không nhận thêm quyền đọc toàn bộ A |
| AC-07 | Hai chi nhánh cùng xác nhận lịch cho `NB-DEMO-041` ở `T1` | Kiểm tra tại lúc lưu phát hiện xung đột theo chính sách; không tự hủy lịch khác hoặc lộ chi tiết ngoài quyền |
| AC-08 | Hủy `DV-DEMO-210` đã thu 200.000 đồng, phần bảo hiểm 400.000 đồng còn dự kiến | Có nghĩa vụ hoàn đúng 200.000 đồng và điều chỉnh đề nghị 400.000 đồng; chỉ người có thẩm quyền thực hiện từng bước |
| AC-09 | Gửi lặp cùng yêu cầu hoàn của AC-08 | Không tạo thêm một khoản hoàn cho cùng giao dịch; trạng thái được đối chiếu nhất quán |
| AC-10 | Phát hành v2 thay v1 của kết quả đã chia sẻ | Người còn quyền thấy bản hiện hành và tham chiếu phiên bản; người hết quyền không nhận nội dung; v1 không biến mất |
| AC-11 | Nguồn chia sẻ không truy cập được hoặc chưa đồng bộ | Không dùng dữ liệu quá hạn như thể còn hiện hành; trạng thái và hướng xử lý được trình bày mà không lộ dữ liệu ngoài quyền |
| AC-12 | Thu ngân mở nghiệp vụ đối chiếu dịch vụ liên chi nhánh | Thấy mã, số tiền, bên chịu phí và chứng từ cần thiết; không được đọc nội dung kết quả không thuộc nhiệm vụ |

Ngoài kết quả trên màn hình, kiểm tra cả bản xuất, tệp đính kèm, thông báo, nhật ký và chức năng tìm kiếm. Việc ẩn một nút không chứng minh rằng hành động đã được kiểm soát ở mọi kênh.

### 10.3 Các câu hỏi phải chốt với chủ sở hữu nghiệp vụ

- Đơn vị nào quản lý định danh chung, và ai giải quyết hồ sơ nghi trùng hoặc liên kết sai?
- Nhóm nào thực sự cần dữ liệu giữa các chi nhánh; phần nào chỉ cần trạng thái thay vì nội dung?
- Phân công được xác nhận ở đâu, ai thay đổi và khi nào quyền bắt đầu hoặc kết thúc?
- Ai được duyệt chia sẻ, duyệt mở rộng, duyệt xuất và thu hồi? Có kiểm soát việc tự phê duyệt không?
- Những giới hạn nào phải giữ nguyên sau khi đổi chi nhánh hoặc gộp định danh?
- Bản sao, bản in, tệp tải xuống và dữ liệu lưu tạm được quản lý ra sao?
- Khi kết quả điều chỉnh, ai nhận thông báo; ai có quyền xem lịch sử; nguồn nào quyết định bản hiện hành?
- Khi dịch vụ thực hiện ở B nhưng tiền thu tại A, ai chịu trách nhiệm hoàn tiền, đối chiếu bảo hiểm và điều chuyển nội bộ?
- Khi chưa đồng bộ hoặc hệ thống nguồn không sẵn sàng, công việc nào có thể tiếp tục với dữ liệu tối thiểu, công việc nào phải chờ người có thẩm quyền xử lý?

## 11. Sản phẩm mẫu: bàn giao một chỉ định có phạm vi kiểm chứng được

### 11.1 Đầu vào và chính sách đầu ra

Trong một lần diễn tập độc lập, A giao `CD-A-077` thuộc `LK-A-118` cho B. Tài khoản giả lập `TH-B-DEMO-01` được phân công; `TH-B-DEMO-02` cùng vai trò nhưng không được phân công. Người duyệt `DUYET-A-DEMO-01` khác người yêu cầu. Tài liệu tổng hợp `TL-YC-DEMO-077` chỉ chứa thông tin bàn giao vận hành, không có nội dung chẩn đoán hay điều trị. Không có hạn chế bổ sung đang hiệu lực trong lần diễn tập này.

**Sản phẩm bàn giao cho nhóm triển khai:** bản phạm vi sau kết hợp bảng quyết định và ca nghiệm thu, không phải cấu hình quyền áp dụng sẵn cho cơ sở thật.

| Thành phần | Giá trị đã chốt cho `PV-AB-014`, phiên bản giả lập `p1` |
|---|---|
| Tham chiếu yêu cầu, quyết định | `YC-CS-DEMO-014`, `QD-DEMO-014`; lưu người yêu cầu và người duyệt riêng |
| Nguồn, nơi nhận | A quản lý chỉ định; nhóm được phân công tại B thực hiện; không có tổ chức bên ngoài trong phạm vi này |
| Định danh và quan hệ | `NB-DEMO-041` → `HS-A-041` → `LK-A-118` → `CD-A-077`; không lấy hồ sơ ứng viên `HS-B-882` làm liên kết đã xác minh |
| Dữ liệu đọc | Mã chỉ định, mã lượt khám tham chiếu, nơi gửi/nhận, trạng thái và tài liệu `TL-YC-DEMO-077`; không mở nội dung khác của lượt khám |
| Hành động | Xem phần đã duyệt; cập nhật trạng thái thực hiện; nộp đầu ra vào luồng phát hành, không tự phát hành kết quả |
| Loại khỏi phạm vi | Mọi lượt khám khác, nội dung kết quả cũ, chứng từ thu tiền, gộp định danh, tải/in/xuất và chuyển tiếp |
| Điều kiện hiệu lực | Quyết định đã duyệt **và** phân công đã bắt đầu; kiểm tra lại trên từng yêu cầu truy cập |
| Điều kiện kết thúc | Sự kiện đầu tiên trong: nhiệm vụ hoàn tất, phân công kết thúc, hết thời hạn của quyết định hoặc thu hồi có hiệu lực |
| Đầu ra khi kết thúc | Ngừng truy cập mới theo `p1`; bảo toàn quyết định và dấu vết; không xóa chỉ định hoặc đầu ra tại nguồn |
| Dấu vết tối thiểu | Chủ thể/vai trò/chi nhánh, tài nguyên, hành động, nhiệm vụ, thời điểm, kết quả cho phép/từ chối, phiên bản phạm vi và tham chiếu giao dịch |

### 11.2 Bảng quyết định và ca nghiệm thu của sản phẩm

Áp dụng từ trên xuống, dừng tại dòng đầu tiên phù hợp. “Phần được đọc” chỉ là tập dữ liệu đã liệt kê ở `p1`; không có dòng mặc định cho phép toàn hồ sơ.

| Ưu tiên | Điều kiện | Quyết định và đầu ra |
|---|---|---|
| D1 | Không xác định được chủ thể, tài nguyên hoặc nhiệm vụ | Từ chối; trả hướng liên hệ đầu mối có thẩm quyền, không lộ nội dung |
| D2 | Có hạn chế đang hiệu lực áp dụng cho yêu cầu | Từ chối phần bị hạn chế; không dùng bản tóm tắt để thay thế nội dung bị chặn |
| D3 | `p1` chưa hiệu lực, hết hạn, đã thu hồi hoặc không còn phân công | Từ chối dù trước đó từng mở được cùng đường dẫn |
| D4 | Chủ thể hợp lệ nhưng tài nguyên/hành động không thuộc `p1` | Từ chối yêu cầu ngoài phạm vi; muốn bổ sung phải lập yêu cầu xét riêng |
| D5 | Mọi điều kiện hợp lệ; đọc đúng dữ liệu trong `p1` | Trả đúng trường và tài liệu đã duyệt, ghi dấu vết cho phép |
| D6 | Mọi điều kiện hợp lệ; cập nhật trạng thái hoặc nộp đầu ra đúng nhiệm vụ | Tiếp nhận theo luồng được duyệt, ghi dấu vết; không trao quyền phát hành hoặc hoàn tiền |

| Ca Given–When–Then | Đầu ra quan sát được |
|---|---|
| **Given** `p1` đã duyệt nhưng chưa bắt đầu phân công; **When** `TH-B-DEMO-01` mở yêu cầu; **Then** chưa cho đọc | Chứng minh phê duyệt không đồng nghĩa hiệu lực |
| **Given** phân công đã bắt đầu và `p1` còn hiệu lực; **When** tài khoản này mở `CD-A-077`; **Then** chỉ thấy tập dữ liệu đọc đã chốt | Không kèm lượt khám khác hoặc chứng từ |
| **Given** cùng vai trò nhưng `TH-B-DEMO-02` chưa được giao; **When** mở cùng đường dẫn; **Then** từ chối | Đường dẫn không chuyển giao quyền |
| **Given** `TH-B-DEMO-01` được đọc; **When** yêu cầu xuất hoặc mở kết quả cũ ngoài danh sách; **Then** từ chối và hướng yêu cầu xét riêng | Không suy rộng quyền theo người bệnh |
| **Given** nhiệm vụ đã hoàn tất hoặc `p1` đã bị thu hồi; **When** phiên đang mở yêu cầu thêm dữ liệu; **Then** từ chối theo D3 | Không tiếp tục trả dữ liệu chỉ vì phiên đã mở trước đó |

**Đầu-cuối:** A lập yêu cầu → người duyệt chốt `p1` → bắt đầu phân công → B đọc đúng phần được giao, cập nhật trạng thái và nộp đầu ra → đơn vị phát hành xử lý theo thẩm quyền riêng → kết thúc nhiệm vụ làm hết hiệu lực phạm vi → đối chiếu dấu vết của A và B bằng cùng tham chiếu yêu cầu. Nguồn phát hành chịu trách nhiệm phiên bản kết quả; không đổi chủ thể chịu trách nhiệm chỉ vì đầu ra được nộp tại B.

**Nhánh ngoại lệ:** nếu nhiệm vụ chưa xong nhưng có quyết định thu hồi có hiệu lực, dừng truy cập mới và chuyển việc cho đầu mối điều phối được phép. Không lập tài khoản dùng chung, gửi tệp qua kênh khác hoặc tự cấp phạm vi thay thế. Nếu đã có bản sao từ một quyết định khác trước đó, ghi nhận để xử lý theo chính sách bản sao; không tuyên bố rằng thu hồi đã xóa được bản ấy.

### 11.3 Vì sao chọn thiết kế này?

1. **Tách người bệnh khỏi tài nguyên:** mã `NB-DEMO-041` giúp liên kết đúng người, nhưng danh sách tài nguyên mới xác định phần được đọc. Nhờ đó, gộp định danh không tự đưa lịch sử A vào phạm vi B.
2. **Tách vai trò khỏi phân công:** hai tài khoản cùng vai trò nhận kết quả khác nhau vì chỉ một người được giao nhiệm vụ, tránh cấp quyền cả chi nhánh.
3. **Tách hành động đọc, nộp và phát hành:** B thực hiện nhiệm vụ mà không được tự sửa kết quả nguồn, hoàn tiền hoặc xuất hồ sơ. Mỗi thẩm quyền có đầu mối riêng để đối chiếu.
4. **Dùng điều kiện kết thúc và phiên bản phạm vi:** có thể kiểm tra tại sao một lần mở trước được phép nhưng lần sau bị từ chối; thay đổi phạm vi không sửa ngược bằng chứng của lần truy cập cũ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Tra được mã chung là cho mở toàn bộ hồ sơ A | Đồng nhất nhận diện với quyền nội dung, làm lộ dữ liệu không cần cho tiếp nhận B | **Sai:** mã chung → toàn hồ sơ. **Đúng:** chỉ hiện phần nhận diện được duyệt; mở từng tài nguyên phải khớp nhiệm vụ và phạm vi |
| Cấp cùng một quyền cho mọi nhân viên B có cùng vai trò | Bỏ qua phân công, khiến người ngoài nhóm thực hiện cũng xem được chỉ định | Bổ sung điều kiện được giao `CD-A-077`; nghiệm thu bằng hai tài khoản cùng vai trò nhưng khác phân công |
| Chặn nút tải nhưng vẫn cho xuất qua chức năng khác | Coi ẩn giao diện là kiểm soát quyền; người chỉ được đọc vẫn nhận bản sao ngoài phạm vi | Liệt kê và kiểm tra riêng đọc, xem trước, tệp, in, xuất, thông báo; áp dụng chính sách tương ứng ở từng chức năng, không chỉ ở nút bấm |
| Gộp hồ sơ bằng phép hợp tất cả quyền cũ | Nhầm hợp nhất định danh với hợp nhất thẩm quyền, làm người ở B nhận thêm quyền tại A | Giữ mã và nguồn cũ; đánh giá lại từng tài nguyên, giữ hạn chế đang hiệu lực; thử tài khoản B trước và sau gộp để chứng minh không tăng quyền |
| Thu hồi chỉ có tác dụng khi đăng nhập lại | Chỉ xét quyền lúc vào hệ thống, khiến phiên cũ tiếp tục nhận dữ liệu mới | Kiểm tra hiệu lực trên yêu cầu mới, kể cả từ phiên đang mở; xử lý bản lưu tạm theo chính sách và quản lý bản sao đã xuất bằng luồng riêng |
| Hủy dịch vụ thì ghi hoàn 600.000 đồng cho người bệnh | Lẫn phần người bệnh đã trả với 400.000 đồng dự kiến bảo hiểm; sai nghĩa vụ hoàn và đối chiếu | Ghi phải hoàn 200.000 đồng đã thu; rút đề nghị 400.000 đồng chưa được chấp nhận; chỉ chuyển sang “đã hoàn” khi giao dịch được xác nhận |
| Ghi đè v1 và báo nội dung v2 cho mọi người từng nhận | Mất lịch sử; danh sách người nhận cũ không phản ánh quyền hiện tại | Lưu v2 thay thế v1, lý do và phê duyệt; chỉ gửi thông báo tối thiểu tới người còn quyền và nhiệm vụ, không kèm nội dung kết quả |

## Bài thực hành

Các bài dưới đây là **những lần diễn tập độc lập**, mỗi bài bắt đầu lại từ dữ kiện đã nêu; không cộng dồn trạng thái thu hồi, hủy hoặc điều chỉnh giữa các bài. Chỉ dùng tài khoản, mã và nội dung tổng hợp.

1. **Tối thiểu hóa cho tiếp nhận.** Đầu vào: tiếp nhận B đã tra được `NB-DEMO-041`, đang chuẩn bị `LH-B-019`, chỉ có quyền nhận diện và xử lý lịch B; người này yêu cầu tải toàn bộ hồ sơ A. Đầu ra: bảng gồm dữ liệu được dùng, dữ liệu loại bỏ, hành động được phép, đầu mối phê duyệt khi cần bổ sung và dấu vết cần ghi. Viết một tiêu chí chứng minh vẫn đặt/tiếp nhận được ở B mà không tải hồ sơ A.

2. **Yêu cầu ngoài danh sách.** Đầu vào: `TH-B-DEMO-01` được giao `CD-A-077`, `PV-AB-014/p1` đang hiệu lực như sản phẩm mẫu; người này muốn xem kết quả thuộc một lượt khám khác, không nằm trong danh sách. Đầu ra: quyết định hiện tại, nội dung tối thiểu của yêu cầu bổ sung, người duyệt theo chính sách mẫu và một ca Given–When–Then trong thời gian chờ duyệt. Không giả định yêu cầu bổ sung chắc chắn được chấp thuận.

3. **Hủy dịch vụ và hoàn tiền đúng phần.** Đầu vào: `DV-DEMO-210` giá trị 600.000 đồng, người bệnh đã trả 200.000 đồng tại A, 400.000 đồng mới dự kiến bảo hiểm; hủy đã được duyệt trước thực hiện và chính sách giả lập cho hoàn đủ tiền thực thu. Thu ngân B đề nghị hoàn toàn bộ 600.000 đồng; yêu cầu điều chỉnh có thể gửi lặp. Đầu ra: bảng trước/sau hủy của từng phần tiền, phân biệt “phải hoàn” và “đã hoàn”, trách nhiệm của A/B, dữ liệu tối thiểu chia sẻ và quy tắc chống tạo hai khoản hoàn.

4. **Gộp định danh cùng thời điểm thu hồi.** Đầu vào: sau xác minh, `HS-B-882` được phê duyệt liên kết với `NB-DEMO-041`; tài khoản B trước đó chỉ có quyền tại B và phạm vi riêng `PV-AB-014`. Khi màn hình đang mở, phạm vi này bị thu hồi có hiệu lực. Đầu ra: hai tiêu chí Given–When–Then, một cho việc gộp không tăng quyền và một cho yêu cầu mới sau thu hồi; liệt kê dấu vết liên kết và thu hồi, cùng cách xử lý bản sao có thể đã xuất hợp lệ theo quyết định khác.

5. **Đặt lịch đồng thời không lộ nội dung.** Đầu vào: hai yêu cầu xác nhận lịch của cùng `NB-DEMO-041` tại A và B có khung `T1` giao nhau. Chính sách giả lập chặn xác nhận lịch thứ hai khi đã có lịch đang chiếm chỗ; không tự hủy lịch trước. Hai biểu mẫu đều được mở trước lúc một lịch được lưu; người đặt ở A không có quyền xem chi tiết B. Đầu ra: thứ tự kiểm tra khi lưu, kết quả nếu B xác nhận trước, thông báo tối thiểu cho A và hai tiêu chí nghiệm thu cho xung đột/không lộ dữ liệu. Xử lý thêm biến thể `HS-B-882` chưa xác minh liên kết: được và không được kết luận điều gì?

6. **Điều chỉnh kết quả đã chia sẻ.** Đầu vào: `KQ-A-077-v1` đã phát hành; đơn vị nguồn có phê duyệt phát hành v2 thay v1. Nhóm nhận giả lập N1 còn quyền và nhiệm vụ, N2 đã bị thu hồi; có một bản in v1 được tạo hợp lệ trước đó. Đầu ra: bảng phiên bản trước/sau, bảng người nhận thông báo, nội dung thông báo không chứa kết quả và ba tiêu chí nghiệm thu về bản hiện hành, nhóm hết quyền, dấu vết/bản in cũ. Không mô tả nội dung chuyên môn của điều chỉnh.

## Câu hỏi tự kiểm tra

1. Vì sao cùng định danh toàn mạng lưới chưa đủ để mở hồ sơ ở chi nhánh khác?
2. Đã phê duyệt phạm vi nhưng chưa bắt đầu nhiệm vụ có giống “đang hiệu lực” không? Vì sao?
3. Khi không xác định được nhiệm vụ, vì sao không nên trả một bản tóm tắt hồ sơ thay cho từ chối?
4. Khác biệt giữa nhật ký truy cập và lịch sử phiên bản kết quả là gì? Vì sao cần cả hai?
5. Quyền lợi bảo hiểm dự kiến có chứng minh bên bảo hiểm đã trả tiền hoặc đã chấp nhận chi trả không?
6. Thu hồi quyền có thể cam kết lấy lại mọi bản giấy và tệp đã tải trước đó không? Cần chốt thêm quy trình nào?

## Đáp án gợi ý

<details>
<summary>Đáp án 6 bài thực hành</summary>

1. **Tiếp nhận:** được dùng thuộc tính đối chiếu đã duyệt, mã chung và dữ liệu `LH-B-019`; được tra cứu tối thiểu, tạo/cập nhật lịch B theo quyền. Loại toàn bộ lịch sử, lượt khám, kết quả A và hành động tải. Nếu thật sự cần thêm, lập yêu cầu có tài nguyên, mục đích, hành động và thời hạn để người quản lý dữ liệu/quyền có thẩm quyền xét, không tự mở rộng. Dấu vết ghi chủ thể, nhiệm vụ, hành động, kết quả và phạm vi, không chép nội dung hồ sơ. Tiêu chí: **Given** chỉ có quyền tiếp nhận B, **When** chọn định danh đã xác minh và lưu lịch B hợp lệ, **Then** lịch được xử lý mà không mở/tải nội dung A. Có lịch hẹn chỉ chứng minh nhiệm vụ tiếp nhận, không phải quyền tải lịch sử.

2. **Ngoài danh sách:** từ chối truy cập kết quả đó theo D4. Yêu cầu bổ sung phải nêu tài nguyên cụ thể, nhiệm vụ liên quan, mục đích, phần dữ liệu cần, hành động và điều kiện kết thúc; gửi người duyệt có thẩm quyền riêng, không để người yêu cầu tự duyệt. **Given** đề nghị đang chờ, **When** mở kết quả ngoài `p1`, **Then** không trả nội dung và ghi dấu vết từ chối, trong khi phần công việc còn hợp lệ của `p1` không tự mất quyền. Vì quyền theo chỉ định không phải quyền theo toàn bộ người bệnh, quyết định mới phải được xét độc lập.

3. **Tài chính:** trước hủy có giá trị 600.000 đồng, thực thu người bệnh 200.000 đồng và đề nghị bảo hiểm dự kiến 400.000 đồng, chưa có khoản bảo hiểm nhận về trong dữ kiện. Sau hủy được duyệt, phần dịch vụ hủy cần điều chỉnh giảm tương ứng 600.000 đồng; phát sinh nghĩa vụ hoàn 200.000 đồng, đồng thời rút đề nghị 400.000 đồng. Khi chưa xác nhận giao dịch hoàn thì trạng thái là “phải hoàn”; sau xác nhận mới là “đã hoàn 200.000 đồng”. A giữ trách nhiệm chứng từ đã thu, người có thẩm quyền ở A duyệt/xác nhận hoàn; B dừng nhiệm vụ thực hiện và đối chiếu trạng thái, không tự có quyền hoàn tại A. Chỉ chia sẻ mã dịch vụ, mã chứng từ/điều chỉnh, số tiền từng phần và trạng thái cần thiết. Dùng cùng mã giao dịch điều chỉnh để yêu cầu gửi lặp chỉ trả lại trạng thái cũ, không tạo khoản hoàn mới. Không hoàn 600.000 đồng vì phần dự kiến không phải tiền đã nhận.

4. **Gộp và thu hồi:** (a) **Given** liên kết đã được duyệt, **When** hoàn tất gộp, **Then** tài khoản B vẫn chỉ mở tài nguyên đúng nhiệm vụ/phạm vi, giữ mã nguồn và liên kết chứng từ; không nhận toàn bộ quyền A. (b) **Given** thu hồi đã hiệu lực, **When** phiên đang mở hoặc đường dẫn cũ yêu cầu thêm dữ liệu theo `PV-AB-014`, **Then** từ chối và không gửi nội dung qua thông báo. Nhật ký gộp lưu mã trước/sau, người duyệt, thời điểm, tham chiếu xác minh; nhật ký thu hồi lưu phạm vi/phiên bản, người quyết định, thời điểm hiệu lực và kết quả các yêu cầu mới. Nếu có bản sao hợp lệ từ quyết định khác, xử lý theo chính sách bản sao và kiểm tra phạm vi còn hiệu lực của quyết định đó, không giả định đã xóa được bản sao. Liên kết đúng người và cho phép truy cập là hai quyết định khác nhau.

5. **Lịch đồng thời:** tại lần xác nhận lưu phải đánh giá định danh đã xác minh, các lịch đang chiếm chỗ và quan hệ giao nhau; quyết định lưu và kiểm tra phải bảo đảm không cùng xác nhận trái quy tắc khi thao tác đồng thời. Nếu B đã được xác nhận, yêu cầu A bị chặn xác nhận và đi theo luồng điều phối, không tự hủy B. Thông báo mẫu: “Không thể xác nhận khung đã chọn; vui lòng chọn khung khác hoặc liên hệ đầu mối điều phối được phép.” Không kèm mã lịch B, dịch vụ hay lịch sử ngoài quyền. Ca 1: **Given** B đã chiếm khung, **When** A xác nhận, **Then** không tạo thêm lịch được xác nhận tại khung giao nhau. Ca 2: **Given** A không có quyền nội dung B, **When** xảy ra xung đột, **Then** màn hình/thông báo chỉ trả tín hiệu tối thiểu. Với hồ sơ ứng viên chưa liên kết, chỉ được kết luận đã kiểm tra các liên kết đã xác minh, không khẳng định đã loại trừ mọi xung đột của người đó; chuyển xác minh cho đúng đầu mối.

6. **Phiên bản:** trước điều chỉnh v1 hiện hành; sau phát hành v2, v2 hiện hành và có quan hệ thay thế v1, còn v1 được giữ với trạng thái không hiện hành và quyền lịch sử riêng. N1 nhận thông báo tối thiểu sau khi kiểm tra lại quyền; N2 không nhận lại nội dung hay quyền cũ. Mẫu cho N1: “Tài nguyên thuộc nhiệm vụ được giao đã có phiên bản cập nhật. Vui lòng mở trong hệ thống để đối chiếu bản hiện hành.” Thông báo không chứa kết quả; mở liên kết vẫn phải kiểm tra quyền. Ba tiêu chí: người có quyền thấy v2 và tham chiếu thay thế; người hết quyền không đọc được v2 hoặc nhận nội dung; v1, lý do/người duyệt/thời điểm được giữ, bản in v1 có mã phiên bản và đi theo quy trình đối chiếu bản cũ. Không coi bản in tự biến thành v2 và không tự sửa viện phí chỉ vì kết quả điều chỉnh.

</details>

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. Định danh giúp xác định và liên kết đúng người; quyền nội dung còn cần nhiệm vụ, tài nguyên, hành động, hạn chế và thời hạn. Cùng người không có nghĩa mọi chi nhánh đều có cùng nhu cầu sử dụng lịch sử.
2. Không. Phê duyệt là quyết định đã có, còn hiệu lực có thể phụ thuộc lúc bắt đầu phân công và điều kiện khác; cho đọc ngay khi chưa bắt đầu sẽ mở quyền sớm hơn phạm vi đã chốt.
3. Không xác định được nhiệm vụ thì chưa chứng minh nhu cầu sử dụng. Bản tóm tắt vẫn có thể tiết lộ dữ liệu hoặc sự tồn tại của nội dung bị hạn chế; cần từ chối an toàn và chuyển luồng xét quyền.
4. Nhật ký ghi ai truy cập/thao tác gì, khi nào và theo quyết định nào; lịch sử phiên bản ghi nội dung đã được tạo/điều chỉnh, phiên bản thay thế và nguồn chịu trách nhiệm. Chỉ có một loại sẽ thiếu bằng chứng về sử dụng hoặc về biến đổi dữ liệu.
5. Không. Dự kiến, đang đối chiếu, được chấp nhận và đã nhận tiền là các trạng thái khác nhau; phải kiểm tra trạng thái cùng chứng từ thay vì suy từ quyền xem dữ liệu.
6. Không. Thu hồi ngăn truy cập mới theo hiệu lực nhưng không bảo đảm thu lại mọi bản sao cũ. Cần chốt điều kiện xuất, quản lý bản in/tệp, thời hạn và trách nhiệm xử lý bản sao, cùng cách đối chiếu khi có phiên bản mới.

</details>

## Checklist trước khi xuất bản

- [ ] Tách được mã chung, hồ sơ chi nhánh, lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ; liên kết không tự cấp quyền.
- [ ] Mỗi phạm vi có nguồn, bên nhận, người duyệt, nhiệm vụ, tài nguyên/trường, hành động và điều kiện bắt đầu/kết thúc rõ ràng.
- [ ] Hai tài khoản cùng vai trò nhưng khác phân công nhận đúng kết quả cho phép/từ chối; không có quyền chung mặc định cho cả chi nhánh.
- [ ] Đọc, tìm kiếm, xem trước, tệp, in, xuất và thông báo đều được kiểm tra đúng phạm vi; từ chối không lộ nội dung ngoài quyền.
- [ ] Đặt lịch đồng thời được kiểm tra lại lúc xác nhận lưu; tín hiệu xung đột không tiết lộ chi tiết lịch của chi nhánh ngoài quyền.
- [ ] Gộp hồ sơ giữ mã/nguồn/liên kết chứng từ, không hợp các quyền; có ca kiểm tra gộp sai và xử lý phân tách được phê duyệt.
- [ ] Thu hồi có ca thử từ phiên đang mở và đường dẫn cũ; yêu cầu mới bị chặn theo hiệu lực, bản sao cũ có quy trình riêng.
- [ ] Ca hủy dịch vụ phân biệt giá trị dịch vụ, tiền thực thu, nghĩa vụ hoàn và phần bảo hiểm dự kiến; gửi lặp không sinh hoàn trùng.
- [ ] Ca điều chỉnh kết quả giữ v1/v2, người duyệt, lý do và thời điểm; chỉ người còn quyền/nhiệm vụ nhận thông báo tối thiểu.
- [ ] Nhật ký đủ đối chiếu chủ thể, tài nguyên, hành động, thời điểm, quyết định và phiên bản phạm vi; không chứa nội dung kết quả hoặc bí mật xác thực dư thừa.
- [ ] Nguồn không sẵn sàng, dữ liệu trễ và chưa đủ quyền được xử lý đúng ngữ cảnh mà không lộ dữ liệu; không ghi nhận đã đồng bộ khi chưa xác nhận.
- [ ] Kiểm thử chỉ dùng dữ liệu tổng hợp; chia sẻ với bên bảo hiểm ngoài mạng lưới được xét ở luồng riêng, không kế thừa quyền nội bộ A–B.

## 12. Kết luận

Liên thông giữa các chi nhánh tốt là giúp công việc tiếp tục với **đúng người, đúng nhiệm vụ, đúng phần dữ liệu và đúng thời hạn**, không phải gom tất cả hồ sơ vào một nơi rồi cho mọi người cùng xem. BA cần giữ riêng định danh, hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ; đồng thời mô tả được các liên kết giữa chúng.

Ba phép thử nhanh cho một thiết kế là: gộp định danh có vô tình mở rộng quyền không; thu hồi có chặn được truy cập mới không; và điều chỉnh nghiệp vụ có giữ được nguồn gốc, phiên bản cùng phần viện phí từng bên chịu không. Nếu chưa trả lời được, phạm vi chia sẻ vẫn chưa đủ rõ để nghiệm thu.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng để đối chiếu khái niệm trao đổi và bảo vệ dữ liệu y tế, không thay thế chính sách của cơ sở hoặc xác nhận nghĩa vụ pháp lý. Mã phạm vi và quy tắc cụ thể trong bài là giả lập, không phải cấu trúc FHIR bắt buộc.

1. [HL7 FHIR R5 — Security](https://hl7.org/fhir/R5/security.html). Tra cứu phân biệt xác thực, quyết định truy cập và nhật ký; FHIR không tự là một giao thức bảo mật hoặc cấp quyền cho mọi bên trong mạng lưới.
2. [HL7 FHIR R5 — Consent](https://hl7.org/fhir/R5/consent.html). Tra cứu cách biểu diễn lựa chọn về người nhận, hành động, mục đích và khoảng hiệu lực; bản ghi lựa chọn không tự thay thế cơ chế thực thi quyền.
3. [HL7 FHIR R5 — AuditEvent](https://hl7.org/fhir/R5/auditevent.html). Tra cứu thông tin chủ thể, đối tượng, thời điểm, mục đích và kết quả sự kiện để đối chiếu truy cập; phân biệt dấu vết sử dụng dữ liệu với nguồn gốc tạo/điều chỉnh nội dung.
