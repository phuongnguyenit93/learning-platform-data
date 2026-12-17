# Giữ giường, nhận giường và giải phóng giường theo sự kiện thực tế

> **Trọng tâm bài học:** Đặc tả chuỗi bản ghi giữ, bắt đầu sử dụng, kết thúc sử dụng và xác nhận sẵn sàng để bảng giường phản ánh bằng chứng đã được xác nhận, không phản ánh phỏng đoán từ lịch hay viện phí. **Nguyên tắc cốt lõi:** Mỗi sự kiện chỉ thay đổi đúng đối tượng, đúng phiên bản và đúng phạm vi quyền; giải phóng quyền sử dụng không đồng nghĩa sẵn sàng cho lần giữ tiếp theo.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt nội trú, giường, phiếu giữ, khoảng sử dụng, chỉ định, kết quả và tài khoản viện phí bằng định danh và vòng đời riêng.
- Lập hợp đồng sự kiện có nguồn xác nhận, thời điểm thực tế, thời điểm ghi nhận, tham chiếu thẩm quyền và phiên bản để kiểm tra từng thay đổi trạng thái.
- Đặc tả kết quả cho yêu cầu giữ cạnh tranh, bản tin gửi lại, tác vụ hết hạn và xác nhận sẵn sàng sai chu kỳ mà không tạo quyền sử dụng chồng nhau.
- Tính và đối chiếu bốn khoảng trong cửa sổ 259 phút; tách dự báo, quyền sử dụng và hiện diện vật lý khi ánh xạ dữ liệu.
- Đối chiếu phải thu, phần người bệnh và bên bảo hiểm mô phỏng chịu, thu ròng và công nợ sau hoàn tiền mà không đổi lịch sử giường.
- Viết điều kiện nghiệm thu về quyền truy cập, gộp hồ sơ có phê duyệt và điều chỉnh có lưu vết, chỉ dựa trên dữ liệu hành chính giả lập.

## 1. Phạm vi: quản lý bản ghi vận hành, không quyết định chuyên môn

Trong vận hành nội trú, bảng giường cần trả lời được ba câu hỏi khác nhau: giường đang được giữ cho lượt nào, quyền sử dụng đã bắt đầu thực tế hay chưa, và giường đã được xác nhận sẵn sàng cho lần sử dụng tiếp theo hay chưa. Nếu chỉ có một nút “trống”, hệ thống dễ biến dự kiến rời giường thành giường có thể giao, hoặc biến khoản thu tiền thành bằng chứng đã nhận giường.

Bài học tập trung vào cách ghi nhận các sự kiện hành chính này trong miền nghiệp vụ y tế. Các quyết định cho phép nhập nội trú, chỉ định địa điểm, thay đổi địa điểm và kết thúc đợt nội trú đều là **đầu vào đã được người có thẩm quyền phê duyệt ở bên ngoài phạm vi bài**. Hệ thống nhận mã quyết định, chủ thể ký và tham chiếu đích; không phân tích lý do chuyên môn bên trong quyết định.

Không xây dựng tiêu chí nhập viện, chọn khoa/phòng/giường theo tình trạng người bệnh, ưu tiên tiếp nhận, tiêu chí xuất viện hoặc quy trình chăm sóc. Khi bài nói “chấp nhận sự kiện”, đó là chấp nhận một bản ghi hợp lệ về quyền, định danh, phiên bản và bằng chứng, không phải cho phép thực hiện một quyết định y khoa.

Toàn bộ mã người bệnh, thời điểm, giường, khoản tiền và chính sách hết hạn dưới đây đều giả lập. Các quy ước là mô hình minh họa của một cơ sở hư cấu, không phải quy định áp dụng chung.

Sản phẩm cần đặc tả là bộ sự kiện, trạng thái và điều kiện nghiệm thu của bảng giường, kèm đối chiếu lịch sử với dịch vụ và viện phí. Các phần dưới không thay thế quy trình tạo hoặc phê duyệt quyết định chuyên môn.

## 2. Tách đúng đối tượng trước khi vẽ luồng

| Đối tượng | Ý nghĩa trong bài | Không dùng để thay thế |
|---|---|---|
| Hồ sơ người bệnh `PAT` | Định danh hành chính của một người trong hệ thống | Một lượt nội trú hoặc một lần giữ giường |
| Lịch hẹn `APT` | Cam kết thời gian theo lịch, có thể liên kết tới lượt phát sinh | Bằng chứng người bệnh đã đến hoặc đã nhận giường |
| Lượt `ENC` | Đơn vị quản lý hoạt động tiếp xúc/dịch vụ; ở đây xét lượt nội trú đã có mã từ nguồn có thẩm quyền | Hồ sơ người bệnh hoặc danh mục giường |
| Giường `BED` | Một tài nguyên vật lý có mã ổn định, thuộc vị trí và đơn vị quản lý | Người bệnh đang sử dụng giường |
| Phiếu giữ `HOLD` | Quyền giữ độc quyền có thời hạn cho một lượt cụ thể trong mô hình này | Khoảng sử dụng thực tế hoặc khoản thu |
| Khoảng sử dụng `USE` | Lịch sử quyền sử dụng bắt đầu từ sự kiện nhận thực tế và kết thúc bằng sự kiện giải phóng thực tế | Khoảng thời gian hóa đơn đã được thanh toán |
| Chỉ định dịch vụ `ORD` | Yêu cầu dịch vụ gắn với lượt, được quản lý theo vòng đời riêng | Sự kiện nhận hoặc trả giường |
| Kết quả `RES` | Đối tượng kết quả và chuỗi phiên bản, nếu có dịch vụ sinh kết quả | Tín hiệu để tự động giải phóng giường |
| Tài khoản/viện phí `ACC` | Các khoản phải thu, phân bổ trách nhiệm chi trả, thu và hoàn | Bằng chứng người bệnh còn ở hay đã rời giường |

Một hồ sơ có thể có nhiều lượt trong lịch sử; một lượt có thể sử dụng nhiều giường nối tiếp. Không tạo thêm hồ sơ mỗi lần đổi giường. Không tạo lượt nội trú thứ hai chỉ vì cùng lịch hẹn bị gửi lại.

Trong mô hình một vị trí giường được giao tại một thời điểm, một giường không được có hai quyền sử dụng đang mở, và một lượt không được có hai quyền sử dụng giường đang mở chồng thời gian. Đây là bất biến dữ liệu của ví dụ, không phải tuyên bố cho mọi mô hình cơ sở y tế.

## 3. Ba chiều trạng thái của giường

### 3.1. Quyền sử dụng, mức sẵn sàng và hiệu lực khai thác

Để tránh gộp mọi nghĩa vào một trường, mô hình minh họa tách:

| Chiều | Giá trị | Nội dung |
|---|---|---|
| Quyền sử dụng `allocationState` | `FREE`, `HELD`, `IN_USE` | Chưa có quyền độc quyền, đang giữ trước lần nhận, hoặc quyền sử dụng đã bắt đầu |
| Sẵn sàng vận hành `readinessState` | `READY`, `NOT_READY`, `BLOCKED` | Đã có xác nhận sẵn sàng; đang chờ xác nhận; hoặc đang có khóa vận hành |
| Hiệu lực khai thác `serviceState` | `ENABLED`, `DISABLED` | Giường có nằm trong phạm vi tài nguyên được phép khai thác của mô hình hay không |

`IN_USE` là quyền sử dụng đang tồn tại, không phải cảm biến khẳng định người bệnh hiện diện từng giây. Nếu có sự kiện tạm vắng đã được nguồn có thẩm quyền ghi nhận nhưng quyền sử dụng vẫn được giữ, giường vẫn không được giao cho lượt khác. Muốn thống kê hiện diện vật lý phải có bản ghi hiện diện riêng, không lấy nguyên khoảng `USE` làm thời gian hiện diện.

Trong ví dụ, một yêu cầu giữ đã được phê duyệt đích chỉ được ghi nhận khi giường có trạng thái dữ liệu `FREE + READY + ENABLED`, không bị khóa đối chiếu, và phiên bản vẫn khớp lúc ghi. Quy tắc này chỉ bảo vệ tính nhất quán tài nguyên, không đánh giá giường có phù hợp với người bệnh hay không.

