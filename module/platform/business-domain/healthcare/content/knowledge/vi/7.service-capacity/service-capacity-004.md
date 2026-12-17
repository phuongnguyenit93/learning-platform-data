# Giữ đồng thời nhiều tài nguyên cho cùng một cuộc hẹn

> **Trọng tâm bài học:** Xác định và cam kết đủ bộ nhân sự, phòng, thiết bị với đúng khoảng chiếm dụng cho một lịch hẹn. **Nguyên tắc cốt lõi:** Chỉ báo giữ thành công khi toàn bộ điều kiện đã được bảo đảm; xác nhận, hết hạn và hủy giữ phải tranh chấp trên cùng cam kết, không để lại giữ lẻ hoặc đặt trùng.

## Mục tiêu học tập

- Phân biệt lịch hẹn, bộ giữ tạm, phân bổ xác nhận và lượt khám để không suy diễn sai trạng thái phục vụ.
- Lập bộ tài nguyên khả thi, tính giao nhau theo khoảng nửa kín và kiểm tra tổng số đơn vị sử dụng so với năng lực.
- Đặc tả điều kiện tạo giữ, xác nhận, hết hạn và gửi lại yêu cầu bằng tiêu chí nghiệm thu quan sát được.
- Kiểm chứng tranh chấp nhiều kênh, thời điểm sát hạn và thu hồi thiếu bộ trong dữ liệu giả lập.
- Thiết kế cách xử lý gộp hồ sơ, hủy dịch vụ đã thu tiền và sửa kết quả mà không làm sai phân bổ, quyền truy cập hoặc nghĩa vụ từng bên.

Một cuộc hẹn có thể cần bác sĩ, phòng, thiết bị và nhân sự hỗ trợ cùng sẵn sàng. Nếu từng tài nguyên được giữ riêng, hệ thống có thể báo thành công khi mới giữ được phòng nhưng chưa giữ được máy. Người bệnh có lịch hẹn trên màn hình, còn cơ sở y tế không có đủ điều kiện vận hành để tiếp nhận đúng lịch.

Bài này phân tích cách giữ một **bộ tài nguyên hoàn chỉnh**, xử lý tranh chấp giữa nhiều yêu cầu đặt lịch và chuyển từ giữ tạm sang lịch đã xác nhận. Phạm vi là nghiệp vụ vận hành của cơ sở y tế: không xác định chỉ định chuyên môn, không hướng dẫn chẩn đoán hay điều trị. Các mã người bệnh, dịch vụ, thời lượng và tình huống dưới đây đều là dữ liệu giả lập.

## 1. Cuộc hẹn cần một tổ hợp khả thi, không chỉ một giờ còn trống

Trong bài này, “giữ đồng thời” có hai ý nghĩa cần tách biệt:

- **Đồng thời về cam kết:** hoặc giữ đủ bộ tài nguyên cần thiết cho cuộc hẹn, hoặc không giữ gì. Không để yêu cầu thất bại chiếm lại một phần tài nguyên.
- **Tương thích về thời gian:** từng tài nguyên được cấp trong đúng khoảng sử dụng của nó. Các khoảng này có thể khác nhau, không nhất thiết cùng bắt đầu và cùng kết thúc.

Một lịch hẹn lúc 09:00 có thể cần phòng từ trước đó để chuẩn bị và sau đó để hoàn tất công việc vận hành. Bác sĩ có thể chỉ cần hiện diện trong một phần thời gian. Chỉ tìm giao của các ô “09:00 còn trống” là chưa đủ.

### Phân biệt các đối tượng liên quan

| Đối tượng | Ý nghĩa trong nghiệp vụ | Quan hệ với giữ tài nguyên |
|---|---|---|
| Hồ sơ người bệnh | Định danh người bệnh và các dữ liệu được phép quản lý | Là đối tượng được hẹn; không phải một ô năng lực của cơ sở |
| Lịch hẹn | Cam kết thời điểm dự kiến và bộ điều kiện phục vụ | Là đối tượng gắn với bộ giữ tạm hoặc bộ phân bổ đã xác nhận |
| Lượt khám | Lần tiếp nhận, phục vụ thực tế | Có thể được tạo hoặc liên kết khi tiếp nhận theo quy trình; không tự sinh chỉ vì có giữ tạm |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ do vai trò có thẩm quyền tạo | Có thể là điều kiện để được đặt một số dịch vụ, nhưng không đồng nghĩa với đã có lịch |
| Kết quả | Dữ liệu đầu ra của dịch vụ đã thực hiện, có phiên bản và dấu vết | Sửa kết quả không đồng nghĩa với hủy lịch hay giải phóng tài nguyên |
| Khoản thu và quyền lợi bảo hiểm | Phân bổ nghĩa vụ thanh toán, khoản đã thu và phần đang chờ đối chiếu | Là luồng tài chính liên quan, không phải bằng chứng tài nguyên còn khả dụng |

Một chỉ định có thể dẫn tới nhiều lịch hẹn; một lịch có thể cần nhiều tài nguyên. BA cần chốt quan hệ được cơ sở cho phép, thay vì mặc định “một người bệnh = một lượt khám = một lịch = một dịch vụ”.

## 2. Lập hồ sơ nhu cầu tài nguyên cho từng loại lịch

Trước khi thiết kế thao tác “Giữ chỗ”, cần biết rõ bộ tài nguyên nào tạo thành một phương án thực hiện hợp lệ.

| Nội dung phải làm rõ | Câu hỏi nghiệp vụ |
|---|---|
| Loại và số lượng | Cần một bác sĩ, một phòng, một máy hay hai nhân sự cùng vai trò? |
| Điều kiện phù hợp | Tài nguyên phải thuộc cơ sở nào, có đặc tính vận hành và quyền thực hiện nào? |
| Bắt buộc và tùy chọn | Thiếu tài nguyên này có được xác nhận lịch không? Ai đã phê duyệt quy tắc đó? |
| Chỉ định cụ thể hoặc lựa chọn thay thế | Người bệnh chọn BS01 hay chấp nhận một người trong nhóm đủ điều kiện? |
| Khoảng chiếm dụng | Có thời gian chuẩn bị, di chuyển, vệ sinh hoặc bàn giao không? |
| Năng lực | Tài nguyên độc quyền hay có số lượng phục vụ đồng thời được phê duyệt? |
| Quan hệ phụ thuộc | Máy phải nằm trong phòng nào? Nhân sự có thể di chuyển giữa hai cơ sở trong thời gian đó không? |
| Lịch nền | Giờ làm việc, nghỉ, bảo trì, khóa vận hành, thời gian ngừng tiếp nhận được quản lý ở đâu? |
| Thời điểm phải chắc chắn | Phải đủ tài nguyên ngay khi xác nhận, hay cho phép lịch “chờ phân công” được ghi rõ? |

**Không tự suy ra tài nguyên có thể thay thế nhau chỉ từ tên gọi.** Hai phòng cùng loại có thể không dùng được với cùng một máy; một nhân sự rảnh chưa chắc được phân công cho dịch vụ đó. Các điều kiện phải đến từ cấu hình và người chịu trách nhiệm vận hành, không do nhân viên đặt lịch tự bỏ qua.

Một nguồn lực có sức chứa nhiều đơn vị cần quy tắc riêng về số đơn vị dùng cho mỗi hẹn. Nếu một tài nguyên có năng lực 3 và mỗi hẹn dùng 2 đơn vị, hai hẹn chồng thời gian vẫn không thể cùng được chấp nhận.

## 3. Dữ liệu giả lập: lịch 09:00 tại cơ sở CS01

Xét loại dịch vụ vận hành giả lập `DV-X01`. Các khoảng thời gian này chỉ dùng để học phân bổ năng lực, không phải định mức chuyên môn.

- Ngày phục vụ: **15/09/2026**, múi giờ hiển thị `Asia/Ho_Chi_Minh`.
- Người bệnh: hồ sơ `NB-101`, định danh người bệnh chuẩn `P-101`.
- Lịch đề nghị: `LH-501`, thời gian người bệnh được hẹn **09:00–09:30**.
- Phiên bản cấu hình nhu cầu: `DV-X01-v3`.
- Tất cả tài nguyên thuộc `CS01`, có năng lực độc quyền bằng 1 và lịch nền 08:00–12:00 trong tình huống này.
- Không có lịch nghỉ, bảo trì hoặc phân bổ trước đó, trừ khi từng ca kiểm chứng nêu riêng.

