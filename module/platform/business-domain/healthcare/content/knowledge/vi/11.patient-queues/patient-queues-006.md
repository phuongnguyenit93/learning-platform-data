# Quản lý người bệnh có nhiều hàng đợi trong cùng lượt khám

> **Trọng tâm:** Một lượt khám có thể có nhiều đầu việc trong nhiều hàng đợi, nhưng không có nghĩa là tạo nhiều lượt khám, thu tiền nhiều lần hoặc gọi cùng một người đến nhiều quầy cùng lúc. Cần quản lý riêng đầu việc, điều kiện sẵn sàng, việc có mặt và bằng chứng hoàn tất.
>
> Bài học chỉ mô hình hóa điều phối hành chính bằng dữ liệu giả lập. Các điều kiện trước–sau dưới đây là phụ thuộc chứng từ, quyền truy cập hoặc đối soát. Chúng **không mô tả trình tự chăm sóc, không phân loại mức độ khẩn cấp và không đưa ra ưu tiên lâm sàng**. Mọi quyết định chuyên môn y tế thuộc quy trình riêng của đơn vị có thẩm quyền.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Tách người bệnh, lịch hẹn, lượt khám, yêu cầu dịch vụ, kết quả, đầu việc hàng đợi và phiếu xếp hàng trong một tình huống giả lập.
2. Lập sơ đồ ít nhất bốn đầu việc thuộc một lượt, chỉ rõ kiểu hiện diện và phụ thuộc hành chính của từng việc.
3. Đặt quy tắc chống trùng đầu việc, chống gọi đồng thời và xử lý sự kiện gửi lại.
4. Phân biệt trạng thái đầu việc, khả năng gọi người bệnh và trạng thái tiền; không suy diễn trạng thái này từ trạng thái kia.
5. Đối chiếu số lượt duy nhất với số đầu việc và kiểm tra số tiền phải thu, đã thu, phải hoàn, đã hoàn của từng bên.

## 1. Vấn đề nghiệp vụ

Trong một lượt khám, cơ sở có thể cần đồng thời xác minh quyền lợi trên hồ sơ, đối soát một khoản hoàn tiền, giải thích bảng kê và chuẩn bị bản sao tài liệu đã được phép cung cấp. Mỗi bộ phận có một hàng đợi riêng. Nếu chỉ lưu một trường `queue_id` trên lượt khám, lần chuyển mới sẽ che mất các đầu việc đang tồn tại. Nếu nhân bản lượt khám để đưa vào từng hàng đợi, hệ thống lại có nguy cơ tạo trùng hồ sơ hoạt động, sai thống kê và thu trùng.

Một thiết kế tốt phải trả lời được:

- Lượt này còn những đầu việc nào, ở hàng đợi nào, ai chịu trách nhiệm?
- Đầu việc nào được xử lý hồ sơ ở hậu kiểm mà không cần người bệnh có mặt?
- Đầu việc nào đủ điều kiện nghiệp vụ nhưng chưa thể gọi vì người bệnh đang ở quầy khác?
- Đầu việc nào thực sự bị chặn bởi một phụ thuộc hành chính chưa thỏa?
- Khi một đầu việc hủy, các đầu việc khác có còn hợp lệ không?
- Tổng số lượt, số người chờ, số đầu việc và số khoản tiền được tính khác nhau thế nào?

Mục tiêu không phải ép mọi hoạt động vào một chuỗi. Mục tiêu là duy trì một bức tranh nhất quán về những việc có thể chạy song song và những việc chỉ được bắt đầu sau khi có đủ căn cứ.

## 2. Những đối tượng không được gộp làm một

| Đối tượng | Ý nghĩa trong bài | Không được suy ra |
|---|---|---|
| Hồ sơ người bệnh `Patient` | Nhận diện người và thông tin hành chính được quản lý | Một người chỉ có một lịch hẹn hoặc một lượt trong mọi thời điểm |
| Lịch hẹn `Appointment` | Cam kết thời gian hoặc nguồn lực theo quy trình đặt lịch | Có lịch hẹn đồng nghĩa đã có mặt, đã tiếp nhận hoặc đã phục vụ |
| Lượt khám `Encounter` | Ngữ cảnh vận hành cụ thể để liên kết các hoạt động của lượt | Mỗi hàng đợi cần một lượt mới |
| Yêu cầu dịch vụ `ServiceRequest` | Yêu cầu nghiệp vụ đối với một dịch vụ được định danh | Có phiếu xếp hàng đồng nghĩa dịch vụ đã được thực hiện |
| Kết quả/tài liệu `Result` | Tài liệu được phát hành và quản lý phiên bản riêng | Hoàn thành việc bàn giao bản sao đồng nghĩa được sửa kết quả |
| Đầu việc `QueueTask` | Một nhu cầu xử lý cụ thể trong lượt, có mục tiêu và bằng chứng hoàn tất | Mỗi lần chuyển quầy là một nhu cầu mới |
| Phiếu xếp hàng `QueueTicket` | Đại diện của đầu việc trong một hàng đợi tại một thời điểm | Mã phiếu công khai đủ để cấp quyền đọc hồ sơ hoặc xác nhận danh tính |
| Giao dịch tài chính | Khoản thu, hoàn hoặc đối chiếu có mã riêng | Hàng đợi kết thúc đồng nghĩa giao dịch đã thành công |

Ví dụ: Một người có hai lịch hẹn bị đặt trùng. Khi tiếp nhận xác định chỉ một lượt hoạt động hợp lệ cho buổi làm việc giả lập, cần liên kết đúng lịch hẹn và xử lý lịch trùng theo quy trình đặt lịch. Không tạo hai lượt chỉ vì lượt đó cần vào hai hàng đợi. Ngược lại, không tự gộp hai lượt hợp lệ chỉ vì cùng một người.

Hồ sơ người bệnh trùng cũng là vấn đề khác với phiếu hàng đợi trùng. Điều phối viên có thể báo nghi ngờ, nhưng không được tự gộp hồ sơ để làm sạch bảng hàng đợi. Sau quyết định gộp có phê duyệt, các liên kết hàng đợi vẫn cần được rà soát để phân biệt đầu việc trùng thật với các yêu cầu dịch vụ khác nhau.

## 3. Mô hình nhiều hàng đợi cho một lượt

### 3.1. Tách nhu cầu xử lý khỏi nơi xử lý

Một lượt có nhiều đầu việc. Mỗi đầu việc đang mở có tối đa một phiếu hoạt động; phiếu đó được phân vào một hàng đợi hiện hành.

```text
Patient P-SIM-018
  └─ Encounter E-SIM-072
       ├─ Task T-QL: xác minh bảng quyền lợi → Ticket K-QL → Q-QL
       ├─ Task T-HT: đối soát hoàn tiền      → Ticket K-HT → Q-HT
       ├─ Task T-BK: giải thích bảng kê      → Ticket K-BK → Q-BK
       └─ Task T-BS: bàn giao bản sao        → Ticket K-BS → Q-BS
```

Quan hệ này cho phép chuyển `T-BK` từ bàn A sang bàn B mà không tạo thêm nhu cầu giải thích bảng kê, không nhân đôi lượt và không tạo lại khoản thu. Lịch sử phân công lưu nơi cũ, nơi mới, người chuyển và lý do. Chính sách thời gian chờ khi chuyển quầy phải được ghi rõ; không mặc định chuyển quầy là được chen lên đầu hoặc phải chờ lại từ đầu.

Nếu hai đầu việc có cùng loại nhưng phục vụ hai đối tượng nghiệp vụ khác nhau, chúng có thể cùng tồn tại. Chẳng hạn, hai yêu cầu sao tài liệu có phạm vi và người nhận hợp lệ khác nhau không đương nhiên là bản trùng. Khóa chống trùng phải phản ánh đúng nhu cầu nghiệp vụ, không chỉ gồm `encounter_id + queue_id`.

### 3.2. Thuộc tính cốt lõi