### 3.2. Vì sao “đã rời” chưa có nghĩa “sẵn sàng”?

Sau khi sự kiện giải phóng thực tế được xác thực, quyền sử dụng đóng lại, nhưng mức sẵn sàng chuyển thành `NOT_READY`. Một xác nhận vận hành riêng của đúng chu kỳ bàn giao mới có thể đưa về `READY`, nếu không có khóa khác. Bài không mô tả công việc hay quy trình chuyên môn/hậu cần để tạo xác nhận đó.

Các tổ hợp cần diễn giải đúng:

- `FREE + NOT_READY`: không còn quyền sử dụng nhưng chưa được đưa lên danh sách sẵn sàng.
- `FREE + BLOCKED`: không có quyền sử dụng, song vẫn có khóa vận hành; đóng quyền sử dụng không được xóa khóa.
- `HELD + READY`: đã có người giữ, không được tính là giường có thể giữ mới.
- `IN_USE + BLOCKED`: vẫn có quyền sử dụng hiện hữu và một khóa vận hành; việc đặt khóa không được tự xóa lịch sử hoặc tự tạo sự kiện rời giường.
- `FREE + READY + DISABLED`: không được hiển thị như tài nguyên có thể giao của mô hình.

Một phiếu giữ hết hạn chỉ bỏ quyền giữ của chính phiếu đó. Nó không đặt `readinessState = READY`, không xóa khóa và không tự bật lại giường ngừng khai thác.

## 4. Danh mục sự kiện và trách nhiệm ghi nhận

Mỗi sự kiện phải có nguồn, người hoặc dịch vụ chịu trách nhiệm, mã duy nhất và thời điểm thực tế. Thông báo “đã gửi yêu cầu” khác với thông báo “đã tiếp nhận thành công”.

| Sự kiện minh họa | Đầu vào quan trọng | Tác động được phép lên bản ghi giường | Điều không được suy ra |
|---|---|---|---|
| `HoldAccepted` | Mã phê duyệt, `ENC`, `BED`, `holdId`, thời điểm hết hạn, phiên bản | `FREE → HELD`; tạo phiếu giữ | Chưa mở khoảng sử dụng thực tế |
| `HoldCancelled` | Đúng phiếu giữ, quyền hủy, lý do hành chính | `HELD → FREE`; đóng phiếu giữ | Không tự hoàn tiền, không đổi mức sẵn sàng |
| `HoldExpired` | Đúng phiếu còn hiệu lực và hạn giữ đã tới | Đóng phiếu giữ chưa được sử dụng; giải phóng quyền giữ | Không được đóng `USE` đã mở |
| `BedUseStarted` | Xác nhận nhận thực tế, `ENC`, `BED`, phiếu giữ còn hợp lệ, tham chiếu thẩm quyền | `HELD → IN_USE`; tiêu thụ phiếu giữ; mở `USE` | Không đánh dấu dịch vụ đã thực hiện hoặc tiền đã thu |
| `DepartureExpected` | Thời điểm dự kiến được cung cấp | Chỉ cập nhật trường dự báo riêng | Không đổi quyền sử dụng, không đóng `USE` |
| `BedUseEnded` | Xác nhận giải phóng thực tế, đúng `USE`, thời điểm kết thúc và thẩm quyền | Đóng `USE`; `IN_USE → FREE`; tạo chu kỳ chờ sẵn sàng | Không tự kết toán, không tự cho phép giữ mới |
| `BedReadyConfirmed` | Mã chu kỳ bàn giao hiện tại và xác nhận được phân quyền | `NOT_READY → READY` nếu không có khóa khác | Không kết thúc một `USE` còn mở |
| `BedBlocked` / `BedUnblocked` | Mã khóa, phạm vi, chủ thể có quyền | Thêm hoặc gỡ đúng khóa vận hành | Không xóa quyền sử dụng hoặc các khóa khác |
| `UsageRecordCorrected` | Bản ghi gốc, giá trị sửa, lý do, người phê duyệt | Tạo phiên bản điều chỉnh có truy vết | Không ghi đè âm thầm lịch sử đã phát hành |

Luồng minh họa yêu cầu có phiếu giữ trước `BedUseStarted`. Nếu cơ sở có nhánh ghi nhận nhận thực tế không qua giữ, BA phải đặc tả riêng đầu vào được phê duyệt và cơ chế bảo vệ dữ liệu của nhánh đó, thay vì lén bỏ kiểm tra phiếu trong luồng đang mô tả.

Một thông báo kết thúc lượt đến trước thông báo giải phóng giường phải được gắn cờ lệch trạng thái để đối chiếu. Không dùng việc đổi trạng thái lượt hoặc hoàn thành thanh toán làm sự kiện rời giường thay thế.

## 5. Luồng chuẩn từ đầu vào đã phê duyệt đến giường sẵn sàng

```mermaid
flowchart TD
    A["Đầu vào hành chính đã phê duyệt đích giường"] --> B["Xác thực quyền, định danh và phiên bản"]
    B --> C{"Ghi nhận giữ độc quyền thành công?"}
    C -->|Không| X["Ghi xung đột dữ liệu và trả kết quả thất bại"]
    C -->|Có| D["HELD: phiếu giữ có hạn"]
    D -->|Hủy hoặc hết hạn đúng phiếu| E["FREE: giữ nguyên mức sẵn sàng và các khóa"]
    D -->|Xác nhận nhận thực tế hợp lệ| F["IN_USE: mở khoảng sử dụng"]
    F --> G["Dự kiến rời: chỉ cập nhật dự báo"]
    G --> F
    F -->|Xác nhận giải phóng thực tế hợp lệ| H["FREE và NOT_READY: đóng khoảng sử dụng"]
    H -->|Xác nhận đúng chu kỳ, không còn khóa| I["FREE và READY"]
    I -->|Còn ENABLED và không khóa đối chiếu| J["Có thể nhận yêu cầu giữ đã phê duyệt mới"]
```

Đây là luồng của bản ghi, không phải hướng dẫn thực hiện tiếp nhận, di chuyển hoặc xuất viện. Khi gặp xung đột, hệ thống trả thông tin cho đơn vị có thẩm quyền xử lý; không tự chọn giường thay thế hoặc hướng dẫn di chuyển người bệnh.

### 5.1. Giữ giường

Yêu cầu giữ chứa đúng lượt và đúng giường từ đầu vào được phê duyệt. Phiếu giữ cần `holdId`, `encounterId`, `bedId`, `heldAt`, `expiresAt`, `authorizationRef`, `createdBy` và trạng thái của phiếu. Giới hạn giữ là cấu hình nghiệp vụ đã được cơ sở thống nhất, không do người phát triển tự suy ra từ tên khoa hoặc loại người bệnh.

Mô hình bài học dùng khoảng hiệu lực `[heldAt, expiresAt)`: tại đúng `expiresAt`, phiếu không còn quyền giữ mới. Dịch vụ nhận sự kiện phải kiểm tra hạn ở thời điểm xử lý; không phụ thuộc việc tác vụ dọn hết hạn đã chạy hay chưa. Nếu bằng chứng cho thấy một sự kiện thực tế xảy ra trước hạn nhưng đến hệ thống sau hạn, đưa vào đối chiếu lịch sử, không tự ghi đè quyền của người đang giữ tiếp theo.

### 5.2. Nhận giường

`BedUseStarted` chỉ phản ánh việc đã xảy ra được nguồn có thẩm quyền xác nhận. Lưu đồng thời mã phiếu giữ đã tiêu thụ và mã khoảng sử dụng mới. Một giao dịch thành công phải làm cho phiếu giữ không thể tiếp tục bị hết hạn như một phiếu chưa dùng.

Không dùng thời gian tạo lịch hẹn, thời gian thu tạm ứng hay thời gian mở màn hình để điền `actualStart`. Nếu thiếu thời điểm thực tế, ghi nhận bản tin cần làm rõ; không tự điền thời điểm dự kiến rồi trình bày như dữ kiện đã xác minh.

