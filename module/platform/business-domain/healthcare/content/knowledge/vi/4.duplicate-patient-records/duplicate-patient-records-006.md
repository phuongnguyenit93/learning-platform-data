# Phê duyệt gộp hồ sơ và khóa thay đổi trong thời gian xử lý

> **Trọng tâm bài học:** Phê duyệt gộp là chấp thuận một phương án định danh có hồ sơ nguồn, hồ sơ chính và phiên bản cụ thể, không phải cho phép hợp nhất mọi giao dịch. **Nguyên tắc cốt lõi:** Khóa đúng dữ liệu làm căn cứ quyết định, duy trì công việc hợp lệ theo quyền và chỉ công bố hoàn tất sau khi đã đối chiếu nguồn gốc cùng nghĩa vụ tài chính.

## Mục tiêu học tập

- Phân biệt tác động của gộp định danh với xử lý lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ viện phí.
- Lập đề nghị gộp xác định được căn cứ cùng người, nguồn, hồ sơ chính và phiên bản phải được duyệt.
- Thiết kế ma trận quyền và phạm vi khóa để ngăn thay đổi cạnh tranh nhưng không chặn mọi hoạt động đang diễn ra.
- Xử lý khóa hết hạn, thay đổi định danh ưu tiên và thực hiện gián đoạn bằng trạng thái, trách nhiệm và bằng chứng rõ ràng.
- Kiểm chứng dữ liệu giả lập trước/sau gộp, bao gồm số tiền từng bên chịu, giao dịch phát sinh và lịch sử điều chỉnh kết quả.

## 1. Bài toán nghiệp vụ và phạm vi

Hai hồ sơ người bệnh có thông tin giống nhau chưa đủ để kết luận chúng thuộc cùng một người. Ngược lại, hai hồ sơ của cùng một người có thể khác số điện thoại, giấy tờ hoặc cách ghi họ tên. Vì vậy, gộp hồ sơ không phải thao tác chọn hai dòng rồi xóa một dòng. Đây là quyết định định danh có phê duyệt, tác động đến cách tra cứu lịch sử khám và liên kết những giao dịch đã phát sinh.

Trong chương **Trùng hồ sơ**, bài này tập trung vào hai câu hỏi:

1. Ai được đề nghị, xác minh, phê duyệt và thực hiện gộp hồ sơ? Quyết định dựa trên phiên bản dữ liệu nào?
2. Từ lúc chốt dữ liệu đến lúc hoàn tất gộp, thay đổi nào phải khóa, thay đổi nào vẫn được phép và xử lý ngoại lệ ra sao?

Phạm vi là vận hành cơ sở y tế: đặt lịch, tiếp nhận, quản lý lượt khám, chỉ định, trả kết quả, cấp phát thuốc, viện phí và đối chiếu quyền lợi bảo hiểm. Bài không hướng dẫn chẩn đoán, điều trị hoặc quyết định chuyên môn y tế. Các mã, tên, số tiền, vai trò và thời hạn trong ví dụ đều là dữ liệu giả lập. Ma trận quyền và thời hạn khóa là thiết kế minh họa của cơ sở giả định, không phải quy định áp dụng chung cho mọi cơ sở.

## 2. Phân biệt đối tượng trước khi quyết định gộp

Trong bài, **hồ sơ người bệnh** là bản ghi định danh ở mức cơ sở: mã người bệnh, thông tin nhận diện và các liên kết phục vụ tra cứu. Nó không đồng nghĩa với một lượt khám, một bệnh án hay toàn bộ tài liệu chuyên môn của người đó.

| Đối tượng | Ý nghĩa trong xử lý gộp | Điều không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Hai bản ghi được xem xét có thuộc cùng một người hay không; chọn hồ sơ chính để tiếp tục sử dụng | Trùng họ tên, ngày sinh hoặc điện thoại không tự chứng minh cùng người |
| Lịch hẹn | Cam kết hoặc yêu cầu phục vụ tại thời điểm nhất định, có trạng thái riêng | Hai lịch hẹn nằm dưới cùng hồ sơ chính không có nghĩa được tự hủy một lịch |
| Lượt khám | Một lần tiếp nhận và thực hiện quy trình khám, gắn với cơ sở, thời điểm và người thực hiện | Hai lượt khám gần nhau không trở thành một lượt khám sau khi gộp |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ trong một lượt khám | Hai chỉ định cùng loại không mặc nhiên là chỉ định trùng cần xóa |
| Kết quả | Bản ghi kết quả của một chỉ định, có trạng thái, người xác nhận và phiên bản | Gộp định danh không cho phép chọn một kết quả để ghi đè kết quả khác |
| Cấp phát thuốc | Giao dịch cấp phát có chứng từ, số lượng và trạng thái xử lý riêng | Không gộp số lượng, hủy cấp phát hoặc thay đổi nội dung chỉ vì hồ sơ đã gộp |
| Viện phí, thu tiền, hoàn tiền | Các nghĩa vụ và giao dịch tài chính thuộc dịch vụ, lượt khám, hóa đơn cụ thể | Gộp không đồng nghĩa xóa nợ, bù trừ, hoàn tiền hoặc hủy dịch vụ |
| Quyền lợi bảo hiểm | Thông tin được xác minh theo người, thời điểm, lượt khám và phạm vi quyền lợi | Không lấy quyền lợi của một lượt khám áp sang mọi lượt khám của hồ sơ chính |

### 2.1. Mô hình gộp dùng trong bài

Cơ sở giả định sử dụng **liên kết về hồ sơ chính nhưng giữ nguồn gốc**:

- Hồ sơ chính vẫn được sử dụng cho giao dịch mới sau thời điểm chuyển đổi.
- Mã hồ sơ nguồn không bị xóa; nó trở thành mã đã gộp, tra cứu được và dẫn về hồ sơ chính.
- Lượt khám, chỉ định, kết quả và chứng từ cũ giữ mã nguồn gốc cùng liên kết đối tượng ban đầu. Khi tra cứu theo hồ sơ chính, hệ thống tổng hợp qua quan hệ gộp đã được công bố.
- Màn hình phải phân biệt dữ liệu gốc thuộc hồ sơ nào, lượt khám nào. Không chỉ đổi tên hiển thị rồi che mất nguồn gốc.
- Giao dịch mới phát sinh hợp lệ trong lúc xử lý được ghi nhận, đối chiếu ở bước hoàn tất và vẫn có thể truy vết về nơi phát sinh.

Đây là một lựa chọn thiết kế để diễn giải quy tắc nghiệp vụ. Nếu hệ thống thực tế chuyển liên kết vật lý sang hồ sơ chính, BA vẫn phải yêu cầu giữ dấu vết trước/sau, kiểm tra đầy đủ và có phương án phục hồi nhất quán. Không được coi việc đổi mã liên kết hàng loạt là đủ bằng chứng gộp thành công.

