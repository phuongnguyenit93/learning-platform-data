# Danh sách chờ và thứ tự mời khi có chỗ trống

> **Trọng tâm bài học:** Đặc tả cách một chỗ trống hợp lệ được phân bổ từ danh sách chờ đến đúng một lịch hẹn, kể cả khi lời mời hết hạn hoặc nhiều kênh cùng phản hồi. **Nguyên tắc cốt lõi:** Lọc điều kiện trước khi xếp thứ tự, dùng một quyền giữ chỗ có hạn cho mỗi đơn vị năng lực và lưu căn cứ của từng quyết định để giải thích được mà không lộ dữ liệu người khác.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt yêu cầu chờ, lời mời, giữ chỗ và lịch hẹn bằng trạng thái cùng hệ quả với năng lực phục vụ.
2. Xác định tập yêu cầu phù hợp và tính thứ tự mời theo mốc tiếp nhận, số tiếp nhận và phiên bản quy tắc giả lập.
3. Thiết kế vòng đời lời mời có hạn, xử lý từ chối, hết hạn và thu hồi mà không mất nhu cầu chờ ngoài ý muốn.
4. Viết tiêu chí nghiệm thu ngăn đặt vượt chỗ, nhận lời quá hạn và tạo lịch trùng khi ứng dụng, điện thoại hoặc quầy cùng thao tác.
5. Kiểm chứng ca đầu-cuối bằng đối chiếu năng lực, chuỗi mã liên kết, quyền truy cập và bằng chứng giải thích thứ tự.

## 1. Danh sách chờ giải quyết việc gì trong vận hành cơ sở y tế?

Một người bệnh có thể chưa tìm được khung giờ phù hợp hoặc đang giữ một lịch hẹn nhưng muốn chuyển sang giờ khác. Khi một lịch bị hủy, một nguồn lực được mở lại hoặc cơ sở bổ sung năng lực đã được phê duyệt, hệ thống cần xác định: chỗ nào thực sự có thể dùng, ai được mời trước, lời mời có hiệu lực đến lúc nào và khi nào một phản hồi trở thành lịch hẹn đã xác nhận.

**Danh sách chờ là tập các yêu cầu chờ được bố trí lịch theo điều kiện đã đăng ký.** Việc có tên trong danh sách không bảo đảm đã có chỗ. Một tin nhắn báo có chỗ cũng chưa phải xác nhận đặt lịch thành công.

Bài này thuộc phạm vi phân tích vận hành cơ sở y tế. Các tên, mã, ngày giờ và quy tắc bên dưới đều là dữ liệu giả lập. Quy tắc mời được coi là đã được cơ sở giả lập phê duyệt để phục vụ học tập; không phải quy tắc áp dụng chung cho cơ sở thật. Bài không xây dựng tiêu chí ưu tiên lâm sàng, không đánh giá triệu chứng và không hướng dẫn chẩn đoán hay điều trị.

Đích phân tích là một chuỗi có thể kiểm chứng:

> Chỗ trống hợp lệ → tập yêu cầu phù hợp → thứ tự có căn cứ → lời mời có hạn → phản hồi hợp lệ → xác nhận duy nhất → lịch sử giải thích được.

Nếu chỉ thiết kế màn hình danh sách và nút “Gửi mời”, BA sẽ bỏ sót các tình huống quan trọng: hai kênh cùng nhận một chỗ, bấm lại đường dẫn cũ, lịch nguồn chưa hủy xong, lời mời đã hết hạn nhưng tác vụ dọn dẹp chưa chạy hoặc người đã được mời không còn đáp ứng điều kiện hành chính của chỗ đó.

## 2. Phân biệt các đối tượng trước khi đặc tả

| Đối tượng | Ý nghĩa trong bài | Điều không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Liên kết định danh nội bộ đến đúng người | Tạo yêu cầu chờ không đồng nghĩa tạo thêm một người bệnh |
| Yêu cầu chờ | Mong muốn được bố trí lịch theo dịch vụ, cơ sở, khoảng giờ và lựa chọn liên hệ | Không phải lịch hẹn đã xác nhận, không chiếm chỗ vĩnh viễn |
| Khung giờ và đơn vị chỗ | Năng lực đã công bố cho tổ hợp nguồn lực cụ thể | Một giờ bắt đầu trùng nhau chưa chắc là cùng một chỗ |
| Lời mời | Đề nghị dành cho một yêu cầu chờ, gắn với một chỗ và hạn trả lời | Tin đã gửi không chứng minh người nhận đã đọc hoặc đồng ý |
| Giữ chỗ tạm | Quyền sử dụng tạm một đơn vị năng lực trong hạn lời mời | Không được đếm như chỗ còn trống hoặc lịch đã xác nhận |
| Lịch hẹn | Cam kết đặt một khung thời gian sau khi các điều kiện xác nhận đã đạt | Không tự tạo lượt khám hay xác nhận người bệnh đã đến |
| Lượt khám | Đối tượng theo dõi quá trình phục vụ thực tế theo quy trình tiếp nhận | Không sinh chỉ vì một người vào danh sách chờ |
| Chỉ định và kết quả | Các đối tượng nghiệp vụ có quan hệ riêng với quá trình phục vụ | Không sao chép sang lời mời và không chỉnh sửa khi đổi thứ tự chờ |

Ví dụ: `WAIT-103` tham chiếu hồ sơ giả lập `PAT-103`; `OFFER-202` dành cho chỗ `CAP-01/U1`; chấp nhận thành công tạo lịch `APT-703`. Ba mã yêu cầu, lời mời và lịch hẹn phục vụ ba mục đích khác nhau. Nếu gộp chúng thành một dòng có trạng thái “đã gửi”, không thể biết năng lực đang được giữ hay đã được đặt.

