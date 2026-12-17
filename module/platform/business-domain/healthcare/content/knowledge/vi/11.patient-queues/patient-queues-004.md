# Gọi lại người bệnh bỏ lượt và ghi nhận vị trí mới

> **Trọng tâm bài học:** Phân biệt ghi nhận gọi lại với quyết định cấp một mục hàng đợi mới khi người bệnh quay lại. **Nguyên tắc cốt lõi:** Chỉ xếp lại sau khi kiểm tra quyền, thời hạn và hiệu lực công việc; giữ lịch sử mục cũ, liên kết mục mới và tính vị trí từ tập đang chờ tại thời điểm cam kết.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt lần gọi lại, đợt bỏ lượt và lần tham gia hàng đợi mới mà không đổi ngầm lịch hẹn, lượt khám, dịch vụ hoặc kết quả.
- Áp dụng cửa sổ quay lại nửa mở để kết luận đúng các yêu cầu đến trước, đúng và sau hạn theo thời điểm máy chủ.
- Tính vị trí mới từ các mục `WAITING`, phân biệt mã gọi số với vị trí tại một ảnh chụp hàng đợi.
- Thiết kế liên kết mục nguồn/mục kế tiếp và tiêu chí chống trùng khi hai quầy cùng xử lý hoặc thử lại sau mất phản hồi.
- Kiểm chứng quyền theo quầy/phiên, lịch sử quyết định và ranh giới tài chính bằng dữ liệu giả lập, không gửi thông báo thật.

## 1. Phạm vi nghiệp vụ của bài học

Một người bệnh đã được gọi tại quầy nhưng chưa có mặt không đồng nghĩa với việc lịch hẹn bị hủy, lượt khám kết thúc hoặc chỉ định dịch vụ mất hiệu lực. Hệ thống cần ghi nhận sự vắng mặt tại **một hàng đợi cụ thể**, cho phép nhân viên xử lý theo quy tắc hành chính đã công bố và giải thích được vị trí của người bệnh khi quay lại.

Bài học tập trung vào ba quyết định:

1. Khi nào một mục hàng đợi được xác nhận là bỏ lượt và còn được gọi lại?
2. Khi người bệnh quay lại, ai được phép đưa họ vào hàng đợi và vị trí mới được xác định như thế nào?
3. Làm sao giữ được liên kết giữa lượt chờ cũ, lượt chờ mới, người thực hiện và các đối tượng nghiệp vụ liên quan?

Toàn bộ mã, thời điểm, số tiền và quy tắc dưới đây là **giả lập để học phân tích nghiệp vụ**. Đây không phải quy định áp dụng cho cơ sở y tế thực tế. Thứ tự trong bài chỉ dựa trên quy tắc hàng đợi hành chính; không dùng triệu chứng, mức độ bệnh hay đánh giá lâm sàng để phân loại hoặc ưu tiên. Bài không hướng dẫn chẩn đoán hay điều trị. Các bản ghi gọi lại đều được mô phỏng, không gửi thông báo thật, không kết nối điện thoại, tin nhắn hay thiết bị gọi số.

## 2. Những đối tượng không được đánh đồng

| Đối tượng | Ý nghĩa trong tình huống | Điều không được suy diễn từ việc bỏ lượt |
|---|---|---|
| Hồ sơ người bệnh | Định danh người liên quan, ví dụ `P-900` | Không tạo hồ sơ mới chỉ vì người bệnh quay lại; không tự gộp hồ sơ trùng |
| Lịch hẹn | Cam kết về lịch trước khi đến, ví dụ `AP-700` | Không tự chuyển thành hủy hoặc vắng hẹn khi một lần gọi số không được đáp ứng |
| Lượt khám | Hồ sơ vận hành của lần đến cơ sở, ví dụ `V-800` | Không tự đóng lượt hoặc tạo lượt mới vì mục hàng đợi cũ đã khép |
| Chỉ định/yêu cầu dịch vụ | Công việc cụ thể cần được thực hiện, ví dụ `SO-300` | Không tự hủy dịch vụ hoặc phát sinh lại dịch vụ và phí |
| Mục hàng đợi | Một lần tham gia hàng đợi, ví dụ `QE-017` | Có thể bỏ lượt trong khi các đối tượng phía trên vẫn còn hiệu lực |
| Lần gọi/gọi lại | Một lần tác nghiệp trên mục hàng đợi | Gọi lại không tự chứng minh người bệnh đã có mặt hoặc đồng ý tiếp tục |
| Kết quả | Sản phẩm đầu ra gắn với công việc đã thực hiện | Không tạo, sửa hoặc phát hành kết quả chỉ vì có sự kiện gọi lại |

Trong bài, “bỏ lượt” chỉ có nghĩa là **không có mặt khi được gọi tại điểm phục vụ này và đã được nhân viên xác nhận theo quy trình giả lập**. Không dùng một trường `noShow` chung cho cả lịch hẹn và hàng đợi.

Cũng cần phân biệt ba hành động dễ bị gắn chung vào nút “hủy”:

- **Bỏ một lần gọi:** ghi nhận lần gọi không được đáp ứng, chưa khép mục hàng đợi.
- **Rút khỏi hàng đợi:** chấm dứt việc chờ tại một hàng đợi, không tự hủy lịch hẹn/lượt khám/dịch vụ.
- **Hủy lịch hẹn hoặc dịch vụ:** thuộc quy trình riêng, có người có quyền, kiểm tra tác động và dấu vết riêng. Hủy dịch vụ đã thu tiền còn có thể cần quy trình hoàn tiền độc lập.

Giao diện phải đặt tên đúng tác động. Nhãn “Rút khỏi hàng đợi này” rõ nghĩa hơn “Hủy người bệnh”.

## 3. Bộ quy tắc hành chính giả lập

Giả sử cơ sở học tập có hàng đợi `Q-TN`, phiên `QS-01`, phục vụ một nhóm công việc tiếp nhận hành chính. Các tham số sau chỉ dùng nhất quán trong bài:

| Mã | Quy tắc giả lập |
|---|---|
| R01 | Thứ tự thông thường là FIFO theo số thứ tự nhập hàng đợi do máy chủ cấp; không theo thời điểm thiết bị người dùng gửi lên |
| R02 | Khi gọi nhưng người bệnh chưa có mặt, nhân viên được phân công xác nhận bỏ lượt; hệ thống không kết luận vắng mặt chỉ vì hết một bộ đếm trên màn hình |
| R03 | Sau xác nhận bỏ lượt, mục chuyển sang chờ xử lý gọi lại và ra khỏi tập có thể được gọi tiếp; những người đang chờ khác được tiếp tục phục vụ |
| R04 | Cửa sổ quay lại là 5 phút tính từ thời điểm máy chủ ghi nhận bỏ lượt; việc gọi lại không làm gia hạn cửa sổ |
| R05 | Tối đa 2 lần gọi lại cho một đợt bỏ lượt, không tính lần gọi ban đầu; hai lần được ghi nhận tuần tự, không ghi trùng do thao tác đồng thời |
| R06 | Quay lại trước hạn, xác minh đúng người và đúng ngữ cảnh công việc thì tạo mục hàng đợi mới ở cuối hàng đang chờ; không khôi phục vị trí cũ |
| R07 | Từ đúng thời điểm hết hạn trở đi, thao tác quay lại thường lệ bị từ chối; không tự cấp mục mới hoặc tự gia hạn |
| R08 | Ngoại lệ sau hạn phải được người quản lý hàng đợi có quyền xem xét riêng. Nếu được phép tiếp tục trong cùng phiên đang mở, vẫn vào cuối hàng và phải lưu quyết định |
| R09 | Chèn lên trước, chuyển hàng đợi hoặc xử lý khi phiên đã đóng không nằm trong thao tác “Quay lại thường lệ”; không được dùng gọi lại để vượt các kiểm soát đó |
| R10 | Mọi thay đổi chỉ tác động mục hàng đợi và nhật ký tương ứng; các đối tượng lịch hẹn, lượt khám, dịch vụ, kết quả và tài chính không bị đổi ngầm |

Với R04, hệ thống dùng khoảng thời gian nửa mở:

```text
Được quay lại thường lệ khi:
missedAt <= serverReceivedAt < returnDeadline

returnDeadline = missedAt + 5 phút

serverReceivedAt >= returnDeadline:
không còn đủ điều kiện quay lại thường lệ
```

