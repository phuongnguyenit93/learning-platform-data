# Xử lý đến sớm, đến muộn và quá thời gian giữ chỗ

> **Trọng tâm bài học:** Phân biệt hạn giữ chỗ trước xác nhận với hai biên của cửa sổ đến trên lịch đã xác nhận, rồi kiểm chứng kết quả tại đúng từng mốc. **Nguyên tắc cốt lõi:** Quyết định cấp năng lực phải nhất quán với hạn, quyền và phiên bản; nhãn đến sớm/muộn không tự hủy lịch, chuyển tiền thành phí hoặc thay thế quyết định chăm sóc.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt hồ sơ người bệnh, giữ chỗ, lịch hẹn, sự kiện đến, lượt tiếp nhận, chỉ định và kết quả để xác định đúng đối tượng bị thay đổi.
2. Lập bảng quyết định tại trước/đúng/sau hạn giữ chỗ và hai biên cửa sổ đến, ghi rõ dấu so sánh và căn cứ thời gian.
3. Kiểm chứng giao dịch xác nhận, ghi nhận đến và đổi lịch khi gửi lại, chạy đồng thời hoặc đồng bộ chậm mà không cấp trùng năng lực/lượt.
4. Thiết kế phân quyền, phê duyệt ngoại lệ và dấu vết đủ tái dựng phiên bản lịch, bằng chứng đến, quyết định và thông báo.
5. Xác định tác động lên khoản thu, phân bổ và hoàn tiền theo từng bên, tách khỏi nhãn đến và không tự suy ra quyền lợi bảo hiểm.

## 1. Phạm vi bài học

Một người đến quầy trước giờ hẹn không có nghĩa là họ được chuyển sang một khung giờ sớm hơn. Một người đến sau giờ hẹn không có nghĩa là lịch đã mất hiệu lực. Ngược lại, một yêu cầu đang **giữ chỗ trước xác nhận** có thể hết hiệu lực dù người dùng vẫn đang mở màn hình thanh toán.

Bài này phân tích ba tình huống đó trong vận hành cơ sở y tế: tài nguyên nào đang được giữ, hành động nào được phép, ai quyết định ngoại lệ và bằng chứng nào phải được lưu. Trọng tâm là tính nhất quán giữa đặt lịch, tiếp nhận, thay đổi lịch và đối soát tiền; không lặp lại kiến thức BA nền tảng.

> **Ranh giới bắt buộc:** Toàn bộ cơ sở, mã, số tiền và ngưỡng thời gian dưới đây là dữ liệu giả lập để kiểm thử phần mềm. Đây không phải chính sách tiếp nhận hay tiêu chuẩn chuyên môn y tế. Nhãn đến sớm/đúng cửa sổ/đến muộn chỉ mô tả thời gian hành chính; không được dùng để phân loại mức độ cần chăm sóc, tự động trì hoãn, từ chối chăm sóc hoặc xếp ưu tiên chuyên môn. Việc chăm sóc thực tế thuộc quy trình chuyên môn và người có thẩm quyền của cơ sở, tách khỏi các quy tắc minh họa này.

## 2. Phân biệt năm đối tượng dễ bị gộp nhầm

| Đối tượng | Ý nghĩa nghiệp vụ | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Danh tính và thông tin nhận diện trong phạm vi được cấp quyền | Người này đang giữ chỗ nào hoặc đã có lượt tiếp nhận hôm nay |
| Giữ chỗ trước xác nhận | Cam kết tạm thời về một đơn vị năng lực lịch, có người sở hữu và hạn hiệu lực | Đã có lịch xác nhận, đã thu tiền hay đã được tiếp nhận |
| Lịch hẹn đã xác nhận | Thỏa thuận hành chính về cơ sở, dịch vụ, tài nguyên và thời điểm | Người đã đến, lượt tiếp nhận đã mở hoặc tiền đã đối soát xong |
| Sự kiện đến và lượt tiếp nhận/lượt khám | Sự kiện đến là bằng chứng về việc xuất hiện/khai báo đến; lượt tiếp nhận là đối tượng vận hành được mở theo điều kiện và quyền tương ứng | Mỗi lần quét mã phải sinh một lượt mới hoặc được sửa lịch sử lịch hẹn |
| Chỉ định và kết quả | Đối tượng phát sinh trong quy trình dịch vụ, có liên kết và phiên bản riêng | Được đổi chủ thể hoặc xóa vì thay đổi giờ hẹn |

Người đến quầy với mã giữ chỗ hết hạn chưa chắc có lịch hẹn. Người có lịch hẹn đã xác nhận nhưng thông báo đến bị gửi lại chưa chắc cần mở lượt tiếp nhận thứ hai. Nếu nghi hồ sơ người bệnh trùng, phải đi theo quy trình xác minh và phê duyệt gộp riêng, không dùng thao tác “đổi giờ” để chuyển lịch sang một hồ sơ khác.

## 3. Hai loại thời hạn có tác dụng khác nhau

### 3.1. Hạn giữ chỗ trước xác nhận

Giả sử cơ sở mô phỏng `CS-MP-A` có khung `SLOT-A-1000`, bắt đầu 10:00 ngày 12/04/2030, múi giờ `Asia/Ho_Chi_Minh`, sức chứa một lịch. Hệ thống tạo giữ chỗ `H-006-A` lúc 09:20:00, hạn `hold_expires_at = 09:25:00`.

Quy ước của bài tập:

```text
Giữ chỗ còn hiệu lực khi:
  hold_state = ACTIVE
  và server_decision_time < hold_expires_at

Đúng hold_expires_at hoặc muộn hơn:
  không được chuyển giữ chỗ này thành lịch xác nhận.
```

Điểm so sánh là thời điểm giao dịch quyết định xác nhận được tuần tự hóa trên máy chủ, không phải thời điểm người dùng bấm nút, thời điểm trình duyệt gửi yêu cầu hay thời điểm máy chủ bắt đầu nhận gói tin. Trong giao dịch đó phải kiểm tra lại hạn và phiên bản giữ chỗ, đồng thời bảo đảm năng lực không bị cấp cho giao dịch khác.

Hạn này trả lời: **“Chủ thể này còn quyền xác nhận phần năng lực đang được giữ không?”** Nó không trả lời người bệnh có đến muộn hay không, bởi chưa chắc đã tồn tại lịch xác nhận.

Tác vụ nền có thể chưa kịp đổi `ACTIVE` thành `EXPIRED`. Dù vậy, giao dịch xác nhận sau hạn vẫn phải bị chặn theo thời gian máy chủ. Không được coi trạng thái chưa được tác vụ nền cập nhật là một lần gia hạn ngầm.

### 3.2. Cửa sổ đến của lịch đã xác nhận

Với lịch mô phỏng `APT-006-A` đã xác nhận ở khung 10:00, cấu hình thử nghiệm là:

| Tham số giả lập | Giá trị | Ý nghĩa giới hạn |
|---|---|---|
| `scheduled_start` | 10:00:00 | Giờ bắt đầu theo lịch hẹn |
| `admin_arrival_window_start` | 09:45:00 | Mốc phân biệt đến sớm ngoài cửa sổ với trong cửa sổ hành chính |
| `admin_arrival_window_end` | 10:10:00 | Mốc cuối được tính trong cửa sổ hành chính, bao gồm đúng mốc |
| Phiên bản chính sách | `ARR-MP-v3` | Cấu hình và quy tắc so sánh đã áp cho lịch này |

Quy ước phân loại dữ liệu đến:

```text
arrival_basis_time < 09:45:00              -> EARLY_OUTSIDE_WINDOW
09:45:00 <= arrival_basis_time <= 10:10:00  -> WITHIN_ADMIN_WINDOW
arrival_basis_time > 10:10:00              -> LATE_OUTSIDE_WINDOW
```

`arrival_basis_time` là thời điểm đến được cơ sở chấp nhận làm căn cứ hành chính, có nguồn và bằng chứng. Cách xác lập thời điểm này được làm rõ ở mục 7; không mặc định thời gian trên điện thoại là bằng chứng đủ tin cậy.

Cửa sổ này trả lời: **“Sự kiện đến thuộc nhóm thời gian hành chính nào so với lịch?”** Nó **không phải TTL của lịch**. Vượt 10:10 không tự biến lịch `CONFIRMED` thành lịch `EXPIRED`, không tự giải phóng năng lực và không tự tạo quyền thu phí phạt.

### 3.3. Bảng đối chiếu trực tiếp

