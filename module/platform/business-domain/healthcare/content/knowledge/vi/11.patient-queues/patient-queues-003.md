# Thứ tự phục vụ theo quy tắc ưu tiên do cơ sở xác nhận

> **Trọng tâm bài học:** Đặc tả cách chọn lượt tiếp theo từ cấu hình hành chính đã được cơ sở xác nhận, đồng thời giải thích được vì sao lượt đó đứng trước các lượt còn chờ. **Nguyên tắc cốt lõi:** Bộ xếp hàng chỉ thực thi đầu vào có nguồn, có quyền và có phiên bản; việc nhận quyền gọi phải nhất quán với ảnh chụp dùng để chọn, không tự suy ra nhóm hoặc thay đổi quyết định bên ngoài.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và lượt xếp hàng trong một tình huống vận hành.
2. Đặc tả quy tắc chọn lượt từ một cấu hình hành chính giả lập đã xác nhận, chỉ rõ phạm vi, phiên bản và khóa thứ tự.
3. Tính danh sách có thể gọi sau sự kiện nhận gọi, tạm giữ hành chính, khôi phục, xác nhận lại nhóm và hủy bước phục vụ.
4. Thiết kế kiểm thử chống gọi trùng, kiểm soát quyền và bằng chứng truy vết để tái hiện một lần nhận lượt thành công.

## 1. Hiểu đúng bài toán

Trong chương **Hàng đợi**, bài này tập trung vào câu hỏi: **với một tập lượt đang chờ, hệ thống dựa vào cấu hình nào để giải thích và thực hiện việc gọi lượt tiếp theo?** Đây là bài toán vận hành trong cơ sở y tế, không phải bài toán quyết định chuyên môn.

> **Giới hạn học tập:** Toàn bộ mã nhóm, lượt, quầy, quy tắc và số tiền dưới đây là giả lập. `NHOM_A`, `NHOM_B` chỉ là nhãn ưu tiên hành chính không mang ý nghĩa chuyên môn. Bài không xây dựng tiêu chí xác định nhóm, không dùng triệu chứng, thang điểm, phân loại lâm sàng, điều kiện hay thời lượng phục vụ thực. Quyết định thuộc thẩm quyền bên ngoài được coi là **đầu vào mờ**: hệ thống kiểm tra nguồn và phiên bản, không diễn giải nội dung hoặc tự thay thế quyết định đó. Không áp dụng cấu hình minh họa vào cơ sở thật.

Một dãy số trên màn hình chưa đủ mô tả thứ tự phục vụ. Cần phân biệt:

- **Mã hiển thị** để người chờ nhận ra lượt của mình.
- **Thứ tự gia nhập** được hệ thống ghi nhận cho một bước phục vụ.
- **Nhóm hành chính đã được xác nhận** mà bộ máy xếp hàng được phép sử dụng.
- **Trạng thái lượt** và phạm vi hàng đợi mà quầy đang được phân công phục vụ.
- **Lượt đã được nhận để gọi** với lượt còn là ứng viên chờ gọi.

Kết quả mong muốn không chỉ là “chọn đúng một mã”, mà còn là: chọn theo cùng một phiên bản quy tắc, không gọi trùng, giải thích được lựa chọn và truy nguyên được mọi thay đổi.

## 2. Đối tượng nào thực sự được xếp hàng?

Không xếp hàng bằng một bản ghi người bệnh dùng chung cho mọi công việc. Đơn vị xếp hàng trong bài là **một lượt thực hiện một bước phục vụ đã được hệ thống nghiệp vụ xác nhận**.

| Đối tượng | Ý nghĩa trong bài | Không được suy diễn thành |
|---|---|---|
| Hồ sơ người bệnh | Định danh và liên kết hồ sơ, ví dụ `HS-SIM-011` | Một hàng đợi duy nhất cho tất cả hoạt động của người đó |
| Lịch hẹn | Kế hoạch đã ghi nhận, ví dụ `LH-SIM-011` | Bằng chứng người đó đã vào hàng đợi hoặc đã được gọi |
| Lượt khám | Ngữ cảnh lần tiếp nhận/hoạt động của cơ sở, ví dụ `LK-SIM-011` | Toàn bộ các bước đều đã hoàn thành |
| Chỉ định dịch vụ | Yêu cầu dịch vụ có mã và trạng thái riêng | Kết quả đã có hoặc quyền chen lên trước |
| Kết quả | Bản ghi đầu ra có phiên bản, liên kết yêu cầu tương ứng | Một lượt chờ mới được tự động tạo chỉ vì sửa kết quả |
| Bước phục vụ | Đơn vị công việc do luồng nghiệp vụ chuyển sang hàng đợi | Quyết định chuyên môn do bộ xếp hàng tự tạo |
| Lượt xếp hàng | Bản ghi cho bước đó trong một phạm vi hàng đợi | Chính hồ sơ người bệnh, lịch hẹn hoặc hóa đơn |

Một lịch hẹn bị gửi lại do thao tác lặp không tạo thêm lượt cho cùng bước phục vụ. Ngược lại, cùng một người có hai bước phục vụ khác nhau không phải mặc nhiên là dữ liệu trùng. Phải đối chiếu mã bước và liên kết nguồn, không khử trùng chỉ dựa vào tên hoặc mã người bệnh.