Ví dụ `missedAt = 10:02:00`, hạn là `10:07:00`. Yêu cầu đến máy chủ lúc `10:06:59` còn trong hạn; đúng `10:07:00` đã hết hạn. Đồng hồ trên điện thoại không phải căn cứ quyết định. Múi giờ phải được cấu hình và hiển thị rõ; thời điểm lưu trữ phải đủ để so sánh nhất quán giữa các máy trạm.

Bộ quy tắc cần được quản lý thành phiên bản. Một đợt bỏ lượt giữ `policyVersion`, `missedAt` và `returnDeadline` đã chốt. Khi quản lý đổi cửa sổ áp dụng cho những đợt mới, không âm thầm tính lại hạn của các đợt đang diễn ra.

## 4. Gọi lại khác với cấp vị trí mới

### 4.1. Gọi lại là một lần tác nghiệp

Nhân viên có thể ghi nhận việc gọi lại trên mục đang chờ xử lý. Bản ghi cần chỉ ra:

- Mục hàng đợi nào được gọi lại, lần thứ mấy.
- Người thực hiện và quầy được giao phụ trách.
- Thời điểm, kết quả quan sát và phiên bản quy tắc.
- Đây là bản ghi mô phỏng trong môi trường học tập.

Ghi nhận “đã gọi lại” không làm mục hàng đợi trở lại `WAITING`, không giữ chỗ và không cho phép bỏ qua người đang được phục vụ. Kết quả “chưa có phản hồi” khác với “đã xác nhận có mặt”. Cũng không được ghi “đã nhận thông báo” nếu hệ thống chỉ có bằng chứng tạo yêu cầu gọi lại.

### 4.2. Quay lại là quyết định tiếp tục chờ

Khi người bệnh quay lại, nhân viên kiểm tra định danh tối thiểu theo quyền, xác nhận đúng lượt khám và công việc, rồi gửi yêu cầu xếp lại. Hệ thống kiểm tra điều kiện hiện hành trước khi tạo mục mới.

Trong quy tắc giả lập, một mục đã bỏ lượt không được mở lại để tiếp tục dùng số thứ tự cũ. Thay vào đó:

1. Khép mục cũ với kết cục “đã được xếp lại”.
2. Tạo mục mới, liên kết ngược về mục cũ.
3. Cấp số thứ tự mới theo thời điểm giao dịch được chấp nhận.
4. Tính vị trí mới từ hàng đang chờ tại thời điểm đó.

Cách biểu diễn này giữ được cả lịch sử bỏ lượt và một mốc bắt đầu chờ mới. Nếu mục mới tiếp tục bỏ lượt, lịch sử hình thành một chuỗi thay thế có liên kết, không ghi đè lên lần cũ. Cơ sở phải quy định riêng giới hạn số đợt được xếp lại; ví dụ trong bài chỉ xử lý một đợt, không ngầm cấp quyền lặp vô hạn.

## 5. Vòng đời mục hàng đợi

| Trạng thái | Ý nghĩa | Có nằm trong tập đang chờ để tính vị trí không? |
|---|---|---|
| `WAITING` | Đủ điều kiện chờ được gọi | Có |
| `CALLED` | Đã được chọn và đang chờ xác nhận tại quầy | Không; hiển thị riêng là đang gọi |
| `SERVING` | Đã bắt đầu phục vụ | Không |
| `COMPLETED` | Hoàn thành công việc của mục hàng đợi | Không |
| `MISSED_PENDING` | Đã xác nhận bỏ lượt, còn chờ quyết định gọi lại/quay lại | Không |
| `MISSED_REQUEUED` | Mục bỏ lượt đã được thay bằng mục mới | Không; trạng thái kết thúc của mục cũ |
| `MISSED_CLOSED` | Đợt bỏ lượt đã khép mà không xếp lại | Không |
| `WITHDRAWN` | Đã được rút khỏi hàng đợi theo một yêu cầu có quyền | Không |

`MISSED_REQUEUED`, `MISSED_CLOSED`, `WITHDRAWN` và `COMPLETED` là kết thúc đối với chính mục đó. Không sửa mục kết thúc thành `WAITING` để tiết kiệm thao tác.

```mermaid
stateDiagram-v2
    [*] --> WAITING
    WAITING --> CALLED: Chọn gọi theo thứ tự
    CALLED --> SERVING: Xác nhận có mặt và bắt đầu
    SERVING --> COMPLETED: Hoàn thành công việc
    CALLED --> MISSED_PENDING: Xác nhận bỏ lượt
    MISSED_PENDING --> MISSED_PENDING: Ghi nhận gọi lại, chưa xếp lại
    MISSED_PENDING --> MISSED_REQUEUED: Chấp nhận quay lại, tạo mục mới
    MISSED_PENDING --> MISSED_CLOSED: Hết hạn hoặc khép theo lý do có quyền
    WAITING --> WITHDRAWN: Rút khỏi hàng đợi
    CALLED --> WITHDRAWN: Rút khỏi hàng đợi
    MISSED_REQUEUED --> [*]
    MISSED_CLOSED --> [*]
    WITHDRAWN --> [*]
    COMPLETED --> [*]
```

Sơ đồ mô tả vòng đời của **một** mục. Mũi tên sang `MISSED_REQUEUED` đi kèm việc tạo **một mục khác** ở `WAITING`, không có nghĩa mục cũ quay về chờ. Trường hợp rút khi đang `SERVING` cần quy trình kết thúc/chuyển giao công việc đang làm riêng; không áp dụng nút rút hàng đợi thông thường.

Đợt đã khép vì hết hạn có thể là nguồn tham chiếu cho một yêu cầu ngoại lệ. Nếu quản lý phê duyệt tiếp tục, hệ thống tạo mục mới và sự kiện ngoại lệ có liên kết, giữ nguyên kết cục hết hạn của mục cũ. Không xóa dấu vết hết hạn hoặc giả lập rằng người bệnh đã quay lại đúng giờ.

## 6. Dữ liệu cần có để giải thích một lần xếp lại

### 6.1. Mục hàng đợi

| Nhóm trường | Nội dung tối thiểu |
|---|---|
| Định danh | `queueEntryId`, `queueId`, `queueSessionId`, `displayToken` |
| Ngữ cảnh | `patientId`, `visitId`, `appointmentId` nếu có, `workItemId`, `serviceRequestId` nếu có |
| Thứ tự | `joinedAt`, `joinSequence`, `state`, `entryVersion` |
| Bỏ lượt | `missedAt`, `returnDeadline`, `policyVersion`, `missedReasonCode` |
| Liên kết | `previousEntryId`, `successorEntryId` khi có |
| Chủ sở hữu | Nhóm/quầy đang chịu trách nhiệm, người thực hiện thay đổi cuối |

`workItemId` là định danh ngữ cảnh công việc ổn định, chẳng hạn `ORDER/SO-300`. Nếu hàng đợi tiếp nhận chưa có yêu cầu dịch vụ, có thể dùng định danh công việc tiếp nhận đã được hệ thống cấp thay vì tự tạo một chỉ định giả. Trường này giúp tránh dùng định danh người bệnh làm khóa chống trùng cho mọi công việc.

Một người có thể có các công việc hợp lệ khác nhau. Vì vậy quy tắc chống trùng không nên là “mỗi người chỉ có một mục trong mọi hàng đợi”. Trong bài, giới hạn được đặt theo:

```text
(queueSessionId, queuePurpose, workItemId)
```

Với một khóa trên, chỉ được tồn tại tối đa một mục **chưa khép**, gồm `WAITING`, `CALLED`, `SERVING` hoặc `MISSED_PENDING`. Trong giao dịch xếp lại, mục cũ phải khép trước hoặc đồng thời với việc thêm mục mới để vẫn giữ bất biến này. Một mục `MISSED_PENDING` không chiếm vị trí chờ, nhưng vẫn ngăn việc cấp thêm mục thường lệ để lách thao tác xếp lại.

### 6.2. Lần gọi lại và quyết định xếp lại

Không gộp tất cả vào một ô ghi chú có thể sửa tự do. Nên tách:

- **Bản ghi lần gọi lại:** mục nguồn, số lần, thời điểm, người thực hiện, kết quả và dấu hiệu mô phỏng.
- **Yêu cầu quay lại:** mã yêu cầu, mục nguồn, người đề nghị, thời điểm nhận ở máy chủ, phiên bản đã đọc.
- **Quyết định:** chấp nhận/từ chối, mã lý do, người quyết định, phiên bản quy tắc và tham chiếu phê duyệt nếu là ngoại lệ.
- **Kết quả:** mục mới được tạo, số thứ tự mới, thứ tự nhập mới và vị trí tại ảnh chụp hàng đợi khi cam kết.

Khóa yêu cầu chống lặp giúp một thao tác được thử lại không tạo thêm mục mới. Cùng khóa, cùng nội dung thì trả lại kết quả đã có; cùng khóa nhưng đổi mục nguồn hoặc đổi nội dung thì phải báo xung đột, không dùng kết quả cũ cho yêu cầu khác.

## 7. Xác định vị trí mới một cách kiểm chứng được

Theo R06, người quay lại thường lệ vào cuối tập `WAITING` của cùng phiên và cùng phạm vi xếp hàng. Thứ tự được xác định bằng `joinSequence` tăng đơn điệu do máy chủ cấp trong giao dịch, không phải bằng số hiển thị người dùng tự nhập.

```text
positionAtCommit = 1 + số mục WAITING đứng trước mục mới
```

Với FIFO trong ví dụ, các mục `WAITING` có `joinSequence` nhỏ hơn đứng trước. Không đếm mục `CALLED`, `SERVING` hoặc `MISSED_PENDING` vào vị trí chờ. Nếu hàng đợi sử dụng chính sách hành chính khác trong thực tế, phải mô tả rõ bộ so sánh thứ tự và cách giải thích cho người dùng; bài này không tự thêm làn ưu tiên.

“Số Q-021” và “vị trí chờ thứ 3” là hai giá trị khác nhau:

- `displayToken = Q-021` là mã gọi số của mục mới trong phiên, không đổi theo mỗi lần hàng đợi dịch chuyển.
- `positionAtCommit = 3` là vị trí tại một thời điểm và một phiên bản hàng đợi cụ thể.
- Khi một mục phía trước được gọi, vị trí hiện tại có thể còn 2 trong khi mã vẫn là Q-021.
- Vị trí không phải thời gian chờ bảo đảm. Không suy ra “còn 6 phút” nếu không có mô hình và dữ liệu riêng đủ cơ sở.

Màn hình xác nhận có thể thể hiện: “Đã xếp lại với số Q-021. Có 2 mục đang chờ phía trước tại 10:05:00; vị trí có thể thay đổi khi hàng đợi tiếp tục xử lý.” Đây là nội dung giao diện giả lập, không phải tin nhắn đã gửi.

## 8. Sản phẩm mẫu: ca vận hành xuyên suốt

### 8.1. Dữ kiện ban đầu

Mọi dữ liệu dưới đây là giả lập; thời gian trình bày theo `UTC+07:00` trong cùng một ngày học tập.

| Đối tượng | Dữ liệu |
|---|---|
| Hồ sơ | `P-900` |
| Lịch hẹn | `AP-700`, đã được ghi nhận đến theo quy trình tiếp nhận trước đó |
| Lượt khám | `V-800`, đang mở ở mức vận hành |
| Công việc | `workItemId = ORDER/SO-300`, yêu cầu dịch vụ `SO-300` còn hiệu lực về mặt hành chính |
| Hàng đợi/phiên | `Q-TN` / `QS-01`, đang mở |
| Mục ban đầu | `QE-017`, mã `Q-017`, trạng thái `CALLED`, lần gọi ban đầu lúc 10:00:00 |
| Phiên bản quy tắc | `ADM-QUEUE-v1`, cửa sổ 5 phút, tối đa 2 lần gọi lại |

Khoản phí giả lập của `SO-300` là 300.000 đồng. Phần người bệnh chịu là 120.000 đồng đã thu; phần bên bảo hiểm giả lập chịu là 180.000 đồng đang chờ đối chiếu/thu. Các số tiền được dùng để kiểm chứng không có tác động tài chính ngầm, không đại diện quy định quyền lợi bảo hiểm thực tế.

### 8.2. Diễn biến và hậu điều kiện

| Thời điểm | Sự kiện giả lập | Kết quả cần quan sát |
|---|---|---|
| 10:00:00 | Quầy A gọi `Q-017` lần ban đầu | `QE-017 = CALLED`, chưa ghi bỏ lượt |
| 10:02:00 | Nhân viên quầy A xác nhận người bệnh chưa có mặt theo quy trình | `QE-017 = MISSED_PENDING`, `returnDeadline = 10:07:00`; không hủy `AP-700`, `V-800`, `SO-300` |
| 10:02:10 | Quầy tiếp tục gọi `Q-018` | Người đang chờ khác được phục vụ, không để chỗ trống chờ vô hạn |
| 10:02:30 | `QE-018` bắt đầu được phục vụ | `QE-018 = SERVING`; không bị kéo lùi khi người cũ quay lại |
| 10:04:00 | Ghi nhận gọi lại lần 1 cho `QE-017`, kết quả giả lập chưa có phản hồi | `QE-017` vẫn `MISSED_PENDING`, hạn vẫn 10:07:00 |
| 10:05:00 | Người bệnh quay lại; nhân viên xác minh và gửi `RQ-900` | Hệ thống kiểm tra và chấp nhận trong hạn; khép mục cũ, tạo `QE-021` ở cuối hàng |
| 10:05:02 | Một công việc khác được nhập vào hàng đợi thành `QE-022` | Có thứ tự nhập sau `QE-021`, không làm đổi mã gọi số của `QE-021` |

Ngay trước giao dịch lúc 10:05:00, trạng thái liên quan là:

| Mục | Trạng thái | Thứ tự nhập | Có trong tập chờ? |
|---|---|---:|---|
| `QE-017` | `MISSED_PENDING` | 17 | Không |
| `QE-018` | `SERVING` | 18 | Không |
| `QE-019` | `WAITING` | 19 | Có |
| `QE-020` | `WAITING` | 20 | Có |

Giao dịch `RQ-900` tạo kết quả:

```text
Nguồn:
  queueEntryId: QE-017
  state: MISSED_REQUEUED
  successorEntryId: QE-021

Mục mới:
  queueEntryId: QE-021
  displayToken: Q-021
  previousEntryId: QE-017
  workItemId: ORDER/SO-300
  visitId: V-800
  joinSequence: 21
  joinedAt: 10:05:00+07:00
  state: WAITING

Ảnh chụp khi cam kết:
  waitingOrder: [QE-019, QE-020, QE-021]
  positionAtCommit(QE-021): 3
  waitingAhead: 2
  decision: ACCEPTED_STANDARD_RETURN
  simulationOnly: true
```

`QE-017` không được cộng thêm vào tập chờ. `QE-018` đang phục vụ cũng không được tính là người đang chờ phía trước. Sau khi `QE-022` vào, thứ tự chờ là `[QE-019, QE-020, QE-021, QE-022]`. Khi `QE-019` được chọn gọi, vị trí chờ hiện tại của `QE-021` trở thành 2. Các giá trị 3 và 2 đều đúng nếu gắn đúng thời điểm và phiên bản hàng đợi.

### 8.3. Đối chiếu các đối tượng khác

Sau giao dịch xếp lại, phải kiểm tra được:

- Vẫn dùng `P-900`, không tạo hoặc gộp hồ sơ người bệnh.
- `AP-700` không bị chuyển thành vắng hẹn hoặc hủy bởi thao tác hàng đợi.
- `V-800` vẫn là lượt vận hành ban đầu, không sinh lượt khám thứ hai.
- `SO-300` không bị nhân đôi, hủy hoặc coi là đã hoàn thành.
- Tổng phí vẫn 300.000 đồng; người bệnh chịu 120.000 đồng, bên bảo hiểm giả lập chịu 180.000 đồng.
- Đã thu của người bệnh vẫn 120.000 đồng, phải thu bên bảo hiểm vẫn 180.000 đồng; không xuất hóa đơn mới, không hoàn tiền chỉ vì bỏ lượt.
- Không tạo kết quả hoặc đổi phiên bản kết quả nào.

Đó là ranh giới tác động cần kiểm chứng, không chỉ là một dòng cam kết trên màn hình.

### 8.4. Vì sao chọn thiết kế này?

