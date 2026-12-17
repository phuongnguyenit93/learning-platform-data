# Quan hệ một người bệnh với nhiều lịch hẹn và lượt khám

> **Trọng tâm bài học:** Phân biệt người bệnh, lịch hẹn và lượt khám để theo dấu đúng chỉ định, kết quả và chi phí của từng lần phục vụ. **Nguyên tắc cốt lõi:** Gộp định danh không gộp các lần đến; mọi xử lý trùng, hủy và điều chỉnh phải giữ liên kết nguồn, thẩm quyền và lịch sử thay đổi.

## Mục tiêu học tập

- Phân biệt hồ sơ định danh, lịch hẹn, lượt khám, chỉ định và kết quả qua khóa và vòng đời riêng.
- Lập mô hình một người bệnh có nhiều lịch và nhiều lượt, gồm lượt đến trực tiếp không có lịch gốc.
- Kiểm chứng xung đột công suất, trùng thời gian người bệnh và tiếp nhận lặp bằng dữ liệu giả lập.
- Xác định những liên kết phải bảo toàn khi gộp hồ sơ trùng và điều chỉnh kết quả đã công bố.
- Tính phí còn hiệu lực, phần từng bên chịu, khoản phải hoàn và tiền thu ròng sau hủy dịch vụ đã thu tiền.
- Kiểm tra quyền truy cập theo vai trò và dấu vết cần có trước khi nghiệm thu quy trình.

## Vì sao phải tách ba đối tượng này?

Một người bệnh có thể đặt lịch nhiều lần, đổi lịch, không đến một cuộc hẹn, đến khám không hẹn trước hoặc quay lại cơ sở y tế trong cùng ngày. Vì vậy, không thể dùng một bản ghi duy nhất để vừa đại diện cho người bệnh, vừa làm lịch hẹn, vừa ghi nhận lần cung cấp dịch vụ thực tế.

Trong bản đồ vận hành cơ sở y tế, cần phân biệt ít nhất ba câu hỏi:

- **Người này là ai trong hệ thống?** Trả lời bằng hồ sơ định danh người bệnh.
- **Cơ sở đã dự kiến phục vụ người này vào lúc nào?** Trả lời bằng lịch hẹn.
- **Cơ sở thực tế đã tiếp nhận và xử lý lần nào?** Trả lời bằng lượt khám.

Tách đúng các đối tượng giúp tiếp nhận không tạo hồ sơ trùng, điều phối không giữ chỗ sai, bộ phận dịch vụ trả kết quả đúng lượt và thu ngân không cộng nhầm viện phí của các lần đến khác nhau. Bài này tập trung vào các quan hệ đó trong nghiệp vụ y tế, không hướng dẫn chẩn đoán hoặc điều trị.

Toàn bộ tên mã, thời gian và số tiền trong bài là **dữ liệu giả lập**. Quy tắc giữ chỗ, tách lượt và phân chia chi phí là chính sách minh họa của một cơ sở giả định, không phải quy định áp dụng chung cho mọi cơ sở hay quyền lợi bảo hiểm thực tế.

## 1. Từ điển đối tượng: định danh, dự kiến và thực tế

| Đối tượng | Đại diện cho điều gì? | Khóa minh họa | Không nên dùng thay cho |
|---|---|---|---|
| Hồ sơ định danh người bệnh | Bản ghi nhận diện và liên hệ của một người trong phạm vi cơ sở hoặc mạng lưới đã xác định | `patient_id` | Một lịch hẹn, một lượt khám hoặc toàn bộ hồ sơ bệnh án |
| Lịch hẹn | Cam kết/dự kiến phục vụ theo một khoảng thời gian và nguồn lực | `appointment_id` | Bằng chứng người bệnh đã đến hay đã dùng dịch vụ |
| Lượt khám | Một lần tiếp nhận và tổ chức xử lý nghiệp vụ theo quy tắc tách lượt của cơ sở | `encounter_id` | Danh tính người bệnh hoặc một chỉ định riêng lẻ |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong ngữ cảnh của lượt khám | `order_id` | Lịch hẹn hoặc kết quả thực hiện |
| Kết quả dịch vụ | Nội dung đầu ra và các phiên bản được phép công bố của một chỉ định | `result_id`, `version` | Chính chỉ định, biên lai hoặc lần khám mới |
| Khoản phí, phân bổ và thanh toán | Nghĩa vụ chi trả, phần từng bên chịu và tiền đã thực sự thu/hoàn | `charge_id`, `allocation_id`, `payment_id` | Trạng thái đã thực hiện dịch vụ |

**Người bệnh ngoài đời không đồng nhất với số lượng hồ sơ đang tồn tại.** Cùng một người có thể bị đăng ký thành hai hồ sơ do sai thông tin hoặc đăng ký ở nhiều đầu mối. Ngược lại, hai người trùng tên vẫn là hai người khác nhau. Mục tiêu nghiệp vụ là quy các hồ sơ đã xác minh về đúng người, không phải mặc định mọi bản ghi gần giống đều thuộc một người.

“Hồ sơ người bệnh” cần được dùng có định nghĩa. Trong bài này, cụm từ đó chỉ **hồ sơ định danh hành chính**. Hồ sơ bệnh án và tài liệu chuyên môn có vòng đời, tác giả, quyền truy cập và yêu cầu lưu trữ riêng; không thể coi việc gộp hồ sơ định danh là quyền tự do hợp nhất mọi tài liệu chuyên môn.

### Những câu dễ gây hiểu sai

- “Người bệnh đã đặt lịch” không có nghĩa “đã có lượt khám”.
- “Đã tạo lượt” không có nghĩa “mọi dịch vụ đã hoàn thành”.
- “Có chỉ định” không có nghĩa “có kết quả”.
- “Đã trả kết quả” không có nghĩa “đã thanh toán đủ”.
- “Cùng người và cùng ngày” không có nghĩa “cùng một lượt”.
- “Đổi hồ sơ định danh chuẩn” không có nghĩa “đổi người nhận dịch vụ”. Trường hợp gán nhầm sang người khác phải được xử lý như một sự cố khác.

## 2. Mô hình quan hệ và phạm vi của từng khóa

### Quan hệ cốt lõi

```mermaid
flowchart TD
    P["Hồ sơ người bệnh chuẩn"] -->|"có 0..N"| A["Lịch hẹn"]
    P -->|"có 0..N"| V["Lượt khám"]
    A -->|"sinh 0..1 lượt trong bài"| V
    D["Đến trực tiếp, không có lịch gốc"] -->|"được tiếp nhận thành"| V
    V -->|"có 0..N"| O["Chỉ định dịch vụ"]
    O -->|"có 0..N"| R["Kết quả hoặc thành phần kết quả"]
    R -->|"giữ lịch sử"| H["Các phiên bản có lưu vết"]
    V -->|"truy nguồn"| C["Khoản phí"]
    C -->|"tách trách nhiệm"| F["Phân bổ từng bên chịu"]
    C -->|"đối chiếu"| T["Giao dịch thu và hoàn"]
```

Mỗi lịch hẹn trong bài thuộc đúng một hồ sơ người bệnh đã xác định; mỗi lượt khám thuộc đúng một người bệnh. Các nhánh trên thể hiện quan hệ dữ liệu, không phải mọi người bệnh đều phải đi qua mọi bước.

**Quy tắc phạm vi:** một lịch hẹn tiếp nhận cá nhân sinh tối đa một lượt khám hợp lệ trong mô hình minh họa. Bấm tiếp nhận lại phải mở lượt đã có, không sinh lượt mới. Nếu cơ sở tổ chức một lịch theo gói thành nhiều lượt, cần mô hình liên kết riêng và xác định rõ lượt nào tiêu thụ phần giữ chỗ nào; không âm thầm biến khóa liên kết thành quan hệ nhiều-nhiều.