### Bộ tài nguyên cụ thể cần giữ

| Tài nguyên | Mã | Khoảng chiếm dụng ngày 15/09/2026 | Lý do vận hành trong ví dụ |
|---|---|---|---|
| Người thực hiện | BS01 | 09:00–09:20 | Phần thời gian cần người thực hiện |
| Phòng | P01 | 08:55–09:40 | Bao gồm chuẩn bị và hoàn tất phòng |
| Thiết bị | M01 | 08:55–09:40 | Bao gồm chuẩn bị và hoàn tất thiết bị |
| Nhân sự hỗ trợ | KTV01 | 08:55–09:10 | Phần hỗ trợ đầu lịch |

Người bệnh cũng phải đáp ứng quy tắc không có lịch cá nhân xung đột trong 09:00–09:30. Đây là kiểm tra xung đột lịch của cùng người bệnh, không phải biến người bệnh thành tài nguyên nhân sự của cơ sở.

Trong ví dụ, M01 chỉ được bố trí với P01. Có M02 rảnh ở P02 không có nghĩa có thể thay riêng M01 bằng M02 trong bộ trên. Nếu được phép chuyển, phải tạo và kiểm tra lại một **bộ phương án hợp lệ** gồm cả phòng và máy tương ứng.

### Quy ước giao nhau

Dùng khoảng nửa kín `[bắt đầu, kết thúc)`: mốc bắt đầu được tính vào khoảng, mốc kết thúc không được tính vào khoảng.

```text
Hai khoảng [a, b) và [c, d) giao nhau khi:
    a < d VÀ c < b

M01 đã được giữ [08:55, 09:40)
Yêu cầu M01 [09:30, 10:15)  -> có giao nhau, từ chối
Yêu cầu M01 [09:40, 10:25)  -> không giao nhau theo thời gian
```

Trường hợp thứ hai vẫn phải qua các điều kiện còn lại: giờ làm việc, phòng đi kèm, nhân sự, thời gian di chuyển nếu có. Không chèn thêm thời gian đệm một lần nữa nếu khoảng phân bổ đã bao gồm phần đệm đó.

Lưu mốc thời gian có ngữ cảnh múi giờ rõ ràng. Không so sánh chuỗi giờ không có ngày, không lấy đồng hồ trên điện thoại của người đặt làm nguồn quyết định hạn giữ.

## 4. Mô hình nghiệp vụ: một bộ giữ và nhiều dòng phân bổ

Bộ giữ tạm là một đối tượng nghiệp vụ có thời hạn. Mỗi dòng trong bộ ghi tài nguyên và khoảng chiếm dụng của nó.

```text
HoldSet
  hold_id: H-701
  appointment_draft_id: LH-501
  canonical_patient_id: P-101
  site_id: CS01
  requirement_version: DV-X01-v3
  state: ACTIVE
  created_at: 2026-09-14T15:00:00+07:00
  expires_at: 2026-09-14T15:02:00+07:00
  owner_channel: RECEPTION
  idempotency_key: create-LH501-01
  version: 1

AllocationLine[]
  BS01   [2026-09-15T09:00+07:00, 2026-09-15T09:20+07:00)
  P01    [2026-09-15T08:55+07:00, 2026-09-15T09:40+07:00)
  M01    [2026-09-15T08:55+07:00, 2026-09-15T09:40+07:00)
  KTV01  [2026-09-15T08:55+07:00, 2026-09-15T09:10+07:00)
```

Thời hạn hai phút trong ví dụ là giả định phục vụ kiểm chứng, không phải khuyến nghị áp dụng chung. Thời gian giữ phải cân bằng giữa đủ thời gian thao tác và tránh làm năng lực trông như đã hết dù không ai hoàn tất đặt lịch.

### Vòng đời cần tách khỏi trạng thái lịch hẹn

```mermaid
flowchart TD
    R["Yêu cầu giữ bộ tài nguyên"] --> C{"Đủ bộ, đúng quyền và còn năng lực?"}
    C -->|Không| N["Từ chối, không để lại dòng giữ chiếm dụng"]
    C -->|Có| A["ACTIVE: giữ tạm đủ bộ có thời hạn"]
    A -->|Xác nhận hợp lệ trước hạn| B["COMMITTED: kết thúc giữ tạm"]
    B --> L["Lịch xác nhận có đủ phân bổ, không đếm đôi"]
    A -->|Đến hạn chưa xác nhận| E["EXPIRED: hết quyền xác nhận"]
    A -->|Chủ động bỏ giữ hợp lệ| D["RELEASED: thu hồi giữ tạm"]
```

- `ACTIVE`: các dòng giữ tạm đang chiếm năng lực, nhưng lịch chưa được xác nhận.
- `COMMITTED`: đã chuyển thành phân bổ của lịch xác nhận. Tiến trình hết hạn không được giải phóng các phân bổ này.
- `EXPIRED`: giữ tạm hết hạn; không được xác nhận tiếp bằng mã giữ cũ.
- `RELEASED`: chủ động bỏ giữ tạm trước hạn.

Sau `COMMITTED`, hủy hoặc đổi lịch đi qua quy trình của **lịch đã xác nhận**, không đổi ngược bộ giữ thành `ACTIVE`. Lượt phục vụ đang diễn ra cũng có trạng thái vận hành riêng, không được tiến trình dọn giữ tạm xử lý như chỗ trống.

`HoldSet`, `AllocationLine`, các mã trạng thái và thời hạn trong bài là mô hình nghiệp vụ tự thiết kế, không phải cấu trúc bản tin FHIR có thể gửi trực tiếp. FHIR R4 mô tả lịch hẹn và thành phần tham gia; việc một khung giờ được công bố còn trống không bảo đảm đặt lịch được chấp nhận. Không suy ra giao thức giữ đủ bộ từ một trạng thái `Slot` đơn lẻ. Xem [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html).

### Bất biến nghiệp vụ

1. Mỗi lịch được xác nhận phải có đủ bộ phân bổ hợp lệ theo phiên bản nhu cầu đã chấp nhận, trừ mô hình “chờ phân công” riêng đã được cơ sở phê duyệt và thông báo rõ.
2. Với mỗi tài nguyên, tại mọi thời điểm sử dụng, tổng số đơn vị của giữ tạm còn hiệu lực và phân bổ xác nhận chưa được giải phóng không vượt năng lực khả dụng.
3. Không có dòng giữ tạm mồ côi: mỗi dòng thuộc một bộ giữ xác định; thất bại giữ bộ phải để lại bằng không dòng chiếm dụng của yêu cầu đó.
4. Xác nhận chỉ thành công cho đúng người bệnh, cơ sở, lịch dự thảo, bộ giữ và phiên bản đang hợp lệ.
5. Một yêu cầu lặp do nhấn nút hoặc gửi lại mạng không được tạo thêm bộ giữ hay thêm lịch xác nhận.
6. Hết hạn, hủy giữ, xác nhận và đổi lịch phải để lại sự kiện truy vết, không xóa mất lý do tài nguyên thay đổi trạng thái.

## 5. Khóa kỹ thuật, giữ tạm và khóa vận hành

| Khái niệm | Thời gian tồn tại | Mục đích | Điều không nên làm |
|---|---|---|---|
| Khóa giao dịch kỹ thuật | Rất ngắn, trong thao tác đọc–kiểm tra–ghi | Ngăn hai yêu cầu cùng cam kết một năng lực | Không giữ khóa cơ sở dữ liệu suốt lúc người dùng điền form hoặc chờ thanh toán |
| Giữ tạm nghiệp vụ | Có thời hạn, ví dụ hai phút | Dành bộ tài nguyên cho người đang hoàn tất đặt lịch | Không coi nó là lịch đã xác nhận; không để gia hạn vô hạn |
| Khóa vận hành | Theo quyết định của vai trò có thẩm quyền | Ngừng nhận mới vì bảo trì, nghỉ, điều chỉnh năng lực | Không âm thầm xóa các lịch đã xác nhận đang bị ảnh hưởng |

Bộ giữ tạm là dữ liệu đã được ghi bền vững, không phải một giao dịch cơ sở dữ liệu mở trong hai phút. Khóa giao dịch được nhả ngay khi thao tác tạo bộ giữ hoàn tất.