1. **Tách lần gọi và mục hàng đợi:** Bản ghi lúc 10:04 chỉ phản ánh một lần tác nghiệp. Nhờ đó, số lần gọi không bị dùng nhầm để đếm số người đang chờ hoặc làm bằng chứng người bệnh đã quay lại.
2. **Thay thế có liên kết thay vì sửa mục cũ:** `QE-017` giữ được kết cục bỏ lượt; `QE-021` có mốc bắt đầu chờ mới. Cặp `successorEntryId`/`previousEntryId` cho phép tái dựng cả chuỗi mà không biến một người thành hai người trong báo cáo.
3. **Cam kết cùng giao dịch:** Khép nguồn, tạo đích, cấp `joinSequence` và ghi kết quả yêu cầu phải nhất quán. Nhờ vậy, bấm lại `RQ-900` hoặc hai quầy cùng xử lý không thể tạo hai mục mới cho một đợt.
4. **Lưu vị trí kèm ảnh chụp:** Vị trí 3 tại 10:05 khác vị trí hiện tại 2 sau khi gọi `QE-019`. Mã `Q-021` ổn định, còn vị trí là giá trị theo thời điểm; không dùng phép trừ mã gọi số để suy ra vị trí.

### 8.5. Nhánh ngoại lệ có kết quả kiểm chứng

Xét một nhánh **độc lập** thay cho sự kiện quay lại lúc 10:05: `QE-017` chưa được xếp lại, còn `MISSED_PENDING`, nhưng yêu cầu đến máy chủ đúng 10:07:00. Hệ thống từ chối thường lệ theo R07, ghi lý do hết hạn và khép nguồn thành `MISSED_CLOSED`; không tạo `QE-021`, không đổi hạn bằng một lần gọi nữa.

Nếu sau đó quản lý đúng phạm vi phê duyệt ngoại lệ, chỉ được tiếp tục khi `QS-01` còn mở, công việc còn hiệu lực và không có mục chưa khép trùng khóa công việc. Quyết định mới phải tham chiếu mục nguồn, người duyệt, lý do và phiên bản quy tắc; tạo mục đích ở cuối hàng hiện hành, giữ nguyên kết cục hết hạn của nguồn. Liên kết nguồn/kế tiếp và kiểm soát một đích cho một nguồn vẫn áp dụng. Mã và vị trí đích phải được cấp lại tại giao dịch này, không lấy lại ảnh chụp 10:05 của nhánh thành công.

Nếu `SO-300` đã bị hủy hoặc phiên đã đóng, phê duyệt ngoại lệ hàng đợi không tự phục hồi dịch vụ hay mở lại phiên. Kết quả là chưa tạo mục mới và chuyển trách nhiệm cho bộ phận có quyền; khoản đã thu 120.000 đồng vẫn phải được đối chiếu trong quy trình dịch vụ/thu phí riêng.

## 9. Luồng xử lý và quyền sở hữu

```mermaid
sequenceDiagram
    participant NV as Nhân viên quầy được phân công
    participant HD as Nghiệp vụ hàng đợi giả lập
    participant QL as Quản lý hàng đợi
    participant NK as Nhật ký
    NV->>HD: Xác nhận bỏ lượt với phiên bản mục
    HD->>HD: Chuyển MISSED_PENDING, chốt hạn và policyVersion
    HD->>NK: Ghi sự kiện bỏ lượt
    NV->>HD: Ghi nhận một lần gọi lại mô phỏng
    HD->>NK: Ghi lần gọi, không đổi vị trí
    NV->>HD: Yêu cầu quay lại, requestId và phiên bản
    HD->>HD: Kiểm quyền, thời hạn, phiên mở, ngữ cảnh và chống trùng
    alt Đủ điều kiện thường lệ
        HD->>HD: Một giao dịch khép mục cũ và tạo mục mới cuối hàng
        HD->>NK: Ghi liên kết cũ/mới và ảnh chụp thứ tự
        HD-->>NV: Mã mới, vị trí tại thời điểm cam kết
    else Hết hạn
        HD-->>NV: Từ chối thường lệ, không tạo mục mới
        NV->>QL: Tạo yêu cầu ngoại lệ nội bộ giả lập nếu có nhu cầu
        QL-->>HD: Quyết định có lý do trong phạm vi được giao
        HD->>NK: Ghi quyết định ngoại lệ và kết quả riêng
    else Mất hiệu lực hoặc xung đột
        HD-->>NV: Báo lý do cụ thể, yêu cầu đọc trạng thái mới
    end
```

Mọi người tham gia và sự kiện trong sơ đồ là vai trò/mô phỏng, không phải yêu cầu thực hiện liên hệ thật.

| Vai trò | Được thực hiện | Giới hạn |
|---|---|---|
| Nhân viên quầy phụ trách | Xác nhận bỏ lượt, ghi nhận gọi lại, xác minh quay lại, xếp lại thường lệ trong phạm vi được giao | Không tự đổi hạn, sửa thứ tự cũ hoặc duyệt ngoại lệ của chính mình |
| Người quản lý hàng đợi | Sở hữu quy tắc hành chính, xử lý ngoại lệ sau hạn theo phạm vi được cấp | Phải lưu lý do và phiên bản quyết định; không có quyền lâm sàng hay tài chính chỉ từ vai trò này |
| Bộ phận tiếp nhận/lịch hẹn | Xử lý sai định danh, tình trạng lịch hẹn/lượt khám trong quy trình của bộ phận | Không dùng việc sửa hàng đợi để né kiểm tra lịch hẹn/lượt |
| Bộ phận dịch vụ và thu phí | Xử lý hiệu lực công việc, hủy dịch vụ/đối chiếu khoản đã thu theo quyền riêng | Việc chuyển họ xử lý không phải tự động hủy dịch vụ hoặc hoàn tiền |
| Hỗ trợ kỹ thuật | Kiểm tra lỗi bằng dữ liệu vận hành tối thiểu, phục hồi theo quy trình có kiểm soát | Không sửa trực tiếp lịch sử nghiệp vụ để làm cho báo cáo “khớp” |
| Người kiểm tra | Xem lịch sử thuộc phạm vi được cho phép | Không thay đổi quyết định hoặc xem toàn bộ hồ sơ ngoài nhu cầu |

Chủ sở hữu nghiệp vụ là quản lý hàng đợi/phụ trách vận hành điểm phục vụ. Một mục `MISSED_PENDING` vẫn phải có quầy hoặc nhóm chịu trách nhiệm; không được trở thành mục “không ai nhận” khi đổi ca. Bàn giao ca cần liệt kê mục đang chờ xử lý, hạn còn lại và người nhận, không sao chép dữ liệu y tế không cần thiết vào ghi chú.

## 10. Bảng quyết định cho các nhánh quan trọng

| Điều kiện khi nhận yêu cầu | Xử lý | Không được làm |
|---|---|---|
| `MISSED_PENDING`, trong hạn, cùng phiên mở, ngữ cảnh còn hiệu lực, đủ quyền | Xếp lại cuối hàng bằng giao dịch cũ/mới | Khôi phục thứ tự 17 hoặc chen trước `QE-019` |
| Trong hạn nhưng chưa xác minh đúng người/công việc | Tạm dừng quyết định, yêu cầu xác minh theo quyền | Công khai đầy đủ thông tin hồ sơ trên bảng gọi số |
| Đã gọi lại đủ 2 lần nhưng người bệnh tự quay lại trước hạn | Vẫn xét quay lại theo R06; trần số lần gọi không phải trần quyền quay lại | Tự từ chối chỉ vì đã hết số lần gọi lại |
| Đúng hạn hoặc sau hạn | Từ chối luồng thường lệ; khép đợt theo hạn và cho phép tạo yêu cầu ngoại lệ riêng nếu cần | Gia hạn bằng cách ghi thêm một lần gọi lại |
| Mục cũ đã có `successorEntryId` | Trả thông tin mục kế tiếp cho người có quyền; không tạo thêm | Cấp thêm số mới vì màn hình cũ chưa cập nhật |
| Mục đang `CALLED` hoặc `SERVING` | Không coi là đợt quay lại từ bỏ lượt; đọc trạng thái mới | Chuyển ngược về `WAITING` để hợp thức hóa yêu cầu |
| Người bệnh đề nghị không tiếp tục chờ | Ghi nhận rút/khép hàng đợi theo trạng thái và quyền | Tự hủy cả lịch hẹn, lượt khám và dịch vụ |
| Công việc đã bị hủy bởi quy trình khác | Từ chối xếp lại, chuyển đúng bộ phận kiểm tra | Tự mở lại dịch vụ hoặc hoàn tiền tại màn hình hàng đợi |
| Phiên hàng đợi đã đóng | Từ chối tạo mục trong phiên đó, ghi kết quả và chuyển người có quyền xử lý | Đẩy sang phiên/ngày khác mà không có quyết định riêng |
| Hồ sơ nghi trùng hoặc không khớp | Dừng cấp mục mới cho đến khi đúng định danh được xác minh | Tự gộp hồ sơ hoặc dùng quyền xếp hàng để chọn đại hồ sơ |
| Yêu cầu chèn lên trước vì lý do hành chính | Tách thành ngoại lệ điều chỉnh thứ tự, yêu cầu quyền và lý do riêng | Dùng nhãn “gọi lại” để che giấu việc vượt thứ tự |