Các chuẩn trao đổi cũng tách yêu cầu, sự kiện và định nghĩa quy trình; không nên ép chúng thành một bản ghi “đang chờ” duy nhất. Đây là gợi ý mô hình hóa, không phải quy tắc ưu tiên của chuẩn. [HL7 FHIR R4: Workflow](https://hl7.org/fhir/R4/workflow.html).

## 3. “Cơ sở xác nhận” phải có dấu vết gì?

### 3.1. Cấu hình là một đối tượng nghiệp vụ có phiên bản

Một cấu hình tối thiểu nên mô tả các nội dung dưới đây. Giá trị cụ thể phải được đầu mối có thẩm quyền của cơ sở xác nhận trước khi sử dụng.

| Nội dung cần chốt | Minh họa thuần giả lập |
|---|---|
| Phạm vi áp dụng | `HD-SIM-P`, một hàng đợi hành chính mô phỏng |
| Phiên bản quy tắc | `QT-HC-SIM-V1` |
| Trật tự nhóm | `NHOM_A` đứng trước `NHOM_B` |
| Trong cùng nhóm | Thứ tự gia nhập nhỏ hơn đứng trước |
| Nhận lại lượt tạm giữ | Giữ thứ tự gia nhập ban đầu trong cùng phạm vi |
| Đầu vào nhóm | Bản xác nhận từ nguồn được phân quyền, kèm mã tham chiếu và phiên bản |
| Nhóm thiếu/không nhận diện | Chưa đưa vào tập có thể gọi; chuyển đầu mối hành chính xác minh |
| Lượt đã nhận để gọi | Không tự đưa lại vào danh sách chờ khi danh sách đổi thứ tự |
| Bằng chứng phê duyệt | Mã phê duyệt giả lập `PD-SIM-V1`, người/role duyệt và phạm vi |
| Kích hoạt phiên bản mới | Sự kiện kích hoạt được duyệt; không đọc cấu hình “mới nhất” tùy từng dòng |

`NHOM_A` đứng trước `NHOM_B` là một **quan hệ thứ tự** trong bộ dữ liệu bài học, không phải điểm số đánh giá con người. Các số gia nhập ở phần sau chỉ biểu diễn thứ tự ghi nhận sự kiện, không phải điểm ưu tiên.

Không coi một trao đổi miệng như “trường hợp này cho lên trước” là cấu hình đã xác nhận. Cần phân biệt yêu cầu sửa, bản nháp, bản được duyệt và bản đã kích hoạt. Người có quyền vận hành quầy không mặc nhiên có quyền thay chính sách.

### 3.2. Quyết định có thẩm quyền là đầu vào mờ

Hợp đồng đầu vào có thể chỉ chứa:

```json
{
  "service_step_id": "BUOC-SIM-013",
  "administrative_group": "NHOM_A",
  "decision_ref": "XN-SIM-013-R2",
  "decision_revision": 2,
  "authorized_source": "NGUON-SIM-X",
  "queue_scope_id": "HD-SIM-P"
}
```

Các trường trên là mô hình nội bộ minh họa, không phải tài nguyên FHIR hoàn chỉnh. Bộ xếp hàng chỉ kiểm tra nguồn có được phép cấp xác nhận cho phạm vi này không, mã nhóm có nằm trong cấu hình không và phiên bản có hợp lệ không. Nó **không** đọc mô tả sức khỏe để kiểm chứng hay tạo lại quyết định nhóm.

Nếu xác nhận thiếu hoặc mâu thuẫn, kết quả là **cần xác minh đầu vào**, không phải “tự đoán nhóm thấp nhất”. Việc xác minh thuộc đầu mối được cơ sở phân công. Một bản ghi chưa hợp lệ vẫn phải xuất hiện trong danh sách xử lý ngoại lệ của người có quyền, tránh bị âm thầm bỏ quên.

## 4. Dữ liệu đủ để tái hiện một lần chọn lượt

| Trường | Công dụng |
|---|---|
| `queue_entry_id` | Mã lượt xếp hàng ổn định, không tái sử dụng cho lượt khác |
| `service_step_id` | Liên kết đúng bước phục vụ nguồn |
| `patient_record_ref`, `encounter_ref` | Liên kết nội bộ, không đưa nguyên vẹn ra bảng công khai |
| `appointment_ref`, `service_request_ref` | Có hoặc không theo loại bước, không dùng thay khóa lượt |
| `queue_scope_id` | Ranh giới tập ứng viên được so sánh với nhau |
| `join_sequence` | Thứ tự gia nhập do hệ thống cấp trong phạm vi, bất biến |
| `administrative_group` | Nhóm lấy từ bản xác nhận hợp lệ |
| `decision_ref`, `decision_revision` | Truy nguyên phiên bản xác nhận đã áp dụng |
| `state`, `row_version` | Trạng thái hiện tại và phiên bản để kiểm soát sửa đồng thời |
| `policy_version` | Phiên bản cấu hình mà bộ chọn lượt đang áp dụng |
| `queue_revision` | Phiên bản toàn phạm vi, thay đổi khi tập ứng viên hoặc thứ tự có thể thay đổi |
| `claim_ref`, `counter_ref` | Dấu vết một quầy đã nhận quyền gọi lượt |
| `display_token` | Mã công khai tách khỏi định danh hồ sơ |

Các bất biến cần ghi rõ trong yêu cầu:

- Mỗi bước phục vụ chỉ có tối đa một lượt chưa kết thúc trong cùng phạm vi. Tạo lại do gửi lặp trả về lượt cũ, không cấp thứ tự mới.
- `join_sequence` không bị sửa khi đổi nhãn hiển thị, xác nhận lại nhóm hoặc gộp liên kết hồ sơ.
- Mỗi phạm vi có đúng một phiên bản chính sách đang hoạt động tại một ảnh chụp chọn lượt.
- Mã nhóm phải được cấu hình nhận diện và có xác nhận hợp lệ trước khi trở thành ứng viên.
- Chỉ trạng thái `WAITING` mới thuộc tập có thể nhận để gọi trong mô hình này.
- Tối đa một quyền nhận gọi còn hiệu lực trên cùng lượt; không để hai quầy cùng thắng.
- Mã hồ sơ, bên trả tiền, số tiền hoặc kiểu bảo hiểm không nằm trong khóa sắp thứ tự của bài.

Một phạm vi có thể có nhiều quầy cùng phục vụ nếu việc phân công đã được xác nhận. Khi đó, “lượt tiếp theo” phải được hiểu tại **một lần nhận lượt thành công**, không phải tại thời điểm mỗi màn hình tự tải danh sách.

## 5. Quy tắc chọn lượt và chuyển trạng thái

### 5.1. Hai bước riêng biệt: xếp thứ tự và nhận quyền gọi

Bộ xếp thứ tự làm việc trên một ảnh chụp nhất quán:

1. Xác định phạm vi mà quầy được phép phục vụ.
2. Lấy đúng phiên bản cấu hình đã kích hoạt của phạm vi đó.
3. Chọn các lượt `WAITING`, có đầu vào nhóm hợp lệ, không bị giữ bởi một lần nhận gọi khác.
4. Đặt nhóm theo quan hệ đã được duyệt; trong cùng nhóm, đặt `join_sequence` tăng dần.
5. Chọn ứng viên đầu, rồi kiểm tra lại và nhận quyền gọi một cách nguyên tử.
6. Chỉ phát thông báo gọi sau khi việc nhận lượt đã được ghi nhận thành công.

Mã giả dưới đây chỉ diễn tả yêu cầu nghiệp vụ cho mô phỏng, không phải phần mềm sẵn sàng triển khai:

```text
nhan_luot_tiep_theo(quay, pham_vi, request_id):
  kiem tra quyen cua quay trong pham_vi
  neu khoa_yeu_cau da duoc xu ly trong dung pham_vi va loai_lenh:
    neu noi_dung khac yeu_cau da luu: bao xung_dot, khong thay doi du lieu
    neu noi_dung giong: tra ket qua duoc phep xem, khong nhan them luot

  trong mot giao dich nhat quan:
    kiem tra quyen cua quay trong pham_vi
    kiem tra lai khoa_yeu_cau de chan hai ban gui dong_thoi:
      neu da co ket_qua: ap dung cung quy_tac tra_lai hoac bao xung_dot o tren
    doc policy_version va queue_revision hien hanh
    lay cac ung_vien WAITING co xac_nhan_nhom hop_le
    sap theo quan_he_nhom_cua_policy, roi join_sequence tang dan
    neu khong co ung_vien:
      luu ket qua KHONG_CO_UNG_VIEN cho request_id
    neu co:
      chon ung_vien dau
      kiem tra lai state, row_version, decision_revision,
        policy_version va queue_revision
      neu bat ky gia tri nao da doi:
        khong phat lenh goi; doc lai anh chup va thu lai
      neu van hop_le:
        ghi claim_ref, chuyen WAITING -> CALLED
        ghi su_kien va ket_qua cua request_id cung giao dich

  phat thong_bao_tu_su_kien_da_ghi, khu_lap_bang_event_id
```

`queue_revision` phải thay đổi với mọi sự kiện có thể làm đổi tập ứng viên hoặc thứ tự của phạm vi. Chỉ khóa một bản ghi mà bỏ qua lượt khác vừa được thêm/đổi nhóm có thể chọn theo danh sách cũ. Cách triển khai kỹ thuật có thể khác, nhưng phải bảo đảm kết quả tương đương một chuỗi lần nhận lượt tuần tự.

Trong mã giả, `khoa_yeu_cau` gồm phạm vi, loại lệnh và `request_id` theo hợp đồng đã chốt; bên gửi không được tái sử dụng khóa đó cho nội dung khác. Kiểm tra và ghi kết quả của cùng khóa phải bảo đảm chỉ một lần có hiệu lực, kể cả khi hai bản gửi đến đồng thời. Việc trả kết quả cũ vẫn phải kiểm tra quyền hiện tại, không để mã yêu cầu trở thành cách đọc dữ liệu ngoài phạm vi. Kiểm tra lại quyền và các phiên bản trong giao dịch bảo vệ trường hợp dữ liệu thay đổi sau bước kiểm tra ban đầu.

Thông báo gửi lại dùng cùng `event_id` và `claim_ref`; không cấp thêm lượt mới. Nếu không chắc giao dịch trước đã thành công chưa, tra kết quả bằng `request_id` trước, không dùng một yêu cầu mới để “thử lại”.

### 5.2. Trạng thái không phải vị trí trong danh sách

```mermaid
stateDiagram-v2
    [*] --> WAITING: Bước phục vụ và nhóm đã được xác nhận
    WAITING --> HELD: Tạm giữ hành chính có quyền và lý do
    HELD --> WAITING: Khôi phục có xác nhận
    WAITING --> CALLED: Nhận quyền gọi thành công
    CALLED --> IN_PROGRESS: Ghi nhận nhận việc
    IN_PROGRESS --> DONE: Xác nhận hoàn tất bước
    WAITING --> CANCELLED: Hủy bước đã được chấp nhận
    HELD --> CANCELLED: Hủy bước đã được chấp nhận
    DONE --> [*]
    CANCELLED --> [*]
```

Đây là các trạng thái nội bộ của bài, không phải danh sách trạng thái chuẩn dùng chung cho mọi hệ thống. `HELD` ở đây là tạm giữ **hành chính**, không phải phân loại chuyên môn. Bài không định nghĩa thời hạn giữ hay tự động suy ra việc giữ từ dữ liệu sức khỏe.

Các tình huống hủy hoặc quay lại sau `CALLED`/`IN_PROGRESS` nằm ngoài các chuyển trạng thái tự động minh họa. Hệ thống phải bàn giao cho luồng có thẩm quyền và lưu dấu vết, không tự xóa quyền nhận gọi hoặc tự tạo một lượt chờ thay thế.

Tách yêu cầu phục vụ khỏi việc nhận và theo dõi thực hiện giúp tránh đồng nhất “đã gọi” với “đã có kết quả”. FHIR R4 có mô hình `Task` tham chiếu yêu cầu và ghi nhận diễn tiến; mô hình này không quy định thứ tự nhóm hành chính trong bài. [HL7 FHIR R4: Workflow Management Communication Patterns](https://hl7.org/fhir/R4/workflow-management.html).

## 6. Sản phẩm mẫu: một hàng đợi giả lập từ đầu vào đến nghiệm thu

### 6.1. Dữ liệu ban đầu

Phạm vi `HD-SIM-P` dùng `QT-HC-SIM-V1`, với `NHOM_A` trước `NHOM_B`, cùng nhóm theo thứ tự gia nhập. Mỗi dòng gắn một bước nguồn riêng, cùng phạm vi. Tất cả bản xác nhận nhóm đều hợp lệ; quầy `QUAY-SIM-X` được phân công nhận lượt trong phạm vi này. Lượt `H014` đang tạm giữ hành chính theo một sự kiện đã được chấp nhận.

| Lượt | Bước nguồn | Mã hiển thị | Thứ tự gia nhập | Nhóm | Trạng thái |
|---|---|---|---:|---|---|
| `H011` | `BUOC-SIM-011` | `P011` | 201 | `NHOM_B` | `WAITING` |
| `H012` | `BUOC-SIM-012` | `P012` | 202 | `NHOM_A` | `WAITING` |
| `H013` | `BUOC-SIM-013` | `P013` | 203 | `NHOM_B` | `WAITING` |
| `H014` | `BUOC-SIM-014` | `P014` | 204 | `NHOM_A` | `HELD` |
| `H015` | `BUOC-SIM-015` | `P015` | 205 | `NHOM_A` | `WAITING` |
| `H016` | `BUOC-SIM-016` | `P016` | 206 | `NHOM_B` | `WAITING` |

Các thứ tự `201` đến `206` chỉ là số thứ tự gia nhập giả lập. Không suy ra ngày giờ hoặc thời lượng từ chúng.

Danh sách có thể gọi ban đầu:

```text
H012 -> H015 -> H011 -> H013 -> H016
```

Giải thích: nhóm A đứng trước nhóm B; H012 đứng trước H015 vì cùng nhóm và gia nhập trước. H014 không phải “mất lượt”, mà đang ngoài tập có thể gọi vì trạng thái tạm giữ. H011 không đứng đầu toàn hàng chỉ vì có số gia nhập nhỏ nhất.

### 6.2. Chuỗi sự kiện và kết quả kỳ vọng

Các mốc `E1` đến `E5` dưới đây là thứ tự sự kiện giả lập, không phải thời gian thực. Không có sự kiện khác chen giữa các mốc trong bài toán.

| Mốc | Sự kiện đã được chấp nhận | Danh sách `WAITING` có thể gọi sau sự kiện |
|---|---|---|
| `E1` | Ghi nhận ảnh chụp ban đầu | `H012 → H015 → H011 → H013 → H016` |
| `E2` | Quầy X nhận gọi H012, tạo `CLAIM-SIM-012`; H012 thành `CALLED` | `H015 → H011 → H013 → H016` |
| `E3` | Đầu mối có quyền khôi phục H014; giữ thứ tự 204 | `H014 → H015 → H011 → H013 → H016` |
| `E4` | Nhận bản xác nhận `XN-SIM-013-R2`: nhóm của H013 thành A, giữ thứ tự 203 | `H013 → H014 → H015 → H011 → H016` |
| `E5` | Luồng nguồn xác nhận hủy bước `BUOC-SIM-016`; H016 thành `CANCELLED` | `H013 → H014 → H015 → H011` |

Tại `E4`, bộ xếp hàng chỉ áp dụng đầu vào mờ đã xác nhận. Không tạo câu chuyện về lý do chuyên môn của H013. H012 đã được nhận gọi nên không bị kéo về hàng chờ dù thứ tự của các lượt khác thay đổi.

Nếu một quầy thứ hai đọc danh sách trước `E2`, nó có thể vẫn thấy H012 đứng đầu. Khi xin nhận lượt, hệ thống phải phát hiện ảnh chụp cũ. Hai kết quả hợp lệ là: yêu cầu cũ bị từ chối để tải lại, hoặc được xử lý lại trên ảnh chụp mới và nhận ứng viên đầu hiện tại. Hai quầy không được cùng nhận H012.

### 6.3. Giải thích có thể kiểm chứng

Màn hình nội bộ của người có quyền có thể cho biết:

```text
Ảnh chụp: SNAP-SIM-E4
Phạm vi: HD-SIM-P
Chính sách: QT-HC-SIM-V1
Ứng viên đầu: H013
Căn cứ: NHOM_A trước NHOM_B; trong NHOM_A, thứ tự 203 đứng trước 204 và 205
Nguồn nhóm của H013: XN-SIM-013-R2
Ngoại lệ không tham gia: H012 đã CALLED
```

Bảng công khai chỉ cần mã hiển thị và chỉ dẫn đến quầy phù hợp; không hiển thị mã hồ sơ, nhóm nội bộ, số tiền, bên thanh toán hoặc mã tham chiếu quyết định. Minh bạch quy trình không đồng nghĩa với công khai dữ liệu từng người.

### 6.4. Phân tích các quyết định thiết kế

Sản phẩm mẫu là bộ cấu hình V1 ở mục 3, dữ liệu sáu lượt ở mục 6.1, bảng kết quả E1–E5 và bản giải thích `SNAP-SIM-E4`. Khi bàn giao, bộ này đi kèm các tiêu chí `AT-01`–`AT-14` ở mục 10 để kiểm tra cả đường đi thành công và ngoại lệ, thay vì chỉ bàn giao một màn hình đã sắp thứ tự.

| Điểm thiết kế | Lý do lựa chọn | Bằng chứng cần thấy trong ca mẫu |
|---|---|---|
| Tách lọc ứng viên khỏi so sánh thứ tự | Nhóm đúng không đủ nếu lượt đang tạm giữ hoặc đã được nhận gọi | E1 không có H014; E4 không kéo H012 về hàng chờ |
| Giữ `join_sequence` và phiên bản xác nhận riêng | Một xác nhận nhóm mới thay đổi đầu vào được phép dùng, không viết lại lịch sử gia nhập | H013 giữ 203 sau `XN-SIM-013-R2`; H014 khôi phục vẫn giữ 204 |
| Gắn nhận gọi với ảnh chụp và quyền duy nhất | Danh sách trên màn hình có thể cũ; chỉ kết quả nhận quyền thành công mới cho phép phát thông báo | `CLAIM-SIM-012` chỉ thuộc một quầy; yêu cầu gửi lặp trả cùng kết quả |
| Tách trạng thái hàng đợi khỏi tiền và dữ liệu kết quả | Hủy một bước, hoàn tiền và sửa kết quả có thẩm quyền, phiên bản, bằng chứng khác nhau | E5 loại H016 khỏi hàng; sổ hoàn vẫn chờ xác nhận nếu chưa có giao dịch |

### 6.5. Nhánh ngoại lệ và điều kiện hoàn tất mẫu

Nhánh độc lập từ ảnh chụp sau E3: giả sử bản tin muốn đổi nhóm H013 mang nhãn không có trong V1, thay vì bản hợp lệ `XN-SIM-013-R2`. Với chính sách ngoại lệ ở mục 7.2, hệ thống không tự quy nhãn đó thành A hoặc B: lưu bản tin bị từ chối, tạm giữ hành chính H013 còn chờ và chuyển đầu mối xác minh. Khi đó danh sách có thể gọi là `H014 → H015 → H011 → H016`; bản xác nhận hợp lệ trước đó của H013 vẫn được giữ trong lịch sử. Nhánh này không thay thế E4–E5 của ca chính.

Một bằng chứng nghiệm thu theo cấu trúc Given–When–Then cho đường chính: **Given** ảnh chụp sau E3, V1 đang hoạt động và nguồn có quyền xác nhận nhóm H013; **When** nhận đúng bản `XN-SIM-013-R2` có nhóm A và phiên bản 2; **Then** thứ tự sau E4 phải là `H013 → H014 → H015 → H011 → H016`, H012 vẫn `CALLED`, H013 giữ số 203, và có sự kiện liên kết bản xác nhận cùng ảnh chụp mới. Với nhánh lỗi ở trên, điều kiện đạt là không nhận gọi H013 khi đầu vào chưa được xác minh và không làm mất hồ sơ ngoại lệ.

## 7. Quản trị thay đổi và ngoại lệ

### 7.1. Thay đổi cấu hình không phải sửa trực tiếp hàng đợi

Khi cơ sở duyệt `QT-HC-SIM-V2`, cần xác định rõ phạm vi áp dụng và cách chuyển các lượt còn chờ. Không cho phép một dòng được so sánh theo V1 với dòng khác theo V2 mà không có quy tắc chuyển đổi được duyệt.

Trong mô hình này, việc kích hoạt phiên bản mới cho một phạm vi phải:

1. Có bản phê duyệt và ảnh chụp danh sách trước thay đổi.
2. Kiểm tra tính đầy đủ của mã nhóm và đầu vào cần dùng cho toàn tập còn chờ.
3. Chuyển phiên bản áp dụng nhất quán cho phạm vi, đồng thời tăng `queue_revision`.
4. Lưu ảnh chụp sau thay đổi và tập lượt bị ảnh hưởng.
5. Giữ nguyên các quyền nhận gọi đã thành công; không hồi tố danh sách để giả như lựa chọn trước đây dùng phiên bản mới.

Nếu chưa có kế hoạch chuyển đổi được duyệt hoặc nhóm không ánh xạ được, chưa kích hoạt V2. Không tự đổi thứ tự các lượt để “cho chạy được”. Bài không cung cấp một cấu hình ưu tiên V2 để dùng thay cho cơ sở.

### 7.2. Các nhánh cần xử lý tường minh

| Tình huống | Hành vi mong đợi trong mô hình giả lập |
|---|---|
| Thiếu xác nhận nhóm khi tạo lượt | Ghi nhận hồ sơ ngoại lệ liên kết bước nguồn; chưa tạo ứng viên có thể gọi; không im lặng loại bỏ yêu cầu |
| Bản sửa nhóm mới thiếu dữ liệu hoặc không xác minh được | Không âm thầm dùng bản đó; tạm giữ hành chính lượt còn chờ và chuyển đầu mối xác minh theo cấu hình đã duyệt |
| Nhận lại xác nhận cũ sau bản mới | Không ghi đè bản mới; lưu kết quả từ chối và mã tương quan |
| Gửi lại sự kiện có cùng mã và cùng nội dung | Không thực hiện lại thay đổi; trả kết quả đã xử lý |
| Cùng mã sự kiện nhưng nội dung khác | Báo xung đột, không coi là một lần gửi lặp hợp lệ |
| Yêu cầu đổi nhóm trực tiếp từ quầy | Từ chối nếu không có đầu vào đúng nguồn, đúng quyền; không cho kéo thả để vượt quy tắc |
| H014 trở lại sau tạm giữ trong cùng phạm vi | Giữ thứ tự 204 theo chính sách minh họa, không phát lượt mới |
| Chuyển sang phạm vi khác | Cần sự kiện bàn giao; không bê số gia nhập cũ sang so với số của phạm vi mới |
| Hai bản ghi có cùng `join_sequence` trong một phạm vi | Báo lỗi bất biến; không tự chọn theo tên hoặc tiền; cần sửa dữ liệu có thẩm quyền và dấu vết |
| Danh sách chờ rỗng nhưng có lượt tạm giữ | Trả “không có ứng viên có thể gọi”, không tuyên bố toàn bộ công việc đã xong |

Nếu lượt đã được nhận gọi thì xử lý xung đột xác nhận qua luồng có thẩm quyền, không tự đổi trạng thái như đối với lượt còn chờ. Đây là điểm phải chốt trước nghiệm thu để tránh phần mềm suy diễn một hành động ảnh hưởng hoạt động đang diễn ra.

### 7.3. Tính công bằng cần được mô tả, không được hứa chung chung

Quy tắc “A trước B” không tự bảo đảm mọi lượt B sẽ được gọi nếu các lượt A liên tục được thêm vào. Báo cáo có thể ghi số lượt đang chờ theo nhóm, số lần một lượt bị lượt mới xếp trước và số ngoại lệ chưa giải quyết. Các số đếm phục vụ giám sát hành chính, không phải thang đánh giá chuyên môn.

Không tự thêm ngưỡng, thời hạn hoặc cơ chế tự nâng nhóm. Nếu cơ sở chưa xác nhận cách xử lý hiện tượng bị xếp sau lặp lại, đó là một nội dung chính sách còn thiếu cần trình đầu mối có quyền. Báo cáo không được biến thành một quyết định tự đổi thứ tự ngoài cấu hình.

## 8. Quyền truy cập và nhật ký

### 8.1. Tách vai trò cấu hình, xác nhận và vận hành

| Vai trò giả lập | Được phép | Không mặc nhiên được phép |
|---|---|---|
| Tiếp nhận hành chính | Tạo yêu cầu vào hàng từ bước nguồn đã được xác nhận, xem dữ liệu tối thiểu trong phạm vi | Tự cấp nhóm A, sửa thứ tự gia nhập |
| Đầu mối xác nhận được ủy quyền | Gửi xác nhận nhóm/phục hồi theo phạm vi được giao | Sửa lịch sử nhận gọi hoặc phê duyệt mọi chính sách |
| Quầy phục vụ | Nhận lượt tiếp theo, xác nhận nhận việc và hoàn tất bước được phân công | Chọn tùy ý lượt khác hoặc đọc mọi hồ sơ trong cơ sở |
| Người soạn cấu hình | Soạn phiên bản quy tắc và mô phỏng tác động | Tự coi bản nháp là chính sách đang chạy |
| Người duyệt/kích hoạt | Duyệt hoặc kích hoạt trong thẩm quyền đã phân tách | Xóa bằng chứng cấu hình cũ |
| Nhân sự viện phí | Xử lý phần thu, hoàn và công nợ theo hồ sơ nghiệp vụ riêng | Đổi nhóm hoặc thứ tự để thúc đẩy thu tiền |
| Kiểm tra nội bộ được cấp quyền | Truy nguyên ảnh chụp, thay đổi và người thao tác | Sửa sự kiện cũ để làm khớp kết quả mong muốn |
| Người xem bảng công khai | Xem mã hiển thị và quầy được thông báo | Xem liên kết hồ sơ, nhóm hoặc số tiền từng người |

Phải kiểm tra quyền tại nơi nhận lệnh, không chỉ ẩn nút trên giao diện. Một tài khoản có nhiều vai trò vẫn phải được kiểm soát theo phạm vi và chính sách phân tách nhiệm vụ của cơ sở.

### 8.2. Một dấu vết đủ dùng

Mỗi lần tạo/tạm giữ/khôi phục/đổi nhóm/nhận gọi/hủy/kích hoạt cấu hình cần lưu:

- Mã sự kiện, mã yêu cầu khử lặp và mã tương quan nguồn.
- Phạm vi, lượt, bước nguồn và phiên bản bản ghi liên quan.
- Người hoặc dịch vụ thao tác, vai trò, phạm vi được cấp quyền và kết quả kiểm tra quyền.
- Giá trị trước/sau ở mức cần thiết, phiên bản xác nhận và phiên bản chính sách.
- Mã phê duyệt, mã lý do hành chính hoặc tham chiếu nguồn, không chép nội dung nhạy cảm không cần thiết.
- Kết quả thành công/thất bại; đối với nhận gọi có `claim_ref`, ảnh chụp dùng để chọn và quầy nhận.
- Thời điểm ghi sự kiện và tiếp nhận theo cơ chế đồng hồ của hệ thống khi triển khai; trong bài tập chỉ dùng thứ tự E1–E5, không giả định thời lượng.

Nhật ký cũ không bị sửa để che một lần gọi nhầm. Phải tạo sự kiện điều chỉnh liên kết sự kiện gốc và giữ được cả kết quả cũ lẫn phần khắc phục. Quyền xem nhật ký chi tiết phải tách khỏi quyền xem bảng chờ công khai.

FHIR R4 `AuditEvent` mô tả bản ghi phục vụ nhật ký an ninh, bao gồm các sự kiện liên quan truy cập, thay đổi cấu hình và chính sách. Có thể tham khảo để thiết kế thông tin truy vết; không đồng nhất nhật ký an ninh với toàn bộ sổ sự kiện nghiệp vụ của hàng đợi. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 9. Liên kết với lỗi vận hành và viện phí mà không làm lệch thứ tự

### 9.1. Đặt trùng và gộp hồ sơ trùng

Khi một yêu cầu đặt lịch được gửi lặp, hệ thống lịch hẹn chịu trách nhiệm xác minh; hàng đợi dùng mã bước nguồn và khóa khử lặp để không tăng lượt không cần thiết. Không tự hủy một lịch khác chỉ vì cùng người bệnh xuất hiện trong hai bản ghi.

Khi có quyết định gộp hồ sơ trùng đã được người có quyền phê duyệt, bộ liên kết cập nhật tham chiếu và giữ ánh xạ hồ sơ cũ → hồ sơ đích. Các lượt đang có vẫn giữ mã lượt, thứ tự gia nhập, lịch sử nhóm và quyền nhận gọi. Nếu phát hiện hai lượt thật sự trùng cho cùng bước, cần quyết định xử lý có thẩm quyền, không tự xóa một lượt chỉ vì vừa gộp hồ sơ.

### 9.2. Hủy dịch vụ đã thu tiền

Ở `E5`, H016 thuộc một dịch vụ chưa thực hiện, đã có quyết định hủy được luồng nguồn chấp nhận. Bảng dưới là sổ giả lập độc lập để thấy ranh giới trách nhiệm, không phải quy tắc bảo hiểm thực tế:

| Khoản giả lập của dịch vụ H016 | Số tiền quy ước |
|---|---:|
| Giá trị dịch vụ | 400.000 đồng |
| Phần người bệnh chịu theo bản phân bổ đã xác nhận | 150.000 đồng |
| Phần bên chi trả giả lập chịu theo cùng bản phân bổ | 250.000 đồng |
| Đã nhận từ người bệnh | 150.000 đồng |
| Đã nhận từ bên chi trả | 0 đồng |
| Khoản phải thu bên chi trả trước điều chỉnh | 250.000 đồng |

Kiểm tra ban đầu: `150.000 + 250.000 = 400.000`. Hủy lượt chờ không tự có nghĩa đã hoàn tiền. Với **quyết định tài chính giả lập riêng đã được duyệt**, toàn bộ dịch vụ được đảo: phần phân bổ sau điều chỉnh của hai bên đều bằng 0, khoản phải thu 250.000 được đảo, khoản 150.000 đã nhận được đưa vào yêu cầu hoàn cho người bệnh. Chỉ khi giao dịch hoàn được xác nhận mới ghi “đã hoàn”; khi đó tiền thu ròng của dịch vụ bằng 0.

Hàng đợi chỉ tiếp nhận sự kiện hủy hợp lệ và loại H016 khỏi tập có thể gọi. Trạng thái yêu cầu hoàn, giao dịch hoàn và điều chỉnh phân bổ thuộc sổ viện phí. Giao dịch hoàn gửi lặp phải được khử lặp riêng. Không dùng việc ai đã trả tiền hoặc số tiền còn nợ để đổi thứ tự trong cấu hình bài này.

### 9.3. Điều chỉnh kết quả

Một kết quả sửa đổi phải giữ liên kết bản cũ và bản mới, người phê duyệt và dấu vết công bố. Việc sửa kết quả không tự đưa lượt đã hoàn tất về `WAITING`, không tự tạo chỉ định mới và không tự đổi nhóm hành chính. Nếu có bước phục vụ bổ sung, luồng có thẩm quyền phải tạo yêu cầu nguồn rõ ràng; hàng đợi chỉ nhận đúng đầu vào của bước mới đó.

## 10. Tiêu chí nghiệm thu có thể chạy trên dữ liệu giả lập

| Mã | Tình huống kiểm tra | Kết quả phải quan sát được |
|---|---|---|
| `AT-01` | Xếp tập ban đầu ở E1 | Đúng `H012, H015, H011, H013, H016`; không có H014 |
| `AT-02` | H014 được khôi phục ở E3 | Đứng trước H015 vì cùng A và giữ thứ tự 204; không tạo lượt thứ hai |
| `AT-03` | Áp dụng xác nhận H013 tại E4 | H013 đầu danh sách; H012 vẫn `CALLED`; lưu `XN-SIM-013-R2` |
| `AT-04` | Hai quầy đồng thời nhận lượt từ ảnh chụp E1 | Không có hai quyền nhận gọi H012; lần nhận sau dùng tập hiện tại hoặc nhận lỗi cần tải lại |
| `AT-05` | Gửi lại cùng `request_id` của một lần nhận gọi thành công | Trả đúng kết quả cũ, không nhận thêm lượt |
| `AT-06` | Nhận lại yêu cầu vào hàng cho `BUOC-SIM-011` | Trả lượt H011 đã có, không cấp lại số gia nhập |
| `AT-07` | Một nhóm không có trong cấu hình xuất hiện ở đầu vào | Ghi ngoại lệ cần xác minh, không tự quy thành A hoặc B |
| `AT-08` | Quầy không có quyền cố sửa nhóm hoặc số gia nhập | Lệnh thất bại, dữ liệu không đổi, có dấu vết từ chối |
| `AT-09` | Kích hoạt cấu hình hoặc đổi nhóm đồng thời với nhận gọi | Mỗi kết quả gắn một ảnh chụp nhất quán; không chọn theo hai phiên bản lẫn nhau |
| `AT-10` | Hủy H016 tại E5, nhưng giao dịch hoàn chưa xác nhận | H016 không còn có thể gọi; viện phí vẫn thể hiện hoàn đang chờ, không ghi đã hoàn |
| `AT-11` | Một hồ sơ trùng được gộp có phê duyệt | Liên kết hồ sơ đổi có truy vết, không làm mất số gia nhập/lịch sử lượt |
| `AT-12` | Sửa kết quả của một bước đã hoàn tất | Giữ chuỗi phiên bản kết quả; không tự tái mở lượt chờ |
| `AT-13` | Tài khoản công khai truy cập bảng chờ | Chỉ thấy mã hiển thị và thông tin quầy được cho phép; không lấy được dữ liệu nội bộ qua API |
| `AT-14` | Lượt B bị nhiều lượt A mới xếp trước | Báo cáo đúng các lần bị xếp trước; không tự đổi nhóm hoặc thêm ngưỡng chưa duyệt |

Đối với một ca nhận gọi, bằng chứng kiểm thử nên gồm ảnh chụp đầu vào, cấu hình đã áp dụng, kết quả nhận gọi, trạng thái sau và sự kiện tương ứng. Chỉ chụp màn hình thứ tự sau cùng sẽ không chứng minh được vì sao một quầy nhận lượt đó.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa trong đặc tả |
|---|---|---|
| Sắp theo mã hiển thị | Mã được in lại/đổi định dạng làm thay đổi thứ tự không có căn cứ | Dùng quan hệ nhóm đã duyệt và thứ tự gia nhập bất biến |
| Cho quầy kéo thả tùy ý | Có kết quả nhưng không có quyết định nguồn hay thẩm quyền | Chỉ nhận thay đổi từ luồng có quyền, có phiên bản và nhật ký |
| Mặc định mọi đầu vào lỗi vào B | Biến lỗi dữ liệu thành quyết định ưu tiên | Tách ngoại lệ cần xác minh khỏi ứng viên có thể gọi |
| Đọc danh sách rồi gọi mà không nhận quyền | Hai quầy có thể cùng gọi một lượt | Gắn lựa chọn và chuyển trạng thái trong thao tác nhất quán |
| Thay cấu hình là ghi đè bản cũ | Không tái hiện được một lần gọi trước đó | Giữ phiên bản và sự kiện kích hoạt |
| Hủy lượt đồng nghĩa đã hoàn tiền | Báo cáo tiền sai dù hàng đợi đã đúng | Tách sự kiện hủy, yêu cầu hoàn và xác nhận giao dịch hoàn |
| Gộp hồ sơ là xóa lượt “dư” | Mất công việc hợp lệ và lịch sử | Giữ liên kết, chỉ xử lý trùng theo bước nguồn có phê duyệt |
| Dùng thông tin tài chính để tự xếp trước | Lệch khỏi chính sách đã duyệt | Không đưa bên trả tiền hoặc số tiền vào khóa chọn lượt |
| Dùng nguồn chuyên môn để tự suy nhóm | Bộ xếp hàng vượt vai trò | Chỉ nhận mã nhóm và tham chiếu xác nhận như đầu vào mờ |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau. Bài A luyện tính thứ tự; bài B tách trạng thái nghiệp vụ; bài C xử lý đầu vào lỗi; bài D tổng hợp đặc tả và truy vết. Không cộng dồn thay đổi giữa các bài.

### Bài A: Tính thứ tự, không đoán lý do

Dùng lại E1 nhưng xem đây là nhánh độc lập, không cộng dồn E2–E5. Giả sử H015 chuyển `HELD`; H014 được khôi phục; H013 vẫn thuộc B. Các thay đổi đều đã được chấp nhận, giữ nguyên thứ tự gia nhập.

1. Viết danh sách có thể gọi.
2. Quầy X nhận thành công lượt đầu. Một yêu cầu gửi lặp có cùng mã yêu cầu đến sau đó phải trả gì?
3. Hãy nêu hai dữ liệu không được công khai để giải thích thứ tự này.

<details>
<summary>Tự đối chiếu bài A</summary>

1. `H012 → H014 → H011 → H013 → H016`. H015 ngoài tập do tạm giữ; H014 vào lại với thứ tự 204.
2. Trả lại kết quả nhận H012 và cùng mã nhận gọi, không nhận tiếp H014.
3. Ví dụ: liên kết hồ sơ người bệnh và mã tham chiếu xác nhận nhóm; cũng không công khai thông tin tài chính từng người. Có thể giải thích chính sách chung mà không tiết lộ các trường đó.

</details>

### Bài B: Phân biệt thay đổi hàng đợi và thay đổi viện phí

Tại E5 của tình huống chính, luồng nguồn đã chấp nhận hủy H016, sổ tài chính đã duyệt đảo toàn bộ khoản phân bổ và tạo yêu cầu hoàn 150.000 đồng nhưng chưa nhận xác nhận giao dịch hoàn.

1. H016 có còn trong tập có thể gọi không?
2. Có thể hiển thị “đã hoàn 150.000 đồng” chưa?
3. Phần phải thu bên chi trả còn 250.000 đồng không nếu bút toán đảo đã được ghi nhận thành công?
4. Nếu tín hiệu hủy được gửi lại cùng mã sự kiện thì có được tạo một yêu cầu hoàn mới không?

<details>
<summary>Tự đối chiếu bài B</summary>

1. Không, H016 đã `CANCELLED` theo sự kiện hủy hợp lệ.
2. Chưa. Đây mới là yêu cầu hoàn, chưa phải giao dịch hoàn được xác nhận.
3. Không, phần phải thu đã được đảo về 0 theo giả định của bài. Điều này khác với xác nhận tiền hoàn đã đi.
4. Không. Sự kiện gửi lặp không tạo thêm lần hủy hay yêu cầu hoàn. Luồng viện phí vẫn cần cơ chế khử lặp và đối soát riêng.

</details>

### Bài C: Xác nhận đến sai thứ tự và xung đột mã sự kiện

Trong phạm vi giả lập `HD-SIM-C`, V1 nhận diện A trước B. Lượt C01 đang `WAITING`, số gia nhập 31, nhóm A, bản xác nhận hợp lệ `XN-C01-R3` phiên bản 3. Các bản tin được xét lần lượt: (1) nguồn có quyền gửi lại bản phiên bản 2 nhóm B bằng mã sự kiện mới; (2) nguồn đó gửi sự kiện `EV-C4` phiên bản 4 nhưng nhóm X không có trong V1; (3) gửi lại chính `EV-C4` với nội dung giống hệt; (4) gửi lại `EV-C4` nhưng đổi nhóm thành A. Không có lượt khác, lần nhận gọi nào hoặc chính sách mới xen giữa.

Yêu cầu: lập bảng bốn dòng gồm kết quả nhận bản tin, nhóm/xác nhận hợp lệ được giữ, trạng thái của C01 và bằng chứng phải lưu. Áp dụng quy tắc mục 7.2: bản sửa nhóm mới không hợp lệ làm lượt còn chờ được tạm giữ hành chính; gửi lặp không xử lý lại; cùng mã khác nội dung là xung đột. Không tự viết lại nội dung bản tin 2 để làm cho nó hợp lệ.

<details>
<summary>Tự đối chiếu bài C</summary>

| Bản tin | Kết quả | Dữ liệu và trạng thái sau xử lý | Bằng chứng |
|---|---|---|---|
| 1 | Từ chối bản cũ | Giữ `XN-C01-R3`, A, `WAITING`, số 31 | Nguồn, mã tương quan, phiên bản 2 bị từ chối vì đã có 3 |
| 2 | Không áp dụng nhóm X; tạo ngoại lệ cần xác minh | Giữ lịch sử bản 3 và A, chuyển `HELD`; không còn ứng viên có thể gọi | Nội dung `EV-C4`, lỗi nhóm không nhận diện, người/luồng tạm giữ và liên kết ngoại lệ |
| 3 | Trả kết quả đã lưu của bản tin 2 | Không thêm lần tạm giữ hay ngoại lệ mới; vẫn `HELD` | Liên kết lần gửi lặp với kết quả `EV-C4` đã xử lý |
| 4 | Báo xung đột cùng mã khác nội dung | Không ghi đè `EV-C4`, không áp dụng A như bản mới, không tự khôi phục | Hai nội dung có xung đột và kết quả từ chối, chỉ cho người có quyền xem |

Phiên bản 4 trong bản tin không hợp lệ không trở thành bản xác nhận hợp lệ mới. Muốn khôi phục cần đầu vào hợp lệ và sự kiện có thẩm quyền theo chính sách, không sửa nhật ký cũ để hợp thức hóa lần gửi sai.

</details>

### Bài D: Bộ đặc tả nhận gọi có thể nghiệm thu

Hàng đợi giả lập riêng `HD-SIM-D` có cấu hình đã duyệt `QT-SIM-D1`: A trước B, cùng nhóm theo số gia nhập; giữ số khi khôi phục. D01 có số 41, B, `WAITING`; D02 có số 42, A, `WAITING`; D03 có số 43, A, `HELD`. Mọi xác nhận nhóm đều hợp lệ. Hai quầy X/Y cùng có quyền nhận lượt; cả hai đang xem cùng ảnh chụp S1. Không có thay đổi ngoài các thao tác nêu trong bài. Chưa có lần nhận gọi thành công nào trước S1.

Đầu ra cần nộp: (1) thứ tự tại S1 và kết quả hợp lệ của hai lần nhận gọi nối tiếp; (2) bốn tiêu chí Given–When–Then cho tranh chấp, gửi lại yêu cầu thành công, khôi phục D03 và người xem công khai; (3) danh sách trường tối thiểu để kiểm tra nội bộ tái hiện lần nhận đầu. Với trường hợp Y bị báo ảnh chụp cũ, nêu cả kết quả sau khi Y tải lại và gửi yêu cầu mới hợp lệ. Không đặt thêm thời lượng hoặc tiêu chí xác nhận nhóm.

<details>
<summary>Tự đối chiếu bài D</summary>

1. S1 có `D02 → D01`; D03 không tham gia vì `HELD`. Giả sử X nhận thành công trước: X nhận D02. Y không được nhận D02 lần nữa; Y có thể nhận D01 sau khi hệ thống xử lý lại trên ảnh chụp mới, hoặc nhận lỗi cũ rồi tải lại và gửi yêu cầu mới hợp lệ để nhận D01. Không kết luận X chắc chắn thắng nếu chưa biết lần nhận nào thành công trước.
2. Bộ tiêu chí mẫu:
   - **Given** X/Y cùng xem S1, **When** cả hai xin nhận lượt, **Then** tối đa một quyền còn hiệu lực cho D02 và lần nhận tiếp dùng tập hiện tại; không phát hai thông báo như hai quyền khác nhau.
   - **Given** X đã nhận D02 với khóa yêu cầu K1, **When** X gửi lại cùng K1 và cùng nội dung, quyền xem vẫn hợp lệ, **Then** trả lại cùng quyền nhận gọi D02, không nhận thêm D01.
   - **Given** D02 và D01 đã được nhận gọi còn D03 tạm giữ, **When** có sự kiện khôi phục D03 hợp lệ, **Then** D03 thành `WAITING`, giữ số 43, đứng đầu tập có thể gọi; D01/D02 không trở lại tập đó.
   - **Given** người xem chỉ có quyền bảng công khai, **When** lấy bảng qua giao diện hoặc API, **Then** chỉ nhận mã hiển thị và chỉ dẫn quầy được phép; không lấy được nhóm, hồ sơ hay tham chiếu xác nhận.
3. Cần ảnh chụp S1 với các lượt/trạng thái/số gia nhập và nguồn nhóm; phạm vi, phiên bản chính sách, `queue_revision`, phiên bản bản ghi/xác nhận; khóa yêu cầu, quầy và kết quả kiểm tra quyền; `claim_ref`, sự kiện thành công và trạng thái sau. Có thể dùng tham chiếu tới bằng chứng được bảo vệ thay vì chép dữ liệu nhạy cảm vào báo cáo. Các trường này cho phép chứng minh D02 là ứng viên hợp lệ và không bị nhận trùng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lịch hẹn đã xác nhận vẫn chưa chứng minh rằng có lượt đang chờ gọi?
2. Phân biệt mục đích của `join_sequence`, `decision_revision` và `queue_revision`.
3. Vì sao hệ thống không tự xếp nhóm không nhận diện vào cuối danh sách để tránh làm gián đoạn công việc?
4. Một danh sách không còn `WAITING` có chứng minh mọi bước đã hoàn tất không? Vì sao?
5. Vì sao giữ phiên bản cấu hình cũ vẫn cần thiết sau khi V2 đã được kích hoạt thành công?
6. Báo cáo nhiều lượt B liên tục bị xếp sau có tự cho phép hệ thống nâng nhóm không? Cần làm gì với phát hiện đó?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Lịch hẹn là kế hoạch, còn lượt xếp hàng gắn một bước nguồn và trạng thái riêng. Cần bằng chứng bước đã được nhận vào đúng phạm vi; không dùng trạng thái lịch hẹn để suy ra việc vào hàng hoặc nhận gọi.
2. `join_sequence` giữ thứ tự gia nhập bất biến của lượt trong phạm vi; `decision_revision` nhận diện phiên bản xác nhận nhóm; `queue_revision` nhận diện thay đổi toàn tập ứng viên/thứ tự. Chúng kiểm soát ba vấn đề khác nhau, không dùng thay cho nhau.
3. Xếp cuối cũng là tự gán chính sách khi đầu vào chưa hợp lệ. Phải ghi ngoại lệ, đưa lượt ra khỏi tập có thể gọi theo quy tắc hành chính đã duyệt và bàn giao xác minh, không để yêu cầu biến mất khỏi quản lý.
4. Không. Có thể còn lượt `HELD`, `CALLED` hoặc `IN_PROGRESS`. “Không có ứng viên có thể gọi” chỉ nói về tập ứng viên, không thay cho trạng thái hoàn tất của toàn bộ bước phục vụ.
5. Cần tái hiện lần nhận gọi đã thành công dưới V1, gồm cấu hình và ảnh chụp lúc chọn. Ghi đè V1 sẽ làm mất căn cứ giải thích; V2 không hồi tố quyền nhận gọi trước đó.
6. Không. Báo cáo chỉ cung cấp bằng chứng giám sát hành chính. Cần trình đầu mối có quyền để xác nhận chính sách xử lý còn thiếu; chỉ áp dụng thay đổi khi có phiên bản được duyệt và kích hoạt, không tự đặt ngưỡng hoặc thời hạn.

</details>

## Câu hỏi để chốt với đầu mối cơ sở

Trước khi nghiệm thu một yêu cầu tương tự, cần trả lời bằng tài liệu đã xác nhận:

- Phạm vi hàng đợi và phân công quầy được quản trị ở đâu?
- Ai xác nhận mã nhóm, ai duyệt chính sách và ai được kích hoạt phiên bản?
- Có cách xử lý đầu vào thiếu, nhóm không nhận diện hoặc hai bản xác nhận xung đột chưa?
- Quy tắc với tạm giữ, khôi phục, chuyển phạm vi và lượt đã được nhận gọi là gì?
- Ảnh chụp nào chứng minh một lần gọi đúng quy tắc khi nhiều quầy hoạt động cùng lúc?
- Cơ sở muốn giám sát các lượt bị xếp sau lặp lại như thế nào mà không để hệ thống tự tạo chính sách mới?
- Ai được xem giải thích chi tiết, ai chỉ được xem mã công khai?
- Sự kiện hủy, gộp hồ sơ và sửa kết quả được liên kết thế nào để không tạo lại lượt hoặc làm sai trách nhiệm tài chính?

**Điểm chốt:** Hệ thống không quyết định ai “xứng đáng được ưu tiên”. Nó thực thi một cấu hình hành chính có thẩm quyền, trên đầu vào đã xác nhận, trong phạm vi rõ ràng; mọi thay đổi phải có quyền, có phiên bản và có dấu vết.

## Checklist trước khi xuất bản

- [ ] Tách đúng hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả, bước nguồn và lượt xếp hàng; không dùng chung khóa cho các đối tượng này.
- [ ] Nêu rõ cấu hình giả lập, phạm vi, quan hệ nhóm, quy tắc cùng nhóm, nguồn xác nhận và bằng chứng phê duyệt; không thêm tiêu chí chuyên môn hay thời lượng thực.
- [ ] Tái tính đủ E1–E5 đúng bảng mẫu, giữ H012 đã `CALLED`, số 203 của H013 và số 204 của H014.
- [ ] Kiểm chứng đầu vào mờ: không suy diễn lý do cấp nhóm; bản thiếu, cũ, không nhận diện hoặc xung đột có kết quả và đầu mối xử lý rõ ràng.
- [ ] Thử hai quầy cùng ảnh chụp và gửi lặp yêu cầu; không tạo hai quyền nhận gọi trên cùng lượt hoặc nhận thêm lượt do gửi lặp.
- [ ] Đối chiếu mỗi lần nhận gọi với đúng chính sách, ảnh chụp, `queue_revision`, phiên bản xác nhận và bằng chứng kiểm tra quyền.
- [ ] Kiểm tra V2 chưa được kích hoạt khi thiếu kế hoạch chuyển đổi được duyệt; giữ cấu hình cũ và không hồi tố quyền nhận gọi.
- [ ] Thử quyền qua cả lệnh/API và giao diện; bảng công khai không trả hồ sơ, nhóm, nguồn xác nhận hoặc dữ liệu viện phí.
- [ ] Đối chiếu hủy H016 với sổ riêng: đảo phân bổ/phải thu khác với xác nhận hoàn 150.000 đồng; gộp hồ sơ và sửa kết quả không tự tạo lại hàng chờ.
- [ ] Giữ bằng chứng kết quả cả thành công/thất bại và liên kết điều chỉnh; đối chiếu đủ bốn bài A–D, sáu câu hỏi cùng đáp án ẩn và ba nguồn chính thức.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được dùng để tham khảo cách tách đối tượng quy trình, theo dõi thực hiện và ghi nhật ký. Không nguồn nào được viện dẫn như căn cứ bắt buộc cho thứ tự `NHOM_A → NHOM_B`, cách khôi phục lượt hay số tiền giả lập của bài.

- [HL7 FHIR R4 — Workflow](https://hl7.org/fhir/R4/workflow.html): tham khảo ranh giới giữa yêu cầu, sự kiện và định nghĩa quy trình.
- [HL7 FHIR R4 — Workflow Management Communication Patterns](https://hl7.org/fhir/R4/workflow-management.html): tham khảo việc dùng Task để theo dõi nhận và thực hiện yêu cầu.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo nhật ký liên quan truy cập và thay đổi cấu hình/chính sách.

Mô hình dữ liệu, trạng thái và mã giả trong bài là thiết kế học tập nội bộ. Tích hợp theo FHIR cần đặc tả ánh xạ riêng; không sao chép các trường minh họa thành tuyên bố tương thích chuẩn.
