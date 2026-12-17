# Vòng đời lịch hẹn qua giữ chỗ, xác nhận, đến khám và kết thúc

> **Trọng tâm bài học:** Mô hình hóa lịch hẹn như một cam kết điều phối có thời hạn, với điều kiện, quyền và bằng chứng cho từng lần chuyển trạng thái. **Nguyên tắc cốt lõi:** Giữ chỗ, xác nhận, đến và kết thúc là những sự kiện khác nhau; kết thúc lịch không thay cho trạng thái phục vụ, phát hành kết quả hay tất toán viện phí.

## Mục tiêu học tập

- Phân biệt giữ chỗ có hạn với một lịch hẹn đã được cơ sở xác nhận qua điều kiện chuyển cụ thể.
- Lập ma trận sự kiện, điều kiện, người có quyền và dấu thời gian cho từng nhánh vòng đời.
- Kiểm chứng việc ghi nhận đến, mở lượt và bắt đầu phục vụ bằng các thời điểm độc lập.
- Xác định điều kiện đóng lịch và bàn giao việc trả kết quả, đối chiếu, hoàn tiền sang đúng đối tượng.
- Xử lý hết hạn, hủy, vắng mặt, đổi lịch và ghi nhận nhầm mà không làm mất lịch sử hay vượt năng lực.

## 1. Phạm vi: một lịch hẹn điều phối việc sử dụng năng lực phục vụ

Lịch hẹn là một cam kết điều phối giữa người bệnh, cơ sở và nguồn lực dự kiến tại một khoảng thời gian. Lịch hẹn giúp trả lời: **ai dự kiến đến, đến để làm nhóm việc gì, ở đâu, vào lúc nào và hiện cam kết đó còn hiệu lực không?** Nó không tự chứng minh người bệnh đã được phục vụ, dịch vụ đã có kết quả hay khoản thu đã được tất toán.

Bài học mô hình hóa vòng đời **giữ chỗ → xác nhận → ghi nhận đến → kết thúc** trong vận hành cơ sở y tế. Đây là một mô hình nghiệp vụ đề xuất để phân tích yêu cầu, không phải bộ tên trạng thái bắt buộc cho mọi cơ sở. Toàn bộ mã, người, thời gian và tiền trong ví dụ đều giả lập. Nội dung không hướng dẫn chẩn đoán, chỉ định chuyên môn hay điều trị.

### 1.1. Không dùng một trạng thái chung cho mọi đối tượng

| Đối tượng | Theo dõi điều gì? | Ví dụ trạng thái riêng | Điều không được suy ra từ trạng thái đó |
|---|---|---|---|
| Hồ sơ người bệnh `PAT-*` | Định danh và dữ liệu hành chính của một người | Đang dùng, đang rà soát trùng | Có hồ sơ không có nghĩa đã có lịch hoặc lượt |
| Lịch hẹn `APT-*` | Cam kết dùng một khoảng năng lực phục vụ | Giữ chỗ, xác nhận, đã đến, kết thúc | Đã đến không có nghĩa đã được phục vụ |
| Lượt tiếp nhận/phục vụ `ENC-*` | Một lần cơ sở tiếp nhận và xử lý công việc cho người bệnh | Chờ tiếp nhận, đang xử lý, đóng lượt | Đóng lượt không chứng minh đã trả tất cả kết quả |
| Chỉ định/yêu cầu dịch vụ `ORD-*` | Yêu cầu và tiến độ của từng dịch vụ | Chờ thực hiện, thực hiện, hủy | Có yêu cầu không có nghĩa dịch vụ đã được làm |
| Kết quả `RES-*` | Nội dung đầu ra và các phiên bản | Nháp, được duyệt phát hành, đã phát hành, phiên bản thay thế | Phát hành không nhất thiết có nghĩa người nhận đã nhận |
| Nghĩa vụ thanh toán `FIN-*` | Khoản phải thu, bên chịu và các giao dịch | Còn phải thu, thu một phần, tất toán, chờ hoàn | Lịch hẹn kết thúc không xóa công nợ hoặc chứng minh đã hoàn tiền |

Các tên trạng thái trên chỉ minh họa. Khi phân tích một hệ thống thực tế, cần xác nhận từ điển trạng thái của **từng đối tượng**, không gom chúng thành một danh sách chung. Một lịch hẹn có thể dẫn đến một lượt trong tình huống đơn giản; quan hệ một-nhiều hoặc nhiều-một chỉ được dùng khi cơ sở đã xác định rõ quy tắc liên kết.

## 2. Mô hình vòng đời và các nhánh không đi hết tuyến chính

Trong mô hình của bài, có bảy trạng thái lưu cho lịch hẹn:

| Trạng thái | Ý nghĩa có thể kiểm chứng | Có tiếp tục giữ năng lực phục vụ không? |
|---|---|---|
| `HELD` — Giữ chỗ | Hệ thống đã dành tạm một khoảng năng lực cho yêu cầu, có thời hạn | Có, đến hạn giữ hoặc khi bị giải phóng hợp lệ |
| `CONFIRMED` — Đã xác nhận | Cơ sở đã chấp nhận lịch; điều kiện xác nhận đã đủ | Có |
| `ARRIVED` — Đã đến | Nhân sự được phân quyền đã ghi nhận người có mặt sau kiểm tra hành chính | Có hoặc chuyển cách quản lý sang hàng đợi theo quy tắc nguồn lực |
| `COMPLETED` — Kết thúc lịch hẹn | Phần điều phối của lịch đã kết thúc với lý do và bằng chứng xác định | Không còn giữ chỗ tương lai; lịch sử sử dụng vẫn được giữ |
| `EXPIRED` — Hết hạn giữ | Chưa xác nhận trước thời hạn giữ chỗ | Không |
| `CANCELLED` — Đã hủy | Cam kết bị hủy bởi bên có quyền, kèm lý do | Không |
| `NO_SHOW` — Vắng mặt | Sau mốc đánh giá do cơ sở quy định, chưa có ghi nhận đến hợp lệ | Không tiếp tục chiếm năng lực cho việc đặt mới theo chính sách |

`ARRIVED` là “đã đến cơ sở/điểm tiếp nhận theo lịch”, không phải “đã hoàn thành khám”. Nếu giao diện dùng nhãn “đến khám”, đặc tả vẫn phải nói rõ phạm vi bằng chứng là **đến**, không phải đã sử dụng dịch vụ.

```mermaid
stateDiagram-v2
    [*] --> HELD: Giữ chỗ thành công
    HELD --> CONFIRMED: Đủ điều kiện, trước hạn
    HELD --> EXPIRED: Hết hạn chưa xác nhận
    HELD --> CANCELLED: Chủ thể có quyền hủy
    CONFIRMED --> ARRIVED: Kiểm tra và ghi nhận có mặt
    CONFIRMED --> CANCELLED: Hủy trước khi đến
    CONFIRMED --> NO_SHOW: Đến mốc đánh giá, chưa có mặt
    ARRIVED --> COMPLETED: Đủ điều kiện đóng điều phối
    ARRIVED --> CANCELLED: Không phục vụ, có lý do riêng
    COMPLETED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    NO_SHOW --> [*]
```

Sơ đồ cố ý không thêm mũi tên `CONFIRMED → COMPLETED` để “đóng cho nhanh”. Nếu cơ sở có lịch từ xa hoặc quy trình khác không cần ghi nhận có mặt tại quầy, phải định nghĩa loại lịch, bằng chứng tham gia và nhánh chuyển riêng. Không giả lập một sự kiện đến cơ sở chưa xảy ra.

### 2.1. Đối chiếu chuẩn trao đổi mà không đánh đồng tên trạng thái