Nếu một công việc bị hủy sau khi đã thu tiền, màn hình hàng đợi chỉ thể hiện không còn đủ điều kiện xếp lại và tham chiếu quy trình dịch vụ/thu phí có quyền. Việc có hoàn tiền hay không, ai chịu khoản phí và lúc nào hoàn phải do quy trình đó quyết định. Đối với kết quả bị điều chỉnh, hàng đợi cũng chỉ tham chiếu trạng thái được phép sử dụng; không sửa kết quả, không xóa phiên bản và không coi gọi lại là bằng chứng một kết quả mới đã phát hành.

## 11. Tính nguyên vẹn khi nhiều nhân viên thao tác

### 11.1. Hai quầy cùng xếp lại

Quầy A và quầy B cùng đọc `QE-017` ở phiên bản 7. Nếu cả hai đều bấm xếp lại, chỉ một giao dịch được phép:

- Xác nhận mục vẫn là `MISSED_PENDING` và phiên bản vẫn phù hợp.
- Khép mục cũ, tạo mục kế tiếp, cấp thứ tự mới và ghi nhật ký.
- Cam kết tất cả cùng nhau.

Giao dịch còn lại phải nhận kết quả đã xử lý hoặc xung đột có hướng dẫn đọc lại. Không được tạo `QE-021` và `QE-022` cho cùng đợt bỏ lượt. Ngoài kiểm tra phiên bản, cần ràng buộc một mục nguồn chỉ có tối đa một mục kế tiếp và khóa chống trùng theo ngữ cảnh công việc.

### 11.2. Hết hạn đồng thời với quay lại

Một tác vụ tự động có thể đang khép các đợt hết hạn trong khi nhân viên gửi yêu cầu quay lại. Kiểm tra trạng thái và thời gian phải diễn ra trong cùng giao dịch có kiểm soát cạnh tranh. Không dựa duy nhất vào việc tác vụ hết hạn đã chạy hay chưa:

- Đến máy chủ trước hạn vẫn phải vượt mọi kiểm tra trạng thái/ngữ cảnh tại thời điểm quyết định.
- Đến máy chủ từ hạn trở đi bị từ chối thường lệ dù trạng thái màn hình còn `MISSED_PENDING`.
- Nếu yêu cầu đúng giờ đã được hệ thống chấp nhận vào xử lý, cần lưu thời điểm nhận đáng tin cậy và thứ tự quyết định để tái dựng kết quả; không để hai kết cục cùng thắng.

Thiết kế phải chốt một điểm quyết định nhất quán. Trong bài, máy chủ ghi `serverReceivedAt` sau khi xác thực yêu cầu và dùng mốc đó trong giao dịch, nhưng giao dịch vẫn phải thấy mục nguồn chưa có quyết định kết thúc khác. Một yêu cầu chậm hoặc bị xung đột không được hứa trước rằng chắc chắn được xếp lại chỉ vì thiết bị hiển thị còn hạn.

### 11.3. Mất phản hồi sau khi đã cam kết

Quầy không nhận được phản hồi không chứng minh giao dịch thất bại. Thử lại bằng cùng `requestId` phải trả về cùng `QE-021`, không phát hành số mới. Nếu không biết kết quả, giao diện nên hiện “Đang kiểm tra kết quả yêu cầu”, khóa thao tác tạo mới trùng và tra cứu kết quả theo mã yêu cầu.

### 11.4. Phiên đóng trong lúc đang xếp lại

Thao tác đóng phiên và thao tác xếp lại phải được điều phối trên cùng trạng thái phiên có phiên bản. Nếu đóng phiên đã có hiệu lực trước quyết định, yêu cầu bị từ chối. Nếu xếp lại cam kết trước, thao tác đóng phiên phải nhìn thấy mục mới và xử lý tồn đọng theo quy tắc đóng phiên riêng, không làm mục đó biến mất.

Không tự chuyển sang hàng đợi khác khi có lỗi. Chuyển hàng cần xác định bên giao, bên nhận, phạm vi công việc và quy tắc thứ tự đích. Chỉ ghi kết quả chuyển khi cả việc khép nguồn và tiếp nhận đích được kiểm soát, không để một công việc đồng thời ở hai hàng hoặc mất khỏi cả hai.

## 12. Nhật ký, quyền truy cập và dấu vết giải trình

Một chuỗi sự kiện mẫu cho ca trên:

```text
EV-01 | 10:00:00 | InitialCallRecorded    | QE-017 | actor=STAFF-A
EV-02 | 10:02:00 | MissedConfirmed        | QE-017 | deadline=10:07:00
EV-03 | 10:04:00 | RecallAttemptRecorded  | QE-017 | recallNo=1 | outcome=NO_RESPONSE
EV-04 | 10:05:00 | ReturnAccepted         | requestId=RQ-900 | source=QE-017
EV-05 | 10:05:00 | QueueEntryReplaced     | source=QE-017 | target=QE-021
EV-06 | 10:05:00 | NewPositionRecorded    | target=QE-021 | waitingAhead=2

Tất cả sự kiện: simulationOnly=true
```

Các sự kiện của giao dịch xếp lại cùng mang mã tương quan, mã giao dịch và phiên bản hàng đợi. Nhật ký cần đủ để trả lời: ai xác nhận bỏ lượt, ai gọi lại, ai xác minh quay lại, hệ thống dùng hạn nào, vì sao người này được xếp vị trí mới và ai phê duyệt nếu có ngoại lệ.

Dấu vết tối thiểu gồm trạng thái trước/sau, thời điểm xảy ra và thời điểm hệ thống ghi nhận nếu khác nhau, định danh tác nhân, vai trò, phạm vi quầy/phiên, mã lý do và liên kết đối tượng. Ghi nhận muộn phải thể hiện là ghi nhận muộn; không lùi thời gian nghiệp vụ để giả vờ yêu cầu đến trước hạn. Sửa một ghi nhận sai cần sự kiện hiệu chỉnh có quyền, không xóa bản ghi gốc.

Một nhân viên hàng đợi chỉ cần biết dữ liệu nhận diện và vận hành trong phạm vi được giao. Bảng hiển thị công khai nên dùng mã gọi số, không hiển thị đầy đủ họ tên, số giấy tờ, nội dung dịch vụ nhạy cảm hoặc ghi chú điều trị. Nhật ký hỗ trợ kỹ thuật không cần sao chép toàn bộ hồ sơ. Thời hạn lưu và quyền xem lịch sử phải theo chính sách được cơ sở phê duyệt; bài không tự đặt quy định pháp lý về lưu trữ.

Việc tài khoản có thể đọc mục hàng đợi không có nghĩa tài khoản đó được sửa lịch hẹn, hủy dịch vụ, hoàn tiền, gộp hồ sơ hay điều chỉnh kết quả. Phân quyền cần kiểm tra trên máy chủ theo từng hành động và phạm vi đối tượng, không chỉ ẩn nút trên giao diện.

## 13. Giao diện giúp người dùng không hiểu sai

Màn hình nội bộ cho đợt bỏ lượt nên đặt cạnh nhau các thông tin:

- Số cũ và trạng thái hiện tại.
- Thời điểm xác nhận bỏ lượt, hạn quay lại, số lần gọi lại đã ghi nhận.
- Quầy/nhóm đang chịu trách nhiệm.
- Mục mới nếu đã xếp lại và mối liên kết về mục cũ.
- Lý do một thao tác đang bị chặn và bước xử lý thuộc thẩm quyền nào.

