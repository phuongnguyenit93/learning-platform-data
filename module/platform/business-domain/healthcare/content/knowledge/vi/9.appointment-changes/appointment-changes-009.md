# Dời lịch nối tiếp khi một dịch vụ trong chuỗi bị chậm

> **Trọng tâm bài học:** Tính lại từng lịch phụ thuộc theo mốc bàn giao và khung tài nguyên khả dụng, vì B và C có thể phải dời những khoảng khác nhau. **Nguyên tắc cốt lõi:** Chỉ chốt đúng phạm vi, phiên bản và chấp thuận còn hiệu lực; việc đã đổi giờ không thay thế bằng chứng bàn giao, kết quả áp dụng từng phần hoặc đối soát tiền.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt hồ sơ người bệnh, lịch thành phần, chuỗi, lượt thực tế, yêu cầu dịch vụ và kết quả trong một yêu cầu dời lịch.
- Tính giờ mới của ít nhất hai đầu việc nối tiếp, tách đệm bắt buộc khỏi chờ tài nguyên và tính đúng độ trễ toàn chuỗi.
- Xác định lịch nào thực sự bị ảnh hưởng, thay vì dời mọi lịch có cùng người bệnh.
- Thiết kế điều kiện chốt kiểm tra phiên bản cơ sở, phiên bản phương án, thời hạn giữ chỗ và phạm vi chấp thuận.
- Xử lý cập nhật một phần hoặc chưa biết kết quả mà không đặt trùng, ghi đè hay bù trừ thiếu kiểm tra.
- Lập bảng đối soát lịch, bàn giao, thông báo và phân bổ viện phí, phân biệt khoản phải hoàn với tiền đã hoàn.

## 1. Bài toán điều phối và giới hạn áp dụng

Trong chương **Thay đổi lịch** của miền nghiệp vụ y tế, một lần chậm có thể làm nhiều lịch phía sau không còn khả thi. Nếu điều phối viên chỉ sửa giờ của dịch vụ đang chậm, người bệnh có thể được hướng dẫn đến một điểm phục vụ chưa sẵn sàng. Nếu cộng cùng một số phút cho tất cả lịch, hệ thống có thể đặt vào ca đã đầy hoặc kéo theo những lịch vốn không bị ảnh hưởng.

Bài học tập trung vào cách BA mô tả chuỗi phụ thuộc, tính lại khả năng đặt chỗ, xin chấp thuận cho phương án thay đổi, xử lý khi chỉ một phần chuỗi được xác nhận và đối soát sau cập nhật. Kiến thức BA nền tảng được xem là đã học ở module BUSINESS_ANALYSIS.

> **Ranh giới nghiệp vụ:** A, B, C trong bài là ba mã đầu việc vận hành giả lập, không đại diện cho một trình tự chăm sóc hay một dịch vụ y tế cụ thể. Mọi giờ, khoảng chờ, độ dài khối đặt chỗ và số tiền đều là dữ liệu học tập tự đặt. Không dùng chúng để xác định trình tự, thời lượng, mức ưu tiên chuyên môn, chẩn đoán hay điều trị. Quy tắc thật phải do đơn vị có thẩm quyền cung cấp; BA và bộ máy xếp lịch không tự tạo hoặc bỏ quy tắc chuyên môn.

Kết quả mong muốn là một **phương án lịch khả thi và có dấu vết chấp thuận**, thay vì một bảng giờ trông có vẻ liền mạch nhưng chưa có tài nguyên bảo đảm.

## 2. Phân biệt các đối tượng trước khi thay đổi

| Đối tượng | Vai trò trong ca dời lịch | Điều không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Định danh đúng người nhận lịch; ca mẫu dùng `NB-G009` | Hai hồ sơ gần giống không tự động là một người |
| Lịch hẹn thành phần | Giữ chỗ cho A, B hoặc C với giờ, nơi, tài nguyên và phiên bản xác định | Dời giờ không chứng minh dịch vụ đã thực hiện |
| Chuỗi lịch | Liên kết các lịch thành phần bằng `chain_id` và các quan hệ phụ thuộc | Một mã chuỗi không thay thế mã lịch từng phần |
| Lượt khám/lượt tiếp nhận | Theo dõi hoạt động đã tiếp nhận hoặc đang diễn ra, nếu cơ sở có mô hình này | Dời lịch không mặc nhiên tạo lượt mới hoặc hoàn tất lượt cũ |
| Chỉ định/yêu cầu dịch vụ | Thể hiện yêu cầu đã được người có thẩm quyền lập | Điều phối viên không tự sửa nội dung để tìm được giờ trống |
| Kết quả | Đầu ra gắn với lần thực hiện và phiên bản kết quả | Lịch mới không được nhận nhầm kết quả cũ thành kết quả mới |
| Khoản phải thu, thu tiền, hoàn tiền | Theo dõi trách nhiệm thanh toán và dòng tiền độc lập | Hủy chỗ không đồng nghĩa đã hủy khoản thu hoặc đã hoàn tiền |

FHIR R4 mô tả Appointment là việc đặt một sự kiện tại thời điểm cụ thể và có thể dẫn tới một hoặc nhiều Encounter. Vì vậy, khi đối chiếu mô hình, cần giữ ranh giới giữa đặt lịch và diễn biến lượt thực tế. Bài này dùng thêm đối tượng chuỗi và phương án điều phối riêng, không coi chúng là các tài nguyên FHIR có sẵn. [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html).

Một định danh tối thiểu trong bài mẫu:

```text
person_ref       = NB-G009
chain_id         = CH-G009
appointment_refs = LH-G009-A, LH-G009-B, LH-G009-C
change_id        = DC-G009-01
base_chain_ver   = 7
proposal_ver     = 1
schedule_date    = D0 (ngày vận hành giả lập, cùng múi giờ UTC+07:00)
```

Mọi mốc giờ dưới đây đều thuộc D0. Với dữ liệu thật, phải lưu ngày, múi giờ, nguồn phát sinh và thời điểm cập nhật; không ghép các giờ trần từ hai ngày khác nhau.

## 3. Mô hình phụ thuộc cần diễn đạt được điều gì?

### 3.1. Phụ thuộc có nguồn và có phạm vi

Mỗi quan hệ cần có ít nhất:

- Đầu việc trước và đầu việc sau.
- Điều kiện bàn giao được phép sử dụng để xếp lịch và điều kiện để bắt đầu thực tế.
- Khoảng đệm điều phối tối thiểu, nếu có, do chủ quy trình cung cấp.
- Giới hạn khoảng cách tối đa hoặc cùng ngày, nếu có; không mặc định rằng chờ lâu bao nhiêu cũng được.
- Người/vai trò sở hữu quy tắc, phiên bản, thời gian hiệu lực và quyền phê duyệt ngoại lệ.
- Quan hệ bắt buộc hay có thể thay phương án sau khi được chấp thuận.

Trong bài mẫu, chủ quy trình vận hành đã phê duyệt hai quy tắc giả lập: B chỉ được bắt đầu sau khi A bàn giao xong và có ít nhất 10 phút đệm hành chính; C tương tự sau B với 5 phút đệm. Các số này chỉ mô phỏng việc điều phối tài nguyên và bàn giao thông tin.

```mermaid
flowchart LR
    E["Sự kiện chậm được xác minh"] --> A["A: đầu việc vận hành giả lập"]
    A -->|"Bàn giao xác nhận + đệm 10 phút"| B["B: đầu việc vận hành giả lập"]
    B -->|"Bàn giao xác nhận + đệm 5 phút"| C["C: đầu việc vận hành giả lập"]
    B -->|"Giờ đề xuất"| V["Kiểm tra xung đột người và tài nguyên"]
    C -->|"Giờ đề xuất"| V
    Q["Q: lịch độc lập"] -->|"Chỉ đưa vào phạm vi khi có xung đột"| V
```

