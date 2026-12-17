# Phát hiện người bệnh đặt hai dịch vụ có thời gian chồng lấn

> **Trọng tâm:** Kiểm tra khả năng tham gia của **đúng người bệnh**, trên các khoảng thời gian cần người đó có mặt, trước khi xác nhận hoặc thay đổi lịch. **Nguyên tắc cốt lõi:** Một ô lịch của phòng còn trống không chứng minh người bệnh còn trống. Chồng lấn phải được phát hiện cả khi hai lịch đến từ hai kênh hoặc hai cơ sở khác nhau trong phạm vi chia sẻ đã được cho phép.
>
> Bài học thuộc phân tích vận hành cơ sở y tế. Tất cả mã, thời điểm, số tiền và chính sách bên dưới đều là giả lập. Không dùng chúng để hướng dẫn chẩn đoán, điều trị, đặt thứ tự ưu tiên chuyên môn hay suy đoán danh tính người bệnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định hai lịch có thuộc cùng người bệnh bằng liên kết định danh có căn cứ, không dựa vào tên hoặc số điện thoại giống nhau.
2. Tính chính xác phần giao của hai khoảng nửa kín và phân biệt chồng lấn với thiếu thời gian chuyển tiếp.
3. Phân loại kết quả thành xung đột, không xung đột trong phạm vi đã kiểm tra, chồng lấn được phê duyệt hoặc chưa đủ căn cứ.
4. Mô tả kiểm tra lại khi xác nhận, đổi lịch, cập nhật định danh và nhận sự kiện từ cơ sở khác.
5. Thiết kế thông báo đủ để xử lý lịch nhưng không làm lộ hồ sơ, chỉ định, kết quả hoặc thông tin tài chính ngoài quyền hạn.

## 1. Vấn đề cần giải quyết

Người bệnh có thể đặt dịch vụ thứ nhất qua ứng dụng, rồi nhờ tổng đài đặt dịch vụ thứ hai. Nhân viên nhìn thấy hai phòng khác nhau còn chỗ nên xác nhận cả hai. Khi người bệnh đến, hai dịch vụ cùng yêu cầu họ hiện diện trong cùng một khoảng thời gian.

Các nguyên nhân thường nằm ở ranh giới vận hành:

- Mỗi kênh chỉ kiểm tra lịch do chính kênh đó tạo.
- Mỗi cơ sở dùng mã hồ sơ riêng và không áp dụng bảng liên kết định danh đã xác minh.
- Hệ thống kiểm tra thời điểm bắt đầu thay vì toàn bộ khoảng tham gia.
- Lịch đã đổi giờ vẫn tồn tại như một bản sao đang hoạt động trong hệ thống tích hợp.
- Khoảng giữ chỗ chưa hết hạn bị bỏ qua, hoặc lịch hủy chưa được giải phóng đúng cách.
- Hai yêu cầu đồng thời cùng đọc thấy “chưa có lịch”, sau đó cùng được xác nhận.
- Cảnh báo có phát hiện đúng nhưng hiển thị tên dịch vụ nhạy cảm cho nhân viên không có quyền xem.

Đầu ra BA cần xác định rõ không chỉ là một cảnh báo trên màn hình. Đó là hợp đồng nghiệp vụ gồm: đối tượng so sánh, định danh, khoảng thời gian, trạng thái chiếm lịch, phụ thuộc, ngoại lệ được duyệt, độ bao phủ dữ liệu, quyền xử lý và dấu vết quyết định.

## 2. Chọn đúng đối tượng nghiệp vụ

### 2.1. Phân biệt các đối tượng

| Đối tượng | Vai trò trong bài toán | Không được suy ra chỉ từ đối tượng đó |
|---|---|---|
| Hồ sơ người bệnh | Chứa định danh hành chính và liên kết đã xác minh | Hai hồ sơ khác mã chắc chắn là hai người khác nhau |
| Lịch hẹn | Ghi nhận cam kết hoặc yêu cầu về thời gian và thành phần tham gia | Dịch vụ đã được thực hiện hoặc đã có kết quả |
| Lần thực hiện dịch vụ dự kiến | Phân biệt hai lần thực hiện, kể cả cùng mã danh mục | Hai dòng có cùng mã dịch vụ là cùng một lịch |
| Lượt khám/tiếp nhận | Theo dõi một tương tác vận hành thực tế | Toàn bộ thời gian lượt khám đều là thời gian người bệnh phải có mặt tại một dịch vụ |
| Chỉ định/yêu cầu dịch vụ | Căn cứ yêu cầu, nếu quy trình có sử dụng | Mọi chỉ định đều đã được xếp giờ hoặc được phép thay thế nhau |
| Kết quả và phiên bản kết quả | Dữ liệu đầu ra có vòng đời riêng | Đến giờ kết thúc lịch là kết quả đã phát hành và đủ điều kiện dùng ở bước sau |
| Khoản thu, công nợ, phân bổ bên chịu | Theo dõi trách nhiệm tài chính | Đã thu tiền thì được bỏ qua xung đột lịch |