HL7 FHIR R4 có trạng thái lịch hẹn `waitlist` và mô tả tình huống giữ lịch hiện có trong lúc chờ một khung thuận tiện hơn. Đây là điểm tham chiếu để phân biệt yêu cầu chờ với lịch đã xác nhận; thời hạn mời và cách xếp thứ tự trong bài là thiết kế giả lập riêng, không phải quy định do FHIR đặt ra. [Tham chiếu Appointment R4](https://hl7.org/fhir/R4/appointment.html).

## 3. Quy tắc mời giả lập đã được phê duyệt

Trong tình huống học tập, cơ sở `CS-MAU-01` phê duyệt bộ quy tắc `WQ-SIM-01`, phiên bản `1`. Các số dưới đây nhằm làm rõ cách kiểm thử, không phải thời hạn khuyến nghị cho cơ sở thật.

| Mã | Quy tắc áp dụng cho tình huống |
|---|---|
| R01 | Chỉ xét chỗ của dịch vụ hành chính đã được cấu hình, đúng cơ sở, nguồn lực và khoảng giờ người đăng ký chấp nhận |
| R02 | Trong cùng tập phù hợp, mời theo thời điểm hệ thống tiếp nhận yêu cầu hợp lệ từ sớm đến muộn; bằng thời điểm thì dùng số thứ tự tiếp nhận tăng dần do hệ thống cấp |
| R03 | Kênh ứng dụng, quầy hay điện thoại không làm tăng hạng; loại bên thanh toán và khả năng trả tiền không được dùng để thay đổi thứ tự |
| R04 | Một đơn vị chỗ chỉ có một lời mời đang hiệu lực và một giữ chỗ tạm tương ứng; không phát lời mời đồng thời cho nhiều người để lấy người bấm nhanh nhất |
| R05 | Một người có thể được gửi cùng một lời mời qua hai kênh đã chọn; hai thông báo cùng tham chiếu một `offer_id`, cùng hạn và cùng quyền giữ chỗ |
| R06 | Hạn nhận lời là 15 phút tính từ lúc tạo giữ chỗ thành công trên hệ thống; thời điểm hết hạn được hiển thị rõ theo múi giờ cơ sở |
| R07 | Phản hồi chỉ được chấp nhận khi thời gian máy chủ xét giao dịch nhỏ hơn `expires_at`; đúng hoặc sau mốc đó là hết hạn |
| R08 | Từ chối chỗ này hoặc hết hạn không tự rút khỏi toàn bộ danh sách; yêu cầu vẫn giữ mốc tiếp nhận gốc nhưng không được mời lại cho cùng đợt giải phóng chỗ |
| R09 | Người đăng ký có quyền tạm dừng hoặc rút yêu cầu; yêu cầu tạm dừng không được mời cho đến khi được kích hoạt lại theo quy tắc đã công bố |
| R10 | Đổi lịch chỉ hoàn tất khi có liên kết thay thế và không để tồn tại hai cam kết chồng lấn ngoài ý muốn; thất bại giữ nguyên lịch cũ |
| R11 | Không có chức năng tùy ý kéo một người lên đầu hàng; sửa dữ liệu sai phải có người có thẩm quyền, lý do và lịch sử trước/sau |
| R12 | Đợt mời tự động dừng khi đã có lịch xác nhận, năng lực bị khóa, đã thử hết người phù hợp hoặc không còn đủ khoảng vận hành trước giờ hẹn theo cấu hình cơ sở |

Trong ca chính, chỗ cần mời diễn ra vào ngày hôm sau nên đủ khoảng vận hành. Nếu phát hiện chỗ quá sát giờ hẹn theo ngưỡng cơ sở đã cấu hình, hệ thống chuyển hàng đợi xử lý của điều phối viên, không tự rút thời hạn trả lời cho một người mà không thông báo.

“Đến trước” phải có nghĩa xác định: thời điểm hệ thống chấp nhận một yêu cầu đủ trường bắt buộc, không phải lúc mở ứng dụng, lúc nhân viên ghi giấy hay lúc nhà cung cấp thông báo nhận tin. Khi nhập bù yêu cầu đã được ghi nhận trước đó, việc công nhận mốc gốc cần chứng cứ và phê duyệt; không cho người nhập tự điền ngày quá khứ để thay đổi thứ tự.

Các điều kiện phù hợp trong bài đều là điều kiện vận hành đã được cấu hình. Nếu thực tế có quy trình chuyên môn riêng, BA phải xác định ranh giới và chủ thể có thẩm quyền; không tự suy luận mức ưu tiên từ bệnh án để đưa vào bộ xếp hàng này.

## 4. Xác định chỗ trống có thể đưa vào đợt mời

### 4.1. Hủy lịch không đồng nghĩa có ngay chỗ để mời

Một yêu cầu hủy đang chờ xử lý chưa đủ để phát lời mời. Trước khi mở một đợt, cần có bằng chứng:

1. Lịch nguồn đã được hủy hoặc năng lực bổ sung đã được duyệt.
2. Tổ hợp nguồn lực vẫn phục vụ được khung giờ đó: cơ sở, phòng, người phục vụ hoặc thiết bị theo danh mục vận hành.
3. Chỗ không đang bị khóa để bảo trì, tạm ngừng phục vụ hoặc giữ cho một mục đích khác đã công bố.
4. Không còn giữ chỗ còn hiệu lực hay lịch xác nhận khác sử dụng cùng đơn vị năng lực.
5. Sự kiện giải phóng chỗ chưa được xử lý thành một đợt khác.

Nếu thông điệp “hủy lịch thành công” được gửi hai lần, kết quả vẫn chỉ là một đợt `release_id` cho lần giải phóng đó. Nếu chỗ đã đặt lại rồi bị hủy lần nữa, đây là sự kiện giải phóng mới, có mã riêng và lịch sử nối tiếp, không tái dùng lời mời cũ.

### 4.2. Đếm năng lực đúng đơn vị

Trong ca giả lập, `CAP-01` là một chỗ tại cơ sở `CS-MAU-01`, dịch vụ giả lập `DV-HANHCHINH-A`, từ 14:00 đến 14:20 ngày 15/03/2027, múi giờ `Asia/Ho_Chi_Minh`. Đơn vị chỗ là `U1`; không cho phép đặt vượt năng lực.

Tại một ảnh chụp trạng thái nhất quán của khung còn mở phục vụ:

```text
C = B + H + F

C: số đơn vị năng lực được phép sử dụng
B: số đơn vị đã được đặt thành công
H: số đơn vị đang giữ tạm còn hiệu lực
F: số đơn vị còn có thể phân bổ

Ca CAP-01/U1: C = 1
Sau khi mời: 1 = 0 + 1 + 0
Sau khi nhận lời thành công: 1 = 1 + 0 + 0
```

Công thức này áp dụng cho năng lực đang được cho phép sử dụng, không cộng cả chỗ bị khóa vào `F`. Việc giảm năng lực khi đang có giữ chỗ hoặc lịch đã xác nhận phải được xử lý như một xung đột vận hành, không chỉ sửa con số `C` rồi coi các cam kết cũ đã biến mất.

Nếu một khung có nhiều chỗ, phải đếm từng đơn vị hoặc có cơ chế tương đương để không vượt tổng năng lực. FHIR R4 mô tả `Slot` như khoảng thời gian có thể đặt và cho phép mô hình có nhiều lịch trong một slot theo số chỗ được hệ thống cho phép. Vì vậy, “cùng slot” không luôn có nghĩa chỉ được một lịch; trong bài này giới hạn một lịch đến từ cấu hình giả lập. [Tham chiếu Slot R4](https://hl7.org/fhir/R4/slot.html).

## 5. Dữ liệu đủ dùng, không lấy thêm dữ liệu chuyên môn

### 5.1. Yêu cầu chờ

| Nhóm dữ liệu | Trường minh họa | Mục đích |
|---|---|---|
| Định danh | `wait_id`, `patient_ref` | Nhận diện yêu cầu, liên kết đúng hồ sơ hiện có |
| Phạm vi chờ | `service_code`, `facility_id`, khoảng thời gian mong muốn | Xác định tập phù hợp với chỗ được mở |
| Điều kiện liên hệ | Kênh đã chọn, tham chiếu địa chỉ đã xác thực, lựa chọn liên hệ qua người đại diện nếu có | Gửi đúng nơi, chỉ trong phạm vi được cho phép |
| Căn cứ thứ tự | `accepted_at`, `intake_sequence` | Giải thích thứ tự mời nhất quán giữa các kênh |
| Trạng thái | `WAITING`, `PAUSED`, `FULFILLED`, `WITHDRAWN` | Xác định có được xét trong đợt hay không |
| Liên kết lịch hiện có | `current_appointment_ref`, nếu đang xin đổi giờ | Tránh hủy nhầm hoặc tạo trùng cam kết |
| Kiểm soát thay đổi | Phiên bản bản ghi, thời điểm cập nhật, người thực hiện | Phát hiện dữ liệu thay đổi giữa lúc chọn và lúc nhận lời |

Không yêu cầu bản sao bệnh án, kết quả, chẩn đoán hoặc thông tin thẻ thanh toán để vào danh sách này. Khi dịch vụ có yêu cầu hồ sơ hành chính đã được phê duyệt, chỉ ghi trạng thái đáp ứng và tham chiếu được phân quyền, không sao chép toàn bộ tài liệu vào hàng đợi.

Một người gửi cùng một nhu cầu qua ứng dụng rồi qua quầy cần được kiểm tra trùng theo hồ sơ, dịch vụ, cơ sở và khoảng thời gian liên quan. Nhân viên xác nhận có đúng là một nhu cầu hay không. Nếu là bản gửi lặp, liên kết về yêu cầu đã có; không tạo thêm lượt đứng hàng. Không tự gộp hồ sơ người bệnh chỉ vì cùng số điện thoại hoặc tên giống nhau.

### 5.2. Lời mời và đợt mời

Một lời mời tối thiểu cần `offer_id`, `release_id`, `capacity_unit_id`, `wait_id`, `created_at`, `expires_at`, `status`, phiên bản quy tắc và liên kết lịch kết quả nếu thành công. Dữ liệu gửi qua từng kênh có mã thông báo riêng nhưng không có quyền đặt chỗ độc lập.

Tách các trạng thái thông báo như “đang gửi”, “nhà cung cấp đã nhận”, “báo phát thất bại” khỏi trạng thái lời mời. Thông báo gửi thành công không được tự đổi lời mời sang “đã chấp nhận”. Báo phát đến muộn cũng không khởi động lại thời hạn 15 phút.

Thông báo bên ngoài chỉ nên nêu nội dung tối thiểu, chẳng hạn: “Có đề nghị đổi lịch. Vui lòng mở kênh đã xác thực để xem thời gian và hạn phản hồi.” Không đưa bệnh sử, kết quả hoặc danh sách những người đang chờ vào SMS. Xem chi tiết và nhận lời phải gắn với xác thực người nhận hoặc người đại diện hợp lệ; đường dẫn bị chuyển tiếp không tự trao quyền nhận chỗ.

## 6. Chọn người được mời và giải thích thứ tự

### 6.1. Lọc trước, xếp thứ tự sau

Tại thời điểm lựa chọn, hệ thống tạo tập ứng viên từ những yêu cầu:

- Đang `WAITING`, chưa rút, chưa tạm dừng và chưa được đáp ứng bởi lịch phù hợp.
- Có dịch vụ, cơ sở, thời gian và lựa chọn nguồn lực khớp với chỗ.
- Có kênh liên hệ khả dụng theo lựa chọn đã đăng ký.
- Không có lịch đã xác nhận chồng lấn theo quy tắc vận hành đang áp dụng.
- Chưa có lời mời đang hiệu lực khác cho cùng nhu cầu và chưa được thử trong cùng đợt giải phóng chỗ.

Sau đó sắp xếp bằng cặp `(accepted_at, intake_sequence)` và chọn yêu cầu đầu tiên. Ghi nhận vì sao các yêu cầu sớm hơn không nằm trong tập phù hợp. Không xóa mốc đứng chờ chỉ vì một khung không đúng sở thích.

Số “thứ tự 3” trên màn hình không nên được mô tả như một vị trí cố định toàn cơ sở. Một người có thể đứng thứ ba trong nhóm nhận lịch buổi chiều nhưng là người phù hợp đầu tiên cho một chỗ ở cơ sở khác mà họ đã chấp nhận. Giao diện nên nói rõ phạm vi, thời điểm tính và khả năng thay đổi; không cho người bệnh nhìn dữ liệu định danh của những người đứng trước.

### 6.2. Bộ dữ liệu lựa chọn giả lập

Tại 09:00 ngày 14/03/2027, đợt `REL-01` mở chỗ `CAP-01/U1` vào chiều hôm sau. Tất cả thời gian trong ca dùng UTC+07:00.

| Yêu cầu | Mốc tiếp nhận hợp lệ | Số tiếp nhận | Lựa chọn đã đăng ký | Trạng thái trước đợt |
|---|---|---:|---|---|
| `WAIT-101` | 13/03/2027 08:50:00 | 101 | Chỉ khung 08:00–11:00 tại `CS-MAU-01` | `WAITING` |
| `WAIT-102` | 13/03/2027 09:00:00 | 102 | Khung 13:00–16:00 tại `CS-MAU-01` | `WAITING` |
| `WAIT-103` | 13/03/2027 09:00:00 | 103 | Khung 13:00–16:00 tại `CS-MAU-01` | `WAITING` |
| `WAIT-104` | 13/03/2027 09:05:00 | 104 | Khung 13:00–16:00 tại `CS-MAU-01` | `PAUSED` |

Cả bốn yêu cầu cùng dịch vụ giả lập; `WAIT-102` và `WAIT-103` không có lịch chồng lấn và đều có kênh liên hệ hợp lệ. Người của `WAIT-103` là `PAT-103`.

Kết quả lựa chọn ban đầu là `WAIT-102`: `WAIT-101` không khớp khoảng giờ, `WAIT-104` đang tạm dừng; `WAIT-102` và `WAIT-103` bằng thời gian nên số tiếp nhận 102 đứng trước 103. Đây là kết quả từ quy tắc đã công bố, không phải đánh giá nhu cầu sức khỏe hoặc quyền lợi bảo hiểm.

## 7. Vòng đời lời mời, thời hạn và hai kênh

### 7.1. Trạng thái riêng cho lời mời

| Trạng thái lời mời | Ý nghĩa | Hệ quả với chỗ |
|---|---|---|
| `ACTIVE` | Giữ chỗ đã tạo và còn hạn | Đơn vị chỗ được giữ tạm, chưa cấp cho người khác |
| `ACCEPTED` | Giao dịch nhận lời và đặt lịch đã hoàn tất | Giữ tạm chuyển thành lịch xác nhận |
| `DECLINED` | Người nhận từ chối lời mời này | Giải phóng giữ tạm, xét người tiếp theo |
| `EXPIRED` | Đã đạt hoặc vượt `expires_at` khi hệ thống xét | Không còn quyền nhận chỗ; xét tiếp sau khi cập nhật giữ tạm nhất quán |
| `REVOKED` | Cơ sở thu hồi vì chỗ không còn hợp lệ hoặc yêu cầu đã rút | Dừng sử dụng lời mời, ghi nguyên nhân và thông báo phù hợp |

Hết hạn là điều kiện theo thời gian máy chủ, không phụ thuộc việc tiến trình chạy định kỳ đã đổi nhãn trên màn hình hay chưa. Một bản ghi còn hiển thị `ACTIVE` nhưng có `now >= expires_at` không được nhận lời. Ngược lại, máy người dùng đặt sai giờ không làm mất hạn sớm hơn trên hệ thống.

### 7.2. Sơ đồ vận hành

```mermaid
flowchart TD
    A[Nhận sự kiện chỗ trống] --> B{Chỗ và nguồn lực còn hợp lệ?}
    B -- Không --> X[Ghi lý do và dừng đợt]
    B -- Có --> C[Lọc yêu cầu phù hợp và xếp theo quy tắc]
    C --> D{Còn người chưa thử trong đợt?}
    D -- Không --> Y[Chuyển điều phối viên và dừng tự động]
    D -- Có --> E[Tạo một lời mời và giữ một đơn vị chỗ]
    E --> F[Gửi cùng lời mời qua các kênh đã chọn]
    F --> G{Phản hồi hoặc hết hạn}
    G -- Từ chối hoặc hết hạn --> H[Đóng lời mời và trả giữ chỗ nhất quán]
    H --> B
    G -- Nhận lời --> I{Còn hạn và còn đúng quyền giữ chỗ?}
    I -- Không --> J[Từ chối xác nhận và trả trạng thái hiện tại]
    I -- Có --> K[Kiểm tra trùng lịch và điều kiện hiện hành]
    K --> L{Đủ điều kiện?}
    L -- Không --> M[Ghi kết quả xung đột và xử lý theo chính sách]
    L -- Có --> N[Đặt lịch và chuyển giữ tạm thành đã đặt]
    N --> O[Đóng nhu cầu chờ và gửi xác nhận]
```

Nếu phát sinh xung đột tại bước nhận lời, hệ thống không báo đặt lịch thành công. Lời mời được đóng hoặc chuyển xử lý theo nguyên nhân và quy tắc đã duyệt; trước khi xét tiếp phải xác định chỗ còn hợp lệ và không còn giữ tạm cũ. Nếu cơ sở chỉ thu hồi nguồn lực, không được gọi đó là “người bệnh từ chối”.

### 7.3. Hai thông báo không tạo hai quyền đặt chỗ

`OFFER-202` có thể xuất hiện trên ứng dụng và được điều phối viên mở từ màn hình điện thoại. Hai kênh phải lấy cùng trạng thái trung tâm. Khi một kênh xác nhận thành công, kênh còn lại đọc kết quả đã có, không tạo lịch thứ hai, không gia hạn và không đặt thêm chỗ.

Tách rõ hai trường hợp:

1. **Cùng người, cùng lời mời, hai kênh nhận lời.** Kết quả chỉ có một lịch; yêu cầu lặp trả về cùng mã lịch nếu đúng người và đúng lời mời.
2. **Hai người khác nhau, hai kênh cùng xin một chỗ.** Chỉ người đang giữ lời mời hợp lệ cho chỗ đó được tiếp tục. Người dùng quầy không được vượt qua giữ chỗ của người trên ứng dụng; nhân viên cũng không thể dùng nút đặt trực tiếp để bỏ qua ràng buộc này.

Nếu cơ sở muốn một mô hình mời nhiều người tranh cùng chỗ, đó là chính sách khác cần phê duyệt và công bố riêng. Không trộn nó vào mô hình mời tuần tự đang dùng trong bài.

## 8. Nhận lời là một cam kết cần thực hiện nhất quán

BA không cần chọn công nghệ khóa dữ liệu, nhưng phải đặc tả kết quả bắt buộc của giao dịch nhận lời. “Đọc còn chỗ rồi ghi lịch” bằng hai thao tác tách rời không đủ chống đặt trùng.

Một đặc tả mức nghiệp vụ có thể là:

```text
Khi nhận yêu cầu chấp nhận offer_id:
  1. Xác thực người bệnh hoặc người đại diện, đối chiếu đúng chủ lời mời.
  2. Nếu cùng lời mời đã ACCEPTED bởi chủ hợp lệ: trả lịch đã có.
  3. Kiểm tra thời gian máy chủ, trạng thái lời mời và phiên bản chỗ.
  4. Kiểm tra giữ chỗ còn thuộc lời mời này, nguồn lực còn mở phục vụ.
  5. Kiểm tra yêu cầu chưa rút, nhu cầu chưa được đáp ứng, không trùng lịch.
  6. Trong cùng cam kết nhất quán:
       tạo hoặc xác nhận lịch đích;
       chuyển giữ tạm sang đã đặt;
       đổi lời mời thành ACCEPTED;
       đổi yêu cầu chờ thành FULFILLED;
       lưu sự kiện và liên kết phục vụ truy vết.
  7. Chỉ trả xác nhận thành công sau khi cam kết hoàn tất.
  8. Gửi thông báo xác nhận; gửi thất bại không được tạo lại lịch.
```

Kiểm tra không trùng lịch cũng phải được bảo vệ tại thời điểm cam kết trên toàn bộ các kênh đặt lịch của cùng người, không chỉ chống trùng trong riêng một lời mời. Nếu chấp nhận và hết hạn diễn ra đồng thời, chỉ một chuyển trạng thái cuối được ghi nhận; giao dịch hết hạn phải kiểm tra lại rằng lời mời chưa được nhận trước khi giải phóng chỗ.

Khi đường truyền trả kết quả bị ngắt, ứng dụng tra cứu lại `offer_id` và mã yêu cầu thao tác. Không suy ra “chưa đặt” từ việc người dùng chưa thấy màn hình thành công. Yêu cầu lặp phải cho kết quả xác định: cùng giao dịch thành công trả cùng lịch, lời mời đã hết hạn trả hết hạn, người không có quyền không nhận được chi tiết riêng tư.

Nếu không thể cập nhật đồng thời các hệ thống lịch và hàng đợi, cần trạng thái “đang xử lý” không cho phân bổ lại, cơ chế đối soát và xử lý bù đã được duyệt. Không gửi xác nhận chắc chắn trong khi chưa biết lịch đích đã được tạo hay chưa.

## 9. Sản phẩm mẫu: hết hạn, mời tiếp và phản hồi cạnh tranh

Tiếp tục bộ dữ liệu ở mục 6, `REL-01` có một chỗ duy nhất. Nhật ký dưới đây là diễn tiến của cùng một ca, không phải nhiều chỗ độc lập.

### 9.1. Diễn tiến đầu-cuối của REL-01

| Thời điểm 14/03/2027 | Sự kiện giả lập | Kết quả nghiệp vụ |
|---|---|---|
| 09:00:00 | Đợt `REL-01` được mở sau khi lịch nguồn đã hủy thành công | `C=1`, `B=0`, `H=0`, `F=1` |
| 09:00:05 | Tạo `OFFER-201` cho `WAIT-102`, hết hạn 09:15:05 | `B=0`, `H=1`, `F=0`; chưa có lịch hẹn mới |
| 09:02:00 | Nhà cung cấp báo phát một thông báo thành công | Không đổi thời hạn và không coi là nhận lời |
| 09:15:05 | Không có nhận lời hợp lệ trước hạn; tác vụ hết hạn đóng `OFFER-201` | `B=0`, `H=0`, `F=1`; `WAIT-102` vẫn chờ nhưng không được mời lại trong `REL-01` |
| 09:15:06 | Chỗ và điều kiện còn hợp lệ; tạo `OFFER-202` cho `WAIT-103`, hết hạn 09:30:06 | `B=0`, `H=1`, `F=0`; ứng dụng và kênh điện thoại cùng tham chiếu `OFFER-202` |
| 09:16:00 | Người của `WAIT-102` mở đường dẫn cũ và bấm nhận | Từ chối do `OFFER-201` đã hết hạn; không lấy chỗ của `WAIT-103` |
| 09:17:00 | Một người khác yêu cầu đặt cùng `CAP-01/U1` tại quầy | Quầy thấy đang giữ cho lời mời khác; không tạo lịch vượt chỗ |
| 09:18:00 | `PAT-103` nhận lời trên ứng dụng; gần đồng thời điều phối viên ghi nhận cùng yêu cầu qua điện thoại sau xác thực | Một cam kết thắng và tạo `APT-703`; thao tác còn lại trả cùng `APT-703`, không tạo lịch mới |
| 09:18:01 | Hệ thống gửi xác nhận về lịch đã đặt | `B=1`, `H=0`, `F=0`; `WAIT-103=FULFILLED`, `OFFER-202=ACCEPTED` |

Điều cần giải thích được khi kiểm tra ca:

- `WAIT-101` không bị đánh tụt hạng; yêu cầu đơn giản là không phù hợp với chỗ buổi chiều.
- `WAIT-102` được mời trước vì quy tắc thứ tự, sau đó mất quyền nhận chỗ riêng của `REL-01` khi hết hạn. Nhu cầu chờ của họ chưa bị xóa.
- Hai kênh của `PAT-103` không làm tăng số người được phục vụ trong khung.
- Chỉ một lịch mới `APT-703` được tạo. Không tự tạo lượt khám, chỉ định, kết quả hoặc khoản thu từ việc nhận lời.
- Có thể lần ngược từ `APT-703` đến `OFFER-202`, `WAIT-103`, `REL-01`, chỗ nguồn và phiên bản quy tắc `WQ-SIM-01/1`.

Không lấy tỷ lệ “có người bấm nhận” làm kết quả thành công. Trong ca này có nhiều thao tác nhận lời nhưng chỉ có một cam kết đặt lịch hợp lệ.

### 9.2. Bộ kết quả bàn giao sau khi đóng đợt

Bộ đặc tả mẫu gồm các quy tắc R01–R12 ở mục 3, dữ liệu đầu vào ở mục 6, nhật ký trên và ảnh chụp kết quả sau đây. Đây là mô hình nghiệp vụ riêng, không phải một tài nguyên FHIR được sao chép nguyên dạng.

| Đối tượng hoặc đối chiếu | Kết quả phải quan sát được |
|---|---|
| Đợt `REL-01` | Đã kết thúc do lấp được chỗ, gắn quy tắc `WQ-SIM-01/1`; không phát lời mời thứ ba |
| `CAP-01/U1` | Ngày 15/03/2027, 14:00–14:20, UTC+07:00; `C=1`, `B=1`, `H=0`, `F=0` |
| `OFFER-201` | `EXPIRED`, chủ là `WAIT-102`, hạn 14/03/2027 09:15:05; phản hồi muộn không tạo lịch |
| `WAIT-102` | Vẫn `WAITING`, giữ mốc 13/03/2027 09:00:00 và số tiếp nhận 102; đã thử trong đợt `REL-01` |
| `OFFER-202` | `ACCEPTED`, chủ là `WAIT-103`; giữ liên kết `REL-01`, `CAP-01/U1` và `APT-703` |
| `WAIT-103` và `APT-703` | `WAIT-103=FULFILLED`; đúng một lịch `APT-703` đã xác nhận cho `PAT-103`, cùng khung của `CAP-01/U1` |
| Yêu cầu không được chọn | `WAIT-101` vẫn `WAITING` vì chỉ nhận buổi sáng; `WAIT-104` vẫn `PAUSED`; không sửa mốc tiếp nhận của họ |
| Tác động liên quan | Không tạo lượt khám, chỉ định, kết quả hoặc giao dịch thu/hoàn tiền từ việc nhận lời; nhật ký không chứa dữ liệu chuyên môn |

Chuỗi đối soát tối thiểu là `APT-703 → OFFER-202 → WAIT-103/PAT-103`, đồng thời `OFFER-202 → REL-01 → CAP-01/U1 → sự kiện giải phóng chỗ nguồn`. Mọi quyết định chọn, loại hoặc từ chối đều phải truy lại được phiên bản quy tắc và thời gian xét, không chỉ có trạng thái cuối.

### 9.3. Vì sao chọn thiết kế này?

1. **Lọc trước rồi mới xếp:** Giữ nguyên mốc sớm của `WAIT-101` nhưng loại khỏi tập buổi chiều giúp giải thích đúng việc không được mời. Sửa mốc để đẩy họ xuống sẽ làm sai quyền chờ cho một chỗ buổi sáng về sau.
2. **Một lời mời, nhiều thông báo:** Ứng dụng và điện thoại cùng dùng `OFFER-202`, nên thử lại thông báo không tạo thêm giữ chỗ. Nếu tạo hai lời mời độc lập, việc thu hồi một kênh có thể để kênh kia tiếp tục dùng quyền đã hết.
3. **Hạn dựa vào giao dịch máy chủ:** Dùng điều kiện `server_time < expires_at` loại bỏ tranh luận do đồng hồ thiết bị và độ trễ tác vụ hết hạn. Tác vụ chậm không làm `OFFER-201` sống lại.
4. **Cam kết nhất quán và trả lại kết quả đã có:** Cùng một lời mời chỉ chuyển sang đã nhận một lần, sau đó yêu cầu hợp lệ lặp trả `APT-703`. Cách này vừa chống vượt năng lực vừa xử lý được người không thấy màn hình thành công do mất mạng.
5. **Minh bạch theo quyền:** Người của `WAIT-102` được biết hạn và lý do phản hồi bị từ chối, không được xem hồ sơ hoặc thông tin liên hệ của `PAT-103`. Khả năng giải thích không đòi hỏi công khai danh sách định danh.

### 9.4. Tiêu chí nghiệm thu Given–When–Then

Các dòng AC01, AC03–AC05 kiểm chứng ca chính. AC02 kiểm tra thêm biên phản hồi đúng hạn; AC06–AC07 là các nhánh thử độc lập tại điểm rẽ được nêu. Không cộng sự kiện thử biên hoặc nhánh độc lập vào nhật ký ca chính.

| Mã | Given — điều kiện | When — sự kiện | Then — kết quả và bằng chứng |
|---|---|---|---|
| AC01 | `REL-01` hợp lệ và bốn yêu cầu ở mục 6 chưa đổi | Bộ chọn chạy lần đầu | Chỉ mời `WAIT-102`; ghi lý do lệch giờ của `WAIT-101`, tạm dừng của `WAIT-104` và số 102 thắng 103 khi đồng thời gian |
| AC02 | `OFFER-201` chưa từng nhận, hạn 09:15:05 | Máy chủ xét nhận lời đúng 09:15:05 | Trả hết hạn, không tạo lịch; chỉ mời tiếp sau khi đóng giữ chỗ cũ nhất quán |
| AC03 | `OFFER-202` đang giữ chỗ cho `WAIT-103` | Đường dẫn `OFFER-201` được nhận lúc 09:16:00 | Từ chối lời mời cũ; không đổi chủ giữ chỗ hoặc mốc tiếp nhận của `WAIT-102` |
| AC04 | `CAP-01/U1` đang giữ cho `OFFER-202` | Người khác xin đặt tại quầy lúc 09:17:00 | Không tạo lịch; trả kết quả chỗ đang được giữ mà không lộ chủ lời mời |
| AC05 | `PAT-103` và điều phối viên được ủy quyền cùng phản hồi `OFFER-202` còn hạn | Hai giao dịch cạnh tranh lúc 09:18:00 | Đúng một lịch `APT-703`; phản hồi hợp lệ còn lại trả cùng mã; `1=1+0+0` sau cam kết |
| AC06 | Nhánh độc lập: nhận `OFFER-202` đã cam kết nhưng gửi xác nhận thất bại | Hệ thống thử gửi lại và người dùng hỏi lại kết quả | Vẫn chỉ có một lịch; trả lịch đã có cho đúng chủ, ghi lỗi thông báo riêng, không thu/hoàn tiền |
| AC07 | Nhánh độc lập: `OFFER-202` chưa nhận, nguồn lực vừa bị khóa theo quyết định hợp lệ | Có yêu cầu nhận lời tiếp theo | Không đặt lịch, thu hồi lời mời theo quy trình và dừng đợt; giữ lý do nguồn lực, không gán người bệnh từ chối |

## 10. Người đang có lịch khác, tiền đã thu và các ranh giới liên quan

### 10.1. Đổi sang lịch thuận tiện hơn

Nếu người bệnh giữ lịch `APT-OLD` và chờ một giờ khác, yêu cầu chờ phải liên kết rõ lịch nguồn. Trước khi xác nhận cần nói rõ đang đổi lịch nào, lịch đích nào và hệ quả của việc đổi.

Không hủy lịch nguồn ngay khi phát lời mời. Người bệnh có thể không phản hồi hoặc từ chối. Khi nhận lời hợp lệ, kiểm tra lại lịch nguồn có còn là lịch đang được xin đổi không; nếu nó đã được đổi qua kênh khác, không tiếp tục theo dữ liệu cũ.

Trong thiết kế một hệ thống, việc đặt lịch đích và hủy lịch nguồn phải được cam kết nhất quán, có lý do “đổi lịch” và liên kết hai chiều. Nếu phải qua nhiều hệ thống, giữ bảo vệ lịch nguồn cho đến khi biết chắc có thể hoàn tất thay thế; trạng thái trung gian không được hiển thị như hai lịch cùng đã xác nhận. Thất bại thì trả kết quả chưa đổi và bảo toàn quyền ở lịch nguồn, thay vì để người bệnh mất cả hai chỗ.

### 10.2. Không tự thay đổi trách nhiệm viện phí

Có tên trong danh sách chờ hay nhận một lời mời không mặc nhiên phát sinh thu tiền. Loại bên chi trả không thay đổi thứ tự trong quy tắc giả lập. Nếu lịch nguồn gắn khoản đã thu, đổi lịch phải tham chiếu giao dịch đó để bộ phận viện phí kiểm tra có được chuyển, giữ nguyên hay xử lý hoàn theo chính sách đã được phê duyệt.

Tách rõ khoản người bệnh chịu, bên bảo hiểm hoặc bên bảo lãnh chịu và số đã thu của từng bên trong quy trình tài chính liên quan. Hệ thống hàng đợi không tự xác nhận quyền lợi bảo hiểm chỉ vì một chỗ đã đặt thành công, không tự trừ tiền và không hoàn hai lần khi có hai thông báo hủy trùng.

Nếu hủy một dịch vụ đã thu tiền dẫn tới có chỗ trống, việc hoàn tiền là quy trình có tham chiếu riêng. Chỉ đưa năng lực trở lại hàng đợi khi điều kiện giải phóng chỗ đã đạt; trạng thái hoàn tiền và trạng thái chỗ cần được theo dõi tách biệt, không dùng thay cho nhau.

### 10.3. Hồ sơ trùng và kết quả điều chỉnh

Nếu nghi hai yêu cầu thuộc hai hồ sơ trùng, tạm chuyển sang xử lý xác minh theo quyền hạn. Không tự gộp hồ sơ để làm sạch danh sách. Sau quyết định gộp được phê duyệt, giữ liên kết mã cũ và căn cứ xác định yêu cầu chờ còn hiệu lực; không xóa lịch sử đã mời.

Đổi lịch hoặc thay đổi yêu cầu chờ cũng không được sửa nội dung kết quả đã trả. Nếu nghiệp vụ khác có điều chỉnh kết quả, phiên bản cũ và mới vẫn thuộc luồng quản lý kết quả có lưu vết riêng. Hàng đợi chỉ dùng liên kết được phép và dữ kiện vận hành cần thiết, không sao chép kết quả vào thông báo mời.

## 11. Ngoại lệ cần có kết quả nghiệp vụ rõ ràng

| Tình huống | Cách xử lý trong mô hình giả lập | Dấu vết cần giữ |
|---|---|---|
| Không gửi được một trong hai kênh | Thử lại kênh lỗi trong hạn, không tạo lời mời mới và không gia hạn âm thầm | Mã thông báo, lỗi, số lần thử, thời điểm |
| Tất cả kênh báo lỗi | Chuyển điều phối viên; nếu thu hồi sớm phải theo chính sách xử lý lỗi đã duyệt, không gán “người bệnh từ chối” | Kết quả phát tin, quyết định xử lý, người quyết định |
| Người bệnh chọn “Không nhận chỗ này” | Đóng lời mời hiện tại, trả giữ chỗ, giữ yêu cầu trong danh sách và loại khỏi đợt hiện tại | Phản hồi có xác thực, lý do tự chọn nếu có |
| Người bệnh chọn “Rút yêu cầu” | Đóng yêu cầu và thu hồi lời mời đang mở, ngăn kênh khác nhận tiếp | Phạm vi rút, người thao tác, trạng thái trước/sau |
| Nguồn lực đột ngột bị khóa | Thu hồi lời mời còn mở; dừng đợt, không mời người tiếp theo cho chỗ không dùng được | Phiên bản năng lực, lý do khóa, lời mời bị ảnh hưởng |
| Nhận lời đúng mốc hết hạn | Trả hết hạn theo thời gian xét giao dịch trên máy chủ | Thời gian xét, hạn và kết quả; không dựa vào giờ bấm trên thiết bị |
| Hệ thống hết hạn chạy chậm | Vẫn chặn nhận lời quá hạn; đóng và giải phóng giữ chỗ nhất quán trước khi mời tiếp | Sự kiện quá hạn và thời điểm thực tế xử lý |
| Năng lực đã thay đổi nhưng màn hình quầy còn cũ | Từ chối cam kết theo phiên bản cũ và tải lại trạng thái | Phiên bản kỳ vọng, phiên bản hiện tại, kết quả |
| Hết người phù hợp mà chỗ vẫn trống | Dừng tự động, chuyển điều phối viên; không nhắn lặp vô hạn cho cùng người | Danh sách mã ứng viên đã thử và kết quả theo đợt |
| Đã đặt được lịch qua kênh khác trong lúc đang chờ | Kiểm tra lại nhu cầu và trùng lịch tại lúc nhận; không tạo thêm cam kết ngoài ý muốn | Lịch hiện hành, lý do từ chối hoặc đóng yêu cầu |

Lỗi liên hệ cần được đo riêng vì thời gian mời tính từ lúc tạo giữ chỗ có thể khiến người nhận ít thời gian thực tế để phản hồi. Nếu dữ liệu cho thấy kênh nào thường phát tin chậm, cơ sở cần xem lại chính sách cho các đợt sau, công bố phiên bản mới và thời điểm áp dụng. Không sửa riêng hạn của một người mà không có căn cứ trong chính sách.

## 12. Phân quyền, minh bạch và truy vết

### 12.1. Ai được làm gì?

| Vai trò | Quyền trong phạm vi cần thiết | Giới hạn |
|---|---|---|
| Người bệnh hoặc đại diện hợp lệ | Xem nhu cầu của mình, chọn khoảng giờ, phản hồi, tạm dừng hoặc rút theo quyền được cấp | Không xem người khác trong hàng và không tự sửa mốc tiếp nhận |
| Nhân viên tiếp nhận | Nhập hoặc cập nhật yêu cầu theo ủy quyền, xác minh liên hệ, giải thích kết quả mời | Không sửa thứ tự tùy ý, không dùng hồ sơ chuyên môn ngoài nhu cầu công việc |
| Điều phối viên | Theo dõi chỗ, xử lý lỗi liên hệ, khóa đợt khi có sự cố đã xác minh | Không ghi đè giữ chỗ để cấp cho người quen hoặc một kênh ưu tiên |
| Người phê duyệt quy tắc | Duyệt phiên bản và thời điểm áp dụng, xử lý sửa mốc có chứng cứ | Không xóa lịch sử quy tắc đã áp dụng |
| Người kiểm tra được phân quyền | Đọc báo cáo, đối chiếu sự kiện và phiên bản | Truy cập dữ liệu chi tiết theo phạm vi; không công khai toàn bộ nhật ký |

Minh bạch có nghĩa là giải thích được căn cứ đối với đúng người có quyền. Người bệnh có thể biết yêu cầu của mình đang chờ, đang được mời hay đã hết hạn và quy tắc nào áp dụng; họ không cần biết tên, số điện thoại hoặc lịch của người đứng trước.

### 12.2. Ghi đủ bằng chứng cho từng quyết định

Một sự kiện kiểm toán trong mô hình cần chỉ ra được:

- Ai hoặc tiến trình nào thực hiện, vai trò và kênh thao tác.
- Thời gian xảy ra và thời gian hệ thống ghi nhận.
- `wait_id`, `offer_id`, `release_id`, mã chỗ và mã lịch liên quan.
- Hành động, trạng thái trước/sau, kết quả thành công hay bị từ chối.
- Phiên bản quy tắc, phiên bản yêu cầu và năng lực được dùng khi xét.
- Mã lý do: không khớp khoảng giờ, tạm dừng, hết hạn, nhận lời lặp, đang giữ cho lời mời khác hoặc thay đổi nguồn lực.
- Mã tương quan để ghép các thao tác từ ứng dụng, quầy, điện thoại và hệ thống gửi thông báo.

Không ghi mã xác thực còn dùng được, toàn bộ số liên hệ hoặc nội dung chuyên môn vào nhật ký khi không cần thiết. Nhật ký phải được kiểm soát truy cập và bảo vệ khỏi sửa/xóa tùy ý. Sửa một dữ kiện sai tạo sự kiện sửa có liên kết bản trước, không sửa ngược lịch sử để lời giải thích trông hợp lý hơn.

FHIR R4 `AuditEvent` là một tham chiếu về ghi sự kiện phục vụ kiểm toán an ninh và quyền truy cập, trong đó có tác nhân, đối tượng, thời gian và kết quả. Bằng chứng thứ tự mời trong bài vẫn cần mô hình nghiệp vụ riêng cùng chính sách lưu giữ do cơ sở xác định; chỉ dùng tên tài nguyên không chứng minh hệ thống đã đáp ứng mọi nghĩa vụ pháp lý. [Tham chiếu AuditEvent R4](https://hl7.org/fhir/R4/auditevent.html).

## 13. Đo hiệu quả mà không che giấu bất công hoặc lỗi dữ liệu

| Chỉ số | Cách hiểu trong phạm vi ca | Điều cần tránh |
|---|---|---|
| Tỷ lệ lấp chỗ từ danh sách chờ | Số đợt tạo được lịch xác nhận từ danh sách chia số đợt có chỗ đủ điều kiện và đã kết thúc trong kỳ | Cộng nhiều thông báo của một lời mời thành nhiều cơ hội |
| Thời gian lấp chỗ | Từ sự kiện chỗ đủ điều kiện đến cam kết lịch thành công | Chỉ tính từ lúc gửi được tin để che thời gian xử lý trước đó |
| Tỷ lệ hết hạn | Số lời mời hết hạn chia tổng lời mời đã đóng trong nhóm quan sát; nêu riêng lời mời bị thu hồi | Quy mọi hết hạn thành người bệnh không quan tâm |
| Lỗi liên hệ theo kênh | Số thông báo lỗi trên số thông báo gửi của từng kênh | So trực tiếp với tỷ lệ nhận lời theo người mà không đổi mẫu số |
| Lệch quy tắc thứ tự | Số quyết định không tuân quy tắc và không có sửa dữ liệu được duyệt | Chỉ nhìn thời gian chờ bình quân, không truy lại người bị bỏ qua |
| Xung đột đặt chỗ | Yêu cầu bị chặn do giữ chỗ, phiên bản cũ hoặc trùng lịch; phân loại nguyên nhân | Coi mọi yêu cầu bị chặn là hệ thống hỏng, hoặc bỏ qua lịch trùng đã lọt |

Theo dõi riêng thời gian chờ đang diễn ra và thời gian chờ của người đã đặt được. Nếu chỉ tính người thành công, những yêu cầu chờ lâu chưa được đáp ứng sẽ biến mất khỏi số liệu. Khi báo cáo cho người không cần nhận diện cá nhân, dùng số liệu tổng hợp và chỉ mở chi tiết theo thẩm quyền.

## 14. Gói đặc tả BA cần bàn giao

Một đặc tả danh sách chờ có thể sử dụng được cần thống nhất ít nhất các nội dung sau:

1. Đơn vị năng lực, sự kiện đủ điều kiện mở chỗ và ranh giới với hủy lịch, viện phí, nguồn lực.
2. Dữ liệu yêu cầu chờ, điều kiện phù hợp, thứ tự và cách giải quyết đồng hạng giữa các kênh.
3. Quy tắc đăng ký trùng, sửa dữ liệu, tạm dừng, kích hoạt lại và rút yêu cầu.
4. Vòng đời lời mời, mốc bắt đầu thời hạn, trường hợp lỗi gửi, hết hạn và thu hồi.
5. Cam kết không đặt vượt chỗ, không tạo trùng khi thao tác lặp và bảo vệ đồng thời trên mọi kênh.
6. Quy tắc đổi lịch bảo toàn lịch nguồn khi thất bại, cùng liên kết giao dịch tài chính nếu có.
7. Màn hình giải thích kết quả cho người đăng ký, màn hình điều phối và phạm vi đọc nhật ký.
8. Dữ liệu kiểm chứng có ít nhất một trường hợp đồng hạng, một chỗ không khớp, một lời mời hết hạn và hai kênh cùng thao tác.
9. Chủ thể phê duyệt quy tắc, phiên bản áp dụng và cách xử lý các lời mời đang mở khi thay đổi chính sách.

Với ca `REL-01`, sản phẩm bàn giao phải giải thích được vì sao `WAIT-102` được mời trước, vì sao nhận lời muộn không còn hiệu lực, vì sao `WAIT-103` chỉ có một lịch dù có hai kênh phản hồi và vì sao người tại quầy không thể chiếm chỗ đang giữ. Đó là cơ sở để nghiệm thu nghiệp vụ, thay vì chỉ kiểm tra màn hình có hiển thị danh sách.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Xếp toàn bộ danh sách theo thời gian rồi mời người đầu tiên dù chỉ nhận buổi sáng | Bỏ qua bước lọc; lời mời không phù hợp làm chỗ bị giữ vô ích và người nhận khó hiểu | Sai: mời `WAIT-101` cho buổi chiều. Đúng: lọc phạm vi trước, lưu lý do không phù hợp rồi so thứ tự `WAIT-102` và `WAIT-103` |
| Tạo một lời mời riêng cho SMS, một lời mời riêng cho ứng dụng | Nhầm kênh phát tin với quyền giữ chỗ; hai trạng thái có thể lệch nhau và tạo hai cam kết | Dùng một `offer_id`, một hạn và một giữ chỗ; chỉ tách mã thông báo, lỗi phát và số lần thử cho từng kênh |
| Cho nhận lời vì nhãn vẫn `ACTIVE` dù đã qua hạn | Dựa vào tác vụ dọn dẹp thay vì thời gian xét; người giữ liên kết cũ có thể chiếm chỗ đang mời tiếp | Kiểm tra hạn trên máy chủ trong cam kết; đúng hoặc sau hạn trả hết hạn; đóng giữ chỗ cũ trước khi phân bổ tiếp |
| Nhân viên quầy đọc thấy “còn chỗ” rồi ghi lịch qua luồng không kiểm tra giữ tạm | Mỗi kênh tự xử lý năng lực; hai kênh đều có thể nhận thành công từ ảnh chụp cũ | Đặt ràng buộc chung cho mọi kênh, kiểm tra phiên bản và chủ giữ chỗ tại cam kết; trạng thái cũ phải tải lại |
| Hết hạn lời mời thì xóa luôn yêu cầu chờ hoặc cấp lại mốc mới | Gộp vòng đời lời mời với vòng đời nhu cầu; người vẫn muốn chờ mất quyền đứng hàng | Đóng lời mời, ghi đã thử trong `release_id`, giữ `WAITING` và mốc gốc nếu chưa rút; phân biệt nút từ chối chỗ với nút rút yêu cầu |
| Hủy lịch cũ ngay khi gửi đề nghị đổi giờ | Nhầm gửi lời mời với hoàn tất thay thế; không phản hồi có thể làm mất cả lịch cũ lẫn mới | Giữ lịch nguồn khi mời; chỉ hoàn tất thay thế nhất quán sau nhận hợp lệ, thất bại bảo toàn lịch nguồn và ghi kết quả chưa đổi |
| Cho mọi người tải danh sách có tên, số điện thoại để chứng minh công bằng | Nhầm minh bạch với công khai dữ liệu; lộ thông tin không cần thiết và vượt quyền đọc | Cung cấp trạng thái, quy tắc và lý do của chính yêu cầu; chỉ người kiểm tra được phân quyền xem chi tiết nhật ký trong phạm vi cần thiết |

## Bài thực hành

Các bài sau là năm bộ dữ liệu độc lập, không nối vào `REL-01`. Đều dùng dữ liệu giả lập, UTC+07:00 và nguyên tắc mời tuần tự `WQ-SIM-01/1`: chỉ một giữ chỗ cho một đơn vị, hạn 15 phút, xét thời gian máy chủ và không ưu tiên theo kênh hoặc bên thanh toán.

### Bài 1 — Chọn đúng người trước khi mời

Chỗ `CAP-A/U1` cho dịch vụ `DV-A` tại `CS-A`, 14:00–14:20 ngày 22/03/2027, vừa đủ điều kiện mở. Bốn yêu cầu dưới đây cùng dịch vụ, cơ sở và ngày; không có lịch trùng hoặc lời mời khác, kênh liên hệ đều hợp lệ.

| Yêu cầu | Tiếp nhận ngày 21/03/2027 | Số tiếp nhận | Giờ chấp nhận | Trạng thái |
|---|---|---:|---|---|
| `L-A` | 08:00:00 | 301 | 08:00–11:00 | `WAITING` |
| `L-B` | 08:10:00 | 303 | 13:00–16:00 | `WAITING` |
| `L-C` | 08:10:00 | 302 | 13:00–16:00 | `WAITING` |
| `L-D` | 07:50:00 | 300 | 13:00–16:00 | `PAUSED` |

**Đầu ra:** Liệt kê tập phù hợp theo thứ tự, chọn người được mời đầu và viết lý do cho hai yêu cầu bị loại. Nêu mốc tiếp nhận của các yêu cầu có bị đổi sau lần chọn này không.

### Bài 2 — Biên hết hạn và tác vụ chạy chậm

Ngày 23/03/2027, `CAP-B/U1` có `C=1`, chưa có lịch xác nhận. `O-B` tạo giữ chỗ thành công lúc 10:10:00, không ai nhận trước đó. Tác vụ hết hạn dự kiến chỉ chạy lúc 10:26:00. Máy chủ xét yêu cầu nhận của đúng chủ lúc 10:25:00; màn hình vẫn ghi `ACTIVE`. Năng lực và nguồn lực không thay đổi, còn người tiếp theo phù hợp.

**Đầu ra:** Tính `expires_at`, kết luận nhận lời được hay không và nêu thứ tự xử lý bắt buộc trước khi tạo lời mời tiếp. Viết một tiêu chí nghiệm thu cho việc màn hình chưa cập nhật; không coi nhãn cũ là bằng chứng còn hạn.

### Bài 3 — Hai phản hồi hợp lệ và một người khác tại quầy

Ngày 24/03/2027, `O-C` cho `PAT-C` giữ `CAP-C/U1`, hạn 11:15:00; `C=1`, `B=0`, `H=1`, `F=0`. Lúc 11:02:00 một người khác xin chỗ tại quầy. Lúc 11:03:00, ứng dụng của `PAT-C` và điều phối viên được ủy quyền cùng gửi nhận `O-C`; mọi điều kiện hiện hành đều đạt. Giao dịch thắng tạo `APT-C`, nhưng phản hồi về ứng dụng bị mất mạng. Lúc 11:04:00 ứng dụng thử lại cùng lời mời với đúng người đã xác thực.

**Đầu ra:** Lập bảng kết quả cho bốn thao tác: người khác tại quầy, giao dịch nhận thắng, giao dịch nhận còn lại và lần thử lại. Nêu số lịch, trạng thái cuối của lời mời/yêu cầu chờ, đối chiếu `C=B+H+F` và chuỗi mã cần truy vết.

### Bài 4 — Đổi lịch thất bại, khoản đã thu và quyền giải thích

`PAT-D` giữ `APT-D-OLD` ngày 30/03/2027 và chờ đổi sang ngày 29/03/2027. Lịch nguồn gắn `PAY-D`: trách nhiệm giả lập người bệnh 120.000 đồng, bảo hiểm 180.000 đồng; mới thu người bệnh 120.000 đồng, chưa nhận tiền bảo hiểm. `O-D` mời lịch đích nhưng nguồn lực bị khóa trước khi nhận; chưa có lịch đích được xác nhận. Người bệnh yêu cầu xem tên và số điện thoại của tất cả người đứng trước để kiểm tra thứ tự.

**Đầu ra:** Viết bảng xử lý lịch nguồn, lời mời, đợt mời và giao dịch tài chính; nêu số tiền đã thu của từng bên sau sự cố nếu chưa có quyết định tài chính khác. Soạn lời giải thích tối đa ba câu, minh bạch về sự cố và quy tắc nhưng không lộ người khác.

### Bài 5 — Thiết kế gói nghiệm thu cho chỗ bị khóa

Ngày 25/03/2027, đợt `REL-E` mở `CAP-E/U1`, tạo `O-E` cho `WAIT-E` lúc 09:00:00, hạn 09:15:00. Ứng dụng báo phát thành công, kênh SMS lỗi. Lúc 09:05:00 điều phối viên có thẩm quyền khóa nguồn lực vì sự cố vận hành đã xác minh và thu hồi lời mời; chưa có giao dịch nhận thành công. Lúc 09:06:00 đúng chủ nhận qua liên kết từ ứng dụng. Còn hai yêu cầu phù hợp chưa được thử. Cơ sở chưa ban hành phiên bản quy tắc mới.

**Đầu ra:** Viết ít nhất bốn dòng Given–When–Then bao phủ lỗi một kênh, thu hồi, nhận lời cũ và dừng đợt; đề xuất tối thiểu sáu nhóm dữ liệu kiểm toán. Nêu vì sao không mời hai yêu cầu còn lại và không gán việc thu hồi thành từ chối của người bệnh.

## Câu hỏi tự kiểm tra

1. Vì sao tin nhắn “đã gửi” không thể thay thế trạng thái lịch đã xác nhận hoặc trạng thái lời mời đã nhận?
2. “Đứng thứ ba” có luôn là vị trí cố định của người đó trong toàn cơ sở không? Cần công bố phạm vi nào để tránh gây hiểu lầm?
3. Từ chối một chỗ khác gì rút yêu cầu chờ? Việc mời lại trong cùng đợt bị giới hạn ra sao?
4. Vì sao báo phát đến muộn không tự bắt đầu lại thời hạn lời mời trong quy tắc giả lập?
5. Có thể dùng trạng thái hoàn tiền để kết luận chỗ đã đủ điều kiện mời người khác không?
6. Vì sao chỉ báo cáo thời gian chờ của những người đã đặt lịch thành công có thể che giấu vấn đề?

## Đáp án gợi ý

<details>
<summary>Đáp án năm bài thực hành</summary>

**Bài 1:** Tập phù hợp theo thứ tự là `L-C`, `L-B`; mời `L-C` trước. Hai yêu cầu cùng 08:10:00 nhưng số 302 nhỏ hơn 303. `L-A` không khớp buổi chiều, `L-D` đang tạm dừng dù có mốc sớm nhất. Không sửa mốc của bất kỳ yêu cầu nào: kết quả lọc theo một chỗ không phải thay đổi quyền chờ gốc.

**Bài 2:** Hạn là 23/03/2027 10:25:00 UTC+07:00. Nhận lời đúng hạn bị từ chối vì điều kiện phải là thời gian xét nhỏ hơn hạn, không phải nhỏ hơn hoặc bằng. Hệ thống đóng lời mời hết hạn và giải phóng giữ chỗ nhất quán, kiểm tra lại năng lực/ứng viên rồi mới giữ chỗ cho lời mời tiếp; trong lúc xử lý không phân bổ một quyền giữ chỗ chồng lên quyền cũ. Given `O-B` chưa nhận, nhãn còn `ACTIVE`, hạn 10:25:00; When máy chủ xét lúc 10:25:00; Then trả hết hạn và không tạo lịch, dù tác vụ chưa chạy. Công thức năng lực chỉ đối soát trên ảnh chụp nhất quán, không dùng nhãn cũ để suy ra chỗ đã có thể phân bổ ngay.

**Bài 3:**

| Thao tác | Kết quả đúng |
|---|---|
| Người khác tại quầy lúc 11:02:00 | Bị chặn vì chỗ đang giữ cho lời mời khác; không lộ chủ lời mời |
| Giao dịch nhận thắng lúc 11:03:00 | Tạo duy nhất `APT-C`, chuyển `O-C=ACCEPTED`, yêu cầu chờ thành `FULFILLED` |
| Giao dịch nhận cùng lời mời còn lại | Trả cùng `APT-C` sau xác thực, không tạo thêm lịch |
| Thử lại lúc 11:04:00 | Tra cứu/trả kết quả đã cam kết `APT-C`, không đặt lại |

Cuối ca có một lịch, `C=1`, `B=1`, `H=0`, `F=0`. Chuỗi kiểm tra gồm `APT-C`, `O-C`, yêu cầu chờ của `PAT-C`, đợt giải phóng, `CAP-C/U1`, phiên bản quy tắc và mã tương quan từng thao tác. Mất phản hồi giao diện không làm giao dịch đã cam kết biến thành thất bại.

**Bài 4:**

| Đối tượng | Xử lý và căn cứ |
|---|---|
| `APT-D-OLD` | Giữ lịch nguồn; chưa hoàn tất thay thế nên không được tự hủy |
| `O-D` và đợt mời | Thu hồi do khóa nguồn lực, ghi quyết định và dừng đợt cho chỗ không còn dùng được; không ghi người bệnh từ chối |
| `PAY-D` | Giữ tham chiếu tài chính để bộ phận có quyền xử lý riêng; không thu thêm, không tự hoàn từ hàng đợi |
| Trách nhiệm và số đã thu | Trách nhiệm vẫn ghi người bệnh 120.000, bảo hiểm 180.000 đồng; đã thu người bệnh 120.000, đã thu bảo hiểm 0 đồng. Đổi lịch thất bại không tự đổi các số này |

Lời giải thích mẫu: “Đề nghị đổi lịch đã được thu hồi do nguồn lực của khung mới bị khóa, nên lịch cũ của bạn vẫn được giữ. Thứ tự mời dựa trên phạm vi phù hợp, mốc tiếp nhận và số tiếp nhận theo quy tắc đã công bố; bạn có thể xem căn cứ của yêu cầu của mình. Chúng tôi không cung cấp tên hoặc số liên hệ của người khác.” Nội dung này giải thích kết quả mà không hứa một lịch mới hay một khoản hoàn chưa được duyệt.

**Bài 5:**

| Given | When | Then |
|---|---|---|
| `O-E` đang hiệu lực, ứng dụng phát thành công | SMS lỗi | Ghi lỗi kênh và thử lại trong hạn theo chính sách; không tạo lời mời mới hoặc đổi hạn |
| `O-E` chưa nhận, nguồn lực có quyết định khóa hợp lệ | Thu hồi lúc 09:05:00 | `O-E=REVOKED`, vô hiệu quyền nhận, ghi người quyết định và lý do nguồn lực |
| Lời mời đã thu hồi | Chủ hợp lệ bấm nhận lúc 09:06:00 | Không tạo lịch, trả trạng thái thu hồi; liên kết cũ không khôi phục quyền |
| Nguồn lực vẫn bị khóa, còn hai ứng viên | Bộ điều phối xét tiếp | Dừng đợt, không phát lời mời mới; chỉ có ứng viên không chứng minh còn năng lực phục vụ |

Dữ liệu kiểm toán gồm: (1) tác nhân/vai trò/kênh; (2) thời gian xảy ra và ghi nhận; (3) `WAIT-E`, `O-E`, `REL-E`, `CAP-E/U1`; (4) trạng thái trước/sau và kết quả; (5) phiên bản quy tắc, yêu cầu, năng lực; (6) lý do/định danh quyết định khóa và thu hồi; (7) mã tương quan và mã thông báo từng kênh. Không cần lưu mã xác thực hoặc dữ liệu chuyên môn. Chưa có người nhận thành công, vì vậy khóa nguồn lực không phải thất bại của người bệnh và không được gán “từ chối”; hai người còn lại cũng không được mời vào chỗ không sử dụng được.

</details>

<details>
<summary>Đáp án sáu câu hỏi tự kiểm tra</summary>

1. Phát tin chỉ phản ánh vận chuyển thông báo, không xác thực ý chí người nhận hoặc cam kết đặt lịch. Chỉ khi giao dịch hợp lệ hoàn tất mới có lịch đã xác nhận; gửi thất bại sau đó cũng không được tạo lịch mới.
2. Không. Vị trí phụ thuộc tập phù hợp theo dịch vụ, cơ sở, khoảng giờ và trạng thái tại thời điểm tính. Giao diện cần ghi rõ phạm vi và thời điểm, không hứa một thứ hạng toàn cơ sở bất biến.
3. Từ chối chỉ đóng lời mời hiện tại; rút yêu cầu chấm dứt nhu cầu chờ và thu hồi lời mời còn mở. Theo R08, từ chối hoặc hết hạn vẫn giữ mốc gốc nhưng không được mời lại trong cùng đợt giải phóng chỗ, tránh lặp vô hạn.
4. Thời hạn bắt đầu từ khi giữ chỗ thành công, không từ thời điểm nhà cung cấp báo phát. Tự kéo dài làm các kênh có hạn khác nhau và thay đổi cơ hội của người chờ tiếp mà không theo chính sách đã công bố.
5. Không. Hoàn tiền thuộc luồng tài chính; điều kiện mở chỗ còn phụ thuộc hủy lịch, nguồn lực, khóa và giữ chỗ hiện hành. Chỉ một trạng thái tài chính không đủ chứng minh năng lực có thể phân bổ.
6. Người vẫn đang chờ lâu sẽ bị loại khỏi mẫu số quan sát, làm báo cáo trông tốt hơn thực tế. Cần theo dõi riêng chờ đang diễn ra và chờ đã kết thúc, với mẫu số rõ ràng, thay vì che nhóm chưa được đáp ứng.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng đơn vị năng lực, khung giờ, múi giờ và sự kiện đủ điều kiện giải phóng; sự kiện gửi lặp không mở đợt trùng.
- [ ] Đối chiếu `C=B+H+F` trên ảnh chụp nhất quán, loại năng lực bị khóa và không đếm giữ tạm như chỗ tự do.
- [ ] Lọc điều kiện phù hợp trước khi so mốc và số tiếp nhận; có lý do cho các yêu cầu sớm hơn bị loại.
- [ ] Lưu phiên bản quy tắc và ngăn sửa mốc tiếp nhận hoặc đổi thứ tự tùy ý theo kênh hay bên chi trả.
- [ ] Hai kênh phát cùng một lời mời dùng chung `offer_id`, hạn và quyền giữ chỗ; lỗi thông báo không tạo lời mời mới.
- [ ] Kiểm thử thời gian máy chủ trước, đúng và sau hạn; tác vụ hết hạn chậm không cho nhận lời quá hạn.
- [ ] Kiểm thử hai phản hồi cùng lời mời và một người khác tại quầy; chỉ có một lịch hợp lệ và yêu cầu lặp trả cùng mã.
- [ ] Phân biệt từ chối, hết hạn, rút yêu cầu và thu hồi nguồn lực; giữ hoặc đóng nhu cầu đúng phạm vi, không mời lặp cùng đợt.
- [ ] Kiểm thử khóa nguồn lực và dữ liệu phiên bản cũ; không xác nhận hoặc mời tiếp vào chỗ không còn hợp lệ.
- [ ] Bảo toàn lịch nguồn khi đổi thất bại; thu/hoàn tiền, phần từng bên chịu, gộp hồ sơ và sửa kết quả có luồng tham chiếu riêng.
- [ ] Người đăng ký chỉ xem căn cứ của mình; nhật ký đủ chuỗi mã, tác nhân, thời gian, kết quả, phiên bản và lý do nhưng không lộ dữ liệu chuyên môn.
- [ ] Đối soát `REL-01` kết thúc với đúng `APT-703`, không tự sinh lượt khám, chỉ định, kết quả hoặc khoản thu; báo cáo không bỏ nhóm còn chờ.

## Tài liệu tham khảo

1. [HL7 FHIR R4 — Appointment, mục 12.10.1.1 và 12.10.2.2](https://hl7.org/fhir/R4/appointment.html). Tra cứu quy trình waitlisting, lịch đang giữ khi xin khung thuận tiện hơn và ranh giới lịch hẹn với Encounter; quy trình thông báo cụ thể do hệ thống triển khai xác định.
2. [HL7 FHIR R4 — Slot, mục 12.13.1](https://hl7.org/fhir/R4/slot.html). Tra cứu khung có thể đặt, trạng thái bận/rảnh và khả năng nhiều lịch trên một slot theo số chỗ hệ thống cho phép; giới hạn một chỗ trong bài là cấu hình giả lập, không phải giới hạn chung của FHIR.
3. [HL7 FHIR R4 — AuditEvent, mục 6.4.1–6.4.3](https://hl7.org/fhir/R4/auditevent.html). Tra cứu sự kiện kiểm toán, tác nhân, thời gian, đối tượng và kết quả cùng giới hạn truy cập nhật ký; căn cứ xếp thứ tự vẫn cần đặc tả nghiệp vụ riêng.

Ba trang đặc tả chính thức đã được mở kiểm chứng trong Phase 2. Bài cố định phiên bản R4 để giữ nhất quán thuật ngữ; không diễn giải các quy tắc giả lập 15 phút, thứ tự hay xử lý đa kênh thành yêu cầu bắt buộc của FHIR hoặc hướng dẫn ưu tiên lâm sàng.