| Nhóm | Thuộc tính gợi ý | Mục đích |
|---|---|---|
| Định danh | `task_id`, `encounter_id`, `operation_code`, `business_object_id`, `business_round` | Xác định chính xác việc cần làm |
| Phân công | `ticket_id`, `current_queue_id`, `assignee_id`, `revision` | Theo dõi nơi xử lý và ngăn ghi đè bản mới |
| Điều kiện | `dependency_refs`, `dependency_evidence`, `blocking_reason` | Nêu việc đang chờ căn cứ nào |
| Hiện diện | `presence_mode`, `presence_subject_id` | Phân biệt việc cần người có mặt với việc xử lý hồ sơ |
| Vòng đời | `state`, các mốc thời gian, `completion_evidence` | Ghi nhận tiến trình, không chỉ kết quả cuối |
| Truy vết | `created_by`, `change_reason`, `event_id`, liên kết lịch sử | Giải thích ai thay đổi và vì sao |

`business_round` chỉ được tăng khi có một vòng xử lý mới thực sự được cho phép, chẳng hạn yêu cầu bàn giao bổ sung sau khi vòng cũ kết thúc. Không sinh vòng mới để né khóa chống trùng khi người dùng bấm lại nút.

Các tên trường và mã trong bài là mô hình học tập, không phải quy định bắt buộc hay bản ánh xạ của một tiêu chuẩn kỹ thuật cụ thể. Có thể đối chiếu cách [HL7 FHIR R4 Task](https://hl7.org/fhir/R4/task.html) tách đầu việc, trạng thái, đầu vào và đầu ra khỏi đối tượng được xử lý. `QueueTask`, `QueueTicket`, khóa hiện diện và các trạng thái viết hoa trong bài là lựa chọn thiết kế giả lập, **không phải bộ trạng thái Task do FHIR quy định**.

### 3.3. Hai kiểu hiện diện

- **Cần hiện diện:** người bệnh hoặc người đại diện hợp lệ phải tham gia tại quầy/kênh được chấp nhận. Trong phạm vi bài, một chủ thể hiện diện chỉ nhận một phiên phục vụ trực tiếp tại một thời điểm.
- **Xử lý hồ sơ:** nhân viên được phép kiểm tra chứng từ hoặc đối soát ở hậu kiểm; không giữ người bệnh tại quầy và không tự tạo quyền xem toàn bộ hồ sơ.

Không đổi một việc cần hiện diện thành xử lý hồ sơ chỉ để tăng tốc độ giải phóng hàng đợi. Nếu cho phép người đại diện làm thay, phải có bước xác minh phạm vi đại diện, gắn đúng chủ thể hiện diện và lưu bằng chứng theo quy trình của cơ sở. Tình huống chính trong bài giả định chỉ một người bệnh có mặt, không có người đại diện xử lý song song.

## 4. Sẵn sàng nghiệp vụ khác với có thể gọi ngay

Có ba câu hỏi riêng:

1. **Đủ điều kiện nghiệp vụ chưa?** Ví dụ đã có bản quyền lợi được xác nhận hoặc đã xác minh quyền nhận bản sao.
2. **Người cần có mặt có sẵn không?** Ví dụ đang được phục vụ ở quầy khác, đã rời khu vực hoặc chưa xác nhận trở lại.
3. **Nguồn lực của hàng đợi có sẵn không?** Ví dụ nhân viên đúng quyền và bàn phục vụ đang hoạt động.

Một đầu việc có thể đủ điều kiện nghiệp vụ nhưng chưa thể gọi. Không được hạ nó thành “thiếu hồ sơ” chỉ vì người bệnh đang ở quầy khác. Cần giữ rõ:

```text
business_ready = tất cả điều kiện bắt buộc còn hiệu lực
presence_available = chủ thể có mặt và không có phiên phục vụ xung đột
resource_available = có nguồn lực được phép tiếp nhận

dispatchable = business_ready
               AND (không cần hiện diện OR presence_available)
               AND resource_available
```

Đây là điều kiện điều phối hành chính giả lập, không phải thuật toán quyết định thứ tự chăm sóc. Trong tập các việc có thể gọi, đơn vị phải công bố chính sách điều phối phù hợp, ví dụ thứ tự thời điểm đủ điều kiện giữa các hồ sơ cùng loại. Mọi ngoại lệ hành chính phải có quyền hạn và lý do; không suy ra ưu tiên từ tuổi, chẩn đoán, tên dịch vụ hoặc thông tin sức khỏe hiển thị trên màn hình.

## 5. Vòng đời đầu việc và phiếu hàng đợi

### 5.1. Trạng thái mẫu

| Trạng thái | Diễn giải | Điều cần ghi |
|---|---|---|
| `BLOCKED` | Còn thiếu điều kiện nghiệp vụ bắt buộc | Điều kiện thiếu, chủ thể xử lý, bằng chứng cần bổ sung |
| `READY` | Đã đủ điều kiện nghiệp vụ | Thời điểm đủ điều kiện; khả năng gọi được xét riêng |
| `CALLED` | Đã giữ phiên và gửi lời mời đến quầy | Quầy, nhân viên, thời hạn phản hồi, mã phiên |
| `SERVING` | Đã xác nhận bắt đầu xử lý trực tiếp hoặc xử lý hồ sơ | Người thực hiện, thời điểm bắt đầu |
| `PAUSED` | Việc đã bắt đầu nhưng phải tạm dừng có kiểm soát | Lý do, phần việc đã lưu, điều kiện tiếp tục |
| `DONE` | Đã kết thúc xử lý với kết quả xác định và có bằng chứng; không mặc nhiên đạt điều kiện của việc phụ thuộc | Kết quả `outcome`, mã chứng từ, phiên bản hoặc giao dịch liên quan |
| `CANCELLED` | Không còn được thực hiện theo quyết định hợp lệ | Người quyết định, lý do, tác động tới việc phụ thuộc |

Với việc xử lý hồ sơ, có thể chuyển `READY → SERVING` sau khi nhân viên nhận việc; không cần phát lời gọi người bệnh. `PAUSED` chỉ dành cho việc đã bắt đầu, không phải tên khác của `BLOCKED`.

```mermaid
stateDiagram-v2
    [*] --> BLOCKED: Tạo việc còn thiếu điều kiện
    [*] --> READY: Tạo việc đã đủ điều kiện
    BLOCKED --> READY: Có đủ bằng chứng còn hiệu lực
    READY --> BLOCKED: Điều kiện bị thu hồi
    READY --> CALLED: Giữ phiên và gọi hợp lệ
    READY --> SERVING: Nhận xử lý hồ sơ
    CALLED --> SERVING: Xác nhận bắt đầu
    CALLED --> READY: Hết phiên gọi, chưa bắt đầu
    CALLED --> BLOCKED: Mất điều kiện bắt buộc
    SERVING --> PAUSED: Tạm dừng có lý do
    PAUSED --> READY: Kiểm tra lại điều kiện, cho tiếp tục
    SERVING --> DONE: Có bằng chứng hoàn tất
    BLOCKED --> CANCELLED: Hủy được phê duyệt
    READY --> CANCELLED: Hủy được phê duyệt
    CALLED --> CANCELLED: Hủy và thu hồi phiên gọi
    PAUSED --> CANCELLED: Hủy phần việc còn lại
```

Sơ đồ chỉ thể hiện các chuyển trạng thái được dùng trong mô hình. Không có lệnh `SERVING → CANCELLED` một bước: nếu đang phục vụ mà phát sinh yêu cầu hủy, phải dừng an toàn công việc hành chính, lưu phần đã thực hiện, chuyển `PAUSED`, rồi xử lý quyền hủy và tác động liên quan. Đây không phải hướng dẫn dừng một hoạt động chuyên môn y tế.

### 5.2. Không đến sau lời gọi

Không phản hồi một lời gọi không đồng nghĩa đã bỏ toàn bộ lượt hoặc phải hủy các việc khác. Lưu một lần gọi không thành công, kết thúc phiên giữ chỗ sau thời hạn đã quy định và đánh giá lại khả năng gọi. Phiếu trở về `READY` nếu điều kiện nghiệp vụ vẫn đủ, nhưng có cờ `presence_unconfirmed`; chưa gọi lại tự động khi chưa đạt điều kiện hiện diện.

Nếu cơ sở có chính sách kết thúc chờ sau nhiều lần gọi không thành công, phải mô hình hóa quyết định này riêng, bao gồm người có quyền, cách thông báo và cách xin tiếp tục. Không biến một mốc thời gian kỹ thuật thành bằng chứng người bệnh từ chối tất cả hoạt động.

### 5.3. Một trạng thái tổng không thay thế danh sách đầu việc

“Lượt đang chờ” là tóm tắt thiếu thông tin. Màn hình tổng nên có dạng:

```text
Lượt E-SIM-072 ở mốc M1: còn 4 đầu việc
- 2 đang xử lý hồ sơ
- 1 đang phục vụ tại quầy
- 1 chưa đủ điều kiện chốt bảng kê
```

Không đặt toàn bộ lượt là “hoàn tất” khi một phiếu xong. Điều kiện đóng lượt là quyết định nghiệp vụ riêng. Trong phạm vi phần hàng đợi, có thể xác định “không còn đầu việc hàng đợi mở” khi mọi đầu việc bắt buộc đã `DONE` hoặc đã `CANCELLED` với lý do hợp lệ. Điều đó không tự xác nhận rằng mọi dịch vụ, chứng từ hay nghĩa vụ tài chính của lượt đều đã kết thúc.

## 6. Phụ thuộc hành chính: nêu bằng chứng, không chỉ nối mũi tên

### 6.1. Mỗi phụ thuộc là một điều kiện có thể kiểm chứng

Một phụ thuộc tốt cần có:

- Đối tượng hoặc đầu việc nguồn.
- Điều kiện cụ thể phải đạt.
- Phiên bản chứng từ hoặc bằng chứng được chấp nhận.
- Chủ thể có quyền xác nhận.
- Cách xử lý nếu bằng chứng thay đổi, hết hiệu lực hoặc bị thu hồi.

Ví dụ, “giải thích bảng kê chờ quyền lợi” chưa đủ rõ. Cần ghi: “Bảng kê phiên bản `BK-03` đã được bộ phận có quyền xác nhận, sử dụng bản quyền lợi `QL-02`; khoản hoàn liên quan có giao dịch xác nhận thành công trước khi giải thích số đã hoàn.”

Không dùng một cờ `done=true` để thay thế cho bằng chứng. Việc xác minh quyền lợi có thể kết thúc với kết luận “chưa đủ căn cứ”. Nếu chỉ kiểm tra trạng thái `DONE`, việc phụ thuộc có thể được mở sai. Cần kiểm tra cả kết quả đầu việc, ví dụ `outcome=VERIFIED` và mã bản quyền lợi được chấp nhận.

### 6.2. Phụ thuộc song song và phụ thuộc hợp

```mermaid
flowchart LR
    A[Đối soát bản quyền lợi giả lập] -->|VERIFIED + bản QL-02| C[Giải thích bảng kê đã chốt]
    B[Đối soát khoản hoàn] -->|Giao dịch hoàn xác nhận thành công| C
    P[Quyền nhận tài liệu còn hiệu lực] --> D[Bàn giao bản sao đúng phiên bản]
    V[Phiên bản tài liệu được phép bàn giao] --> D
```

`C` cần cả hai điều kiện, không phải điều kiện nào đến trước cũng được. `D` là nhánh hành chính độc lập với đối soát tiền trong tình huống này; không được tự thêm điều kiện “phải thanh toán hết” nếu chính sách đã duyệt không quy định như vậy. Các cạnh trong sơ đồ không thể hiện thứ tự thực hiện dịch vụ y tế.

### 6.3. Những cấu hình cần bị từ chối

- Một đầu việc phụ thuộc chính nó.
- Vòng `T-A chờ T-B`, `T-B chờ T-A` mà không có quy tắc giải quyết rõ ràng.
- Phụ thuộc sang lượt khác chỉ vì cùng một hồ sơ người bệnh.
- Điều kiện “đã hoàn tiền” nhưng chỉ có phê duyệt hoàn, chưa có giao dịch xác nhận.
- Điều kiện “được nhận kết quả” nhưng chỉ có mã phiếu công khai, chưa có quyền nhận và kiểm tra danh tính phù hợp.
- Phụ thuộc vào phiên bản tài liệu không còn được phép sử dụng.

Việc chặn cấu hình phải trả thông báo cho người điều phối biết lỗi và đầu mối sửa; không tự xóa một cạnh để làm cho phiếu chạy tiếp.

## 7. Chống đếm trùng và chống điều phối đồng thời

### 7.1. Hai lớp chống trùng khác nhau

**Lớp nghiệp vụ:** một nhu cầu xử lý đang mở chỉ có một đầu việc hợp lệ. Khóa gợi ý:

```text
(encounter_id, operation_code, business_object_id, business_round)
```

Ví dụ cùng yêu cầu sao tài liệu `COPY-072`, thao tác gửi lại từ hai màn hình phải trả về cùng `task_id`, không tạo hai phiếu. Nếu thật sự cần vòng mới sau khi yêu cầu thay đổi, phải có quyết định và lý do, không dựa vào việc lần gọi API có mã khác.

**Lớp lặp thao tác:** cùng một lệnh gửi lại vì mất mạng chỉ được áp dụng một lần, dựa vào `command_id` hoặc `event_id`. Cùng một sự kiện “hoàn tiền thành công” được nhận hai lần không được ghi hai khoản hoàn, cũng không tạo hai lần hoàn tất đầu việc.

Hai lớp bổ sung cho nhau: chống lặp lệnh không ngăn được hai người dùng tạo cùng nhu cầu với hai mã lệnh khác nhau.

### 7.2. Một chủ thể không nhận hai phiên phục vụ trực tiếp

Trong tình huống một người bệnh có mặt, hệ thống giữ một phiên hiện diện cho người đó trong lượt. Phạm vi độc quyền phải được công bố, chẳng hạn toàn bộ các quầy hành chính thuộc cùng khu điều phối. Nếu cùng người có hai lượt hợp lệ đang mở trong phạm vi đó, phải kiểm tra xung đột theo `presence_subject_id` trên cả hai lượt, không chỉ khóa theo `encounter_id`. Khi nhân viên gọi một phiếu cần hiện diện:

1. Đọc phiên bản hiện hành của đầu việc.
2. Kiểm tra lại điều kiện nghiệp vụ và quyền nhận việc.
3. Giữ quyền phục vụ đối với `presence_subject_id` bằng thao tác không thể bị hai người cùng chiếm.
4. Chuyển sang `CALLED` và ghi sự kiện lời gọi trong cùng một giao dịch cập nhật nhất quán.
5. Chỉ phát lời gọi đã được ghi thành công; nếu gửi thông báo lỗi, phải có trạng thái xử lý rõ ràng thay vì phát thêm lời gọi độc lập.

Mã giả sau diễn tả quy tắc, không phụ thuộc một công nghệ:

```text
claim_and_call(task_id, expected_revision, command_id):
    nếu command_id đã xử lý: trả kết quả cũ
    kiểm tra task vẫn READY và revision khớp
    kiểm tra điều kiện, nhân sự và hiện diện
    giữ presence_subject nếu cần có mặt
    ghi CALLED + mã phiên + sự kiện cần gửi
    lưu kết quả của command_id
    nếu không giữ được phiên: không gọi, không đổi task sang CALLED
```

Quầy thua tranh chấp nhận thông báo “người bệnh đang có phiên ở quầy khác”, không phải “đã mất phiếu”. Chỉ người có quyền mới thấy chi tiết quầy và đầu việc; màn hình công khai không hiển thị lý do nhạy cảm.

### 7.3. Hết hạn phiên gọi khác với mất kết nối khi đang phục vụ

Phiên `CALLED` có thể hết hạn theo chính sách sau khi chưa xác nhận bắt đầu. Khi đó mới giải phóng để xét lời gọi tiếp theo. Với `SERVING`, mất kết nối không đủ để kết luận người bệnh đã rời quầy. Cần trạng thái cần xác minh và người có quyền xác nhận kết thúc/tạm dừng; không tự động gọi người bệnh sang nơi khác chỉ vì máy tính ở quầy mất mạng.

Khi nhân viên kết thúc một phiên, lệnh phải mang đúng mã phiên hiện hành. Lệnh kết thúc cũ đến muộn không được giải phóng phiên mới đã cấp cho quầy khác. `revision` và mã phiên giúp nhận biết thao tác đã lỗi thời.

### 7.4. Chuyển quầy không nhân bản đầu việc

Nếu hàng đợi mới vẫn thực hiện cùng mục tiêu và nhân viên có đúng quyền, điều phối viên chuyển phân công của phiếu hiện tại, lưu lịch sử. Không làm đồng thời “tạo phiếu mới ở quầy B” và để phiếu cũ ở quầy A hoạt động. Nếu hệ thống buộc phải cấp mã hiển thị mới, hai mã vẫn phải quy về cùng đầu việc và mã cũ mất hiệu lực rõ ràng.

Chuyển quầy trong lúc đang phục vụ cần bàn giao có kiểm soát: phần việc đã làm, trạng thái chứng từ, ai nhận tiếp và thời điểm bàn giao. Không ghi `DONE` giả ở quầy A rồi tạo việc mới để che một lần chuyển.

## 8. Ví dụ hoàn chỉnh: bốn hàng đợi, một lượt

### 8.1. Dữ kiện cố định

Toàn bộ mã và số tiền dưới đây là giả lập để học phân tích nghiệp vụ, không phải mức giá, quyền lợi hay quy định bảo hiểm thực tế.

- Hồ sơ `P-SIM-018`, lịch hẹn hợp lệ `A-SIM-221`, lượt `E-SIM-072`.
- Yêu cầu dịch vụ `SR-A`: giá giả lập 600.000 đồng; chứng từ vận hành đã xác nhận hoàn tất dịch vụ. Bản quyền lợi `QL-02` xác định bên bảo hiểm chịu 420.000 đồng, người bệnh chịu 180.000 đồng.
- Yêu cầu `SR-B`: giá giả lập 400.000 đồng, do người bệnh chịu toàn bộ; đã thu tiền rồi được hủy hợp lệ. Dịch vụ này chưa được thực hiện theo bằng chứng vận hành giả lập. Quyết định điều chỉnh phí tạo nghĩa vụ hoàn 400.000 đồng.
- Phiếu thu `RCP-072` ghi đã nhận từ người bệnh 580.000 đồng, gồm 180.000 đồng cho `SR-A` và 400.000 đồng cho `SR-B`.
- Khoản bảo hiểm 420.000 đồng mới là phải thu; chưa nhận tiền bảo hiểm. Không tính khoản này vào tiền mặt đã nhận.
- Tài liệu `RES-A` gắn với `SR-A` có phiên bản `v1` đã được thay thế bởi `v2` qua quy trình điều chỉnh có phê duyệt. Bài học không mô tả nội dung chuyên môn. Việc bàn giao chỉ dùng `v2` khi quyền nhận tài liệu `AUTH-072` còn hiệu lực; `v1` được giữ trong lịch sử, không phát nhầm như bản hiện hành.

Tại thời điểm bắt đầu quan sát, việc hủy dịch vụ và điều chỉnh phí đã được duyệt, nhưng khoản hoàn chưa có giao dịch thành công. Việc thay thế tài liệu đã được duyệt. Bài không yêu cầu điều phối viên thực hiện các quyết định này.

### 8.2. Danh sách đầu việc

| Đầu việc | Hàng đợi | Hiện diện | Điều kiện mở đầu | Bằng chứng hoàn tất |
|---|---|---|---|---|
| `T-QL` xác minh bản quyền lợi dùng cho bảng kê | `Q-QL` | Xử lý hồ sơ | Có hồ sơ đúng lượt và bản `QL-02` để xác minh | Kết quả `VERIFIED`, tham chiếu `QL-02` |
| `T-HT` đối soát khoản hoàn `SR-B` | `Q-HT` | Xử lý hồ sơ | Có quyết định hủy, điều chỉnh phí và đề nghị hoàn hợp lệ | Giao dịch `REF-072` được hệ thống tài chính xác nhận thành công, 400.000 đồng |
| `T-BK` giải thích bảng kê đã chốt | `Q-BK` | Cần người bệnh có mặt | `T-QL` có kết quả hợp lệ **và** khoản hoàn được xác nhận; bảng kê `BK-03` khớp các bằng chứng | Biên nhận đã giải thích bảng kê, liên kết `BK-03` |
| `T-BS` bàn giao bản sao `RES-A/v2` | `Q-BS` | Cần người bệnh có mặt | Quyền `AUTH-072` hợp lệ, đã xác minh người nhận và đúng phiên bản được phép bàn giao | Nhật ký bàn giao `RES-A/v2`, người nhận và người thực hiện |

Với `T-HT`, nhân viên hàng đợi chỉ nhận bằng chứng từ chức năng tài chính đã phân quyền. Lệnh “xong hàng đợi” không được tự phát sinh chuyển tiền hoặc coi khoản hoàn đã trả.

Ở thời điểm đầu: `T-QL`, `T-HT`, `T-BS` là `READY`; `T-BK` là `BLOCKED`. Có **một lượt**, **bốn đầu việc mở**, **bốn tư cách thành viên hàng đợi**. Không có bốn người bệnh.

### 8.3. Diễn tiến kiểm chứng

| Mốc mô phỏng | Sự kiện | Kết quả hợp lệ | Điều không được làm |
|---|---|---|---|
| M0 | Hai nhân viên hậu kiểm nhận `T-QL`, `T-HT`; quầy bản sao gọi `T-BS` | Hai việc hồ sơ có thể `SERVING` song song; `T-BS` có phiên hiện diện riêng | Giữ phiên hiện diện cho cả việc hồ sơ làm chặn người bệnh vô ích |
| M1 | `T-BS` được xác nhận bắt đầu | `T-BS=SERVING`; người bệnh đang bận tại quầy bản sao | Gọi sang quầy bảng kê dù chưa có điều kiện nghiệp vụ |
| M2 | `T-QL` trả `VERIFIED`; `REF-072` được xác nhận 400.000 đồng; `BK-03` được chốt | `T-QL=DONE`, `T-HT=DONE`; `T-BK=READY` | Đồng nhất “đủ điều kiện” với “phải gọi ngay” |
| M3 | Quầy bảng kê thử gọi khi `T-BS` còn phục vụ | Không cấp phiên thứ hai; `T-BK` vẫn `READY`, khả năng gọi bị hạn chế vì người bệnh đang bận | Đổi `T-BK` thành hủy hoặc thiếu hồ sơ |
| M4 | Quầy bản sao ghi nhật ký đúng `RES-A/v2` rồi kết thúc phiên | `T-BS=DONE`; giải phóng đúng phiên hiện diện | Xóa `RES-A/v1` khỏi lịch sử hoặc sửa nội dung kết quả từ màn hình hàng đợi |
| M5 | Quầy bảng kê giữ phiên mới và giải thích `BK-03` | `T-BK=SERVING`, sau đó `DONE` khi đủ bằng chứng | Thu lại 580.000 đồng vì nghĩ đây là một lượt mới |
| M6 | Rà soát tổng hợp | Không còn đầu việc hàng đợi mở trong phạm vi ví dụ; nghĩa vụ bảo hiểm vẫn có thể còn phải thu | Tự tuyên bố toàn bộ công nợ đã thanh toán chỉ vì bốn phiếu đều xong |

Đây là một diễn tiến minh họa công việc hành chính. Không dùng M0–M6 để suy ra lịch hoặc thứ tự thực hiện dịch vụ chuyên môn.

### 8.4. Đối soát tiền độc lập với hàng đợi

Sau khi hủy `SR-B` và hoàn tiền thành công:

| Đại lượng | Phép đối chiếu | Kết quả |
|---|---|---:|
| Phí ban đầu | 600.000 + 400.000 | 1.000.000 đồng |
| Điều chỉnh giảm phí do hủy | Chỉ áp dụng cho `SR-B` | 400.000 đồng |
| Phí ròng còn hiệu lực | 1.000.000 − 400.000 | 600.000 đồng |
| Phần người bệnh chịu | Theo `QL-02`, `SR-B` đã điều chỉnh hết | 180.000 đồng |
| Phần bảo hiểm chịu | Theo `QL-02`, chưa coi là tiền đã nhận | 420.000 đồng |
| Tiền nhận từ người bệnh | Theo `RCP-072` | 580.000 đồng |
| Đã hoàn người bệnh | Theo `REF-072` thành công | 400.000 đồng |
| Tiền ròng từ người bệnh | 580.000 − 400.000 | 180.000 đồng |
| Phải thu bảo hiểm còn lại | 420.000 − 0 đã nhận | 420.000 đồng |

Hai phép kiểm:

```text
Phí ròng = người bệnh chịu + bảo hiểm chịu
600.000 = 180.000 + 420.000

Phí ròng = tiền ròng đã nhận + phải thu còn lại
600.000 = 180.000 + 420.000
```

Ở mốc trước khi `REF-072` thành công, tiền đã nhận vẫn là 580.000 đồng và còn nghĩa vụ hoàn 400.000 đồng. Không được hiển thị “đã hoàn” chỉ vì đề nghị được duyệt. Có thể trình bày đối chiếu khi đó là `580.000 + 420.000 − 400.000 = 600.000`, trong đó 400.000 là nghĩa vụ phải hoàn, không phải giao dịch đã chi.

`Q-HT` và `Q-BK` cùng tham chiếu `REF-072` nhưng sổ giao dịch chỉ ghi khoản hoàn một lần. Việc hai nhân viên nhìn cùng một khoản tiền không tạo ra hai khoản tiền.

### 8.5. Sản phẩm đầu ra và lý do thiết kế

Tại M6 của nhánh thành công, bảng đối chiếu dưới đây là đầu ra nghiệm thu cùng bộ AC ở mục “Tiêu chí chấp nhận”. Các bằng chứng phải truy xuất được theo quyền, không chỉ là văn bản do điều phối viên tự nhập.

| Đầu việc / đối tượng | Trạng thái và bằng chứng phải có | Điều được kết luận |
|---|---|---|
| `T-QL` / `QL-02` | `DONE`, `outcome=VERIFIED`, tham chiếu bản quyền lợi đã xác minh | Đủ căn cứ phân bổ 180.000 / 420.000 đồng trong tình huống giả lập |
| `T-HT` / `REF-072` | `DONE`, đối chiếu một giao dịch hoàn thành công 400.000 đồng | Khoản hoàn đã trả, không còn nghĩa vụ hoàn của `SR-B` trong nhánh này |
| `T-BS` / `RES-A/v2` | `DONE`, nhật ký người nhận hợp lệ, quyền `AUTH-072` đã được kiểm tra tại bàn giao và phiên bản đã cấp | Đã bàn giao đúng bản được phép; không sửa hoặc xóa lịch sử `v1` |
| `T-BK` / `BK-03` | `DONE`, biên nhận giải thích sau khi cả hai điều kiện tài chính đủ | Đã giải thích bảng kê, không đồng nghĩa bảo hiểm đã trả tiền |
| Lượt `E-SIM-072` | Một lượt duy nhất, bốn đầu việc đã kết thúc, không còn phiên hiện diện hoạt động | Không còn việc hàng đợi mở trong phạm vi mẫu; phải thu bảo hiểm vẫn 420.000 đồng |

**Bốn quyết định thiết kế và căn cứ:**

1. **Giữ định danh lượt, tách mục tiêu đầu việc và nơi thực hiện:** đổi quầy chỉ đổi phân công, nên không nhân bản lượt, yêu cầu dịch vụ hay khoản tiền.
2. **Phụ thuộc bằng kết quả và bằng chứng còn hiệu lực:** `DONE` kèm kết quả từ chối không mở được `T-BK`; điều này ngăn phát hành giải thích “đã hoàn” khi chỉ mới duyệt hoàn.
3. **Tách `READY` khỏi phiên hiện diện:** `T-BK` được ghi nhận đủ điều kiện ngay M2 nhưng chưa gọi khi `T-BS` còn phục vụ; không mất dấu thời gian chờ và không gọi xung đột.
4. **Tách quyền điều phối khỏi quyền dữ liệu và tài chính:** nhân viên không thể hợp thức hóa thiếu quyền nhận bản sao bằng cách đóng phiếu, hoặc coi thao tác đóng phiếu là giao dịch chi tiền.

**Nhánh ngoại lệ để nghiệm thu:** nếu `AUTH-072` bị thu hồi tại M3 trước khi bản sao được bàn giao, `T-BS` đang `SERVING` phải vào `PAUSED`, không tạo nhật ký bàn giao thành công. Người có quyền xác minh phần đã thực hiện và kết thúc/tạm dừng phiên có kiểm soát; `T-BK` chỉ được gọi khi không còn phiên xung đột và điều kiện riêng vẫn đủ. Các giao dịch 580.000 đồng thu, 400.000 đồng hoàn và 420.000 đồng phải thu bảo hiểm không bị thay đổi bởi việc ngừng bàn giao tài liệu. Nếu quyền chưa được khôi phục, không thể báo “cả bốn đầu việc DONE” như nhánh thành công.

## 9. Ngoại lệ cần phân tích trước khi vận hành

### 9.1. Quyền nhận tài liệu bị thu hồi khi đang chờ

Nếu `AUTH-072` bị thu hồi trước khi bắt đầu bàn giao, `T-BS` không còn đủ điều kiện. Thu hồi lời gọi nếu có, giải phóng phiên chưa bắt đầu theo quy tắc và chuyển `BLOCKED` với lý do không hiển thị công khai. Không hủy các việc tài chính không phụ thuộc quyền nhận tài liệu.

Nếu đã `SERVING`, nhân viên cần dừng thao tác bàn giao hành chính, lưu phần đã thực hiện, đánh dấu `PAUSED` và chuyển đúng đầu mối xác minh. Không tiếp tục chỉ vì lúc lấy số quyền từng hợp lệ. Nếu tài liệu đã được bàn giao, không sửa lịch sử thành “chưa bàn giao”; ghi nhận sự kiện và xử lý theo quy trình sự cố được phê duyệt.

### 9.2. Có phiên bản kết quả mới trước khi bàn giao

Giả sử yêu cầu ban đầu tham chiếu `RES-A/v2`, nhưng trước lúc bàn giao có thông báo `v3` đã được phê duyệt thay thế. Hệ thống cần đánh dấu bằng chứng phiên bản cần kiểm tra lại, không âm thầm giao bản cũ và cũng không tự mở quyền đối với bản mới. Nhân viên có quyền xác minh lại phiên bản được phép cấp và phạm vi yêu cầu, lưu liên kết từ lựa chọn cũ tới lựa chọn mới. Mọi bản đã cấp trước đó vẫn có lịch sử riêng.

### 9.3. Khoản hoàn bị từ chối hoặc đang chờ xử lý

Nếu đề nghị hoàn bị từ chối, `T-HT` có thể kết thúc với kết quả từ chối có chứng từ, nhưng điều kiện “hoàn thành công 400.000 đồng” của `T-BK` chưa đạt. Không tự mở `T-BK` chỉ vì `T-HT=DONE`. Cần đầu mối tài chính quyết định bảng kê/kịch bản giải thích khác, điều chỉnh phụ thuộc có phê duyệt hoặc mở một đầu việc xử lý ngoại lệ hợp lệ.

Nếu giao dịch trả về “đang xử lý”, giữ trạng thái chờ bằng chứng, tránh gửi lại lệnh hoàn không có khóa chống lặp. Điều phối viên có thể theo dõi và báo đầu mối, không xác nhận thay ngân quỹ.

### 9.4. Hủy một đầu việc nhưng không hủy cả lượt

Người bệnh rút yêu cầu nhận bản sao thì chỉ `T-BS` được xem xét hủy theo thẩm quyền. Việc hủy này không xóa tài liệu, không hủy `SR-A`, không hoàn thêm phí và không làm mất `T-BK`. Ngược lại, hủy một yêu cầu dịch vụ cần đánh giá những đầu việc liên quan dựa trên quan hệ đối tượng cụ thể, không quét hủy mọi phiếu cùng người bệnh.

### 9.5. Hai hồ sơ bị gộp sau phê duyệt

Sau quyết định gộp hồ sơ trùng có người phê duyệt, giữ mã lượt và lịch sử trước gộp. Xác định các phiếu đang mở có trùng mục tiêu nghiệp vụ thật hay không. Hai phiếu cùng loại nhưng khác yêu cầu dịch vụ vẫn có thể hợp lệ. Khi xác nhận trùng thật, hủy phiếu dư có lý do và tham chiếu phiếu giữ lại; không xóa dấu vết, không gộp cả hai giao dịch thu/hoàn thành một số tổng không truy ngược được.

### 9.6. Người bệnh rời khu vực rồi quay lại

Ghi nhận thay đổi hiện diện mà không giả định mọi đầu việc đã bị từ chối. Các việc xử lý hồ sơ có thể tiếp tục nếu quyền và điều kiện còn hiệu lực. Việc cần có mặt ngừng khả năng gọi. Khi người bệnh quay lại, xác minh hiện diện, đánh giá lại điều kiện và áp dụng chính sách tiếp tục đã công bố; không tự tạo lượt, phiếu hoặc khoản phí mới chỉ để gọi lại.

### 9.7. Sự kiện đến sai thứ tự

Thông báo “phiên bản cũ đã đủ điều kiện” đến sau thông báo thu hồi không được khôi phục quyền đã mất. Mỗi cập nhật phải xét phiên bản nguồn hoặc mốc hiệu lực được quản lý, kiểm tra lại trạng thái hiện hành khi nhận việc và khi bàn giao. Sự kiện không giải quyết được phải vào danh sách đối soát, không mặc định cho qua.

## 10. Trao quyền điều phối mà không trao quyền vượt phạm vi

| Vai trò giả lập | Được làm | Không được làm chỉ vì có quyền hàng đợi |
|---|---|---|
| Tiếp nhận | Liên kết lượt đúng, kiểm tra hiện diện, tạo nhu cầu hành chính hợp lệ | Tự gộp hồ sơ, tự sửa nghĩa vụ tài chính |
| Điều phối viên | Xem bức tranh đầu việc, chuyển hàng đợi tương đương, tạm dừng/gọi lại trong phạm vi | Phê duyệt hoàn tiền, sửa kết quả, bỏ qua quyền nhận tài liệu |
| Nhân viên quyền lợi | Xác minh dữ liệu và phát hành kết quả xác minh trong phạm vi được giao | Xác nhận tiền bảo hiểm đã nhận khi chưa có chứng từ |
| Nhân viên tài chính | Xử lý/đối chiếu chứng từ và giao dịch theo phân quyền | Đánh dấu đã chi chỉ từ một phiếu hàng đợi |
| Nhân viên bàn giao tài liệu | Kiểm tra người nhận, quyền và phiên bản được phép bàn giao | Đọc/sửa phần nội dung ngoài phạm vi, cấp bản đã bị thay thế như bản hiện hành |
| Giám sát được phân quyền | Giải quyết tranh chấp điều phối, yêu cầu xác minh, duyệt ngoại lệ hành chính được cho phép | Biến ngoại lệ hành chính thành quyết định ưu tiên lâm sàng |

Một ngoại lệ nên có mã lý do, người thực hiện, người duyệt nếu cần, phạm vi tác động, thời điểm và căn cứ. Với điều kiện bắt buộc như chưa xác minh quyền nhận tài liệu, “đẩy qua hàng đợi” không phải cách hợp thức hóa việc thiếu quyền.

Màn hình điều phối nên chỉ ra **ai đang chịu trách nhiệm xử lý chặn**. Nếu mọi phiếu bị chặn đều gán chung cho “hệ thống”, người bệnh phải tự đi hỏi từng nơi và nhân viên khó biết cần liên hệ ai.

## 11. Bảo vệ riêng tư ở từng bề mặt

- **Màn hình công khai:** mã gọi luân phiên hoặc mã được thiết kế cho hiển thị công khai, quầy đến và thông báo tối thiểu. Không hiển thị tên dịch vụ nhạy cảm, kết quả, phần bảo hiểm chịu hay lý do thu hồi quyền.
- **Màn hình nhân viên:** chỉ dữ liệu cần để thực hiện vai trò. Nhân viên điều phối cần biết “đang chờ xác minh điều kiện”, không mặc nhiên cần đọc tài liệu chuyên môn.
- **Màn hình người bệnh:** danh sách đầu việc của chính lượt mà họ được quyền xem, giải thích việc nào đang chờ và nơi cần đến. Không hiển thị danh sách của người khác.
- **Thông báo gửi ra ngoài:** dùng nội dung tối thiểu và kênh được cho phép; không đưa chi tiết hồ sơ vào lời nhắc chỉ để gọi tới quầy.
- **Nhật ký:** ghi truy cập, thay đổi, chuyển quầy, gọi, xác minh quyền và bàn giao. Không sao chép tràn lan nội dung tài liệu vào trường ghi chú tự do.

Mã xếp hàng là công cụ điều phối, không phải bí mật xác thực. Biết mã `K-BS` không đủ để nhận bản sao `RES-A`. Chia sẻ ảnh bảng hàng đợi cũng có thể tiết lộ mối liên hệ người–quầy nếu bảng chứa thông tin thừa, vì vậy cần xét quyền xem ngay từ thiết kế.

## 12. Đếm và đo đúng đơn vị

### 12.1. Không cộng các hàng đợi để ra số lượt

Tại M0 của tình huống:

```text
Số lượt có đầu việc mở = COUNT DISTINCT encounter_id = 1
Số đầu việc mở = COUNT DISTINCT task_id = 4
Số phiếu hàng đợi hoạt động = 4
Số người hiện diện duy nhất = 1
```

Tổng tải của các hàng đợi là bốn đầu việc, không phải bốn lượt khám. Nếu một người có hai lượt hợp lệ, số người và số lượt cũng không còn bằng nhau. Báo cáo phải ghi rõ đơn vị thay vì dùng nhãn mơ hồ “số bệnh nhân”.

### 12.2. Đặt tên thước đo theo điều thực sự đo

| Thước đo | Cách hiểu | Tránh nhầm |
|---|---|---|
| Thời gian còn thiếu điều kiện | Thời lượng đầu việc ở `BLOCKED` | Không gọi là thời gian nhân viên đã phục vụ |
| Thời gian đủ điều kiện nhưng chờ | Thời lượng ở `READY`, có phân loại lý do chưa gọi | Không quy hết cho quầy nếu người bệnh đang bận nơi khác |
| Thời gian phục vụ thực | Tổng các đoạn `SERVING`, loại trừ `PAUSED` theo định nghĩa đã chọn | Không lấy từ lúc phát số đến lúc đóng phiếu |
| Thời gian đầu việc | Từ tạo đầu việc đến trạng thái kết thúc | Không coi là thời gian toàn bộ lượt |
| Khoảng thời gian hành chính của lượt | Từ mốc mở đầu việc đầu tiên tới mốc kết thúc đầu việc cuối cùng trong phạm vi đo | Không cộng thời gian các nhánh song song |
| Số lần gọi xung đột bị chặn | Số yêu cầu gọi không lấy được phiên vì đang có phiên khác | Không coi là số người bị phục vụ hai nơi thực tế |
| Số phiếu trùng được ngăn | Số lệnh tạo trùng đã quy về đầu việc hiện có | Không đếm thành đầu việc mới hoàn tất |

Ví dụ hai việc hồ sơ mỗi việc kéo dài 5 phút và chạy đồng thời, trong khi người bệnh được phục vụ trực tiếp 3 phút ở một quầy: không thể cộng 5 + 5 + 3 rồi tuyên bố người bệnh chờ 13 phút. Khoảng thời gian của lượt phải tính theo mốc thực, còn công sức nhân viên có thể cộng theo từng người tham gia nếu báo cáo định nghĩa như vậy.

Nếu một đầu việc vào lại `BLOCKED`, cần cộng các đoạn trạng thái tương ứng thay vì chỉ lấy mốc lần đầu. Báo cáo thời gian nên nêu tập quan sát, chẳng hạn các đầu việc hoàn tất trong ngày, và trình bày riêng việc còn mở để tránh làm mất những trường hợp chờ lâu chưa kết thúc.

### 12.3. Đối soát tối thiểu theo ca vận hành

1. Mỗi đầu việc mở có đúng một phiếu hoạt động hoặc có lý do chưa được phân vào hàng đợi.
2. Không có hai phiên trực tiếp hoạt động cho cùng chủ thể hiện diện trong phạm vi độc quyền đã quy định.
3. Các phiếu `DONE` có đủ bằng chứng và kết quả không bị suy diễn từ trạng thái nguồn.
4. Mỗi `REF-072` hoặc giao dịch khác chỉ xuất hiện một lần trong sổ tiền, dù được nhiều đầu việc tham chiếu.
5. Các đầu việc phụ thuộc vào tài liệu/quyền đã thay đổi được đánh giá lại.
6. Không còn phiếu hiển thị công khai sau khi đã hủy, chuyển mã hoặc kết thúc; lịch sử nội bộ vẫn tồn tại theo chính sách lưu giữ.

## 13. Tiêu chí chấp nhận cho tình huống giả lập

| Mã | Khi kiểm thử | Kết quả chấp nhận |
|---|---|---|
| AC-01 | Tạo bốn đầu việc cho `E-SIM-072` | Có một lượt và bốn nhu cầu được định danh, không tạo lượt thứ hai |
| AC-02 | Hai màn hình tạo lại yêu cầu `COPY-072` cùng vòng | Trả về cùng đầu việc; tối đa một phiếu hoạt động |
| AC-03 | Chỉ `T-QL` đã có `VERIFIED`, hoàn tiền còn chờ | `T-BK` còn bị chặn; nêu rõ thiếu bằng chứng hoàn |
| AC-04 | Mọi điều kiện của `T-BK` đủ nhưng `T-BS=SERVING` | `T-BK=READY`, không phát lời gọi xung đột |
| AC-05 | Hai quầy đồng thời xin phiên hiện diện | Tối đa một quầy được cấp; quầy còn lại không đổi phiếu thành đang gọi |
| AC-06 | Lặp sự kiện xác nhận `REF-072` | Chỉ một khoản hoàn 400.000 đồng, không nhân bản hoàn tất |
| AC-07 | Lệnh kết thúc phiên cũ đến sau khi đã cấp phiên mới | Không giải phóng phiên mới |
| AC-08 | Thu hồi `AUTH-072` trước bàn giao | Không bàn giao; ghi trạng thái và đầu mối xác minh, không chặn việc độc lập |
| AC-09 | Tài liệu `v2` thay thế `v1` | Chỉ bản được phép hiện hành được chọn; truy được lịch sử bản cũ |
| AC-10 | Bốn đầu việc đều đã kết thúc | Báo một lượt trong phạm vi hàng đợi; vẫn báo phải thu bảo hiểm 420.000 đồng nếu chưa nhận |
| AC-11 | Chuyển quầy giải thích bảng kê | Giữ một đầu việc, một phiếu hoạt động và có lịch sử chuyển |
| AC-12 | Nhân viên chỉ có quyền điều phối thử xác nhận hoàn tiền | Bị từ chối; không đổi sổ tiền và không giả tạo bằng chứng hoàn |

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Lưu một hàng đợi duy nhất trên lượt | Mất dấu việc đang chạy song song | Mô hình một lượt–nhiều đầu việc–phiếu phân công hiện hành |
| Tạo lượt mới ở mỗi quầy | Thống kê trùng, dễ tạo phí trùng | Giữ mã lượt, định danh mục tiêu đầu việc |
| Hễ `READY` là phát lời gọi | Người bệnh bị gọi hai nơi | Kiểm tra hiện diện và nguồn lực, giữ phiên thành công rồi mới phát lời gọi |
| Chờ tất cả đầu việc xong mới làm việc bất kỳ | Tạo chuỗi nối tiếp không cần thiết | Chỉ nối phụ thuộc có bằng chứng; cho `T-QL`, `T-HT` xử lý hồ sơ song song với việc bàn giao hợp lệ |
| Hủy một phiếu là hủy mọi phiếu | Mất các việc độc lập và nghĩa vụ còn tồn tại | Tính tác động trên quan hệ đối tượng, có quyết định riêng |
| Dùng `DONE` làm bằng chứng tiền đã trả | Sai công nợ, có thể hoàn hai lần | Đọc giao dịch tài chính và trạng thái xác nhận thực |
| Bỏ khóa khi máy quầy mất mạng | Có thể gọi trùng lúc người bệnh còn đang phục vụ | Xác minh phiên đang phục vụ trước khi cấp lại |
| Nhân viên điều phối xem toàn bộ hồ sơ | Lộ dữ liệu không cần cho nhiệm vụ | Chỉ cho xem trạng thái, lý do chặn tối thiểu và đầu mối; chỉ vai trò bàn giao hợp lệ mới được đọc tài liệu trong phạm vi quyền |
| Xóa phiếu trùng hoặc phiên bản cũ | Mất dấu nguyên nhân và lịch sử | Hủy có tham chiếu, giữ dấu vết được phép lưu |
| Cộng số phiếu để ra số lượt hoặc cộng mọi thời lượng | Báo cáo sai tải và trải nghiệm | Đếm lượt bằng `COUNT DISTINCT encounter_id`; đo khoảng thời gian lượt theo mốc đầu–cuối, không cộng nhánh song song |

## Bài thực hành

Năm bài là năm nhánh độc lập; mỗi bài bắt đầu từ dữ kiện được nêu và các số tiền cố định của ví dụ hoàn chỉnh, không kế thừa kết quả bài trước. Đầu ra là bảng trạng thái/đối soát, bộ khóa, quy tắc quyền hoặc kịch bản kiểm thử theo yêu cầu từng bài; không cần hệ thống thật.

### Bài 1. Chụp đúng trạng thái

Tại một mốc quan sát của `E-SIM-072`, `T-QL=DONE` với `VERIFIED`, `T-HT=SERVING` nhưng chưa có giao dịch hoàn thành công, `T-BS=SERVING` và có phiên hiện diện hợp lệ. Hãy ghi trạng thái của `T-BK`, số lượt có đầu việc mở, số đầu việc mở, số phiên trực tiếp và lý do `T-BK` chưa được gọi.

### Bài 2. Phân tích hai lệnh trùng

Hai nhân viên đồng thời gửi hai `command_id` khác nhau để tạo yêu cầu sao tài liệu cùng `COPY-072`, cùng lượt và cùng vòng nghiệp vụ. Sau đó hệ thống gửi lặp một sự kiện `REF-072` thành công. Nêu khóa nào ngăn trùng nhu cầu và khóa nào ngăn xử lý lặp sự kiện. Giải thích vì sao chỉ dùng `command_id` là chưa đủ.

### Bài 3. Xử lý phiên bản và quyền

`T-BS` đang ở `READY`, tham chiếu `RES-A/v2`. Trước khi được gọi, xuất hiện `v3` đã được phê duyệt thay thế, nhưng quyền nhận bản mới chưa được xác minh. Viết các thay đổi trạng thái, thông tin được hiển thị cho từng vai trò và bằng chứng cần có trước khi tiếp tục. Không giả định rằng quyền với bản cũ tự áp dụng cho mọi bản mới.

### Bài 4. Đối soát khi khoản hoàn còn treo

Giữ nguyên số tiền của tình huống chính nhưng `REF-072` đang xử lý, chưa thành công. Hãy trình bày phí ròng, phần mỗi bên chịu, tiền đã nhận từ người bệnh, nghĩa vụ phải hoàn, tiền bảo hiểm đã nhận và phải thu bảo hiểm. Nêu trường nào không được đổi thành “đã hoàn” và điều kiện của `T-BK` còn thiếu.

### Bài 5. Viết kiểm thử tranh chấp

Giả định `T-BK` và `T-BS` đều `READY`, đủ bằng chứng hiện hành và có nhân viên đúng quyền sẵn sàng. Hai quầy cùng thấy người bệnh rảnh và cùng xin gọi. Viết một kịch bản gồm trạng thái ban đầu, hai lệnh đồng thời, kết quả của mỗi lệnh, số phiên hợp lệ và bằng chứng nhật ký. Bổ sung tình huống lệnh kết thúc phiên cũ đến muộn sau khi một phiên mới đã được cấp.

<details>
<summary>Gợi ý tự đối chiếu bài tập</summary>

1. `T-BK=BLOCKED` vì chưa có bằng chứng hoàn thành công và chưa đủ căn cứ chốt bảng kê tương ứng. Có một lượt với ba đầu việc mở (`T-HT`, `T-BS`, `T-BK`), một phiên trực tiếp ở `T-BS`. Việc người bệnh đang bận là một ràng buộc hiện diện bổ sung, không thay cho lý do thiếu điều kiện nghiệp vụ.
2. Khóa nhu cầu gồm lượt, loại thao tác, đối tượng nghiệp vụ `COPY-072` và vòng xử lý. Hai mã lệnh khác nhau vẫn phải quy về một đầu việc. Sự kiện hoàn lặp được nhận biết bằng định danh sự kiện/giao dịch và quy tắc một giao dịch chỉ ghi một lần; không dùng số phiếu hàng đợi làm khóa giao dịch tiền.
3. Chặn khả năng bàn giao, đánh dấu điều kiện phiên bản/quyền cần xác minh; `T-BS` chuyển `BLOCKED` nếu chưa bắt đầu. Vai trò bàn giao được phân quyền thấy lý do và liên kết phiên bản; điều phối viên chỉ thấy trạng thái chặn, đầu mối xác minh và thông tin tối thiểu. Bề mặt công khai không hiện mã tài liệu hoặc lý do thu hồi; nhân viên tài chính không có thêm quyền đọc tài liệu chỉ vì phụ trách tiền. Trước khi tiếp tục phải xác minh quyền đối với tài liệu được phép cấp, lựa chọn phiên bản mới được phê duyệt và lưu lịch sử thay đổi tham chiếu. Không xóa `v2` hoặc lịch sử bản đã bàn giao.
4. Phí ròng 600.000 đồng; người bệnh chịu 180.000 đồng; bảo hiểm chịu 420.000 đồng. Đã nhận người bệnh 580.000 đồng, phải hoàn 400.000 đồng, đã hoàn 0 đồng trong giả định bài tập. Đã nhận bảo hiểm 0 đồng, phải thu bảo hiểm 420.000 đồng. `T-BK` chưa đạt điều kiện hoàn tiền thành công; không ghi 180.000 đồng là tiền ròng đã nhận sau hoàn thực tế khi khoản hoàn chưa phát sinh thành công.
5. Chỉ một lệnh được giữ phiên và chuyển phiếu tương ứng sang `CALLED`; lệnh còn lại bị từ chối do xung đột, không phát lời gọi. Nhật ký có mã lệnh, mã phiên, phiên bản và kết quả. Khi kết thúc, chỉ mã phiên hiện hành được giải phóng. Lệnh mang mã phiên cũ phải bị bỏ qua an toàn hoặc báo lỗi thời, không tác động phiên mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một người trong bốn hàng đợi không đồng nghĩa bốn lượt khám?
2. Đầu việc `READY` nhưng người bệnh đang được phục vụ ở quầy khác có cần đổi thành `BLOCKED` không?
3. Một đầu việc nguồn `DONE` có luôn mở được việc phụ thuộc không?
4. Vì sao điều phối viên không được tự ghi giao dịch hoàn tiền khi đóng phiếu?
5. Điều gì phải kiểm tra lại giữa thời điểm lấy số và thời điểm bàn giao tài liệu?
6. Vì sao không cộng thời gian các nhánh song song để đo thời gian của lượt?

<details>
<summary>Đáp án ngắn</summary>

1. Hàng đợi chứa đầu việc/phiếu gắn cùng mã lượt; số lượt phải đếm mã lượt duy nhất.
2. Không trong mô hình này. Điều kiện nghiệp vụ vẫn đủ; khả năng gọi bị hạn chế bởi hiện diện. Chỉ chuyển `BLOCKED` khi mất điều kiện nghiệp vụ.
3. Không. Cần kết quả đúng và bằng chứng còn hiệu lực, chẳng hạn `VERIFIED` hoặc giao dịch hoàn thành công thay vì kết luận từ chối.
4. Quyền điều phối và quyền tài chính khác nhau; trạng thái phiếu không phải chứng từ chi tiền. Tự suy diễn có thể tạo sai hoặc trùng nghĩa vụ/giao dịch.
5. Danh tính người nhận, phạm vi quyền, hiệu lực quyền, phiên bản được phép bàn giao và các thay đổi liên quan.
6. Các khoảng có thể chồng lấn; thời gian trải qua của lượt được đo theo mốc thực, còn tổng công sức của nhân viên là một thước đo khác.

</details>

## Checklist nghiệm thu

- [ ] Một lượt có thể có nhiều đầu việc mà không nhân bản lượt hoặc dịch vụ.
- [ ] Mỗi đầu việc có đối tượng nghiệp vụ và vòng xử lý rõ ràng; tạo lại không sinh trùng.
- [ ] Mỗi đầu việc mở có tối đa một phiếu hoạt động, chuyển quầy giữ được lịch sử.
- [ ] Phụ thuộc chỉ rõ điều kiện, kết quả và bằng chứng; không biến thành chỉ dẫn chăm sóc.
- [ ] Tách đủ điều kiện nghiệp vụ, hiện diện và nguồn lực.
- [ ] Chỉ một phiên trực tiếp cho một chủ thể trong phạm vi độc quyền; thao tác cũ không phá phiên mới.
- [ ] Việc hồ sơ có thể chạy song song nếu đúng quyền, không giữ người bệnh chờ vô ích.
- [ ] Quyền điều phối không bao hàm quyền gộp hồ sơ, sửa kết quả hoặc phê duyệt tiền.
- [ ] Hủy, thu hồi quyền và thay phiên bản chỉ tác động các việc liên quan đã xác định.
- [ ] Mỗi khoản thu/hoàn có giao dịch riêng, không nhân lên theo số hàng đợi tham chiếu.
- [ ] Báo cáo phân biệt người, lượt, đầu việc, phiếu, phiên và khoản tiền.
- [ ] Công khai tối thiểu thông tin; lưu lịch sử đủ để đối soát theo quyền.

**Kết luận:** Hãy điều phối theo đầu việc và căn cứ, không điều phối bằng cách sao chép lượt khám. Nhiều hàng đợi chỉ tạo nhiều nhu cầu cần theo dõi; không làm thay đổi danh tính lượt, không tự phát sinh tiền và không trao thêm quyền truy cập. Tính nhất quán nằm ở bốn điểm: không trùng mục tiêu, không gọi xung đột, không bỏ qua phụ thuộc và đối chiếu được mọi bằng chứng kết thúc.

## Tài liệu tham khảo

Các trang đặc tả chính thức sau được dùng để đối chiếu khái niệm. Chúng không quy định sơ đồ hàng đợi, số tiền, điều kiện hoàn hoặc chính sách độc quyền hiện diện của tình huống giả lập này.

1. [HL7 FHIR R4 — Task: Scope, Background and Boundaries](https://hl7.org/fhir/R4/task.html). Tra cứu cách mô tả đầu việc, hàng đợi công việc, người nhận xử lý, trạng thái, đầu vào và đầu ra; đối chiếu việc không đồng nhất một đầu việc với yêu cầu dịch vụ.
2. [HL7 FHIR R4 — Encounter: Scope and Boundaries](https://hl7.org/fhir/R4/encounter.html). Tra cứu ngữ cảnh lượt, sự khác biệt với lịch hẹn và sự biến thiên của quy tắc xác định lượt theo tổ chức; không suy ra mỗi quầy là một lượt mới.
3. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html). Tra cứu phân biệt xác thực, kiểm soát truy cập và nhật ký; hỗ trợ rà soát quyền riêng ở màn hình nhân viên, người nhận tài liệu và bề mặt công khai.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra cứu ghi nhận sự kiện truy cập, quyết định quyền, chủ thể và kết quả thao tác; đối chiếu yêu cầu truy vết bàn giao và bảo vệ nhật ký, không dùng nhật ký thay cho chứng từ tài chính.