### 5.3. Giải phóng giường

Sự kiện kết thúc phải chỉ rõ `usageId`, không chỉ có `bedId`. Một bản tin giải phóng cũ của lượt trước không được đóng quyền sử dụng của lượt hiện tại. Khi kết thúc đúng khoảng sử dụng, ghi `actualEnd`, nguồn xác nhận, người xác nhận và chu kỳ bàn giao mới.

Nếu giường có nhiều khóa, trạng thái sẵn sàng hiển thị vẫn chịu các khóa còn hiệu lực. Xác nhận bàn giao không có quyền gỡ khóa không liên quan. Khoản viện phí chưa thu được giữ trong sổ công nợ, không giữ lại một quyền sử dụng đã có bằng chứng kết thúc chỉ để thuận tiện thu tiền.

## 6. Thời gian sự kiện, thời gian ghi nhận và lịch sử điều chỉnh

Tối thiểu cần phân biệt:

- `occurredAt`: thời điểm sự việc được nguồn xác nhận đã xảy ra.
- `recordedAt`: thời điểm hệ thống tiếp nhận và lưu bản ghi.
- `expectedAt`: thời điểm dự kiến, có thể thay đổi nhiều lần.
- `processedAt`: thời điểm bản tin được áp dụng vào trạng thái dữ liệu.

Mọi thời điểm có múi giờ hoặc độ lệch UTC. Ví dụ `2026-08-18T12:10:00+07:00` không được đổi thành chuỗi không có múi giờ khi trao đổi giữa hệ thống.

Khoảng sử dụng trong ví dụ là nửa kín `[actualStart, actualEnd)`. Nếu hai khoảng nối tiếp chính xác ở cùng một thời điểm, chúng không chồng nhau theo quy ước này. Quy ước thời gian không thay thế xác nhận sẵn sàng, cũng không cấp phép giao giường.

Sự kiện đến trễ cần được kiểm tra với lịch sử hiện có. Ví dụ bản tin nhận giường xảy ra lúc 08:09 nhưng đến lúc 08:18 không được chèn vào một giường đã có lượt khác nhận từ 08:16. Hệ thống tạo mục đối chiếu, chặn giao mới khi có trạng thái không chắc chắn và giữ bản tin gốc. Người có thẩm quyền xác nhận bản ghi điều chỉnh; hệ thống không biến thứ tự nhận mạng thành thứ tự thực tế.

Sửa `actualEnd` từ 12:10 thành 12:06 phải tạo phiên bản mới kèm lý do và tham chiếu bản cũ. Các báo cáo và chứng từ đã phát hành cần biết chúng dựa trên phiên bản nào; không đổi số liệu quá khứ mà không lưu được đường dẫn điều chỉnh.

## 7. Bảo vệ khi nhiều bộ phận thao tác cùng lúc

### 7.1. Hai yêu cầu giữ cùng một giường

Giả sử hai yêu cầu đã phê duyệt đều tham chiếu `BED-11`, cùng đọc phiên bản 11. Hệ thống chỉ chấp nhận một chuyển trạng thái `FREE → HELD` với điều kiện phiên bản vẫn là 11. Yêu cầu còn lại nhận mã xung đột và trạng thái mới nhất. Không ghi cả hai rồi yêu cầu nhân viên chọn một bản để xóa.

Kết quả thành công trả `holdId` và phiên bản mới. Màn hình không được hiển thị “đã giữ” chỉ vì gửi yêu cầu xong. Một báo cáo danh sách giường là ảnh chụp thời điểm đọc, không phải cam kết khóa tài nguyên.

### 7.2. Gửi lại bản tin và tác vụ hết hạn

Mỗi bản tin có `eventId` duy nhất theo nguồn. Gửi lại cùng mã với cùng nội dung trả kết quả đã lưu, không tạo thêm phiếu giữ hoặc khoảng sử dụng. Cùng mã nhưng khác nội dung là xung đột cần điều tra, không được coi là bản tin mới hợp lệ.

Tác vụ hết hạn dùng cả `holdId` và phiên bản/trạng thái phiếu. Sau khi `HOLD-11` đã được tiêu thụ để mở `USE-11`, tác vụ hết hạn của `HOLD-11` chỉ ghi kết quả không tác động; không được đưa `BED-11` về `FREE`.

### 7.3. Thay đổi giường theo đầu vào đã phê duyệt

Bài chỉ xét tác động dữ liệu của một thay đổi đã có phê duyệt giường nguồn và đích. Không xác định lúc nào nên thay đổi hoặc giường nào phù hợp.

Giữ một giường đích không có nghĩa khoảng sử dụng giường nguồn đã kết thúc. Giường nguồn chỉ đóng theo sự kiện kết thúc thực tế của chính khoảng nguồn; giường đích chỉ mở theo xác nhận nhận thực tế của chính đích. Các bản ghi có chung `movementCorrelationId` để đối chiếu, nhưng vẫn giữ thời điểm thực tế riêng.

Nếu chuỗi bản tin bị thiếu hoặc mâu thuẫn, đưa cả giao dịch liên quan vào trạng thái cần đối chiếu và ngăn tạo thêm quyền xung đột. Không tự lấp khoảng trống bằng thời điểm dự kiến, không sửa hai thời điểm thành bằng nhau để báo cáo trông liên tục, và không đảo ngược một sự kiện thực tế chỉ vì một thông báo tích hợp gửi thất bại.

## 8. Hợp đồng dữ liệu tối thiểu

Ví dụ dưới đây là **sự kiện nội bộ giả lập**, không phải tài nguyên FHIR và không phải mẫu quyết định chuyên môn:

```json
{
  "eventId": "EVT-20260818-USESTART-11",
  "eventType": "BedUseStarted",
  "sourceSystem": "SIM-ADMIN",
  "occurredAt": "2026-08-18T08:09:00+07:00",
  "recordedAt": "2026-08-18T08:09:20+07:00",
  "patientRef": "PAT-101",
  "encounterRef": "ENC-401",
  "bedRef": "BED-11",
  "holdRef": "HOLD-11",
  "usageRef": "USE-11",
  "authorizationRef": "AUTH-5009",
  "expectedBedVersion": 12,
  "actorRef": "USER-RECORD-07",
  "correlationId": "FLOW-401"
}
```

`authorizationRef` trỏ tới đầu vào đã phê duyệt; bên quản lý giường chỉ xác thực hiệu lực, phạm vi và chữ ký/quyền theo hợp đồng hệ thống. Không đưa nội dung bệnh án vào sự kiện để hệ thống giường tự suy luận quyết định.

Các ràng buộc cần đặc tả:

1. Mã giường phải xác định một giường cụ thể, không chỉ là mã phòng.
2. `ENC` phải thuộc đúng hồ sơ hoặc định danh đã được phép quy chiếu; một bí danh chưa được phê duyệt gộp không tự động vượt qua kiểm tra.
3. `HOLD` phải thuộc đúng lượt và giường, chưa hủy, chưa tiêu thụ, còn hiệu lực khi áp dụng luồng thông thường.
4. `USE` được mở đúng một lần; `actualEnd` không nhỏ hơn `actualStart`.
5. Quyền sử dụng không được chồng nhau theo các bất biến của mô hình.
6. Bản tin thiếu quyền, sai phiên bản hoặc không xác minh được bằng chứng không được làm bảng giường chuyển sang trạng thái khẳng định sai.
7. Khi chưa xác định được trạng thái đáng tin cậy, hiển thị rõ “cần đối chiếu”, kèm mốc dữ liệu cuối, thay vì tô màu như giường sẵn sàng.

Màn hình vận hành nên cho thấy trạng thái, thời điểm thực tế gần nhất, thời điểm hệ thống cập nhật, phiên bản, mã phiếu/đợt sử dụng và dấu hiệu cần đối chiếu. Không hiển thị công khai danh tính, số điện thoại hoặc nội dung kết quả trên bảng giường dùng chung.