Một thông báo bảo trì mới không tự giải quyết các lịch đã đặt. Cần xác định lịch bị ảnh hưởng, ngăn giữ mới, phân công người xử lý và chuyển lịch theo chính sách. Nếu khóa vận hành phát sinh sau khi giữ tạm nhưng trước khi xác nhận, hệ thống phải kiểm tra lại trước cam kết, không chỉ tin ảnh chụp lúc giữ.

## 6. Luồng giữ và xác nhận trong cùng miền quản lý năng lực

### Bước A: Tìm phương án, chưa hứa chắc

Hệ thống đọc lịch nền, nhu cầu tài nguyên và các phân bổ hiện có để hiển thị phương án. Kết quả tìm kiếm có thể đã cũ ngay khi vừa hiển thị. Nhãn phù hợp là “có thể đặt”, không phải “đã dành cho bạn”. Chỉ thao tác giữ thành công mới tạo cam kết tạm.

### Bước B: Giữ đủ bộ trong một thao tác nguyên tử

Trong một miền có chung nguồn dữ liệu có thẩm quyền, thao tác phải kiểm tra lại năng lực và ghi đủ bộ trong cùng giao dịch ngắn. Không thực hiện “đọc còn trống” ở một thời điểm rồi ghi các dòng rời rạc sau đó.

```text
createHold(request, idempotencyKey):
    xác thực người thao tác và quyền trên cơ sở/dịch vụ
    kiểm tra khóa lặp; cùng khóa nhưng khác nội dung -> từ chối
    lập bộ tài nguyên cụ thể và mọi khoảng chiếm dụng

    bắt đầu giao dịch ngắn:
        kiểm tra hoặc tạo khóa lặp duy nhất trong cùng giao dịch
        nếu yêu cầu cùng khóa đã hoàn tất: trả kết quả đã lưu
        tuần tự hóa tranh chấp trên mọi miền năng lực bị tác động
        đọc thời gian máy chủ sau khi đã lấy quyền xử lý tranh chấp
        đọc lại lịch nền, khóa vận hành, trạng thái nguồn lực
        kiểm tra các giữ ACTIVE còn hạn và phân bổ xác nhận
        kiểm tra xung đột của định danh người bệnh chuẩn

        nếu thiếu bất kỳ điều kiện nào:
            rollback; trả mã xung đột, không giữ riêng phần còn rảnh
        nếu hợp lệ:
            ghi HoldSet ACTIVE và toàn bộ AllocationLine
            ghi kết quả cho idempotencyKey và dấu vết
    commit rồi mới trả thành công kèm expires_at
```

“Tuần tự hóa tranh chấp” có thể được hiện thực bằng các ràng buộc hoặc khóa phù hợp với kho dữ liệu. Nếu chọn khóa hàng, không chỉ khóa các dòng phân bổ đang tồn tại, vì một khoảng đang trống chưa có dòng nào để khóa. Cần cơ chế bao phủ cả khả năng hai giao dịch cùng chèn vào khoảng trống, chẳng hạn khóa miền tài nguyên–ngày đã quy định, hoặc ràng buộc chống giao khoảng kết hợp giao dịch phù hợp.

Nếu khóa nhiều miền, dùng thứ tự ổn định, ví dụ theo `(resource_id, ngày)`; khoảng qua ngày phải bao phủ mọi ngày bị ảnh hưởng. Kiểm tra xung đột người bệnh cũng cần được bảo vệ khỏi tranh chấp. Trật tự khóa giúp giảm bế tắc nhưng không thay thế kiểm soát giao nhau và năng lực.

BA không cần áp đặt một công nghệ, nhưng phải yêu cầu nhóm kỹ thuật chứng minh bất biến khi có hai yêu cầu đồng thời. Ràng buộc duy nhất trên `(resource_id, start_time)` là chưa đủ: hai khoảng khác giờ bắt đầu vẫn có thể chồng nhau.

### Bước C: Hoàn tất thông tin trong thời hạn giữ

Màn hình thể hiện rõ:

- Lịch đang được giữ tạm, chưa xác nhận.
- Hạn giữ theo thời gian máy chủ và bộ đếm để hỗ trợ người thao tác.
- Những thông tin còn thiếu để được xác nhận.
- Khi hết hạn, cần lấy phương án mới; không tiếp tục bấm xác nhận trên dữ liệu cũ.

Đóng trình duyệt hoặc mất kết nối không được làm giữ tồn tại mãi. Đổi người bệnh, dịch vụ, giờ hoặc bộ tài nguyên phải tạo một lần đánh giá lại; không sửa trực tiếp các dòng trong bộ giữ cũ mà bỏ kiểm tra xung đột.

### Bước D: Xác nhận bằng chuyển trạng thái có điều kiện

```text
confirmHold(holdId, expectedVersion, confirmationKey):
    xác thực người thao tác và quyền trên lịch/bộ giữ trước khi trả kết quả cũ
    kiểm tra khóa xác nhận gắn đúng chủ thể, bộ giữ và nội dung yêu cầu
    bắt đầu giao dịch ngắn:
        kiểm tra hoặc tạo khóa xác nhận duy nhất trong cùng giao dịch
        kiểm tra kết quả đã lưu của confirmationKey
        tuần tự hóa với hết hạn/hủy giữ và thay đổi năng lực liên quan
        lấy now từ máy chủ sau khi chờ khóa
        chỉ chấp nhận nếu:
            state = ACTIVE
            now < expires_at
            version = expectedVersion
            đúng chủ thể và quyền thao tác
            bộ nguồn lực và các điều kiện bắt buộc vẫn hợp lệ
        tạo hoặc xác nhận đúng một lịch hẹn
        chuyển bộ giữ sang COMMITTED
        chuyển đủ các dòng sang phân bổ xác nhận, không có khoảng hở
        lưu dấu vết và kết quả của confirmationKey
    commit rồi mới thông báo lịch đã xác nhận
```

Không được nhả giữ rồi mới chạy thao tác đặt chính thức khác, vì trong khoảng hở một yêu cầu khác có thể lấy mất chỗ. Khi xác nhận, giữ tạm và phân bổ xác nhận là hai hình thức kế tiếp của cùng cam kết, không cộng chúng thành hai lần tiêu thụ năng lực.

Thông báo ra kênh người dùng chỉ được tạo sau khi cam kết dữ liệu thành công. Việc gửi thông báo thất bại không có nghĩa đặt lịch thất bại. Khi thử lại, trả cùng mã lịch đã xác nhận thay vì tạo lịch mới.

### Bước E: Hết hạn và thu hồi an toàn

Tại `now >= expires_at`, bộ giữ không còn quyền xác nhận. Nếu tác vụ dọn nền chạy chậm, logic kiểm tra khả dụng vẫn phải biết giữ đó đã hết hạn; không phụ thuộc hoàn toàn vào việc dòng đã được dọn hay chưa.

Xác nhận và dọn hết hạn phải tranh chấp trên cùng trạng thái theo cách nguyên tử. Chỉ một chuyển trạng thái thắng. Tác vụ dọn chỉ xử lý `ACTIVE` đã hết hạn, không xử lý `COMMITTED`. Có thể giữ bản ghi lịch sử sau thu hồi để đối chiếu; “giải phóng năng lực” không có nghĩa xóa hết bằng chứng.

## 7. Sản phẩm mẫu: cam kết đủ bộ và hai quầy cùng lấy M01

**Bối cảnh và đầu vào:** Quầy A được phép đặt `DV-X01-v3` cho `P-101`, lịch `LH-501` tại `CS01`; dùng đủ bốn dòng và các khoảng đã xác định ở mục 3. Quầy B đặt cho người bệnh khác, cần BS02 09:10–09:25, P01 09:05–09:35, M01 09:10–09:25 và KTV02 09:05–09:10 cùng ngày phục vụ. BS02 và KTV02 thuộc CS01, đủ điều kiện, độc quyền và rảnh 08:00–12:00; tổ hợp B được cấu hình cho phép nhưng vẫn phải kiểm tra năng lực thực còn. B có xung đột cả P01 và M01, trong đó diễn tiến dưới đây tập trung vào M01. Cả hai quầy sử dụng một sổ năng lực có thẩm quyền; không có ngoại lệ vượt năng lực trong tình huống này.