Q có thể cùng người bệnh nhưng không có cạnh phụ thuộc trong ca này. Q chỉ vào danh sách đánh giá khi lịch mới của A/B/C gây xung đột về thời gian, người tham gia hoặc tài nguyên. Không tự dịch Q chỉ vì cùng mã hồ sơ.

Trong chuỗi có nhánh hoặc nhiều tiền nhiệm, cần xét tất cả điều kiện đầu vào. Nếu đồ thị có vòng phụ thuộc hoặc thiếu quy tắc bàn giao, trả về người sở hữu quy trình để làm rõ, không thử phá vòng bằng cách bỏ một cạnh.

### 3.2. Phân biệt ba loại thời điểm

| Loại thời điểm | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Giờ đã xác nhận | Cam kết lịch đang có hiệu lực | Là mốc gốc để so sánh và thông báo thay đổi |
| Giờ dự báo | Ước tính mới nhất từ đơn vị đang thực hiện | Dùng lập phương án, kèm nguồn và độ mới |
| Giờ thực tế | Dữ kiện đã xảy ra, có người/hệ thống xác nhận | Dùng xác nhận bàn giao, không ghi đè bằng dự báo |

“Dự kiến A xong lúc 09:45” không có nghĩa A đã xong. B có thể được đặt chỗ ở thời điểm dựa trên dự báo đã được các bên chấp thuận, nhưng quyền bắt đầu vẫn bị chặn cho tới khi có bằng chứng hoàn tất bàn giao. Nếu dự báo thay đổi tiếp, phương án phải được đánh giá lại.

## 4. Tính lại lịch: không cộng cùng một độ trễ

Đối với một đầu việc chưa bắt đầu, mô hình tính thử của bài dùng:

```text
moc_som_nhat(j) = max(
    moc_nguoi_tham_gia_co_the_den,
    moc_don_vi_co_the_tiep_nhan,
    max(ket_thuc_du_bao_hoac_thuc_te(i) + dem(i,j))
        với mọi i là tiền nhiệm của j
)

gio_moi(j) = khung_trong_hop_le_dau_tien(
    tu_moc = moc_som_nhat(j),
    du_khoi_dat_cho = khoi_van_hanh(j),
    du_tai_nguyen_bat_buoc = co,
    khong_xung_dot_nguoi_tham_gia = co,
    trong_gioi_han_da_chap_thuan = co
)
```

Đây là mô hình thiết kế điều phối cho bài tập, không phải thuật toán lâm sàng hay yêu cầu bắt buộc từ FHIR. “Khối vận hành” chỉ là độ dài giữ tài nguyên giả lập. Trong hệ thống thật, không tự suy độ dài từ các ví dụ hoặc thay đổi nó để nhét vào chỗ trống.

Các điểm phải kiểm tra:

1. Khung trống đủ dài và có đủ mọi tài nguyên đồng thời, không chỉ phòng hoặc một lịch cá nhân.
2. Người tham gia không bị đặt hai nơi cùng lúc; nếu có dữ liệu di chuyển do đơn vị cung cấp, dùng đúng dữ liệu đó.
3. Tài nguyên thay thế phải nằm trong danh sách tương đương đã được phê duyệt. Tên gần giống không chứng minh thay được.
4. Khung có sẵn khi tìm kiếm chưa chắc còn khi xác nhận; cần kiểm tra phiên bản và quyền sử dụng lúc chốt.
5. Không lùi giờ thực tế của đầu việc đã bắt đầu hoặc đã hoàn tất để làm đẹp chuỗi.
6. Nếu không tìm được lịch trong giới hạn, trả trạng thái chưa xếp được, không tự bỏ giới hạn hoặc chuyển ngày.