Các nút cần phân biệt rõ: “Ghi nhận gọi lại”, “Xác nhận quay lại và xếp cuối hàng”, “Rút khỏi hàng đợi”, “Yêu cầu ngoại lệ”. Không dùng cùng một nút cho cả gọi lại và cấp số mới.

Trước khi xếp lại, bản xem trước có thể nói “Dự kiến cuối hàng hiện có 2 mục đang chờ”. Sau cam kết mới hiển thị kết quả xác định “Đã tạo Q-021; vị trí chờ lúc ghi nhận: 3”. Nếu ảnh chụp hàng đợi đã thay đổi, phải tính lại thay vì lưu bản xem trước thành kết quả chính thức.

Ví dụ các thông báo giả lập:

| Trường hợp | Nội dung phù hợp |
|---|---|
| Trong hạn, thành công | “Đã xếp lại với số Q-021. Mục cũ Q-017 đã khép do xếp lại.” |
| Hết hạn | “Đã hết cửa sổ quay lại thường lệ lúc 10:07:00. Chưa cấp số mới. Cần người có quyền xem xét nếu tiếp tục.” |
| Xử lý trùng | “Đợt bỏ lượt này đã được xếp lại thành Q-021. Không tạo thêm số.” |
| Phiên đóng | “Phiên QS-01 đã đóng. Chưa tạo mục mới; chuyển người phụ trách xử lý tồn đọng.” |
| Sai quyền | “Tài khoản không có quyền xếp lại tại quầy này.” |

Không đưa chi tiết hồ sơ của một người khác vào thông báo lỗi để chứng minh đã tìm thấy mục trùng.

## 14. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây dùng dữ liệu giả lập, không yêu cầu gọi người bệnh hoặc gửi thông báo thật.

| Mã | Điều kiện và thao tác | Kết quả có thể kiểm chứng |
|---|---|---|
| AC01 | `QE-017` đang `CALLED`; nhân viên đúng quầy xác nhận bỏ lượt lúc 10:02 | Chuyển `MISSED_PENDING`, chốt hạn 10:07; lịch hẹn/lượt khám/dịch vụ không đổi |
| AC02 | Ghi nhận gọi lại lần 1 lúc 10:04 | Thêm đúng một bản ghi, không chuyển về `WAITING`, không gia hạn |
| AC03 | Đã có 2 lần gọi lại; thử thêm lần 3 | Từ chối ghi thêm lần gọi lại theo quy tắc; giữ đầy đủ lịch sử; không tự kết luận hủy lượt khám |
| AC04 | Quay lại lúc 10:05 khi chỉ `QE-019`, `QE-020` đang chờ | Tạo đúng một mục mới ở vị trí 3, khép mục cũ và lưu liên kết hai chiều |
| AC05 | Đã đủ 2 lần gọi lại nhưng quay lại trước 10:07 | Vẫn đánh giá được điều kiện xếp lại, không từ chối chỉ vì số lần gọi |
| AC06 | Yêu cầu đến đúng 10:07:00 | Từ chối thường lệ; không có mục mới; lưu lý do hết hạn |
| AC07 | Gửi lại `RQ-900` sau khi mất phản hồi | Trả lại cùng `QE-021`, không có số thứ tự hay khoản phí phát sinh thêm |
| AC08 | Hai quầy đồng thời xếp lại cùng mục nguồn | Chỉ một mục kế tiếp tồn tại; quầy còn lại thấy kết quả đã xử lý hoặc xung đột |
| AC09 | Nhân viên ngoài phạm vi quầy/phiên yêu cầu xếp lại | Từ chối ở máy chủ; không làm lộ thông tin hồ sơ ngoài quyền |
| AC10 | Mục đã được xếp lại rồi người dùng mở màn hình cũ | Không tái mở `QE-017`; hiển thị liên kết được phép xem tới mục mới |
| AC11 | `SO-300` đã bị hủy theo quy trình dịch vụ | Không xếp lại cho công việc đã mất hiệu lực; không tự phục hồi dịch vụ, thu lại hoặc hoàn tiền |
| AC12 | Phiên đóng trước lúc quyết định | Không tạo mục mới trong phiên đóng; lưu kết quả và chủ sở hữu bước xử lý tiếp |
| AC13 | Quay lại sau hạn và được phê duyệt ngoại lệ hợp lệ | Tạo mục mới cuối hàng, tham chiếu phê duyệt; giữ kết cục hết hạn của mục cũ |
| AC14 | Đối chiếu ca thành công với tài chính và kết quả | Phí 300.000 đồng, phần chịu 120.000/180.000 đồng, đã thu/phải thu và phiên bản kết quả đều không bị đổi bởi xếp lại |

Khi kiểm tra AC08 hoặc AC12, phải đối chiếu dữ liệu đã cam kết và nhật ký chứ không chỉ chụp hai màn hình. Một màn hình thành công và một màn hình báo lỗi vẫn có thể che giấu hai mục mới nếu không kiểm tra bất biến.

## 15. Chỉ số vận hành không làm sai bản chất dữ liệu

Đếm theo đơn vị rõ ràng giúp tránh biến một lần gọi thành nhiều “người bỏ khám”:

| Chỉ số | Đơn vị và lưu ý |
|---|---|
| Số đợt bỏ lượt | Số mục đã chuyển vào `MISSED_PENDING`, không phải số lần gọi lại |
| Số lần gọi lại | Số bản ghi gọi lại hợp lệ; một đợt có thể có nhiều lần |
| Số đợt được xếp lại | Số mục nguồn có một mục kế tiếp được tạo thành công |
| Tỷ lệ xếp lại | Đợt bỏ lượt được xếp lại / đợt bỏ lượt trong cùng tập và kỳ đã định nghĩa |
| Thời gian quay lại | Thời điểm được xác nhận quay lại trừ `missedAt`; không suy ra thời điểm thực tế có mặt nếu không có bằng chứng |
| Thời gian chờ lần mới | Từ `joinedAt` của mục mới đến lần được gọi theo định nghĩa chỉ số |
| Tổng thời gian hành trình | Chỉ tính khi có định nghĩa riêng để nối các mục cũ/mới và loại trừ hoặc ghi rõ khoảng không chờ |

Trong ca mẫu có một đợt bỏ lượt, một lần gọi lại và một lần xếp lại. Không báo thành hai đợt bỏ lượt vì có lần gọi ban đầu và lần gọi lại. Không cộng người này thành hai người bệnh vì tồn tại `QE-017` và `QE-021`. Nếu một đợt chưa hết cửa sổ xử lý, cần thể hiện là còn mở, không vội đưa vào mẫu số “đã xử lý xong”.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Hướng sửa trong phạm vi bài |
|---|---|---|
| Dùng một trạng thái “hủy” cho mọi đối tượng | Hủy nhầm lịch hẹn/dịch vụ, sai tài chính và báo cáo | Tách trạng thái hàng đợi và quy trình hủy của từng đối tượng |
| Gọi lại là tự đưa về đầu hàng | Mất công bằng hành chính, không giải thích được thứ tự | Gọi lại chỉ tạo bản ghi; quay lại hợp lệ tạo mục mới cuối hàng |
| Tái dùng số cũ nhưng thay âm thầm thời điểm vào hàng | Không biết đâu là lịch sử ban đầu | Cấp mục và mã mới, giữ liên kết nguồn/kế tiếp |
| Cho mỗi lần gọi thêm 5 phút | Đợt có thể kéo dài vô hạn | Chốt hạn theo lần xác nhận bỏ lượt và phiên bản quy tắc |
| Chỉ chống bấm đúp ở trình duyệt | Hai quầy vẫn tạo hai mục | Kiểm soát phiên bản, khóa yêu cầu và bất biến dữ liệu tại máy chủ |
| Xác định vị trí bằng số lớn trừ số nhỏ | Sai khi có số đã hoàn thành, rút hoặc bỏ lượt | Đếm trên tập `WAITING` theo bộ so sánh thứ tự |
| Dùng ngày giờ máy quầy để vượt hạn | Kết quả khác nhau giữa thiết bị | Dùng mốc thời gian tin cậy tại máy chủ, ghi nhận lệch nếu cần |
| Đóng mục mà không ghi người chịu trách nhiệm | Người bệnh quay lại không ai xử lý | Mỗi nhánh có chủ sở hữu và thông tin bàn giao |
| Ghi đè nhật ký để sửa thao tác nhầm | Mất khả năng tái dựng ai đã làm gì | Sự kiện hiệu chỉnh có quyền và tham chiếu sự kiện gốc |
| Tự cấp thêm chỉ định khi xếp lại | Nhân đôi dịch vụ, khoản thu và công việc | Giữ nguyên ngữ cảnh công việc; chỉ tạo mục hàng đợi mới |