| Câu hỏi | Giữ chỗ trước xác nhận | Lịch đã xác nhận và cửa sổ đến |
|---|---|---|
| Đã có lịch xác nhận chưa? | Chưa nhất thiết có | Có |
| Đối tượng mang hạn | Giữ chỗ | Chính sách ghi nhận đến gắn với phiên bản lịch |
| Đúng mốc cuối | `now = hold_expires_at`: không còn quyền xác nhận | `arrival = window_end`: vẫn nằm trong cửa sổ của ví dụ |
| Quá mốc có tự mất lịch không? | Không thể xác nhận từ giữ chỗ đã hết hiệu lực | Không; cần quyết định nghiệp vụ khác nếu muốn thay đổi lịch |
| Tác động lên năng lực | Giải phóng hoặc tái phân bổ theo giao dịch có kiểm soát | Không giải phóng chỉ vì gắn nhãn đến muộn |
| Có tác động tài chính mặc định không? | Không; giao dịch tiền được đối soát riêng | Không; mọi phí, hủy, hoàn phải có căn cứ riêng |

Cùng một từ “hết giữ” có thể bị nhân viên dùng cho cả hai cột. Đặc tả nên dùng đúng tên sự kiện: `HOLD_EXPIRED`, `ARRIVAL_RECORDED`, `LATE_ARRIVAL_REVIEW_REQUESTED` hoặc `APPOINTMENT_CANCELLED`, không dùng một nút “hết giữ” để thực hiện tất cả.

## 4. Trạng thái và những bất biến cần giữ

### 4.1. Tách trạng thái giữ chỗ, lịch và sự kiện đến

Một mô hình tối thiểu có thể gồm:

- **Giữ chỗ:** `ACTIVE`, `CONSUMED`, `EXPIRED`, `RELEASED`.
- **Lịch hẹn:** `CONFIRMED`, `CANCELLED`, `SUPERSEDED`, `COMPLETED`. Mô hình thực tế có thể khác, nhưng không được gắn `EXPIRED` của giữ chỗ lên lịch đã xác nhận.
- **Ghi nhận đến:** sự kiện đến hợp lệ hoặc cần xác minh; nhãn thời gian hành chính được tính từ bằng chứng đã chấp nhận.
- **Yêu cầu ngoại lệ:** `OPEN`, `APPROVED`, `REJECTED`, `WITHDRAWN`, kèm loại ngoại lệ và thẩm quyền.
- **Lượt tiếp nhận:** được tạo hoặc liên kết theo điều kiện mở lượt; có khóa chống tạo trùng riêng.

Không cần đưa mọi tổ hợp thành một trạng thái khổng lồ như `CONFIRMED_PAID_LATE_WAITING`. Các chiều độc lập giúp giải thích trường hợp lịch vẫn xác nhận, sự kiện đến muộn đang được xác minh và tiền đang chờ đối soát.

### 4.2. Các bất biến nghiệp vụ

1. Với sức chứa một, không được có hai cam kết năng lực hiệu lực cho cùng khung: giữ chỗ còn hạn hoặc lịch đã xác nhận, theo cùng quy tắc phân bổ.
2. Một giữ chỗ chỉ được tiêu thụ thành công một lần. Gửi lại cùng yêu cầu không sinh lịch thứ hai.
3. Lịch đã xác nhận không mất năng lực chỉ do tác vụ quét giữ chỗ hoặc do nhãn đến muộn.
4. Ghi nhận đến sớm không tự sửa `scheduled_start` và không tự chiếm khung trước đó.
5. Bằng chứng đến không bị xóa khi sửa thời điểm căn cứ; bản sửa phải liên kết bản gốc và nêu người duyệt, lý do.
6. Đổi lịch không chuyển hồ sơ người bệnh, không đổi chủ thể chỉ định/kết quả và không xóa các giao dịch tiền đã ghi nhận.
7. Thông báo gửi thành công không phải bằng chứng lịch đã xác nhận; thông báo gửi thất bại cũng không tự làm mất lịch.
8. Nhãn thời gian hành chính không được quyết định mức độ cần chăm sóc hoặc thay thế quyết định chuyên môn.

## 5. Luồng giữ chỗ, xác nhận và hết hạn

### 5.1. Tạo và tiêu thụ giữ chỗ

Luồng thành công của dữ liệu mô phỏng:

1. Cổng đặt lịch yêu cầu một đơn vị năng lực cho khung 10:00.
2. Dịch vụ lịch kiểm tra khung đang mở, đúng cơ sở/dịch vụ/tài nguyên và còn năng lực trong cùng cơ chế chống tranh chấp.
3. Hệ thống cấp `H-006-A`, gắn chủ thể đặt, khung, thời điểm hết hạn và phiên bản.
4. Khi xác nhận, hệ thống kiểm tra người thao tác có quyền, giữ chỗ thuộc đúng chủ thể, chưa hết hạn, chưa bị tiêu thụ và điều kiện bắt buộc đã đạt.
5. Trong một giao dịch, chuyển quyền giữ sang lịch `APT-006-A`, đánh dấu `H-006-A = CONSUMED` và lưu kết quả theo khóa yêu cầu.
6. Sau khi giao dịch thành công mới phát sự kiện để gửi thông báo; lỗi gửi được xử lý riêng.

Không dùng “đã bấm thanh toán” hay “trang thành công đã mở” làm điều kiện duy nhất để xác nhận. Nếu cơ sở giả lập yêu cầu tiền trước khi xác nhận, trạng thái thanh toán vẫn phải được kiểm chứng theo quy tắc riêng và không làm vô hiệu kiểm tra hết hạn/năng lực.

### 5.2. Xác nhận sau hạn

Nếu yêu cầu đến đúng 09:25:00:

- Từ chối tiêu thụ `H-006-A` theo chính sách so sánh của ví dụ.
- Trả mã nghiệp vụ rõ ràng, chẳng hạn `HOLD_EXPIRED`; không chỉ báo lỗi chung “không thành công”.
- Có thể cho người dùng yêu cầu kiểm tra khung hiện tại. Nếu còn chỗ, phải tạo một giữ chỗ mới với mã và hạn mới, không hồi sinh bản cũ.
- Nếu khung đã được cấp cho người khác, không được thu hồi lịch của người đó để hoàn tất yêu cầu cũ.
- Giao dịch tiền đến sau hạn phải đi vào đối soát ngoại lệ; không tự sinh lịch thứ hai hoặc tự chuyển tiền thành phí mất chỗ.

### 5.3. Gia hạn giữ chỗ là ngoại lệ có kiểm soát

Nếu đặc tả cho phép gia hạn trong dữ liệu thử nghiệm, phải trả lời đủ:

- Ai được đề nghị, ai được phê duyệt và trong phạm vi cơ sở nào?
- Chỉ gia hạn khi giữ chỗ vẫn còn hiệu lực, hay tạo giữ chỗ mới sau hết hạn?
- Phiên bản nào bị thay thế? Hạn mới có tranh chấp với người đang lấy cùng chỗ không?
- Có bằng chứng nhu cầu và giới hạn số lần theo chính sách giả lập không?
- Người dùng có nhận được trạng thái mới thực sự hay chỉ là thông báo đang xét?

Trong bài này, nhân viên không được gia hạn bằng cách sửa trực tiếp `hold_expires_at`. Khi hết hạn, phải cấp giữ chỗ mới nếu năng lực còn hợp lệ. Một phê duyệt quản lý cũng không được bỏ qua kiểm tra năng lực hoặc xóa cam kết đã cấp cho người khác.

### 5.4. Sơ đồ xác nhận và hết hạn giữ chỗ

```mermaid
flowchart TD
    H0["Yêu cầu xác nhận giữ chỗ"] --> H1["Kiểm tra quyền, chủ thể và khóa yêu cầu"]
    H1 --> H2{"Cùng yêu cầu đã có kết quả?"}
    H2 -->|Có| H3["Trả kết quả đã ghi, không cấp chỗ lần hai"]
    H2 -->|Chưa| H4["Trong giao dịch: đọc hạn, trạng thái, phiên bản và năng lực"]
    H4 --> H5{"Còn ACTIVE, trước hạn và đủ điều kiện?"}
    H5 -->|Có| H6["Tiêu thụ giữ chỗ và tạo một lịch nhất quán"]
    H6 --> H7["Ghi kết quả, dấu vết và yêu cầu thông báo"]
    H5 -->|Không| H8["Không tạo lịch từ giữ chỗ này; ghi mã lý do"]
    H8 --> H9["Nếu muốn đặt tiếp: kiểm tra năng lực để cấp giữ chỗ mới"]
    H8 --> H10["Nếu có tiền đã nhận: mở đối soát độc lập"]
    H6 --> H11["Tác vụ hết hạn không được giải phóng chỗ đã chuyển sang lịch"]
```