FHIR R4 Schedule dùng để biểu diễn các khung có thể đặt cho tài nguyên; việc đặt nhiều tài nguyên có thể cần kiểm tra nhiều Schedule. Slot biểu diễn khoảng rảnh/bận và có các trạng thái như `free`, `busy`, `busy-tentative`, `busy-unavailable`. Bài mẫu quy định công suất từng tài nguyên là một; đó là cấu hình giả lập, không phải giới hạn chung của Slot. [HL7 FHIR R4 Schedule](https://hl7.org/fhir/R4/schedule.html), [HL7 FHIR R4 Slot](https://hl7.org/fhir/R4/slot.html).

## 5. Trạng thái phương án, chấp thuận và quyền hạn

### 5.1. Không trộn ba lớp trạng thái

Ba lớp cần quản lý riêng:

- **Phương án thay đổi:** phát hiện ảnh hưởng, đang tính, chờ chấp thuận, đang áp dụng, áp dụng một phần, đã đối soát hoặc bị từ chối.
- **Lịch thành phần:** trạng thái lịch của từng A/B/C theo mô hình cơ sở sử dụng.
- **Thực hiện/bàn giao:** chưa bắt đầu, đang xử lý, đã bàn giao hoặc có ngoại lệ cần xử lý.

Các tên trạng thái phương án ở đây là nhãn thiết kế nội bộ. Không gửi `APPLIED_PARTIAL` như thể đây là mã Appointment chuẩn. FHIR R4 có trạng thái lịch và trạng thái tham gia riêng; AppointmentResponse có thể mang phản hồi chấp nhận, từ chối hoặc đề nghị thời điểm khác. Phải tổng hợp đủ phản hồi cần thiết, không dùng một phản hồi chấp thuận để kết luận toàn chuỗi đã được xác nhận. [HL7 FHIR R4 AppointmentResponse](https://hl7.org/fhir/R4/appointmentresponse.html).

### 5.2. Ma trận trách nhiệm tối thiểu

| Vai trò | Được làm trong ca dời lịch | Không tự được làm |
|---|---|---|
| Đơn vị A | Báo chậm, cập nhật dự báo, xác nhận bàn giao thực tế | Chốt thay lịch B/C ngoài quyền được giao |
| Điều phối viên | Xem thông tin cần thiết, lập phương án, xin chấp thuận, theo dõi ngoại lệ | Bỏ phụ thuộc, sửa yêu cầu dịch vụ hoặc tự chấp nhận thay người bệnh |
| Chủ tài nguyên B/C | Xác nhận khả năng tiếp nhận và tài nguyên thuộc quyền | Tự quyết thay đổi phạm vi yêu cầu hoặc trách nhiệm chi trả |
| Người bệnh/người đại diện đã xác minh | Chấp thuận giờ, địa điểm và phần phương án liên quan trong phạm vi đại diện | Phản hồi thay người khác chỉ vì biết mã hồ sơ |
| Chủ quy trình có thẩm quyền | Duyệt ngoại lệ hoặc phương án thay thế trong phạm vi được giao | Phê duyệt ngoài phạm vi thẩm quyền được cấu hình |
| Thu ngân/đối soát | Kiểm tra thay đổi khoản thu, công nợ, hoàn tiền nếu phát sinh | Ghi nhận hoàn tiền chỉ vì hệ thống lịch đã hủy chỗ |
| Hệ thống điều phối | Tính gợi ý, giữ chỗ có hạn, chặn xung đột và ghi lịch sử | Tự đổi thứ tự có ràng buộc hoặc tự diễn giải quy tắc chuyên môn |

Chấp thuận phải gắn với **đúng phiên bản phương án**: thành phần nào thay đổi, giờ mới, địa điểm, tài nguyên, phạm vi xử lý một phần, tác động chi phí nếu có và thời hạn giữ chỗ. Nếu phương án sửa từ 10:40 sang 11:10, phản hồi cho phương án cũ không còn đủ để chốt giờ mới.

Đây là chấp thuận lịch vận hành, không thay thế các thủ tục đồng ý chuyên môn hoặc pháp lý khác.

## 6. Quy trình dời lịch nối tiếp

### Bước 1. Tiếp nhận sự kiện chậm

Nhận `event_id`, lịch A, nguồn báo, thời điểm báo, giờ dự báo mới, lý do vận hành được phép chia sẻ và mức độ xác nhận. Phát hiện sự kiện lặp bằng khóa sự kiện, không lập thêm yêu cầu thay đổi giống hệt.

Nếu nguồn không đủ tin cậy hoặc thiếu giờ dự báo, điều phối viên ghi nhận “chưa có mốc đáng tin cậy”, giao đơn vị A xác nhận và thông báo tình trạng đang kiểm tra. Không tạo giờ hứa chắc bằng cách lấy trung bình tùy ý.

### Bước 2. Xác định phạm vi ảnh hưởng

Duyệt từ A sang các đầu việc phụ thuộc chưa hoàn tất; thêm các xung đột mới do thay thời gian, bao gồm lịch khác của cùng người. Gắn lý do vì sao từng lịch bị ảnh hưởng. Giữ nguyên mọi dữ kiện thực tế đã phát sinh.

Nếu phát hiện hồ sơ trùng, không gộp ngay trong luồng dời lịch. Khóa việc tự động chốt đối với phần chưa xác minh, chuyển đối soát định danh cho người có quyền và giữ liên kết lịch sử sau khi có quyết định gộp. Không xóa lịch hoặc kết quả của hồ sơ cũ để loại xung đột giả.

### Bước 3. Lập phương án và giữ chỗ tạm

Tính từ đầu việc trước sang sau, theo đúng các quan hệ đã được phê duyệt. Phương án cần cho thấy:

- Bảng trước/sau, độ chậm của từng thành phần và giờ kết thúc toàn chuỗi.
- Các khoảng đệm tối thiểu và phần chờ thêm do tài nguyên không rảnh.
- Những thành phần chưa xếp được, lý do và người xử lý tiếp.
- Giới hạn của người tham gia, thời gian giữ chỗ và điều kiện làm phương án mất hiệu lực.
- Ảnh hưởng tài chính, nếu có, được xác minh riêng.

Giữ chỗ tạm có chủ sở hữu và hạn hết hiệu lực. Không giữ vô thời hạn nhiều phương án, không hiển thị giữ tạm như lịch đã xác nhận. Lịch cũ không bị xóa chỉ vì đã tạo một bản đề xuất; nếu giờ cũ không còn khả thi thì phải hiển thị cảnh báo rõ để tránh tiếp tục hướng dẫn theo giờ đó.

### Bước 4. Xin chấp thuận đúng phạm vi

Đơn vị nhận xác nhận tài nguyên; người bệnh/người đại diện xác nhận thời gian có thể tham dự; người có thẩm quyền duyệt ngoại lệ nếu cần. Khi một bên đề nghị sửa, tạo phiên bản phương án mới và đánh giá lại mọi xác nhận bị ảnh hưởng.

Không tự chuyển sang cơ sở khác, đổi thứ tự hoặc tách ngày chỉ vì tìm thấy chỗ trống. Chỉ xem xét những lựa chọn này sau khi xác định chúng được phép và đã có đủ chấp thuận tương ứng.

### Bước 5. Áp dụng với kiểm soát đồng thời

Trước khi chốt, kiểm tra lại phiên bản chuỗi, lịch từng phần, hiệu lực giữ chỗ, khả năng tài nguyên và tính hợp lệ của các phản hồi. Chỉ chuyển giữ tạm thành đặt chắc khi các điều kiện chốt đã đủ.

Nếu các cập nhật cùng một hệ thống hỗ trợ giao dịch nguyên khối, chốt toàn bộ phạm vi đã duyệt hoặc không chốt phạm vi đó. Nếu phải qua nhiều hệ thống, theo dõi kết quả từng thành phần. Không giả định nhận được phản hồi thành công của B là C cũng thành công.

Lịch cũ được giải phóng có kiểm soát sau khi xác nhận được trạng thái đích cần thiết. Thông báo cho người tham gia chỉ dựa trên trạng thái đã kiểm chứng. Khi có hai lịch hiệu lực do cập nhật dở dang, gắn ngoại lệ để xử lý ngay, không im lặng để hai nơi cùng coi mình đang giữ chỗ.

### Bước 6. Theo dõi thực tế và đối soát

Sau áp dụng, tiếp tục kiểm tra tín hiệu bàn giao A, rồi B theo quy tắc của chuỗi. Nếu thời điểm thực tế khiến phương án mất khả thi, tạo lần đánh giá mới và liên kết với yêu cầu thay đổi ban đầu; không ghi lại dự báo cũ thành sự thật.

Đối soát lịch, tài nguyên, thông báo, dữ liệu thực hiện và phần thu phí. Chỉ kết thúc công việc khi mọi thành phần có kết quả rõ hoặc còn một ngoại lệ được giao đích danh, có hạn xử lý. Một phương án mới được ghi xong chưa phải toàn bộ chuỗi dịch vụ đã hoàn thành.

## 7. Sản phẩm mẫu: A chậm, B và C chịu độ trễ khác nhau

### 7.1. Dữ liệu đầu vào

Ca `CH-G009` có ba đầu việc vận hành giả lập; mỗi đầu việc dùng một tài nguyên riêng, công suất một. Độ dài giữ chỗ A/B/C lần lượt là 20/15/10 phút. Người tham gia đã nêu giới hạn kết thúc không muộn hơn 11:00. Không có giới hạn khoảng chờ tối đa khác trong bộ dữ liệu này; nếu vận hành thật có giới hạn thì phải bổ sung trước khi dùng.

| Thành phần | Lịch gốc đã xác nhận | Ràng buộc nối tiếp |
|---|---|---|
| A | 09:00–09:20 | Đầu chuỗi |
| B | 09:30–09:45 | Sau bàn giao A ít nhất 10 phút đệm vận hành |
| C | 09:50–10:00 | Sau bàn giao B ít nhất 5 phút đệm vận hành |

Lúc 09:25, đơn vị A xác nhận bắt đầu xử lý và báo dự kiến bàn giao lúc 09:45. Đây là sự kiện vận hành giả lập; chưa có xác nhận A hoàn tất. Các khung cần xét:

| Tài nguyên | Khung | Tình trạng tại lúc lập phương án |
|---|---|---|
| B | 09:55–10:10 | Đã có lịch khác, không được chiếm |
| B | 10:10–10:25 | Trống đủ 15 phút |
| C | 10:30–10:40 | Không khả dụng do lịch khác |
| C | 10:40–10:50 | Trống đủ 10 phút |

### 7.2. Tính và giải thích phương án

- B sớm nhất theo dự báo phụ thuộc là 09:45 + 10 phút = **09:55**. Khung này bận, nên đề xuất B **10:10–10:25**.
- C sớm nhất theo B được đề xuất là 10:25 + 5 phút = **10:30**. Khung này không khả dụng, nên đề xuất C **10:40–10:50**.
- Giờ kết thúc đề xuất 10:50 nằm trong giới hạn 11:00. Vẫn cần xác nhận tài nguyên, người tham gia, giữ chỗ và phiên bản; phép tính không tự trở thành đặt chỗ.

| Thành phần | Phương án mới | Dịch giờ bắt đầu so với gốc | Căn cứ |
|---|---|---:|---|
| A | Thực tế bắt đầu 09:25; dự báo xong 09:45 | 25 phút | Nguồn báo từ A |
| B | 10:10–10:25 | 40 phút | Phụ thuộc A, rồi chờ khung B trống |
| C | 10:40–10:50 | 50 phút | Phụ thuộc B, rồi chờ khung C trống |

Hai phép dời cần kiểm riêng là **B: 10:10 − 09:30 = 40 phút** và **C: 10:40 − 09:50 = 50 phút**. Không dùng độ trễ của B thay cho C.

Khoảng cách A kết thúc dự báo tới B bắt đầu là 25 phút: 10 phút đệm bắt buộc của bài + 15 phút chờ tài nguyên. Khoảng cách B kết thúc tới C bắt đầu là 15 phút: 5 phút đệm + 10 phút chờ tài nguyên. Chuỗi kết thúc muộn hơn gốc **50 phút**, gồm 25 phút chậm ở A và 25 phút chờ thêm do khả năng tài nguyên. Không cộng độ trễ 25 + 40 + 50 thành độ trễ toàn chuỗi.

Nếu chỉ dịch mọi lịch 25 phút, B sẽ thành 09:55–10:10, đúng khung đang bị lịch khác chiếm. C thành 10:15–10:25 cũng không đáp ứng phương án B khả thi. Đây là lỗi “dịch đồng loạt” cần phát hiện bằng kiểm thử.

### 7.3. Chấp thuận, áp dụng và bàn giao

Phương án `DC-G009-01/p1` được giữ tạm đến 09:40 trong dữ liệu mẫu. Trước 09:40, B và C xác nhận tài nguyên, người tham gia chấp thuận giờ mới, điều phối viên chốt bằng phiên bản cơ sở còn hợp lệ và kiểm tra kết quả từng lịch.

Thông báo sau chốt cần ghi đúng B 10:10 và C 10:40, địa điểm tương ứng, kênh liên hệ khi có thay đổi tiếp và việc đây là lịch đã xác nhận dựa trên dự báo A hiện có. Không thông báo “A đã hoàn tất” lúc mới có dự báo.

Đến 09:45, nếu A xác nhận bàn giao, điều kiện tiền nhiệm được ghi nhận. Nếu A chưa bàn giao và mốc mới phá vỡ điều kiện của B, chặn hướng dẫn bắt đầu B, tính lại phần bị ảnh hưởng và xin chấp thuận cho phương án thay đổi tiếp. Không tự rút khoảng đệm để giữ giờ hẹn.

### 7.4. Điều kiện nghiệm thu ca chính

1. B không chiếm khung 09:55 đang bận, C không chiếm khung 10:30 không khả dụng.
2. Lịch mới đúng chuỗi, đủ khối giữ chỗ và không trùng người tham gia.
3. Hai khoảng cách 25 và 15 phút được kiểm chứng; người dùng thấy riêng phần đệm và phần chờ tài nguyên.
4. Mọi phản hồi cần thiết gắn với cùng phiên bản phương án và còn hiệu lực khi chốt.
5. Không tạo thêm yêu cầu dịch vụ, kết quả hay khoản thu chỉ vì dời giờ.
6. Bằng chứng bàn giao thực tế độc lập với việc lịch đã được chốt.
7. Các lịch gốc và lịch mới có dấu vết trước/sau; trạng thái tài nguyên và nội dung thông báo khớp nhau.

### 7.5. Bộ đầu ra bàn giao và lý do thiết kế

Để hoàn tất nhánh thành công của ca mẫu, giả định bổ sung: trước 09:40 mọi chấp thuận cho p1 đều hợp lệ, kiểm tra phiên bản cơ sở 7 thành công, B/C cập nhật đúng và giữ chỗ cũ được xử lý hết. Sau đó A thực tế bàn giao 09:45, B bàn giao 10:25, C kết thúc đầu việc vận hành 10:50; các đơn vị xác nhận các mốc này riêng. Đây là dữ kiện giả lập để minh họa đóng ca, không biến giờ dự báo thành dữ kiện thực tế bằng phép gán.

| Đầu ra | Nội dung hoàn chỉnh của nhánh thành công |
|---|---|
| Phương án có phiên bản | `DC-G009-01/p1`, `CH-G009`, `NB-G009`; cơ sở chuỗi 7; giữ tạm hết hạn 09:40; chỉ chốt trước hạn sau kiểm tra lại |
| Lịch hiệu lực | `LH-G009-B` 10:10–10:25; `LH-G009-C` 10:40–10:50; đủ khối 15/10 phút; không chiếm hai khung bị loại |
| Chấp thuận | Ghi phản hồi của người tham gia, chủ tài nguyên B/C và điều phối viên đúng p1; lưu thời điểm, phạm vi đại diện, giờ và địa điểm đã chấp thuận |
| Áp dụng | B thành công, C thành công, không còn kết quả chưa biết; lưu phiên bản sau ghi của chuỗi và từng lịch từ hệ thống nguồn, không đoán số phiên bản |
| Theo dõi thực tế | A bàn giao 09:45; B bắt đầu 10:10, bàn giao 10:25; C bắt đầu 10:40, kết thúc 10:50; mỗi mốc có nguồn xác nhận |
| Thông báo | Bắt đầu B 10:10, C 10:40; mã lịch và địa điểm đúng hồ sơ lịch; trạng thái giao nhận đã kiểm chứng; không còn thông báo giờ cũ đang được coi là mới nhất |
| Đối soát | Mỗi thành phần đúng một lịch hiệu lực; giữ tạm thừa đã giải phóng; tổng 600.000 = người bệnh 240.000 + bảo hiểm dự kiến 360.000; tiền thực giữ 240.000, không có khoản hoàn chỉ do dời giờ |
| Đóng công việc | Đánh dấu yêu cầu thay đổi đã đối soát, liên kết bằng chứng trước/sau và người xác nhận đóng; trạng thái dịch vụ/kết quả vẫn được quản lý riêng |

**Các điểm phân tích thiết kế:**

1. **Tính từng cạnh phụ thuộc rồi kiểm tra tài nguyên:** B dời 40 phút, C dời 50 phút vì chỗ trống khác nhau; cách này phát hiện được lỗi mà phép cộng đồng loạt 25 phút bỏ sót.
2. **Tách phương án khỏi thực tế:** chốt được chỗ khi A chưa xong giúp điều phối trước, nhưng cổng bắt đầu B vẫn đòi bàn giao A và đệm đã đủ. Hai loại bằng chứng không được ghi đè nhau.
3. **Gắn phản hồi vào phiên bản và phạm vi:** khi p2 đổi C, phải đánh giá và xin lại phản hồi liên quan, không coi p1 là giấy phép vô hạn cho mọi giờ mới.
4. **Theo dõi từng kết quả ghi và từng dòng tiền:** cập nhật B không chứng minh C thành công; tiền bảo hiểm dự kiến không phải tiền đã nhận. Tách hai việc này giúp phát hiện cả lịch trùng lẫn thu trùng.

Bộ tiêu chí kiểm thử để giao cho đội xây dựng:

| Mã | Given — Dữ kiện | When — Sự kiện | Then — Kết quả phải quan sát được |
|---|---|---|---|
| G009-01 | Khung B 09:55–10:10 đang bận, C 10:30–10:40 không khả dụng | Tính lại từ dự báo A 09:45 | Đề xuất B 10:10–10:25, C 10:40–10:50; báo dời 40/50 phút, kết thúc chuỗi trễ 50 phút |
| G009-02 | p1 đủ chấp thuận, còn giữ chỗ và cơ sở 7 chưa đổi | Chốt trước 09:40 | Ghi nhận kết quả B/C riêng, thông báo đúng lịch đã kiểm chứng; không tự ghi A hoàn tất |
| G009-03 | p1 đã được đồng ý nhưng p2 thay giờ C | Yêu cầu chốt p2 chỉ kèm phản hồi p1 | Chặn chốt phần thiếu chấp thuận, nêu phiên bản/phạm vi cần xác nhận lại |
| G009-04 | B báo thành công, C không trả kết quả rõ | Hết thời gian chờ tích hợp | Giữ trạng thái áp dụng một phần/chờ xác minh, tra cứu C trước thử lại; không gửi thông báo toàn chuỗi thành công |
| G009-05 | Chỉ đổi giờ, không đổi điều kiện tính phí | Đối soát sau chốt | Tổng 600.000, người bệnh đã nộp 240.000, bảo hiểm dự kiến 360.000; không thêm dịch vụ hoặc thu lần hai |

Nhánh C chỉ còn 11:10–11:20 và nhánh C lỗi khi áp dụng ở mục 8 là các ngoại lệ độc lập của cùng thiết kế. Không cộng các nhánh đó vào đầu ra nhánh thành công trên.

## 8. Khi không thể chốt toàn chuỗi

### 8.1. Không có khung C trong giới hạn đã đồng ý

Đây là **nhánh thay thế độc lập**, không cộng dồn vào ca chính. Giữ A và B như dữ liệu trên nhưng C 10:40–10:50 không còn; khung trống C sớm nhất là 11:10–11:20. Khung này vượt giới hạn 11:00 nên không được tự chốt.

Có thể trình phương án giữ B và để C chờ sắp xếp chỉ khi chủ quy trình cho phép tách phần vận hành, người tham gia đồng ý phạm vi chưa hoàn tất và các đơn vị liên quan chấp thuận. Nếu chưa đủ điều kiện tách, toàn bộ phạm vi thay đổi vẫn chờ quyết định. Không tự diễn giải rằng xếp được B nghĩa là B được phép thực hiện độc lập.

Bản phương án một phần phải ghi rõ:

| Thành phần | Kết quả được phép công bố | Trách nhiệm tiếp theo |
|---|---|---|
| A | Trạng thái thực tế/dự báo từ nguồn xác nhận | Đơn vị A cập nhật bàn giao |
| B | Giờ mới chỉ được xác nhận sau đủ chấp thuận cho phạm vi này | Đơn vị B và điều phối viên kiểm tra phụ thuộc |
| C | Chưa có lịch mới; giờ cũ không còn khả thi, không hướng dẫn đến theo giờ cũ | Điều phối viên tìm phương án được phép, hẹn mốc cập nhật |
| Toàn chuỗi | “Áp dụng một phần, còn C chưa giải quyết” | Một người sở hữu ngoại lệ và hạn xử lý cụ thể |

Các lựa chọn khác, như đổi ngày hoặc dùng tài nguyên thay thế, chỉ được đưa vào quy trình xác nhận sau khi người có thẩm quyền xác nhận tính hợp lệ. Không tự đổi trình tự A/B/C để né khoảng trống.

### 8.2. B đã cập nhật, C trả lỗi hoặc hết giữ chỗ

Nếu tích hợp không chốt nguyên khối, có thể gặp B đã thành công còn C thất bại. Hệ thống cần:

1. Ghi lại chính xác phần đã thành công, phần thất bại và phần chưa biết kết quả.
2. Kiểm tra trạng thái thực tế ở nơi giữ lịch C trước khi thử lại; lỗi chờ phản hồi không chứng minh C chưa được đặt.
3. Chặn thông báo “toàn chuỗi đã dời xong”. Nếu cần báo trạng thái, nói rõ phần chưa xác nhận.
4. Thử lại bằng khóa chống lặp của đúng yêu cầu/thành phần; không sinh lịch mới sau mỗi lần bấm.
5. Chọn giữ B hay bù trừ về trạng thái trước theo chính sách đã duyệt. Trước khi bù trừ phải kiểm tra phiên bản mới nhất, B đã bắt đầu chưa và khung cũ còn hợp lệ không.
6. Nếu không thể phục hồi an toàn, mở ngoại lệ có người xử lý; không ghi đè lịch mới hơn của một điều phối viên khác.

Trạng thái “không biết C đã chốt chưa” cần được trình bày là chờ xác minh, không phải tự chọn “thành công” hoặc “thất bại”.

## 9. Đối soát nghiệp vụ sau dời lịch

### 9.1. Bốn lớp đối soát

| Lớp | Câu hỏi đối soát | Bằng chứng cần lưu |
|---|---|---|
| Lịch và công suất | Mỗi thành phần còn đúng một lịch hiệu lực theo thiết kế? Giữ tạm thừa đã giải phóng? | Mã lịch, phiên bản, trạng thái giữ chỗ, tài nguyên trước/sau |
| Định danh và thực hiện | Lịch vẫn đúng người, đúng yêu cầu? Đầu việc nào thực sự bàn giao? | Liên kết hồ sơ, yêu cầu, dữ kiện thực tế và nguồn xác nhận |
| Chấp thuận và thông báo | Các bên đã đồng ý đúng phiên bản? Thông báo đã gửi/nhận hay còn lỗi? | Phản hồi, phạm vi đại diện, phiên bản nội dung, trạng thái giao nhận |
| Tài chính | Có sinh thu trùng, hủy nhầm khoản thu hoặc thiếu khoản phải hoàn? | Dòng dịch vụ, phân bổ bên chịu, chứng từ thu/hoàn và mã đối soát |

Dời lịch trong ca chính không tạo một dịch vụ mới. Nếu kiến trúc cần tạo bản ghi lịch thay thế, giữ liên kết thay thế và khóa chống thu trùng theo lần cung cấp thực tế. Không dùng việc có hai bản ghi lịch sử để thu hai lần.

### 9.2. Ví dụ phân bổ giả lập

Bảng này chỉ phục vụ đối soát dữ liệu, không phải biểu giá hay quy định bảo hiểm. “Bên bảo hiểm” là bên chi trả giả lập trong bài; số dự kiến không chứng minh quyền lợi đã được bên đó chấp thuận. Không có tiền bên bảo hiểm đã thu trong ví dụ.

| Dòng | Tổng phí mẫu | Người bệnh dự kiến chịu | Bên bảo hiểm giả lập dự kiến chịu |
|---|---:|---:|---:|
| A | 100.000 | 40.000 | 60.000 |
| B | 200.000 | 80.000 | 120.000 |
| C | 300.000 | 120.000 | 180.000 |
| **Tổng** | **600.000** | **240.000** | **360.000** |

Giả sử đã thu trước 240.000 đồng từ người bệnh. Khi **chỉ dời giờ** và không đổi các điều kiện tính phí của bộ dữ liệu, tổng phí vẫn 600.000, tiền người bệnh đã nộp vẫn 240.000, dự kiến bên bảo hiểm chịu vẫn 360.000. Không hoàn rồi thu lại chỉ vì sửa giờ; không gọi 360.000 là tiền đã nhận.

Nếu người có quyền duyệt **hủy riêng C**, giả định chính sách mẫu cho hoàn toàn bộ phần người bệnh của C và không có phí hủy:

- Phần còn lại A+B là 300.000 = người bệnh 120.000 + bên bảo hiểm dự kiến 180.000.
- Khoản phải hoàn người bệnh là 120.000. Trước khi chi hoàn thành công, tiền thực giữ vẫn là 240.000 và có khoản phải hoàn 120.000.
- Sau chứng từ hoàn thành công 120.000, tiền thực giữ còn 120.000. Không ghi nhận hoàn thành trước khi có bằng chứng chi.
- Phần dự kiến bên bảo hiểm của C là 180.000 phải được loại/điều chỉnh trên hồ sơ liên quan theo trạng thái gửi và phê duyệt; không ghi âm vào tiền đã thu vì ví dụ chưa thu tiền bảo hiểm.

Hủy C là yêu cầu khác với dời C chưa có giờ mới. “Chờ xếp lại” không tự cho phép hoàn tiền hoặc xóa dòng C. Nếu đổi ngày, cơ sở hay loại dịch vụ, phải đánh giá lại điều kiện chi trả theo nguồn có thẩm quyền trước khi thông báo số cuối cùng.

### 9.3. Nếu có kết quả hoặc kết quả điều chỉnh

Nếu C đã có kết quả hợp lệ, không tự tạo thêm lịch “chưa thực hiện” để xử lý sự chậm được báo nhầm. Chuyển kiểm tra liên kết dữ liệu và trạng thái thực tế.

Nếu kết quả của một lần thực hiện cũ được điều chỉnh từ `KQ-G009/v1` sang `KQ-G009/v2`, giữ quan hệ thay thế, nguồn sửa, thời điểm và người có quyền sửa. Không chép v1 vào lịch mới hoặc xóa v1 để hệ thống tưởng chưa có kết quả. Việc một điều chỉnh có làm thay đổi điều kiện bàn giao hay không phải do chủ quy trình xác định; bộ máy lịch chỉ áp dụng quy tắc đã được phê duyệt.

## 10. Dữ liệu và nhật ký cần đủ để điều tra

Một bản ghi thay đổi cần nối được từ nguyên nhân tới kết quả:

```text
change_id / cause_event_id / chain_id
person_ref đã xác minh / appointment_ref từng phần
phiên bản cơ sở / phiên bản phương án / phiên bản quy tắc phụ thuộc
giờ trước / giờ đề xuất / giờ đã xác nhận / giờ thực tế
nguồn và thời điểm cập nhật dự báo
lý do ảnh hưởng từng thành phần
mã giữ chỗ / hạn giữ / tài nguyên liên quan
người phản hồi / quyền đại diện / phạm vi / phiên bản đã đồng ý
kết quả áp dụng từng phần / mã lỗi / lần thử chống lặp
liên kết thay thế hoặc bù trừ / người xử lý ngoại lệ / hạn xử lý
thông báo tương ứng với phiên bản lịch nào / trạng thái giao nhận
liên kết chứng từ thu, phải hoàn, hoàn thành công nếu có
```

Truy cập theo nhiệm vụ và phạm vi đơn vị. Người chỉ cần biết tài nguyên rảnh/bận không cần được xem toàn bộ hồ sơ người bệnh hoặc nội dung kết quả. Nhật ký vận hành không chứa chẩn đoán, kết quả chi tiết hay dữ liệu nhạy cảm không cần thiết cho điều phối. Nếu hiển thị lịch trên màn hình dùng chung, sử dụng mã đã giảm nhận diện theo chính sách cơ sở.

Với cùng một `cause_event_id`, nhận lại sự kiện không tạo yêu cầu mới; với một phiên bản phương án đã lỗi thời, không được chốt đè phương án mới. Cần tách khóa chống lặp khỏi kiểm tra phiên bản: yêu cầu không trùng vẫn có thể dựa trên dữ liệu cũ.

## 11. Các tình huống kiểm chứng trọng tâm

| Tình huống đầu vào | Kết quả mong đợi |
|---|---|
| Dịch B đúng 25 phút vào 09:55–10:10 đang bận | Bị chặn; không tự chiếm lịch người khác |
| A dự kiến xong 09:45 nhưng chưa xác nhận bàn giao | Có thể lập lịch theo dự báo được chấp thuận; chưa cho bắt đầu B khi thiếu điều kiện thực tế |
| Q độc lập, không xung đột sau khi đổi giờ | Giữ nguyên Q |
| C chỉ còn 11:10–11:20, vượt giới hạn 11:00 | Không tự chốt; xin phương án mới hoặc xử lý một phần nếu được phép |
| Người tham gia đồng ý phương án p1, sau đó giờ C đổi trong p2 | Không lấy phản hồi p1 làm chấp thuận p2 |
| Hai điều phối viên cùng đặt khung B công suất một | Chỉ một cập nhật hợp lệ thắng; bên còn lại nhận xung đột và tính lại |
| B thành công, C hết giữ chỗ | Trạng thái áp dụng một phần; đối soát C rồi xử lý thử lại/bù trừ đúng quyền |
| Gửi lại sự kiện chậm cùng mã | Trả về công việc hiện có, không tạo lịch hoặc khoản thu trùng |
| Có hồ sơ gần trùng hoặc lịch trùng nghi vấn | Kiểm tra định danh; không tự gộp hồ sơ, không xóa lịch sử |
| Chỉ dời giờ, đã thu trước 240.000 trong ca mẫu | Không thu thêm; tổng phân bổ không đổi |
| C bị hủy được duyệt nhưng hoàn tiền đang chờ | Ghi khoản phải hoàn, không đánh dấu đã hoàn |
| Kết quả v2 thay thế v1 ở lần thực hiện cũ | Bảo toàn cả hai phiên bản và liên kết; không gán sang lịch mới |
| Thông báo giờ cũ giao muộn sau khi đã có giờ mới | Phát hiện thông báo lỗi thời, hiển thị phiên bản mới nhất và xử lý đính chính theo quy trình |

## 12. Những quyết định BA phải chốt với đơn vị vận hành

Trước khi giao xây dựng, cần có câu trả lời cụ thể cho các điểm còn phụ thuộc từng cơ sở:

- Ai được báo chậm và ai được xác nhận dự báo đủ tin cậy?
- Nguồn nào cung cấp phụ thuộc, khoảng đệm, khối giữ chỗ và giới hạn khoảng chờ? Ai sửa được chúng?
- Trường hợp nào được chốt trước dựa trên dự báo; điều kiện thực tế nào phải kiểm tra lại trước khi bắt đầu?
- Một chuỗi có được tách phần không? Ai chấp thuận, phần chưa giải quyết sẽ do ai theo dõi?
- Khi nào phải xin lại chấp thuận? Giờ, ngày, nơi, tài nguyên, chi phí và phạm vi có được xem là thay đổi quan trọng không?
- Giữ chỗ hết hạn sau bao lâu theo chính sách cơ sở? Hết hạn đúng lúc người bệnh phản hồi thì xử lý ra sao?
- Hệ thống nào là nguồn chính của trạng thái lịch, tài nguyên, thực hiện và tài chính? Khi chúng lệch nhau, ai giải quyết?
- Phạm vi nào chốt nguyên khối, phạm vi nào có thể cập nhật dở dang? Điều kiện nào cho phép bù trừ?
- Khi thông báo chưa gửi được, người tham gia sẽ biết lịch qua kênh nào được phép và ai chịu trách nhiệm theo dõi?
- Thước đo nào phân biệt chậm của đầu việc gốc, chờ tài nguyên và chậm do thiếu chấp thuận, thay vì gộp tất cả thành một con số?

Bài học không yêu cầu BA tự trả lời các quyết định chuyên môn hoặc chính sách chưa được ban hành. Đầu ra cần là bộ quy tắc có chủ sở hữu, mô hình trạng thái tách bạch và các ví dụ đủ dữ kiện để kiểm chứng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dịch B và C cùng 25 phút vì A chậm 25 phút | B rơi vào khung bận; chỗ của C cũng chưa được kiểm với B khả thi | Tính B từ bàn giao A rồi tìm khung B; dùng kết thúc B mới để tính C. Ca chính phải ra dời 40 và 50 phút |
| Cộng 25 + 40 + 50 thành độ trễ chuỗi | Đếm lặp cùng khoảng chậm khi nó truyền qua các đầu việc | So giờ kết thúc cuối: 10:50 − 10:00 = 50 phút; báo riêng đệm và chờ tài nguyên |
| Đặt trạng thái A hoàn tất khi chỉ nhận dự báo 09:45 | Trộn dữ kiện ước tính với bằng chứng bàn giao, có thể hướng dẫn B bắt đầu khi chưa đủ điều kiện | Lưu trường dự báo/nguồn riêng; cổng bắt đầu kiểm tra xác nhận thực tế và đệm vận hành |
| Lấy đồng ý p1 chốt p2 hoặc bỏ qua giữ chỗ hết hạn | Phản hồi không còn khớp giờ/phạm vi; chỗ được đồng ý có thể đã mất | So phiên bản, nội dung và hạn giữ ngay lúc chốt; xin lại phản hồi bị ảnh hưởng và giữ lại tài nguyên hợp lệ |
| C chờ phản hồi thì gửi lại một yêu cầu mới hoặc hoàn tác B ngay | Không biết C đã ghi hay chưa; dễ đặt hai lần hoặc bù trừ vào chỗ cũ đã mất | Tra cứu bằng mã yêu cầu/thành phần; thử lại cùng khóa chống lặp khi phù hợp; kiểm tra phiên bản, thực tế và chính sách trước bù trừ |
| C chưa có giờ mới nên xóa dòng phí C hoặc báo đã hoàn | Đồng nhất chờ xếp với hủy dịch vụ và đồng nhất phải hoàn với đã chi | Giữ dòng C khi còn chờ xếp; chỉ hủy theo phê duyệt riêng; theo dõi phải hoàn và chứng từ chi hoàn riêng |
| Đưa đầy đủ kết quả, chi tiết hồ sơ lên màn hình điều phối tài nguyên | Không giới hạn dữ liệu theo nhiệm vụ, làm lộ thông tin không cần thiết | Hiển thị mã, trạng thái và mốc bàn giao tối thiểu; phân quyền chi tiết; giữ liên kết kết quả v1/v2 ở phạm vi được phép thay vì sao chép sang lịch mới |

## Bài thực hành

Bốn bài sau **độc lập**, không cộng số giờ hoặc số tiền với ca G009 hay với nhau. Mọi đầu việc đều là mã vận hành giả lập, không hàm ý trình tự chuyên môn. Trong từng bài, giờ cùng ngày giả lập, múi giờ UTC+07:00; đệm và độ dài giữ chỗ chỉ là quy tắc do đề cho.

### Bài 1. Tính hai độ dời khác nhau

Chuỗi X1 → Y1 → Z1 có lịch gốc X1 08:00–08:10, Y1 08:15–08:25, Z1 08:30–08:40. Đệm từng cạnh 5 phút, khối Y1/Z1 đều 10 phút. X1 đã bàn giao thực tế 08:20. Người tham gia và các đơn vị sẵn sàng, không có xung đột khác; giới hạn kết thúc 09:15, không có giới hạn chờ khác. Mỗi tài nguyên công suất một. Danh sách khung ứng viên duy nhất: Y1 08:25–08:35 trống; Z1 08:40–08:50 bận, 08:55–09:05 trống.

**Đầu ra:** bảng giờ đề xuất, độ dời giờ bắt đầu của Y1/Z1, độ trễ kết thúc chuỗi, phần đệm/phần chờ tài nguyên giữa Y1 và Z1. Nêu việc còn phải làm trước khi gọi đây là lịch xác nhận.

### Bài 2. Phản hồi hợp lệ nhưng sai phiên bản

Yêu cầu V2 có cơ sở chuỗi 12, phương án p3: M 13:20–13:30, N 13:40–13:50, giữ chỗ đến 13:00. Người tham gia đồng ý p3 lúc 12:50. Lúc 12:52, p4 đổi N thành 14:00–14:10, M giữ nguyên; tài nguyên cho p4 được xác nhận, người tham gia chưa phản hồi p4. Các điều kiện thời gian khác của p4 đều đạt. Lúc 12:53, một điều phối viên khác thay đổi dữ liệu liên quan, làm phiên bản chuỗi thành 13. Lệnh chốt p4 lúc 12:54 vẫn gửi cơ sở 12, dùng khóa chống lặp mới chưa từng xuất hiện.

**Đầu ra:** liệt kê hai lý do độc lập khiến không được chốt, trình tự khôi phục phương án hợp lệ và giải thích tại sao khóa chống lặp mới không giải quyết được vấn đề phiên bản. Không tự quyết định nội dung cập nhật của điều phối viên kia khi chưa đọc lại.

### Bài 3. Một thành phần không trả lời

Yêu cầu T3/p5 đã đủ mọi chấp thuận, phụ thuộc và giữ chỗ lúc chốt 14:00. E được nguồn lịch xác nhận ở 14:30–14:40; F dự kiến 14:50–15:00 nhưng kết nối chờ quá hạn, chưa biết kết quả. E chưa bắt đầu; khung E cũ đã giải phóng và hiện thuộc lịch của người khác. Lúc 14:02 tra cứu nguồn F thấy đúng một lịch F 14:50–15:00, cùng người, cùng yêu cầu và cùng khóa thao tác đã gửi. Chưa kiểm tra trạng thái chỗ cũ F và thông báo.

**Đầu ra:** bảng trạng thái lúc 14:00 và 14:02, quyết định có gửi yêu cầu tạo F mới/bù trừ E hay không, cùng các bước còn thiếu trước khi đóng đối soát. Phân biệt xác nhận lịch với xác nhận E/F đã thực hiện.

### Bài 4. Thiết kế đối soát khi chờ xếp hoặc hủy

Một chuỗi giả lập D4/E4/H4 có phí 150.000/250.000/400.000 đồng; người bệnh dự kiến chịu 60.000/100.000/160.000, bảo hiểm dự kiến chịu 90.000/150.000/240.000. Đã thu người bệnh 320.000, chưa thu bảo hiểm. Xét **hai nhánh thay thế**: (a) chỉ đổi giờ D4/E4, H4 còn chờ xếp, dịch vụ không hủy, mọi điều kiện tính phí giữ nguyên; (b) người có quyền đã duyệt hủy H4, chính sách giả lập hoàn đủ 160.000 cho người bệnh, không phí hủy; theo dõi trước và sau chứng từ chi hoàn thành công. Có kết quả lịch sử `KQ-T4/v2` thay `v1` của lần thực hiện cũ không thuộc chuỗi đang dời.

**Đầu ra:** bảng mỗi nhánh gồm phí còn hiệu lực, phần người bệnh chịu, phần bảo hiểm dự kiến, tiền thực giữ và khoản phải hoàn còn mở. Viết ba tiêu chí Given–When–Then để chặn thu trùng, ghi hoàn sớm và gán nhầm kết quả cũ; nêu quyền xem tối thiểu của người chỉ kiểm tra tài nguyên rảnh/bận.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Y1 sớm nhất 08:20 + 5 = 08:25, dùng 08:25–08:35; dời 10 phút so với 08:15. Z1 sớm nhất 08:35 + 5 = 08:40 nhưng bận, nên dùng 08:55–09:05; dời 25 phút so với 08:30. Kết thúc chuỗi trễ 09:05 − 08:40 = 25 phút, vẫn trước 09:15. Khoảng Y1 kết thúc tới Z1 bắt đầu 20 phút = 5 phút đệm + 15 phút chờ tài nguyên. Đầu ra vẫn là đề xuất: phải giữ chỗ, lấy đủ chấp thuận đúng phiên bản và kiểm lại khả dụng/phiên bản lúc chốt. Không cộng độ dời các thành phần thành độ trễ chuỗi.

**Bài 2.** Hai cổng độc lập chưa đạt: phản hồi p3 không chấp thuận giờ N của p4; cơ sở 12 đã cũ so với nguồn chuỗi 13. Còn hạn giữ tới 13:00 cũng không sửa được hai lỗi này. Dừng chốt; đọc lại dữ liệu chuỗi 13 và thay đổi liên quan; tính lại phạm vi, giữ chỗ và xuất bản phương án cập nhật có cơ sở đúng; thu đủ phản hồi đúng nội dung/phiên bản mới rồi kiểm tra lại ngay khi áp dụng. Khóa chống lặp mới chỉ cho biết lệnh chưa được xử lý theo khóa đó, không bảo đảm dữ liệu đầu vào còn mới. Không tự ghi đè thay đổi của điều phối viên kia hoặc chỉ đổi số cơ sở mà không tính lại.

**Bài 3.** Lúc 14:00: E đã xác nhận, F chưa biết, yêu cầu áp dụng một phần/chờ xác minh; không thông báo toàn chuỗi thành công. Lúc 14:02: nguồn F xác nhận đúng lịch mục tiêu theo cùng thao tác, nên ghi nhận kết quả F đã được đối soát thành công; không tạo thêm F. Không tự bù trừ E vì khung cũ không còn và không có căn cứ đã duyệt để chiếm lại. Còn phải kiểm tra phiên bản nguồn E/F, một lịch hiệu lực mỗi thành phần, xử lý chỗ cũ F/giữ tạm thừa, đối soát thông báo đúng p5 và tài chính không phát sinh trùng; lưu bằng chứng và đóng các ngoại lệ trước khi đóng đối soát. Nếu một mục chưa khớp thì giao người xử lý với hạn cụ thể. E/F có lịch xác nhận không chứng minh đã thực hiện; vẫn phải nhận dữ kiện bàn giao thực tế riêng.

**Bài 4.** Bảng tiền của hai nhánh độc lập:

| Trạng thái | Phí còn hiệu lực | Người bệnh chịu | Bảo hiểm dự kiến | Tiền thực giữ | Phải hoàn còn mở |
|---|---:|---:|---:|---:|---:|
| (a) Chỉ dời giờ, H4 chờ xếp | 800.000 | 320.000 | 480.000 | 320.000 | 0 |
| (b) Hủy H4, chưa chi hoàn | 400.000 | 160.000 | 240.000 | 320.000 | 160.000 |
| (b) Sau chi hoàn thành công | 400.000 | 160.000 | 240.000 | 160.000 | 0 |

Nhánh (a) giữ H4 vì chờ xếp không phải hủy. Nhánh (b) giảm dự kiến bảo hiểm của H4 240.000, không ghi như hoàn tiền bảo hiểm đã nhận vì chưa có khoản thu đó. Tiền thực giữ trước hoàn còn cao hơn nghĩa vụ người bệnh 160.000, khớp khoản phải hoàn còn mở.

Ba tiêu chí mẫu:

1. **Given** cùng mã dịch vụ và yêu cầu dời chỉ đổi giờ, **When** nhận lại sự kiện cập nhật, **Then** giữ một nghĩa vụ thu, không tạo dòng thu mới cho lịch thay thế.
2. **Given** H4 đã hủy và phải hoàn 160.000 nhưng chưa có chứng từ chi thành công, **When** xem bảng đối soát, **Then** hiển thị tiền thực giữ 320.000 và phải hoàn mở 160.000, chưa đánh dấu đã hoàn.
3. **Given** `KQ-T4/v2` thay v1 thuộc lần thực hiện cũ, **When** ghi lịch mới, **Then** không gán kết quả đó sang lần thực hiện mới; lịch sử giữ cả quan hệ thay thế và người/thời điểm sửa.

Người chỉ kiểm tra khả dụng được xem tài nguyên, khung giờ, trạng thái và mã điều phối cần thiết theo phạm vi; không cần nội dung kết quả, toàn hồ sơ người bệnh hay bảng viện phí chi tiết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao Q cùng người bệnh với A/B/C vẫn có thể giữ nguyên giờ?
2. Khi B đã được xác nhận chỗ theo dự báo A, dữ kiện nào còn cần trước khi hướng dẫn bắt đầu B?
3. Vì sao đã thấy một khung `free` không bảo đảm sẽ chốt được lịch vào khung đó?
4. Chấp thuận dời lịch vận hành có tự thay thế chấp thuận chuyên môn hoặc quyền đại diện hợp lệ không?
5. Nếu C không trả kết quả khi chốt, vì sao không được suy ra C chắc chắn thất bại?
6. Một thay đổi chỉ dời giờ có tự làm phát sinh dịch vụ mới hoặc làm số bảo hiểm dự kiến trở thành tiền đã thu không?
7. Vì sao khóa chống lặp và kiểm tra phiên bản cơ sở phải là hai cơ chế riêng?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. **Q không có quan hệ phụ thuộc trong ca.** Chỉ đưa Q vào phạm vi nếu lịch mới gây xung đột thời gian, người hoặc tài nguyên; cùng hồ sơ không phải quan hệ kéo theo.
2. **Cần bàn giao A thực tế có nguồn xác nhận và đủ đệm đã phê duyệt**, đồng thời B còn đáp ứng các điều kiện bắt đầu khác do quy trình cung cấp. Chỗ đã xác nhận mới là cam kết lịch, chưa phải bằng chứng A đã xong.
3. **Khả dụng có thể thay đổi và còn các điều kiện khác.** Cần đủ tài nguyên, quyền đặt, điều kiện người tham gia, giữ chỗ/phiên bản hợp lệ lúc chốt; không dựa mã `free` tại lần tìm trước để bỏ kiểm tra.
4. **Không.** Phản hồi lịch chỉ trong phạm vi giờ/phương án được gửi; phải xác minh đại diện đúng thẩm quyền và giữ riêng các thủ tục đồng ý khác khi quy trình yêu cầu.
5. **Lệnh có thể đã ghi nhưng phản hồi bị mất.** Phải tra nguồn lịch bằng định danh thao tác, ghi trạng thái chưa biết cho tới khi xác minh và không tạo lại bằng mã mới tùy ý.
6. **Không tự phát sinh cả hai.** Nghĩa vụ dịch vụ, dự kiến bên chịu, tiền thực thu và trạng thái lịch là các lớp khác nhau; chỉ thay đổi khi có sự kiện nghiệp vụ tương ứng và bằng chứng hợp lệ.
7. **Chống lặp ngăn xử lý trùng cùng thao tác, kiểm phiên bản ngăn ghi trên dữ liệu đã cũ.** Một lệnh hoàn toàn mới vẫn có thể ghi đè cập nhật của người khác nếu thiếu cổng phiên bản.

</details>

## Checklist nghiệm thu

- [ ] Xác minh đúng người, chuỗi và từng mã lịch; hồ sơ nghi trùng được xử lý riêng, không tự gộp hoặc xóa lịch sử.
- [ ] Mỗi cạnh phụ thuộc có nguồn, phiên bản, đệm và giới hạn do chủ quy trình cung cấp; không lấy mốc giả lập thành định mức thật.
- [ ] Tính riêng B/C từ kết thúc tiền nhiệm mới, đủ khối giữ chỗ và tài nguyên đồng thời; hai độ dời không bị ép bằng nhau.
- [ ] Độ trễ chuỗi được tính từ mốc cuối trước/sau; không cộng trùng các độ dời thành phần.
- [ ] Phân biệt giờ xác nhận, dự báo và thực tế; cổng bắt đầu kiểm tra bằng chứng bàn giao và đệm, không chỉ trạng thái lịch.
- [ ] Lịch độc lập chỉ bị thay khi có xung đột đã xác định; không dời hàng loạt theo mã hồ sơ.
- [ ] Cổng chốt kiểm lại phiên bản chuỗi/từng lịch, hạn giữ và mọi chấp thuận đúng nội dung, phiên bản, phạm vi đại diện.
- [ ] Ngoại lệ vượt giới hạn hoặc xử lý một phần có quyết định đúng quyền, trạng thái từng thành phần và người/hạn xử lý phần còn mở.
- [ ] Kết quả chưa biết được tra cứu trước thử lại; chống lặp tách kiểm phiên bản; bù trừ không chiếm khung cũ đã mất hoặc ghi đè bản mới.
- [ ] Đối soát một lịch hiệu lực mỗi thành phần, giữ tạm thừa và thông báo đúng phiên bản; không báo toàn chuỗi xong khi còn phần chưa xác minh.
- [ ] Đối soát phí theo từng bên, tiền thực thu, phải hoàn và hoàn thành công; chờ xếp không tự hủy, dự kiến bảo hiểm không ghi thành tiền nhận.
- [ ] Nhật ký đủ trước/sau, nguồn và quyền truy cập; kết quả sửa giữ liên kết v1/v2, không chép sang lần thực hiện mới hoặc lộ nội dung trên màn hình khả dụng.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng để đối chiếu ranh giới dữ liệu và trao đổi lịch, không chứng nhận trình tự A/B/C, các mốc giả lập hoặc chính sách thu phí của bài:

- [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html): đặt lịch, phản hồi của bên tham gia và đánh giá lại khi cần xếp giờ khác.
- [HL7 FHIR R4 Schedule](https://hl7.org/fhir/R4/schedule.html): lịch khả dụng của tài nguyên và tách thông tin khả dụng khỏi thông tin cuộc hẹn cụ thể.
- [HL7 FHIR R4 Slot](https://hl7.org/fhir/R4/slot.html): khung rảnh/bận, trạng thái giữ tạm và thông tin thời điểm.
- [HL7 FHIR R4 AppointmentResponse](https://hl7.org/fhir/R4/appointmentresponse.html): phản hồi tham gia và thời điểm được đề nghị trong trao đổi lịch.

Các quan hệ phụ thuộc, phiên bản phương án, điều kiện xử lý một phần và đối soát liên hệ thống trong bài là đề xuất mô hình nghiệp vụ để phân tích; khi triển khai phải thống nhất với cơ sở và đặc tả tích hợp được lựa chọn.