## Bài thực hành

Các bài độc lập với nhau và với ca `QE-017`; mọi dữ liệu, thời điểm và quyết định đều giả lập. Dùng R01–R10 trừ khi đề nêu rõ một biến thể; không thao tác trên hệ thống thật.

### Bài 1. Tính vị trí, không trừ mã gọi số

Trong phiên `QS-B1` đang mở, ảnh chụp trước cam kết có `E-031 = WAITING` với thứ tự nhập 31, `E-032 = SERVING` với thứ tự 32, `E-033 = MISSED_PENDING` với thứ tự 33 và `E-034 = WAITING` với thứ tự 34. Một công việc khác `WK-B1` quay lại hợp lệ từ mục nguồn `E-030`, được cấp đích `E-035`, mã `Q-035`, thứ tự nhập 35. Sau cam kết, `E-031` được gọi.

**Đầu ra:** Liệt kê thứ tự chờ tại cam kết; tính vị trí của `E-035` tại cam kết và sau khi gọi `E-031`; viết một câu thông báo phân biệt mã với vị trí. Nêu trạng thái nguồn và liên kết cần lưu.

### Bài 2. Kiểm thử biên thời gian và trần gọi lại

Ba đợt độc lập `T-A`, `T-B`, `T-C` đều được xác nhận bỏ lượt lúc 09:12:30, áp dụng cửa sổ 5 phút và đã ghi đủ hai lần gọi lại. Mỗi đợt ở một khóa công việc riêng, cùng điều kiện đủ quyền, đúng người, công việc còn hiệu lực và phiên mở. `serverReceivedAt` lần lượt là 09:17:29, 09:17:30 và 09:17:31.

**Đầu ra:** Lập bảng hạn, chấp nhận/từ chối thường lệ, lý do cho từng đợt. Giải thích vì sao đủ hai lần gọi lại không chặn yêu cầu còn hạn và không làm yêu cầu hết hạn được gia hạn.

### Bài 3. Hai quầy và một lần mất phản hồi

`E-B3` đang `MISSED_PENDING`, phiên bản 4, chưa có mục kế tiếp. Quầy A và B có quyền trong cùng phiên, cùng gửi yêu cầu hợp lệ trong hạn với mã `REQ-A` và `REQ-B` khác nhau. A cam kết trước, tạo `E-B3-N`, nhưng không nhận được phản hồi. Sau đó A thử lại đúng nội dung bằng `REQ-A`.

**Đầu ra:** Nêu kết quả hợp lệ ở A, B và lần thử lại; liệt kê ít nhất bốn bằng chứng cần đọc trong dữ liệu/nhật ký để kết luận không có mục trùng. Không coi việc hai yêu cầu có mã khác nhau là hai công việc khác nhau.

### Bài 4. Hết hiệu lực không trao thêm quyền

`E-B4` gắn `SO-B4`, người bệnh quay lại trước hạn trong phiên mở. Công việc đã được bộ phận có quyền hủy theo quy trình riêng; bảng thu phí giả lập ghi tổng phí 500.000 đồng, người bệnh chịu và đã nộp 200.000 đồng, bên chi trả chịu 300.000 đồng chưa thu. Nhân viên quầy chỉ có quyền gọi lại và xếp lại thường lệ, đề nghị cấp mục mới rồi tự đánh dấu hoàn 200.000 đồng.

**Đầu ra:** Viết quyết định xếp lại, thông báo nội bộ không lộ chi tiết hồ sơ, bên chịu trách nhiệm xử lý tiếp và những trường tài chính không được quầy tự sửa. Nêu điều gì còn cần xác minh trước một quyết định hoàn tiền.

### Bài 5. Đặc tả ngoại lệ sau hạn

Đợt `E-B5` đã hết hạn, khép thành `MISSED_CLOSED`, chưa có đích. Phiên `QS-B5` đang mở, công việc còn hiệu lực; chỉ `E-101`, `E-102` đang `WAITING`. Tài khoản `STAFF-X` xem được hàng đợi nhưng không có quyền duyệt ngoại lệ; `MANAGER-Y` có quyền duyệt tại `QS-B5`. Người bệnh đã được xác minh và đề nghị tiếp tục chờ. Chưa có phê duyệt nào.

**Đầu ra:** Viết bốn tiêu chí Given–When–Then cho: nhân viên tự duyệt; quản lý duyệt hợp lệ; gửi lại yêu cầu sau thành công; phiên đóng trước quyết định. Nêu dấu vết phê duyệt, liên kết cũ/mới và vị trí nếu giao dịch hợp lệ cam kết mà tập chờ chưa đổi.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Thứ tự khi cam kết là `[E-031, E-034, E-035]`, nên vị trí mới là 3; sau khi `E-031` rời tập `WAITING`, vị trí còn 2. Không đếm `E-032` đang phục vụ hay `E-033` bỏ lượt. Có thể hiển thị: “Mã Q-035; vị trí chờ lúc xếp lại là 3, vị trí hiện tại là 2.” Nguồn `E-030` thành `MISSED_REQUEUED`, trỏ `successorEntryId` tới `E-035`; đích trỏ ngược `previousEntryId` tới nguồn. Mã gọi số không thay đổi theo vị trí.

**Bài 2.** Cả ba hạn đều là 09:17:30. `T-A` được xét chấp nhận thường lệ vì 09:17:29 nhỏ hơn hạn và các kiểm tra khác đều đạt. `T-B` và `T-C` bị từ chối vì thời điểm nhận bằng hoặc lớn hơn hạn; không tạo mục mới. Hai lần gọi lại chỉ giới hạn số lần tác nghiệp, không giới hạn quyền quay lại trước hạn và không tác động hạn đã chốt. Hai nhánh hết hạn có thể đề nghị ngoại lệ riêng, không mặc nhiên được duyệt.

**Bài 3.** A có kết quả cam kết `E-B3-N` dù giao diện chưa biết; B phải nhận kết quả đã xử lý hoặc xung đột rồi đọc lại, không tạo đích khác. A thử lại `REQ-A` nhận cùng kết quả. Bằng chứng gồm: nguồn đã khép và có đúng một `successorEntryId`; đích có `previousEntryId = E-B3`; chỉ một mục chưa khép cho khóa công việc; bản ghi `REQ-A` gắn cùng kết quả; lịch sử phiên bản nguồn từ 4 sang phiên bản đã xử lý; chuỗi nhật ký có mã giao dịch/tương quan cho quyết định và tạo đích. Khóa yêu cầu chống thử lại không thay thế bất biến một đích cho một nguồn.

**Bài 4.** Từ chối xếp lại vì công việc mất hiệu lực, dù vẫn trong hạn. Thông báo: “Công việc không còn đủ điều kiện xếp lại. Chưa cấp số mới; chuyển bộ phận dịch vụ/thu phí kiểm tra theo quyền.” Bộ phận dịch vụ xác nhận căn cứ hủy và bộ phận thu phí/đối chiếu xử lý trách nhiệm tiền. Quầy không tự đổi tổng phí, phần chịu 200.000/300.000 đồng, số đã thu, phải thu hoặc trạng thái hoàn. Chưa thể kết luận được hoàn 200.000 đồng: cần kiểm tra quyết định hủy, điều kiện hoàn, giao dịch đã thu, người duyệt và phần nghĩa vụ từng bên. Số tiền trong đề không tự trao quyền hay quyết định hoàn.

**Bài 5.** Bốn tiêu chí có thể viết như sau:

1. Given `STAFF-X` chỉ có quyền xem, When tự gửi phê duyệt ngoại lệ, Then máy chủ từ chối, không có mục mới và có dấu vết quyết định quyền; không chỉ ẩn nút trên giao diện.
2. Given `MANAGER-Y` đúng phạm vi, nguồn chưa có đích, công việc còn hiệu lực và phiên mở, When duyệt có lý do rồi giao dịch xếp lại hợp lệ cam kết, Then tạo đúng một đích cuối hàng ở vị trí 3 sau `E-101`, `E-102`; nguồn vẫn `MISSED_CLOSED`. Lưu liên kết nguồn/đích, mã phê duyệt, người duyệt, thời điểm, lý do, phiên bản quy tắc và ảnh chụp vị trí.
3. Given giao dịch đã thành công, When cùng mã yêu cầu và nội dung được thử lại, Then trả cùng đích và phê duyệt liên quan, không cấp thêm số. Yêu cầu khác mã vẫn bị chặn tạo đích thứ hai từ cùng nguồn.
4. Given phiên đã đóng trước điểm quyết định, When xử lý ngoại lệ, Then không tạo mục tại phiên đó, lưu lý do và người phụ trách xử lý tiếp. Quyền duyệt ngoại lệ không tự bao gồm quyền mở lại hoặc chuyển phiên.

Các tiêu chí giữ nguyên dấu vết hết hạn vì phê duyệt sau hạn là một quyết định mới, không sửa lịch sử thành quay lại đúng giờ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lần gọi lại không đủ bằng chứng chuyển mục sang `WAITING`?
2. `MISSED_PENDING` không chiếm vị trí chờ, vậy vì sao vẫn tham gia kiểm tra chống trùng công việc?
3. Vì sao cần lưu cả `policyVersion` lẫn `returnDeadline` thay vì chỉ tính lại hạn từ quy tắc mới nhất?
4. Điều gì sai nếu cho rằng số Q-050 luôn tương ứng vị trí chờ thứ 50?
5. Tài khoản đọc được hàng đợi có mặc nhiên được xem toàn bộ nhật ký và duyệt ngoại lệ không? Vì sao?
6. Khi sửa một sự kiện bỏ lượt đã ghi sai, vì sao cần sự kiện hiệu chỉnh thay cho xóa lịch sử?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lần gọi chỉ chứng minh thao tác được ghi nhận, chưa chứng minh người bệnh có mặt, đúng công việc hoặc còn đủ điều kiện. Phải có xác minh và quyết định xếp lại riêng trước khi tạo mục mới ở `WAITING`.
2. Đợt vẫn chưa có quyết định kết thúc; bỏ nó khỏi kiểm tra chống trùng sẽ cho phép cấp mục mới thường lệ để lách quy trình quay lại. Tập tính vị trí và tập bảo vệ bất biến có mục đích khác nhau.
3. Phiên bản giải thích quy tắc nào đã áp dụng, hạn đã chốt giải thích quyết định thời gian của đợt cụ thể. Tính lại bằng quy tắc mới có thể âm thầm thay đổi quyền quay lại và làm mất khả năng giải trình.
4. Mã là định danh hiển thị trong phiên, không phải số lượng mục đang chờ. Các mục trước đó có thể đã hoàn thành, bỏ lượt hoặc đang phục vụ; vị trí phải tính từ tập `WAITING` và bộ so sánh thứ tự hiện hành.
5. Không. Quyền đọc, quyền tra nhật ký và quyền phê duyệt là các hành động/phạm vi riêng; nhật ký có thể chứa dữ liệu không cần cho quầy. Máy chủ phải kiểm tra từng quyền và giới hạn dữ liệu trả về.
6. Hiệu chỉnh có quyền và tham chiếu sự kiện gốc cho phép tái dựng cả sai sót lẫn cách xử lý. Xóa hoặc lùi thời gian làm mất căn cứ giải thích hạn, thứ tự và người chịu trách nhiệm; hiệu chỉnh cũng không tự cấp quyền chen hàng.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt được hồ sơ, lịch hẹn, lượt khám, công việc/dịch vụ, mục hàng đợi, lần gọi và kết quả bằng các mã riêng.
- [ ] Ghi nhận gọi lại chỉ thêm lịch sử, không đổi vị trí, không gia hạn và không vượt trần hai lần của quy tắc giả lập.
- [ ] Kiểm thử thời điểm trước, đúng và sau hạn bằng thời điểm máy chủ, giữ hạn và phiên bản quy tắc của từng đợt.
- [ ] Xếp lại thường lệ khép nguồn, tạo một đích cuối hàng, liên kết hai chiều và không mở lại nguồn kết thúc.
- [ ] Tính vị trí trên tập `WAITING`, lưu thời điểm/phiên bản ảnh chụp và không suy ra vị trí từ mã gọi số.
- [ ] Thử lại cùng yêu cầu và hai quầy đồng thời đều chỉ tạo tối đa một đích, một mục chưa khép cho khóa công việc.
- [ ] Từ chối khi sai quyền, chưa xác minh định danh, phiên đóng hoặc công việc mất hiệu lực; mỗi nhánh có chủ sở hữu tiếp nhận.
- [ ] Ngoại lệ sau hạn có phê duyệt đúng phạm vi, lý do và liên kết mới nhưng không xóa kết cục hết hạn cũ.
- [ ] Nhật ký tái dựng được tác nhân, trạng thái trước/sau và quyết định; bảng công khai chỉ có dữ liệu tối thiểu được phép.
- [ ] Đối chiếu trước/sau chứng minh không đổi ngầm dịch vụ, phần phí từng bên, số đã thu/phải thu, hoàn tiền hay phiên bản kết quả.
- [ ] Mọi ca chỉ dùng dữ liệu mô phỏng và quy tắc hành chính; không đưa tiêu chí ưu tiên lâm sàng, không gọi điện hoặc gửi thông báo thật.

## 16. Kết luận

Quy trình gọi lại đáng tin cậy phải giải thích được sự khác nhau giữa lần gọi chưa được đáp ứng, một đợt bỏ lượt và một lần tham gia hàng đợi mới. Theo bộ quy tắc hành chính giả lập của bài, người quay lại hợp lệ được cấp mục mới ở cuối hàng, còn mục cũ giữ nguyên dấu vết bỏ lượt và liên kết thay thế.

Chất lượng thiết kế được thể hiện qua bốn điều: có quy tắc thời hạn rõ ràng, có người chịu trách nhiệm cho từng nhánh, không sinh mục trùng khi thao tác đồng thời và không làm thay đổi ngầm lịch hẹn, lượt khám, dịch vụ, tài chính hoặc kết quả. Tất cả xử lý trong bài chỉ là mô hình nghiệp vụ dùng dữ liệu giả lập, không sử dụng tiêu chí lâm sàng và không thực hiện thông báo thật.

## Tài liệu tham khảo

Các trang chính thức dưới đây được dùng để đối chiếu khái niệm và ranh giới thiết kế, không phải căn cứ cho cửa sổ 5 phút, trần hai lần gọi, tên trạng thái `MISSED_*` hay quy tắc vào cuối hàng. Những nội dung đó là mô hình hành chính giả lập của bài, không phải mã trạng thái hoặc quy tắc bắt buộc của FHIR.

1. [HL7 FHIR R4 — Task: Scope, Background and Boundaries](https://hl7.org/fhir/R4/task.html). Tra cứu việc theo dõi trạng thái thực hiện công việc, chủ thể phụ trách và hàng đợi công việc; dùng để phân biệt điều phối công việc với chi tiết của đối tượng được tham chiếu.
2. [HL7 FHIR R4 — Appointment: Scope and Usage](https://hl7.org/fhir/R4/appointment.html). Tra cứu lịch hẹn như một sự kiện được đặt trước và quan hệ với lượt đến; giúp tránh đồng nhất bỏ một lần gọi tại quầy với hủy/vắng lịch hẹn.
3. [HL7 FHIR R4 — AuditEvent: Background and Context](https://hl7.org/fhir/R4/auditevent.html). Tra cứu nhật ký sự kiện, tác nhân, thời điểm ghi nhận và kết quả; đặc biệt lưu ý tính toàn vẹn và quyền truy cập nhật ký khi giải trình gọi lại/xếp lại.
4. [HL7 FHIR R4 — Security: General Considerations](https://hl7.org/fhir/R4/security.html). Tra cứu tách xác thực, quyết định quyền và nhật ký; dùng đối chiếu yêu cầu kiểm quyền theo hành động/phạm vi và thời gian nhất quán, không coi FHIR tự cung cấp đầy đủ cơ chế bảo mật.