Nhánh trả kết quả cũ chỉ áp dụng khi khóa và nội dung yêu cầu khớp. Một kết quả xác nhận đã thành công trước hạn vẫn được trả khi gửi lại sau hạn; đây là tra cứu kết quả cũ, không phải xác nhận mới từ giữ chỗ hết hạn. Nếu không có kết quả cũ hợp lệ, phải đánh giá hạn trong giao dịch mới.

## 6. Luồng đến sớm, trong cửa sổ và đến muộn

### 6.1. Đến sớm ngoài cửa sổ

Ví dụ người gắn với `APT-006-A` có bằng chứng đến lúc 09:35:00:

1. Nhân viên có quyền xác minh lịch đúng người, đúng cơ sở và phiên bản hiện hành.
2. Lưu sự kiện đến, nguồn ghi nhận và thời gian nhận dữ liệu; hệ thống tính `EARLY_OUTSIDE_WINDOW` theo `ARR-MP-v3`.
3. Hiển thị rõ lịch gốc vẫn là 10:00. Ghi nhận đến không phải đã được cấp khung 09:35.
4. Nếu phát sinh đề nghị đổi giờ, mở một yêu cầu đổi lịch riêng. Chỉ xác nhận khi kiểm tra được năng lực, quyền và các ràng buộc liên quan.
5. Quyết định về chăm sóc thực tế không được suy ra từ nhãn đến sớm hoặc từ việc phần mềm hành chính chưa mở lượt.

Không tự động đẩy người có lịch 10:00 vào khung của người khác chỉ vì họ đến trước. Cũng không lấy ngưỡng giả lập này làm chỉ dẫn yêu cầu người thật chờ tới một giờ nhất định.

### 6.2. Đến trong cửa sổ hành chính

Tại 09:45:00 hoặc 10:10:00, sự kiện thuộc `WITHIN_ADMIN_WINDOW` trong ví dụ. Hệ thống có thể cho phép thao tác tiếp nhận hành chính theo quyền và điều kiện đã cấu hình, nhưng vẫn cần:

- Khớp đúng người bệnh và lịch hiện hành.
- Kiểm tra lịch chưa hủy/chưa thay thế; hiển thị mọi thay đổi chưa được người dùng biết.
- Kiểm tra đã có sự kiện đến hoặc lượt tiếp nhận tương ứng để không tạo trùng.
- Không coi trạng thái đến là bằng chứng tiền đã thu, quyền lợi bảo hiểm đã xác nhận hoặc chỉ định đã hoàn tất.

### 6.3. Đến ngoài cửa sổ phía sau

Với bằng chứng đến lúc 10:10:01:

1. Ghi nhận sự kiện đến theo sự thật, không sửa về 10:09 để vượt kiểm tra.
2. Tính nhãn `LATE_OUTSIDE_WINDOW`, giữ nguyên lịch `CONFIRMED` và phần năng lực đang có cho đến khi có quyết định thay đổi hợp lệ.
3. Nếu việc tiếp nhận hành chính hoặc giữ nguyên giờ cần ngoại lệ theo mô hình giả lập, tạo yêu cầu xem xét; không âm thầm hủy lịch hay giải phóng chỗ.
4. Người được phân quyền rà soát phiên bản lịch, bằng chứng đến, trạng thái tiếp nhận, cam kết năng lực và yêu cầu của người có lịch.
5. Mỗi kết quả phải là một hành động rõ ràng: giữ lịch và ghi nhận ngoại lệ, đổi sang khung đã kiểm tra, hoặc hủy theo quyền và chính sách riêng. Hệ thống ghi rõ ai quyết định, lý do và tác động.

“Đến muộn” không đồng nghĩa “không đến”. Nếu mô hình có thống kê `NO_SHOW`, phải quy định một quy trình đối soát hành chính riêng, nguồn bằng chứng và cơ chế sửa sai; không đánh dấu không đến ngay khi vượt 10:10. Không được dùng nhãn thống kê đó để tự quyết định chăm sóc hay mặc nhiên thu tiền phạt.

### 6.4. Nếu không có lịch xác nhận

Một người trình mã `H-006-A` đã hết hạn cần được phân biệt với người có `APT-006-A`. Giao diện tra cứu phải cho biết loại mã và trạng thái, không trình bày “lịch đến muộn” cho một giữ chỗ chưa từng được xác nhận.

Việc hỗ trợ tại cơ sở phải đi theo luồng tiếp nhận phù hợp đã được cơ sở phê duyệt; bài tập chỉ yêu cầu hệ thống không nhận vơ một lịch, không tự chiếm chỗ đã cấp cho người khác và không biến thất bại đặt lịch thành quyết định từ chối chăm sóc.

### 6.5. Sơ đồ phân loại sự kiện đến

```mermaid
flowchart TD
    A0["Tiếp nhận bằng chứng đến thực tế"] --> A1["Kiểm tra quyền, đúng người và lịch hiện hành; giữ bằng chứng gốc"]
    A1 --> A2{"Căn cứ thời gian đã được chấp nhận?"}
    A2 -->|Chưa| A3["Ghi NEEDS_VERIFICATION; không âm thầm lùi giờ"]
    A2 -->|Rồi| A4{"So với cửa sổ của phiên bản lịch?"}
    A4 -->|Trước mốc đầu| A5["EARLY_OUTSIDE_WINDOW"]
    A4 -->|Từ mốc đầu đến hết mốc cuối| A6["WITHIN_ADMIN_WINDOW"]
    A4 -->|Sau mốc cuối| A7["LATE_OUTSIDE_WINDOW"]
    A5 --> A8["Giữ giờ hẹn và năng lực; xử lý hành chính theo quyền"]
    A6 --> A8
    A7 --> A8
    A8 --> A9["Nếu đổi hoặc hủy: quyết định riêng, kiểm tra lại phiên bản và năng lực"]
    A8 --> A10["Chỉ tạo hoặc liên kết lượt khi đủ điều kiện; kiểm tra chống trùng"]
```

Sơ đồ chỉ là luồng dữ liệu hành chính. Bất kỳ tình trạng chưa xác minh hay yêu cầu ngoại lệ nào cũng không được trở thành lệnh chờ, trì hoãn hoặc từ chối chăm sóc thật.

## 7. Thời gian, nguồn bằng chứng và xử lý sai lệch

### 7.1. Không chỉ lưu một cột `time`

| Dữ liệu | Ví dụ giả lập | Mục đích |
|---|---|---|
| `scheduled_start` + múi giờ | 10:00 `Asia/Ho_Chi_Minh` | Hiển thị và so sánh với lịch đúng cơ sở |
| `hold_expires_at` | 09:25:00 | Kiểm tra quyền xác nhận trước hạn |
| `arrival_observed_at` | 10:09:50 | Thời điểm được nguồn ghi nhận là đã đến |
| `event_received_at` | 10:11:20 | Thời điểm hệ thống nhận sự kiện |
| `arrival_basis_time` | 10:09:50 sau xác minh | Thời điểm được chấp nhận để tính nhãn hành chính |
| `decision_at` | 10:12:00 | Thời điểm người có quyền chấp nhận bằng chứng/sửa nhãn |
| `policy_version` | `ARR-MP-v3` | Tái dựng được quy tắc đã áp dụng |

Trong lưu trữ có thể dùng thời điểm chuẩn hóa và giữ ngữ cảnh múi giờ của lịch. Không so sánh chuỗi hiển thị đã bỏ múi giờ, không dùng ngày của trình duyệt để xác định ngày hẹn của cơ sở.

### 7.2. Sự kiện đến chậm do kết nối

Quầy mô phỏng ghi nhận đến tại 10:09:50 nhưng đồng bộ lúc 10:11:20:

- Nếu nguồn là thiết bị/quầy đã được phép, có bằng chứng thời gian và không có mâu thuẫn, người có quyền hoặc quy tắc đã được phê duyệt có thể chấp nhận 10:09:50 làm căn cứ.
- Nếu chỉ là giờ khai báo trên điện thoại hoặc đồng hồ nguồn bị lệch chưa xác minh, lưu nguyên khai báo cùng trạng thái `NEEDS_VERIFICATION`; không tự coi đó là chứng cứ để lùi giờ.
- Giao diện phải phân biệt “nhãn tạm từ thời điểm nhận” với “nhãn đã xác nhận từ bằng chứng đến”, nếu hệ thống có tính nhãn tạm.
- Khi chấp nhận bằng chứng mới, ghi sự kiện điều chỉnh liên kết bản cũ, không ghi đè mất lịch sử.