Trong FHIR R4, `Appointment` biểu diễn việc đặt một sự kiện tại thời gian cụ thể và có thể dẫn đến một hoặc nhiều `Encounter`. `Appointment.basedOn` có thể liên kết tới `ServiceRequest`. Đây là cơ sở tham khảo để tách lịch, lượt thực tế và yêu cầu dịch vụ; không phải yêu cầu mọi nền tảng phải có quan hệ một-một. [HL7 FHIR R4: Appointment, Detailed Descriptions](https://hl7.org/fhir/R4/appointment-definitions.html)

### 2.2. So sánh người tham gia, không so sánh người bấm đặt

Một tài khoản có thể được phép đặt cho nhiều thành viên gia đình. Hai lịch do cùng tài khoản tạo chưa chắc thuộc cùng người bệnh. Ngược lại, lịch do người bệnh tự đặt và lịch do người đại diện hợp lệ đặt có thể thuộc cùng một người bệnh.

Đơn vị kiểm tra là **người thụ hưởng dịch vụ đã được xác định**, không phải người thanh toán, chủ số điện thoại, người đăng nhập hay người liên hệ. Quyền đặt thay và quyền xem lịch của người được đặt thay cũng là hai quyền cần kiểm tra riêng.

## 3. Định danh trước, kiểm tra thời gian sau

### 3.1. Khóa định danh phải có phạm vi cấp

Chuỗi `0017` tại cơ sở A và chuỗi `0017` tại cơ sở B không tự động có cùng ý nghĩa. Một mã cục bộ cần đi cùng nơi/hệ thống cấp mã. Phạm vi so sánh có thể dùng khóa nội bộ của chỉ mục người bệnh, nhưng chỉ sau khi các hồ sơ nguồn đã được liên kết theo quy trình được phê duyệt.

Ví dụ giả lập:

| Hồ sơ nguồn | Phạm vi cấp mã | Giá trị | Liên kết đã xác minh | Kết luận dùng để tra lịch |
|---|---|---|---|---|
| Hồ sơ A | `CS-A` | `PA-017` | `NB-X017`, bản liên kết `ID-v7` | Thuộc người bệnh `NB-X017` |
| Hồ sơ B | `CS-B` | `PB-091` | `NB-X017`, bản liên kết `ID-v7` | Tra cùng tập lịch với hồ sơ A |
| Hồ sơ C | `CS-C` | `PA-017` | Chưa được xác minh | Không tự gán vào `NB-X017` chỉ vì trùng giá trị mã |
| Hồ sơ D | `CS-A` | `PA-018` | `NB-X018` đã xác minh riêng | Không phải xung đột của `NB-X017`, kể cả dùng chung số liên hệ |

FHIR R4 phân biệt mã định danh hành chính của người bệnh với ID tài nguyên; một người có thể có nhiều tài nguyên `Patient` ở các tổ chức khác nhau. Tài nguyên cũng hỗ trợ liên kết giữa hồ sơ. Tuy nhiên, việc một triển khai cho phép liên kết không thay thế quy trình xác minh và phân quyền của tổ chức. [HL7 FHIR R4: Patient](https://hl7.org/fhir/R4/patient.html)

### 3.2. Không dùng phép dò gần đúng để kết luận xung đột của một người

Tên giống nhau, cùng ngày sinh hoặc cùng số điện thoại có thể là tín hiệu mở yêu cầu xác minh định danh. Chúng không đủ để:

- Gộp hai hồ sơ tự động.
- Hủy lịch của một hồ sơ vì lịch ở hồ sơ còn lại.
- Hiển thị lịch của người thứ hai cho người đang đặt.
- Khẳng định “không có xung đột” nếu lịch có thể đang nằm trong hồ sơ chưa liên kết.

Nếu liên kết chưa rõ, kết quả là `CẦN_XÁC_MINH_ĐỊNH_DANH`. Chính sách giả lập trong bài cho phép lưu yêu cầu chờ xử lý, nhưng chưa xác nhận lịch mới như một cam kết đã kiểm tra đầy đủ. Đây là chính sách học tập, không phải quy tắc áp dụng mặc định cho mọi cơ sở.

Khi nhóm quản trị định danh phê duyệt gộp hoặc tách hồ sơ, hệ thống giữ lịch sử liên kết cũ, ghi người phê duyệt và phát yêu cầu kiểm tra lại các lịch còn hiệu lực của các hồ sơ liên quan. Bộ kiểm tra lịch không tự thực hiện thao tác gộp.

## 4. Mô hình thời gian cần người bệnh hiện diện

### 4.1. Dùng khoảng nửa kín trong mô hình lịch nội bộ

Bài này quy ước mỗi đoạn cần người bệnh hiện diện là:

```text
[start, end)
Bao gồm thời điểm start, không bao gồm thời điểm end.
Điều kiện hợp lệ: start < end.
```

Với hai đoạn A và B đã chuẩn hóa về cùng trục thời gian:

```text
Có chồng lấn khi:
A.start < B.end VÀ B.start < A.end

Bắt đầu phần giao = max(A.start, B.start)
Kết thúc phần giao = min(A.end, B.end)
Thời lượng chồng = max(0, kết thúc phần giao - bắt đầu phần giao)
```

Ví dụ, tất cả cùng ngày và cùng múi giờ:

| Đoạn A | Đoạn B | Phần giao | Kết luận thuần thời gian |
|---|---|---|---|
| `[09:00, 09:30)` | `[09:20, 09:50)` | `[09:20, 09:30)`, 10 phút | Có chồng lấn |
| `[09:00, 09:30)` | `[09:30, 10:00)` | Rỗng | Không chồng lấn |
| `[09:00, 10:00)` | `[09:15, 09:25)` | `[09:15, 09:25)`, 10 phút | Có chồng lấn, dù B nằm hoàn toàn trong A |
| `[09:00, 09:30)` | `[09:00, 09:30)` | Toàn bộ 30 phút | Có chồng lấn nếu là hai lần thực hiện khác nhau |

Trường hợp có `start = end`, thiếu một đầu mút hoặc `end < start` là dữ liệu không đủ hợp lệ cho đoạn chiếm thời gian trong bài. Không sửa bằng cách tự cộng một thời lượng tùy ý và không biến dữ liệu lỗi thành “không xung đột”.

**Lưu ý tích hợp:** Khoảng nửa kín trên là quy ước của mô hình lịch nội bộ trong bài, không phải khẳng định về mọi kiểu thời gian của FHIR. FHIR R4 `Period` mô tả biên bắt đầu bao gồm và giá trị kết thúc có tính bao gồm theo độ chính xác được biểu diễn. Hợp đồng tích hợp phải ghi rõ ý nghĩa biên và độ chính xác khi ánh xạ; không chép quy tắc `[start,end)` sang mọi trường `Period`, cũng không tự trừ một mili giây để “sửa” khác biệt. [HL7 FHIR R4: Period](https://hl7.org/fhir/R4/datatypes-definitions.html#Period)

### 4.2. Chuẩn hóa thời điểm nhưng giữ ngữ cảnh hiển thị

Cần lưu ngày, giờ, múi giờ hoặc độ lệch phù hợp theo hợp đồng dữ liệu. Bộ kiểm tra so sánh các thời điểm tuyệt đối, còn giao diện hiển thị giờ tại cơ sở hoặc giờ đã chọn kèm múi giờ rõ ràng.

Ví dụ giả lập:

```text
2030-08-20T09:00:00+07:00 = 2030-08-20T02:00:00Z
```

Không so sánh hai chuỗi giờ `09:00` khi thiếu ngày hoặc khác múi giờ. Không chỉ tìm lịch có cùng ngày bắt đầu: lịch qua nửa đêm vẫn có thể chồng với lịch ngày kế tiếp. Không làm tròn trước khi so sánh; một xung đột ngắn vẫn cần được phân loại theo quy tắc đã duyệt.

### 4.3. Khoảng của phòng không mặc nhiên là khoảng của người bệnh

Một lần thực hiện có thể có các đoạn người bệnh phải hiện diện và các đoạn xử lý nội bộ không cần họ tham gia. Nếu mẫu quy trình đã phê duyệt xác định chính xác các đoạn đó, hãy so sánh tập đoạn cần hiện diện, thay vì bao phủ tất cả bằng một khoảng lớn.

Ví dụ vận hành độc lập:

```text
Lịch ngoài:                 [13:00, 14:00)
Người bệnh cần hiện diện:   [13:00, 13:10) và [13:50, 14:00)
Xử lý nội bộ:               [13:10, 13:50), không cần người bệnh hiện diện
```

Không được tự coi đoạn xử lý nội bộ là thời gian tự do. Việc rời chỗ, chuyển địa điểm và quay lại phải được quy trình được phê duyệt cho phép; các ràng buộc chuyển tiếp vẫn phải đạt. Khi không có mô hình đoạn đáng tin cậy, không tự cắt nhỏ lịch dựa vào suy đoán của nhân viên đặt lịch.

Nếu chỉ có tổng thời lượng mà chưa có thời điểm cụ thể, chưa thể tính giao chính xác. Nếu hoạt động thực tế đang tiếp diễn nhưng chưa có giờ kết thúc đáng tin cậy, chuyển xử lý điều phối; không lấy giờ kết thúc dự kiến đã qua để khẳng định người bệnh đang rảnh.

## 5. Lịch nào tham gia kiểm tra?

Trạng thái chiếm thời gian của người bệnh cần có ma trận riêng, được chủ quy trình phê duyệt và có phiên bản. Không dùng một điều kiện đơn giản như “chỉ kiểm tra lịch đã thanh toán”.

| Tình trạng vận hành trong mô hình giả lập | Cách xử lý |
|---|---|
| Lịch đã xác nhận, người bệnh cần hiện diện | Tham gia kiểm tra |
| Giữ chỗ còn hiệu lực và có quyền giữ thời gian người bệnh | Tham gia kiểm tra đến hạn giữ chỗ do máy chủ xác định |
| Yêu cầu chờ chưa được cấp giữ chỗ | Không giả vờ đã chiếm chỗ; không được xác nhận là lịch chắc chắn; kiểm tra khi cấp giữ chỗ/xác nhận |
| Đã đến hoặc đang thực hiện | Kiểm tra tình trạng hiện diện thực tế và lịch dự kiến liên quan; trường hợp kéo dài cần điều phối |
| Đã hủy và việc giải phóng đã được ghi nhận có thẩm quyền | Không chiếm khoảng tương lai đã giải phóng; vẫn giữ lịch sử |
| Yêu cầu hủy mới gửi nhưng nguồn chủ quản chưa chấp nhận | Chưa coi là đã giải phóng |
| Giữ chỗ đã hết hạn theo máy chủ | Không tiếp tục chặn; xác nhận muộn phải kiểm tra và cấp lại theo quy trình |
| Lịch nhập nhầm được đánh dấu không hợp lệ | Không coi là một cam kết còn hiệu lực; giữ dấu vết sửa lỗi |
| Phiên bản cũ của lịch đã được thay thế hợp lệ | Không đếm đồng thời với phiên bản hiện hành |
| Gắn nhãn “đã xử lý lịch hẹn” nhưng lượt thực tế vẫn đang diễn ra | Không tự kết luận người bệnh đã rảnh |

Trong chính sách giữ chỗ giả lập của bài, giữ chỗ chỉ còn hiệu lực khi `thời_điểm_máy_chủ < hạn_giữ_chỗ`. Ngay tại thời điểm bằng hạn, giữ chỗ đã hết hiệu lực; muốn xác nhận phải cấp lại và kiểm tra mới. Quy ước này cần được ghi trong hợp đồng nghiệp vụ, không suy ra từ tên trạng thái.

Các tên ở bảng là mô hình nghiệp vụ của bài, không phải bộ mã FHIR mở rộng. Nếu dùng FHIR, BA phải lập bảng ánh xạ riêng giữa trạng thái cục bộ, trạng thái lịch và trạng thái tham gia. Không chỉ kiểm tra một nhãn `Appointment.status` rồi bỏ qua dữ liệu hiện diện thực tế.

### Phân biệt bản sao và hai lần thực hiện

- Cùng một lịch được gửi lại bởi kết nối tích hợp phải được nhận diện theo khóa nguồn, mã lịch/mã lần thực hiện và phiên bản. Không coi chính bản sao đó là lịch thứ hai.
- Hai lần thực hiện khác nhau vẫn phải so sánh dù cùng mã dịch vụ, cùng giờ hoặc cùng chỉ định.
- Khi đổi giờ một lịch, loại đúng phiên bản hiện hành bị thay thế khỏi phép so sánh với chính nó, nhưng vẫn kiểm tra lịch sửa với mọi cam kết khác. Không loại tất cả lịch cùng mã dịch vụ.
- Thông điệp đến muộn của phiên bản cũ không được làm sống lại khoảng đã hủy hoặc đã thay thế.

## 6. Phân loại kết quả nghiệp vụ

| Mã kết quả nghiệp vụ | Ý nghĩa | Hành động trong chính sách giả lập |
|---|---|---|
| `XUNG_ĐỘT_HIỆN_DIỆN` | Cùng người bệnh, khác cam kết còn hiệu lực, giao đoạn cần hiện diện, không có trường hợp cho phép hợp lệ | Không xác nhận khoảng mới; đề xuất đổi giờ hoặc chuyển điều phối |
| `VI_PHẠM_PHỤ_THUỘC` | Không nhất thiết có giao thời gian nhưng chưa đạt điều kiện trước-sau hoặc chuyển tiếp | Không xác nhận phương án chưa đủ điều kiện |
| `CHỒNG_LẤN_ĐƯỢC_DUYỆT` | Có giao thời gian nhưng nằm đúng phạm vi một trường hợp phối hợp đã phê duyệt | Giữ kết quả phát hiện và căn cứ cho phép, không xóa dấu vết |
| `CHƯA_ĐỦ_CĂN_CỨ` | Định danh, thời gian, trạng thái nguồn hoặc độ bao phủ chưa đủ để kết luận | Lưu chờ xử lý theo chính sách, không trả “không xung đột” |
| `KHÔNG_PHÁT_HIỆN_TRONG_PHẠM_VI` | Dữ liệu đủ theo phạm vi được công bố và mọi kiểm tra áp dụng đều đạt | Có thể sang bước xác nhận, vẫn phải kiểm tra lại tại lúc ghi nhận |

Cụm từ “trong phạm vi” quan trọng: không có hệ thống nào được tuyên bố đã kiểm tra tất cả cơ sở ngoài mạng lưới khi không có quyền và nguồn dữ liệu để làm việc đó.

### 6.1. Không chồng lấn vẫn có thể không khả thi

Giả sử A kết thúc lúc 09:30 và B bắt đầu lúc 09:40. Hai khoảng không giao nhau. Nhưng nếu chính sách chuyển cơ sở A → B yêu cầu tối thiểu 25 phút, khoảng trống 10 phút chưa đạt.

```text
Ràng buộc chuyển tiếp:
B.start >= A.end + thời_gian_chuyển_tiếp_được_duyệt

Ràng buộc thứ tự vận hành ví dụ:
B.start >= mốc_hoàn_tất_bước_A + khoảng_bàn_giao_được_duyệt
```

Thời gian chuyển tiếp có thể có hướng, phụ thuộc cơ sở và loại hình tham gia. Không mặc định hai cơ sở bằng không phút, không mặc định lịch từ xa cho phép thực hiện song song. Nếu thiếu thông số bắt buộc, yêu cầu điều phối xác minh thay vì tự ước lượng.

Khi có nhiều điều kiện, phải kiểm tra tất cả và làm rõ chúng song song hay nối tiếp. Không tự chọn cộng thời lượng hoặc lấy giá trị lớn nhất khi quy trình chưa định nghĩa. Giờ kết thúc lịch cũng không chứng minh một tài liệu phụ thuộc đã được phát hành: nếu bước sau cần một kết quả hợp lệ, phải kiểm tra đúng trạng thái và phiên bản được phép sử dụng. Kết quả bị điều chỉnh làm phát sinh đánh giá lại phụ thuộc, không cho phép sửa ngược lịch sử để che việc sử dụng phiên bản trước.

### 6.2. Trường hợp cho phép phải tồn tại trước khi áp dụng

Ví dụ giả lập được phép: hai dòng dịch vụ cùng thuộc **một phiên phối hợp**, người bệnh có mặt một nơi, các thành phần được tổ chức cung cấp đồng thời theo mẫu vận hành đã được phê duyệt. Hai khoảng trên lịch có thể giao nhau nhưng không đòi hỏi người bệnh ở hai nơi.

Một căn cứ cho phép tối thiểu cần có:

- Mã và phiên bản chính sách, chủ sở hữu, người phê duyệt, thời gian hiệu lực.
- Phạm vi cặp dịch vụ hoặc mẫu phiên phối hợp, cơ sở, vai trò tham gia.
- Mã phiên phối hợp cụ thể và các lịch/lần thực hiện được bao phủ.
- Điều kiện hiện diện, tài nguyên, phụ thuộc và quyền áp dụng.
- Thời điểm kiểm tra, người áp dụng và lý do; thay đổi quan trọng phải kiểm tra lại.

Một ghi chú tự do “khách đồng ý”, quyền đặt vượt công suất phòng hoặc quyền quản trị hệ thống **không** là căn cứ bỏ qua việc một người phải hiện diện đồng thời ở hai địa điểm. Không dùng nhãn ưu tiên chuyên môn để hệ thống tự chọn dịch vụ nào được giữ, dịch vụ nào bị hủy. Khi cần quyết định ngoài quy tắc vận hành đã có, chuyển đúng đầu mối có thẩm quyền; bài học không quy định quyết định chuyên môn đó.

## 7. Quy trình phát hiện và ghi nhận

```mermaid
flowchart TD
    A[Nhận yêu cầu tạo hoặc đổi lịch] --> B[Kiểm tra quyền và người thụ hưởng]
    B --> C{Định danh đã xác minh?}
    C -- Chưa --> X[Lưu chờ xử lý theo chính sách]
    C -- Có --> D[Lấy cam kết hiện hành trong phạm vi được phép]
    D --> E{Dữ liệu đủ và nguồn đủ mới?}
    E -- Không --> X
    E -- Có --> F[Chuẩn hóa các đoạn cần hiện diện]
    F --> G[Tính giao thời gian và kiểm tra phụ thuộc]
    G --> H{Có giao thời gian?}
    H -- Có --> I{Có căn cứ cho phép còn hiệu lực?}
    I -- Không --> J[Trả xung đột và phương án điều phối]
    I -- Có --> K[Giữ căn cứ chồng lấn được duyệt]
    H -- Không --> L{Mọi phụ thuộc đều đạt?}
    K --> L
    L -- Không --> J
    L -- Có --> M[Kiểm tra lại và ghi nhận có kiểm soát đồng thời]
    M --> N{Dữ liệu hoặc phiên bản đã đổi?}
    N -- Có --> D
    N -- Không --> O[Xác nhận rồi phát sự kiện và ghi dấu vết]
```

### 7.1. Thời điểm kích hoạt

Kiểm tra ở thời điểm tìm/chọn giờ chỉ là phản hồi sớm. Cần kiểm tra lại khi:

- Cấp giữ chỗ, xác nhận giữ chỗ hoặc xác nhận lịch trực tiếp.
- Đổi người thụ hưởng, đổi giờ, cơ sở, đoạn tham gia hoặc dịch vụ trong một lịch.
- Gia hạn giữ chỗ hoặc xác nhận sau khi giữ chỗ hết hạn.
- Nguồn chủ quản chấp nhận hủy, thay thế hoặc cập nhật hiện diện thực tế.
- Liên kết định danh được sửa sau quy trình phê duyệt.
- Nhận một lịch còn hiệu lực hoặc sửa lịch từ kênh/cơ sở khác.
- Chính sách phối hợp, phụ thuộc hoặc phạm vi hiệu lực liên quan thay đổi.

Mỗi lần chạy lại phải xác định phiên bản dữ liệu và chính sách đã dùng. Một cảnh báo cũ không được tái sử dụng như quyết định hợp lệ sau khi lịch đã đổi.

### 7.2. Chống xác nhận đồng thời ở mức nghiệp vụ

Giả sử ứng dụng và tổng đài cùng đề nghị hai lịch chồng nhau của `NB-X017`. Hai thao tác “kiểm tra rồi lưu” tách rời có thể đều thành công dù từng thao tác kiểm tra không sai.

Yêu cầu BA cần nêu bất biến:

> Sau khi xác nhận, không tồn tại hai cam kết còn hiệu lực cùng đòi hỏi sự hiện diện không được phép chồng lấn của một người bệnh trong phạm vi điều phối đã cam kết bao phủ.

Đội kỹ thuật lựa chọn cơ chế phù hợp, nhưng phải chứng minh được việc kiểm tra và ghi nhận không tạo khoảng trống cạnh tranh giữa các kênh. Một thiết kế có thể dùng đầu mối giữ chỗ chung theo người bệnh và kiểm soát phiên bản lịch; mọi kênh trong phạm vi phải tuân thủ. Chỉ khóa một ô phòng tại một cơ sở không bảo vệ bất biến này.

Yêu cầu gửi lại với cùng mã chống lặp phải trả về kết quả của cùng giao dịch hợp lệ, không tạo lịch mới. Đổi lịch cần bảo vệ lịch cũ trong lúc tìm phương án thay thế và ghi nhận thay đổi theo cách không tạo hai cam kết sai hoặc làm mất lịch cũ khi phương án mới thất bại.

Nếu cơ sở khác mất kết nối, bản sao cũ không chứng minh hiện tại còn trống. Chính sách giả lập ở đây chuyển yêu cầu mới sang chờ xác minh, chưa xác nhận không xung đột xuyên cơ sở. Khi kết nối phục hồi, đối chiếu sự kiện, kiểm tra lại và giao đầu mối xử lý nếu phát hiện va chạm; không âm thầm hủy lịch người bệnh.

## 8. Sản phẩm mẫu: điều phối chồng lấn giữa ứng dụng và tổng đài

### 8.1. Dữ kiện đầu vào

Tất cả dữ liệu dưới đây là giả lập, cùng ngày **20/08/2030**, giờ `Asia/Ho_Chi_Minh`, độ lệch `+07:00`.

- Người bệnh đã xác minh: `NB-X017`.
- Hồ sơ `CS-A/PA-017` và `CS-B/PB-091` đã liên kết tới người này theo `ID-v7`.
- Kênh ứng dụng, tổng đài và hai cơ sở cùng nằm trong phạm vi điều phối được phép của tình huống.
- Thời điểm kiểm tra ban đầu: `08:52`.
- Trong nhánh chính, cả hai lịch ở `CS-A`, cần người bệnh hiện diện toàn bộ khoảng.
- Chính sách vận hành giả lập `QT-12/v2`: bước B chỉ được bắt đầu sau thời điểm kết thúc dự kiến bước A ít nhất 10 phút để bàn giao hành chính. Chính sách này không phải chỉ dẫn chuyên môn.
- Không có trường hợp phối hợp cho phép A và B chồng lấn.
- Đây là ca đối soát dữ liệu: nguồn cũ đã cấp giữ chỗ B trước khi hoàn tất kiểm tra xuyên kênh. Sự tồn tại của hai bản ghi đầu vào là bất thường cần xử lý, không phải trạng thái đạt bất biến. Luồng mới phải ngăn tình trạng này ngay khi cấp giữ chỗ bảo vệ thời gian người bệnh.
- Nguồn trả dữ liệu hiện hành, không có cam kết khác của người bệnh trong cửa sổ cần kiểm tra.

| Mã lịch | Lần thực hiện | Hồ sơ nguồn | Kênh | Trạng thái | Đoạn hiện diện | Cơ sở |
|---|---|---|---|---|---|---|
| `LH-A01` | `TH-A01`, dịch vụ A | `CS-A/PA-017` | Ứng dụng | Đã xác nhận | `[09:00,09:30)` | `CS-A` |
| `LH-B01` | `TH-B01`, dịch vụ B | `CS-B/PB-091` | Tổng đài | Giữ chỗ đến `08:55` | `[09:20,09:50)` | `CS-A` |

Bảng nguồn hồ sơ không quyết định nơi thực hiện. Hồ sơ B thuộc nguồn `CS-B`, nhưng lịch B trong nhánh chính được đặt tại `CS-A`. Cần giữ riêng hai thuộc tính này.

### 8.2. Chuỗi xử lý

1. Xác thực nhân viên tổng đài và quyền đặt cho `NB-X017`. Dùng `ID-v7` để lấy đúng lịch của hai hồ sơ nguồn.
2. Kiểm tra `LH-B01` còn thời hạn giữ chỗ theo máy chủ; `08:52 < 08:55`, nên khoảng này vẫn là một cam kết tạm đang được bảo vệ.
3. Tính phần giao: bắt đầu lớn hơn là `09:20`, kết thúc nhỏ hơn là `09:30`. Thời lượng giao bằng **10 phút**.
4. Không có căn cứ cho phép. Phương án B lúc `09:20` không được xác nhận.
5. Thử B lúc `[09:30,10:00)`: phần giao với A rỗng, nhưng khoảng bàn giao bằng 0 phút, chưa đạt `QT-12/v2`.
6. Thử B lúc `[09:40,10:10)`: không giao thời gian, khoảng bàn giao bằng 10 phút. Trong phạm vi dữ liệu giả định đã cho, phương án này đạt kiểm tra thời gian và phụ thuộc.
7. Kiểm tra thêm điều kiện tài nguyên, quyền đặt và các quy tắc còn áp dụng. Đạt kiểm tra người bệnh không bảo đảm phòng, thiết bị hoặc nhân sự còn chỗ.
8. Người có quyền chọn phương án B mới. Tại `08:54`, đầu mối điều phối kiểm tra lại phiên bản lịch, hạn giữ chỗ và mọi điều kiện trước khi xác nhận thay thế; không chỉ dùng kết quả tính ở `08:52`.
9. Xác nhận B mới, giải phóng đúng khoảng B cũ và phát thông báo theo phạm vi được phép. Lưu các phiên bản trước/sau cùng căn cứ đổi giờ. Không hủy A.

Dấu vết quyết định tối thiểu:

```text
Mã xử lý: XL-017
Đối tượng: NB-X017; liên kết định danh ID-v7
Lịch so sánh: LH-A01/phiên bản hiện hành và LH-B01/phiên bản đề nghị
Phát hiện ban đầu: giao [09:20,09:30), 10 phút
Phụ thuộc áp dụng: QT-12/v2, bàn giao tối thiểu 10 phút
Phương án được chọn: B [09:40,10:10)
Kết quả tại lúc ghi nhận: đã kiểm tra lại, đủ điều kiện trong phạm vi đã nêu
Tham chiếu kiểm toán: người thao tác, thời điểm, nguồn, phiên bản trước/sau
```

Đây là dữ liệu kiểm toán có kiểm soát truy cập, không phải toàn bộ nội dung được đưa lên thông báo tổng đài hoặc tin nhắn.

### 8.3. Các nhánh độc lập để kiểm chứng

Các nhánh sau thay đổi điều kiện của ca chính; **không cộng dồn** chúng thành một lịch của cùng ngày.

| Nhánh | Thay đổi dữ kiện | Kết quả cần có |
|---|---|---|
| Hết hạn giữ chỗ | Chỉ xác nhận B cũ tại `08:56`, chưa từng xác nhận trước đó | Không dùng giữ chỗ hết hạn; cấp lại và kiểm tra mới, có thể đã hết khả dụng |
| Chồng qua cơ sở | B ở `CS-B`, `[09:20,09:50)`, cùng định danh đã xác minh | Vẫn phát hiện giao 10 phút; khác cơ sở không miễn kiểm tra |
| Không giao nhưng thiếu di chuyển | B ở `CS-B`, `[09:40,10:10)`; nhánh này chỉ áp dụng quy tắc chuyển tiếp A → B tối thiểu 25 phút, không áp dụng bàn giao `QT-12/v2` | Không giao khoảng nhưng gap 10 < 25; nếu không có ràng buộc khác, sớm nhất là `09:55` |
| Trùng bản tin | Tích hợp gửi lại đúng `LH-A01/TH-A01`, cùng phiên bản | Nhận diện cùng một cam kết, không tạo xung đột với chính nó |
| Cùng số điện thoại | B thuộc `NB-X018` đã xác minh riêng | Không kết luận xung đột người bệnh với A; quyền tài nguyên vẫn kiểm tra riêng |
| Chưa liên kết hồ sơ | B dùng hồ sơ chưa được xác minh liên kết | Chờ xác minh định danh; không đoán cùng người và không trả “đã kiểm tra đầy đủ” |
| Nguồn không sẵn sàng | Không lấy được lịch hiện hành từ một nguồn bắt buộc | Kết quả chưa đủ căn cứ; áp dụng quy trình chờ thay vì bỏ qua nguồn đó |
| Sửa liên kết sau xác nhận | Hồ sơ B được phê duyệt liên kết vào `NB-X017` sau khi hai lịch đã tồn tại | Chạy lại phát hiện, mở việc điều phối và giữ dấu vết; không tự hủy hoặc gộp lịch |

### 8.4. Nhánh phối hợp đã được phê duyệt

Một tình huống độc lập khác có hai dịch vụ C và D, cùng `NB-X017`, cùng cơ sở và cùng phiên phối hợp `PH-09`:

```text
C: [10:30,11:00)
D: [10:40,10:50)
Chính sách PC-03/v1 còn hiệu lực cho đúng C + D tại cơ sở đó.
Người bệnh ở một nơi trong phiên phối hợp; mẫu hiện diện đã được phê duyệt.
Các tài nguyên và phụ thuộc đã được kiểm tra riêng và đều đạt.
Người áp dụng có đúng quyền điều phối phiên PH-09.
```

Bộ kiểm tra vẫn tính được giao 10 phút. Kết quả là `CHỒNG_LẤN_ĐƯỢC_DUYỆT` kèm `PC-03/v1` và `PH-09`, không phải “không chồng lấn”. Đổi D sang cơ sở khác, bỏ liên kết phiên phối hợp hoặc thay một dịch vụ ngoài phạm vi chính sách làm căn cứ cũ không còn đủ; phải kiểm tra lại, không kế thừa nút “bỏ qua” trước đó.

### 8.5. Bộ đầu ra nghiệm thu và lý do thiết kế

Đầu ra hoàn chỉnh của **nhánh chính** sau quyết định hợp lệ lúc `08:54` gồm:

| Thành phần | Trạng thái cuối cần kiểm chứng |
|---|---|
| `LH-A01/TH-A01` | Vẫn đã xác nhận tại `CS-A`, `[09:00,09:30)`; không bị hủy hay đổi người bệnh |
| `LH-B01/TH-B01` | Phiên bản mới đã xác nhận tại `CS-A`, `[09:40,10:10)`; cùng lần thực hiện, không tạo lịch sao thứ hai |
| Khoảng B cũ | `[09:20,09:50)` không còn chiếm thời gian sau thay thế; phiên bản cũ vẫn tra được trong lịch sử có quyền |
| Kết quả kiểm tra | Phương án B cũ: `XUNG_ĐỘT_HIỆN_DIỆN`; phương án tiếp giáp `09:30`: `VI_PHẠM_PHỤ_THUỘC`; phương án `09:40`: `KHÔNG_PHÁT_HIỆN_TRONG_PHẠM_VI` khi đủ mọi điều kiện |
| Dấu vết `XL-017` | Liên kết `ID-v7`, các phiên bản lịch, phạm vi nguồn, thời điểm máy chủ, căn cứ `QT-12/v2`, người thao tác và kết quả ghi nhận trước/sau |
| Phản hồi | Chỉ gửi thông tin lịch được quyền quản lý; người ngoài quyền nhận thông báo tối thiểu và mã chuyển điều phối |

Các lựa chọn thiết kế cần bảo vệ:

1. **Tách nơi cấp hồ sơ khỏi nơi thực hiện:** hồ sơ `CS-B/PB-091` vẫn có thể đặt tại `CS-A`. Nếu lấy nơi cấp làm nơi thực hiện, hệ thống sẽ áp nhầm quy tắc di chuyển và sinh giờ thay thế sai.
2. **Tách giao thời gian khỏi phụ thuộc:** dùng công thức nửa kín để không báo giả khi tiếp giáp, rồi kiểm tra `QT-12/v2` riêng. Nhờ vậy BA giải thích được vì sao `09:30` chưa đạt dù không chồng.
3. **Thay thế có kiểm soát và kiểm tra lại:** kết quả lúc `08:52` không đủ cho việc ghi lúc `08:54`. Giữ lịch sử, kiểm tra phiên bản và thay thế đúng cam kết giúp tránh mất lịch cũ hoặc tạo bản sao khi hai kênh thao tác.
4. **Căn cứ ngoại lệ có phiên bản và phạm vi:** nhánh `PH-09` giữ kết quả giao 10 phút cùng `PC-03/v1`. Thay đổi cơ sở hoặc thành phần phiên làm phát sinh đánh giá mới, không biến ngoại lệ thành quyền bỏ qua vô hạn.

Tiêu chí chấp nhận gắn trực tiếp với sản phẩm:

| Mã | Given (đã có) | When (khi) | Then (phải đạt) |
|---|---|---|---|
| SP-01 | Hai hồ sơ đã liên kết `ID-v7`, B cũ còn giữ chỗ lúc `08:52` | Đánh giá A và B cũ | Phát hiện `[09:20,09:30)` bằng 10 phút; chưa xác nhận B cũ |
| SP-02 | A kết thúc `09:30`, áp dụng bàn giao 10 phút | Thử lần lượt B `09:30` và `09:40` | Phương án đầu bị chặn vì phụ thuộc; phương án sau đạt kiểm tra thời gian, chưa mặc nhiên đạt tài nguyên |
| SP-03 | B mới đã được chọn, mọi điều kiện tại `08:54` đều đạt | Ghi nhận thay thế | Chỉ một phiên bản B hiện hành chiếm lịch; A giữ nguyên, B cũ được giải phóng và còn lịch sử |
| SP-04 | Nhánh độc lập có `PH-09`, `PC-03/v1` đúng phạm vi | Đánh giá C và D | Ghi `CHỒNG_LẤN_ĐƯỢC_DUYỆT`, không trả “không có giao thời gian” |

Nếu dữ liệu hoặc phiên bản đổi ở SP-03, không ghi đè bằng kết quả cũ: lấy dữ liệu hiện hành và đánh giá lại. Nếu thao tác thay thế không thành công, không âm thầm làm mất cam kết cũ; chuyển xử lý theo trạng thái có thẩm quyền và lưu lần thất bại.

## 9. Quyền truy cập và giới hạn thông tin trong cảnh báo

Bộ kiểm tra có thể được cấp quyền nghiệp vụ để đánh giá lịch xuyên cơ sở nhưng người gọi chưa chắc được xem mọi chi tiết mà bộ kiểm tra đã dùng. Cần tách **quyền đánh giá** khỏi **quyền tiết lộ kết quả chi tiết**.

| Vai trò giả lập | Thông tin có thể cần | Điều không tự động được xem |
|---|---|---|
| Nhân viên đặt lịch đúng người bệnh | Kết quả có thể xác nhận hay cần điều phối, các giờ thay thế được phép | Chỉ định, kết quả, chẩn đoán hoặc tên dịch vụ ngoài phạm vi |
| Điều phối viên được phân công | Lịch và đoạn hiện diện liên quan trong phạm vi nhiệm vụ | Toàn bộ hồ sơ người bệnh không liên quan |
| Người bệnh/người đại diện hợp lệ | Lịch mà họ được phép quản lý, cách chọn lại giờ | Hồ sơ hoặc lịch của thành viên khác chưa ủy quyền |
| Nhân viên thu ngân | Ảnh hưởng đã được duyệt tới khoản thu, yêu cầu hoàn hoặc phân bổ trách nhiệm | Chi tiết lịch hạn chế nếu không cần cho nhiệm vụ |
| Người kiểm toán được cấp quyền | Diễn biến và căn cứ quyết định cần kiểm tra | Quyền sửa lịch hoặc cấp căn cứ cho phép mới |

Ví dụ thông báo cho người không có quyền xem lịch bị hạn chế:

> “Chưa thể xác nhận khung giờ này. Vui lòng chọn giờ khác hoặc chuyển điều phối với mã xử lý XL-017.”

Nếu chỉ việc tiết lộ rằng có một lịch khác cũng vượt quyền, không dùng câu “người bệnh đang có lịch tại cơ sở B”. Thời gian bận cụ thể cũng là thông tin cần phân quyền, không phải luôn được phép trả về. Đầu mối điều phối được cấp quyền mới nhận chi tiết qua kênh phù hợp.

Không cho tra cứu thời gian bận của người bất kỳ bằng số điện thoại hoặc mã hồ sơ đoán được. Mỗi lần kiểm tra phải gắn với phiên đã xác thực, đúng người thụ hưởng và mục đích được phép. Không đưa chi tiết dịch vụ vào URL, thông báo nổi, email/SMS hay nhật ký vận hành dùng chung. Nhật ký kiểm toán chi tiết được bảo vệ riêng, chỉ lưu dữ liệu cần thiết cho truy vết và có chính sách lưu giữ phù hợp.

FHIR cung cấp mô hình trao đổi dữ liệu nhưng không tự thực thi chính sách bảo mật của cơ sở. Tài liệu bảo mật của HL7 nhấn mạnh xác thực, kiểm soát truy cập và kiểm toán; thiết kế triển khai phải quyết định ai được thực hiện và xem từng thao tác. Các ma trận quyền trên là mô hình học tập của bài, không phải kết luận pháp lý. [HL7 FHIR R4: Security](https://hl7.org/fhir/R4/security.html)

## 10. Đổi lịch không tự thay đổi viện phí và kết quả

Phát hiện chồng lấn là căn cứ điều phối, không phải lệnh tài chính hay lệnh sửa hồ sơ chuyên môn.

Ví dụ độc lập: dịch vụ B có khoản thu/phải thu giả lập **500.000 đồng**, trong đó người bệnh chịu **200.000 đồng**, bên bảo hiểm dự kiến chịu **300.000 đồng** theo dữ kiện đã duyệt của tình huống. Chỉ đổi giờ B mà không đổi quyền lợi hoặc giá thì không được tự chuyển 300.000 đồng sang người bệnh.

Nếu người có quyền chọn hủy một dịch vụ đã thu tiền:

1. Ghi quyết định hủy và trạng thái giải phóng lịch theo nguồn chủ quản.
2. Mở bước đối chiếu phần đã thu, phần bên nào chịu, điều kiện hoàn và người phê duyệt theo chính sách tài chính riêng.
3. Gắn chứng từ hoặc yêu cầu hoàn vào đúng dịch vụ, không ghi đè khoản thu cũ và không tự khẳng định tiền đã hoàn.
4. Không tự hủy chỉ định, lượt khám hoặc kết quả đã phát hành chỉ vì lịch bị hủy/đổi. Các đối tượng đó có quy trình và quyền hạn riêng.
5. Nếu một kết quả là điều kiện của lịch sau và kết quả được điều chỉnh, lưu tham chiếu phiên bản liên quan, yêu cầu đầu mối có thẩm quyền đánh giá lại phụ thuộc. Không sửa dữ liệu kết quả qua màn hình đặt lịch.

Nhờ vậy, thay đổi lịch không làm mất dấu ai đã trả, ai còn phải trả hoặc dữ liệu nào đã được sử dụng tại thời điểm ra quyết định.

## 11. Tiêu chí chấp nhận mẫu cho nghiệp vụ

| Mã | Điều kiện kiểm chứng | Kết quả mong đợi |
|---|---|---|
| AC-01 | Hai hồ sơ có liên kết đã xác minh cùng người; hai khoảng giao nhau | Phát hiện trên tập lịch hợp nhất được phép, bất kể kênh tạo |
| AC-02 | A kết thúc đúng lúc B bắt đầu | Không báo chồng lấn theo khoảng nửa kín; vẫn kiểm tra phụ thuộc |
| AC-03 | B nằm hoàn toàn trong A | Phát hiện được, không chỉ dò xem giờ bắt đầu có bằng nhau |
| AC-04 | Hai mã cục bộ giống nhau nhưng khác nơi cấp và chưa được xác minh | Không suy đoán cùng người; đưa về quy trình xác minh phù hợp |
| AC-05 | Một yêu cầu gửi lại cùng khóa chống lặp hoặc cùng phiên bản nguồn | Không tạo lịch thứ hai, không tự báo xung đột với chính nó |
| AC-06 | Hai yêu cầu chồng nhau cùng được gửi từ hai kênh | Không thể cùng xác nhận trái bất biến; yêu cầu không đạt nhận kết quả xử lý rõ ràng |
| AC-07 | Mất nguồn lịch bắt buộc hoặc liên kết định danh chưa rõ | Không trả kết quả “không phát hiện” như đã bao phủ đầy đủ |
| AC-08 | Chồng lấn đúng phiên phối hợp được duyệt | Ghi chồng lấn được duyệt với căn cứ, phạm vi và phiên bản; không xóa phát hiện |
| AC-09 | Người gọi không có quyền xem chi tiết lịch khác | Không lộ tên dịch vụ, cơ sở hoặc giờ bận ngoài quyền qua phản hồi và thông báo |
| AC-10 | Đổi lịch hoặc hủy dịch vụ đã thu tiền | Lịch sử, khoản thu và phân bổ bên chịu không bị ghi đè; xử lý tài chính qua quy trình riêng |
| AC-11 | Lịch qua nửa đêm hoặc hai nguồn dùng độ lệch giờ khác nhau | So sánh đúng thời điểm, không lọt do lọc cùng ngày hoặc so chuỗi giờ |
| AC-12 | Sau gộp/tách hồ sơ đã phê duyệt hoặc sửa phiên bản lịch | Kiểm tra lại cam kết liên quan và lưu dấu vết quyết định mới |

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra trùng giờ bắt đầu | B có thể bắt đầu sau nhưng vẫn nằm trong A | So sánh hai đầu mút của từng đoạn hiện diện |
| Dùng điều kiện biên đóng cho mô hình nửa kín | Hai lịch tiếp giáp bị báo giao giả | Dùng dấu `<` theo công thức; kiểm tra chuyển tiếp riêng |
| Dùng tên/số điện thoại làm định danh người bệnh | Có thể nhầm người thân hoặc người trùng tên | Dùng mã kèm phạm vi và liên kết đã xác minh |
| Chỉ tra lịch tại cơ sở đang đặt | Bỏ sót xung đột xuyên cơ sở trong mạng lưới được phép | Công bố phạm vi nguồn, liên kết định danh và điều phối chung |
| Cứ có nhiều dịch vụ là yêu cầu hiện diện liên tục | Nhầm thời gian xử lý nội bộ với thời gian tham gia | Dùng mẫu đoạn hiện diện được duyệt, không tự suy đoán |
| Cho phép bỏ qua vì người bệnh đã trả tiền | Thanh toán không tạo thêm khả năng hiện diện | Tách xử lý lịch khỏi nghĩa vụ tài chính |
| Bất kỳ quản trị viên nào cũng được cho chồng | Quyền kỹ thuật không phải quyền phê duyệt nghiệp vụ | Kiểm tra đúng chính sách, vai trò, phạm vi và hiệu lực |
| Kiểm tra một lần ở màn hình chọn giờ | Dữ liệu có thể đổi trước lúc xác nhận | Kiểm tra lại khi ghi nhận và bảo vệ cạnh tranh giữa các kênh |
| Hiện toàn bộ lịch khác để giải thích | Có thể lộ thông tin ngoài mục đích và quyền hạn | Trả kết quả tối thiểu, chuyển đầu mối điều phối được cấp quyền |
| Coi hủy lịch là đã hoàn tiền hoặc xóa kết quả | Trộn lẫn các vòng đời độc lập | Giữ liên kết, chứng từ và xử lý từng quy trình có thẩm quyền |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với sản phẩm mẫu; không cộng dồn các lịch giữa các bài. Tất cả dữ liệu là giả lập.

### Bài 1: Phân biệt giao thời gian và phụ thuộc

Dữ kiện giả lập độc lập, cùng người bệnh đã xác minh, cùng ngày, cùng múi giờ, tất cả lịch hiện hành và không có ngoại lệ được duyệt:

- A cần hiện diện `[14:00,14:40)` tại cơ sở M.
- B đề nghị `[14:40,15:00)` tại cơ sở M.
- C đề nghị `[14:30,14:50)` tại cơ sở M.
- D đề nghị `[14:50,15:10)` tại cơ sở N.
- Mỗi phương án B, C, D được xét **riêng với A**, không cùng tồn tại.
- Với B và C, quy trình yêu cầu bàn giao tối thiểu 5 phút sau A.
- Với D, chỉ áp dụng chuyển tiếp M → N tối thiểu 20 phút; không áp dụng thêm bàn giao 5 phút.

Yêu cầu:

1. Tính phần giao của A với từng phương án.
2. Phân loại lỗi chồng lấn và lỗi phụ thuộc.
3. Đề xuất giờ bắt đầu sớm nhất của từng phương án nếu giữ nguyên thời lượng và không có cam kết/tài nguyên khác.
4. Viết một tiêu chí chấp nhận bảo đảm không báo B là chồng lấn chỉ vì tiếp giáp.

### Bài 2: Qua nửa đêm, khác độ lệch giờ và dữ liệu lỗi

Cùng người bệnh đã xác minh, các nguồn hiện hành, chưa có ngoại lệ phối hợp; chỉ xét giao thời gian, chưa xét chuyển tiếp. Mỗi dòng là một nhánh độc lập và cần người bệnh hiện diện toàn bộ khoảng:

| Nhánh | A | B |
|---|---|---|
| T1 | `[2030-08-20T23:50:00+07:00, 2030-08-21T00:20:00+07:00)` | `[2030-08-20T17:10:00Z, 2030-08-20T17:30:00Z)` |
| T2 | `[2030-08-20T09:00:00+07:00, 2030-08-20T09:30:00+07:00)` | `[2030-08-20T02:30:00Z, 2030-08-20T03:00:00Z)` |
| T3 | A hợp lệ như T2 | `[2030-08-20T11:00:00+07:00, 2030-08-20T11:00:00+07:00)` |
| T4 | A hợp lệ như T2 | `[2030-08-20T12:15:00+07:00, 2030-08-20T12:00:00+07:00)` |

Yêu cầu:

1. Với T1 và T2, viết hai khoảng trên cùng trục UTC, tính phần giao và đổi phần giao về giờ `+07:00`.
2. Với T3 và T4, nêu kết quả kiểm tra đầu vào và hành động kế tiếp; không tự sửa giờ.
3. Viết một tiêu chí chấp nhận ngăn bỏ sót T1 do chỉ tra cùng ngày bắt đầu và một ghi chú tích hợp phân biệt quy ước nửa kín với `FHIR Period`.

### Bài 3: Định danh và giới hạn tiết lộ

Một nhân viên được phép đặt cho người bệnh có hồ sơ `M/H-003`. Hệ thống trả về một hồ sơ `N/H-003` cùng số điện thoại nhưng chưa có liên kết định danh được xác minh. Nhân viên chỉ có quyền xem lịch tại M. Nguồn N vẫn hoạt động.

Yêu cầu:

1. Nêu dữ kiện nào còn thiếu để kết luận hai lịch thuộc cùng người.
2. Xác định việc nào nhân viên đặt lịch được làm và việc nào phải chuyển đầu mối định danh/điều phối.
3. Soạn phản hồi không làm lộ có hay không một lịch cụ thể ở N.
4. Mô tả điều kiện chạy lại sau khi đầu mối có thẩm quyền đã phê duyệt liên kết.

### Bài 4: Căn cứ phối hợp và biên hết hạn giữ chỗ

Ngày giả lập `03/09/2030`, giờ `+07:00`, người bệnh `NB-X028` đã xác minh. Tại cơ sở M, E đã xác nhận `[10:30,11:00)`, F đang giữ chỗ `[10:40,10:50)` đến `09:59`. Cả hai thuộc phiên `PH-22`; chính sách `PC-08/v3` đang có hiệu lực cho ngày này, đúng E + F tại M. Mẫu phiên cho phép hiện diện một nơi, người áp dụng có quyền, mọi điều kiện tài nguyên và phụ thuộc đều đạt. Dữ liệu hiện hành, không có cam kết khác. Giữ chỗ có hiệu lực khi giờ máy chủ nhỏ hơn hạn.

Xét riêng ba nhánh, không cộng dồn:

1. Xác nhận F lúc `09:58`, giữ nguyên các dữ kiện trên.
2. Cũng lúc `09:58`, nhưng đổi F sang cơ sở N ngoài phạm vi `PC-08/v3`; các dữ kiện khác không đổi.
3. Không đổi cơ sở, nhưng đến đúng `09:59` mới yêu cầu xác nhận F bằng giữ chỗ cũ.

Yêu cầu đầu ra: bảng ba dòng gồm phần giao, kết luận, hành động được phép và căn cứ phải lưu. Giải thích vì sao người bệnh đồng ý hoặc đã thanh toán không thay thế căn cứ phối hợp.

### Bài 5: Hai kênh xác nhận đồng thời

Ứng dụng gửi A `[16:00,16:30)` và tổng đài gửi B `[16:15,16:45)` cho cùng người bệnh. Mỗi bên kiểm tra khi chưa bên nào ghi nhận xong. Không có căn cứ cho phép chồng.

Yêu cầu: mô tả bất biến cần bảo vệ, điểm phải kiểm tra lại, kết quả dành cho yêu cầu không được xác nhận và dữ liệu kiểm toán cần lưu. Không giải quyết bằng cách tự hủy một lịch đã xác nhận sau đó mà không có quy trình điều phối.

<details>
<summary>Đáp án gợi ý Bài 1–5</summary>

### Bài 1

| Phương án riêng với A | Giao thời gian | Phụ thuộc | Phương án sớm nhất nếu giữ 20 phút |
|---|---|---|---|
| B `[14:40,15:00)` | Rỗng, hai khoảng tiếp giáp | Gap 0 < 5 phút, chưa đạt | `[14:45,15:05)` |
| C `[14:30,14:50)` | `[14:30,14:40)`, 10 phút | Chưa sau A đủ 5 phút | `[14:45,15:05)` |
| D `[14:50,15:10)` | Rỗng | Gap 10 < 20 phút chuyển M → N | `[15:00,15:20)` |

B và D chỉ vi phạm phụ thuộc ở phương án ban đầu; C vừa giao thời gian vừa chưa đạt điều kiện sau A. Các giờ mới đều dựa trên thời điểm A kết thúc `14:40` cộng đúng quy tắc của từng nhánh. Không cộng thêm bàn giao 5 phút cho D vì đề đã loại điều kiện đó.

Tiêu chí mẫu: **Given** A kết thúc `14:40` và B bắt đầu đúng `14:40`, dùng khoảng nửa kín, **When** kiểm tra giao thời gian, **Then** phần giao rỗng; kiểm tra bàn giao riêng vẫn trả chưa đạt 5 phút. Điều kiện `<` ngăn cảnh báo chồng lấn giả.

### Bài 2

- **T1:** A theo UTC là `[2030-08-20T16:50:00Z, 2030-08-20T17:20:00Z)`; B là `[2030-08-20T17:10:00Z, 2030-08-20T17:30:00Z)`. Giao `[17:10,17:20)` UTC ngày 20/08 bằng 10 phút, tương đương `[00:10,00:20)` ngày 21/08 tại `+07:00`. Có chồng lấn vì hai đoạn cùng yêu cầu hiện diện.
- **T2:** A là `[02:00,02:30)` UTC, B là `[02:30,03:00)` UTC cùng ngày 20/08. Giao rỗng; tại `+07:00` chúng tiếp giáp `09:30`. Kết luận chỉ là không giao thời gian, chưa khẳng định mọi điều kiện xác nhận đều đạt.
- **T3:** `start = end` không đạt quy tắc `start < end` của đoạn chiếm thời gian nội bộ. **T4:** `end < start` cũng không hợp lệ. Cả hai cần sửa/xác minh tại nguồn có thẩm quyền rồi chạy lại; không coi là “không xung đột” và không tự cộng thời lượng.
- Tiêu chí: **Given** A bắt đầu tối 20/08 và kết thúc sáng 21/08, **When** kiểm tra B sáng 21/08, **Then** tập ứng viên vẫn chứa A vì khoảng của A có thể giao B, không lọc riêng ngày bắt đầu. Ghi chú tích hợp: `[start,end)` là hợp đồng nội bộ; `Period` có ngữ nghĩa biên và độ chính xác riêng. Cần ánh xạ được thống nhất, không tự trừ một mili giây để biến đổi ngữ nghĩa. [HL7 FHIR R4: Period](https://hl7.org/fhir/R4/datatypes-definitions.html#Period)

### Bài 3

1. Còn thiếu liên kết đã xác minh giữa hai khóa có phạm vi `M/H-003` và `N/H-003`, cùng phiên bản/hiệu lực liên kết. Trùng phần mã hoặc số điện thoại không chứng minh cùng người.
2. Nhân viên được kiểm tra quyền đặt cho hồ sơ M, lưu yêu cầu chờ và chuyển đầu mối xác minh theo quy trình; không tự liên kết, gộp, hủy hoặc mở lịch N. Việc nguồn N hoạt động không cấp thêm quyền xem.
3. Phản hồi mẫu: “Chưa đủ căn cứ xác nhận khung giờ này. Yêu cầu cần được đầu mối có thẩm quyền kiểm tra thêm trước khi xác nhận.” Không nhắc rằng N có hay không có lịch, tên dịch vụ hay giờ bận.
4. Sau khi liên kết được phê duyệt, dùng phiên bản định danh mới, lấy lại lịch hiện hành trong phạm vi đánh giá được phép, kiểm tra giờ/trạng thái/phụ thuộc và kiểm tra lại khi ghi nhận. Liên kết định danh không tự mở rộng quyền tiết lộ cho nhân viên M.

### Bài 4

| Nhánh | Phần giao | Kết luận và hành động | Căn cứ lưu |
|---|---|---|---|
| 1: `09:58`, tại M | `[10:40,10:50)`, 10 phút | `CHỒNG_LẤN_ĐƯỢC_DUYỆT`; kiểm tra lại lúc ghi và có thể xác nhận F vì các điều kiện đề cho đều đạt | `PC-08/v3`, `PH-22`, phạm vi E + F tại M, phiên bản dữ liệu, quyền người áp dụng, giờ máy chủ và hạn giữ chỗ |
| 2: `09:58`, F sang N | Vẫn 10 phút | `XUNG_ĐỘT_HIỆN_DIỆN`; không xác nhận phương án này. Chuyển điều phối hoặc chọn giờ khác rồi kiểm tra đầy đủ | Phát hiện giao, thay đổi cơ sở, lý do chính sách cũ không bao phủ và quyết định xử lý |
| 3: đúng `09:59` | Hai đoạn dự kiến vẫn giao 10 phút | Giữ chỗ cũ đã hết hạn; không dùng nó để xác nhận. Cấp lại theo quy trình và chạy kiểm tra hiện hành; không bảo đảm cấp lại thành công | Hạn `09:59`, giờ yêu cầu, kết quả hết hạn, tham chiếu yêu cầu cấp lại và lần đánh giá mới nếu có |

Nhánh 3 không tiếp tục coi giữ chỗ hết hạn là cam kết đang bảo vệ thời gian. Tuy vậy, nếu thử cấp lại đúng phương án, vẫn phải đánh giá giao và căn cứ phối hợp còn hiệu lực ở lần mới. Đồng ý và thanh toán không thay đổi vị trí hiện diện, không bổ sung phạm vi cho `PC-08/v3` và không làm sống lại giữ chỗ cũ.

### Bài 5

- **Bất biến:** không cho cả A và B trở thành hai cam kết hiện hành đòi người bệnh hiện diện chồng nhau khi không có căn cứ được duyệt. Phần giao của hai đề nghị là `[16:15,16:30)`, 15 phút.
- **Điểm kiểm tra:** khi cấp giữ chỗ có bảo vệ thời gian người bệnh và ngay tại ghi nhận xác nhận. Các kênh phải dùng chung phạm vi điều phối và cơ chế bảo vệ bất biến; không chỉ khóa ô phòng riêng. Nếu phiên bản thay đổi, phải đọc và đánh giá lại.
- **Kết quả:** yêu cầu ghi hợp lệ trước có thể được xác nhận nếu mọi điều kiện khác đều đạt; yêu cầu còn lại nhận kết quả xung đột hoặc chờ điều phối theo chính sách. Không có quy tắc mặc định ứng dụng luôn thắng tổng đài. Gửi lại cùng khóa chống lặp không được tạo thêm lịch.
- **Dấu vết:** mã yêu cầu/khóa chống lặp, người thụ hưởng đã xác minh, kênh, phiên bản định danh/lịch, thời điểm kiểm tra và ghi, kết quả, căn cứ chính sách và người thao tác. Phản hồi mỗi kênh chỉ chứa thông tin nằm trong quyền của người nhận. Không tự hủy lịch đã xác nhận để che lỗi cạnh tranh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phòng còn chỗ và tài khoản đặt lịch giống nhau đều chưa đủ để kết luận người bệnh không có xung đột?
2. Nếu lịch có nhãn “đã xử lý” hoặc đã qua giờ kết thúc dự kiến, có thể coi người bệnh chắc chắn đang rảnh không? Dữ kiện nào còn cần?
3. Vì sao không được trả “không có xung đột trên toàn mạng lưới” khi một nguồn bắt buộc đang mất kết nối?
4. Mã hồ sơ hành chính, ID tài nguyên `Patient` và cơ sở thực hiện lịch có phải cùng một thuộc tính không?
5. Một lịch cần kết quả phiên bản K1 từ bước trước; sau đó kết quả được điều chỉnh thành K2. Bộ kiểm tra lịch có được ghi đè K1 hoặc tự quyết định nội dung K2 không?
6. Dịch vụ có giá giả lập 500.000 đồng, người bệnh chịu 200.000 đồng và bảo hiểm dự kiến chịu 300.000 đồng. Nếu chỉ đổi giờ mà giá và quyền lợi không đổi, phần ai chịu có tự đổi hoặc khoản thu có tự được hoàn không?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Phòng là tài nguyên khác với thời gian hiện diện của người bệnh; người bệnh có thể đang cần có mặt ở một dịch vụ khác. Một tài khoản cũng có thể đặt cho nhiều người được đại diện, nên phải xác định đúng người thụ hưởng và các cam kết của người đó, không so sánh theo người bấm đặt.
2. Không. Cần dữ liệu hiện diện thực tế và trạng thái từ nguồn chủ quản, nhất là khi hoạt động kéo dài. Nhãn xử lý lịch hoặc giờ dự kiến không chứng minh hoạt động đã kết thúc; khi thiếu dữ kiện đáng tin cậy cần điều phối, không tự đánh dấu người bệnh rảnh.
3. Thiếu nguồn làm giảm độ bao phủ, bản sao cũ có thể không chứa lịch mới. Trong chính sách giả lập, kết quả là `CHƯA_ĐỦ_CĂN_CỨ` và chờ xác minh; chỉ công bố phạm vi thực sự đã kiểm tra, không gọi thiếu dữ liệu là không có cam kết.
4. Không. Mã hành chính phải gắn phạm vi cấp và khác ID tài nguyên; cơ sở thực hiện là thuộc tính của lịch, có thể khác nơi cấp hồ sơ. Tách chúng tránh nhầm người và áp sai quy tắc chuyển cơ sở. Phân biệt định danh tài nguyên với mã hành chính được mô tả trong [HL7 FHIR R4: Patient](https://hl7.org/fhir/R4/patient.html).
5. Không. Bộ kiểm tra giữ tham chiếu K1 đã được sử dụng trong quyết định trước và yêu cầu đầu mối có thẩm quyền đánh giá lại phụ thuộc theo trạng thái, hiệu lực và phiên bản K2. Thay đổi kết quả thuộc vòng đời và quyền riêng; không sửa ngược lịch sử hoặc diễn giải nội dung chuyên môn tại màn hình đặt lịch.
6. Không. Theo đúng giả định, vẫn giữ 200.000 đồng và 300.000 đồng của hai bên; đổi giờ không tự tái phân bổ, hủy khoản thu hay hoàn tiền. Nếu có quyết định hủy cần quy trình tài chính riêng, đối chiếu chứng từ và phê duyệt; yêu cầu hoàn chưa chứng minh tiền đã được hoàn.

</details>

## Checklist nghiệm thu

- [ ] Đối tượng so sánh là người thụ hưởng đã xác minh; khóa cục bộ có phạm vi cấp, phiên bản liên kết và quyền đặt thay được kiểm tra riêng.
- [ ] Đã tách hồ sơ, lịch, lần thực hiện, lượt thực tế, chỉ định, kết quả và khoản thu; không tự gộp hay hủy đối tượng khác khi đổi lịch.
- [ ] Mọi đoạn hiện diện hợp lệ có `start < end`; đầu vào thiếu/sai đầu mút không được biến thành kết quả không xung đột.
- [ ] Kiểm thử giao một phần, chứa hoàn toàn, trùng toàn bộ và tiếp giáp bằng điều kiện nửa kín; bàn giao/chuyển tiếp được kiểm tra riêng.
- [ ] Kiểm thử qua nửa đêm và khác độ lệch giờ trên cùng trục thời gian; không lọc duy nhất theo ngày bắt đầu hay làm tròn trước so sánh.
- [ ] Đã công bố ngữ nghĩa biên và độ chính xác khi ánh xạ `Period`, không gán quy ước nửa kín nội bộ thành yêu cầu chung của FHIR.
- [ ] Ma trận trạng thái có phiên bản bao phủ giữ chỗ còn hạn/hết hạn, hủy chưa được chấp nhận, phiên bản cũ và hiện diện thực tế kéo dài.
- [ ] Căn cứ phối hợp có chính sách, phiên, phạm vi, hiệu lực và quyền áp dụng; thay đổi cơ sở/dịch vụ làm chạy lại kiểm tra.
- [ ] Mất nguồn hoặc liên kết chưa xác minh trả kết quả chưa đủ căn cứ theo chính sách, không tuyên bố kiểm tra đủ ngoài phạm vi được phép.
- [ ] Kiểm thử đồng thời xuyên kênh, gửi lại chống lặp và thay thế thất bại chứng minh không tạo cam kết sai hay làm mất lịch cũ.
- [ ] Cảnh báo, thông báo và nhật ký dùng chung không tiết lộ lịch hạn chế; nhật ký kiểm toán lưu đủ phiên bản, thời điểm, người thao tác và căn cứ trong vùng có quyền.
- [ ] Đổi lịch giữ nguyên phân bổ bên chịu theo giả định; hủy/hoàn tiền và điều chỉnh kết quả đi qua quy trình riêng có chứng từ, phê duyệt và lịch sử.

## Tài liệu tham khảo

Các nguồn chính thức sau đã được mở để đối chiếu mô hình khái niệm:

- [HL7 FHIR R4: Appointment, Detailed Descriptions](https://hl7.org/fhir/R4/appointment-definitions.html): phân biệt lịch, trạng thái lịch, thời điểm và thành phần tham gia.
- [HL7 FHIR R4: Patient](https://hl7.org/fhir/R4/patient.html): định danh hồ sơ và liên kết giữa hồ sơ người bệnh.
- [HL7 FHIR R4: Period](https://hl7.org/fhir/R4/datatypes-definitions.html#Period): ý nghĩa biên thời gian khi thiết kế ánh xạ.
- [HL7 FHIR R4: Security](https://hl7.org/fhir/R4/security.html): vai trò của xác thực, kiểm soát truy cập và kiểm toán trong triển khai.

Quy ước khoảng nửa kín, ma trận chiếm thời gian, thời lượng 5/10/20/25 phút, mã trạng thái nghiệp vụ, các căn cứ phối hợp và quyết định chờ xác minh trong bài là **thiết kế giả lập để luyện phân tích**. Không coi chúng là quy định bắt buộc của HL7, quy tắc bảo hiểm, kết luận pháp luật hoặc hướng dẫn chuyên môn y tế. Khi triển khai, BA phải làm rõ và được chủ quy trình phê duyệt những quy tắc thuộc phạm vi cơ sở.