Đối chiếu chuẩn tham chiếu: [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html) mô tả cuộc hẹn có thể dẫn đến một hoặc nhiều Encounter; [Encounter](https://hl7.org/fhir/R4/encounter.html) cũng nêu ranh giới lượt thay đổi theo tổ chức. Vì vậy, giới hạn một lịch cá nhân sinh tối đa một lượt ở đây là **quyết định thiết kế của tình huống**, không phải ràng buộc chung của FHIR.

Tương tự, một chỉ định có thể chưa có kết quả, có nhiều thành phần kết quả hoặc nhiều phiên bản. Không được áp đặt “một chỉ định luôn bằng một dòng kết quả”. Tuy nhiên, mỗi kết quả phải xác định được chỉ định và người bệnh tương ứng, kể cả khi giao diện hiển thị nhiều thành phần chung trong một phiếu.

### Các khóa tối thiểu cần theo dõi

| Bản ghi | Thông tin định danh và liên kết cần có | Ý nghĩa nghiệp vụ |
|---|---|---|
| Người bệnh | `patient_id`, mã hồ sơ tại cơ sở, trạng thái hồ sơ, hồ sơ chuẩn nếu đã gộp | Nhận diện hồ sơ, tra cứu các mã cũ và ngăn tạo lịch mới dưới mã đã ngừng dùng |
| Lịch hẹn | `appointment_id`, `patient_id`, thời điểm bắt đầu/kết thúc, cơ sở, nguồn lực, trạng thái | Đối chiếu người được hẹn, phần công suất được giữ và diễn biến thay đổi |
| Lượt khám | `encounter_id`, `patient_id`, `appointment_id` có thể rỗng, thời điểm tiếp nhận, trạng thái | Phân biệt lần đến thực tế và truy ngược nguồn phát sinh |
| Chỉ định | `order_id`, `encounter_id`, mã dịch vụ, trạng thái | Gắn đúng yêu cầu dịch vụ vào đúng lần tiếp nhận |
| Kết quả | `result_id`, `order_id`, phiên bản, trạng thái công bố, người và thời điểm xác nhận | Đảm bảo kết quả không trôi sang lượt khác và sửa đổi không làm mất lịch sử |
| Chi phí | Khoản phí nguồn, lượt khám, chỉ định nếu có, bên chịu, khoản thu/hoàn liên quan | Truy được dịch vụ tạo phí và tiền của từng bên |

Không dùng số điện thoại, họ tên hay số thứ tự hàng đợi làm khóa thay thế. Số điện thoại có thể đổi hoặc dùng chung; số thứ tự có thể lặp lại mỗi ngày. Khóa nội bộ cần ổn định; mã tích hợp phải kèm hệ thống/cơ sở phát hành để tránh hai hệ thống có cùng mã nhưng khác người.

Nếu lưu dư `patient_id` ở cả chỉ định, kết quả và lượt khám để phục vụ tra cứu, chúng phải tuân theo cùng một quy tắc phân giải hồ sơ chuẩn. Bản sao phục vụ tìm kiếm không được trở thành một nguồn định danh độc lập.

### Các điều kiện luôn phải đúng

1. Một lịch hẹn cá nhân không chứa hai người bệnh. Đặt lịch hộ phải tách người được hẹn khỏi người liên hệ hoặc người thanh toán.
2. Lượt khám phát sinh từ lịch hẹn phải thuộc cùng người bệnh sau khi phân giải các mã đã được gộp hợp lệ.
3. Một lượt khám không được đổi sang một người khác chỉ bằng thao tác sửa thông tin trên màn hình.
4. Tiếp nhận lặp lại cùng lịch không tạo lượt khám thứ hai.
5. Chỉ định và kết quả phải truy ngược được đến lượt khám nguồn; một hồ sơ có nhiều lượt không cho phép chọn lượt tùy ý.
6. Gộp hồ sơ không được tự động gộp các lượt, các lịch, chỉ định hoặc công nợ.
7. Không xóa lịch sử để làm cho một quan hệ sai trông như chưa từng tồn tại.

## 3. Hai vòng đời liên quan nhưng không thay thế nhau

### Lịch hẹn là vòng đời của kế hoạch

Một luồng minh họa:

```text
GIỮ_CHỖ → ĐÃ_XÁC_NHẬN → ĐÃ_TIẾP_NHẬN
    │             ├── ĐÃ_HỦY
    │             └── KHÔNG_ĐẾN
    └── HẾT_HẠN_GIỮ_CHỖ
```

- `GIỮ_CHỖ` có thời hạn rõ ràng và có thể chiếm công suất theo chính sách.
- `ĐÃ_XÁC_NHẬN` giữ nguồn lực đã cam kết.
- `ĐÃ_TIẾP_NHẬN` cho biết cuộc hẹn đã được sử dụng để tiếp nhận; không tự nói rằng lượt khám đã kết thúc.
- `KHÔNG_ĐẾN` chỉ được xác định sau ngưỡng thời gian và bước kiểm tra do cơ sở quy định. Không tạo lượt khám giả để đánh dấu không đến.
- `ĐÃ_HỦY` hoặc hết hạn giải phóng phần giữ chỗ thích hợp, nhưng không xóa lịch sử đặt lịch.

Đổi thời gian phải có lịch sử giờ cũ, giờ mới, lý do và người thao tác. Cơ sở có thể giữ nguyên mã lịch hẹn hoặc hủy lịch cũ rồi tạo lịch thay thế có liên kết. Cần chọn một cách thống nhất và quy định cách đếm báo cáo để một lần đổi không biến thành hai cuộc hẹn độc lập.

### Lượt khám là vòng đời của lần tiếp nhận thực tế

```text
ĐÃ_ĐĂNG_KÝ → ĐÃ_TIẾP_NHẬN → ĐANG_XỬ_LÝ → KẾT_THÚC
       └── HỦY_LƯỢT_THEO_QUY_TRÌNH
```

Tên trạng thái có thể khác ở từng cơ sở. Điểm quan trọng là phải có điều kiện chuyển: ai thực hiện, lúc nào, có cần đối chiếu dịch vụ hoặc công nợ không. Trạng thái chuyên môn, trạng thái dịch vụ và trạng thái thanh toán nên là các chiều độc lập, thay vì một cờ “hoàn tất” dùng cho tất cả.

Ví dụ, một lượt có thể đã kết thúc tiếp nhận/xử lý nhưng còn khoản chờ đối soát bảo hiểm. Một chỉ định bị hủy không mặc nhiên hủy toàn bộ lượt, và hủy lịch chưa sử dụng không phải là thao tác hủy dịch vụ đã phát sinh trong lượt.

### Quy tắc tách lượt cần được chốt bằng nghiệp vụ

Cùng người, cùng ngày có thể là một lượt tiếp diễn hoặc một lượt mới. Không nên quyết định chỉ bằng ngày trên lịch. Các tiêu chí cần làm rõ gồm:

- Cơ sở, loại hình phục vụ và quy trình tiếp nhận có thay đổi không?
- Lần trước đã kết thúc chưa, hay người bệnh chỉ quay lại hoàn tất một bước của chính lượt đó?
- Việc quay lại có yêu cầu đăng ký độc lập theo chính sách của cơ sở không?
- Quy tắc thanh toán có yêu cầu đơn vị tính phí riêng không, và có thực sự cần lượt nghiệp vụ riêng hay chỉ nhóm phí riêng?
- Kết quả được nhận muộn có thuộc chỉ định cũ không? Nếu có, không tạo lượt mới chỉ vì ngày nhận kết quả khác ngày tiếp nhận.

Trong phạm vi bài này, lượt đến trực tiếp buổi chiều đã được đăng ký độc lập là lượt mới. Một lần quay lại chỉ để nhận kết quả của chỉ định cũ vẫn được tra từ lượt nguồn. Đây là các giả định phục vụ thực hành, không phải quy tắc lâm sàng.

## 4. Một bộ dữ liệu xuyên suốt để nhìn rõ quan hệ

Cơ sở giả lập `CS01` quản lý lịch cá nhân theo múi giờ `Asia/Ho_Chi_Minh`. Khoảng hẹn dùng dạng **[bắt đầu, kết thúc)**: lấy thời điểm bắt đầu, không lấy thời điểm kết thúc. Nguồn lực `NV01` và `NV02` đều có công suất một người tại một thời điểm. Cơ sở không cho cùng một người có hai lịch đang giữ chỗ trùng thời gian, trừ ngoại lệ được người điều phối có thẩm quyền phê duyệt và lưu lý do.

### Hồ sơ người bệnh trước khi xử lý trùng

| Mã hồ sơ | Nhãn giả lập | Tình trạng ban đầu |
|---|---|---|
| `P001` | Người A | Hồ sơ đang sử dụng tại CS01 |
| `P099` | Người A đăng ký lại | Hồ sơ khác, chưa xác minh có trùng P001 hay không |
| `P002` | Người B | Người khác, không liên quan đến P001/P099 |

Những thông tin giống nhau chỉ tạo **ứng viên nghi trùng**. Trong tình huống thực hành, bộ phận quản lý hồ sơ đã hoàn thành bước xác minh theo quy trình được phê duyệt và kết luận `P099` là hồ sơ trùng của `P001`. Người học không được suy ra kết luận này chỉ từ nhãn trong bảng.

### Lịch hẹn ngày 12/05/2027

| Mã lịch | Hồ sơ khi đặt | Khoảng hẹn | Nguồn lực | Tình trạng trước xử lý |
|---|---|---|---|---|
| `A101` | P001 | 09:00–09:20 | NV01 | Đã xác nhận |
| `A102` | P099 | 09:10–09:30 | NV02 | Đã xác nhận trước khi biết hồ sơ trùng |
| `A103` | P001 | 09:20–09:40 | NV01 | Đã xác nhận |
| `REQ104` | P002 | 09:10–09:30 | NV01 | Yêu cầu mới, chưa phải lịch đã đặt thành công |

Đọc bảng theo hai loại xung đột:

- `A101` và `A103` **không trùng thời gian** theo quy tắc khoảng nửa mở. Chúng vẫn phải đáp ứng các điều kiện khác, chẳng hạn thời gian chuẩn bị nguồn lực nếu cơ sở có quy định.
- `REQ104` trùng công suất `NV01` với cả `A101` và `A103`; không được xác nhận như lịch hợp lệ.
- `A102` không dùng chung nguồn lực với A101 hoặc A103, nhưng giao thời gian với cả hai lịch của **cùng một người** sau khi xác minh và gộp định danh. Hệ thống phải đưa ra xử lý xung đột, không tự xóa một lịch.

Giả định người điều phối đã làm rõ với người bệnh và hủy `A102` theo quy trình của cơ sở, lưu lý do `TRÙNG_LỊCH_SAU_GỘP_HỒ_SƠ`. Số lượng lịch không bị giảm bằng cách xóa bản ghi; chỉ trạng thái và phần công suất giữ chỗ thay đổi.

### Lượt khám sau đó

| Mã lượt | Người bệnh chuẩn | Lịch hẹn gốc | Dữ kiện thực tế |
|---|---|---|---|
| `V201` | P001 | A101 | Tiếp nhận lúc 08:55 ngày 12/05/2027 |
| `V202` | P001 | Không có | Đến trực tiếp lúc 15:00 cùng ngày, được đăng ký một lượt độc lập theo giả định của bài |

`A103` được xác định không đến sau bước kiểm tra theo chính sách, nên không có lượt khám phát sinh. `A102` đã hủy trước tiếp nhận, cũng không có lượt. P001 có nhiều lịch nhưng chỉ hai lượt trong bảng; không thể suy ra số lượt từ số lịch.

Việc đến sớm lúc 08:55 không đổi giờ đã hẹn 09:00. Cần giữ riêng giờ dự kiến, giờ đến và giờ tiếp nhận để đo đúng thời gian chờ và mức độ sử dụng công suất.

## 5. Ngăn đặt trùng và tiếp nhận trùng tại đúng điểm nghiệp vụ

### Đặt trùng không chỉ là hai dòng giống hệt nhau

Cần phân biệt:

| Hiện tượng | Dấu hiệu | Cách xử lý phù hợp |
|---|---|---|
| Gửi lại cùng yêu cầu | Người dùng nhấn hai lần hoặc kênh tích hợp thử lại cùng mã yêu cầu | Trả lại lịch đã tạo bằng khóa chống lặp, không giữ thêm công suất |
| Trùng nguồn lực | Hai lịch còn hiệu lực vượt công suất nguồn lực trong khoảng giao nhau | Từ chối xác nhận hoặc đưa vào hàng chờ không chiếm chỗ |
| Trùng thời gian người bệnh | Cùng người có nhiều lịch giao nhau dù khác nguồn lực | Cảnh báo/chặn theo chính sách; ngoại lệ phải có thẩm quyền và lý do |
| Trùng do hồ sơ khác mã | Hai mã hồ sơ sau đó được xác minh cùng người | Sau gộp, rà lại lịch còn hiệu lực; tạo việc xử lý xung đột |
| Nhiều lịch hợp lệ | Cùng người đặt các khoảng không giao nhau | Cho phép nếu không vi phạm điều kiện khác |

Với hai khoảng `[s1, e1)` và `[s2, e2)`, điều kiện giao nhau là:

```text
s1 < e2 VÀ s2 < e1
```

Phải kiểm tra `bắt đầu < kết thúc`, múi giờ và lịch làm việc. Nếu cần thời gian đệm trước/sau phục vụ, khoảng chiếm công suất có thể rộng hơn khoảng hiển thị cho người bệnh; không tự thêm thời gian đệm mà chưa có chính sách.

### Kiểm tra phải có hiệu lực tại lúc xác nhận

Hai nhân viên có thể cùng nhìn thấy một chỗ trống. Kiểm tra khi mở màn hình là chưa đủ. Tại bước xác nhận, hệ thống phải bảo đảm chỉ số lịch trong công suất cho phép được ghi thành công; yêu cầu còn lại nhận kết quả rõ ràng là hết chỗ hoặc cần chọn lại. Không được cùng trả “thành công” rồi mới âm thầm bỏ một lịch.

Khóa chống lặp giải quyết việc **cùng yêu cầu được gửi lại**. Nó không thay thế kiểm tra công suất của **hai yêu cầu khác nhau**. Ngược lại, kiểm tra công suất không được biến yêu cầu gửi lại thành lỗi khó hiểu khi lịch đã tạo thành công.

### Tiếp nhận một lịch hẹn nhiều lần

Khi quầy tiếp nhận mở `A101`:

1. Xác minh người đến và phân giải hồ sơ chuẩn, bao gồm mã cũ đã được gộp.
2. Kiểm tra trạng thái lịch, cơ sở phục vụ và trường hợp ngoại lệ như đến muộn hoặc đã hủy.
3. Nếu chưa có lượt, tạo `V201` và liên kết `A101` trong một thao tác nghiệp vụ nhất quán.
4. Nếu đã có `V201`, hiển thị lượt đó; không tạo `V203` vì nhân viên bấm lại hoặc máy quầy bị gián đoạn.
5. Nếu lịch và lượt đang trỏ sang hai người khác nhau, dừng tiếp nhận tự động và chuyển xử lý có kiểm soát. Không tự sửa để vượt qua kiểm tra.

Trường hợp cần đăng ký một lượt khác thực sự phải đi theo quy trình lượt mới và có nguồn phát sinh phù hợp, không tái sử dụng lịch đã tiêu thụ chỉ để vượt giới hạn.

## 6. Gộp hồ sơ trùng: hợp nhất định danh, không nghiền phẳng lịch sử

Gộp hồ sơ là thao tác ảnh hưởng nhiều phân hệ: lịch, tiếp nhận, dịch vụ, kết quả, thuốc, viện phí và bảo hiểm. Nó cần quyền chuyên biệt và hồ sơ lý do, không phải nút chỉnh tên thông thường.

### Quy trình nghiệp vụ tối thiểu

1. **Lập nghi vấn:** ghi cặp hồ sơ, nguyên nhân phát hiện và các phần cần xác minh. Chưa thay đổi quyền truy cập hay hợp nhất nội dung.
2. **Xác minh và phê duyệt:** người có thẩm quyền xác nhận đây là cùng người bằng quy trình của cơ sở. Trùng tên/số liên hệ không đủ làm kết luận tự động.
3. **Chọn hồ sơ chuẩn:** trong ví dụ là `P001`; `P099` được đánh dấu đã gộp vào P001, không còn dùng để đăng ký mới.
4. **Duy trì truy vết:** tra P099 vẫn tìm được hồ sơ chuẩn. Lưu mã gốc, mã đích, thời điểm, người yêu cầu, người duyệt, lý do và các bản ghi bị ảnh hưởng.
5. **Đồng bộ liên kết có kiểm soát:** các phân hệ có thể cập nhật khóa hoặc dùng bảng ánh xạ, nhưng phải tra cứu nhất quán theo P001 và vẫn chứng minh được nguồn gốc dưới P099.
6. **Rà xung đột sau gộp:** lịch giao nhau, thông tin hành chính khác nhau, quyền truy cập, công nợ, mã bảo hiểm và bản ghi đã được gửi ra ngoài.
7. **Đối chiếu kết quả:** đủ bản ghi nguồn, không mồ côi, không lặp khoản thu hoặc phân bổ và không mở rộng quyền xem ngoài phạm vi đã được phép.

Không có chỉ dẫn “sao chép toàn bộ lịch sử sang hồ sơ chuẩn rồi xóa hồ sơ cũ”. Cách này dễ nhân đôi dữ liệu và làm mất bằng chứng nguồn gốc.

### Áp dụng cho bộ dữ liệu

Sau khi gộp:

- P099 trở thành mã cũ tra cứu được, trỏ về P001.
- A102 được hiểu là lịch của P001 nhưng vẫn giữ thông tin đặt ban đầu dưới P099.
- A101, A102 và A103 vẫn là ba lịch có ba mã riêng. A102 phải được xử lý xung đột bằng quyết định có lưu vết; không gộp A101 và A102 thành một lịch không rõ giờ.
- V201 và V202 vẫn là hai lượt riêng, dù đều thuộc P001 và cùng ngày.
- Các khoản thu giữ nguyên mã giao dịch và chủ thể giao dịch. Một người khác đã thanh toán hộ không bị đổi thành P001 chỉ vì P001 là hồ sơ chuẩn.
- Quyền lợi bảo hiểm không được tự sao chép hoặc coi là tăng lên vì có hai hồ sơ. Việc xác định đúng người và việc xác định quyền lợi áp dụng là hai bước khác nhau.

### Nếu phát hiện gộp sai

Cần quy trình khắc phục riêng có phê duyệt, xác định phạm vi tài liệu đã xem/chia sẻ và các giao dịch đã phát sinh. Không cho phép “hoàn tác” bằng cách đổi ngược một khóa rồi coi như không có ảnh hưởng. Sau gộp có thể đã xuất hiện chỉ định, kết quả hoặc yêu cầu chi trả mới; từng liên kết phải được xác minh lại. Nếu thực chất có lượt bị gán nhầm người, việc sửa phải phối hợp chủ sở hữu nghiệp vụ và lưu vết sự cố, không xử lý như sửa lỗi chính tả.

## 7. Theo dấu từ lượt khám sang dịch vụ, kết quả và viện phí

Một màn hình tổng quan người bệnh có thể gom nhiều lượt để tra cứu, nhưng mỗi thao tác tạo hoặc sửa dữ liệu phải thể hiện rõ **đang làm trên lượt nào**. Cần hiển thị mã lượt, ngày tiếp nhận và trạng thái ngay tại bước xác nhận chỉ định, trả kết quả hoặc thu tiền. “Lượt gần nhất” không phải quy tắc gán mặc định an toàn cho mọi nghiệp vụ.

### Nhánh dịch vụ của V201

Trong ví dụ, V201 có ba chỉ định dịch vụ giả lập, không mang ý nghĩa hướng dẫn chuyên môn:

| Chỉ định | Mã dịch vụ | Phí ban đầu | Bên bảo hiểm chịu theo dữ liệu giả lập | Người bệnh chịu | Tình trạng tại thời điểm xem xét |
|---|---|---:|---:|---:|---|
| O301 | DV_A | 200.000 đồng | 120.000 đồng | 80.000 đồng | Đã thực hiện |
| O302 | DV_B | 300.000 đồng | 180.000 đồng | 120.000 đồng | Đã thực hiện, có kết quả |
| O303 | DV_C | 200.000 đồng | 0 đồng | 200.000 đồng | Chưa thực hiện, đề nghị hủy |
| **Tổng** | | **700.000 đồng** | **300.000 đồng** | **400.000 đồng** | |

Giả định các phần bảo hiểm trên đã được xác định theo thỏa thuận giả lập, không có giảm giá hoặc bên thứ ba khác. Thu ngân đã thu đủ 400.000 đồng từ người bệnh; 300.000 đồng còn lại là phần phải thu bên bảo hiểm, **chưa phải tiền đã nhận**.

Cần tách:

```text
Tổng phí còn hiệu lực = phần người bệnh chịu + phần bảo hiểm chịu + phần bên khác chịu

Tiền người bệnh đã nộp ≠ tổng phí ≠ tiền bảo hiểm đã thanh toán
```

Trong thực tế, nếu phần bảo hiểm mới là dự kiến thì phải ghi rõ “dự kiến/chờ xác nhận”, kèm căn cứ và thời điểm kiểm tra. Không trình bày số dự kiến như quyền lợi đã được chấp nhận. Thay đổi bên chịu cần giữ lại phân bổ cũ và lý do, không sửa một ô khiến người đối soát không biết vì sao số tiền đổi.

### Hủy O303 sau khi đã thu tiền

Bài đặt giả định O303 chưa thực hiện, đủ điều kiện hủy theo chính sách và đã được người có thẩm quyền duyệt. Không áp dụng quy tắc này cho dịch vụ đã thực hiện hoặc thuốc đã cấp; các trường hợp đó cần quy trình nghiệp vụ riêng.

Các bước phải nhìn thấy được:

1. Xác nhận chỉ định đúng `O303`, đúng lượt `V201`, đúng người bệnh; không chọn theo tổng tiền của P001 trên toàn bộ lịch sử.
2. Kiểm tra trạng thái thực hiện và các phụ thuộc. Nếu đã thực hiện, không cho đi tiếp bằng luồng “chưa thực hiện”.
3. Ghi hủy nghiệp vụ với lý do, người phê duyệt và thời điểm; không xóa chỉ định.
4. Ghi điều chỉnh giảm phí 200.000 đồng và giảm phần người bệnh chịu tương ứng. Giữ chứng từ cũ và liên kết chứng từ điều chỉnh theo quy trình của cơ sở.
5. Xác định khoản phải hoàn 200.000 đồng cho đúng chủ thể đã trả tiền. Chỉ ghi “đã hoàn” khi giao dịch hoàn được xác nhận; phê duyệt hoàn chưa phải đã trả tiền.
6. Đối chiếu lại công nợ và giữ liên kết khoản hoàn với khoản thu gốc. Gửi lại cùng yêu cầu hoàn không tạo lần hoàn thứ hai.

Sau hủy, tổng phí còn hiệu lực là **500.000 đồng**, gồm bảo hiểm **300.000 đồng** và người bệnh **200.000 đồng**. Nếu chưa hoàn, người bệnh vẫn đã nộp 400.000 đồng và có **200.000 đồng phải hoàn**. Khi hoàn thành công 200.000 đồng, tiền thu ròng từ người bệnh còn **200.000 đồng**. Phần bảo hiểm 300.000 đồng không đổi vì O303 không phân bổ cho bên bảo hiểm.

Nếu dịch vụ bị hủy có phần bảo hiểm chịu, phải điều chỉnh đúng cả hai phần và xử lý hồ sơ đã gửi bên chi trả, không mặc định hoàn toàn bộ giá dịch vụ cho người bệnh. Không cộng phí hay bù trừ với V202 nếu chưa có quy trình và thẩm quyền cho phép.

### Điều chỉnh kết quả của O302

Giả định kết quả `R401` phiên bản 1 đã được công bố cho O302. Sau đó người có thẩm quyền phê duyệt một chỉnh sửa nội dung hành chính theo quy trình của cơ sở. Thao tác đúng là tạo phiên bản mới, không ghi đè lặng lẽ:

| Thuộc tính | Trước điều chỉnh | Sau điều chỉnh |
|---|---|---|
| Khóa kết quả | R401 | R401 |
| Phiên bản | 1 | 2 |
| Liên kết nguồn | O302 → V201 → P001 | Giữ nguyên O302 → V201 → P001 |
| Bản được hiển thị mặc định | Phiên bản 1 đang có hiệu lực | Phiên bản 2 đã được duyệt và công bố |
| Phiên bản 1 | Đang có hiệu lực | Đã được thay thế, còn tra cứu lịch sử theo quyền |
| Dấu vết | Người xác nhận, thời điểm | Thêm người sửa, lý do, nội dung trước/sau, người duyệt, thời điểm công bố lại |

Nếu phiên bản 2 mới ở dạng nháp, không tự hiển thị như kết quả chính thức. Nếu quy trình yêu cầu thu hồi phiên bản cũ ngay để kiểm tra, phải thể hiện rõ trạng thái thu hồi/chờ công bố thay vì giả vờ kết quả vẫn còn hiệu lực.

Cần xác định các nơi đã nhận phiên bản 1 và bước thông báo/cập nhật được phép theo chính sách, để nơi nhận không tiếp tục dùng bản cũ mà không biết đã có điều chỉnh. Ghi nhận việc gửi và kết quả đồng bộ; không coi đã tạo phiên bản 2 là mọi nơi đều đã được cập nhật.

Không sinh lịch hẹn, lượt khám hoặc chỉ định mới chỉ để hợp thức hóa việc sửa R401. Nếu phát hiện kết quả thực ra thuộc người khác, đó là sự cố gán nhầm cần quy trình xác minh và khắc phục riêng, không phải một lần điều chỉnh kết quả thông thường.

## 8. Quyền truy cập phải đi cùng quan hệ dữ liệu

“Mọi dữ liệu đều thuộc cùng người bệnh” không có nghĩa mọi nhân viên được xem toàn bộ. Quyền cần kết hợp vai trò, cơ sở, phân công và mục đích công việc; mọi ngoại lệ khẩn cấp nếu có phải theo chính sách riêng, có lý do và giám sát.

| Vai trò minh họa | Được làm trong phạm vi phân công | Không được mặc định làm |
|---|---|---|
| Đặt lịch | Tra định danh tối thiểu, tạo/đổi/hủy lịch theo quyền | Xem mọi kết quả, sửa chỉ định, duyệt gộp hồ sơ |
| Tiếp nhận | Xác minh hành chính, tiếp nhận và mở lượt hợp lệ | Sửa kết quả đã công bố hoặc tự chuyển lượt sang người khác |
| Quản lý hồ sơ | Rà nghi trùng, xử lý gộp có thẩm quyền và lưu vết | Mặc nhiên sửa nội dung chuyên môn hoặc xóa chứng từ |
| Nhân sự được phân công xử lý lượt | Xem thông tin phục vụ công việc, thao tác chỉ định trong quyền | Xem mọi hồ sơ không có nhu cầu công việc hoặc sửa mọi lượt lịch sử |
| Bộ phận dịch vụ | Xử lý chỉ định được giao, lập kết quả; công bố/điều chỉnh theo phân quyền | Gán kết quả sang lượt/người khác tùy ý, tự sửa phân bổ viện phí |
| Thu ngân, viện phí | Xem dữ kiện đủ để tính phí, thu, hoàn và đối soát | Sửa kết quả hoặc tự duyệt khoản hoàn ngoài hạn mức |
| Bộ phận bảo hiểm | Kiểm tra dữ kiện cần cho phần quyền lợi và hồ sơ chi trả được giao | Xem hoặc chia sẻ toàn bộ hồ sơ không liên quan đến việc đối soát |

Các quyền “đề nghị”, “duyệt” và “thực hiện” có thể cần tách biệt ở thao tác gộp hồ sơ hoặc hoàn tiền. Bài không mặc định một người được nắm cả ba quyền.

Sau gộp P099 vào P001, hệ thống phải đánh giá lại quyền trên hồ sơ chuẩn và từng lượt theo chính sách, không lấy hợp của toàn bộ quyền cũ một cách máy móc. Mã hồ sơ cũ không được trở thành đường vòng để vượt quyền. Danh sách gợi ý nghi trùng, thông báo đặt lịch và bản xuất viện phí chỉ chứa dữ liệu cần thiết cho tác vụ; việc gộp không tự cho phép gửi dữ liệu sang một người liên hệ khác.

Dấu vết cần có tối thiểu: đối tượng và mã liên quan, hành động, nội dung thay đổi phù hợp, chủ thể thao tác, người phê duyệt nếu có, thời điểm, lý do và kết quả xử lý. Quyền xem dấu vết cũng phải được kiểm soát; không đưa thông tin nhạy cảm vào nhật ký phổ thông chỉ để dễ gỡ lỗi.

## 9. Những câu hỏi cần chốt với các bộ phận vận hành

Để mô hình không chỉ đúng trên sơ đồ, cần có câu trả lời cụ thể cho các điểm sau:

- **Định danh:** phạm vi duy nhất của mã người bệnh là từng cơ sở hay cả mạng lưới? Ai có quyền xác nhận và gộp hồ sơ? Mã cũ tra cứu thế nào?
- **Lịch hẹn:** trạng thái nào chiếm công suất, hết hạn giữ chỗ khi nào, lịch nhóm hoặc nhiều dịch vụ có nằm trong phạm vi không?
- **Tiếp nhận:** một lịch sinh bao nhiêu lượt, ai xử lý đến muộn/đến trực tiếp, khi nào tiếp tục lượt cũ thay vì mở lượt mới?
- **Chuyển điểm phục vụ:** đổi phòng hay bộ phận trong cùng quy trình có còn cùng lượt không? Chuyển sang cơ sở khác có giữ định danh nhưng tạo lượt mới không?
- **Dịch vụ và kết quả:** căn cứ nào chặn hủy khi đã thực hiện? Ai được công bố, sửa và thu hồi kết quả? Bản nào được coi là hiện hành?
- **Viện phí:** đơn vị ghi phí là dịch vụ hay lượt, có khoản trả trước dùng chung không, khoản nào người bệnh/bảo hiểm/bên khác chịu, dự kiến khác quyết toán được thể hiện ra sao?
- **Sự cố tích hợp:** đã tạo lượt nhưng chưa trả phản hồi thì quầy tiếp nhận thử lại thế nào? Gộp định danh hoặc điều chỉnh kết quả chưa đến một phân hệ thì ai theo dõi?
- **Báo cáo:** đếm số hồ sơ hay số người đã phân giải, số lịch hay số lượt, khoản phải thu hay tiền thực thu? Lịch đổi giờ và lượt bị hủy được tính theo quy tắc nào?

Không cần thiết kế lại kiến thức BA nền tảng để trả lời các câu hỏi này. Đầu ra cần là các quyết định nghiệp vụ y tế đủ rõ để quầy tiếp nhận, bộ phận dịch vụ và viện phí không diễn giải trái nhau.

## 10. Sản phẩm mẫu: bộ quy tắc nghiệm thu xuyên suốt tại CS01

### Bối cảnh, đầu vào và diễn biến hoàn chỉnh

Dùng đúng dữ liệu ngày 12/05/2027 ở mục 4 và ba dịch vụ của V201 ở mục 7. Đầu vào gồm P001/P099 chưa được gộp, A101–A103 đã xác nhận, REQ104 đang yêu cầu, nguồn lực có công suất một và các vai trò ở mục 8. Các quyết định gộp, hủy và điều chỉnh dưới đây đều giả định đã được người có thẩm quyền chấp thuận.

Luồng xử lý mẫu bắt đầu bằng kiểm tra REQ104 và từ chối xác nhận do NV01 hết công suất. Sau xác minh, P099 được gộp về P001, A102 được điều phối hủy có lý do; A101 được tiếp nhận đúng một lần thành V201. A103 được xác định không đến sau kiểm tra nên không sinh lượt. Lần đến trực tiếp buổi chiều sinh V202 độc lập. Tại V201, O301/O302 đã thực hiện, O303 chưa thực hiện; thu người bệnh 400.000 đồng theo phân bổ ban đầu. O303 được duyệt hủy, ghi giảm phí và hoàn thành công 200.000 đồng. R401 của O302 được điều chỉnh hành chính từ phiên bản 1 sang phiên bản 2 qua duyệt và công bố lại.

**Đầu ra cuối cùng cần bàn giao:** P001 là hồ sơ chuẩn, P099 là mã cũ có thể tra cứu theo quyền; ba lịch A101–A103 vẫn tồn tại với trạng thái tương ứng đã tiếp nhận/đã hủy/không đến. Hai lượt V201/V202 không bị gộp. R401 phiên bản 2 hiện hành thuộc O302 → V201 → P001, phiên bản 1 còn lịch sử. Phí V201 còn 500.000 đồng, bảo hiểm chịu 300.000 đồng chưa thanh toán, người bệnh chịu và đã nộp ròng 200.000 đồng; khoản phải hoàn đã được tất toán bằng giao dịch hoàn thành công. Không tính thêm chi phí cho V202 khi chưa có dữ kiện.

### Sản phẩm đầu ra: ma trận quy tắc và tiêu chí chấp nhận

Ma trận này là bộ tiêu chí nghiệm thu nghiệp vụ cho tình huống, không phải hướng dẫn thực hiện dịch vụ y tế. Mỗi dòng phải kiểm tra được bằng trạng thái, liên kết hoặc giao dịch sau xử lý.

| Tình huống kiểm tra | Kết quả bắt buộc quan sát được |
|---|---|
| Hai yêu cầu khác mã cùng đặt NV01 ở khoảng vượt công suất | Không có hai lịch cùng được xác nhận vượt công suất; yêu cầu không thành công nhận thông báo và không giữ chỗ giả |
| Cùng mã yêu cầu đặt lịch được gửi lại | Trả đúng lịch đã tạo, không có lịch hay khoản giữ chỗ bổ sung |
| Hai yêu cầu tiếp nhận A101 chạy đồng thời | Một V201 hợp lệ; cả hai đường xử lý không tạo thêm lượt |
| Gộp đã duyệt P099 → P001 | Tra mã cũ ra đúng hồ sơ chuẩn; đủ lịch sử; phát hiện xung đột A102 với A101 và A103; các lượt không bị gộp theo ngày |
| Hủy O303 đã thu tiền nhưng chưa thực hiện | Giữ chỉ định hủy, điều chỉnh đúng 200.000 đồng; theo dõi hoàn riêng, không hủy V201 và không ảnh hưởng V202 |
| Gửi lại yêu cầu hoàn đã thành công | Không hoàn thêm lần nữa; tra được giao dịch hoàn gốc |
| Công bố R401 phiên bản 2 | Bản mới hiện hành có phê duyệt; bản cũ còn lịch sử và được đánh dấu đã thay thế; không đổi người/lượt nguồn |
| Vai trò đặt lịch mở đường dẫn kết quả trực tiếp | Bị từ chối nếu không có quyền, kể cả khi biết mã P001 hoặc P099 |
| A103 đã xác định không đến, V202 được tiếp nhận trực tiếp độc lập | Không sinh lượt cho A103; V202 thuộc P001, lịch gốc rỗng; không gán V202 vào lịch buổi sáng để đủ liên kết |
| Đối chiếu V201 sau hủy và hoàn thành công O303 | Phí 500.000 đồng = bảo hiểm chịu 300.000 đồng + người bệnh chịu 200.000 đồng; thu ròng người bệnh 200.000 đồng, phải hoàn còn 0; không ghi bảo hiểm đã trả |

### Phân tích lựa chọn thiết kế và nhánh ngoại lệ

1. **Giữ khóa và nguồn gốc riêng:** P099 chỉ trở thành mã cũ của P001, còn A102 và hai lượt giữ mã riêng. Nhờ đó báo cáo không làm giảm số cuộc hẹn bằng xóa dữ liệu và không nhầm một người với một lần đến.
2. **Kiểm tra tại điểm ghi nhận:** chặn vượt công suất khi xác nhận lịch và chống lặp khi tiếp nhận hoặc hoàn tiền. Hai yêu cầu khác mã tranh cùng chỗ là xung đột công suất; cùng yêu cầu thử lại là chống lặp, nên không dùng một thông báo lỗi chung cho cả hai.
3. **Tách nghĩa vụ khỏi dòng tiền:** hủy O303 giảm phần phải chịu của người bệnh nhưng không tự trả tiền. Theo dõi riêng trạng thái hoàn giúp kế toán phát hiện khoản còn phải hoàn thay vì báo cân bằng giả.
4. **Tách phiên bản và quyền công bố:** R401 không đổi chỉ định nguồn, bản nháp không thành bản hiện hành. Điều này tránh tạo lượt giả và tránh nhân viên đặt lịch nhìn thấy kết quả ngoài quyền chỉ vì hồ sơ đã gộp.

**Nhánh ngoại lệ:** nếu yêu cầu hoàn O303 phản hồi chậm, giữ trạng thái chờ kiểm tra, đối chiếu giao dịch gốc rồi thử lại cùng định danh yêu cầu; không đánh dấu đã hoàn hoặc tạo lệnh hoàn mới không liên kết. Nếu O303 thực ra đã được thực hiện, dừng luồng hủy “chưa thực hiện” và chuyển quy trình riêng có thẩm quyền, không tự áp dụng số tiền hoàn trong ví dụ. Nếu phiên bản 2 của R401 chưa được duyệt, không đạt tiêu chí công bố ở ma trận dù đã lưu được bản nháp.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Dùng `patient_id` làm mã lượt hoặc coi mỗi lịch là một lượt | Trộn định danh với kế hoạch; lịch hủy/không đến làm tăng số lượt và phí giả | Sai: A103 không đến vẫn tạo lượt. Đúng: chỉ cập nhật trạng thái A103; V201/V202 có khóa lượt riêng |
| Kiểm tra chỗ trống chỉ lúc mở màn hình | Hai quầy cùng thấy chỗ trống và cùng xác nhận làm vượt công suất | Kiểm tra có hiệu lực ngay khi xác nhận; chỉ nhận lịch trong công suất, yêu cầu còn lại nhận lý do hết chỗ |
| Dùng khóa chống lặp để thay kiểm tra lịch giao nhau | Hai yêu cầu khác mã vẫn có thể tranh NV01 hoặc trùng thời gian cùng người | Tách kiểm tra gửi lại với kiểm tra nguồn lực và hồ sơ chuẩn; REQ104 vẫn bị chặn dù có mã yêu cầu mới |
| Tự gộp hồ sơ vì cùng số điện thoại rồi xóa mã cũ | Người thân dùng chung số; có thể gán sai người và mất nguồn gốc tài liệu | Chỉ lập ứng viên nghi trùng, xác minh/phê duyệt riêng; khi gộp đúng giữ ánh xạ P099 → P001 và lịch sử liên quan |
| Gộp V201/V202 vì cùng người, cùng ngày | Phí, chỉ định và kết quả của hai lần tiếp nhận bị trộn | Giữ hai lượt theo quy tắc đã chốt; nhận kết quả cũ thì tra chỉ định nguồn, không tự tạo hay gộp lượt |
| Hủy O303 bằng xóa phí và coi đã hoàn tiền | Không còn đối chiếu được khoản đã thu; báo hết công nợ trong khi vẫn nợ tiền người trả | Ghi hủy, giảm phí có liên kết; theo dõi phải hoàn 200.000 đồng đến khi giao dịch hoàn xác nhận thành công |
| Ghi đè R401 hoặc mở rộng toàn bộ quyền sau gộp | Mất bản đã công bố và phát sinh truy cập ngoài nhu cầu công việc | Tạo phiên bản có lý do/duyệt, giữ bản cũ; kiểm tra quyền cả màn hình lẫn đường dẫn trực tiếp qua mã P001/P099 |

## Bài thực hành

Sáu bài dưới đây **độc lập**: mỗi bài bắt đầu lại từ dữ kiện được nêu, dùng chính sách CS01 ở mục 4, không kế thừa thao tác hay cộng dồn chi phí từ bài khác. Thứ tự đi từ nhận diện quan hệ đến xử lý đồng thời, điều chỉnh và kiểm chứng quyền.

1. **Phân loại xung đột lịch.** Đầu vào: ngày 12/05/2027, A101/P001/NV01 09:00–09:20, A103/P001/NV01 09:20–09:40, A102/P099/NV02 09:10–09:30 và REQ104/P002/NV01 09:10–09:30; cả hai nguồn lực có công suất một, khoảng nửa mở. Đầu ra: bảng quyết định cho REQ104, cặp A101/A103 và xung đột mới của A102 sau xác minh P099 = P001, kèm lý do từng dòng.
2. **Tiếp nhận đồng thời.** Đầu vào: A101 đã xác nhận, P001 đúng người, chưa có lượt; hai quầy đồng thời tiếp nhận rồi thử lại vì phản hồi chậm. Quy tắc CS01 là một lịch sinh tối đa một lượt, dự kiến mã V201. Đầu ra: số lượt hợp lệ, liên kết phải có, nội dung hai quầy cần thấy và dấu hiệu không được xuất hiện trên công nợ.
3. **Gộp và bảo toàn nguồn gốc.** Đầu vào: P099 đã được xác minh trùng P001; A102 còn hiệu lực dưới P099; V201/V202 là hai lượt độc lập cùng ngày dưới P001. Điều phối đã duyệt hủy A102 do trùng sau gộp. Đầu ra: mô tả trạng thái P099/A102, cách tra cứu mã cũ, quan hệ hai lượt sau gộp và các dấu vết bắt buộc.
4. **Tính điều chỉnh và hoàn tiền.** Đầu vào: V201 có tổng phí 700.000 đồng, bảo hiểm chịu 300.000 đồng chưa trả, người bệnh chịu và đã nộp 400.000 đồng. O303 giá 200.000 đồng do người bệnh chịu toàn bộ, chưa thực hiện và đã đủ điều kiện hủy. Không có giảm giá/bên khác. Đầu ra: bảng trước hủy, sau duyệt hủy nhưng chưa hoàn và sau hoàn thành công; ghi phí còn hiệu lực, phần từng bên chịu, tiền đã nộp, phải hoàn và thu ròng ở từng mốc.
5. **Thiết kế bản điều chỉnh kết quả.** Đầu vào: R401 phiên bản 1 đã công bố, thuộc O302 → V201 → P001; có yêu cầu sửa hành chính, phiên bản 2 ban đầu là nháp. Đầu ra: danh sách dữ liệu lưu vết và quy tắc hiển thị trước/sau duyệt công bố, gồm cách theo dõi nơi đã nhận phiên bản 1; không đổi người hay lượt nguồn.
6. **Kiểm chứng quyền sau gộp.** Đầu vào: P099 đã gộp về P001; nhân viên đặt lịch được tra định danh tối thiểu và lịch, không có quyền kết quả/công nợ/nhật ký gộp chi tiết. Đầu ra: ít nhất ba phép kiểm gồm tra P099, mở trực tiếp kết quả qua mã mới/cũ và mở công nợ; nêu kết quả cho phép/từ chối cùng dữ liệu được hiển thị.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. REQ104 không được xác nhận do nguồn lực NV01 đã bị chiếm trong các khoảng giao nhau. Sau xác minh, A102 trùng thời gian với cả A101 và A103 của cùng người, dù NV01 và NV02 khác nhau. A103 liền kề A101 nên không giao nhau theo `[bắt đầu, kết thúc)`; vẫn cần kiểm tra điều kiện bổ sung của cơ sở nếu có. Vì kiểm tra nguồn lực khác kiểm tra người bệnh, không được kết luận A102 hợp lệ chỉ do dùng NV02.
2. Chỉ có **một lượt hợp lệ, V201**, liên kết A101 và P001. Cả hai quầy khi nhận kết quả hoặc thử lại đều được dẫn về V201, không tạo lượt và công nợ mới. Nếu phản hồi gián đoạn, giao diện cần thông báo đang kiểm tra trạng thái thay vì khẳng định thất bại rồi khuyến khích mở lượt khác. Dùng cả tình huống hai yêu cầu tiếp nhận khác mã để kiểm chứng quy tắc một lịch/một lượt, không chỉ thử lại cùng mã.
3. P099 mang trạng thái đã gộp và trỏ P001, không dùng để đăng ký mới; tra mã cũ vẫn đến hồ sơ chuẩn theo quyền. A102 được giữ với trạng thái hủy và lý do sau khi người điều phối xử lý. Hai lượt vẫn độc lập vì gộp chỉ thay cách nhận diện cùng người, không sửa bản chất các lần đến. Lưu mã nguồn/đích, người yêu cầu/người duyệt, thời điểm, lý do và bản ghi liên quan; không xóa lịch để giấu xung đột.
4. Bảng đối chiếu dưới đây dùng đơn vị đồng; tiền đã nộp là tổng thu gốc, khác tiền thu ròng:

   | Mốc | Phí còn hiệu lực | Bảo hiểm chịu | Người bệnh chịu | Đã nộp gốc | Đã hoàn | Phải hoàn | Thu ròng người bệnh |
   |---|---:|---:|---:|---:|---:|---:|---:|
   | Trước hủy | 700.000 | 300.000 | 400.000 | 400.000 | 0 | 0 | 400.000 |
   | Đã ghi hủy/giảm phí, chưa hoàn | 500.000 | 300.000 | 200.000 | 400.000 | 0 | 200.000 | 400.000 |
   | Hoàn thành công | 500.000 | 300.000 | 200.000 | 400.000 | 200.000 | 0 | 200.000 |

   Phí mới 500.000 đồng = bảo hiểm 300.000 đồng + người bệnh 200.000 đồng. Trước hoàn, thu ròng vẫn 400.000 đồng nên còn nghĩa vụ hoàn 200.000 đồng; phê duyệt không phải giao dịch tiền. Không có tiền bảo hiểm thực thu nào được giả định trong đề.
5. Giữ liên kết R401 → O302 → V201 → P001, phiên bản cũ, nội dung trước/sau, lý do, người sửa, người duyệt, thời điểm và trạng thái công bố. Khi phiên bản 2 còn nháp, không cho nó thay bản chính thức; nếu phiên bản 1 bị thu hồi theo quy trình thì hiển thị trạng thái thu hồi/chờ công bố. Phiên bản 2 chỉ thay phiên bản hiện hành khi đạt điều kiện công bố. Lập danh sách nơi đã nhận bản cũ và trạng thái gửi/cập nhật, bởi lưu bản mới chưa bảo đảm nơi nhận đã đồng bộ.
6. Tra P099: cho phép tìm hồ sơ chuẩn P001 và định danh/lịch tối thiểu. Mở kết quả trực tiếp bằng mã mới hoặc cũ: từ chối, không lộ nội dung. Mở công nợ hoặc nhật ký gộp chi tiết: từ chối theo quyền đã cho. Gộp hồ sơ không tạo nhu cầu công việc mới cho vai trò đặt lịch; biết mã không phải có quyền xem.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số hồ sơ định danh đang lưu có thể lớn hơn số người bệnh thực tế đã xác minh?
2. Một lịch hẹn đã xác nhận nhưng người bệnh không đến chứng minh được điều gì và không chứng minh được điều gì?
3. Hai yêu cầu đặt lịch khác mã có thể dùng khóa chống lặp để tránh vượt công suất không? Vì sao?
4. Nhận kết quả sau ngày tiếp nhận có tự tạo lý do mở lượt mới không?
5. Vì sao “bảo hiểm chịu 300.000 đồng” chưa đủ để báo cáo cơ sở đã thu 300.000 đồng từ bảo hiểm?
6. Sau gộp hồ sơ, vì sao không lấy hợp tất cả quyền truy cập cũ rồi cho mọi nhân viên xem hồ sơ chuẩn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một người có thể bị đăng ký nhiều lần thành các mã khác nhau. Chỉ hồ sơ được xác minh trùng mới phân giải về cùng người; đếm dòng hồ sơ hoặc tự ghép người trùng tên đều làm sai số lượng.
2. Nó chứng minh đã có kế hoạch giữ nguồn lực theo trạng thái và chính sách, không chứng minh đã tiếp nhận, thực hiện dịch vụ hay phát sinh lượt hợp lệ. Không đến phải được kiểm tra và ghi trạng thái, không tạo lượt giả để đếm.
3. Không. Khóa chống lặp nhận ra cùng yêu cầu gửi lại, còn hai yêu cầu khác mã vẫn có thể chiếm cùng khoảng nguồn lực. Phải kiểm tra công suất tại thời điểm xác nhận cả hai yêu cầu.
4. Không. Kết quả vẫn thuộc chỉ định và lượt nguồn dù ngày trả khác ngày tiếp nhận. Chỉ mở lượt mới khi có nghiệp vụ tiếp nhận độc lập theo chính sách, không theo ngày hiển thị kết quả.
5. Phần bên chịu là nghĩa vụ/phân bổ; thực thu phải dựa vào giao dịch thanh toán đã xác nhận. Nếu mới dự kiến quyền lợi còn phải ghi trạng thái chờ xác nhận; không biến dự kiến hay khoản phải thu thành tiền đã nhận.
6. Quyền còn phụ thuộc vai trò, cơ sở, phân công và mục đích. Gộp làm thay đổi cách nhận diện, không phê duyệt thêm quyền; hợp quyền máy móc có thể làm lộ dữ liệu từ lượt hoặc phân hệ không thuộc công việc của nhân viên.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được khóa người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và giao dịch; không dùng số điện thoại làm khóa thay thế.
- [ ] Chốt chính sách một lịch cá nhân sinh tối đa một lượt trong phạm vi CS01; lượt trực tiếp cho phép lịch gốc rỗng.
- [ ] Kiểm thử khoảng nửa mở và công suất tại lúc xác nhận: A101/A103 liền kề, REQ104 bị từ chối.
- [ ] Kiểm thử cả gửi lại cùng yêu cầu lẫn hai yêu cầu khác mã; không giữ thêm chỗ hay tạo lượt lặp.
- [ ] Tra P099 sau gộp tìm đúng P001 theo quyền, còn nguồn gốc và bản ghi liên quan; V201/V202 không bị gộp.
- [ ] Xung đột A102 sau gộp có người xử lý, quyết định và lý do; không xóa lịch để làm sạch báo cáo.
- [ ] Hủy O303 kiểm tra chưa thực hiện và thẩm quyền; chỉ định, chứng từ gốc và điều chỉnh vẫn đối chiếu được.
- [ ] Đối chiếu phí 500.000 đồng với phần bảo hiểm/người bệnh 300.000/200.000 đồng; phân biệt phải thu với thực thu và duyệt hoàn với đã hoàn.
- [ ] Thử lại khoản hoàn đã thành công không tạo thêm lần hoàn; liên kết giao dịch gốc và chủ thể nhận hoàn không thay đổi do gộp.
- [ ] R401 phiên bản 2 chỉ hiện hành sau duyệt công bố, bản 1 còn lịch sử và chuỗi O302 → V201 → P001 không đổi; nơi nhận bản cũ có trạng thái cập nhật.
- [ ] Vai trò đặt lịch bị chặn xem kết quả/công nợ ngoài quyền qua cả mã mới, mã cũ và đường dẫn trực tiếp.
- [ ] Báo cáo tách số người, hồ sơ, lịch, lượt, phí, phân bổ và dòng tiền; mọi số tiền trong bài được ghi là giả lập, không diễn giải thành quyền lợi bảo hiểm thật.

## Kết luận: ba lớp phải liên kết nhưng không được đồng nhất

**Người bệnh** là trục định danh; **lịch hẹn** là trục kế hoạch; **lượt khám** là trục thực tế tiếp nhận. Một người có nhiều lịch, nhiều lượt và nhiều chỉ định là bình thường. Điều cần ngăn là liên kết sai người, tiêu thụ chỗ hoặc tạo lượt lặp, mất nguồn gốc khi gộp hồ sơ và trộn chi phí giữa các lần phục vụ.

Khi xem bất kỳ nghiệp vụ nào, hãy truy được chuỗi: **người bệnh nào → lịch nào nếu có → lượt nào → chỉ định nào → kết quả/chi phí nào**. Sau đó kiểm tra thêm ba câu: **ai được thao tác, thay đổi có lưu vết không, và khoản tiền từng bên chịu có được đối chiếu riêng không**. Đó là nền để bản đồ vận hành đi qua đặt lịch, tiếp nhận, dịch vụ, trả kết quả và viện phí mà không làm mất ranh giới giữa các đối tượng.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây là bản **HL7 FHIR R4 v4.0.1** cố định để tra thuật ngữ và quan hệ dữ liệu, không phải bản mới nhất hoặc quy định vận hành bắt buộc tại Việt Nam. Bộ quy tắc CS01, phân quyền, điều kiện hoàn và số tiền là thiết kế giả lập của bài; không suy ra quyền lợi bảo hiểm thực tế từ chuẩn trao đổi dữ liệu.

1. [HL7 FHIR R4 — Patient](https://hl7.org/fhir/R4/patient.html): tra phạm vi thông tin định danh/hành chính và mục Patient Links để phân biệt người bệnh với các bản ghi, kể cả quan hệ thay thế mã hồ sơ.
2. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html): tra lịch giữ nguồn lực, quy trình đặt lịch và quan hệ với Encounter; dùng để nhận biết giới hạn một lịch/một lượt là chính sách minh họa riêng.
3. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): tra ranh giới lần tương tác, trạng thái, liên kết lịch hẹn và khác biệt cách nhóm lượt giữa các tổ chức.
4. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): tra liên kết người bệnh, lượt, yêu cầu và các thành phần kết quả; đối chiếu khái niệm báo cáo với chỉ định, không dùng làm hướng dẫn chuyên môn.
5. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html): tra các phần Authorization/Access Control và Audit để xác định yêu cầu kiểm soát truy cập, nguồn gốc và lịch sử thao tác; chuẩn không tự cấp quyền cho vai trò tại cơ sở.
6. [HL7 FHIR R4 — Financial Module](https://hl7.org/fhir/R4/financial-module.html): tra phạm vi dữ liệu chi phí, kiểm tra quyền lợi, yêu cầu chi trả và thanh toán để không đồng nhất phần bên chịu với tiền đã nhận.