Ngược lại, yêu cầu xác nhận giữ chỗ gửi trước hạn nhưng được quyết định sau hạn không được lấy giờ điện thoại làm căn cứ vượt hạn. Hai quy tắc khác nhau vì một bên là ghi nhận thực tế đến, một bên là cấp quyền chiếm năng lực có thể đang được người khác tranh chấp.

### 7.3. Lịch bị đổi giờ sau khi đã có sự kiện đến

Nếu lịch chuyển từ 10:00 sang 10:30, phải biết thay đổi có hiệu lực lúc nào, người nào đồng ý và sự kiện đến gắn với phiên bản nào. Không âm thầm tính lại toàn bộ lịch sử khiến báo cáo cũ từ “trong cửa sổ” thành “đến sớm”. Có thể hiển thị nhãn theo lịch hiện hành cho vận hành, nhưng phải giữ nhãn và căn cứ lịch sử theo phiên bản để kiểm toán.

Nếu người đến theo thông báo cũ do cơ sở gửi đổi lịch chậm, đó là ngoại lệ truyền thông/lịch cần xác minh, không phải bằng chứng để tự quy trách nhiệm đến muộn cho người có lịch.

## 8. Phân quyền và phạm vi dữ liệu

| Vai trò mô phỏng | Được làm trong phạm vi được giao | Không được tự làm |
|---|---|---|
| Người đặt lịch | Xem lịch của mình/người được đại diện hợp lệ; đề nghị đổi/hủy; cung cấp bằng chứng | Sửa giờ máy chủ, sửa hạn giữ chỗ hoặc đọc lịch người khác |
| Tiếp đón | Tra cứu tối thiểu để nhận diện đúng lịch; ghi sự kiện đến; đề nghị xử lý ngoại lệ | Xóa bằng chứng gốc, chuyển lịch sang hồ sơ khác, thu hồi lịch người khác |
| Điều phối lịch | Kiểm tra năng lực, thực hiện đổi lịch trong thẩm quyền | Bỏ qua sức chứa hoặc tự quyết định ưu tiên chuyên môn |
| Người duyệt ngoại lệ | Duyệt loại ngoại lệ và phạm vi cơ sở được giao, ghi lý do | Duyệt ngoài phạm vi hoặc sửa ngược nhật ký |
| Thu ngân/đối soát | Kiểm chứng giao dịch, xử lý nghĩa vụ tiền theo quyền và quyết định hợp lệ | Tự coi “đến muộn” là lệnh phạt hay “hết giữ” là bằng chứng chưa nhận tiền |
| Kiểm soát/kiểm toán | Đọc chuỗi sự kiện cần thiết trong phạm vi được cấp | Truy cập nội dung sức khỏe không phục vụ việc kiểm tra |

Quyền phải kiểm tra ở phía xử lý giao dịch, không chỉ ẩn nút giao diện. Mã lịch hoặc mã giữ chỗ không phải là thông tin xác thực cho phép xem toàn bộ hồ sơ người bệnh. Nhật ký vận hành không cần chứa chẩn đoán, nội dung kết quả hay toàn bộ hồ sơ; chỉ lưu định danh tham chiếu và thông tin đủ phục vụ mục đích.

Nếu người tiếp đón đề nghị sửa `arrival_basis_time`, đặc tả phải nói rõ ai duyệt, loại bằng chứng nào được chấp nhận và cách ngăn tự duyệt nếu chính sách yêu cầu tách vai trò. Việc xóa/đính chính dữ liệu theo quyền hợp lệ là quy trình riêng, không thực hiện bằng cách xóa dòng audit để “làm sạch lịch”.

## 9. Xung đột cần mô tả bằng kết quả giao dịch

### 9.1. Xác nhận giữ chỗ và tác vụ hết hạn cùng chạy

Hai tiến trình cùng nhìn thấy `H-006-A = ACTIVE`. Kết quả cuối chỉ được thuộc một nhánh:

- Xác nhận hợp lệ được tuần tự hóa trước hạn: giữ chỗ thành `CONSUMED`, lịch được tạo; tác vụ hết hạn không được giải phóng năng lực đó.
- Hết hạn hoặc xác nhận được quyết định từ hạn trở đi: giữ chỗ không còn quyền xác nhận; không được có lịch được tạo từ giữ chỗ này.

Việc chọn cơ chế khóa hay kiểm tra phiên bản thuộc thiết kế triển khai. Yêu cầu nghiệp vụ là chuyển trạng thái, kiểm tra hạn và phân bổ năng lực phải nhất quán, không có khoảng giữa giải phóng chỗ và tạo lịch.

### 9.2. Hủy/đổi lịch đồng thời với ghi nhận đến

Ví dụ quầy mở `APT-006-A` phiên bản 2, trong lúc người đặt đã đổi sang `APT-006-B` và phiên bản cũ thành `SUPERSEDED`:

- Khi quầy gửi lệnh, hệ thống phải kiểm tra lại phiên bản hiện hành.
- Không mở lượt mới dựa trên màn hình cũ. Trả `APPOINTMENT_VERSION_CONFLICT` và cho tra cứu kết quả thay đổi được phép xem.
- Nếu có bằng chứng người đã đến trước quyết định đổi, lưu sự kiện thực tế và chuyển ngoại lệ đối soát; không xóa bằng chứng để khớp trạng thái mới.
- Đổi lịch hoàn tất phải lưu liên kết lịch trước/sau, lý do, người thực hiện, thời điểm và tình trạng thông báo.

Trong mô hình dùng hai lịch liên kết, khung cũ chỉ được giải phóng sau khi việc chuyển sang khung mới đã được xác nhận nhất quán; nếu đổi thất bại phải giữ kết quả cũ đúng trạng thái, không để cả hai lịch cùng chiếm năng lực ngoài ý muốn.

### 9.3. Gửi lại, nhiều quầy và lỗi mạng

Một lần quét mã bị gửi ba lần với cùng khóa yêu cầu phải trả cùng kết quả đã ghi, không tạo ba lượt tiếp nhận. Nếu hai quầy dùng hai khóa khác nhau cho cùng lịch, hệ thống vẫn cần điều kiện duy nhất về lượt đang hiệu lực trong phạm vi tiếp nhận đã định nghĩa. Không dùng khóa yêu cầu như biện pháp duy nhất chống mọi dạng trùng.

Mất phản hồi không chứng minh giao dịch thất bại. Giao diện cần tra cứu kết quả bằng mã yêu cầu/lịch trước khi thực hiện lại một hành động có tác động. Cùng khóa nhưng nội dung yêu cầu khác phải bị phát hiện, không được trả kết quả cũ như thể dữ liệu mới đã được xử lý.

### 9.4. Cơ sở thay đổi năng lực sau khi lịch được xác nhận

Tài nguyên ngừng nhận lịch hoặc cơ sở điều chỉnh lịch làm phát sinh ngoại lệ phía cơ sở. Không được đổi thời điểm đến của người có lịch để che xung đột, cũng không dùng tác vụ hết hạn giữ chỗ để thu hồi lịch đã xác nhận. Phải ghi đúng bên khởi phát, đề nghị phương án hành chính hợp lệ, tác động năng lực, trạng thái thông báo và các quyết định liên quan.

## 10. Tác động tiền và liên kết với dịch vụ

Thời gian và tiền là hai chuỗi cần đối chiếu, không phải một trạng thái chung.

### 10.1. Tiền đến sau khi giữ chỗ hết hạn

Tình huống độc lập `FIN-006-1`: khoản thu mô phỏng 200.000 đồng được bên thanh toán thông báo thành công lúc 09:25:02, sau hạn giữ chỗ 09:25:00, và chưa có lịch xác nhận.

- Hệ thống ghi nhận khoản tiền đã xác minh bằng mã giao dịch, bên trả và giữ chỗ liên quan; không được hiển thị “chưa thu” chỉ vì không có lịch.
- Không tự chiếm lại khung đã phân bổ cho người khác.
- Thu ngân/đối soát xác định trạng thái đang xử lý. Trong bài tập, chỉ có hai kết quả có căn cứ: hoàn theo phê duyệt hợp lệ hoặc phân bổ sang lịch mới khi có chỗ và có sự đồng ý phù hợp.
- Nếu hoàn toàn bộ, số hoàn là 200.000 đồng và số còn phân bổ là 0 đồng; chỉ ghi “đã hoàn” khi có bằng chứng hoàn thành. Trạng thái chờ hoàn không đồng nghĩa tiền đã về.