## 9. Sản phẩm mẫu: đặc tả đầu-cuối bằng dữ liệu giả lập

### 9.1. Dữ kiện và giả định

Cơ sở hư cấu `CS-MO-PHONG` có `BED-11`, lúc đầu `FREE + READY + ENABLED`, phiên bản 11. `PAT-101` có lượt nội trú `ENC-401` và tham chiếu lịch hẹn `APT-301`. `AUTH-5009` là đầu vào có thẩm quyền đã chỉ rõ `ENC-401` và `BED-11`; nội dung quyết định chuyên môn không được cung cấp hoặc diễn giải trong bài.

Phiếu giữ minh họa có hạn từ 08:00 đến 08:15 ngày 18/08/2026, múi giờ `+07:00`. Con số 15 phút chỉ để kiểm chứng cạnh tranh và tác vụ hết hạn, không phải thời hạn khuyến nghị. Một yêu cầu khác của `PAT-102/ENC-402` cũng tham chiếu `BED-11`; bài không đề xuất giường thay thế.

### 9.2. Nhật ký sự kiện

| Thời điểm thực tế | Sự kiện | Kết quả dữ liệu mong đợi |
|---|---|---|
| 08:00 | Giữ thành công `HOLD-11` cho `ENC-401`, hết hạn 08:15 | `HELD + READY`, phiên bản giường 12; chưa có `USE` |
| 08:01 | Bản tin lịch hẹn trùng `APT-302` mang cùng khóa nghiệp vụ đặt lịch với `APT-301` | Gắn cờ bản sao, giữ một liên kết nghiệp vụ hợp lệ; không thêm lượt hoặc phiếu giữ |
| 08:02 | `ENC-402` gửi yêu cầu giữ `BED-11` theo phiên bản cũ 11 | Trả xung đột; không sửa quyền của `HOLD-11` |
| 08:09 | Nhận xác nhận thực tế `BedUseStarted` hợp lệ cho `HOLD-11` | Tiêu thụ giữ; mở `USE-11`; `IN_USE`, phiên bản 13 |
| 08:10 | Nhận lại nguyên bản tin bắt đầu `USE-11` với cùng `eventId` | Trả kết quả đã xử lý; vẫn chỉ có một `USE-11` |
| 08:15 | Tác vụ hết hạn `HOLD-11` chạy | Không tác động quyền sử dụng đã bắt đầu; vẫn `IN_USE`, phiên bản 13 |
| 11:00 | Nguồn gửi dự kiến rời lúc 12:00 | Chỉ cập nhật dự báo; `USE-11` vẫn mở |
| 12:00 | Đồng hồ chạm giờ dự kiến | Không phát sinh sự kiện thực tế, không thay đổi giường |
| 12:07 | Một dịch vụ riêng có xác nhận hủy và yêu cầu hoàn được duyệt | Tạo chuỗi điều chỉnh tài chính riêng; `USE-11` không đổi |
| 12:10 | Xác nhận giải phóng thực tế `USE-11` hợp lệ | Đóng `USE-11`; `FREE + NOT_READY`, phiên bản 14; tạo `TURN-11` |
| 12:12 | Yêu cầu giữ mới tới trong lúc chờ xác nhận sẵn sàng | Không tạo phiếu giữ; giường vẫn `FREE + NOT_READY` |
| 12:18 | Xác nhận vận hành cho đúng `TURN-11`, không có khóa khác | `FREE + READY`, phiên bản 15 |
| 12:19 | Yêu cầu giữ mới có phê duyệt đích và phiên bản 15 | Tạo `HOLD-12`; `HELD + READY`, phiên bản 16 |

### 9.3. Đối chiếu khoảng thời gian

Trong cửa sổ `[08:00, 12:19)`:

- Giữ trước lần nhận: `[08:00, 08:09)` = 9 phút.
- Quyền sử dụng thực tế: `[08:09, 12:10)` = 241 phút.
- Đã giải phóng nhưng chờ sẵn sàng: `[12:10, 12:18)` = 8 phút.
- Sẵn sàng chưa có giữ mới: `[12:18, 12:19)` = 1 phút.
- Tổng: `9 + 241 + 8 + 1 = 259 phút`, đúng độ dài cửa sổ.

Không lấy 12:00 làm thời điểm kết thúc, không tính 08:00 là bắt đầu sử dụng, và không cộng bản tin gửi lại thành một lần nhận nữa. Vì tình huống không có sự kiện tạm vắng, thời gian quyền sử dụng trùng thời gian hiện diện được giả định trong ca; không khái quát sự trùng này cho ca khác.

### 9.4. Điều kiện nghiệm thu dữ liệu của ca

Ca thành công khi chỉ có một khoảng `USE-11`, tác vụ hết hạn không làm giường trống giả, không ai giữ được giường trong khoảng `IN_USE` hoặc chờ sẵn sàng, và có thể truy từ từng thay đổi trạng thái tới đúng bản tin/tham chiếu thẩm quyền. Đối chiếu còn phải chứng minh rằng sự kiện hủy dịch vụ không đổi lịch sử giường và dự báo 12:00 không bị ghi thành sự kiện thực tế.

### 9.5. Ba quyết định thiết kế và lý do

1. **Tiêu thụ giữ và mở sử dụng trong cùng thay đổi nhất quán.** Tại 08:09, việc tiêu thụ `HOLD-11` phải đi cùng mở `USE-11` và tăng phiên bản lên 13. Nếu tách rời, tác vụ 08:15 có thể đọc nhầm phiếu chưa dùng và tạo giường trống giả.
2. **Tách quyền sử dụng khỏi sẵn sàng và dự báo.** Các mốc 12:00, 12:10 và 12:18 mang ba nghĩa khác nhau; chỉ mốc 12:10 kết thúc khoảng sử dụng. Thiết kế này giữ được 241 phút sử dụng và 8 phút chờ xác nhận, thay vì ép tất cả vào một nút “trống”.
3. **Dùng định danh ổn định cùng tham chiếu nguồn thay vì suy diễn từ hồ sơ hoặc dòng tiền.** `USE-11` trỏ đúng `ENC-401/BED-11/HOLD-11`; hủy `ORD-77` và hoàn tiền có chuỗi chứng từ riêng. Vì vậy báo cáo giường có thể chốt cửa sổ 12:19 trong khi đối chiếu tiền chốt ở 12:25, không cần giả mạo một sự kiện cho khớp bên còn lại.

### 9.6. Bộ đầu ra nghiệm thu của ca

Bộ đầu ra gồm nhật ký ở 9.2, bảng thời gian ở 9.3, bảng viện phí ở mục 11 và các xác nhận sau. Mọi mốc trong bảng cùng ngày và múi giờ đã nêu; đây là điều kiện nghiệm thu dữ liệu, không phải điều kiện tiếp nhận hoặc kết thúc đợt nội trú.

| Mã | Given — dữ kiện đã có | When — bản tin/yêu cầu đến | Then — đầu ra phải kiểm chứng |
|---|---|---|---|
| AC-01 | `BED-11` phiên bản 11, `FREE + READY + ENABLED`; phê duyệt đúng đích còn hiệu lực | Giữ lúc 08:00 với phiên bản 11 | Một `HOLD-11` hiệu lực đến 08:15; phiên bản 12; không có `USE` |
| AC-02 | `HOLD-11` đã tồn tại, phiên bản giường 12 | Yêu cầu cạnh tranh 08:02 dùng phiên bản 11 | Từ chối xung đột, giữ nguyên chủ phiếu và phiên bản; thông báo không lộ danh tính người bệnh khác |
| AC-03 | `HOLD-11` còn hiệu lực; xác nhận nhận thực tế đúng nguồn, quyền và đối tượng | Bản tin 08:09, bản gửi lại 08:10, tác vụ hết hạn 08:15 | Một `USE-11` bắt đầu 08:09, giữ đã tiêu thụ, phiên bản giường 13; gửi lại không thêm khoảng, hết hạn không đóng khoảng |
| AC-04 | Chỉ có dự báo rời 12:00, `USE-11` còn mở | Đồng hồ qua 12:00 rồi có hủy dịch vụ lúc 12:07 | Không tạo `actualEnd`; lịch sử giường không đổi; hủy và yêu cầu hoàn 300.000 đồng thuộc sổ dịch vụ |
| AC-05 | `USE-11` đang mở, có xác nhận kết thúc hợp lệ | Kết thúc 12:10, giữ mới 12:12, xác nhận đúng `TURN-11` lúc 12:18 | Đóng tại 12:10, phiên bản 14, `FREE + NOT_READY`; từ chối giữ 12:12; chỉ lên `READY` phiên bản 15 lúc 12:18 |
| AC-06 | Sau 12:18, không khóa, còn `ENABLED`; yêu cầu mới có phê duyệt đích hợp lệ | Giữ 12:19 với phiên bản 15 | Một `HOLD-12`, phiên bản 16; `USE-11` vẫn đóng; tổng cửa sổ trước mốc này là `9 + 241 + 8 + 1 = 259` phút |