Các thao tác dưới đây diễn ra ngày **14/09/2026**, theo giờ máy chủ `+07:00`; ngày phục vụ vẫn là 15/09/2026. A và B là hai yêu cầu độc lập từ hai quầy. B thuộc người bệnh khác nên không có xung đột định danh với A.

| Thời điểm | Sự kiện | Kết quả phải có |
|---|---|---|
| 15:00:00 | A gửi yêu cầu giữ bộ của LH-501 | Tạo H-701, hạn 15:02:00, giữ đủ bốn tài nguyên |
| 15:00:01 | B muốn bộ khác nhưng dùng M01 trong 09:10–09:25 | B bị từ chối vì giao khoảng M01; không giữ lại bất kỳ tài nguyên nào cho B |
| 15:00:02 | Quầy A gửi lại cùng khóa `create-LH501-01` vì chưa thấy phản hồi | Trả H-701 cũ và hạn cũ, không tạo H-702, không tự gia hạn |
| 15:01:40 | A xác nhận hợp lệ | H-701 thành COMMITTED, LH-501 xác nhận, đủ bốn phân bổ |
| 15:02:05 | Tác vụ dọn chạy | Không thu hồi phân bổ của LH-501 |

Kết quả chính không phải “A luôn thắng”. Nếu B được xử lý trước và cam kết bộ hợp lệ trước, B có thể thắng. Yêu cầu là **không bao giờ cả hai cùng thành công trên phần năng lực độc quyền bị giao nhau**.

### Hai nhánh khác, không cộng dồn với bảng trên

**Nhánh hết hạn:** A không xác nhận. Tại 15:02:00, yêu cầu xác nhận H-701 bị từ chối do hết hạn. B có thể giữ bộ mới sau kiểm tra đầy đủ. A phải tìm và giữ lại; hệ thống không được lấy lại chỗ từ B để phục hồi mã cũ.

**Nhánh sát hạn:** xác nhận của A đến hệ thống lúc 15:01:59 nhưng chờ khóa đến 15:02:01. Theo chính sách dùng thời điểm đánh giá có thẩm quyền sau khi chờ khóa của bài này, xác nhận thất bại. Thời gian người dùng bấm nút hoặc thời gian gói tin tới không đủ làm bằng chứng còn hạn. Nếu cơ sở chọn chính sách khác, phải đặc tả riêng cơ chế tiếp nhận trước hạn và kiểm chứng tranh chấp, không để hai cách hiểu cùng tồn tại.

### Sản phẩm bàn giao: bảng trạng thái đích và tiêu chí nghiệm thu

Theo nhánh thành công trong bảng diễn tiến, tại 15:02:05 phải đọc lại được bộ bằng chứng sau. Đây là kết quả **mong đợi của mô phỏng**, không phải tuyên bố đã chạy hệ thống thực tế.

| Đối tượng | Trạng thái đích và bằng chứng |
|---|---|
| Bộ giữ H-701 | `COMMITTED`, liên kết `LH-501`, `P-101`, `CS01`, `DV-X01-v3`; hạn giữ gốc 15:02:00 được bảo toàn trong lịch sử |
| Lịch LH-501 | Đã xác nhận tại 15:01:40; không tự tạo lượt khám, chỉ định hoặc kết quả từ thao tác giữ |
| Phân bổ xác nhận | Đúng BS01 09:00–09:20, P01 và M01 08:55–09:40, KTV01 08:55–09:10 ngày 15/09/2026; mỗi dòng một đơn vị |
| Yêu cầu B | Bị từ chối do M01 giao khoảng; không có dòng giữ chiếm dụng của B; thông báo bên ngoài không lộ danh tính A |
| Khóa yêu cầu | `create-LH501-01` trả lại H-701 và hạn cũ; khóa xác nhận lưu cùng kết quả LH-501 khi được gửi lại |
| Dấu vết | Có sự kiện tạo giữ, từ chối B, gửi lại, xác nhận; ghi thời gian máy chủ, vai trò, phiên bản, trước–sau và nguyên nhân; không ghi nội dung kết quả chuyên môn |

| Mã | Given — tiền điều kiện | When — thao tác | Then — kết quả cần nghiệm thu |
|---|---|---|---|
| AC01 | Bộ đủ điều kiện theo dữ liệu mục 3 | A tạo giữ lúc 15:00:00 | Một H-701 `ACTIVE`, đủ bốn dòng, hết hạn 15:02:00; chưa có lịch xác nhận |
| AC02 | H-701 đang còn hiệu lực | B yêu cầu M01 09:10–09:25 | B không thành công và không chiếm riêng các tài nguyên còn rảnh |
| AC03 | Đã có kết quả của `create-LH501-01` | Gửi lại cùng khóa và cùng nội dung | Trả H-701, không kéo dài hạn hoặc tạo thêm dòng |
| AC04 | H-701 còn hợp lệ, không có khóa vận hành mới | A xác nhận lúc 15:01:40 rồi tác vụ dọn chạy 15:02:05 | LH-501 có đủ phân bổ xác nhận, không đếm hai lần và không bị tác vụ hết hạn thu hồi |
| AC05 | Nhánh độc lập: H-701 chưa xác nhận, `now = 15:02:00` | Gửi xác nhận | Từ chối do hết hạn; không tạo lịch xác nhận, không phục hồi giữ cũ |
| AC06 | Nhánh độc lập: lịch đã xác nhận nhưng phản hồi bị mất | Gửi lại đúng khóa xác nhận | Trả LH-501 đã có; không tạo lịch thứ hai và không thay phân bổ |

**Ba quyết định thiết kế và lý do:** (1) Gom bốn dòng trong một bộ để điều kiện đủ bộ được xét và chuyển trạng thái chung, tránh “có phòng nhưng thiếu máy”. (2) Giữ riêng khoảng sử dụng từng tài nguyên để không bỏ phần chuẩn bị và không chặn thừa thời gian bác sĩ. (3) Dùng thời gian máy chủ sau khi chờ quyền xử lý tranh chấp cùng khóa lặp để phân xử sát hạn và mất phản hồi một cách kiểm chứng được. Các nhánh hết hạn và sát hạn ở trên là ngoại lệ bắt buộc, không được chạy nối sau nhánh đã xác nhận thành công.

## 8. Nguồn lực nằm ở nhiều hệ thống: không hứa nguyên tử giả

Cơ sở có thể quản lý nhân sự trong một hệ thống, phòng ở hệ thống khác và thiết bị trong phần mềm chuyên biệt. Một giao dịch nội bộ không tự bao phủ các hệ thống này.

Có ba lựa chọn cần đánh giá:

1. **Một sổ năng lực có thẩm quyền:** các kênh đặt lịch cùng sử dụng một đầu mối quyết định. Phần mềm khác nhận bản sao nhưng không tự cam kết năng lực trái với sổ này.
2. **Điều phối giữ tạm có hỗ trợ ở từng bên:** mỗi bên có thao tác giữ, xác nhận, hủy giữ, khóa lặp và thời hạn rõ ràng. Bộ điều phối chỉ công bố thành công khi đủ điều kiện.
3. **Nguồn bên ngoài không hỗ trợ giữ:** kết quả kiểm tra chỉ là tham khảo. Cần một quy trình đặt chờ và xác nhận sau, hoặc thao tác đặt có điều kiện được bên đó bảo đảm. Không gắn nhãn “đã giữ đủ” chỉ vì vừa đọc thấy còn trống.

Với lựa chọn thứ hai, có thể xuất hiện trạng thái nội bộ `ACQUIRING`: đã giữ được vài tài nguyên nhưng chưa đủ bộ. Trạng thái này không được hiển thị như thành công cho người đặt. Nếu một bên từ chối, bộ điều phối phải hủy những phần đã giữ và theo dõi tới khi thu hồi xong hoặc hết hạn chắc chắn.

```text
Giữ BS01 -> thành công
Giữ P01  -> thành công
Giữ M01  -> xung đột
=> Không xác nhận lịch
=> Hủy giữ BS01 và P01 bằng yêu cầu có khóa lặp
=> Nếu chưa nhận phản hồi hủy: đánh dấu đang thu hồi và tiếp tục đối soát
```