Nếu tiền thành công trước hạn nhưng xác nhận lịch chưa được quyết định trước hạn, vẫn phải xử lý ngoại lệ theo quy tắc đã đặc tả. Không lấy thời điểm thanh toán để âm thầm bỏ qua quyền của người khác đối với năng lực.

### 10.2. Lịch đến muộn có khoản trả trước

Tình huống độc lập `FIN-006-2`: `APT-006-C` đã xác nhận và có khoản trả trước giả lập 300.000 đồng do người đặt trả. Ghi nhận đến muộn không tự trừ khoản này. Nếu lịch được giữ nguyên, đổi hoặc hủy, việc giữ nguyên phân bổ/điều chuyển/hoàn tiền phải có quyết định riêng, bảo đảm không cùng dùng 300.000 đồng cho hai lịch.

Hai tình huống tài chính trên độc lập, không cộng thành một khoản phải thu của cùng người.

### 10.3. Khi đã có lượt, chỉ định hoặc kết quả

- Không tự hủy chỉ định/dịch vụ chỉ vì thay đổi nhãn đến; cần kiểm tra trạng thái thực tế và quyền hủy theo quy trình dịch vụ.
- Nếu hủy dịch vụ đã thu tiền, phải có liên kết quyết định hủy, giao dịch gốc, bên chịu phí và giao dịch hoàn/điều chỉnh; không xóa khoản thu cũ.
- Nghĩa vụ người bệnh, bảo hiểm và bên bảo lãnh là các phần riêng. Thay đổi lịch không đủ căn cứ kết luận bảo hiểm trả hoặc từ chối phần nào; cần kiểm chứng quyền lợi qua quy trình được phép.
- Không đổi chủ thể, giờ phát hành hoặc nội dung kết quả để làm cho hồ sơ “khớp giờ hẹn mới”. Nếu kết quả cần điều chỉnh, dùng chuỗi phiên bản và phê duyệt riêng.

## 11. Ví dụ hoàn chỉnh: năng lực, sự kiện đến và bằng chứng

Các nhánh dưới đây sử dụng cùng cấu hình giả lập nhưng **là các lần chạy độc lập**, không ghép thành một lịch sử duy nhất.

### 11.1. Đầu vào chung

- `CS-MP-A`, ngày 12/04/2030, múi giờ `Asia/Ho_Chi_Minh`.
- `SLOT-A-1000`, giờ 10:00, sức chứa một lịch; không có cơ chế tăng sức chứa tự động.
- Giữ chỗ `H-006-A`: 09:20:00 đến trước 09:25:00.
- Nếu xác nhận thành công: `APT-006-A`, chính sách `ARR-MP-v3`, cửa sổ hành chính [09:45:00, 10:10:00].
- Một hồ sơ người bệnh giả lập `NB-MP-006`; các mã không chứa thông tin sức khỏe thật.
- Nhân viên tiếp đón chỉ có quyền ghi nhận đến và đề nghị ngoại lệ; điều phối có quyền đổi lịch trong cơ sở; người duyệt và thu ngân theo phân quyền ở mục 8.

### 11.2. Các nhánh và kết quả cần giải thích

| Nhánh | Dữ kiện | Kết quả nghiệp vụ phải có |
|---|---|---|
| A | Xác nhận được quyết định lúc 09:24:59 | Tạo một lịch, giữ chỗ `CONSUMED`, năng lực không được cấp tiếp cho người khác |
| B | Xác nhận được quyết định đúng 09:25:00 | Không tạo lịch từ giữ chỗ này; muốn đặt tiếp phải kiểm tra và cấp giữ chỗ mới |
| C | Đã xác nhận; đến có bằng chứng lúc 09:35:00 | Nhãn đến sớm; không tự đổi lịch 10:00 hay chiếm một khung khác |
| D | Đã xác nhận; đến đúng 10:10:00 | Trong cửa sổ hành chính theo chính sách giả lập |
| E | Đã xác nhận; đến 10:10:01 | Nhãn muộn; không tự hủy lịch, giải phóng năng lực hay phạt tiền |
| F | Quầy ghi nhận 10:09:50, máy chủ nhận 10:11:20 | Lưu hai thời điểm; dùng căn cứ đã được chấp nhận, ghi rõ quy trình xác minh nếu cần |
| G | Màn hình quầy còn lịch cũ, phía người đặt vừa đổi lịch thành công | Kiểm tra phiên bản, không mở lượt từ trạng thái cũ, giữ bằng chứng đến thực tế |
| H | Cùng sự kiện đến bị gửi lại ba lần | Một kết quả hiệu lực, trả lại mã sự kiện/lượt đã có, không sinh ba lượt |

### 11.3. Tiêu chí nghiệm thu cho ca

- Tra cứu được vì sao A thành công nhưng B không thành công, bằng thời gian quyết định và phiên bản giữ chỗ.
- Sau A, tác vụ quét hết hạn chạy lại không thể giải phóng chỗ của lịch xác nhận.
- C, D, E có nhãn khác nhau nhưng không nhánh nào tự sinh quyết định chuyên môn hoặc từ chối chăm sóc.
- F không dùng thời gian điện thoại chưa kiểm chứng để sửa sự thật; mọi thay đổi căn cứ có lịch sử.
- G không tạo hai lượt cho cùng sự kiện chỉ vì lịch đã đổi mã.
- H chịu được cả gửi lại cùng khóa lẫn hai quầy gửi hai khóa khác nhau.
- Khoản tiền, nếu có trong một nhánh mở rộng, được đối soát độc lập với nhãn đến.

### 11.4. Sản phẩm mẫu đầu-cuối của một lần chạy

Đây là **một lần chạy riêng** kết hợp xác nhận hợp lệ và đến muộn, không cộng dồn các nhánh A–H. Dùng nguyên đầu vào mục 11.1; chưa phát sinh khoản thu, chỉ định hay kết quả. Quy trình mô phỏng cho phép người duyệt `SUP-MP-006` tại `CS-MP-A` phê duyệt ngoại lệ hành chính giữ nguyên lịch, nhưng không cho đổi năng lực hoặc quyết định chăm sóc. Các mốc xử lý bên dưới chỉ mô tả nhật ký phần mềm, không phải thời gian chờ được khuyến nghị.

| Bước và đầu vào | Quyết định/đầu ra hoàn chỉnh cần lưu |
|---|---|
| Cấp giữ chỗ lúc 09:20:00 | `H-006-A`, phiên bản 1, `ACTIVE`, gắn `NB-MP-006` và `SLOT-A-1000`, hạn 09:25:00 |
| `REQ-C-006` được quyết định lúc 09:24:59; chủ thể và điều kiện hợp lệ | Cùng giao dịch tạo `APT-006-A` phiên bản 1, `CONFIRMED`, giờ 10:00; `H-006-A` phiên bản 2 thành `CONSUMED`. Một đơn vị năng lực chuyển từ giữ chỗ sang lịch, không bị cộng thành hai |
| Tác vụ hết hạn kiểm tra lúc 09:25:01 | Không giải phóng `SLOT-A-1000` vì giữ chỗ đã tiêu thụ; ghi kết quả bỏ qua theo trạng thái hiện hành |
| Tiếp đón `REC-MP-006` quan sát và hệ thống nhận lúc 10:10:01 | Ghi `ARR-006-A`, nguồn quầy được phép; căn cứ 10:10:01 đã được chấp nhận; `policy_version = ARR-MP-v3`; nhãn `LATE_OUTSIDE_WINDOW`; lịch vẫn `CONFIRMED`, không tự đổi giờ |
| Cần ngoại lệ hành chính theo mô hình của lần chạy | Ghi `EXC-006-A = OPEN`, người đề nghị, lịch/phiên bản, bằng chứng đến và lý do hành chính; chưa coi đề nghị là phê duyệt |
| `SUP-MP-006` duyệt giữ lịch, không đổi khung | `EXC-006-A = APPROVED`, lưu loại/phạm vi duyệt và thời điểm; ghi quyết định giữ nguyên lịch, không áp phí, không cấp năng lực bổ sung. Quyết định không phải lệnh chuyên môn |
| Lệnh tiếp nhận `REQ-A-006` kiểm tra đúng người, phiên bản hiện hành và chưa có lượt trong phạm vi đã định nghĩa | Tạo một bản ghi tiếp nhận hành chính `REG-006-A` liên kết `APT-006-A`, `ARR-006-A`, `NB-MP-006`. Không tự sinh chỉ định/kết quả hoặc tự coi dịch vụ đã bắt đầu |
| Cùng `REQ-A-006` và cùng nội dung được gửi lại ba lần | Cả ba phản hồi trỏ cùng `REG-006-A`; tổng một lượt hành chính hiệu lực. Nếu quầy khác dùng khóa khác, điều kiện duy nhất theo phạm vi tiếp nhận vẫn ngăn tạo lượt thứ hai |
| Hoàn tất đối chiếu lần chạy | Một lịch, một bản ghi tiếp nhận; khoản thu/hoàn/phí phát sinh đều 0 đồng; không suy ra bảo hiểm đã duyệt. Trạng thái thông báo được lưu riêng, không làm thay đổi kết quả giao dịch |