**Nhánh biên bổ sung, không cộng vào 259 phút:** nếu tại mốc 12:18 chỉ nhận xác nhận của chu kỳ cũ `TURN-10` thay vì `TURN-11`, lưu kết quả không áp dụng do sai chu kỳ, giữ `FREE + NOT_READY` và phiên bản 14. Yêu cầu giữ 12:19 không thành công; không tạo `HOLD-12`. Đây là ca kiểm thử thay thế cho AC-05/06, không phải sự kiện bổ sung vào nhánh thành công.

## 10. Các vòng đời liên quan phải độc lập nhưng truy được nhau

### 10.1. Lịch hẹn trùng

Phát hiện bản tin trùng theo khóa nghiệp vụ được đặc tả, không theo tên người bệnh giống nhau. Nếu chưa đủ bằng chứng xác định hai lịch là bản sao, giữ trạng thái cần đối chiếu; không tự xóa. Việc hủy một lịch hẹn cũng không đương nhiên giải phóng `USE` đã bắt đầu. Yêu cầu hủy giữ cần tham chiếu chính xác phiếu còn hiệu lực.

### 10.2. Hồ sơ trùng và gộp có phê duyệt

Giả sử `PAT-901` được phát hiện có thể trùng `PAT-101`. Hệ thống chỉ lập hồ sơ rà soát, không tự gộp theo số điện thoại hoặc theo việc cùng từng sử dụng một giường. Khi có phê duyệt hợp nhất, lưu mã hồ sơ nguồn, mã hồ sơ đích, người duyệt, thời điểm và ánh xạ phiên bản.

`ENC-401`, `HOLD-11`, `USE-11` và các bản tin gốc vẫn có định danh ổn định. Bản nhìn hiện hành có thể quy chiếu tới hồ sơ chủ đã xác nhận, nhưng kiểm toán phải biết mỗi bản tin ban đầu mang mã nào. Gộp hồ sơ không tự gộp lượt, không hợp nhất hai khoảng chồng nhau để che xung đột, không tự cộng hai hóa đơn thành một.

### 10.3. Dịch vụ đã thu tiền bị hủy

Trong ca, `ORD-77` là dịch vụ hành chính giả lập đã thu 300.000 đồng từ người bệnh. Tại 12:07 có đầu vào hủy được duyệt và yêu cầu hoàn 300.000 đồng; xác nhận tiền hoàn thực hiện đến lúc 12:25. Các mốc “yêu cầu hoàn” và “đã hoàn” phải khác nhau.

Hủy `ORD-77` không đóng `USE-11`, không hủy lượt nội trú và không hoàn tự động khoản phí giường. Mỗi chứng từ hoàn tham chiếu khoản thu gốc, dịch vụ, người phê duyệt và bên nhận hoàn. Trạng thái giường lúc 12:10 được quyết định bằng sự kiện giải phóng thực tế, không phải đợi xác nhận hoàn lúc 12:25.

### 10.4. Điều chỉnh kết quả có lưu vết

Giả sử một dịch vụ khác có `RES-88-v1`, sau đó nhận `RES-88-v2` được nguồn có thẩm quyền xác nhận là phiên bản thay thế. Hệ thống giữ quan hệ `v2 replaces v1`, phạm vi người được nhận và nhật ký phát hành/thu hồi theo quyền. Bài không có giá trị kết quả hoặc cách diễn giải chuyên môn.

Sự kiện thay phiên bản kết quả không tự mở lại lượt, mở lại khoảng giường đã đóng hay đổi giường đang giao cho người khác. Nếu có một yêu cầu vận hành mới, nó đi qua một đầu vào đã phê duyệt riêng. Các liên kết `PAT → ENC → ORD → RES` và `ENC → HOLD/USE → BED` giúp truy vết mà không đánh đồng các đối tượng.

## 11. Viện phí: tách căn cứ sử dụng, phân bổ trách nhiệm và dòng tiền

Khoảng sử dụng là đầu vào đối chiếu nghiệp vụ. Cách tính phí, đơn vị ngày/giờ, quy tắc làm tròn và quyền lợi chi trả thuộc cấu hình được phê duyệt riêng. Bài không suy ra quyền lợi bảo hiểm thực tế từ số phút sử dụng giường.

Để minh họa đối chiếu, giả định có bảng phân bổ giả lập đã được xác nhận `ALLOC-SIM-v1`: phí giường của ca là 1.000.000 đồng, trong đó trách nhiệm người bệnh 400.000 đồng và bên bảo hiểm mô phỏng 600.000 đồng. Đây là số tiền đầu vào để kiểm tra liên kết sổ, không phải công thức tính từ 241 phút.

| Khoản | Phải thu ròng sau điều chỉnh | Người bệnh chịu | Bên bảo hiểm mô phỏng chịu | Dòng tiền đã xác nhận đến 12:25 |
|---|---:|---:|---:|---|
| Phí giường theo bảng giả lập | 1.000.000 | 400.000 | 600.000 | Người bệnh đã nộp 400.000; bảo hiểm chưa thanh toán |
| `ORD-77` đã hủy | 0 | 0 | 0 | Thu 300.000; đã hoàn 300.000 |
| Tổng | 1.000.000 | 400.000 | 600.000 | Thu 700.000, hoàn 300.000, thu ròng 400.000 |

Đối chiếu sau xác nhận hoàn:

```text
Phải thu ròng = 1.000.000
              = trách nhiệm người bệnh 400.000 + bên bảo hiểm 600.000

Thu ròng = 700.000 - 300.000 = 400.000
Công nợ còn lại = 1.000.000 - 400.000 = 600.000
```

Tại 12:10, yêu cầu hoàn còn chờ thực hiện nên tiền mặt ròng chưa được báo là 400.000 đồng. Bảng trên chốt ở 12:25, sau khi nhận xác nhận hoàn. Công nợ 600.000 không cản việc ghi nhận sự kiện giải phóng đã xảy ra. Không cộng thêm phí dịch vụ đã đảo, không hoàn nhầm 400.000 phí giường, và không trình bày phần bảo hiểm chịu như tiền đã thu.

Nếu thời điểm sử dụng bị sửa, cần đánh giá tác động theo chính sách tính phí được phê duyệt và tạo điều chỉnh tài chính tương ứng nếu có. Không chỉnh một khoản thu gốc để làm báo cáo cân bằng mà mất dấu chứng từ.

## 12. Quyền truy cập và kiểm toán