Đây là cơ chế bù trừ, **không phải rollback nguyên tử xuyên hệ thống**. Trong một khoảng thời gian ngắn có thể còn phần giữ đang chờ thu hồi. Phải giới hạn thời hạn, xử lý gửi lại, theo dõi phản hồi và có hàng đợi ngoại lệ.

Thời hạn chung không được dài hơn thời hạn ngắn nhất mà các bên thực sự bảo đảm. Đọc đồng hồ hoặc thông báo hết hạn của từng bên cần có hợp đồng rõ ràng; không chỉ sao chép một con số TTL vào mọi hệ thống.

Khó hơn là trường hợp một bên đã xác nhận còn bên khác không xác nhận được. Nếu không có giao thức bảo đảm cam kết chung, cần trạng thái `PENDING_RECONCILIATION`, người xử lý, hạn giải quyết và phương án bù phù hợp. Không báo lịch hoàn tất, không khẳng định đã “hủy hết” khi chưa có bằng chứng. Cũng không thử lấy khóa ở hệ thống A trong lúc giữ khóa giao dịch dài ở hệ thống B.

## 9. Đổi lịch, hủy lịch và tài chính là những chuyển đổi liên quan nhưng khác nhau

### Đổi lịch không làm người bệnh mất lịch cũ một cách vô ý

Trong cùng miền quản lý, phương án ưu tiên là kiểm tra và thay thế toàn bộ bộ phân bổ trong một giao dịch, có điều kiện theo phiên bản lịch hiện tại. Nếu cần giữ phương án mới trước, phải liên kết nó với lịch đang đổi, giới hạn thời hạn và tính phần tài nguyên trùng với chính lịch cũ theo quy tắc thay thế, không đếm đôi hay bỏ qua xung đột của lịch khác.

- Phương án mới thất bại: lịch cũ vẫn còn hiệu lực.
- Phương án mới được cam kết: phân bổ cũ được giải phóng đồng thời với cam kết mới theo cơ chế đã bảo đảm.
- Hai người cùng đổi một lịch: chỉ phiên bản hợp lệ đầu tiên được cam kết; người còn lại phải đọc lại.

Với nhiều hệ thống, không hứa “giữ lịch cũ và chuyển chắc chắn ngay” nếu không bảo đảm được. Phải nêu rõ trạng thái trung gian và trách nhiệm xử lý ngoại lệ.

### Hủy dịch vụ đã thu tiền

Giả sử lịch giả lập LH-501 có khoản dự kiến 1.000.000 đồng: người bệnh chịu 300.000 đồng, bên bảo hiểm dự kiến chịu 700.000 đồng sau đối chiếu. Đã thu của người bệnh 300.000 đồng; chưa coi 700.000 đồng là khoản đã được bảo hiểm thanh toán.

Khi được phép hủy trước thực hiện:

- Ghi hủy lịch và giải phóng **các phân bổ tương lai đủ điều kiện hủy**, theo quyền và trạng thái thực tế.
- Ghi nhận 300.000 đồng cần xử lý theo chính sách hoàn hoặc chuyển khoản thu; việc giải phóng phòng không chứng minh tiền đã hoàn.
- Hủy hoặc điều chỉnh phần yêu cầu quyền lợi dự kiến 700.000 đồng theo luồng tương ứng; không hoàn 1.000.000 đồng cho người bệnh vì họ không nộp số tiền đó.
- Giữ liên kết giữa lịch, dịch vụ, khoản thu, quyết định hủy và giao dịch điều chỉnh.

Nếu dịch vụ đã bắt đầu hoặc đã sử dụng một phần tài nguyên, không tự động đánh dấu toàn bộ khoảng là chưa từng sử dụng. Quy tắc hủy, tính phí và khả năng nhận thêm lịch phải được quyết định theo trạng thái vận hành thực tế, không suy từ một nút “Hủy”.

Ví dụ tài chính trên chỉ minh họa phân biệt các bên chịu phí; không khẳng định quyền lợi bảo hiểm hay quy định hoàn tiền áp dụng cho cơ sở thực tế.

## 10. Hồ sơ trùng, quyền truy cập và dấu vết

### Gộp hồ sơ không được làm mất bộ giữ

Giả sử `NB-101` và `NB-909` được xác minh là hai hồ sơ của cùng người bệnh. Trước gộp, hai hồ sơ có thể đã tạo hai lịch không dùng chung tài nguyên nhưng trùng thời gian người bệnh.

Sau gộp, hệ thống liên kết cả hai về định danh chuẩn `P-101`, bảo toàn mã lịch và dấu vết cũ, rồi phát hiện lại xung đột theo người bệnh. Không tự xóa lịch hoặc giải phóng bộ tài nguyên chỉ vì hồ sơ nguồn bị đánh dấu đã gộp. Tranh chấp cần được chuyển cho vai trò xử lý và kiểm tra lại trước những cam kết tiếp theo.

Việc kiểm tra xung đột dựa trên định danh chuẩn phải phối hợp với thao tác gộp đang diễn ra. Nếu hệ thống chỉ dò `patient_record_id` cũ trong yêu cầu giữ mới, nó có thể tiếp tục bỏ lọt trùng lịch dù đã gộp hồ sơ.

### Quyền truy cập tối thiểu

| Vai trò giả lập | Quyền cần cho bài toán | Giới hạn |
|---|---|---|
| Người bệnh trên kênh tự đặt | Xem phương án được công bố, giữ/xác nhận/hủy trong phạm vi chính sách của mình | Không xem danh tính hoặc lý do khám của người đang chiếm chỗ |
| Nhân viên đặt lịch | Thao tác cho người bệnh được phép, xem năng lực và thông tin cần tiếp nhận | Không cần đọc kết quả chuyên môn để biết phòng đang bận |
| Điều phối năng lực | Quản lý lịch nền, khóa vận hành và phân công theo thẩm quyền | Không được vượt năng lực chỉ bằng cách đổi nhãn trạng thái |
| Nhân viên tài chính | Đối chiếu khoản thu và nghĩa vụ từng bên | Không mặc nhiên được sửa lịch, chỉ định hoặc kết quả |
| Vai trò được phép điều chỉnh kết quả | Tạo phiên bản điều chỉnh theo luồng riêng | Không có quyền giải phóng tài nguyên chỉ từ thao tác sửa kết quả |

Thông báo xung đột ra kênh công khai nên nêu “khung giờ không còn khả dụng” và lựa chọn thay thế, không lộ tên người bệnh khác. Bản ghi nội bộ có thể giữ mã xung đột phục vụ đối soát theo phân quyền.

### Dấu vết đủ để giải thích một tranh chấp

Ghi tối thiểu: mã yêu cầu, khóa lặp, mã lịch/bộ giữ, vai trò và kênh thao tác, tài nguyên và khoảng liên quan, phiên bản cấu hình, trạng thái trước–sau, thời điểm máy chủ, nguyên nhân từ chối/thu hồi và người quyết định ngoại lệ nếu có. Giới hạn thông tin người bệnh trong log theo nhu cầu và chính sách lưu giữ, không sao chép nội dung kết quả chuyên môn vào log đặt lịch.

Khi điều chỉnh một kết quả đã trả, giữ phiên bản cũ, phiên bản mới, người sửa, thời điểm và lý do theo quyền được cấp. Kiểm chứng rằng sự kiện này **không** gọi nhầm luồng hủy dịch vụ, hoàn tiền hoặc nhả tài nguyên. Muốn đặt thêm một lịch do nhu cầu mới phải có đối tượng nghiệp vụ và cam kết tài nguyên riêng.

## 11. Bộ kiểm chứng bằng dữ liệu giả lập

Mỗi ca dưới đây chạy độc lập, khôi phục dữ liệu nền ở mục 3 trước khi bắt đầu, trừ phần tiền điều kiện của chính ca. Không cộng dồn kết quả giữa các ca.