`REG-006-A` là đối tượng tiếp nhận nội bộ của bài, không mặc định ánh xạ một-một sang FHIR Encounter. Phải đặc tả riêng khi tích hợp: [HL7 FHIR R4 Appointment, phần trạng thái và Encounter](https://hl7.org/fhir/R4/appointment.html) giúp tra cứu sự khác nhau giữa đặt lịch, ghi nhận đến và bước bắt đầu dịch vụ. Không đổi tên một bản ghi hành chính thành bằng chứng đã thực hiện dịch vụ.

### 11.5. Giải thích thiết kế và bộ nghiệm thu

1. **Chuyển cam kết năng lực thay vì thả rồi đặt lại:** giữ chỗ và lịch không đồng thời chiếm hai đơn vị; tác vụ hết hạn không thể cấp lại chỗ sau xác nhận thành công.
2. **Lưu nhãn đến tách khỏi trạng thái lịch:** bằng chứng 10:10:01 giải thích nhãn muộn nhưng không đủ thẩm quyền hủy lịch hay làm phát sinh phí. Ngoại lệ phải có người và phạm vi duyệt riêng.
3. **Lưu cả kết quả theo yêu cầu lẫn điều kiện chống trùng theo nghiệp vụ:** khóa xử lý được gửi lại cùng yêu cầu; ràng buộc tiếp nhận xử lý hai quầy dùng khóa khác nhau.
4. **Tách tiếp nhận, dịch vụ và tiền:** bản ghi `REG-006-A` không cho phép báo dịch vụ đã làm, bảo hiểm đã chấp nhận hoặc đã có khoản thu. Nhờ vậy dữ liệu thống kê và đối soát không dựa vào nhãn đến.

| Mã | Given – dữ kiện đã có | When – hành động | Then – kết quả kiểm chứng |
|---|---|---|---|
| AC-01 | Giữ chỗ hợp lệ, sức chứa một, đúng quyền | Quyết định xác nhận lúc 09:24:59 | Một lịch `CONFIRMED`, giữ chỗ `CONSUMED`, một cam kết năng lực |
| AC-02 | Một lần chạy mới, không có kết quả xác nhận thành công trước đó | Quyết định xác nhận đúng 09:25:00 | Không tạo lịch từ `H-006-A`, trả `HOLD_EXPIRED`; tác vụ nền chậm không đổi kết quả |
| AC-03 | Lịch đã xác nhận; bằng chứng đến hợp lệ | Căn cứ đến lần lượt là 09:45:00 và 10:10:00 trong hai lần chạy độc lập | Cả hai `WITHIN_ADMIN_WINDOW`; không tự quyết định thanh toán hay chăm sóc |
| AC-04 | Lịch `CONFIRMED`, chưa có quyết định thay đổi | Đến lúc 10:10:01 | Ghi `LATE_OUTSIDE_WINDOW`, lịch/năng lực giữ nguyên; không tự phạt, hủy hoặc ghi `NO_SHOW` |
| AC-05 | `REQ-A-006` đã tạo `REG-006-A` | Gửi lại cùng khóa và nội dung; sau đó thử tạo lượt cùng phạm vi từ quầy khác | Trả kết quả cũ hoặc xung đột nghiệp vụ có tham chiếu được phép xem; tổng vẫn một lượt hiệu lực |
| AC-06 | Tiếp đón chỉ có quyền đề nghị ngoại lệ | Gửi lệnh tự phê duyệt hoặc sửa căn cứ đến ngoài quyền | Từ chối thay đổi, lưu quyết định quyền và bằng chứng gốc; không che sự kiện người đã đến |

**Nhánh tiền độc lập để kiểm chứng kết thúc ngoại lệ:** với `FIN-006-1` mục 10.1, giả sử khoản thu 200.000 đồng đã được xác minh, người có quyền đã duyệt hoàn toàn bộ và bằng chứng hoàn `REF-006-1` đã xác nhận hoàn thành. Kết quả là giữ chỗ hết hạn không tạo lịch, thu gốc 200.000 đồng được giữ trong lịch sử, hoàn 200.000 đồng về bên trả gốc, tiền ròng còn giữ 0 đồng, số phân bổ sang lịch mới 0 đồng. Nếu mới có yêu cầu hoàn mà chưa có bằng chứng hoàn thành, vẫn phải ghi chờ hoàn và tiền ròng đang giữ là 200.000 đồng. Không gộp nhánh này với lần chạy không thu tiền hoặc khoản trả trước 300.000 đồng của `FIN-006-2`.

## 12. Bằng chứng tối thiểu và khả năng giải thích

Một bản ghi kiểm toán nên đủ để tái dựng **ai làm gì, với đối tượng nào, dựa vào đâu và kết quả nào**, không sao chép toàn bộ dữ liệu sức khỏe.

| Nhóm bằng chứng | Nội dung tối thiểu theo mục đích |
|---|---|
| Yêu cầu | Mã yêu cầu, khóa chống lặp, loại hành động, người/kênh gửi, phạm vi cơ sở |
| Trạng thái | Mã giữ chỗ/lịch/lượt, phiên bản trước-sau, liên kết lịch thay thế nếu có |
| Thời gian | Thời gian nhận, quyết định, thời gian đến khai báo/quan sát và căn cứ được chấp nhận; múi giờ hiển thị |
| Chính sách | Phiên bản quy tắc giữ chỗ, phiên bản cửa sổ đến, quy tắc bao gồm/không bao gồm mốc |
| Quyền và ngoại lệ | Vai trò thực thi, người duyệt, lý do, tham chiếu bằng chứng, phạm vi phê duyệt |
| Năng lực | Khung bị tác động, kết quả giữ/cấp/giải phóng, mã xung đột nếu có |
| Tài chính | Tham chiếu khoản thu/hoàn, bên chịu phần nào, trạng thái đối soát; chỉ người có quyền xem chi tiết |
| Thông báo | Nội dung phiên bản thông báo hoặc mẫu tham chiếu, kênh, lần gửi và kết quả giao nhận có thể xác minh |

Nhật ký phải tách “đã yêu cầu”, “đã xử lý thành công” và “đã thông báo”. Một yêu cầu hoàn tiền hoặc một thông báo đổi lịch đã vào hàng đợi chưa phải là kết quả hoàn tất.

Báo cáo vận hành cần tránh nhập nhằng:

- Số giữ chỗ hết hạn không phải số người có lịch không đến.
- Số sự kiện đến muộn cần ghi rõ căn cứ thời gian và phiên bản chính sách.
- Ngoại lệ do cơ sở đổi lịch không được gộp thành lỗi đến muộn của người có lịch.
- Đếm người, lịch, sự kiện đến và lượt tiếp nhận là bốn chỉ số khác nhau; gửi lại dữ liệu không được làm tăng số lượt.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa đặc tả |
|---|---|---|
| Dùng một trường `expired_at` cho cả giữ chỗ và lịch | Lịch đã xác nhận bị thu hồi vì hết thời gian đến | Tách hạn giữ chỗ và cửa sổ đến; ghi rõ tác động của từng mốc |
| Để tác vụ nền quyết định hiệu lực duy nhất | Xác nhận muộn lọt qua khi tác vụ chạy chậm | Kiểm tra hạn trong giao dịch xác nhận bằng thời gian máy chủ |
| Dùng thời gian bấm nút của trình duyệt | Có thể cấp trùng chỗ hoặc nhận thời gian bị sửa | Dùng thời điểm quyết định có thẩm quyền cho giữ chỗ |
| Tự hủy ngay khi đến muộn | Mất lịch và sai phân bổ năng lực, tiền | Ghi nhãn hành chính, tách quyết định ngoại lệ/đổi/hủy |
| Cứ đến sớm là mở lượt mới | Trùng lượt, sai báo cáo và liên kết dịch vụ | Kiểm tra lịch hiện hành, nhận diện và điều kiện mở lượt |
| Sửa giờ đến để đi qua màn hình | Mất dấu sự thật, không giải thích được khiếu nại | Lưu bằng chứng gốc, bản điều chỉnh và phê duyệt |
| Cứ tiền thành công là hồi sinh giữ chỗ | Tranh chấp lịch với người đã được cấp chỗ | Đối soát tiền riêng; cấp lại chỗ chỉ khi kiểm tra hợp lệ |
| Cho người duyệt ngoại lệ quyền vượt mọi kiểm tra | Cam kết năng lực vượt sức chứa, sai quyền truy cập | Phê duyệt không thay thế kiểm tra năng lực và phạm vi quyền |
| Tính lại nhãn cũ sau mỗi lần đổi lịch | Báo cáo lịch sử thay đổi không giải thích được | Giữ phiên bản lịch, chính sách và căn cứ của từng quyết định |
| Ghi thông tin sức khỏe vào lý do đến muộn | Lộ dữ liệu không cần thiết | Dùng mã lý do hành chính và tham chiếu tối thiểu theo quyền |

## Bài thực hành

Dùng đúng cấu hình giả lập ở mục 11.1: ngày 12/04/2030 tại `CS-MP-A`, múi giờ `Asia/Ho_Chi_Minh`, khung 10:00 sức chứa một, hạn giữ chỗ 09:25:00, cửa sổ đến [09:45:00, 10:10:00]. Sáu bài là sáu ca độc lập, không ghép trạng thái hay cộng dồn tiền; không dùng làm chính sách cho cơ sở thật.

1. **Kiểm biên giữ chỗ.** Đầu vào: yêu cầu tới cổng lúc 09:24:58 nhưng thời điểm quyết định giao dịch là 09:25:00; giữ chỗ còn hiển thị `ACTIVE`, tác vụ hết hạn chưa chạy, chưa có kết quả xác nhận thành công trước đó. Đầu ra: một dòng quyết định gồm mã kết quả, có/không tạo lịch, căn cứ so sánh và lý do trạng thái `ACTIVE` chưa đủ.
2. **Kiểm hai biên cửa sổ đến.** Đầu vào: hai lịch độc lập đã xác nhận có bằng chứng đến được chấp nhận lần lượt đúng 09:45:00 và đúng 10:10:00. Đầu ra: bảng hai dòng ghi nhãn, trạng thái lịch sau ghi nhận; nêu ít nhất hai kết luận không được phép suy ra từ nhãn đó.
3. **Xử lý bằng chứng tranh chấp.** Đầu vào: người đặt gửi ảnh màn hình còn 20 giây, nhưng máy chủ đã hết hạn và khung đã có lịch người khác. Đầu ra: danh sách ít nhất bốn nhóm bằng chứng cần đối chiếu, ba hành động bị cấm và một hướng xử lý đặt lại không xâm phạm lịch đã cấp.
4. **Hợp nhất sự kiện đến muộn do mạng.** Đầu vào: quầy A ghi nhận đến lúc 10:09:55 trên thiết bị được phê duyệt, đồng bộ lúc 10:12:00; quầy B đã tạo ghi nhận tạm và một bản ghi tiếp nhận `REG-B` lúc 10:11:30 cho cùng lịch; chưa có lượt khác. Đầu ra: chuỗi xử lý gồm kiểm chứng căn cứ, sự kiện điều chỉnh nhãn, liên kết bằng chứng A/B và kết quả chống trùng. Không xóa `REG-B` hoặc bằng chứng nguồn.
5. **Bảo toàn tiền khi đến muộn.** Đầu vào: lịch đã xác nhận có khoản trả trước 300.000 đồng do người đặt trả, đến lúc 10:10:01; chưa có chính sách phí áp dụng hay quyết định hủy/hoàn. Thu ngân đề nghị tự đổi toàn bộ tiền thành phí muộn. Đầu ra: quyết định cho phép/từ chối đề nghị, căn cứ/quyền còn thiếu và bảng ba số tiền: đã nhận, đang phân bổ, phí mới phát sinh trước khi có quyết định hợp lệ.
6. **Thiết kế lịch sử đổi giờ phía cơ sở.** Đầu vào: lịch phiên bản 1 giờ 10:00, bằng chứng đến 09:55 đã được chấp nhận; cơ sở quyết định đổi sang 10:30 lúc 10:05; thông báo gửi lúc 10:07 nhưng chưa xác minh người nhận đã nhận. Đầu ra: dòng thời gian phân biệt sự kiện đến, phiên bản trước/sau và trạng thái thông báo; thêm ba tiêu chí Given–When–Then để không quy lỗi thời gian cho người có lịch và không mở trùng lượt.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. `HOLD_EXPIRED` — không tạo lịch từ giữ chỗ này — `09:25:00 < 09:25:00` là sai. Điều kiện yêu cầu vừa đúng trạng thái vừa quyết định trước hạn; tác vụ nền chưa chạy không gia hạn quyền chiếm năng lực. Muốn đặt tiếp phải kiểm tra chỗ và cấp giữ chỗ mới.
2. Hai dòng đều có nhãn `WITHIN_ADMIN_WINDOW`, lịch vẫn `CONFIRMED` nếu không có quyết định khác vì hai biên đều được bao gồm. Không suy ra mức độ cần chăm sóc, thứ tự chuyên môn, tình trạng thanh toán, bảo hiểm đã duyệt hay lượt đã mở chỉ từ nhãn đến.
3. Đối chiếu: mã/phiên bản và hạn giữ chỗ; đồng hồ máy chủ và thời điểm quyết định; chủ thể yêu cầu và kết quả cấp năng lực; phiên bản màn hình/thông báo cùng dấu vết nhận gửi. Ảnh màn hình cần xác minh, không tự tạo quyền giữ chỗ. Cấm hồi sinh giữ chỗ cũ, thu hồi lịch người khác, ghi lùi thời gian hoặc dùng lỗi đặt lịch để quyết định từ chối chăm sóc. Hướng hợp lệ là tra cứu chỗ hiện tại theo quyền, cấp giữ chỗ mới nếu còn hoặc cung cấp lựa chọn đặt khác trong quy trình hành chính.
4. Lưu A là nguồn quan sát 10:09:55, thời điểm nhận 10:12:00; giữ B với thời điểm 10:11:30 và mọi nhãn tạm. Kiểm tra độ tin cậy thiết bị, bằng chứng và quyền chấp nhận, không chỉ dựa vào việc đồng hồ A sớm hơn. Nếu A được chấp nhận, ghi sự kiện điều chỉnh có liên kết nhãn tạm sang `WITHIN_ADMIN_WINDOW` vì 10:09:55 nằm trong cửa sổ; nếu chưa đủ bằng chứng, giữ trạng thái cần xác minh. Liên kết cả A/B tới một lịch và `REG-B` đang có, không tạo lượt mới. Kết quả là một bản ghi tiếp nhận hiệu lực, vẫn tái dựng được bằng chứng và quyết định thay đổi.
5. Từ chối tự chuyển tiền thành phí: nhãn muộn không phải căn cứ thu. Còn thiếu chính sách phí áp dụng, điều kiện, thẩm quyền quyết định và sự chấp thuận cần thiết; thu ngân không được tự tạo căn cứ. Trước quyết định mới: đã nhận 300.000 đồng, vẫn phân bổ cho lịch 300.000 đồng, phí mới phát sinh 0 đồng; lịch và bên trả không đổi. Chưa có hoàn thì không ghi đã hoàn, chưa có dịch vụ hoàn tất thì không gọi toàn bộ khoản trả trước là doanh thu dịch vụ. Không cùng dùng khoản này cho hai lịch hoặc tự chia cho bảo hiểm.
6. Dòng thời gian: 09:55 ghi đến gắn lịch phiên bản 1 giờ 10:00 và `ARR-MP-v3`, nhãn lịch sử `WITHIN_ADMIN_WINDOW`; 10:05 lưu quyết định phía cơ sở tạo phiên bản 2 giờ 10:30 và liên kết trước/sau; 10:07 lưu đã gửi thông báo, kết quả giao nhận chưa xác minh. Không tự suy ra cửa sổ của phiên bản 2 nếu chưa được cung cấp chính sách gắn với nó. Ba tiêu chí mẫu: (a) Given sự kiện 09:55 đã chấp nhận, When đổi giờ 10:05, Then nhãn/căn cứ lịch sử vẫn truy được theo phiên bản 1; (b) Given mới biết đã gửi lúc 10:07, When báo cáo truyền thông, Then không ghi người đặt đã nhận/đồng ý và không đổ lỗi đến muộn; (c) Given đã có lượt liên kết sự kiện, When tra cứu/tiếp nhận theo phiên bản mới, Then liên kết lại đúng quan hệ được phép, không tạo lượt thứ hai. Nhờ vậy thay đổi lịch không làm mất sự thật hoặc tăng sai số lượt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một giữ chỗ hết hạn không thể được gọi ngay là một lịch hẹn `NO_SHOW`?
2. Có thể dùng cùng một căn cứ thời gian để quyết định xác nhận giữ chỗ và sửa nhãn đến trong mọi tình huống không? Vì sao?
3. Điều gì xảy ra nếu yêu cầu xác nhận đã thành công trước hạn nhưng phản hồi bị mất, rồi cùng yêu cầu được gửi lại sau hạn?
4. Vì sao khóa chống lặp chưa đủ khi hai quầy dùng hai khóa khác nhau cho cùng một lần tiếp nhận?
5. Người duyệt ngoại lệ có thể bỏ qua sức chứa hoặc cho xem toàn bộ hồ sơ người bệnh chỉ vì đang xử lý đến muộn không?
6. Phân biệt “đã yêu cầu hoàn”, “đã hoàn” và “tiền còn giữ” khi đối soát một giữ chỗ hết hạn.
7. Vì sao thay đổi giờ lịch không cho phép tự sửa chủ thể, nội dung hoặc giờ phát hành của kết quả đã tồn tại?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Giữ chỗ là cam kết tạm trước xác nhận; có thể chưa có lịch để đối chiếu việc đến. `NO_SHOW` là kết luận hành chính cần quy trình, bằng chứng và quyền riêng cho lịch phù hợp, không phải tên khác của `HOLD_EXPIRED`.
2. Không. Xác nhận giữ chỗ dùng thời điểm quyết định có thẩm quyền để phân bổ năng lực tranh chấp. Nhãn đến có thể dùng bằng chứng quan sát đã được chấp nhận dù nhận dữ liệu muộn. Dùng giờ điện thoại cho cả hai có thể cấp chỗ quá hạn hoặc làm sai lịch sử đến.
3. Tra kết quả đã ghi và trả lại lịch đã tạo, không xác nhận mới hoặc tạo thêm lịch. Phải kiểm tra cùng khóa và cùng nội dung; kết quả cũ thành công trước hạn vẫn hợp lệ, nhưng khóa cũ kèm nội dung khác không được xem như yêu cầu cũ hợp lệ.
4. Khóa chỉ nhận diện lần yêu cầu trong phạm vi đã đặc tả. Hai khóa khác nhau không chứng minh hai lần đến khác nhau; cần điều kiện duy nhất theo lịch/sự kiện/phạm vi tiếp nhận và kiểm tra lượt hiện hành trong xử lý nhất quán.
5. Không. Phê duyệt bị giới hạn theo loại ngoại lệ, cơ sở và quyền đã cấp, không thay thế kiểm tra năng lực hoặc nhu cầu truy cập tối thiểu. Duyệt giữ nguyên lịch không phải quyền đọc nội dung kết quả hoặc quyết định chuyên môn.
6. “Đã yêu cầu hoàn” là đã tạo tác vụ, chưa chứng minh dòng tiền ra; “đã hoàn” cần bằng chứng hoàn thành gắn giao dịch gốc và bên nhận hợp lệ. Tiền còn giữ là thu đã xác minh trừ hoàn đã hoàn thành, không trừ đơn thuần số đang chờ hoàn; nhờ đó không báo thiếu tiền đang phải xử lý.
7. Lịch, chỉ định và kết quả là các đối tượng khác nhau. Sửa lịch không chứng minh kết quả sai, không cấp quyền sửa kết quả và không được làm mất quan hệ nguồn; nếu thật sự cần điều chỉnh kết quả, phải dùng quy trình phê duyệt và chuỗi phiên bản riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Tách riêng `hold_expires_at`, hai biên cửa sổ đến và đối tượng mang từng loại hạn; không có một nút hết hạn dùng chung cho giữ chỗ và lịch.
- [ ] Có kiểm thử xác nhận trước/đúng/sau 09:25:00; dùng thời điểm quyết định giao dịch, không phụ thuộc tác vụ nền hay đồng hồ trình duyệt.
- [ ] Có kiểm thử 09:44:59, 09:45:00, 10:10:00 và 10:10:01; hai biên cửa sổ được bao gồm đúng cấu hình giả lập.
- [ ] Chứng minh tác vụ hết hạn chạy lại không giải phóng năng lực của lịch đã xác nhận; sức chứa một không tạo hai cam kết hiệu lực.
- [ ] Gửi lại cùng khóa/nội dung trả kết quả cũ; cùng khóa khác nội dung bị phát hiện; hai quầy khác khóa không tạo hai lượt cùng phạm vi.
- [ ] Bảo toàn thời gian quan sát, thời gian nhận, căn cứ chấp nhận, phiên bản lịch/chính sách và người duyệt khi chỉnh nhãn do mạng chậm.
- [ ] Kiểm tra quyền tại xử lý giao dịch theo cơ sở/chủ thể/loại ngoại lệ; lý do hành chính và audit không sao chép dữ liệu sức khỏe không cần thiết.
- [ ] Đổi lịch hoặc xung đột phiên bản không xóa sự kiện đến; liên kết lịch trước/sau và trạng thái gửi/giao nhận thông báo được tái dựng.
- [ ] Các nhánh tiền độc lập có số thu, phân bổ, hoàn đã hoàn thành, chờ hoàn và bên trả/bên chịu được đối chiếu; không tự phí/phạt hoặc suy ra bảo hiểm trả.
- [ ] Hủy dịch vụ đã thu tiền và điều chỉnh kết quả chỉ đi theo quy trình có quyền, liên kết giao dịch/phiên bản gốc; không sửa dữ liệu để khớp giờ mới.
- [ ] Tất cả ngưỡng, mã và số tiền được ghi là giả lập; không có nhãn hành chính hay ngoại lệ nào tự yêu cầu trì hoãn hoặc từ chối chăm sóc thật.
- [ ] Mỗi bài thực hành và câu hỏi có đáp án khớp số trong thẻ ẩn; sơ đồ, bảng và nguồn tham khảo khớp quy tắc của bài.

## 13. Tóm tắt điểm chốt nghiệp vụ

Giữ chỗ hết hạn làm mất **quyền xác nhận một cam kết tạm**, còn đến sớm hoặc muộn là **thông tin hành chính của một sự kiện đến**. Hai việc có mốc thời gian, cơ sở chứng minh và hệ quả khác nhau.

Một đặc tả tốt không dừng ở “cho phép đến muộn bao nhiêu phút”, mà phải nói rõ đối tượng nào đổi trạng thái, ai được đổi, năng lực nào bị tác động, tiền thuộc bên nào và bằng chứng nào giải thích được kết quả. Trong lĩnh vực y tế, các quyết định hành chính ấy còn phải được tách khỏi phân loại và quyết định chăm sóc thực tế.

## Tài liệu tham khảo

Các tài liệu dưới đây phục vụ đối chiếu mô hình và cách bảo vệ dữ liệu, **không quy định** hạn giữ chỗ 5 phút, cửa sổ [09:45, 10:10], sức chứa một hay quyền thu phí trong bài. Các tên như `CONSUMED`, `ARR-MP-v3`, `arrival_basis_time` và `REG-006-A` thuộc mô hình giả lập nội bộ, không phải bộ trạng thái/trường FHIR bắt buộc; ánh xạ tích hợp phải được đặc tả riêng.

1. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html). Tra cứu phạm vi lịch hẹn, trạng thái và phần “Appointment Statuses and Encounters” để phân biệt đặt lịch, ghi nhận đến và việc bắt đầu dịch vụ.
2. [HL7 FHIR R4 — Slot](https://hl7.org/fhir/R4/slot.html). Tra cứu khung thời gian gắn Schedule, trạng thái khả dụng và thuộc tính overbooked khi đối chiếu mô hình năng lực; không thay thế quy tắc phân bổ nhất quán của hệ thống.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra cứu sự kiện kiểm toán, tác nhân, thời điểm ghi và kết quả; phân biệt nhật ký kiểm toán với dữ liệu vận hành và giới hạn quyền đọc/sửa nhật ký.
4. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html). Tra cứu lưu ý đồng bộ đồng hồ, xác thực, kiểm soát truy cập và audit; FHIR không tự cung cấp toàn bộ cơ chế bảo mật hay chính sách của cơ sở.