| Vai trò minh họa | Quyền cần cho phạm vi bài | Giới hạn |
|---|---|---|
| Nhân viên ghi nhận vận hành được phân công | Tạo bản ghi giữ/nhận/kết thúc dựa trên đầu vào hợp lệ trong phạm vi đơn vị | Không tự tạo phê duyệt chuyên môn hoặc đổi đích ngoài đầu vào |
| Điều phối tài nguyên được phân quyền | Xem quyền sử dụng và khóa; xử lý xung đột hành chính theo thẩm quyền | Không tự sửa kết quả, khoản thu hoặc lịch sử đã chốt |
| Nhân viên xác nhận sẵn sàng được phân quyền | Cập nhật đúng chu kỳ bàn giao của giường được giao | Không xem toàn bộ hồ sơ người bệnh, không sửa `USE` |
| Nhân viên viện phí | Xem khoảng sử dụng cần cho đối chiếu và chứng từ/phân bổ liên quan | Không đổi bảng giường để ép khớp hóa đơn |
| Người phê duyệt điều chỉnh | Duyệt thay đổi dữ liệu thuộc phạm vi được giao | Không duyệt vượt phạm vi hoặc xóa nhật ký nguồn |
| Kiểm toán viên | Đọc lịch sử và bằng chứng theo nhiệm vụ đã được cấp | Không có quyền vận hành chỉ vì được đọc lịch sử |
| Tài khoản tích hợp | Gửi/nhận đúng loại sự kiện theo hợp đồng hệ thống | Không có mặc định toàn quyền do là tài khoản máy |

Quyền cần ràng theo cơ sở, đơn vị, đối tượng và loại thao tác; biết `bedId` không đủ để đọc hồ sơ của người dùng giường. Thu hồi quyền của nhân viên phải chặn các thao tác tiếp theo theo cơ chế phiên/quyền của hệ thống, nhưng không xóa tên người đó khỏi lịch sử thao tác hợp lệ trước đây.

Nhật ký ghi tối thiểu: chủ thể, vai trò, nguồn, thời điểm thực tế và tiếp nhận, đối tượng, hành động, trạng thái trước/sau, phiên bản, tham chiếu phê duyệt, lý do điều chỉnh và kết quả xử lý. Đối với yêu cầu bị từ chối, ghi mã xung đột nhưng không trả dữ liệu người bệnh khác chỉ để giải thích giường đã có chủ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa và ví dụ Sai → Đúng |
|---|---|---|
| Giữ hết hạn khi chưa có nhận thực tế, nhưng tạo bản ghi đã sử dụng rồi hoàn tất cho đủ chuỗi | Đồng nhất giữ với sử dụng; phát sinh khoảng sử dụng và căn cứ tính phí không có bằng chứng | Chỉ đóng đúng phiếu chưa dùng, bỏ quyền giữ; giữ nguyên sẵn sàng và khóa. Sai: thêm `USE` ảo → Đúng: ghi `HoldExpired` |
| Sự kiện nhận đến muộn làm xóa quyền của lượt đã được giao tiếp | Lấy thứ tự nhận mạng làm thứ tự thực tế; giấu xung đột giữa các quyền | Lưu bản tin gốc, gắn đối chiếu và không ghi đè quyền hiện tại. Sai: sửa người dùng giường ngay → Đúng: chờ bản điều chỉnh có phê duyệt |
| Bản tin kết thúc cũ chỉ tra `bedId` rồi đóng khoảng đang mở | Không định danh lần sử dụng; kết thúc nhầm quyền của lượt hiện tại | Kiểm tra đúng `usageId`, nguồn và phiên bản; bản cũ đã xử lý thì trả kết quả cũ, trường hợp không khớp thì đối chiếu, không đóng khoảng khác |
| Xác nhận sẵn sàng của chu kỳ cũ đưa giường về `READY` | Không kiểm tra `turnoverCycleId`; có thể cho giữ mới dù chu kỳ hiện tại chưa có xác nhận | Lưu kết quả bỏ qua/từ chối sai chu kỳ; chỉ áp dụng đúng chu kỳ hiện tại và không còn khóa. Sai: `TURN-10` mở `TURN-11` → Đúng: giữ `NOT_READY` |
| Tích hợp gián đoạn thì tô mọi giường chưa cập nhật thành trống | Nhầm thiếu dữ liệu là không có quyền sử dụng; tạo khả năng giao trùng | Hiển thị mốc dữ liệu cuối và “cần đối chiếu”, ngăn tạo quyền xung đột; đồng bộ lại có chống trùng thay vì tự đặt `FREE` |
| Có yêu cầu kết thúc lượt hoặc chạm giờ dự kiến thì tự điền `actualEnd` | Lấy ý định thay cho bằng chứng thực tế; sai thời gian sử dụng và báo cáo | Gắn cờ chênh lệch hai vòng đời để nguồn có thẩm quyền xác nhận; giữ dự báo riêng. Sai: chốt 12:00 → Đúng: chỉ chốt 12:10 theo sự kiện thực tế của ca |
| Cho hủy phiếu giữ của lượt khác chỉ vì biết mã giường | Kiểm tra đối tượng nhưng thiếu kiểm tra quyền và chủ sở hữu phiếu; phá quyền giữ hợp lệ | Xác thực phạm vi đơn vị, quyền thao tác và đúng `holdId/encounterId`; từ chối có nhật ký, không trả dữ liệu người bệnh đang giữ |
| Người bệnh đã rời và có xác nhận kết thúc, nhưng giữ `IN_USE` cho tới khi hết công nợ | Trộn sổ tiền với quyền tài nguyên; bảng giường phản ánh sai thực tế | Đóng khoảng theo bằng chứng, theo dõi công nợ độc lập. Sai: chờ bảo hiểm trả 600.000 đồng → Đúng: đóng `USE-11` tại 12:10, không coi đóng quyền là `READY` |
| Sửa thời điểm gây chồng hai lượt rồi tự cắt khoảng của lượt khác | Ghi đè để báo cáo cân bằng; mất bằng chứng và làm sai hồ sơ liên quan | Giữ phiên bản cũ, đưa bản sửa vào đối chiếu có phê duyệt; đánh giá tác động báo cáo/chứng từ. Không tự sửa lượt khác cho hết chồng |

## 13. Báo cáo và đối chiếu trạng thái

Báo cáo tại một thời điểm nên tách số giường có quyền sử dụng, số đang giữ, số chưa có quyền nhưng chưa sẵn sàng, số có khóa và số có thể nhận giữ mới. Không cộng các chỉ số chồng nhau nếu chưa quy định thứ tự phân nhóm; một giường `IN_USE + BLOCKED` có thể xuất hiện trong hai chiều thống kê nhưng chỉ là một giường vật lý.

Ví dụ tại 12:12, `BED-11` có số quyền sử dụng mở bằng 0, số phiếu giữ hiệu lực bằng 0, nhưng số giường có thể nhận giữ mới vẫn bằng 0 vì `NOT_READY`. Tại 12:18, giường sẵn sàng; từ 12:19, giường đã được giữ nên không còn trong nhóm có thể giữ mới.

Các câu hỏi đối chiếu thiết thực:

- Có phiếu giữ hiệu lực nào trỏ tới một `USE` đã mở nhưng chưa được đánh dấu tiêu thụ không?
- Có một giường hoặc một lượt mang hai khoảng sử dụng chồng thời gian không?
- Có sự kiện kết thúc thiếu `usageId`, thiếu nguồn xác nhận hoặc đến từ tài khoản đã bị thu hồi quyền không?
- Có giường đang được hiển thị sẵn sàng chỉ dựa vào dự báo, kết toán hoặc bản tin của chu kỳ cũ không?
- Báo cáo viện phí sử dụng phiên bản thời gian nào, và khoản bảo hiểm phải thu đã bị trình bày nhầm thành khoản đã thu chưa?
- Các trường hợp dữ liệu không chắc chắn có chủ thể phụ trách và mốc cập nhật rõ ràng không?

Nếu cần chỉ số phần trăm sử dụng, phải đặt tên tử số, mẫu số, cửa sổ thời gian và quy tắc với giường ngừng khai thác/khóa/tạm vắng. Không gọi tỷ lệ `số USE đang mở / tổng giường danh mục` là một chỉ số chuẩn quốc gia hoặc quốc tế khi chưa có định nghĩa báo cáo tương ứng.

## 14. Đối chiếu chuẩn trao đổi thông tin