Bảy mã viết hoa trong bài là từ điển nội bộ để luyện phân tích, không phải nguyên văn bộ mã FHIR. Khi tích hợp, cần lập bảng ánh xạ theo ngữ nghĩa và phiên bản chuẩn đã chọn. Chẳng hạn, [HL7 FHIR R4 AppointmentStatus](https://hl7.org/fhir/R4/codesystem-appointmentstatus.html) định nghĩa `arrived` là đã đến và đang chờ; còn `fulfilled` đánh dấu hoàn tất phần lập lịch và để Encounter theo dõi diễn tiến tiếp theo. Vì vậy không ánh xạ máy móc `COMPLETED` trong bài, vốn chờ bằng chứng kết thúc điều phối theo chính sách giả lập, sang `fulfilled` chỉ vì cả hai nghe như “xong”.

Cần ghi rõ hệ thống nào làm chủ trạng thái, sự kiện trao đổi nào kích hoạt chuyển, và điều kiện nào vẫn chỉ áp dụng nội bộ. Một bản tin nhận được không được vượt kiểm tra quyền, phiên bản hoặc hạn giữ của hệ thống nhận.

### 2.2. “Kết thúc” phải có định nghĩa và lý do

Ở đây, `COMPLETED` nghĩa là lịch không còn công việc điều phối mở và các liên kết cần thiết đã được ghi nhận. Nó không phải đánh giá thành công chuyên môn. Chính sách giả lập yêu cầu một trong hai căn cứ:

1. Đã bàn giao vào một lượt hợp lệ và nhận sự kiện kết thúc phần phục vụ liên quan đến lịch; hoặc
2. Đã xử lý xong phần công việc điều phối được thiết kế cho loại lịch đó, với lý do phù hợp và người xác nhận.

Nếu người đã đến nhưng rời đi trước khi nhận bất kỳ dịch vụ nào, không dùng `COMPLETED` như thể đã phục vụ xong. Trong mô hình này, dùng `CANCELLED` với lý do `LEFT_BEFORE_SERVICE`; giữ nguyên sự kiện đã đến và liên kết lượt nếu lượt đã được mở. Một cơ sở có thể dùng trạng thái riêng “rời trước phục vụ”, nhưng phải tách được trường hợp này khỏi hoàn tất phục vụ trong báo cáo.

Những nguyên nhân như hết ca làm việc, đã đến giờ dự kiến kết thúc hoặc hàng đợi đã trống **không đủ** để tự kết thúc tất cả lịch hẹn. Cần bằng chứng liên quan đến từng lịch.

## 3. Chặng giữ chỗ: ưu tiên tính nhất quán của năng lực phục vụ

Giữ chỗ giúp người thao tác có thời gian kiểm tra thông tin hoặc hoàn thành yêu cầu mà chưa tạo một cam kết kéo dài vô hạn.

Một bản ghi giữ chỗ tối thiểu cần:

- `appointment_id`, định danh người bệnh hoặc định danh tạm được quản lý rõ.
- Cơ sở, địa điểm, loại dịch vụ, khoảng thời gian dự kiến và nguồn lực bị giữ.
- `held_at`, `hold_expires_at`, múi giờ và mã yêu cầu để chống xử lý lặp.
- Kênh tạo, người tạo, người đang thao tác và phiên bản bản ghi.
- Chính sách giữ chỗ áp dụng, để giải thích tại sao hạn là mốc đó.

Ví dụ, cơ sở giả lập cho giữ 10 phút. Giữ lúc 08:00 thì `hold_expires_at = 08:10`, tất cả theo `Asia/Ho_Chi_Minh`. Quy tắc trong ví dụ là chỉ cho xác nhận nếu thời gian xử lý tại hệ thống **nhỏ hơn** 08:10. Đúng 08:10 thì đã hết hạn. Đây là quy tắc của tình huống, không phải quy định chung của ngành.

### 3.1. Giữ chỗ không được chỉ là một dòng trên màn hình

Hai nhân viên hoặc hai kênh có thể cùng nhìn thấy một khoảng trống. Khi cả hai cùng giữ chỗ cuối cùng, hệ thống phải kiểm tra và ghi việc chiếm năng lực trong một thao tác nhất quán. Chỉ một yêu cầu thắng nếu nguồn lực chỉ còn một chỗ; yêu cầu còn lại nhận thông báo hết chỗ và không tạo cam kết giả.

Phải xác định rõ “trùng” đang nói về điều gì:

- **Trùng năng lực:** cùng nguồn lực, cùng khoảng thời gian và vượt sức chứa đã cấu hình.
- **Trùng lịch của người bệnh:** cùng người có hai lịch giao nhau, kể cả khác kênh hoặc khác nguồn lực.
- **Yêu cầu gửi lại:** cùng một thao tác bị gửi hai lần do mạng hoặc nhấn nút lặp.

Ba trường hợp cần cách xử lý khác nhau. Chống gửi lặp không thay thế kiểm tra trùng lịch; kiểm tra số điện thoại không đủ để kết luận hai hồ sơ là cùng một người. Khi nghi ngờ hồ sơ trùng, đưa vào quy trình rà soát có người phê duyệt, không tự gộp để giải quyết xung đột lịch.

### 3.2. Hết hạn phải giải phóng đúng chỗ, đúng một lần

Khi đã đến hoặc qua hạn giữ, tác vụ hết hạn chỉ chuyển `HELD → EXPIRED` nếu bản ghi vẫn là `HELD` ở phiên bản hiện hành. Không được lấy danh sách cũ rồi ghi đè một lịch vừa được xác nhận. Tương tự, yêu cầu xác nhận không được “hồi sinh” một giữ chỗ đã hết hạn.

Cần phân biệt:

- Chỗ không còn bị giữ sau hạn là một quy tắc khả dụng theo thời gian.
- Bản ghi được tác vụ nền cập nhật sang `EXPIRED` là việc vật chất hóa trạng thái trong dữ liệu.

Nếu tác vụ nền chạy chậm, phép kiểm tra khả dụng và xác nhận vẫn phải xét hạn thực tế. Không được kéo dài quyền giữ chỉ vì trạng thái trên màn hình chưa được làm mới. Giao diện nên hiển thị trạng thái hiệu lực theo dữ liệu hiện hành, tránh cho phép bấm xác nhận trên bản giữ hết hạn.

## 4. Chặng xác nhận: cơ sở chấp nhận cam kết nào?

`CONFIRMED` cần phản ánh một sự kiện nghiệp vụ cụ thể: cơ sở chấp nhận lịch theo chính sách đã xác định. Trước khi chuyển trạng thái, cần kiểm tra lại:

1. Giữ chỗ còn hiệu lực và nguồn lực vẫn phục vụ được trong khoảng đã chọn.
2. Định danh hành chính đủ cho loại lịch; các nghi ngờ cần xử lý đã được ghi nhận.
3. Người thao tác có quyền xác nhận ở cơ sở, kênh và nhóm dịch vụ đó.
4. Điều kiện hành chính bắt buộc đã đủ. Nếu cần đặt cọc hoặc kiểm tra quyền lợi, trạng thái kiểm tra phải được dẫn chiếu, không suy ra từ một ghi chú tự do.
5. Phiên bản lịch chưa thay đổi kể từ khi người thao tác đọc.

### 4.1. Xác nhận lịch khác xác nhận tham dự và khác gửi thông báo

Một hệ thống có thể cần theo dõi ba việc độc lập:

| Sự việc | Dữ liệu gợi ý | Không thay thế được việc nào? |
|---|---|---|
| Cơ sở chấp nhận lịch | `confirmed_at`, người xác nhận | Không chứng minh người bệnh đã đọc tin |
| Người bệnh phản hồi sẽ đến | Trạng thái phản hồi, thời gian phản hồi | Không tự bảo đảm còn năng lực phục vụ |
| Thông báo được gửi/nhận | Mã thông báo, trạng thái gửi, thời gian giao | Không tự là một lần xác nhận nghiệp vụ |

Trong ví dụ này, lỗi gửi tin nhắn sau khi xác nhận không làm lịch quay về `HELD`. Giữ `CONFIRMED`, ghi nhận lỗi thông báo và đưa vào xử lý lại. Nếu cơ sở chỉ chấp nhận sau khi người bệnh phản hồi, đó phải là điều kiện chuyển được mô tả riêng, có hạn chờ và cách giải phóng chỗ. Không đổi ý nghĩa của `CONFIRMED` tùy màn hình.

### 4.2. Đổi lịch là thay đổi cam kết, không chỉ sửa một ô giờ

Đổi ngày, địa điểm hoặc nguồn lực cần kiểm tra lại năng lực và điều kiện xác nhận. Phương án trong bài là tạo một lịch kế tiếp liên kết lịch cũ, sau đó hủy lịch cũ với lý do `RESCHEDULED` trong một quy trình phối hợp nhất quán. Lưu `replaces_appointment_id` để theo dõi chuỗi.

Không giải phóng lịch cũ trước rồi mới phát hiện giờ mới không còn chỗ. Cũng không giữ đồng thời cả hai vô thời hạn. Nếu một bước thất bại, phải trả lại trạng thái hợp lệ đã thỏa thuận và cho người thao tác biết lịch nào còn hiệu lực. Không tự chuyển tiền đặt cọc, yêu cầu dịch vụ hay quyền lợi bảo hiểm sang lịch mới chỉ vì hai lịch có cùng người bệnh; từng liên kết phải có quy tắc riêng.

## 5. Chặng ghi nhận đến: bằng chứng hiện diện, chưa phải bằng chứng phục vụ

Trước khi ghi nhận `ARRIVED`, nhân viên tiếp nhận kiểm tra định danh hành chính theo quy trình của cơ sở, chọn đúng lịch và xác nhận địa điểm đến. Không cần ghi thông tin chuyên môn để chứng minh sự kiện có mặt.

Thông tin cần tách biệt:

- **Lịch hẹn:** `arrived_at`, nơi tiếp nhận, người ghi nhận, phương thức xác minh.
- **Lượt:** mã lượt, thời điểm mở lượt, hàng đợi và đơn vị đang chịu trách nhiệm xử lý.
- **Dịch vụ:** yêu cầu nào đã được nhận, bắt đầu hoặc hoàn thành, nếu có.

Người bệnh có thể đến sớm nhưng chưa được mở lượt; cũng có thể đã mở lượt và đang chờ. Cả hai đều không được tính thành “đã được phục vụ” chỉ vì lịch đang `ARRIVED`. Nếu tiếp nhận và mở lượt là một thao tác trên giao diện, hệ thống vẫn phải bảo đảm liên kết đúng đối tượng và tránh tạo lượt thứ hai khi người dùng gửi lại yêu cầu.

### 5.1. Đến sớm, đến muộn và đến sau khi bị ghi vắng

Cơ sở giả lập có cửa sổ tiếp nhận và mốc đánh giá vắng mặt được cấu hình cho từng loại lịch. Những mốc này là quy tắc vận hành, không phải điều kiện chuyên môn.

- **Đến sớm:** ghi thời điểm có mặt thực tế, sau đó xếp chờ theo quy tắc; không âm thầm đổi giờ hẹn thành giờ đến.
- **Đến muộn nhưng còn tiếp nhận được:** nhân sự có quyền xác nhận phương án nguồn lực, ghi lý do; không lấn chỗ của lịch khác mà không kiểm tra.
- **Đã ghi `NO_SHOW` rồi mới đến:** không mở thẳng lại bằng nút đến thông thường. Kiểm tra nguồn lực và quyền xử lý muộn; tạo lịch/lượt mới có liên kết hoặc dùng luồng phục hồi được phê duyệt. Giữ nguyên lịch sử từng quyết định.
- **Ghi vắng nhầm:** sửa bằng sự kiện hiệu chỉnh có người chịu trách nhiệm, căn cứ và lý do. Đây khác với việc người bệnh thực sự đến sau mốc đánh giá.

Mốc đánh giá vắng mặt không được đồng nhất với giờ hẹn. Trước khi tự ghi vắng, cần kiểm tra các sự kiện đến đã được tiếp nhận bởi hệ thống hoặc đang nằm trong kênh xử lý hợp lệ. Khi một kênh chưa đồng bộ, đưa vào danh sách cần rà soát thay vì phát sinh kết luận chắc chắn từ dữ liệu thiếu.

## 6. Chặng kết thúc: đóng phần điều phối, không đóng thay những sổ khác

Một điều kiện đóng lịch hẹn có thể được đặc tả như sau, cho loại lịch đang xét:

- Trạng thái hiện tại là `ARRIVED` và không có yêu cầu điều phối đang chờ xử lý.
- Có liên kết lượt đúng người, đúng lịch; sự kiện kết thúc phần phục vụ được người có quyền xác nhận hoặc nhận từ hệ thống nguồn đáng tin cậy.
- Có `completion_reason`, thời gian xảy ra và tác nhân; các vấn đề tồn đọng được chỉ rõ trên đối tượng liên quan.
- Việc chuyển trạng thái và ghi lịch sử cùng thành công; gọi lại cùng yêu cầu không tạo lần kết thúc thứ hai.

Một lịch kết thúc lúc 09:45 vẫn có thể liên kết với:

- Dịch vụ đang chờ hoàn tất phần xử lý hành chính hoặc chờ kết quả.
- Kết quả đã phát hành nhưng chưa giao cho người nhận có quyền.
- Khoản bảo hiểm đang đối chiếu, phần người bệnh đã thu hoặc còn phải thu.
- Một dịch vụ bị hủy sau thu tiền, với yêu cầu hoàn đang chờ phê duyệt.

Các tồn đọng đó cần hàng công việc và người chịu trách nhiệm riêng. Nếu cơ sở yêu cầu một số việc phải xong mới được đóng lịch, ghi rõ từng điều kiện; không dùng một điều kiện mơ hồ “tất cả đã xong”. Hệ thống cần có khả năng hiển thị “lịch đã kết thúc, còn kết quả chờ trả” hoặc “lịch đã kết thúc, còn đối chiếu” mà không tạo mâu thuẫn.

### 6.1. Một thay đổi ở kết quả hoặc tiền không tự mở lại lịch

Khi kết quả `RES-01-v1` được thay bằng `RES-01-v2`, sự kiện điều chỉnh thuộc chuỗi kết quả. Giữ quan hệ phiên bản, người duyệt, thời gian phát hành và lịch sử người nhận theo quyền truy cập; không sửa lịch hẹn về `ARRIVED` để biểu diễn “kết quả đang làm lại”.

Khi yêu cầu dịch vụ bị hủy sau thu tiền, cập nhật trạng thái yêu cầu, khoản giảm phải thu và giao dịch hoàn theo luồng được phê duyệt. Không xóa lịch hẹn hoặc coi `CANCELLED` của lịch là bằng chứng đã hoàn tiền. Ghi giảm nghĩa vụ và thực chi hoàn là hai sự kiện khác nhau.

## 7. Ma trận chuyển: thời gian, điều kiện và quyền phải đi cùng nhau

Đây là phân quyền giả lập. Khi áp dụng, phải kiểm tra thêm phạm vi cơ sở, vai trò và quyền trên từng trường dữ liệu.

| Chuyển trạng thái | Chủ thể được phép trong mô hình | Điều kiện quyết định | Dấu thời gian cần lưu |
|---|---|---|---|
| Tạo → `HELD` | Kênh đặt lịch, nhân viên đặt lịch | Còn năng lực; không vi phạm quy tắc trùng; yêu cầu không lặp | `held_at`, `hold_expires_at`, `recorded_at` |
| `HELD` → `CONFIRMED` | Nhân viên/kênh được ủy quyền xác nhận | Chưa hết hạn; đủ điều kiện; đúng phiên bản | `confirmed_at`, `recorded_at` |
| `HELD` → `EXPIRED` | Tác vụ hệ thống | Đến hoặc quá hạn; bản ghi vẫn `HELD`; chưa có xác nhận hợp lệ | `expired_effective_at`, `recorded_at` |
| `HELD`/`CONFIRMED` → `CANCELLED` | Chủ thể có quyền hủy lịch của mình hoặc nhân viên được ủy quyền | Trạng thái nguồn còn hiệu lực; còn được hủy theo chính sách; có lý do | `cancelled_at`, `recorded_at` |
| `CONFIRMED` → `ARRIVED` | Tiếp nhận tại cơ sở liên quan | Xác minh hành chính; đúng lịch; tiếp nhận được | `arrived_at`, `recorded_at` |
| `CONFIRMED` → `NO_SHOW` | Nhân viên phụ trách hoặc tác vụ theo quy tắc | Đã đến mốc đánh giá; chưa có sự kiện đến hợp lệ | `assessed_at`, `recorded_at` |
| `ARRIVED` → `COMPLETED` | Đơn vị phụ trách/tiến trình được ủy quyền | Có bằng chứng kết thúc điều phối và các liên kết bắt buộc | `completed_at`, `recorded_at` |
| `ARRIVED` → `CANCELLED` | Nhân viên có quyền xử lý rời trước phục vụ | Có mặt nhưng không tiếp tục; lý do cụ thể; xử lý liên kết | `cancelled_at`, `recorded_at` |

Mọi dòng trong ma trận đều phải kiểm tra lại trạng thái nguồn hiệu lực, quyền theo cơ sở và phiên bản tại lúc chấp nhận ghi. Khi xác nhận và hết hạn cạnh tranh, quy tắc trước hạn quyết định tính hợp lệ; khi ghi đến và đánh giá vắng cạnh tranh, phải đối chiếu bằng chứng đến và kênh chưa đồng bộ trước khi kết luận. Không cho cả hai lệnh cùng ghi thành công trên một phiên bản.

Quyền xem lịch không đồng nghĩa quyền sửa trạng thái. Nhân viên đặt lịch chỉ cần thông tin định danh và điều phối phù hợp; không mặc nhiên được đọc nội dung kết quả. Nhân viên thu phí có thể cần liên kết dịch vụ, khoản phải thu và bên chịu, không cần toàn bộ hồ sơ chuyên môn. Người đại diện chỉ được xem và thao tác trong phạm vi ủy quyền còn hiệu lực. Hệ thống tích hợp cũng cần danh tính kỹ thuật, phạm vi quyền và lưu vết, không được xem là một người dùng toàn quyền.

### 7.1. Tách thời gian dự kiến, thực tế và ghi nhận

| Nhóm thời gian | Ví dụ | Dùng để trả lời |
|---|---|---|
| Khoảng dự kiến | `scheduled_start`, `scheduled_end` | Cơ sở đã hứa dành thời gian nào? |
| Hạn hiệu lực | `hold_expires_at`, mốc đánh giá vắng | Đến lúc nào còn được thực hiện một thao tác? |
| Thời gian sự kiện xảy ra | `arrived_at`, `completed_at` | Trong vận hành, việc gì xảy ra lúc nào? |
| Thời gian ghi vào hệ thống | `recorded_at` | Hệ thống biết và lưu việc đó khi nào? |
| Thời gian xử lý nghiệp vụ khác | Mở lượt, bắt đầu dịch vụ, phát hành kết quả, thu tiền | Đối tượng liên quan đã đi đến đâu? |

Không lấy `updated_at` làm thay thế cho mọi loại thời gian. Việc sửa số điện thoại lúc 11:00 không làm thời gian đến chuyển từ 08:55 thành 11:00. Khi nhập bù sau sự cố, phải ghi cả thời gian xảy ra và thời gian ghi nhận, kèm nguồn, lý do và người cho phép. Không lùi thời gian để che một lần vi phạm điều kiện giữ chỗ.

## 8. Dữ liệu và lưu vết đủ để tái dựng quyết định

Bản ghi hiện tại cho biết lịch đang ở đâu; nhật ký chuyển trạng thái cho biết **vì sao** nó đến đó. Không thay thế nhật ký bằng một trường ghi chú thường xuyên bị ghi đè.

Ví dụ sự kiện hành chính, không chứa dữ liệu sức khỏe:

```json
{
  "event_id": "EVT-APT-240-03",
  "appointment_id": "APT-240",
  "event_type": "ARRIVAL_RECORDED",
  "from_status": "CONFIRMED",
  "to_status": "ARRIVED",
  "occurred_at": "2030-05-14T08:55:00+07:00",
  "recorded_at": "2030-05-14T08:56:00+07:00",
  "actor_id": "STAFF-RECEPTION-07",
  "facility_id": "FAC-A",
  "encounter_id": null,
  "request_key": "REQ-ARR-240-01",
  "expected_version": 2,
  "new_version": 3,
  "reason_code": "IDENTITY_CHECKED_AT_RECEPTION"
}
```

Mã lý do trong ví dụ là mã nội bộ của tình huống, không phải danh mục chuẩn bên ngoài. Nhật ký cần ghi tác nhân, nguồn, trạng thái trước/sau, thời gian, lý do và đối tượng liên kết. Phải kiểm soát người được xem nhật ký vì ngay cả thông tin lịch hẹn cũng là dữ liệu cá nhân.

Các bất biến nghiệp vụ cần xác định trước khi xây dựng:

1. Tại một thời điểm, một lịch chỉ có một trạng thái hiệu lực hiện hành; mọi hiệu chỉnh đều còn dấu vết.
2. Không xác nhận giữ chỗ đã hết hạn bằng cách đổi ngược hạn trong im lặng.
3. Không vượt sức chứa nếu không có quy trình ngoại lệ được phân quyền và ghi lý do.
4. Không tạo hai lượt cho một yêu cầu tiếp nhận bị gửi lặp trong tình huống quan hệ một-một này.
5. Chuyển lịch không được tự thay trạng thái kết quả, phải thu hoặc giao dịch hoàn.
6. Lịch sử tham chiếu không bị mất khi rà soát và gộp hồ sơ trùng được phê duyệt; giữ nguồn gốc các mã cũ.
7. Hai thao tác cạnh tranh trên cùng phiên bản không được cùng ghi đè thành công; bên đến sau phải tải lại trạng thái và quyết định lại.

Đây là yêu cầu tính nhất quán của nghiệp vụ. Cách cài đặt cụ thể có thể khác nhau, nhưng người phân tích phải nêu được kết quả mong đợi và hành vi khi xung đột.

## 9. Ví dụ hoàn chỉnh: vòng đời tại cơ sở giả lập FAC-A

### 9.1. Dữ kiện ban đầu

Ngày đặt là 12/05/2030; ngày hẹn là 14/05/2030. Mọi mốc giờ trong tình huống theo `Asia/Ho_Chi_Minh`.

- Hồ sơ hành chính: `PAT-240`, người giả lập Nguyễn An.
- Lịch: `APT-240`, khoảng 09:00–09:30 ngày 14/05, quầy tiếp nhận A.
- Nguồn lực giả lập `POOL-A` chỉ còn một chỗ ở khoảng này.
- Lúc 08:00 ngày đặt, nhân viên tạo giữ chỗ đến 08:10. Quy tắc xác nhận là thời gian xử lý nhỏ hơn hạn.
- Lúc 08:04, đủ điều kiện hành chính và xác nhận. Tin nhắn thông báo lỗi ở lần gửi đầu, được gửi lại thành công lúc 08:07.
- Ngày hẹn, người bệnh đến 08:55, tiếp nhận ghi vào hệ thống 08:56. Lượt `ENC-240` được mở lúc 08:58; phần phục vụ bắt đầu 09:12 và được xác nhận kết thúc 09:45.
- Còn một đầu ra của `ORD-240-A` sẽ được phát hành ngày hôm sau. Lịch không chịu trách nhiệm thay cho hàng công việc trả kết quả.

### 9.2. Diễn tiến và kết quả của từng quyết định

| Mốc | Quyết định trên lịch | Việc ở đối tượng khác | Điểm kiểm chứng |
|---|---|---|---|
| 12/05, 08:00 | `HELD`, phiên bản 1 | Giữ một đơn vị năng lực của `POOL-A` | Chỗ không còn cấp cho yêu cầu cạnh tranh |
| 12/05, 08:02 | Không đổi `APT-240` | Một yêu cầu giữ khác nhắm cùng chỗ bị từ chối | Không tạo lịch xác nhận thứ hai vượt sức chứa |
| 12/05, 08:04 | `CONFIRMED`, phiên bản 2 | Tạo công việc gửi thông báo | Lỗi gửi không làm mất xác nhận |
| 12/05, 08:10 | Không đổi | Tác vụ hết hạn bỏ qua lịch đã xác nhận | Không ghi đè thành `EXPIRED` từ danh sách cũ |
| 14/05, 08:55/08:56 | `ARRIVED`, phiên bản 3 | Ghi thời gian thực tế và ghi nhận riêng | Chưa tính là bắt đầu phục vụ |
| 14/05, 08:58 | Vẫn `ARRIVED`, phiên bản 4 khi thêm liên kết lượt | Mở `ENC-240` một lần | Thao tác gửi lại trả về lượt cũ, không tạo lượt trùng |
| 14/05, 09:12 | Vẫn `ARRIVED` | Phần phục vụ bắt đầu trên lượt | Thời gian chờ tính từ định nghĩa đã chọn, không từ giờ cập nhật lịch |
| 14/05, 09:45 | `COMPLETED`, phiên bản 5, lý do đủ điều kiện | Lượt có xác nhận kết thúc phần liên quan | Kết quả chưa phát hành và khoản phải thu vẫn theo dõi riêng |
| 15/05, 10:00 | Vẫn `COMPLETED` | `RES-240-v1` được phát hành | Người nhận phải có quyền; phát hành khác với đã nhận |
| 15/05, 11:00 | Vẫn `COMPLETED` | Nếu có hiệu chỉnh, phát hành `RES-240-v2`, liên kết thay thế v1 | Không sửa mất v1 và không mở lại lịch |

Sự kiện đến trong mẫu JSON chưa có mã lượt vì lượt được mở sau đó lúc 08:58. Khi bổ sung liên kết lượt, phiên bản bản ghi cũng tăng dù trạng thái vẫn là `ARRIVED`. Phiên bản phản ánh thay đổi bản ghi, không chỉ đếm số lần chuyển trạng thái.

Khoảng 09:00–09:30 là **dự kiến**, trong khi kết thúc thực tế là 09:45. Không sửa giờ hẹn cũ để che phần chậm và không đóng lịch tự động lúc 09:30. Điều phối viên phải theo dõi hàng đợi và năng lực thực tế; nếu phần kéo dài ảnh hưởng lịch sau, xử lý xung đột và thông báo theo quy trình được phê duyệt, không mặc định nguồn lực đã rảnh từ 09:30. Với dữ kiện trên, chờ từ lúc có mặt đến bắt đầu phục vụ là `09:12 − 08:55 = 17 phút`; nếu báo cáo chọn mốc mở lượt thì là `09:12 − 08:58 = 14 phút`. Báo cáo phải ghi rõ mốc được chọn, không trộn hai định nghĩa.

### 9.3. Phần viện phí không nằm trong trạng thái lịch hẹn

Để kiểm tra ranh giới, thêm các số tiền giả lập **đã được xác định sẵn cho bài tập**, không phải cách tính quyền lợi bảo hiểm thực tế:

- Dịch vụ A: 800.000 đồng, phân bổ người bệnh 300.000 đồng, bên bảo hiểm 500.000 đồng.
- Dịch vụ B: 200.000 đồng do người bệnh chịu toàn bộ; đã thu nhưng sau đó dịch vụ bị hủy hợp lệ trước thực hiện.
- Tổng đã thu từ người bệnh trước hủy: 500.000 đồng; sau hủy, nghĩa vụ của người bệnh chỉ còn 300.000 đồng.
- Đến 09:45, đã duyệt giảm khoản phải thu của B nhưng 200.000 đồng hoàn chưa thực chi. Bên bảo hiểm chưa thanh toán 500.000 đồng của A.

Tại thời điểm lịch `COMPLETED`:

| Chỉ tiêu | Giá trị trong tình huống |
|---|---:|
| Giá trị dịch vụ còn hiệu lực | 800.000 đồng |
| Phần người bệnh phải chịu sau hủy | 300.000 đồng |
| Phần bảo hiểm phải chịu theo giả định | 500.000 đồng |
| Tiền thực thu từ người bệnh | 500.000 đồng |
| Nghĩa vụ hoàn cho người bệnh còn chờ chi | 200.000 đồng |
| Phải thu bảo hiểm chưa nhận | 500.000 đồng |

Sau khi thực chi hoàn 200.000 đồng, tiền giữ lại từ người bệnh là `500.000 − 200.000 = 300.000 đồng`. Khoản 500.000 đồng chờ bảo hiểm vẫn chưa được coi là đã thu. Không hiển thị “tất toán” chỉ vì lịch đã kết thúc; cũng không cộng khoản hoàn như một khoản thu mới.

### 9.4. Những nhánh cần giải được khi nghiệm thu mô hình

- Nếu yêu cầu xác nhận tới đúng 08:10 nhưng chưa được chấp nhận trước đó, từ chối xác nhận giữ chỗ cũ và kiểm tra khả dụng để đặt lại; không gia hạn ngầm.
- Nếu nhân viên bấm ghi nhận đến hai lần, hệ thống không tạo hai sự kiện nghiệp vụ có hiệu lực hoặc hai lượt độc lập.
- Nếu người bệnh đến nhưng rời đi lúc 09:05, trước khi được phục vụ, ghi `CANCELLED/LEFT_BEFORE_SERVICE` theo quyền; giữ dấu đã đến, xử lý hàng đợi và nghĩa vụ tiền riêng.
- Nếu có hai hồ sơ nghi trùng, không tự đổi `PAT-*` hay gộp lượt để làm trạng thái “khớp”. Chuyển rà soát và giữ nguồn gốc liên kết.
- Nếu thu ngân hoàn tiền sau khi lịch kết thúc, chỉ cập nhật giao dịch hoàn và số dư tương ứng, không tạo một lần kết thúc lịch mới.
- Nếu kết quả được điều chỉnh sau khi đã giao, theo dõi phiên bản thay thế và quy trình thông báo/giao lại theo quyền; không xóa dấu giao bản cũ.

### 9.5. Sản phẩm đầu ra: bộ tiêu chí nghiệm thu và bàn giao

Bộ tiêu chí sau là sản phẩm đặc tả có thể dùng để kiểm thử ca FAC-A. Mỗi dòng được chạy trên nhánh hoặc mốc đã nêu; không cộng nhánh hủy trước phục vụ với nhánh đã phục vụ của tuyến chính.

| Mã | Given — Dữ kiện ban đầu | When — Sự kiện thử | Then — Kết quả phải kiểm chứng |
|---|---|---|---|
| AC-01 | `POOL-A` còn một chỗ; lệnh 08:00 đã giữ hợp lệ cho `APT-240` | Yêu cầu khác giữ cùng chỗ lúc 08:02 | Từ chối vì hết chỗ; `APT-240` vẫn `HELD/v1`; không tăng tổng cam kết vượt một |
| AC-02 | `HELD/v1`, hạn 08:10 ngày 12/05, người thao tác có quyền FAC-A | Xử lý xác nhận lúc 08:04 | Ghi `CONFIRMED/v2` và lịch sử nhất quán; gửi tin thất bại không hoàn tác xác nhận; tác vụ hết hạn lúc 08:10 không được đổi bản v2 |
| AC-03 | Nhánh độc lập: giữ chưa xác nhận, cùng hạn 08:10 | Xử lý xác nhận đúng 08:10 | Từ chối giữ chỗ cũ; ghi hết hạn hiệu lực 08:10, thời gian ghi nhận riêng; kiểm tra chỗ lại nếu đặt mới, không lùi thời gian |
| AC-04 | `CONFIRMED/v2`; tiếp nhận có quyền FAC-A đã xác minh hành chính | Ghi sự kiện đến 08:55 vào hệ thống 08:56 | `ARRIVED/v3`, giữ hai thời gian; chưa có lượt và chưa có bằng chứng bắt đầu phục vụ |
| AC-05 | Mở lượt lần đầu lúc 08:58 đã tạo `ENC-240`, thêm liên kết thành v4 | Gửi lại đúng mã yêu cầu và cùng nội dung | Trả về kết quả cũ, vẫn một lượt; không thêm lần chuyển trạng thái hay tăng phiên bản vì lệnh lặp; dùng lại mã với nội dung khác phải bị từ chối |
| AC-06 | `ARRIVED/v4`, liên kết đúng lượt; phục vụ bắt đầu 09:12 | Người được ủy quyền xác nhận kết thúc phần liên quan lúc 09:45, không còn việc điều phối mở | Ghi `COMPLETED/v5`, lý do và bằng chứng; giữ giờ dự kiến 09:00–09:30; tạo hoặc giữ các công việc hậu kỳ, không đánh dấu đã giao kết quả hay tất toán |
| AC-07 | `APT-240` đã `COMPLETED`; hoàn tiền còn chờ, kết quả có thể cần hiệu chỉnh | Thu ngân thực chi hoàn hợp lệ hoặc người có quyền phát hành bản kết quả thay thế | Chỉ cập nhật đối tượng tương ứng và nhật ký; không mở lại lịch, không xóa v1 hay dấu giao cũ, không tạo lần kết thúc lịch thứ hai |
| AC-08 | Một tài khoản chỉ được xem lịch tại FAC-A | Tài khoản yêu cầu đóng lịch hoặc đọc nội dung kết quả | Từ chối thao tác ngoài quyền; giữ nguyên dữ liệu; ghi kiểm soát truy cập mà không đưa nội dung kết quả vào thông báo lỗi |

Ảnh chụp bàn giao lúc 09:45 ngày 14/05 là `APT-240 = COMPLETED/v5`, liên kết `PAT-240` và `ENC-240`; điều này chỉ đóng phần điều phối đã định nghĩa. Các việc còn lại phải có nơi nhận rõ ràng:

| Việc hậu kỳ | Đối tượng/hàng công việc | Chủ thể chịu trách nhiệm trong ca giả lập | Điều kiện đóng việc |
|---|---|---|---|
| Phát hành và giao đầu ra A | `ORD-240-A`, `RES-240-*`, hàng chờ giao kết quả | Đơn vị phát hành và nhân sự giao được phân quyền | Có bản hợp lệ và bằng chứng giao đúng người có quyền; không chỉ có trạng thái lịch |
| Hoàn 200.000 đồng dịch vụ B | Yêu cầu hoàn và giao dịch hoàn liên kết khoản giảm | Người duyệt hoàn, thu ngân có quyền thực chi | Có giao dịch thực chi hợp lệ, chống ghi lặp và đối chiếu số dư |
| Thu/đối chiếu 500.000 đồng bảo hiểm | Khoản phải thu của bên bảo hiểm | Nhân sự đối chiếu quyền lợi/công nợ được phân quyền | Có chứng từ nhận và phân bổ đúng khoản hoặc phương án xử lý chênh lệch được duyệt |

Ngày 15/05, phát hành `RES-240-v1` lúc 10:00 vẫn chưa đủ để tự đóng công việc giao. Nhánh điều chỉnh lúc 11:00 chỉ phát sinh nếu thực sự có hiệu chỉnh được duyệt; khi đó v2 phải nối nguồn gốc v1 và có xử lý giao lại phù hợp. Nhân viên đặt lịch chỉ thấy nhãn tiến độ cần cho điều phối, không được mặc định đọc nội dung kết quả hay hồ sơ đối chiếu chi tiết.

### 9.6. Vì sao chọn các điểm thiết kế này?

1. **Tách hạn hiệu lực khỏi tác vụ nền:** điều kiện `thời gian chấp nhận < hold_expires_at` bảo vệ chỗ cuối dù tác vụ hết hạn chạy muộn; sự chậm ghi trạng thái không tạo quyền xác nhận mới.
2. **Tách trạng thái khỏi phiên bản và mã yêu cầu:** thêm liên kết lượt làm v3 thành v4 dù vẫn `ARRIVED`; yêu cầu gửi lặp không tạo thay đổi mới. Nhờ vậy vừa phát hiện xung đột thật, vừa không nhầm thử lại mạng với một lần tiếp nhận mới.
3. **Tách dự kiến, có mặt, mở lượt và phục vụ:** giữ được bằng chứng chậm phục vụ và tính chỉ số đúng mẫu, thay vì sửa giờ hẹn để báo cáo đẹp hơn thực tế.
4. **Tách kết thúc điều phối khỏi kết quả và tiền:** lịch không bị treo nhiều ngày chỉ vì còn hậu kỳ; mỗi hàng công việc có người chịu trách nhiệm và điều kiện đóng riêng, đồng thời hạn chế quyền truy cập theo nhu cầu.

## 10. Chỉ số vận hành: lấy mẫu số từ đúng sự kiện

Chọn định nghĩa trước khi lấy báo cáo:

| Chỉ số | Dữ liệu cần có | Lỗi suy diễn cần tránh |
|---|---|---|
| Giữ chỗ chuyển thành xác nhận | Các lượt giữ và sự kiện xác nhận trong tập theo dõi đã chọn | Đếm tất cả giữ chỗ được thử lại như nhiều người khác nhau |
| Vắng mặt | Lịch đủ điều kiện đánh giá vắng, lịch đã hủy/đổi được phân loại rõ | Xem mọi lịch chưa `COMPLETED` là vắng |
| Thời gian chờ trước phục vụ | Thời điểm đến/mở lượt và bắt đầu phục vụ, theo định nghĩa công bố | Lấy `completed_at − scheduled_start` làm thời gian chờ |
| Thời gian từ giữ tới xác nhận | `held_at`, `confirmed_at` cùng một chuỗi cam kết | Lấy lần gửi tin thành công làm lần xác nhận |
| Lịch kết thúc còn việc hậu kỳ | Lịch kết thúc và trạng thái kết quả/tài chính liên kết | Dùng trạng thái lịch thay thế dữ liệu sổ kết quả và công nợ |

Khi thống kê đổi lịch, giữ liên kết chuỗi cũ–mới để không vừa tính lịch cũ là hủy do bỏ cuộc vừa tính lịch mới là nhu cầu mới không liên quan. Với số liệu về người, cần chính sách định danh và cách xử lý hồ sơ trùng đã được phê duyệt; không tự gộp chỉ để làm đẹp báo cáo.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa trong đặc tả |
|---|---|---|
| Một cờ `done` cho lịch, lượt, kết quả và thu phí | Không biết phần nào thật sự xong | Tách đối tượng và chỉ rõ liên kết, sự kiện của từng phần |
| Xác nhận từ màn hình cũ mà không kiểm tra lại | Hai cam kết cùng chiếm chỗ cuối | Kiểm tra năng lực và phiên bản lúc ghi |
| Hết hạn bằng cách xóa giữ chỗ | Không giải thích được yêu cầu thất bại | Giữ bản ghi `EXPIRED` và lịch sử giải phóng |
| Tự đánh dấu đã đến từ SMS phản hồi | Báo cáo có mặt sai | Dùng bằng chứng có mặt hợp lệ, lưu phản hồi riêng |
| Đến là bắt đầu phục vụ | Đo sai thời gian chờ và công suất | Tách sự kiện đến, mở lượt và bắt đầu phục vụ |
| Kết thúc đúng giờ hẹn bất kể thực tế | Đóng nhầm lịch đang chờ | Dùng điều kiện và bằng chứng kết thúc, không chỉ bộ đếm giờ |
| Hủy lịch tự động đánh dấu đã hoàn tiền | Số dư và trách nhiệm sai | Tách hủy cam kết, giảm phải thu và thực chi hoàn |
| Sửa trực tiếp giờ cũ khi đổi lịch | Mất lịch sử cam kết và nguyên nhân thay đổi | Có chuỗi liên kết và dấu vết giá trị trước/sau |
| Mở lại lịch để biểu diễn điều chỉnh kết quả | Lẫn hậu kỳ với điều phối | Phiên bản hóa kết quả và giao lại theo quyền |
| Cấp quyền xem mọi thứ vì nhân viên cần xem lịch | Lộ dữ liệu ngoài nhu cầu công việc | Phân quyền theo đối tượng, hành động, cơ sở và trường dữ liệu |

## Bài thực hành

Bốn bài độc lập, tăng dần từ đọc sự kiện đến đặc tả ngoại lệ và bàn giao. Mọi mã, thời gian và số tiền là giả lập; không cộng các ca với nhau hoặc với FAC-A. Thời gian đều theo `Asia/Ho_Chi_Minh`.

### Bài 1. Tách thời gian và bằng chứng phục vụ

Tại `FAC-C`, `APT-410` đã xác nhận cho ngày 21/05/2030, 10:00–10:30. Người bệnh có mặt 09:52, nhân viên đủ quyền ghi nhận lúc 09:54; `ENC-410` mở 09:57, phục vụ bắt đầu 10:08 và kết thúc 10:38. Lúc 10:38 đã đủ bằng chứng đóng điều phối, không còn yêu cầu điều phối mở.

**Đầu ra:** lập bảng sáu mốc từ dự kiến, có mặt, ghi nhận, mở lượt, bắt đầu đến kết thúc; nêu trạng thái lịch sau khi đến, khi bắt đầu và khi kết thúc. Tính thời gian chờ theo mốc có mặt và theo mốc mở lượt, giải thích vì sao không được sửa giờ kết thúc dự kiến thành 10:38 để xóa chênh lệch.

### Bài 2. Xác nhận đúng hạn biên và đổi sang lịch mới

Dùng tình huống giả lập độc lập sau, không cộng số liệu với `APT-240`:

- `APT-351` giữ chỗ lúc 14:00, hạn 14:10 ngày 20/05/2030, tại `FAC-B`. Quy tắc xác nhận là trước hạn; thời gian đều theo `Asia/Ho_Chi_Minh`.
- Nhân viên nhận phản hồi đồng ý của người bệnh lúc 14:09, nhưng yêu cầu xác nhận chỉ được hệ thống xử lý lúc 14:10. Không có bản xác nhận thành công trước đó.
- Chỗ đã được một yêu cầu khác giữ hợp lệ lúc 14:10:01.
- Nhân viên muốn sửa hạn của `APT-351` thành 14:15 và gửi tin “lịch đã xác nhận”.

Yêu cầu:

1. Xác định trạng thái hiệu lực của `APT-351` lúc yêu cầu xác nhận được xử lý; giải thích tại sao thời gian phản hồi không thay thế thời gian chấp nhận xác nhận.
2. Viết điều kiện từ chối sửa hạn và cách xử lý tiếp để không lấy chỗ đã được giữ hợp lệ của người khác.
3. Liệt kê các sự kiện cần lưu và ai cần được thông báo trên giao diện nội bộ. Không giả định rằng phản hồi đồng ý đã là một xác nhận thành công của cơ sở.
4. Nếu tìm được giờ mới, mô tả liên kết giữa yêu cầu cũ và lịch mới, cùng những điều kiện cần kiểm tra lại.

**Đầu ra:** bảng quyết định cho yêu cầu 14:10, danh sách sự kiện cần lưu, nội dung trạng thái hiển thị nội bộ và quy tắc liên kết nếu đặt được lịch mới. Không tự gửi bất kỳ thông báo ra ngoài trong bài tập.

### Bài 3. Chống ghi lặp và kiểm tra quyền trong hai nhánh

Tại `FAC-D`, `APT-411` đang `CONFIRMED/v7`. Tiếp nhận có quyền đã kiểm tra người đến lúc 08:50 ngày 22/05/2030. Lệnh `REQ-411-ARR`, phiên bản mong đợi v7, được chấp nhận và ghi `ARRIVED/v8`; sau đó mở duy nhất `ENC-411` và thêm liên kết thành v9. Trình duyệt gửi lại đúng lệnh `REQ-411-ARR` với cùng nội dung, vẫn mang phiên bản mong đợi v7.

Ở nhánh độc lập khác, một nhân viên chỉ có quyền xem lịch FAC-D dùng yêu cầu mới để ghi `COMPLETED` khi chưa có bằng chứng kết thúc phục vụ.

**Đầu ra:** viết bốn tiêu chí Given–When–Then, lần lượt cho gửi lại cùng nội dung, dùng lại mã yêu cầu với nội dung khác, yêu cầu mới trên phiên bản cũ, và yêu cầu đóng lịch ngoài quyền. Nêu có tăng phiên bản hay tạo lượt mới không. Phân biệt nhật ký thử truy cập với một lần chuyển trạng thái nghiệp vụ có hiệu lực.

### Bài 4. Kết thúc lịch và bàn giao hậu kỳ

- `APT-352` đã xác nhận hợp lệ, người bệnh đã đến và có lượt liên kết.
- Phần phục vụ liên quan đến lịch kết thúc lúc 16:00; một kết quả còn chờ phát hành và một khoản bên thứ ba còn chờ đối chiếu.
- Nhân viên đề nghị để lịch ở `ARRIVED` cho tới khi tiền về và kết quả được giao.

Hãy nêu trạng thái lịch theo mô hình bài học; chỉ ra hai hàng công việc cần theo dõi riêng, quyền truy cập của người phụ trách và vì sao không nên dùng lịch hẹn làm sổ công nợ hoặc sổ giao kết quả.

Bổ sung dữ kiện độc lập cho ca này: giá trị dịch vụ còn hiệu lực là 900.000 đồng, phân bổ người bệnh 350.000 đồng và bên thứ ba 550.000 đồng. Người bệnh đã nộp 450.000 đồng, trong đó 100.000 đồng thuộc dịch vụ bổ sung bị hủy trước thực hiện; khoản giảm phải thu đã được duyệt, hoàn chưa thực chi và bên thứ ba chưa trả. Giả định các điều kiện điều phối khác đều đủ để đóng lịch lúc 16:00.

**Đầu ra:** một bảng trạng thái lúc 16:00 và bảng bàn giao gồm ba việc: phát hành/giao kết quả, thu/đối chiếu bên thứ ba, thực chi hoàn. Ghi người phụ trách và dữ liệu tối thiểu được xem; tính tiền còn giữ sau khi hoàn 100.000 đồng, nghĩa vụ từng bên và khoản vẫn chưa thu. Viết hai tiêu chí nghiệm thu bảo đảm hoàn tiền hoặc điều chỉnh kết quả sau đó không mở lại lịch.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng đúng phải giữ riêng: dự kiến 10:00–10:30; có mặt 09:52; ghi nhận 09:54; mở lượt 09:57; bắt đầu phục vụ 10:08; kết thúc thực tế 10:38. Sau ghi đến là `ARRIVED`; lúc bắt đầu vẫn `ARRIVED` trong mô hình lịch, còn lượt theo dõi phục vụ; lúc 10:38 đủ điều kiện thì `COMPLETED`. Chờ từ có mặt là 16 phút, từ mở lượt là 11 phút. Hai số đo hai khoảng khác nhau nên phải công bố định nghĩa. Giữ dự kiến 10:30 để thấy chênh 8 phút kết thúc; không tự kết luận chênh này chính là thời gian chờ.

**Bài 2.** Tại 14:10, giữ chỗ đã hết hiệu lực theo quy tắc `xử lý < hạn`, dù trạng thái lưu có thể đang chờ tác vụ đổi sang `EXPIRED`. Phản hồi 14:09 là ý định của người bệnh, chưa phải cơ sở chấp nhận xác nhận. Từ chối kéo dài hạn hồi tố thành 14:15 để hồi sinh cam kết và không gửi “đã xác nhận”. Nhật ký gồm tạo giữ, hạn hiệu lực 14:10, phản hồi 14:09, lần xác nhận bị từ chối với thời gian xử lý, tác vụ ghi hết hạn với `recorded_at`, tác nhân và lý do; ghi thêm lần đề nghị sửa hạn bị từ chối nếu phát sinh. Nhân viên đặt lịch/điều phối có quyền thấy “hết hạn, cần chọn lại”, không phải “xác nhận thành công”. Yêu cầu khác đã giữ chỗ hợp lệ từ 14:10:01 không bị lấy chỗ. Nếu tìm giờ mới, kiểm tra lại năng lực, trùng lịch, định danh, điều kiện hành chính và quyền; tạo bản mới liên kết yêu cầu cũ, giữ bản hết hạn, không chuyển trực tiếp tiền/dịch vụ nếu chưa có quy tắc.

**Bài 3.** Bốn tiêu chí:

1. Given mã `REQ-411-ARR` đã thành công, When gửi lại cùng nội dung và đúng danh tính/phạm vi được phép, Then trả kết quả đã ghi trước đó, không chạy chuyển từ v7 lần nữa, không tăng v9 và không tạo lượt mới. Việc nhận ra lệnh lặp hợp lệ không được biến thành lỗi phiên bản cũ giả; giao diện có thể tải lại bản hiện hành v9.
2. Given mã cũ đã gắn nội dung sự kiện đến, When dùng lại mã với nội dung thay đổi, Then từ chối xung đột mã yêu cầu, giữ nguyên bản ghi; không coi đây là thử lại hợp lệ.
3. Given bản hiện hành v9, When một yêu cầu mới hợp lệ về quyền nhưng mang phiên bản v7, Then từ chối xung đột, yêu cầu tải lại và quyết định lại; không ghi đè hay tăng phiên bản.
4. Given tài khoản chỉ có quyền xem, When gửi lệnh đóng lịch, Then từ chối vì ngoài quyền, không đổi `ARRIVED`, không tăng phiên bản hay tạo lượt. Ngay cả tài khoản đủ quyền vẫn cần bằng chứng đóng. Có thể lưu nhật ký truy cập/thao tác bị từ chối với dữ liệu tối thiểu; đó không phải sự kiện `ARRIVED → COMPLETED` thành công.

**Bài 4.** Lúc 16:00 lịch là `COMPLETED` vì điều phối đã đủ điều kiện; không treo `ARRIVED` chờ hậu kỳ. Bảng bàn giao tối thiểu: (a) đơn vị phát hành/nhân sự giao có quyền theo dõi bản kết quả và người nhận hợp lệ; (b) nhân sự công nợ xem khoản 550.000 đồng, bên chịu và chứng từ cần đối chiếu, không mặc định xem toàn bộ nội dung kết quả; (c) người duyệt hoàn/thu ngân xem khoản giảm 100.000 đồng, chứng từ thu và yêu cầu hoàn phù hợp, đóng khi có thực chi hợp lệ. Người bệnh chịu 350.000 đồng; bên thứ ba chịu 550.000 đồng; tổng nghĩa vụ còn hiệu lực là 900.000 đồng. Trước thực chi đang giữ 450.000 đồng và còn nghĩa vụ hoàn 100.000 đồng; sau hoàn giữ `450.000 − 100.000 = 350.000 đồng`, bên thứ ba còn phải thu 550.000 đồng. Hai tiêu chí: Given lịch đã kết thúc và hoàn được duyệt, When thực chi một lần hợp lệ, Then cập nhật giao dịch/số dư, lịch vẫn kết thúc; Given bản kết quả cũ đã phát hành, When bản thay thế được duyệt phát hành, Then giữ nguồn gốc và việc giao lại theo quyền, không mở lại lịch. Mỗi lần thử lại chỉ có một hiệu lực nghiệp vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giữ chỗ hết hiệu lực dù tác vụ nền chưa kịp ghi `EXPIRED`?
2. Lỗi gửi thông báo có làm mất một xác nhận đã thành công không? Cần theo dõi gì thay thế?
3. `arrived_at`, thời gian mở lượt và bắt đầu phục vụ trả lời ba câu hỏi khác nhau nào?
4. Vì sao thêm mã lượt có thể tăng phiên bản dù trạng thái lịch không đổi?
5. Khi đã ghi vắng rồi người bệnh mới đến, vì sao không dùng nút đến thông thường để ghi đè?
6. “Đã phát hành kết quả”, “đã giao kết quả” và “lịch kết thúc” khác nhau ở bằng chứng nào?
7. Quyền xem lịch có đủ để đọc nội dung kết quả hoặc phê duyệt hoàn tiền không, và vì sao?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Hạn là điều kiện hiệu lực nghiệp vụ được kiểm tra theo thời gian hiện hành; tác vụ nền chỉ ghi nhận trạng thái lưu. Nếu chờ tác vụ mới áp dụng hạn thì hệ thống có thể xác nhận chỗ đã được cấp cho người khác.
2. Không trong mô hình bài học: cơ sở đã chấp nhận cam kết. Theo dõi mã thông báo, lỗi gửi, số lần thử và công việc gửi lại riêng để không tạo xác nhận thứ hai hay giải phóng chỗ nhầm.
3. `arrived_at` trả lời khi nào người bệnh có mặt; mở lượt trả lời khi nào cơ sở tạo đối tượng tiếp nhận; bắt đầu phục vụ trả lời khi nào phần xử lý thực tế bắt đầu. Các mốc có thể khác nhau nên không thay thế nhau khi tính chờ.
4. Phiên bản phản ánh mọi thay đổi bản ghi được quản lý, không chỉ chuyển trạng thái. Thêm liên kết là thay đổi cần chống ghi đè; gửi lặp cùng thao tác đã thành công không phải một thay đổi mới.
5. Kết luận vắng đã có lịch sử và có thể đã giải phóng năng lực. Cần kiểm tra nguồn lực, quyền và nhánh tiếp nhận muộn hoặc hiệu chỉnh sai sót; không được xóa căn cứ của quyết định trước hay lấn chỗ khác.
6. Phát hành cần bản hợp lệ được người có quyền duyệt; giao cần bằng chứng chuyển/nhận đúng người theo quyền; kết thúc lịch cần điều kiện đóng phần điều phối. Một trạng thái không chứng minh hai trạng thái còn lại.
7. Không. Mỗi đối tượng và hành động cần quyền riêng theo vai trò, cơ sở và phạm vi ủy quyền. Lịch phục vụ điều phối không tạo nhu cầu đọc toàn bộ kết quả hay quyền quyết định tiền.

</details>

## Checklist trước khi xuất bản

- [ ] Từ điển bảy trạng thái chỉ nói về lịch; không trộn trạng thái hồ sơ, lượt, yêu cầu, kết quả và tài chính.
- [ ] Mỗi nhánh chuyển có trạng thái nguồn, điều kiện, tác nhân có quyền theo cơ sở, thời gian và bằng chứng lưu vết.
- [ ] Kiểm thử trước hạn, đúng hạn và sau hạn; tác vụ hết hạn chậm không làm giữ chỗ tiếp tục có hiệu lực.
- [ ] Kiểm thử hai yêu cầu giữ chỗ cuối và hai lệnh cùng phiên bản; không tạo hai cam kết vượt sức chứa.
- [ ] Gửi lại cùng mã/cùng nội dung trả kết quả cũ; mã cũ/nội dung khác và yêu cầu mới/phiên bản cũ bị xử lý đúng.
- [ ] Tách giờ dự kiến, có mặt, ghi nhận, mở lượt, bắt đầu và kết thúc; chỉ số chờ công bố rõ hai đầu mốc.
- [ ] Có nhánh đến sớm/muộn, ghi vắng nhầm và rời trước phục vụ; không xóa lịch sử hoặc giả lập đã phục vụ.
- [ ] Đóng lịch chỉ khi đủ điều kiện điều phối; kết quả, giao lại, công nợ và hoàn tiền vẫn có hàng việc/người phụ trách riêng.
- [ ] Tiền người bệnh chịu, bên bảo hiểm chịu, tiền thực thu và hoàn chờ chi được đối chiếu riêng, không suy ra tất toán từ lịch.
- [ ] Tài khoản xem lịch, tích hợp và người đại diện bị chặn thao tác/nội dung ngoài quyền; nhật ký cũng được hạn chế truy cập.
- [ ] Ca FAC-A và các nhánh kiểm thử giữ nguyên mã, múi giờ, mốc thời gian, phiên bản, số tiền; không cộng dữ kiện các bài độc lập.
- [ ] Ánh xạ FHIR nêu rõ phiên bản và ngữ nghĩa; không gán trực tiếp mã nội bộ hoặc đồng nhất `COMPLETED` với `fulfilled`.

## Kết luận

Vòng đời lịch hẹn cần phản ánh cam kết điều phối có thời hạn và có bằng chứng: **giữ chỗ không phải xác nhận; xác nhận không phải đã đến; đã đến không phải đã phục vụ; kết thúc lịch không phải đã trả kết quả hoặc tất toán**. Mỗi lần chuyển phải có điều kiện, chủ thể có quyền, thời gian rõ nghĩa và lưu vết. Khi các ranh giới này được giữ đúng, xử lý trùng lịch, đổi lịch, sự cố đồng bộ, hủy dịch vụ đã thu tiền và điều chỉnh kết quả sẽ không làm lẫn trách nhiệm giữa các phần của hệ thống.

## Tài liệu tham khảo

Các nguồn chính thức sau dùng để đối chiếu ngữ nghĩa và thiết kế tích hợp, không biến chính sách FAC-A hay số tiền giả lập thành quy định chung. Bộ mã nội bộ và ma trận quyền trong bài vẫn cần được cơ sở phê duyệt khi triển khai.

1. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html)  
   Tra cứu phạm vi lịch hẹn, quy trình yêu cầu/phản hồi, kiểm tra khả dụng và quan hệ với lượt; việc thấy chỗ trống không bảo đảm mọi điều kiện đặt đã đủ.
2. [HL7 FHIR R4 — AppointmentStatus](https://hl7.org/fhir/R4/codesystem-appointmentstatus.html)  
   Tra cứu ý nghĩa các mã `booked`, `arrived`, `fulfilled`, `cancelled`, `noshow`; dùng khi lập ánh xạ, không sao chép tên mã theo nghĩa tiếng Việt.
3. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html)  
   Tra cứu ranh giới thông tin lượt với lịch hẹn, liên kết hai đối tượng và lý do sự kiện đến không đồng nghĩa bắt đầu phục vụ.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html)  
   Tra cứu tác nhân, thời gian, kết quả thao tác và kiểm soát truy cập nhật ký an toàn; đây là nguồn bổ trợ, không thay cho thiết kế nhật ký chuyển trạng thái nghiệp vụ của cơ sở.