| Mã | Tiền điều kiện và thao tác | Kết quả quan sát bắt buộc |
|---|---|---|
| TC01 | Hai yêu cầu đồng thời cùng cần M01 với khoảng giao nhau; các tài nguyên khác đủ | Chỉ một bộ thành công; bộ thất bại không để lại dòng giữ chiếm dụng |
| TC02 | A giữ BS01 09:00–09:20; B đề nghị BS01 09:15–09:35 | Từ chối B dù giờ bắt đầu khác nhau |
| TC03 | A giữ M01 tới 09:40; B đề nghị M01 bắt đầu 09:40 | Không xung đột riêng M01; kiểm tra các điều kiện khác vẫn chạy |
| TC04 | Giữ được ba nguồn lực nhưng KTV01 có nghỉ đột xuất đã cập nhật trước khi tạo giữ | Không có bộ ACTIVE và không giữ lại ba nguồn lực kia |
| TC05 | Cùng khóa tạo giữ, cùng nội dung gửi hai lần | Một hold_id, một bộ dòng, hạn giữ không tự kéo dài |
| TC06 | Cùng khóa tạo giữ nhưng đổi giờ đề nghị | Báo dùng lại khóa không hợp lệ; không thay âm thầm bộ cũ |
| TC07 | Giữ hết hạn đúng 15:02:00; gửi xác nhận tại mốc đó | Từ chối do hết hạn; không tạo lịch xác nhận |
| TC08 | Xác nhận 15:01:40; tác vụ hết hạn chạy 15:02:05 | Lịch và đủ phân bổ xác nhận vẫn còn |
| TC09 | Phản hồi xác nhận bị mất; gửi lại cùng khóa xác nhận | Trả cùng mã lịch, không nhân đôi lịch hay tiêu thụ năng lực |
| TC10 | Khóa vận hành M01 được phê duyệt sau tạo giữ, trước xác nhận | Không cam kết mù theo ảnh chụp cũ; trả trạng thái cần chọn lại/xử lý theo chính sách |
| TC11 | Hai lịch cùng người bệnh nhưng dùng tài nguyên khác nhau; hồ sơ NB-101 và NB-909 được gộp về P-101 | Phát hiện xung đột người bệnh; giữ mã lịch và lịch sử; không tự hủy một lịch |
| TC12 | Hủy LH-501 trước thực hiện, đã thu 300.000 đồng, phần bảo hiểm dự kiến 700.000 đồng | Giải phóng phân bổ hợp lệ; theo dõi riêng 300.000 đồng cần xử lý và 700.000 đồng quyền lợi dự kiến cần điều chỉnh |
| TC13 | Kết quả KQ-601 của dịch vụ đã hoàn tất được sửa từ v1 sang v2 bởi đúng vai trò | Còn v1 và lý do sửa; không phát sinh nhả giữ, hủy lịch hay hoàn tiền ngoài luồng |
| TC14 | Đổi lịch đã xác nhận sang bộ mới có M01 đang bận | Đổi thất bại; lịch cũ và bộ phân bổ cũ không mất |
| TC15 | Giả lập lỗi ghi dòng thứ tư trong giao dịch tạo giữ | Rollback toàn bộ; không có bộ thành công chỉ có ba dòng |
| TC16 | Bên quản lý máy từ chối, hai hệ thống khác đã giữ | Không công bố thành công; có lệnh bù, theo dõi phần chưa thu hồi và dấu vết đối soát |

Với TC01, phải dùng điểm đồng bộ để hai yêu cầu cùng đi tới vùng kiểm tra/ghi, không chỉ bấm nhanh hai lần trên màn hình. Đối chiếu trạng thái bền vững sau thao tác, không chỉ thông báo giao diện. Với TC07–TC08, dùng đồng hồ giả lập hoặc mốc thời gian điều khiển được trong môi trường kiểm chứng; không đổi đồng hồ hệ thống sản xuất.

## 12. Những quyết định phải chốt trước khi triển khai

BA cần có câu trả lời được chủ sở hữu nghiệp vụ phê duyệt cho các điểm sau:

- Bộ tài nguyên, các tổ hợp thay thế và khoảng chiếm dụng theo từng phiên bản dịch vụ.
- Nguồn có thẩm quyền cho năng lực, lịch nền, khóa vận hành và định danh người bệnh.
- Thời hạn giữ, quy tắc gia hạn, giới hạn số giữ đồng thời theo người bệnh/kênh để tránh chiếm chỗ không cần thiết.
- Tiêu chí xác nhận, thời điểm đánh giá còn hạn và phản ứng khi tài nguyên thay đổi sau giữ.
- Cơ chế chứng minh không đặt trùng khi nhiều quầy, kênh trực tuyến và tiến trình nền cùng thao tác.
- Cách đổi/hủy lịch mà không làm mất cam kết cũ ngoài ý muốn; phần nào thuộc luồng viện phí và bảo hiểm.
- Trạng thái trung gian, thao tác bù, người chịu trách nhiệm và hạn đối soát khi qua nhiều hệ thống.
- Quyền tối thiểu, mức thông tin được hiển thị và bằng chứng truy vết đủ để giải thích từng lần giữ, hết hạn hoặc cam kết.

Một thiết kế đạt yêu cầu không chỉ tìm được “bốn tài nguyên cùng rảnh”. Nó phải chứng minh rằng **cùng một cuộc hẹn được cam kết đủ bộ, đúng khoảng, đúng quyền và đúng thời hạn**, kể cả khi có tranh chấp, mất phản hồi, hủy lịch hoặc thay đổi vận hành.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Giữ phòng trước, thiếu máy vẫn báo thành công | Quyết định theo từng dòng khiến lịch không đủ điều kiện phục vụ và chặn chỗ của lịch khác | Sai: giữ P01 dù M01 xung đột → Đúng: kiểm tra và cam kết đủ bộ; thất bại trong cùng miền thì không để lại dòng chiếm dụng |
| Chỉ so sánh giờ bắt đầu hoặc lấy giờ hẹn làm khoảng của mọi tài nguyên | Bỏ lọt hai khoảng khác đầu nhưng giao nhau, hoặc bỏ thời gian chuẩn bị | Sai: 09:30 khác 08:55 nên nhận M01 → Đúng: dùng công thức giao nhau ở mục 3 và khoảng đã gồm phần đệm tới 09:40 |
| Giữ khóa giao dịch trong toàn bộ hai phút người dùng điền thông tin | Nhầm khóa kỹ thuật với giữ tạm; gây chờ dây chuyền, khó phục hồi khi mất kết nối | Sai: mở giao dịch chờ người dùng → Đúng: ghi bộ giữ có hạn trong giao dịch ngắn; xác nhận là giao dịch mới có kiểm tra lại |
| Chỉ dựa vào tác vụ dọn để biết đã hết hạn | Dọn chậm làm giữ hết hạn vẫn chặn chỗ hoặc còn được xác nhận | Sai: thấy `ACTIVE` là chấp nhận → Đúng: kiểm tra cả trạng thái và `now < expires_at` bằng nguồn thời gian có thẩm quyền, tranh chấp nguyên tử với thao tác dọn |
| Mỗi lần gửi lại tạo H-702 hoặc kéo dài hạn H-701 | Thiếu khóa lặp hoặc coi tải lại màn hình là gia hạn, làm nhân đôi và chiếm năng lực vô hạn | Sai: gửi lại sinh bộ mới → Đúng: cùng khóa, cùng nội dung trả kết quả cũ và hạn cũ; khác nội dung thì từ chối; gia hạn là thao tác riêng có chính sách |
| Nhả giữ trước rồi mới xác nhận, hoặc cộng giữ `COMMITTED` với phân bổ mới | Có khoảng hở để người khác lấy chỗ, hoặc tính một lịch thành hai lần chiếm dụng | Sai: xóa giữ rồi tạo lịch → Đúng: chuyển tiếp không khoảng hở và chỉ tính một cam kết; kiểm tra dữ liệu sau khi mất phản hồi |
| Gọi bù trừ đa hệ thống là “đã rollback hết” ngay khi gửi lệnh hủy | Chưa có phản hồi từ các bên; phần giữ vẫn có thể đang chiếm năng lực | Sai: nhận một lỗi là công bố đã thu hồi mọi nơi → Đúng: theo dõi lệnh bù, thời hạn từng bên và đối soát; không báo hoàn tất khi chưa có bằng chứng |

## Bài thực hành

Bốn bài dưới đây là bốn bộ dữ kiện độc lập. Không dùng trạng thái cuối của bài trước làm tiền điều kiện cho bài sau; mọi số tiền, khoảng thời gian và quyền là giả lập. Các đầu ra yêu cầu là đặc tả và bằng chứng cần thu thập, không phải hướng dẫn sửa dữ liệu sản xuất.