FHIR R4 phân biệt trạng thái của quan hệ lượt với vị trí: `planned` biểu thị kế hoạch, `reserved` biểu thị vị trí được giữ trống cho người bệnh, `active` biểu thị hiện diện trong khoảng liên quan, còn `completed` biểu thị sự hiện diện đã kết thúc. Bốn mã này hỗ trợ phân biệt kế hoạch, giữ và thực tế, nhưng không cung cấp sẵn toàn bộ mô hình phiếu giữ/hết hạn của bài. [HL7 FHIR R4: EncounterLocationStatus](https://hl7.org/fhir/R4/codesystem-encounter-location-status.html).

FHIR R4 mô tả `Encounter.location.period` là khoảng thời gian người bệnh hiện diện tại vị trí. Khi tích hợp phải tách nó khỏi hạn phiếu giữ và khoảng quyền sử dụng nếu quyền vẫn được duy trì lúc tạm vắng. Không sao chép nguyên khoảng `USE` sang trường hiện diện mà bỏ qua khác biệt ngữ nghĩa. [HL7 FHIR R4: Encounter.location.period](https://hl7.org/fhir/R4/encounter-definitions.html#Encounter.location.period).

Ở cấp tài nguyên vị trí, FHIR R4 có `Location.status` và `Location.operationalStatus`; trạng thái đang khai thác của danh mục không đồng nghĩa giường đang trống. [HL7 FHIR R4: Location](https://hl7.org/fhir/R4/location.html).

Các tên `FREE`, `HELD`, `IN_USE`, `READY`, mã sự kiện, quy tắc phiên bản và thời hạn giữ trong bài là thiết kế nội bộ giả lập. Ánh xạ chúng sang chuẩn cần hợp đồng tích hợp và hồ sơ triển khai cụ thể. Không khai báo các tên này là bộ mã FHIR, không gán `completed` cho phiếu giữ đã hủy khi chưa từng có hiện diện, và không coi `IN_USE` luôn tương đương `active` khi có tạm vắng.

## Bài thực hành

### Bài 1. Tác vụ hết hạn và bản tin gửi lại

`HOLD-21` cho `BED-21/ENC-501` có hiệu lực `[09:00, 09:20)`. Nhận thực tế hợp lệ lúc 09:12 đã mở `USE-21`. Lúc 09:13 nhận lại đúng bản tin bắt đầu, và 09:20 tác vụ hết hạn chạy.

Hãy lập kết quả xử lý từng sự kiện, trạng thái phiếu giữ và giường cuối cùng, số khoảng sử dụng được phép tồn tại, cùng các khóa định danh cần kiểm tra để không tạo giường trống giả. Không cần đưa ra quyết định tiếp nhận hoặc chọn giường.

### Bài 2. Giải phóng thực tế và sẵn sàng là hai mốc

`USE-22` kết thúc thực tế lúc 14:06. Dự kiến rời trước đó là 14:00. Xác nhận sẵn sàng của chu kỳ hiện tại đến lúc 14:16; không có khóa khác. Một bản tin sẵn sàng của chu kỳ cũ đến lúc 14:08. Yêu cầu giữ mới đến lúc 14:10.

Hãy vẽ dòng thời gian dữ liệu từ 14:00 đến 14:16; nêu trạng thái quyền sử dụng và mức sẵn sàng ở mỗi mốc; xác định bản tin nào không được làm giường sẵn sàng, và bằng chứng cần cho kết quả từ chối yêu cầu giữ.

### Bài 3. Chứng từ và quyền sử dụng không thay thế nhau

Ca độc lập có phí giường theo phân bổ giả lập đã duyệt là 800.000 đồng: người bệnh chịu 300.000, bên bảo hiểm mô phỏng chịu 500.000. Người bệnh đã nộp 300.000 phí giường và 200.000 cho một dịch vụ sau đó bị hủy. Hoàn đủ 200.000 đã được xác nhận. Quyền sử dụng giường đã kết thúc bằng sự kiện thực tế hợp lệ, còn bảo hiểm chưa thanh toán.

Hãy tính phải thu ròng, thu ròng, công nợ và trách nhiệm từng bên; giải thích vì sao số công nợ không thể dùng để khôi phục `USE` đã đóng. Liệt kê các liên kết cần giữ từ chứng từ hoàn tới khoản thu gốc mà không xóa lịch sử dịch vụ.

### Bài 4. Thiết kế xử lý chuỗi bản tin sai đối tượng và chỉnh sửa lịch sử

Ca độc lập ngày 19/08/2026, múi giờ `+07:00`: `BED-31/ENC-601` có `USE-31` hợp lệ từ 10:00 đến 11:00; xác nhận đúng chu kỳ `TURN-31` lúc 11:10 đã được ghi. `USE-32` của `ENC-602` dùng cùng giường bắt đầu hợp lệ lúc 11:15, hiện còn mở. Lúc 11:20 nhận lại bản tin kết thúc `USE-31` đã xử lý trước đó, cùng nguồn, cùng `eventId` và nội dung. Lúc 11:21 có yêu cầu sửa kết thúc `USE-31` từ 11:00 thành 11:18, chưa có phê duyệt; bản sửa này sẽ chồng `USE-32`. Tài khoản viện phí `USER-FEE-31`, chỉ có quyền đọc khoảng sử dụng để đối chiếu, thử áp dụng bản sửa. Riêng `PAT-701` đang bị nghi trùng với hồ sơ của `ENC-601`, chưa có quyết định gộp.

Hãy lập bảng xử lý ba yêu cầu/bản tin (gửi lại, sửa thời điểm, thao tác của viện phí); viết ít nhất ba điều kiện Given–When–Then về bất biến không chồng, quyền truy cập và lưu vết. Nêu các bản ghi phải giữ để đối chiếu yêu cầu sửa, và lý do hồ sơ nghi trùng không được dùng để tự gộp lượt hay đổi chủ `USE-32`. Không đề xuất thay đổi vị trí thực tế của bất kỳ người nào.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Lúc 09:12, tiêu thụ `HOLD-21` và mở duy nhất `USE-21`; giường chuyển từ `HELD` sang `IN_USE`. Lúc 09:13, khóa `sourceSystem + eventId` và dấu vết nội dung cho biết bản tin đã xử lý nên trả lại kết quả trước, không thêm khoảng. Lúc 09:20, tác vụ tra đúng `holdId` cùng phiên bản/trạng thái thấy phiếu đã tiêu thụ nên không làm thay đổi `USE-21`. Kết quả vẫn một khoảng mở, giường `IN_USE`; kiểm tra liên kết `BED-21/ENC-501/HOLD-21/USE-21` và tham chiếu thẩm quyền, không dùng riêng mã giường để hết hạn quyền sử dụng.

**Bài 2.** Giả định trước mốc kết thúc, mức sẵn sàng không có thay đổi nào khác: 14:00 dự báo không đóng `USE-22`; 14:06 đóng đúng khoảng, tạo chu kỳ hiện tại và chuyển `FREE + NOT_READY`; 14:08 bản tin chu kỳ cũ không tác động; 14:10 từ chối giữ vì chu kỳ hiện tại chưa được xác nhận; 14:16 mới `FREE + READY` nếu không khóa, vẫn phải kiểm tra `ENABLED` và phiên bản cho yêu cầu giữ tiếp. Bằng chứng từ chối gồm mã yêu cầu, giường, phiên bản, thời điểm kiểm tra, chu kỳ hiện tại, mức `NOT_READY` và kết quả kiểm tra quyền; không cần lộ hồ sơ người từng sử dụng. Khoảng chờ 14:06–14:16 là 10 phút, không phải thời gian sử dụng tiếp.

**Bài 3.** Phải thu ròng 800.000 đồng = người bệnh 300.000 + bảo hiểm mô phỏng 500.000. Thu trước hoàn là 500.000, đã hoàn 200.000 nên thu ròng 300.000; công nợ còn 500.000 thuộc bên bảo hiểm. Khoản dịch vụ hủy có phải thu ròng bằng 0. Giữ chuỗi dịch vụ → khoản thu gốc → phê duyệt hủy/hoàn → chứng từ hoàn → xác nhận thực hiện, kèm số tiền, bên trả/nhận và chủ thể phê duyệt; không xóa khoản thu gốc. Công nợ không chứng minh quyền sử dụng còn tồn tại, nên không mở lại khoảng đã có bằng chứng kết thúc.

**Bài 4.** Bảng xử lý mong đợi:

| Yêu cầu/bản tin | Kết quả dữ liệu |
|---|---|
| Gửi lại kết thúc `USE-31` lúc 11:20 | Trả kết quả đã lưu; `USE-31` vẫn kết thúc 11:00, không đóng `USE-32` |
| Đề xuất sửa thành 11:18 lúc 11:21 | Lưu đề xuất và bản gốc; chưa áp dụng do chưa phê duyệt và tạo chồng 11:15–11:18; chuyển đối chiếu, không cắt `USE-32` |
| `USER-FEE-31` thử ghi bản sửa | Từ chối do vượt quyền, lưu kiểm toán; quyền đọc phục vụ viện phí không bao gồm quyền sửa lịch sử giường |

Ba điều kiện nghiệm thu: (1) Given hai khoảng hiện có không chồng, When đề xuất kết thúc mới 11:18, Then không cập nhật lịch sử đang có hiệu lực và phải nêu được xung đột 3 phút; (2) Given tài khoản chỉ được đọc, When yêu cầu sửa, Then từ chối và không đổi phiên bản nghiệp vụ; (3) Given bản kết thúc đã xử lý, When cùng mã và nội dung được gửi lại, Then không phát sinh kết thúc lần hai hay tác động khoảng của lượt khác. Giữ mã bản tin nguồn, thời điểm thực tế/tiếp nhận, bản gốc, đề xuất, lý do, người đề xuất, trạng thái phê duyệt, phiên bản và kết quả xử lý. Sau đối chiếu, chỉ áp dụng bản điều chỉnh hợp lệ khi đã giải quyết được xung đột theo thẩm quyền; không xem phê duyệt là lý do bỏ bất biến. Nghi ngờ trùng `PAT-701` chưa cho phép gộp hồ sơ, càng không cho phép gộp lượt hoặc thay chủ quyền sử dụng; phải bảo toàn nguồn gốc từng đối tượng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hủy lịch hẹn không đủ để kết luận giường có thể nhận phiếu giữ mới?
2. `IN_USE` có luôn đồng nghĩa người bệnh hiện diện vật lý từng phút không? Dữ liệu nào cần tách khi tích hợp?
3. `occurredAt` và `recordedAt` có vai trò gì khi nhận một bản tin đến trễ?
4. Nếu tác vụ dọn phiếu hết hạn chưa chạy, tại đúng `expiresAt` có thể nhận sự kiện bắt đầu qua luồng thông thường chỉ vì phiếu còn hiển thị không?
5. Hai hệ thống cùng ghi nhật ký kiểm toán về một sự kiện có phải bằng chứng đã có hai lần sử dụng giường không?
6. Khi kết quả có phiên bản thay thế và quyền của một nhân viên bị thu hồi, phần nào cần giữ, phần nào phải chặn, và vì sao không mở lại khoảng giường đã đóng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lịch hẹn, phiếu giữ và khoảng sử dụng là các đối tượng khác nhau. Hủy lịch không đóng `USE`, không tự hủy phiếu khác, không xác nhận sẵn sàng hoặc bỏ khóa; phải kiểm chứng riêng trạng thái tài nguyên và đúng sự kiện liên quan.
2. Không. Quyền sử dụng có thể được duy trì khi tạm vắng theo đầu vào đã được xác nhận; khi đó cần tách lịch sử hiện diện khỏi `USE`. `Encounter.location.period` của FHIR R4 nói về hiện diện, không phải hạn giữ hay mặc định toàn bộ thời gian có quyền sử dụng.
3. `occurredAt` đặt sự việc vào dòng thời gian thực tế được nguồn xác nhận; `recordedAt` cho biết hệ thống tiếp nhận lúc nào. Chênh lệch giúp phát hiện trễ và đối chiếu lịch sử, không cho phép tự ghi đè quyền hiện tại theo thứ tự nhận mạng.
4. Không. Khoảng giữ là `[heldAt, expiresAt)` nên tại cận phải đã hết hiệu lực; luồng thông thường phải kiểm tra hạn lúc xử lý, không phụ thuộc tác vụ dọn. Bằng chứng xảy ra trước hạn nhưng đến muộn cần đối chiếu riêng thay vì bỏ kiểm tra.
5. Không. Nhật ký có thể ghi từ nhiều tác nhân/hệ thống; từng dấu vết mô tả góc nhìn và kết quả xử lý. Số khoảng sử dụng phải dựa trên định danh nghiệp vụ `usageId`, chống trùng sự kiện và liên kết tương quan, không đếm số dòng kiểm toán. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).
6. Giữ bản kết quả cũ, quan hệ thay thế, nguồn xác nhận, phạm vi phát hành và lịch sử thao tác hợp lệ; chặn các thao tác tiếp theo vượt quyền sau thu hồi. Hai thay đổi này không phải sự kiện bắt đầu sử dụng mới, nên không mở lại `USE` đã đóng hoặc xóa lịch sử của người thao tác trước đây.

</details>

## Checklist trước khi xuất bản

- [ ] Tách `PAT/APT/ENC/BED/HOLD/USE/ORD/RES/ACC`; mỗi bản tin trỏ đúng đối tượng, không dùng mã người bệnh thay cho mã lượt.
- [ ] Mỗi sự kiện thay trạng thái có nguồn, mã chống trùng, múi giờ, thời điểm thực tế/ghi nhận và tham chiếu thẩm quyền; không chứa suy luận chuyên môn.
- [ ] Giữ cạnh tranh chỉ có một kết quả thành công trên cùng phiên bản; phía thua không làm mất quyền của phía thắng.
- [ ] Bản tin bắt đầu gửi lại và tác vụ hết hạn sau tiêu thụ không thêm hoặc đóng nhầm khoảng sử dụng.
- [ ] Sự kiện kết thúc kiểm tra đúng `usageId`; dự báo và trạng thái kết toán không tự sinh `actualEnd`.
- [ ] Sau kết thúc, chỉ xác nhận đúng chu kỳ hiện tại cùng kiểm tra khóa/hiệu lực mới cho phép nhận giữ mới trong mô hình.
- [ ] Ca thành công đối chiếu đủ `9 + 241 + 8 + 1 = 259` phút, không cộng nhánh biên hoặc bản tin gửi lại vào tổng.
- [ ] Bảng tiền chốt đúng 12:25: phải thu 1.000.000, người bệnh 400.000, bảo hiểm mô phỏng 600.000, thu ròng 400.000 và công nợ 600.000 đồng.
- [ ] Gộp hồ sơ, điều chỉnh thời gian và thay phiên bản kết quả đều giữ nguồn gốc/phê duyệt; tài khoản viện phí không có quyền sửa lịch sử giường.
- [ ] Thông báo xung đột không lộ danh tính người bệnh khác; bản ánh xạ FHIR tách quyền sử dụng khỏi hiện diện và không nhận bộ mã giả lập là mã chuẩn.

## Tài liệu tham khảo

1. [HL7 FHIR R4 — EncounterLocationStatus](https://hl7.org/fhir/R4/codesystem-encounter-location-status.html). Tra ý nghĩa `planned/reserved/active/completed` khi phân biệt dự kiến, giữ và hiện diện tại vị trí; không dùng thay toàn bộ vòng đời phiếu giữ nội bộ.
2. [HL7 FHIR R4 — Encounter: Detailed Descriptions](https://hl7.org/fhir/R4/encounter-definitions.html#Encounter.location.period). Tra `Encounter.location.status` và `Encounter.location.period` để không nhầm khoảng hiện diện với khoảng quyền sử dụng hay hiệu lực giữ.
3. [HL7 FHIR R4 — Location](https://hl7.org/fhir/R4/location.html). Tra tài nguyên vị trí, `status` và `operationalStatus` khi thiết kế danh mục giường và trạng thái vận hành; việc ánh xạ cần hồ sơ triển khai riêng.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra chủ thể, nguồn, thời gian và kết quả của sự kiện kiểm toán; phân biệt nhiều dấu vết kiểm toán với nhiều lần sử dụng tài nguyên.