Khi đối chiếu chuẩn trao đổi dữ liệu, tra phần liên kết hồ sơ trùng và ý nghĩa `replaced-by`/`replaces` trong [HL7 FHIR R5 Patient](https://hl7.org/fhir/R5/patient.html). Chuẩn này hỗ trợ diễn giải quan hệ giữa các bản ghi; không tự xác lập người có thẩm quyền duyệt, thời hạn khóa hay nghĩa vụ tài chính của cơ sở giả định.

## 3. Phê duyệt một quyết định cụ thể, không phê duyệt một nhãn “trùng”

### 3.1. Nội dung tối thiểu của đề nghị

Một đề nghị gộp cần có mã riêng, độc lập với mã người bệnh. Hồ sơ đề nghị phải trả lời được các nội dung sau:

| Nhóm thông tin | Nội dung cần lưu |
|---|---|
| Định danh đề nghị | Mã đề nghị, phiên bản, người lập, thời điểm lập, cơ sở chịu trách nhiệm |
| Đối tượng | Các mã nguồn, mã hồ sơ chính dự kiến và lý do chọn hồ sơ chính |
| Căn cứ cùng người | Các thuộc tính đã đối chiếu, nguồn xác minh được phép sử dụng, người xác minh, thời điểm và mâu thuẫn còn tồn tại |
| Dữ liệu giữ lại | Giá trị nhận diện được chọn, giá trị cũ cần lưu lịch sử, trường chưa được phép kết luận |
| Phạm vi tác động | Liên kết tra cứu sẽ đổi; các lượt khám đang mở, lịch hẹn, dịch vụ đang thực hiện, chứng từ và yêu cầu đối soát liên quan |
| Phần không thuộc quyết định | Không gộp lượt khám, không sửa kết quả, không hủy dịch vụ, không chuyển quyền lợi hoặc điều chỉnh viện phí |
| Kiểm soát xử lý | Người phê duyệt hợp lệ, điều kiện khóa, phiên bản được khóa, điều kiện dừng, cách xử lý khi không hoàn tất |
| Chấp thuận | Người quyết định, kết luận, lý do, thời điểm và đúng phiên bản đề nghị đã được duyệt |

Thông tin đối chiếu phải đủ để xác minh, nhưng không sao chép tràn lan dữ liệu nhạy cảm vào ghi chú gộp. Ví dụ, người phê duyệt định danh có thể cần biết có hai lượt khám với kết quả đã xác nhận, nhưng không mặc nhiên cần đọc nội dung kết quả.

### 3.2. Điều kiện đủ để đưa ra quyết định

Cơ sở phải định nghĩa bộ căn cứ phù hợp cho từng nhóm người bệnh và kênh tiếp nhận. Trong mô hình minh họa, một đề nghị chỉ được phê duyệt khi:

1. Người xác minh đã kết luận hai mã thuộc cùng một người, có căn cứ ghi nhận được. Điểm so khớp tự động chỉ là gợi ý.
2. Không còn mâu thuẫn nhận diện chưa được người có thẩm quyền giải quyết. Trường hợp chưa đủ căn cứ được chuyển bổ sung xác minh, không “gộp trước, sửa sau”.
3. Hồ sơ chính và các giá trị nhận diện sẽ giữ lại đã được chỉ rõ. Không mặc định hồ sơ cũ nhất, mới nhất hoặc có nhiều giao dịch hơn luôn đúng.
4. Không có yêu cầu gộp khác đang giữ quyền xử lý trên cùng hồ sơ, hoặc quan hệ gộp hiện có gây xung đột.
5. Các giao dịch đang mở đã có cách tiếp tục vận hành và cách kiểm tra liên kết sau gộp. Có lượt khám đang mở không tự động làm hồ sơ không thể gộp, nhưng cũng không được bỏ qua ảnh hưởng của nó.
6. Các trường quyết định nằm trong phạm vi khóa vẫn đúng phiên bản được trình duyệt.
7. Người phê duyệt có thẩm quyền với đúng cơ sở và phạm vi dữ liệu, không phải chính người đề nghị trong mô hình phân tách nhiệm vụ đang áp dụng.

Người bệnh cung cấp hoặc xác nhận thông tin không thay thế phê duyệt nội bộ. Ngược lại, phê duyệt nội bộ cũng không thay thế các yêu cầu về xác minh, đồng ý hoặc thông báo nếu quy trình áp dụng của cơ sở yêu cầu. BA cần làm rõ từng việc thay vì gom tất cả dưới một ô “đã đồng ý”.

### 3.3. Ma trận quyền minh họa

| Vai trò | Được thực hiện | Không được suy ra từ vai trò này |
|---|---|---|
| Nhân viên tiếp nhận | Phát hiện nghi trùng, lập đề nghị, bổ sung thông tin được phép truy cập | Tự duyệt đề nghị của mình, đọc toàn bộ kết quả, sửa chứng từ thu tiền |
| Nhân sự quản trị định danh | Xác minh căn cứ, đề xuất hồ sơ chính, rà soát mâu thuẫn, chuẩn bị phiên bản chốt | Tự thay đổi kết quả chuyên môn hoặc phân bổ viện phí |
| Người phê duyệt gộp | Chấp thuận hoặc từ chối đúng đề nghị và phiên bản trong phạm vi được giao | Phê duyệt hủy dịch vụ, hoàn tiền hoặc sửa kết quả chỉ bằng quyết định gộp |
| Đầu mối viện phí/bảo hiểm | Kiểm tra liên kết chứng từ, khoản thu, công nợ và quyền lợi theo từng lượt khám | Kết luận cùng người chỉ từ thông tin thanh toán; chuyển quyền lợi cho mọi lượt khám |
| Người thực hiện hoặc tiến trình được ủy quyền | Thực hiện phương án đã duyệt, kiểm tra và ghi nhận kết quả | Thay hồ sơ chính, thêm hồ sơ nguồn hoặc đổi giá trị nhận diện ngoài phương án đã duyệt |
| Nhân viên chuyên môn đang phụ trách lượt khám | Tiếp tục công việc trên lượt khám được phân quyền; thấy cảnh báo định danh cần thiết | Mở khóa gộp hoặc tự sửa bản ghi của lượt khám khác |
| Đầu mối xử lý ngoại lệ | Quyết định dừng, gia hạn hoặc cho phép thay đổi ưu tiên trong phạm vi được giao | Bỏ qua căn cứ định danh hoặc coi quyền mở khóa là quyền gộp |
| Kiểm tra, kiểm toán được phân quyền | Xem nhật ký và bằng chứng cần thiết | Sửa lịch sử quyết định hoặc mở rộng quyền xem nội dung chuyên môn |

Quyền được phê duyệt, quyền thực hiện và quyền đọc dữ liệu là ba quyền khác nhau. Tài khoản quản trị kỹ thuật cũng không mặc nhiên là người có thẩm quyền kết luận hai hồ sơ cùng một người. Trường hợp cơ sở nhỏ phải kiêm nhiệm, quy trình cần nêu rõ cơ chế phê duyệt thay thế và kiểm tra độc lập, không để ngoại lệ ngầm thành thông lệ.

## 4. Vòng đời đề nghị và hiệu lực của phê duyệt

Một vòng đời tham khảo:

```mermaid
flowchart TD
    A["Nháp"] --> B["Chờ xác minh"]
    B --> C{"Căn cứ đủ và lấy được khóa?"}
    C -->|Chưa đủ căn cứ| D["Cần bổ sung"]
    D --> B
    C -->|Đủ| E["Chờ phê duyệt trên phiên bản đã khóa"]
    E -->|Không chấp thuận| F["Từ chối và giải phóng khóa an toàn"]
    E -->|Duyệt đúng phạm vi và phiên bản| G["Đã duyệt, chờ thực hiện"]
    G --> H{"Quyền, phiên bản và khóa còn hợp lệ?"}
    H -->|Có| I["Đang gộp, chuẩn bị liên kết"]
    I --> J["Đang kiểm tra liên kết và phát sinh"]
    J -->|Đạt| K["Công bố, hoàn tất và giải phóng khóa"]
    H -->|Không| L["Tạm dừng, giao đầu mối xử lý"]
    I -->|Gián đoạn| L
    J -->|Không đạt| L
    L --> M{"Có thay đổi dở dang?"}
    M -->|Có| N["Cần phục hồi nhất quán"]
    N -->|Đã an toàn| B
    M -->|Không| B
    B -->|Rút trước thực hiện| O["Rút đề nghị, lưu dấu vết"]
    E -->|Rút trước thực hiện| O
    O --> P["Giải phóng khóa nếu có, kết thúc"]
```

Tên trạng thái có thể khác giữa các hệ thống, nhưng ý nghĩa phải phân biệt được. “Đã duyệt” chưa phải “đã gộp”; “đã ghi liên kết” chưa phải “đã kiểm tra hoàn tất”.

| Trạng thái/chuyển bước | Điều kiện chính | Trách nhiệm và bằng chứng |
|---|---|---|
| Nháp → Chờ xác minh | Đủ hai mã, lý do nghi trùng, người chịu trách nhiệm | Người lập gửi đề nghị; chưa đổi liên kết hay khóa toàn bộ giao dịch |
| Chờ xác minh → Chờ phê duyệt | Căn cứ đủ; lấy được khóa phạm vi cần bảo vệ; chụp phiên bản hiện hành | Người xác minh lưu kết luận, phạm vi và phiên bản khóa |
| Chờ phê duyệt → Đã duyệt | Người có thẩm quyền duyệt đúng bản chốt; khóa còn hiệu lực | Lưu quyết định gắn với mã đề nghị, phiên bản và đối tượng |
| Đã duyệt → Đang gộp | Kiểm tra lại quyền, phiên bản, hiệu lực khóa và không có điều kiện dừng | Người thực hiện xác nhận phương án không đổi |
| Đang gộp → Đang kiểm tra | Các thay đổi dự kiến được xử lý trong cơ chế đảm bảo nhất quán | Có kết quả từng nhóm liên kết và danh sách phát sinh trong thời gian xử lý |
| Đang kiểm tra → Hoàn tất | Tra cứu, nguồn gốc, giao dịch mở và tài chính đạt tiêu chí nghiệm thu | Công bố trạng thái cuối, ghi bằng chứng kiểm tra, giải phóng khóa |
| Bất kỳ bước chưa hoàn tất → Tạm dừng | Có dữ liệu định danh mới, khóa hết hạn, mất quyền hoặc lỗi chưa xác định | Ghi lý do, người xử lý tiếp, trạng thái công bố hiện còn an toàn |

Không nên giữ khóa trong suốt nhiều ngày chờ xác minh. Chỉ lấy khóa cần thiết khi đã sẵn sàng chốt dữ liệu để duyệt. Nếu phải chờ lâu, trả về bước thích hợp, giải phóng an toàn và lấy phiên bản mới khi tiếp tục.

### 4.1. Phê duyệt gắn với phiên bản

Ví dụ, quyết định duyệt `GOP-G006`, phiên bản `3`, chỉ có hiệu lực với:

- Nguồn `NB-G202`, đích `NB-G101`.
- Phiên bản định danh nguồn `4`, đích `7`.
- Bộ giá trị nhận diện dự kiến giữ lại và căn cứ xác minh được ghi trong phiên bản `3`.
- Cách duy trì nguồn gốc, phạm vi gộp và điều kiện vận hành đã nêu.

Nếu đổi hồ sơ chính sang một mã khác, thêm hồ sơ nguồn hoặc thay căn cứ nhận diện làm thay đổi kết luận, phải tạo phiên bản đề nghị mới và duyệt lại. Không sửa âm thầm bản đã duyệt.

Một kết quả mới được nhập hợp lệ cho lượt khám đang mở không nhất thiết làm mất hiệu lực kết luận định danh. Nó nằm ngoài bộ trường định danh đã khóa, nhưng phải được ghi nhận như phát sinh để đối chiếu liên kết trước khi hoàn tất. Ngược lại, một tài liệu mới cho thấy hai mã có thể thuộc hai người khác nhau phải dừng gộp ngay và chuyển xác minh lại.

### 4.2. Từ chối, hết hiệu lực và rút đề nghị

- **Từ chối** là quyết định không chấp thuận với lý do được lưu lại; không tự mở một đề nghị khác.
- **Cần bổ sung** giữ nguyên câu hỏi chưa giải quyết; người bổ sung không được xem đó là chấp thuận có điều kiện để bắt đầu gộp.
- **Hết hiệu lực** xảy ra theo điều kiện của cơ sở, như khóa không còn hiệu lực hoặc căn cứ quyết định bị thay đổi. Muốn tiếp tục phải kiểm tra lại và duyệt bản chốt mới.
- **Rút đề nghị** trước khi thực hiện có thể kết thúc luồng sau khi giải phóng khóa an toàn. Khi đã có thay đổi được công bố, không được dùng “rút” để che lịch sử; phải chuyển quy trình xử lý sai gộp.

## 5. Khóa thay đổi theo đối tượng, không khóa toàn bộ việc chăm sóc

### 5.1. Khóa bảo vệ điều gì?

Khóa trong bài là kiểm soát nghiệp vụ để tránh hai quyết định mâu thuẫn hoặc dữ liệu nền bị thay đổi giữa lúc duyệt và thực hiện. Nó không phải khóa tài khoản người bệnh, không phải thu hồi mọi quyền truy cập và không phải cấm cơ sở tiếp tục phục vụ.

Cần bảo vệ cả hồ sơ nguồn và hồ sơ chính. Chỉ khóa nguồn vẫn có thể làm bản chốt sai nếu hồ sơ chính bị đổi thông tin định danh hoặc tham gia một đề nghị gộp khác.

| Nhóm thao tác trong thời gian giữ khóa | Quy tắc minh họa | Lý do |
|---|---|---|
| Sửa các trường nhận diện dùng để kết luận cùng người | Chặn cập nhật thông thường; tiếp nhận yêu cầu bổ sung riêng | Tránh thay căn cứ sau khi người duyệt đã chốt |
| Đổi hồ sơ chính, mã liên kết gộp, trạng thái đã gộp | Chỉ tiến trình của đề nghị đang giữ quyền xử lý được thực hiện | Không để hai phương án tranh chấp cùng đối tượng |
| Mở đề nghị gộp cạnh tranh cho một trong hai mã | Có thể ghi nhận nhu cầu nhưng không được lấy khóa hoặc thực hiện đồng thời | Phải giải quyết theo thứ tự và kiểm tra lại quan hệ sau mỗi lần gộp |
| Xóa, vô hiệu hóa hồ sơ hoặc đổi liên kết đối tượng ngoài phương án | Không cho thực hiện trong phạm vi khóa | Tránh mất đối tượng hoặc thay phạm vi quyết định |
| Xem thông tin | Vẫn tuân theo quyền vốn có; hiển thị cảnh báo đang xử lý | Khóa không cấp thêm quyền đọc |
| Ghi nhận công việc trên lượt khám đang mở | Tiếp tục theo quyền chuyên môn và trạng thái của từng đối tượng | Không dùng khóa gộp làm lý do ngừng công việc hợp lệ |
| Đặt lịch hoặc mở lượt khám mới | Theo quy tắc tiếp nhận trong thời gian chuyển đổi, có ghi nhận phát sinh | Không tự hủy hoặc từ chối phục vụ chỉ vì có đề nghị gộp |
| Thu tiền, cấp phát hoặc trả kết quả | Theo quy trình riêng, giữ mã giao dịch gốc; kiểm tra liên kết khi kết thúc | Không chuyển quyền phê duyệt của những nghiệp vụ này sang người duyệt gộp |
| Hủy dịch vụ đã thu tiền, sửa kết quả đã xác nhận | Theo luồng phê duyệt riêng và giữ lịch sử | Gộp định danh không phải căn cứ để bỏ qua trạng thái và dấu vết |

### 5.2. Quy tắc tiếp nhận khi có phát sinh mới

Trong mô hình này, trước thời điểm công bố gộp, giao dịch mới vẫn được gắn với mã hợp lệ đang sử dụng, có đánh dấu phát sinh trong giai đoạn chuyển đổi. Sau thời điểm công bố, các giao dịch mới được dẫn về hồ sơ chính. Các liên kết gốc trước đó vẫn được giữ.

BA cần xác định một mốc chuyển đổi duy nhất và cách xử lý giao dịch đang nhập dở, thay vì để từng quầy tự chọn mã:

- Màn hình cho biết hồ sơ đang xử lý gộp, mã nào đang được sử dụng ở thời điểm hiện tại và đầu mối hỗ trợ.
- Khi lưu, hệ thống kiểm tra trạng thái hiện hành. Nếu đã chuyển đổi, người dùng được hướng dẫn lưu vào hồ sơ chính, không tạo thêm một hồ sơ chỉ để vượt khóa.
- Không mất thông tin đang nhập khi yêu cầu cần xác nhận lại mã người bệnh.
- Lượt khám đã mở không bị hợp nhất với lượt khám khác. Chỉ định và kết quả tiếp tục bám đúng lượt khám và quyền được giao.
- Nếu cần thay đổi định danh ưu tiên để phục vụ vận hành an toàn, chuyển ngoại lệ có người chịu trách nhiệm; không yêu cầu nhân viên chờ khóa hết hạn rồi tự sửa.

Phương án tiếp nhận phải được cơ sở chấp thuận và kiểm chứng. Nếu hệ thống chưa đảm bảo tiếp tục vận hành khi có lượt khám đang mở, quy trình phải chọn thời điểm xử lý phù hợp hoặc chuyển thủ công có kiểm soát, thay vì tuyên bố rằng mọi trường hợp đều có thể gộp ngay.

### 5.3. Thông tin của một khóa

Mỗi khóa cần thể hiện tối thiểu:

- Mã khóa và mã đề nghị sở hữu khóa.
- Hồ sơ nguồn, hồ sơ chính và nhóm trường/thao tác bị khóa.
- Thời điểm bắt đầu, thời điểm hết hiệu lực và điều kiện gia hạn.
- Người hoặc tiến trình chịu trách nhiệm; đầu mối xử lý khi bị gián đoạn.
- Phiên bản định danh đã chốt.
- Lý do giữ khóa, trạng thái đang chờ và bước tiếp theo.
- Sự kiện giải phóng, gia hạn hoặc chuyển sang xử lý ngoại lệ.

Ví dụ giả lập: khóa có hiệu lực mười phút khi chờ duyệt là một lựa chọn của tình huống, không phải thời hạn khuyến nghị cho mọi cơ sở. Thời hạn thực tế phải phù hợp với thời gian xử lý và khả năng hỗ trợ, đồng thời tránh treo hồ sơ không có người chịu trách nhiệm.

### 5.4. Gia hạn, hết hạn và mở khóa

Gia hạn không làm mới căn cứ phê duyệt một cách tự động. Người được phép gia hạn phải kiểm tra đề nghị còn hợp lệ, người xử lý còn trách nhiệm và chưa có thay đổi làm sai bản chốt. Mọi lần gia hạn đều có lý do, thời hạn mới và dấu vết.

Khi khóa hết hiệu lực:

1. Không bắt đầu hoặc tiếp tục công bố gộp theo quyền giữ khóa đã hết.
2. Xác định chưa thay đổi gì, đang có thay đổi tạm hay đã có thay đổi được công bố.
3. Nếu chưa có thay đổi được công bố, giữ trạng thái tra cứu cũ nhất quán và chuyển đề nghị về chờ kiểm tra lại.
4. Nếu đã có bước dở dang, chuyển đầu mối phục hồi nhất quán. Hết hạn không có nghĩa được để hai mã trong trạng thái liên kết nửa chừng rồi cho mọi người sửa tự do.
5. Chỉ giải phóng hạn chế khi đã xác định trạng thái an toàn. Muốn thử lại phải lấy quyền xử lý mới, đối chiếu dữ liệu hiện hành và xác nhận lại hiệu lực phê duyệt.

Việc đóng cửa sổ làm việc của nhân viên không phải bằng chứng hoàn tất, cũng không được khiến khóa tồn tại vô thời hạn. Danh sách khóa quá hạn cần có người nhận xử lý, thời gian tồn và lý do chưa giải quyết.

### 5.5. Thay đổi ưu tiên trong khi đang khóa

Một yêu cầu sửa thông tin nhận diện có thể quan trọng hơn việc tiếp tục gộp. Luồng ngoại lệ phải rõ:

```text
Nhận yêu cầu thay đổi ưu tiên
  → Người có thẩm quyền đánh giá
  → Dừng đề nghị gộp, xác nhận chưa có công bố dở dang
  → Cho phép thay đổi theo quyền của nghiệp vụ định danh
  → Ghi phiên bản mới và lý do
  → Hủy hiệu lực bản chốt/phê duyệt cũ bị ảnh hưởng
  → Xác minh và phê duyệt lại nếu vẫn cần gộp
```

Không cho phép “mở khóa vài phút rồi dùng lại phê duyệt cũ”. Nếu thay đổi không ảnh hưởng căn cứ định danh, quy trình vẫn phải ghi nhận đánh giá đó; người thực hiện không tự quyết bỏ qua khác biệt.

## 6. Sản phẩm mẫu: một đề nghị gộp đã có giao dịch

### 6.1. Dữ liệu giả lập

Cơ sở `CS-GIA-LAP` phát hiện hai mã của người bệnh giả lập **Lê An Minh**:

| Dữ kiện | Hồ sơ `NB-G101` | Hồ sơ `NB-G202` |
|---|---|---|
| Phiên bản định danh trước chốt | 7 | 4 |
| Thông tin đối chiếu | Họ tên và ngày sinh giả lập đã đối chiếu | Cùng họ tên và ngày sinh; điện thoại cũ khác |
| Bằng chứng xác minh | Tài liệu thử nghiệm `XM-01`, đã được đầu mối định danh kiểm tra | Tài liệu thử nghiệm `XM-02` xác nhận cùng người với `XM-01` |
| Lượt khám | `LK-G301`, đang mở | `LK-G302`, đã kết thúc |
| Lịch hẹn | `LH-G401`, 09:00 ngày D+1 tại bàn tiếp nhận A | `LH-G402`, cùng khung giờ tại bàn tiếp nhận A |
| Dịch vụ/kết quả | `CD-G501`, đang chờ kết quả | `CD-G502`, kết quả `KQ-G602` đã xác nhận, phiên bản 1 |
| Tài chính | Hóa đơn `VP-G701` | Hóa đơn `VP-G702`; dịch vụ liên quan đã thu đủ tiền |

Các tài liệu `XM-01`, `XM-02` là tên bằng chứng trong bộ dữ liệu giả, không phải giấy tờ thực tế. Kết luận cùng người đã được nhân sự định danh ghi nhận; không suy ra chỉ từ họ tên và ngày sinh.

Đề nghị `GOP-G006`, phiên bản `3`, chọn `NB-G101` làm hồ sơ chính vì thông tin nhận diện đã được xác minh và đang được sử dụng cho lượt khám mở. Đây là lý do của tình huống, không phải quy tắc luôn chọn hồ sơ có lượt khám mở.

### 6.2. Tài chính trước gộp

Đơn vị: đồng. Các phần chịu phí dưới đây là kết quả phân bổ **giả lập đã được xác nhận cho từng hóa đơn**, không phải quy tắc tính quyền lợi thực tế.

| Hóa đơn | Tổng phí | Bảo hiểm chịu | Bên khác chịu | Người bệnh chịu | Người bệnh đã nộp | Người bệnh còn nợ |
|---|---:|---:|---:|---:|---:|---:|
| `VP-G701` | 800.000 | 500.000 | 0 | 300.000 | 100.000 | 200.000 |
| `VP-G702` | 450.000 | 0 | 0 | 450.000 | 450.000 | 0 |
| Tổng đối chiếu | 1.250.000 | 500.000 | 0 | 750.000 | 550.000 | 200.000 |

Mỗi hóa đơn thỏa mãn: tổng phí bằng phần bảo hiểm, bên khác và người bệnh chịu cộng lại. Trong ví dụ không có hoàn tiền, điều chỉnh hoặc khoản nộp thừa, nên phần người bệnh chịu bằng đã nộp cộng còn nợ.

Sau gộp, các con số và trạng thái chứng từ phải giữ nguyên. Tổng trên màn hình hồ sơ chính chỉ phục vụ đối chiếu; không biến hai hóa đơn thành một hóa đơn, không biến phần bảo hiểm chịu thành khoản đã thu và không lấy quyền lợi ở `LK-G301` áp cho `LK-G302`.

### 6.3. Diễn biến xử lý thành công

| Thời điểm giả lập | Sự kiện | Kết quả nghiệp vụ mong đợi |
|---|---|---|
| 08:30 | Tiếp nhận lập đề nghị, nhân sự định danh hoàn thành xác minh | Chưa thay liên kết; chưa khóa toàn bộ hoạt động |
| 08:40 | Chuẩn bị duyệt phiên bản 3, giữ khóa hai mã đến 08:50 | Khóa trường định danh, quan hệ gộp và thao tác cạnh tranh; lưu phiên bản 7 và 4 |
| 08:42 | Người duyệt độc lập chấp thuận | Quyết định gắn với phiên bản 3 và đúng phạm vi khóa |
| 08:43 | Nhân viên được phân quyền nhập kết quả cho `CD-G501` trong `LK-G301` | Được xử lý theo quy trình kết quả; ghi nhận phát sinh để đối chiếu, không thay căn cứ định danh |
| 08:44 | Quầy khác yêu cầu đổi điện thoại thuộc bộ trường đang khóa | Chưa cập nhật trực tiếp; thông báo đang khóa và ghi nhận yêu cầu cho đầu mối, không âm thầm ghi đè |
| 08:45 | Bắt đầu thực hiện, kiểm tra phiên bản vẫn là 7 và 4, khóa còn hiệu lực | Chỉ chạy phương án nguồn `NB-G202` → chính `NB-G101` đã duyệt |
| 08:46 | Kiểm tra xong liên kết và phát sinh; công bố gộp | Hai lượt khám, hai lịch hẹn, hai chỉ định và các kết quả vẫn phân biệt được; mã nguồn dẫn về hồ sơ chính |
| 08:47 | Ghi nhận hoàn tất, giải phóng khóa | Yêu cầu đổi điện thoại được xử lý tiếp theo đúng quyền trên hồ sơ chính; không mất lịch sử đề nghị |

Nếu yêu cầu đổi điện thoại lúc 08:44 được xác định phải ưu tiên và được chấp thuận thay đổi ngay, luồng này không còn là luồng thành công nêu trên. Phải tạm dừng, cập nhật phiên bản, đánh giá lại bản chốt và duyệt lại khi cần. Không vừa chấp thuận sửa dữ liệu khóa vừa tiếp tục tuyên bố phiên bản 7 và 4 còn nguyên.

### 6.4. Bốn kiểm tra liên nghiệp vụ sau gộp

**Lịch hẹn có khả năng trùng:** `LH-G401` và `LH-G402` vẫn là hai lịch hẹn. Hệ thống phát hiện xung đột khi nhìn qua hồ sơ chính và đưa về quy trình xử lý lịch hẹn. Không tự hủy một lịch chỉ vì trùng giờ; việc xác nhận, giữ hay hủy lịch thuộc người và quy trình được giao.

**Lượt khám và chỉ định:** `LK-G301` không nhập vào `LK-G302`; `CD-G501` không nhập vào `CD-G502`. Trạng thái mở/đã kết thúc và liên kết giữa chỉ định với lượt khám không đổi.

**Dịch vụ đã thu tiền:** nếu có yêu cầu hủy dịch vụ liên quan `VP-G702`, người duyệt gộp không được thực hiện bằng quyền gộp. Yêu cầu hủy phải kiểm tra trạng thái thực hiện dịch vụ, phê duyệt tương ứng, số tiền đã thu và nghĩa vụ hoàn/điều chỉnh riêng. Bài không mặc định dịch vụ đã thu tiền luôn hủy được hoặc luôn phải hoàn toàn bộ.

**Kết quả cần điều chỉnh:** nếu `KQ-G602` có yêu cầu điều chỉnh sau gộp, việc đó phải vào quy trình điều chỉnh kết quả có người được phân quyền, lý do, bản trước, bản sau và thời điểm hiệu lực. Gộp không cấp quyền sửa kết quả; không ghi đè phiên bản 1 hoặc đổi người xác nhận để làm hồ sơ “đồng nhất”.

### 6.5. Bộ tiêu chí chấp nhận bàn giao

Bộ tiêu chí dưới đây là đầu ra nghiệp vụ cho đúng `GOP-G006`, có thể dùng làm kịch bản kiểm thử đầu-cuối. Các nhánh hủy dịch vụ và điều chỉnh kết quả được kiểm chứng độc lập sau khi gộp hợp lệ; chúng không phải bước tự động của gộp.

| Mã | Given — Điều kiện đã có | When — Hành động/sự kiện | Then — Kết quả quan sát được |
|---|---|---|---|
| AC-G01 | `XM-01`, `XM-02` đã được xác minh; phiên bản đề nghị 3 chốt nguồn 4, chính 7 | Người duyệt đúng cơ sở, độc lập người lập, chấp thuận lúc 08:42 | Lưu quyết định cho nguồn `NB-G202` → chính `NB-G101`, phiên bản 3; không đổi liên kết ngay chỉ vì đã duyệt |
| AC-G02 | Khóa hai mã còn hiệu lực và phiên bản không đổi | Bắt đầu thực hiện lúc 08:45 | Chỉ thực hiện đúng phương án đã duyệt; ghi chủ thể, thời điểm và mã khóa để truy vết |
| AC-G03 | Kết quả cho `CD-G501` đã phát sinh hợp lệ lúc 08:43 | Đối chiếu trước công bố | Kết quả còn gắn đúng `CD-G501` → `LK-G301`; nguồn gốc và người ghi không bị thay bằng người duyệt gộp |
| AC-G04 | Các kiểm tra liên kết và viện phí đều đạt | Công bố lúc 08:46, kết thúc lúc 08:47 | Tra `NB-G202` dẫn về `NB-G101`; hai lượt khám, hai lịch hẹn, hai chỉ định còn mã riêng; ghi hoàn tất và giải phóng khóa |
| AC-G05 | Hai hóa đơn vẫn tồn tại sau gộp | Đối chiếu từng chứng từ rồi cộng tổng | `VP-G701` còn nợ 200.000, `VP-G702` còn nợ 0; tổng phí 1.250.000, bảo hiểm chịu 500.000, người bệnh chịu 750.000, đã nộp 550.000, còn nợ 200.000; bên khác chịu 0 |
| AC-G06 | `LH-G401`, `LH-G402` cùng khung giờ | Nhận diện xung đột qua hồ sơ chính | Có cảnh báo và đầu mối xử lý lịch hẹn; không tự hủy hay xóa một lịch |
| AC-G07 | Dịch vụ gắn `VP-G702` đã thu đủ 450.000; chưa có quyết định hủy | Người chỉ có quyền duyệt gộp yêu cầu hủy dịch vụ | Không hủy/hoàn bằng quyền gộp; giữ chứng từ và chuyển luồng dịch vụ, viện phí có thẩm quyền |
| AC-G08 | `KQ-G602` phiên bản 1 đã xác nhận | Có yêu cầu điều chỉnh, người thực hiện được quyền điều chỉnh kết quả | Kiểm tra phê duyệt theo quy trình riêng; nếu chấp thuận, lưu bản trước/sau, lý do, chủ thể và thời điểm hiệu lực; không ghi đè để mất phiên bản 1 |
| AC-G09 | Yêu cầu đổi điện thoại lúc 08:44 được xác định phải sửa ngay | Đầu mối ngoại lệ chấp thuận thay đổi ưu tiên | Dừng gộp ở trạng thái nhất quán, ghi phiên bản định danh mới và vô hiệu bản chốt bị ảnh hưởng; không chạy AC-G02 bằng quyết định cũ |

**Ba lựa chọn thiết kế và lý do:**

1. **Duyệt gắn phiên bản, không chỉ gắn cặp mã:** AC-G01/G02/G09 ngăn một quyết định đúng bị dùng cho dữ liệu hoặc hồ sơ chính đã đổi. Thay đổi căn cứ định danh là điểm phải kiểm tra lại, không phải ghi chú bổ sung sau khi gộp.
2. **Giữ nguồn gốc và mã từng đối tượng:** AC-G03/G04/G06 giữ khả năng phân biệt kết quả, lượt khám và lịch hẹn; một người có thể có nhiều giao dịch hợp lệ. Điều này cũng tạo bằng chứng xử lý sai gộp về sau.
3. **Tách quyền định danh khỏi dịch vụ và tài chính:** AC-G05/G07/G08 chứng minh gộp không tự chuyển phần bảo hiểm chịu, không mặc nhiên hoàn tiền và không cấp quyền sửa kết quả. Kiểm tra từng chứng từ ngăn tổng tiền đúng che một hóa đơn bị gắn nhầm.

## 7. Xử lý gián đoạn và xử lý gộp sai

### 7.1. Không để “một phần thành công” được hiểu là hoàn tất

Phương án thực hiện cần đảm bảo người dùng không nhìn thấy quan hệ gộp mâu thuẫn giữa các phân hệ. Có thể chuẩn bị thay đổi trước rồi công bố một trạng thái nhất quán sau khi kiểm tra. Cách kỹ thuật do nhóm triển khai lựa chọn; yêu cầu nghiệp vụ là:

- Chưa công bố thì tra cứu hiện hành vẫn nhất quán với trạng thái trước gộp.
- Khi công bố, mã nguồn dẫn về đúng hồ sơ chính, không có vòng liên kết và không có một mã nguồn dẫn đến hai hồ sơ chính đang hiệu lực.
- Nếu phân hệ chưa đồng bộ, không đánh dấu toàn bộ đề nghị hoàn tất. Phải biết phân hệ nào đang chờ, dữ liệu nào đang hiển thị và ai chịu trách nhiệm đối chiếu.
- Thực hiện lại cùng đề nghị không tạo thêm giao dịch, lịch hẹn, kết quả hoặc khoản thu. Cần nhận diện công việc đã thực hiện, không chạy lại mù quáng.
- Không xóa log hoặc tạo đề nghị mới chỉ để làm mất dấu lần xử lý lỗi.

Yêu cầu không phát sinh trùng khi thử lại phải được kiểm chứng ở mức quy trình điều phối của cơ sở, không giả định mọi chức năng tích hợp đều tự bảo đảm điều đó. Ví dụ, [HL7 FHIR R5 Patient $merge](https://hl7.org/fhir/R5/patient-operation-merge.html) được ghi là thao tác không có tính idempotent; nhận xử lý nền cũng không đồng nghĩa hoàn tất. Đây là điểm cần làm rõ với nhóm triển khai, không phải chỉ dẫn phải dùng thao tác đó cho mô hình của bài.

Ví dụ: quan hệ hồ sơ đã chuẩn bị nhưng đối chiếu viện phí chưa trả kết quả. Đề nghị ở `ĐANG KIỂM TRA` hoặc `TẠM DỪNG`, không được hiện “hoàn tất” chỉ vì màn hình tiếp nhận đã thấy tên hồ sơ chính. Đầu mối xử lý phải xác nhận trạng thái công bố, kiểm tra tài chính và quyết định tiếp tục hay phục hồi nhất quán.

### 7.2. Phát hiện gộp nhầm sau hoàn tất

Tách hồ sơ sau gộp là quyết định khác với gộp ban đầu. Không được coi nút “hoàn tác” là đủ an toàn, vì sau thời điểm gộp có thể đã phát sinh lượt khám, kết quả, cấp phát và thanh toán mới dưới hồ sơ chính.

Luồng xử lý sai gộp cần:

1. Tiếp nhận sự cố, cảnh báo định danh trong phạm vi cần thiết và giao người chịu trách nhiệm.
2. Hạn chế các thay đổi liên kết có thể làm khó việc xác minh, nhưng duy trì phương án phục vụ đang diễn ra.
3. Dùng lịch sử nguồn gốc để xác định đối tượng nào thuộc người nào; không chia theo ngày tạo một cách máy móc.
4. Phê duyệt phương án sửa liên kết theo thẩm quyền, với kiểm tra chuyên môn hoặc tài chính tương ứng khi bị ảnh hưởng.
5. Giữ quyết định gộp cũ, quyết định sửa và lịch sử trước/sau. Kiểm tra lại các phân hệ và thông báo cho bộ phận liên quan trong phạm vi được phép.

Người có quyền giải phóng khóa của đề nghị cũ không mặc nhiên có quyền tách hồ sơ hoặc thay đổi mọi dữ liệu đã phát sinh.

## 8. Dấu vết, tiêu chí nghiệm thu và tình huống kiểm chứng

### 8.1. Nhật ký phải giải thích được quyết định

Nhật ký nghiệp vụ cần cho phép trả lời: ai đề nghị, ai xác minh, ai duyệt, duyệt bản nào, ai thực hiện, hai mã nào bị tác động, khóa bảo vệ dữ liệu nào, phát sinh gì trong lúc khóa và vì sao đề nghị kết thúc ở trạng thái hiện tại.

Các sự kiện quan trọng gồm gửi đề nghị, bổ sung căn cứ, lấy khóa, duyệt/từ chối, thử thay đổi bị giữ lại, gia hạn, mất hiệu lực, bắt đầu thực hiện, công bố, kiểm tra, phục hồi và giải phóng khóa. Mỗi sự kiện cần mã đề nghị, người hoặc tiến trình thực hiện, thời điểm và kết quả. Với thay đổi dữ liệu cần có phiên bản trước/sau hoặc tham chiếu tra cứu phù hợp, không chỉ câu “đã cập nhật”.

Không đưa toàn bộ kết quả chuyên môn, giấy tờ hoặc dữ liệu thanh toán vào log thông báo chung. Nhật ký cũng cần phân quyền; người chỉ cần biết đề nghị đang khóa không phải người được đọc toàn bộ bằng chứng định danh.

### 8.2. Bảng kiểm nghiệm thu

| Mã | Tình huống giả lập | Kết quả phải quan sát được |
|---|---|---|
| KT-01 | Người lập tự phê duyệt đề nghị của mình | Không được chấp thuận trong ma trận tách nhiệm vụ của ví dụ; đề nghị vẫn chờ người có thẩm quyền |
| KT-02 | Người duyệt chỉ có phạm vi cơ sở khác | Không thực hiện quyết định; không cấp thêm quyền đọc dữ liệu ngoài phạm vi |
| KT-03 | Hai hồ sơ trùng họ tên và ngày sinh nhưng còn mâu thuẫn căn cứ nhận diện | Chuyển xác minh bổ sung, không gộp theo điểm so khớp |
| KT-04 | Đã duyệt phiên bản 3 nhưng đổi hồ sơ chính trong đề nghị | Bản cũ không còn cho phép thực hiện phương án mới; phải trình duyệt phiên bản mới |
| KT-05 | Sửa trường nhận diện bị khóa ở hồ sơ nguồn hoặc hồ sơ chính | Không đổi dữ liệu trực tiếp; hiện lý do và đầu mối xử lý, có dấu vết yêu cầu |
| KT-06 | Hai đề nghị cùng muốn gộp một mã vào hai hồ sơ chính khác nhau | Không cùng nắm quyền thực hiện; đề nghị chờ phải kiểm tra lại dữ liệu khi tiếp tục |
| KT-07 | Nhập kết quả hợp lệ cho lượt khám đang mở trong lúc khóa | Không bị chặn chỉ vì khóa gộp; đúng quyền và trạng thái kết quả, có thể tra cứu đúng nguồn gốc sau gộp |
| KT-08 | Khóa hết hạn sau duyệt nhưng trước thực hiện | Không bắt đầu gộp theo khóa cũ; xác định trạng thái an toàn và yêu cầu kiểm tra lại |
| KT-09 | Gián đoạn sau khi đã xử lý một phần | Không báo hoàn tất, không mất đối tượng, có trạng thái tạm dừng và đầu mối phục hồi |
| KT-10 | Thực hiện lại đề nghị đã hoàn tất | Trả trạng thái đã hoàn tất hoặc đối chiếu lại theo quy trình, không nhân đôi liên kết/giao dịch |
| KT-11 | Hai lịch hẹn cùng giờ xuất hiện dưới hồ sơ chính | Nhận diện xung đột; giữ hai mã và trạng thái cho đến khi xử lý lịch hẹn được phép |
| KT-12 | Sau gộp có yêu cầu hủy dịch vụ đã thu tiền | Không hủy hoặc hoàn tự động; chuyển đúng quy trình dịch vụ và tài chính |
| KT-13 | Người duyệt gộp thử sửa kết quả đã xác nhận bằng quyền gộp | Không được phép; yêu cầu đi qua luồng điều chỉnh kết quả có lưu vết |
| KT-14 | Đối chiếu hai hóa đơn trong ví dụ sau gộp | Giữ tổng phí 1.250.000; bảo hiểm 500.000; người bệnh chịu 750.000; đã nộp 550.000; còn nợ 200.000 |
| KT-15 | Tra cứu bằng mã `NB-G202` sau hoàn tất | Dẫn đến hồ sơ chính và thấy lịch sử gộp theo quyền; giao dịch cũ vẫn có mã nguồn gốc |
| KT-16 | Cần thay đổi định danh ưu tiên khi đang khóa | Người có thẩm quyền dừng gộp, xử lý thay đổi và vô hiệu bản chốt bị ảnh hưởng trước khi xét tiếp |

Nghiệm thu không chỉ kiểm tra thông báo thành công. Phải đối chiếu dữ liệu trước/sau tại tiếp nhận, lượt khám, chỉ định, kết quả, cấp phát, viện phí và quyền lợi có liên quan. Với tài chính, kiểm tra cả từng chứng từ và tổng đối chiếu; một tổng tiền đúng vẫn có thể che việc liên kết nhầm hóa đơn.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gộp ngay vì hai mã cùng họ tên và ngày sinh | Nhầm tín hiệu nghi trùng với kết luận cùng người; có thể gắn lịch sử của người khác | Chuyển xác minh căn cứ được phép, ghi người xác minh và mâu thuẫn còn lại; chưa đủ căn cứ thì để cần bổ sung, không gộp |
| Người lập tự duyệt, hoặc người chỉ có quyền ở cơ sở khác duyệt | Không tách trách nhiệm, vượt phạm vi dữ liệu; lịch sử có người duyệt vẫn không chứng minh quyết định hợp lệ | Kiểm tra người lập, vai trò và phạm vi cơ sở ngay khi quyết định; dùng người duyệt độc lập đúng phạm vi theo ma trận minh họa |
| Đổi hồ sơ chính hoặc sửa định danh rồi dùng lại bản duyệt cũ | Phê duyệt không còn khớp đối tượng/căn cứ; thao tác có thể đúng kỹ thuật nhưng sai quyết định | Dừng ở trạng thái nhất quán, ghi phiên bản mới, vô hiệu bản chốt bị ảnh hưởng và xác minh/duyệt lại trước khi thực hiện |
| Chỉ khóa nguồn hoặc khóa luôn mọi hoạt động trên hai mã | Khóa thiếu để hồ sơ chính bị đổi; khóa quá rộng làm nghẽn công việc hợp lệ | Khóa cả nguồn và chính nhưng chỉ nhóm trường/thao tác được chốt; kết quả, cấp phát, thu tiền tiếp tục theo quyền và được đối chiếu phát sinh |
| Khóa hết hạn thì tự mở mọi hạn chế và cho quầy sửa ngay | Có thể còn liên kết dở dang; đề nghị khác sửa trên trạng thái chưa nhất quán | Xác định mốc công bố và phần đã xử lý, giao đầu mối phục hồi; chỉ giải phóng khi an toàn, lấy khóa và kiểm tra lại bản chốt nếu tiếp tục |
| Phân hệ tiếp nhận đã đổi tên thì báo hoàn tất hoặc chạy lại toàn bộ khi lỗi | Bỏ qua trạng thái viện phí/kết quả; thử lại có thể tạo giao dịch trùng | Chờ bằng chứng đối chiếu từng phân hệ; nhận diện việc đã làm theo mã đề nghị, kiểm tra trước khi thử lại, không tạo đề nghị mới để che lỗi |
| Dùng quyền gộp để hủy lịch, hoàn tiền hay ghi đè kết quả | Trộn các quyết định độc lập, mất nguồn gốc hoặc sai phần từng bên chịu | Giữ mã và trạng thái cũ; chuyển lịch hẹn, hủy dịch vụ/hoàn tiền và điều chỉnh kết quả sang đúng luồng, đúng quyền; lưu bản trước/sau của kết quả |

## Bài thực hành

Các bài độc lập, không cộng mã hoặc số tiền giữa các bài hay với sản phẩm mẫu. Mọi định danh, số tiền và thời điểm dưới đây đều giả lập; không cần dùng hồ sơ thật.

### Bài 1. Chọn người duyệt và giới hạn quyền

Đề nghị `GOP-A01` tại `CS-A` có nguồn `NB-A2`, chính `NB-A1`, căn cứ đã xác minh, bản chốt đúng phiên bản và khóa còn hiệu lực. `TN-A` là người lập, chỉ có quyền tiếp nhận. `PD-A` có quyền duyệt gộp tại `CS-A`, độc lập người lập, nhưng không có quyền sửa kết quả. `PD-B` chỉ có quyền duyệt và đọc bằng chứng tại `CS-B`.

Có bốn yêu cầu: (1) `TN-A` tự duyệt; (2) `PD-A` duyệt đúng bản chốt; (3) `PD-B` mở bằng chứng của `CS-A` để duyệt; (4) `PD-A` sửa kết quả đã xác nhận `KQ-A1` để hai hồ sơ “giống nhau”.

**Đầu ra:** lập bảng bốn dòng cho phép/không cho phép và lý do; nêu ba nhóm bằng chứng tối thiểu phải lưu cho quyết định được phép. Dùng ma trận tách nhiệm vụ của bài, không tự tạo quyền mới.

### Bài 2. Tranh chấp khóa và gián đoạn trước công bố

`GOP-B1` phiên bản 2 gộp `NB-B2` phiên bản 3 vào `NB-B1` phiên bản 8; khóa 14:00–14:10, đã duyệt hợp lệ lúc 14:02. Lúc 14:05, `GOP-B2` muốn gộp cùng nguồn `NB-B2` vào `NB-B3`. Lúc 14:09, B1 đã chuẩn bị liên kết nhưng viện phí chưa xác nhận đối chiếu; chưa công bố gộp và tra cứu vẫn ở trạng thái cũ nhất quán. Lúc 14:11, chưa nhận phản hồi viện phí, khóa B1 đã hết hạn.

**Đầu ra:** lập bảng quyết định ở ba thời điểm 14:05, 14:09, 14:11, nêu trạng thái, quyền xử lý và hành động tiếp theo; viết điều kiện để B1 được thử tiếp và để B2 được xét sau. Không coi hết hạn là cho phép mọi người sửa ngay.

### Bài 3. Phát hiện tổng đúng nhưng liên kết sai

Trước gộp hợp lệ `NB-C2` → `NB-C1`, bảng viện phí đã xác nhận như sau, đơn vị đồng:

| Hóa đơn | Lượt khám gốc | Tổng phí | Bảo hiểm chịu | Bên khác chịu | Người bệnh chịu | Đã nộp | Còn nợ |
|---|---|---:|---:|---:|---:|---:|---:|
| `VP-C1` | `LK-C1` trên `NB-C1` | 900.000 | 600.000 | 100.000 | 200.000 | 200.000 | 0 |
| `VP-C2` | `LK-C2` trên `NB-C2` | 300.000 | 0 | 0 | 300.000 | 100.000 | 200.000 |

Sau gộp, màn hình tổng giữ đúng các số tiền nhưng cả hai hóa đơn bị hiển thị cùng lượt khám `LK-C1`, mất dấu `LK-C2`. Đồng thời có yêu cầu hủy dịch vụ gắn `VP-C2` chưa được duyệt; người chỉ có quyền gộp muốn sửa trực tiếp kết quả đã xác nhận `KQ-C2` phiên bản 1 để bỏ mã nguồn cũ.

**Đầu ra:** tính sáu tổng đối chiếu từ tổng phí đến còn nợ; kết luận đạt/không đạt nghiệm thu và chỉ ra liên kết phải sửa; nêu cách xử lý yêu cầu hủy đã thu tiền và yêu cầu sửa kết quả. Không có dữ kiện để tự tính số tiền hoàn.

### Bài 4. Tổng hợp thay đổi ưu tiên và khóa hết hiệu lực

Không cộng các số liệu sau với ví dụ ở mục 6. Tất cả đối tượng trong bài tập cũng là dữ liệu giả lập.

Đề nghị `GOP-TH06`, phiên bản `2`, dự kiến gộp nguồn `NB-TH22` vào chính `NB-TH11`. Người lập là `TN-01`; người duyệt độc lập là `PD-02`. Phiên bản định danh của hai mã lúc chốt lần lượt là nguồn `5`, chính `9`. Khóa bảo vệ thông tin nhận diện và quan hệ gộp có hiệu lực từ 10:00 đến 10:10. Quyết định duyệt được ghi lúc 10:02.

Các sự kiện tiếp theo:

1. Lúc 10:03, nhân viên có đúng quyền ghi nhận kết quả mới cho một chỉ định của lượt khám đang mở trên `NB-TH22`.
2. Lúc 10:04, có căn cứ mới yêu cầu sửa một thuộc tính nhận diện đang khóa. Đầu mối ngoại lệ xác định cần sửa ngay và chấp thuận thay đổi. Phiên bản nguồn sau sửa sẽ là `6`.
3. Hai hồ sơ có hai lịch hẹn cùng khung giờ ngày hôm sau. Một hóa đơn đã thanh toán đủ; có yêu cầu riêng muốn hủy dịch vụ trên hóa đơn đó nhưng chưa được phê duyệt hủy.
4. Người thực hiện quay lại lúc 10:11, thấy đề nghị từng được duyệt và muốn tiếp tục gộp ngay.

Hãy trả lời:

- Sự kiện nào được tiếp tục mà không tự làm mất hiệu lực kết luận định danh? Điều gì vẫn phải đối chiếu trước khi hoàn tất?
- Trước khi sửa thuộc tính nhận diện lúc 10:04 cần làm gì với đề nghị gộp? Có được dùng lại quyết định lúc 10:02 không?
- Vì sao lúc 10:11 không được thực hiện theo đề nghị cũ? Cần những bước nào để tiếp tục hợp lệ?
- Sau một lần gộp hợp lệ về sau, xử lý hai lịch hẹn và yêu cầu hủy dịch vụ như thế nào?
- Nêu tối thiểu sáu bằng chứng cần lưu để người khác kiểm tra lại toàn bộ diễn biến.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.**

| Yêu cầu | Kết luận | Vì sao |
|---|---|---|
| 1 — `TN-A` tự duyệt | Không cho phép | Người lập không có quyền duyệt và không độc lập theo ma trận của bài |
| 2 — `PD-A` duyệt bản chốt | Cho phép | Đúng cơ sở, đúng quyền, độc lập người lập; phiên bản và khóa đều hợp lệ theo đầu vào |
| 3 — `PD-B` mở bằng chứng và duyệt | Không cho phép cả hai thao tác | Quyền tại `CS-B` không mở rộng sang dữ liệu và quyết định tại `CS-A` |
| 4 — `PD-A` sửa `KQ-A1` | Không cho phép bằng quyền gộp | Quyền duyệt định danh không phải quyền điều chỉnh kết quả đã xác nhận |

Ba nhóm bằng chứng: đề nghị và bản chốt gồm nguồn/chính, phiên bản, tham chiếu xác minh; quyết định gồm người duyệt, phạm vi, kết luận/lý do, thời điểm và phiên bản được duyệt; khóa gồm chủ sở hữu, đối tượng, trường bảo vệ và thời hạn. Các nhóm này cho phép kiểm tra quyết định thực sự có hiệu lực với dữ liệu nào, không chỉ biết đã có người bấm duyệt.

**Bài 2.**

| Thời điểm | Trạng thái/quyền xử lý | Hành động và lý do |
|---|---|---|
| 14:05 | B1 giữ quyền trên cả hai mã; B2 chờ, chưa được lấy khóa cạnh tranh | Ghi nhu cầu B2 và chủ thể chịu trách nhiệm, không cho nguồn `NB-B2` dẫn đồng thời đến hai hồ sơ chính |
| 14:09 | B1 đang kiểm tra, chưa hoàn tất | Chờ kết quả đối chiếu viện phí; giữ tra cứu cũ nhất quán vì chuẩn bị liên kết không phải công bố |
| 14:11 | B1 tạm dừng do hết hiệu lực khóa; không được công bố dựa trên khóa cũ | Đầu mối xác nhận phạm vi chuẩn bị và trạng thái an toàn, xử lý phần dở dang; không tự chuyển quyền thực hiện cho B2 |

Muốn B1 thử tiếp: đối chiếu dữ liệu hiện hành, xác nhận không còn phần dở dang gây mâu thuẫn, xử lý kết quả kiểm tra viện phí, lấy khóa mới và duyệt lại bản chốt hợp lệ theo vòng đời của bài trước khi thực hiện/công bố. Không chỉ sửa giờ hết hạn trong nhật ký. B2 chỉ được xét khi quyền giữ đối tượng của B1 đã kết thúc an toàn; phải xác minh lại quan hệ hiện hành, nguồn/chính và phiên bản, vì sau khi B1 hoàn tất `NB-B2` không còn là mã dùng độc lập cho giao dịch mới.

**Bài 3.**

Sáu tổng lần lượt là **1.200.000 tổng phí; 600.000 bảo hiểm chịu; 100.000 bên khác chịu; 500.000 người bệnh chịu; 300.000 đã nộp; 200.000 còn nợ**. Trong bài không có hoàn/điều chỉnh/nộp thừa, nên 1.200.000 = 600.000 + 100.000 + 500.000 và 500.000 = 300.000 + 200.000.

Nghiệm thu **không đạt** dù tổng đúng: `VP-C2` phải giữ liên kết gốc với `LK-C2` trên `NB-C2`, đồng thời tra cứu được qua hồ sơ chính; không đổi thành hóa đơn của `LK-C1`. Cần sửa/đối chiếu liên kết và giữ dấu vết, không sửa số tiền để bù lỗi định danh. Yêu cầu hủy dịch vụ phải qua kiểm tra trạng thái thực hiện, quyền duyệt hủy và phương án tài chính riêng; giữ 100.000 đã nộp, 200.000 còn nợ của `VP-C2` khi chưa có điều chỉnh hợp lệ. Chưa đủ dữ kiện kết luận khoản hoàn. Không cho người chỉ có quyền gộp sửa `KQ-C2`; nếu có yêu cầu điều chỉnh hợp lệ thì người có quyền xử lý theo luồng riêng, lưu phiên bản 1, bản mới, lý do, chủ thể và thời điểm hiệu lực. Mã nguồn cũ là dữ liệu truy vết, không phải lỗi cần xóa cho đồng nhất.

**Bài 4.**

1. Kết quả lúc 10:03 được ghi theo đúng quyền và trạng thái nghiệp vụ của nó. Trong mô hình khóa giới hạn của bài, sự kiện này không đổi căn cứ định danh, nhưng phải được đưa vào danh sách phát sinh và kiểm tra liên kết lượt khám, chỉ định, nguồn gốc trước hoàn tất.
2. Trước thay đổi ưu tiên, phải tạm dừng gộp và xác nhận trạng thái liên kết đang nhất quán. Sau thay đổi, bản chốt nguồn phiên bản `5` không còn đúng; phải ghi phiên bản `6`, đánh giá lại căn cứ và trình duyệt lại phương án nếu vẫn cần gộp. Quyết định lúc 10:02 không áp cho bản mới.
3. Lúc 10:11 vừa quá hiệu lực khóa vừa có thay đổi dữ liệu nền. Cần xác định chưa có công bố dở dang, cập nhật đề nghị, xác minh lại, lấy khóa mới và duyệt đúng phiên bản trước khi thực hiện. Việc từng có người duyệt không thay thế các bước này.
4. Hai lịch hẹn không tự nhập hoặc tự hủy. Chuyển cảnh báo xung đột đến quy trình lịch hẹn. Dịch vụ đã thu tiền cũng không tự hủy; chờ phê duyệt dịch vụ và phương án tài chính tương ứng. Trong thời gian đó, trạng thái hóa đơn và khoản đã thu phải được giữ đúng.
5. Bằng chứng có thể gồm đề nghị phiên bản 2; căn cứ xác minh; quyết định lúc 10:02; phạm vi và thời hạn khóa; sự kiện kết quả lúc 10:03; quyết định dừng để sửa; dữ liệu trước/sau với phiên bản 5/6; hiệu lực phê duyệt cũ bị hủy; sự kiện hết hạn; người chịu trách nhiệm và quyết định tiếp tục trên phiên bản mới. Chỉ lưu những nội dung được phép, không mở rộng quyền xem bằng chứng nhờ tham gia đề nghị.

</details>

## Câu hỏi tự kiểm tra

1. “Đã duyệt” khác “hoàn tất” ở bằng chứng nào, ngoài thông báo trên màn hình?
2. Vì sao khóa gộp không tự cấp thêm quyền đọc bằng chứng định danh hoặc kết quả?
3. Nếu người thực hiện không đổi dữ liệu đề nghị nhưng hồ sơ chính đã đổi phiên bản định danh, quyết định cũ có còn đủ để gộp không?
4. Vì sao một kết quả mới hợp lệ và một căn cứ định danh mới mâu thuẫn không được xử lý giống nhau trong thời gian khóa?
5. “Bảo hiểm chịu 500.000” có thể coi là “cơ sở đã thu 500.000” hay phân bổ cho mọi lượt khám sau gộp không? Vì sao?
6. Vì sao giải phóng khóa và tách hồ sơ gộp sai là hai quyền/quyết định khác nhau?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Đã duyệt** có quyết định hợp lệ gắn đúng bản chốt; **hoàn tất** còn phải có kết quả thực hiện và đối chiếu liên kết, phát sinh, tài chính, công bố nhất quán và sự kiện giải phóng khóa. Có quyết định chưa chứng minh các bước sau đã xảy ra.
2. Khóa chỉ hạn chế thay đổi cạnh tranh; quyền đọc vẫn được xét theo vai trò, cơ sở và nhu cầu công việc. Nếu cấp thêm quyền xem toàn bộ bằng chứng chỉ vì hồ sơ đang khóa thì đã biến kiểm soát toàn vẹn thành rò rỉ dữ liệu.
3. Không đủ. Phải dừng để kiểm tra phiên bản/căn cứ hiện hành, cập nhật bản chốt và xác nhận lại phê duyệt theo quy trình; chỉ kiểm tra phiên bản đề nghị mà bỏ phiên bản hồ sơ chính sẽ bỏ lọt dữ liệu nền thay đổi.
4. Kết quả mới có thể không đổi căn cứ cùng người nên tiếp tục theo quyền riêng, nhưng vẫn phải đối chiếu liên kết. Căn cứ nhận diện mâu thuẫn tác động trực tiếp kết luận cùng người, nên phải dừng và xác minh lại, không chỉ ghi vào danh sách phát sinh.
5. Không. Phần bên nào chịu là phân bổ nghĩa vụ đã xác nhận cho chứng từ/lượt khám; tiền đã thu là giao dịch thanh toán riêng. Gộp định danh không chứng minh đã nhận tiền bảo hiểm và không thay điều kiện quyền lợi ở lượt khám khác.
6. Mở khóa là kết thúc hạn chế thay đổi khi trạng thái đã an toàn; tách hồ sơ cần xác định lại nguồn gốc và xử lý cả giao dịch phát sinh sau gộp. Vì hậu quả khác nhau nên quyền giải phóng khóa không đủ để phê duyệt phương án tách hoặc sửa mọi liên kết.

</details>

## Checklist nghiệm thu

- [ ] Đề nghị ghi rõ mã nguồn/chính, căn cứ xác minh, lý do chọn hồ sơ chính và mâu thuẫn đã giải quyết; thử ca chỉ trùng tên/ngày sinh phải chuyển bổ sung, không tự gộp.
- [ ] Quyết định gắn với phiên bản đề nghị và phiên bản định danh của cả hai mã; đổi một trong các giá trị này làm luồng kiểm tra lại hoạt động đúng.
- [ ] Thử người lập tự duyệt, người duyệt sai cơ sở và người chỉ có quyền đọc; hệ thống từ chối đúng thao tác, không mở thêm dữ liệu.
- [ ] Khóa bao phủ cả nguồn và chính cùng trường/thao tác cần bảo vệ; đề nghị cạnh tranh không đồng thời nắm quyền trên cùng mã.
- [ ] Nhập kết quả hoặc thu tiền hợp lệ trong thời gian khóa vẫn theo quyền riêng; danh sách phát sinh đủ để đối chiếu trước hoàn tất.
- [ ] Thay đổi định danh ưu tiên, hết hạn và gián đoạn đều có trạng thái dừng, đầu mối xử lý và điều kiện phục hồi; không công bố bằng khóa hết hạn.
- [ ] Tra mã nguồn sau gộp dẫn đúng hồ sơ chính, không có vòng liên kết; lượt khám, chỉ định, kết quả, cấp phát và chứng từ giữ mã cùng nguồn gốc kiểm tra được.
- [ ] Hai lịch hẹn trùng giờ tạo cảnh báo/xử lý được giao trách nhiệm, không tự hủy; thử lại đề nghị hoàn tất không nhân đôi đối tượng hay khoản thu.
- [ ] Đối chiếu từng hóa đơn và tổng phí, bảo hiểm chịu, bên khác chịu, người bệnh chịu, đã nộp, còn nợ; tổng đúng không thay thế kiểm tra liên kết từng lượt khám.
- [ ] Hủy dịch vụ đã thu tiền và điều chỉnh kết quả không thực hiện bằng quyền gộp; nếu điều chỉnh kết quả hợp lệ thì còn bản trước/sau, lý do, chủ thể, thời điểm hiệu lực.
- [ ] Nhật ký truy được ai làm gì, khi nào, trên bản nào, vì sao và kết quả; người chỉ cần trạng thái khóa không được đọc toàn bộ bằng chứng nhạy cảm.
- [ ] Chỉ báo hoàn tất khi từng phân hệ liên quan xác nhận nhất quán; có kịch bản sai gộp sau phát sinh mới, không dựa vào nút hoàn tác đơn thuần.

## 9. Những điểm phải chốt khi đặc tả cho một cơ sở

Trước khi đưa quy trình vào sử dụng, BA phải cùng đầu mối nghiệp vụ xác nhận:

- Bộ căn cứ nào đủ kết luận cùng người và ai giải quyết từng loại mâu thuẫn?
- Hồ sơ chính được chọn theo tiêu chí nào; giá trị nhận diện cũ được lưu và hiển thị ra sao?
- Ai được lập, xác minh, duyệt, thực hiện, gia hạn, xử lý ngoại lệ và kiểm tra sau gộp? Các quyền đó giới hạn theo cơ sở nào?
- Trường nào bị khóa, việc gì vẫn tiếp tục, thời hạn bao lâu và người nào xử lý khi bị gián đoạn?
- Mốc chuyển đổi là gì; giao dịch đang nhập dở và giao dịch mới được gắn mã nào?
- Thay đổi nào làm mất hiệu lực phê duyệt, thay đổi nào chỉ cần đối chiếu phát sinh?
- Các phân hệ trao đổi trạng thái và xác nhận nhất quán thế nào trước khi báo hoàn tất?
- Tiêu chí nào chứng minh không đổi lượt khám, chỉ định, kết quả, cấp phát, khoản thu và nghĩa vụ từng bên?
- Sai gộp được phát hiện, hạn chế tác động và sửa liên kết bằng quy trình nào?

Nguyên tắc cốt lõi: **phê duyệt đúng người, đúng phạm vi, đúng phiên bản; khóa đúng dữ liệu cần bảo vệ; giữ vận hành hợp lệ và nguồn gốc từng giao dịch**. Gộp hồ sơ chỉ hoàn tất khi kết quả đã được kiểm tra, không phải khi một mã người bệnh biến mất khỏi danh sách.

## Tài liệu tham khảo

Các nguồn dưới đây được đối chiếu ở bản FHIR R5 (5.0.0), dùng để tra khái niệm liên kết, trạng thái thực hiện và dấu vết. Ma trận phê duyệt, thời hạn khóa, điều kiện xác minh và phân bổ chi phí trong bài là thiết kế giả lập cần được cơ sở xác nhận; không suy ra chúng là yêu cầu pháp lý hoặc quyền lợi bảo hiểm từ FHIR.

1. [HL7 FHIR R5 — Patient](https://hl7.org/fhir/R5/patient.html): tra các phần “Patient ids and Patient resource ids”, “Merging records” và “Linking Patients” để phân biệt định danh bản ghi, mã nghiệp vụ và quan hệ hồ sơ trùng.
2. [HL7 FHIR R5 — Operation $merge on Patient](https://hl7.org/fhir/R5/patient-operation-merge.html): tra nguồn/đích, phản hồi nhận xử lý nền và kiểm tra hoàn tất; lưu ý thao tác ở mức Trial Use và không mặc định thử lại là an toàn.
3. [HL7 FHIR R5 — AuditEvent](https://hl7.org/fhir/R5/auditevent.html): tra nội dung nhật ký ai, việc gì, khi nào, vì sao, đối tượng và kết quả; phần bối cảnh nhấn mạnh bảo vệ tính toàn vẹn và giới hạn truy cập nhật ký.
4. [HL7 FHIR R5 — Provenance](https://hl7.org/fhir/R5/provenance.html): tra nguồn gốc của một phiên bản dữ liệu, hoạt động tạo/sửa và chủ thể liên quan; phân biệt dấu vết nguồn gốc với nhật ký sự kiện truy cập/thao tác.