### Bài 1 — Kiểm tra đủ bộ theo khoảng chiếm dụng

**Đầu vào:** Ngày 15/09/2026 tại CS01, LH-501 đã xác nhận và dùng đúng bốn khoảng ở mục 3. Người bệnh khác có lịch cũ kết thúc 09:30; yêu cầu mới cần M01 09:30–10:15. Màn hình báo BS01 rảnh từ 09:20. M02 đang rảnh ở P02 nhưng M01 chỉ đi cùng P01, M02 chỉ đi cùng P02; chưa có bộ thay thế được phê duyệt cho yêu cầu này.

**Đầu ra:** Viết quyết định cho M01 lúc 09:30 và lúc 09:40 theo khoảng nửa kín; giải thích vì sao chưa thể kết luận toàn bộ lịch đặt được. Liệt kê các điều kiện phải kiểm tra lại nếu người đặt muốn chuyển sang M02/P02, thay vì chỉ đổi mã máy.

### Bài 2 — Gửi lại, sát hạn và khoản thu chưa gắn được lịch

**Đầu vào:** H-701 `ACTIVE`, tạo lúc 15:00:00 ngày 14/09/2026, hết hạn 15:02:00; khóa `create-LH501-01`. Quầy gửi lại cùng khóa và cùng nội dung lúc 15:01:59. Yêu cầu xác nhận đến lúc 15:01:59 nhưng được đánh giá sau chờ khóa lúc 15:02:01. Khoản thu người bệnh 300.000 đồng được xác nhận thu thành công lúc 15:01:59, bằng chứng thu tồn tại; chưa có lịch xác nhận. Theo chính sách bài học, tải lại màn hình không tự gia hạn.

**Đầu ra:** Lập bảng kết quả cho lần gửi lại, lần xác nhận và khoản thu; nêu trạng thái cần kiểm tra, thông báo cho người dùng và bằng chứng đối soát. Chỉ rõ điều kiện để giữ mới, không tự phục hồi H-701 hoặc tuyên bố đã hoàn tiền.

### Bài 3 — Tranh chấp năng lực nhiều đơn vị

**Đầu vào:** Ngày 16/09/2026 tại CS02, khu phục vụ KHU-A có năng lực 3 đơn vị trong 10:00–10:30, chưa bị chiếm. Yêu cầu X dùng 2 đơn vị KHU-A, BS21 và P21; yêu cầu Y dùng 2 đơn vị KHU-A, BS22 và P22. Tất cả cùng khoảng 10:00–10:30; bốn tài nguyên riêng đủ điều kiện, độc quyền và rảnh. Hai yêu cầu từ hai kênh đi tới điểm kiểm tra cùng lúc, mỗi yêu cầu có khóa lặp riêng; không cho vượt năng lực.

**Đầu ra:** Tính tổng nhu cầu nếu cùng thành công; viết ba tiêu chí Given–When–Then cho tranh chấp, thất bại giữa chừng và gửi lại yêu cầu thắng. Nêu cách thu bằng chứng để xác minh không giữ lẻ, thay vì chỉ xem hai thông báo giao diện.

### Bài 4 — Tổng hợp định danh, hủy đã thu tiền và dấu vết kết quả

**Đầu vào:** Hai hồ sơ giả lập NB-401 và NB-499 được vai trò quản lý định danh xác minh là cùng P-401. Ngày 18/09/2026, LH-401 hẹn 10:00–10:30 và LH-499 hẹn 10:15–10:45, dùng hai bộ tài nguyên khác nhau. Sau rà soát xung đột, người có thẩm quyền phê duyệt hủy LH-499 trước thực hiện. LH-499 có tổng dự kiến 1.000.000 đồng, đã thu người bệnh 400.000 đồng, bảo hiểm dự kiến chịu 600.000 đồng nhưng chưa thanh toán. Riêng KQ-401 thuộc dịch vụ DV-OLD đã hoàn tất ngày 07/09/2026, không thuộc LH-499; vai trò được phép cần điều chỉnh kết quả đó từ v1 sang v2.

**Đầu ra:** Lập bảng bốn sự kiện gộp hồ sơ, phát hiện xung đột, hủy LH-499 và sửa KQ-401. Với từng sự kiện, ghi đối tượng/trạng thái thay đổi, phần không được tự thay đổi, vai trò và dấu vết tối thiểu. Tách nghĩa vụ 400.000 đồng và 600.000 đồng; nêu hai điều kiện chặn việc lộ dữ liệu hoặc nhả sai tài nguyên.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** M01 không nhận khoảng bắt đầu 09:30 vì giao với phân bổ hiện tại tới 09:40. Bắt đầu 09:40 không giao riêng M01 vì mốc kết thúc không thuộc khoảng cũ; điều này chưa xác nhận cả lịch. Cần kiểm tra giờ làm việc, từng khoảng của bác sĩ/phòng/hỗ trợ, phần đệm và lịch người bệnh. Chuyển M02 phải có bộ thay thế được phê duyệt gồm P02, nhân sự, khoảng phù hợp và quyền đặt; không thể mang M02 vào bộ đang yêu cầu P01. Lịch cá nhân cũ kết thúc 09:30 chỉ loại được một điều kiện xung đột, không chứng minh mọi tài nguyên đều rảnh.

**Bài 2.** Lần gửi lại trả H-701 và hạn gốc 15:02:00, không sinh giữ mới hay tự gia hạn. Lần xác nhận bị từ chối vì thời điểm đánh giá 15:02:01 đã hết hạn; kiểm tra không có LH-501 xác nhận và không có dòng chiếm dụng còn hiệu lực của H-701. Dòng lịch sử có thể vẫn tồn tại, chờ chuyển nhãn `EXPIRED`, nhưng không được tính vào năng lực. Khoản 300.000 đồng vẫn là tiền đã thu cần đối soát với mã giao dịch, người nộp, lịch dự thảo và quyết định xử lý; không coi từ chối lịch là tiền chưa thu. Thông báo rõ “giữ đã hết hạn, lịch chưa được xác nhận; khoản thu đang được xử lý theo chính sách”, không nói đã hoàn khi chưa có giao dịch hoàn. Muốn đặt lại phải tìm phương án và tạo giữ mới sau kiểm tra đủ bộ; khoản thu cũ được hoàn hoặc liên kết lại chỉ qua luồng có thẩm quyền, không làm sống lại giữ hết hạn.

**Bài 3.** Tổng 2 + 2 = 4 vượt năng lực 3 nên, với dữ kiện không có lỗi khác, chỉ một yêu cầu được cam kết đủ bộ; không quy định X hay Y phải thắng. Ba tiêu chí: (1) Given KHU-A rảnh 3 đơn vị, When X/Y cùng tranh chấp, Then một bộ giữ đủ 2 đơn vị và hai tài nguyên riêng, bộ còn lại không có dòng chiếm dụng, tổng chiếm dụng bằng 2. (2) Given một yêu cầu chưa commit, When ghi dòng cuối thất bại trong cùng miền, Then không có bộ thành công hoặc giữ lẻ của yêu cầu đó; nếu yêu cầu khác thành công thì phân bổ của nó vẫn nguyên. (3) Given yêu cầu thắng đã có kết quả, When gửi lại cùng khóa/nội dung, Then trả cùng bộ và hạn, tổng vẫn bằng 2. Thu mã yêu cầu, thời điểm đồng bộ, bản ghi bộ/dòng, số đơn vị và trạng thái commit sau khi cả hai hoàn tất; thông báo giao diện đơn thuần không chứng minh bất biến.

**Bài 4.** Bảng đầu ra tối thiểu:

| Sự kiện | Thay đổi hợp lệ | Không tự thay đổi | Vai trò / dấu vết |
|---|---|---|---|
| Gộp hồ sơ | NB-401, NB-499 cùng ánh xạ P-401; bảo toàn tham chiếu lịch cũ | Không xóa hoặc hủy lịch vì đổi định danh | Quản lý định danh; hồ sơ nguồn–đích, căn cứ xác minh, người duyệt, thời gian |
| Phát hiện xung đột | Tạo ngoại lệ hai lịch cùng người bệnh giao nhau 10:15–10:30 | Không bỏ qua vì tài nguyên khác nhau; không tự chọn lịch để hủy | Điều phối được phân quyền; mã hai lịch, khoảng xung đột, người nhận xử lý |
| Hủy LH-499 | Hủy theo phê duyệt, nhả phân bổ tương lai đủ điều kiện; ghi 400.000 đồng cần xử lý và điều chỉnh yêu cầu quyền lợi dự kiến 600.000 đồng | Không hoàn 1.000.000 đồng cho người bệnh; không coi 600.000 đồng là tiền bảo hiểm đã trả; không hủy LH-401 | Điều phối và tài chính theo quyền riêng; quyết định hủy, dòng phân bổ, khoản thu, giao dịch hoàn/điều chỉnh và trạng thái đối soát |
| Sửa KQ-401 | Tạo v2, giữ v1 và liên kết DV-OLD | Không sửa đè v1, không nhả phân bổ LH-401, không hoàn tiền LH-499 từ sự kiện sửa kết quả | Vai trò điều chỉnh kết quả; phiên bản trước–sau, lý do, người sửa và thời gian |

Hai chốt kiểm soát: quyền đặt lịch chỉ cho biết rảnh/bận và dữ liệu tiếp nhận cần thiết, không mở nội dung kết quả; sự kiện sửa kết quả không được gọi luồng hủy/nhả tài nguyên. Các chốt này cần được thử bằng vai trò không đủ quyền và kiểm tra dấu vết, vì chỉ ẩn nút trên màn hình chưa bảo đảm kiểm soát truy cập.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không tạo lượt khám hoặc kết quả chỉ từ việc giữ một bộ tài nguyên thành công?
2. Khóa kỹ thuật, giữ tạm nghiệp vụ và khóa vận hành khác nhau ở quyết định nào cần bảo vệ?
3. Điều gì sai nếu khi xác nhận vẫn tính bộ `COMMITTED` là một giữ tạm rồi cộng thêm phân bổ xác nhận?
4. Bác sĩ đã rảnh và người bệnh không trùng lịch có đủ để kết luận bộ phòng–máy thay thế hợp lệ không? Vì sao?
5. Nếu một hệ thống bên ngoài chỉ cho đọc rảnh/bận, cơ sở có được công bố “đã giữ đủ bộ” ngay sau khi đọc không?
6. Thông báo xung đột công khai và log nội bộ nên khác nhau như thế nào để vừa xử lý tranh chấp vừa bảo vệ thông tin người bệnh?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Giữ tạm chỉ cam kết năng lực có thời hạn cho một lịch dự kiến. Lượt khám là lần tiếp nhận thực tế, chỉ định là yêu cầu dịch vụ có thẩm quyền và kết quả là đầu ra của dịch vụ; các đối tượng có vòng đời riêng nên không được suy diễn từ giữ chỗ.
2. Khóa kỹ thuật bảo vệ thao tác đọc–kiểm tra–ghi ngắn khi có tranh chấp; giữ tạm dành năng lực trong thời gian người dùng hoàn tất; khóa vận hành chặn nhận mới theo quyết định nghỉ/bảo trì. Chúng không thay thế nhau, nhất là không dùng giao dịch mở để chờ người dùng.
3. Một cam kết bị đếm hai lần, làm năng lực trông như hết dù thực tế chỉ có một lịch. Phải chuyển cùng cam kết từ giữ sang xác nhận không khoảng hở, rồi tính đúng một lần trong sổ năng lực.
4. Chưa đủ: phòng và máy phải tạo thành tổ hợp được phép, còn khả dụng đúng từng khoảng, cùng các nhân sự và điều kiện địa điểm/phần đệm. Hai điều kiện đã đạt không chứng minh toàn bộ điều kiện cần đã đạt.
5. Không. Rảnh/bận chỉ là ảnh chụp, có thể đổi trước khi đặt; cần giữ hoặc đặt có điều kiện được bên đó bảo đảm, hoặc công bố lịch chờ xác nhận. Không có cơ chế ấy thì không được hứa nguyên tử xuyên hệ thống.
6. Thông báo ngoài chỉ nêu khung giờ không còn khả dụng và phương án tiếp theo, không nêu người đang giữ chỗ. Log nội bộ theo quyền ghi mã yêu cầu, tài nguyên/khoảng, trạng thái trước–sau, thời gian và lý do để đối soát; không sao chép nội dung kết quả chuyên môn vì không cần để giải thích tranh chấp năng lực.

</details>

## Checklist nghiệm thu

- [ ] Mỗi loại lịch có danh sách tài nguyên bắt buộc, số đơn vị, tổ hợp thay thế và phiên bản nhu cầu đã được người có thẩm quyền chấp nhận.
- [ ] Các khoảng của từng tài nguyên bao gồm đúng phần đệm, dùng ngày/múi giờ rõ ràng; ca giao khoảng và ca chạm biên kết thúc–bắt đầu cho kết quả khác nhau đúng quy ước.
- [ ] Hai yêu cầu tranh chấp thật ở điểm kiểm tra/ghi không thể cùng vượt năng lực; yêu cầu thất bại không để lại phần giữ lẻ trong cùng miền.
- [ ] Tạo giữ thành công có đủ dòng và hạn theo nguồn thời gian có thẩm quyền; đóng trình duyệt không làm giữ tồn tại vô hạn.
- [ ] Xác nhận, hết hạn và hủy giữ dùng điều kiện trạng thái/phiên bản thống nhất; đúng mốc hết hạn không được xác nhận, tác vụ dọn không thu hồi lịch đã cam kết.
- [ ] Gửi lại cùng khóa/nội dung trả cùng kết quả và hạn; khác nội dung bị từ chối; mất phản hồi không nhân đôi giữ hoặc lịch.
- [ ] Chuyển giữ sang phân bổ xác nhận không có khoảng hở hoặc đếm đôi; đổi lịch thất bại giữ nguyên lịch cũ.
- [ ] Với nhiều hệ thống, đã ghi năng lực bảo đảm của từng bên, hạn chung, người xử lý bù/đối soát và bằng chứng trước khi công bố hoàn tất.
- [ ] Gộp hồ sơ bảo toàn mã lịch và phát hiện lại xung đột theo định danh chuẩn; không tự hủy lịch hoặc giải phóng bộ chỉ vì gộp.
- [ ] Hủy đã thu tiền tách phần người bệnh đã nộp, phần bảo hiểm dự kiến và trạng thái hoàn/điều chỉnh; không tuyên bố đã hoàn khi chỉ mới nhả tài nguyên.
- [ ] Thử quyền truy cập bằng vai trò không được phép; thông báo xung đột không lộ danh tính, sửa kết quả giữ phiên bản/lý do và không tự kích hoạt nhả tài nguyên.

## Tài liệu tham khảo

Các nguồn dưới đây được đối chiếu theo bản **FHIR R4 v4.0.1** để cố định ngữ nghĩa tham khảo, không ngụ ý đây là bản mới nhất hoặc quy định bắt buộc tại Việt Nam. Thời hạn giữ, bộ tài nguyên cụ thể, hoàn tiền và phân vai trong bài là chính sách giả lập cần được cơ sở phê duyệt; tài liệu FHIR không tự quyết định các chính sách đó.

1. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html): Tra phạm vi lịch hẹn, thành phần tham gia, quan hệ với Encounter và lưu ý rằng thấy khả dụng không bảo đảm đặt thành công.
2. [HL7 FHIR R4 — Schedule](https://hl7.org/fhir/R4/schedule.html): Tra lịch năng lực của nhân sự, địa điểm, thiết bị; việc xem nhiều lịch khi một cuộc hẹn cần nhiều tài nguyên và tách rảnh/bận khỏi chi tiết cuộc hẹn.
3. [HL7 FHIR R4 — Slot](https://hl7.org/fhir/R4/slot.html): Tra khung thời gian, trạng thái rảnh/bận và khả năng nhiều lịch dùng chung theo năng lực; không diễn giải một Slot thành giao thức giữ đủ bộ có thời hạn.
4. [HL7 FHIR R4 — RESTful API, mục Batch/Transaction và Transaction Processing Rules](https://hl7.org/fhir/R4/http.html): Tra phân biệt xử lý từng phần với thành công/thất bại cùng nhau trên máy chủ hỗ trợ transaction. Không dùng đặc tả này làm bằng chứng đã có cam kết nguyên tử xuyên các hệ thống độc lập.
