# Quản lý yêu cầu giải trình và bổ sung hồ sơ theo thời hạn xử lý

> **Trọng tâm:** Thiết kế hàng đợi công việc nội bộ để biết yêu cầu nào đang thiếu gì, ai đang phụ trách, phiên bản nào được kiểm tra và còn bao nhiêu nhịp xử lý. Hoàn tất hàng đợi chỉ có nghĩa là hoàn tất kiểm tra nội bộ trong mô phỏng, không có nghĩa là đã gửi hồ sơ, được bên bảo hiểm chấp thuận hay phát sinh một giao dịch tiền.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt đối tượng đang được đối soát với yêu cầu công việc nội bộ phát sinh quanh đối tượng đó.
2. Mô hình hóa một yêu cầu có nhiều mục cần làm rõ, mỗi mục có người phụ trách, phiên bản và tham chiếu bằng chứng riêng.
3. Tính đúng trạng thái thời gian tại nhịp đích, sau nhịp đích và sau khi hoàn tất, theo các quy ước giả lập đã nêu.
4. Thiết kế điều kiện chuyển trạng thái để không hoàn tất nhầm khi còn mục bắt buộc chưa được kiểm tra hoặc đã thay phiên bản.
5. Kiểm thử tác động của sự kiện đặt trùng lịch, liên kết hồ sơ trùng, thay đổi dịch vụ và thay phiên bản kết quả mà không thực hiện các nghiệp vụ đó trong hàng đợi.
6. Chỉ ra dữ liệu, thao tác và chỉ số mà từng vai trò nội bộ được xem trong phạm vi đã được cấp.

Toàn bộ mã định danh, trạng thái và nhịp thời gian trong bài đều là dữ liệu giả lập. `t0`, `t1`, … là các nhịp tương đối của một đồng hồ bài tập, không quy đổi sang ngày, giờ, lịch làm việc hoặc hạn thực tế. Các mốc đích chỉ là quy ước để kiểm thử phần mềm. Không dùng chúng làm thời hạn áp dụng cho cơ sở y tế hoặc đơn vị bảo hiểm.

Bài học chỉ quản lý yêu cầu theo dõi nội bộ. Bằng chứng được biểu diễn bằng mã tham chiếu mờ, chẳng hạn `EVR-7Q1`, không có tệp đính kèm, đường dẫn tải xuống hoặc nội dung hồ sơ. Không soạn hay gửi văn bản giải trình ra ngoài, không nộp hồ sơ và không liên hệ bên chi trả. Bài không xác định quyền lợi bảo hiểm, điều kiện hưởng, trách nhiệm thanh toán, giao dịch thực tế hoặc nội dung chuyên môn lâm sàng.

## Yêu cầu nội bộ không phải là hồ sơ người bệnh

Trong luồng vận hành cơ sở y tế, đặt lịch, tiếp nhận lượt khám, ghi nhận dịch vụ, trả kết quả và đối soát có các đối tượng khác nhau. Một sai lệch trong đối soát có thể cần kiểm tra quan hệ giữa chúng; không vì vậy mà gom chúng thành một “bộ hồ sơ” không phân biệt.

| Đối tượng | Vai trò trong bài | Không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Được nhận diện qua mã tham chiếu giả lập của nguồn | Hai hồ sơ gần giống nhau chắc chắn là một người |
| Lịch hẹn | Tham chiếu đến kế hoạch tiếp nhận | Hai lịch hẹn đồng nghĩa hai lượt khám đã diễn ra |
| Lượt khám | Đối tượng vận hành gắn với một lần tiếp nhận đã được nguồn ghi nhận | Một yêu cầu đối soát là một lượt khám mới |
| Chỉ định dịch vụ | Tham chiếu của đối tượng dịch vụ cần kiểm tra quan hệ | Có chỉ định nghĩa là dịch vụ đã hoàn tất hoặc đã được thu tiền |
| Kết quả | Có định danh và phiên bản nguồn riêng | Phiên bản mới được phép ghi đè dấu vết của phiên bản trước |
| Dòng đối soát | Điểm nối đến tập tham chiếu cần rà soát | Dòng đối soát tự quyết định phần viện phí của từng bên |
| Yêu cầu theo dõi nội bộ | Công việc phát sinh để rà soát một vấn đề cụ thể | Đóng yêu cầu nghĩa là đã được một bên bên ngoài chấp thuận |

Ví dụ, `RFI-INT-051` liên quan dòng đối soát `REC-L-051`, nhưng không thay thế dòng đó. Dòng này có thể trỏ đến lượt khám `ENC-X51` và chỉ định `ORD-X51`. Hàng đợi chỉ giữ các mã cần thiết để định tuyến công việc; không sao chép thông tin định danh người bệnh hoặc nội dung kết quả.

Để không trộn phần viện phí của các bên, bài dùng `allocation_snapshot_ref`: mã tham chiếu chỉ đọc đến ảnh chụp phân bổ giả lập đã được nguồn khác quản lý. Các bên trong ảnh chụp có mã vai trò riêng, không bị gộp thành một bên chỉ vì cùng yêu cầu nội bộ. Hàng đợi không mở nội dung ảnh chụp, không tính lại số tiền, không thay bên chịu phí và không phát lệnh thu, chi hay hoàn tiền.

### Hai loại mục công việc

- **Mục làm rõ:** cần có tham chiếu xác nhận rằng một điểm không nhất quán đã được nhóm có trách nhiệm kiểm tra nội bộ. Hàng đợi không chứa bản giải trình gửi ra ngoài.
- **Mục bổ sung tham chiếu:** cần bổ sung một mã bằng chứng nội bộ đúng loại và đúng phiên bản nguồn. Đây không phải chức năng tải tài liệu lên.

Hai loại dùng chung cơ chế người phụ trách, nhịp đích và kiểm tra phiên bản. Một mục có thể đã có mã bằng chứng nhưng vẫn chưa đạt điều kiện hoàn tất vì mã đó gắn với phiên bản cũ.

## Mô hình thông tin của hàng đợi

### Yêu cầu cha và mục con

Một yêu cầu có một hoặc nhiều mục con. Không tạo nhiều yêu cầu cha chỉ để phân công các mục cho nhiều nhóm, nếu chúng vẫn thuộc cùng phạm vi rà soát đã đăng ký.

| Nhóm dữ liệu | Trường mẫu | Ý nghĩa và kiểm soát |
|---|---|---|
| Nhận diện | `request_id`, `trigger_ref` | Mã công việc và mã sự kiện giả lập làm phát sinh công việc |
| Phạm vi | `reconciliation_line_ref`, `source_set_ref` | Dòng đối soát và ảnh chụp tập tham chiếu nguồn |
| Phân bổ liên quan | `allocation_snapshot_ref` | Liên kết chỉ đọc; không phải giá trị tính tiền |
| Phụ trách | `owner_team`, `owner_id`, `reviewer_id` | Tách người làm và người kiểm tra |
| Thời gian giả lập | `created_tick`, `due_tick` | Mốc tạo và mốc đích tương đối |
| Trạng thái | `workflow_state`, `revision` | Trạng thái nghiệp vụ và phiên bản yêu cầu |
| Mục con | `item_id`, `required`, `item_state` | Những việc phải hoàn tất trước khi đóng |
| Bằng chứng | `evidence_ref`, `evidence_binding_revision` | Mã mờ và phiên bản liên kết được kiểm tra |
| Chờ xử lý | `blocked_reason_code`, `next_owner` | Nêu rõ đang chờ ai bên trong, không ghi “đang chờ” chung chung |
| Kết thúc | `completed_tick`, `completion_source_set_ref` | Cố định điều kiện và phiên bản tại lúc hoàn tất |
| Truy vết | `previous_request_ref`, `audit_event_ref` | Quan hệ tiếp nối và sự kiện kiểm toán nội bộ |

`source_set_ref` là một ảnh chụp các liên kết, không chứa nội dung hồ sơ. Nhờ vậy, lần kiểm tra có thể nêu chính xác nó áp dụng cho tập tham chiếu nào. Mã nguồn mới không được lặng lẽ thay vào một lần kiểm tra cũ.

### Hợp đồng dữ liệu cho từng mục con

Một mục bắt buộc cần có tối thiểu:

```text
item_id: IT-051-C
item_kind: SUPPLEMENT_REFERENCE
required: true
owner_team: TEAM-C
expected_evidence_kind: INTERNAL_CHECK_REFERENCE
item_state: IN_PROGRESS
source_set_ref: SSET-051-V1
evidence_ref: null
evidence_binding_revision: 0
checked_binding_revision: null
```

Khi tham chiếu `EVR-7Q1` được gắn vào, `evidence_binding_revision` tăng lên `1`. Nếu sau đó đổi sang `EVR-8K2`, phiên bản liên kết tăng lên `2`. Lần kiểm tra cho phiên bản `1` không còn đủ để đánh dấu mục hiện tại là đạt.

`expected_evidence_kind` là nhãn phân loại nội bộ, không mô tả nội dung tài liệu. Người học không được suy đoán mã mờ đang trỏ tới thông tin gì. Bài tập chỉ cung cấp các thuộc tính như loại, phạm vi và trạng thái sẵn sàng qua dữ liệu mô phỏng.

### Không dồn mọi thay đổi vào ghi chú tự do

Các thay đổi cần dùng sự kiện có cấu trúc:

- `OWNER_ASSIGNED`: giao người phụ trách.
- `REFERENCE_BOUND`: gắn hoặc thay tham chiếu mờ.
- `ITEM_CHECK_PASSED`: kiểm tra đúng phiên bản liên kết.
- `REVIEW_RETURNED`: trả lại công việc với mã nguyên nhân.
- `DUE_TICK_REVISED`: đổi mốc đích của mô phỏng theo quyền nội bộ đã cấu hình.
- `REQUEST_COMPLETED`: hoàn tất kiểm tra nội bộ.
- `SUCCESSOR_OPENED`: mở công việc tiếp nối khi có phiên bản nguồn mới.

Mỗi sự kiện ghi người thực hiện, nhịp ghi nhận, phiên bản trước và sau, mã lý do và liên kết yêu cầu. Không ghi nội dung bằng chứng, dữ liệu lâm sàng hoặc thông tin nhận diện người bệnh vào nhật ký.

## Vòng đời công việc và cổng kiểm tra

```mermaid
stateDiagram-v2
    [*] --> REGISTERED
    REGISTERED --> ASSIGNED: Giao owner và phạm vi
    ASSIGNED --> IN_PROGRESS: Bắt đầu xử lý nội bộ
    IN_PROGRESS --> WAITING_INTERNAL: Chờ nhóm nội bộ
    WAITING_INTERNAL --> IN_PROGRESS: Có sự kiện tiếp tục
    IN_PROGRESS --> READY_FOR_REVIEW: Đủ mục bắt buộc
    READY_FOR_REVIEW --> REWORK: Kiểm tra không đạt
    REWORK --> IN_PROGRESS: Nhận việc làm lại
    READY_FOR_REVIEW --> COMPLETED_INTERNAL: Kiểm tra đúng revision
    REGISTERED --> CANCELLED_INTERNAL: Đăng ký nhầm có lý do
    ASSIGNED --> CANCELLED_INTERNAL: Phát hiện yêu cầu trùng
    IN_PROGRESS --> CANCELLED_INTERNAL: Phạm vi không còn áp dụng
    WAITING_INTERNAL --> CANCELLED_INTERNAL: Có quyết định nội bộ
    REWORK --> CANCELLED_INTERNAL: Có quyết định nội bộ
    READY_FOR_REVIEW --> CANCELLED_INTERNAL: Có quyết định nội bộ
```

`COMPLETED_INTERNAL` và `CANCELLED_INTERNAL` là hai kết thúc khác nhau. Hủy yêu cầu trùng không được tính thành một yêu cầu đã hoàn tất kiểm tra. Không xóa lịch sử của yêu cầu bị hủy.

### Cổng vào `READY_FOR_REVIEW`

Chỉ chuyển trạng thái nếu đồng thời thỏa mãn:

1. Yêu cầu đã có người chịu trách nhiệm chính trong phạm vi nội bộ.
2. Tất cả mục bắt buộc đã được đánh dấu sẵn sàng trên cùng `source_set_ref` hiện hành của yêu cầu.
3. Mỗi mục có đủ metadata của tham chiếu mờ theo loại đã khai báo.
4. Không còn cờ chặn chưa được giải quyết trong mô phỏng.
5. Phiên bản yêu cầu khi ghi lệnh vẫn khớp phiên bản mà người dùng đã xem.

Mục không bắt buộc có thể chưa sẵn sàng; cách xử lý phải được quy ước rõ. Trong bài, mục đó không chặn hoàn tất nhưng trạng thái còn mở của nó phải được lưu trong ảnh chụp hoàn tất, không được tự động đổi sang “đạt”.

### Cổng vào `COMPLETED_INTERNAL`

Người kiểm tra phải khác người phụ trách chính. Trong cấu hình mô phỏng này, người kiểm tra cũng không được là người cập nhật các mục bằng chứng đang kiểm tra. Nếu chưa có người đáp ứng việc tách vai trò, yêu cầu ở lại hàng đợi chờ phân công, không tự duyệt để kịp mốc đích.

Lệnh hoàn tất cần kiểm tra lại:

```text
workflow_state == READY_FOR_REVIEW
expected_request_revision == current_request_revision
reviewer_has_scope == true
reviewer_is_independent == true
all_required_items_ready == true
all_checked_binding_revisions_match == true
checked_source_set_ref == current_source_set_ref
unresolved_block_count == 0
```

Kiểm tra lại ở thời điểm ghi, không chỉ dựa vào việc nút “Hoàn tất” đã sáng trên màn hình. Khi có thay đổi đồng thời, từ chối ghi cũ, tải trạng thái mới và yêu cầu kiểm tra phần đã thay đổi. Đây là xử lý phiên bản, không phải quyết định về khả năng được chi trả.

## Thời hạn xử lý trong mô phỏng

### Một đồng hồ, ba chỉ báo thời gian

Dùng đồng hồ nhịp tăng đơn điệu của hệ thống bài tập. `recorded_tick` do hệ thống mô phỏng ghi nhận, không lấy từ đồng hồ trên máy người thao tác. Nếu cần lưu thời điểm được kể lại trong một sự kiện, đó chỉ là metadata bổ sung, không được tự làm lùi đồng hồ hàng đợi.

Với yêu cầu đang mở, đặt `t` là nhịp hiện tại và `d` là nhịp đích:

```text
remaining_ticks = max(d - t, 0)
overdue_ticks   = max(t - d, 0)
is_overdue     = (t > d)
is_at_target   = (t == d)
```

Quy ước biên của bài:

- Tại `t = d`, yêu cầu ở đúng mốc đích, chưa bị gắn nhãn quá mốc.
- Tại `t > d`, yêu cầu chưa kết thúc bị gắn nhãn quá mốc.
- Với yêu cầu hoàn tất, kết quả đúng mốc hay sau mốc dựa trên `completed_tick`, không tiếp tục tăng theo thời gian hiện tại.
- Yêu cầu bị hủy có chỉ số hủy riêng, không được nhập chung vào kết quả hoàn tất đúng mốc.

Ví dụ `due_tick = 12`: hoàn tất tại `t12` là trong mốc của mô phỏng; hoàn tất tại `t13` là sau mốc một nhịp. Cần hiển thị “đúng mốc” riêng với “còn dư một nhịp”, vì cả hai đều chưa quá mốc nhưng mức độ gấp khác nhau.

### Chờ nhóm nội bộ không tự dừng đồng hồ

Trong bài này, `WAITING_INTERNAL` không tạm dừng nhịp đích. Nó trả lời “đang chờ ai”, không trả lời “được miễn tính thời gian”. Chuyển sang trạng thái này phải có:

- Mã lý do chờ.
- Nhóm hoặc người nội bộ đang được giao tiếp theo.
- Nhịp dự kiến rà soát lại, không vượt ra ngoài cách định nghĩa đồng hồ bài tập.
- Sự kiện lưu vết và phiên bản yêu cầu mới.

Không có trạng thái “chờ bên bảo hiểm” trong mô phỏng này. Không phát sinh việc gửi nhắc, yêu cầu phản hồi hay trao đổi với bên ngoài.

### Cảnh báo và thay mốc đích là hai chức năng khác nhau

Ví dụ một yêu cầu tạo ở `t0`, đích `t12`, mốc cảnh báo nội bộ `t8`. Đến `t8`, hệ thống đưa một tín hiệu vào hàng đợi điều phối nội bộ. Tín hiệu không phải thư, không phải thông báo cho bên chi trả và không tự chuyển yêu cầu sang hoàn tất.

Nếu một vai trò nội bộ có quyền đổi `due_tick`, lệnh đổi mốc phải lưu giá trị trước, sau, lý do, người đổi và revision. Ví dụ đổi từ `t12` sang `t14` chỉ là sửa tham số bài tập, không phải gia hạn một hạn thực tế. Báo cáo phải giữ cả mốc gốc và mốc hiện hành; không xóa dấu vết mốc đã bị vượt trước khi sửa.

Một sự kiện làm việc không tự đổi `due_tick`. Bổ sung tham chiếu, giao lại người làm hoặc nhận công việc làm lại đều giữ mốc cũ nếu không có sự kiện đổi mốc riêng được phép.

## Hàng đợi và cách phân công

### Lọc phạm vi trước khi xếp thứ tự

Danh sách phải lọc theo phạm vi truy cập trước khi tính tổng, sắp thứ tự hoặc trả về chỉ số. Người không có phạm vi không được thấy cả dòng ẩn, số lượng dòng ẩn hay tên nhóm phụ trách của chúng.

Trong phạm vi được xem, một thứ tự giả lập có thể là:

1. Yêu cầu đang mở và đã quá mốc.
2. Yêu cầu đang mở tại mốc đích hoặc gần mốc hơn.
3. Với cùng mốc đích, yêu cầu có cờ chặn cần điều phối.
4. Nếu vẫn bằng nhau, dùng `created_tick`, rồi `request_id` để thứ tự ổn định.

Không ưu tiên theo thông tin lâm sàng hoặc số tiền trong bài này. Một cờ chặn không tự cấp thêm quyền truy cập và không bỏ qua cổng kiểm tra.

### Ví dụ ảnh chụp tại `t10`

Tất cả các dòng dưới đây đều nằm trong cùng phạm vi truy cập giả lập:

| Yêu cầu | Đích | Trạng thái | Tình trạng tại `t10` | Việc nội bộ tiếp theo |
|---|---:|---|---|---|
| `RFI-INT-052` | `t9` | `WAITING_INTERNAL` | Quá mốc 1 nhịp | Điều phối lại mục đang chờ `TEAM-B` |
| `RFI-INT-053` | `t10` | `READY_FOR_REVIEW` | Đúng mốc, còn 0 nhịp | Giao người kiểm tra độc lập |
| `RFI-INT-051` | `t12` | `REWORK` | Còn 2 nhịp | Kiểm tra lại mục C trên liên kết mới |
| `RFI-INT-054` | `t14` | `IN_PROGRESS` | Còn 4 nhịp | Tiếp tục các mục đã phân công |

Đọc hàng đợi theo “hành động tiếp theo”, không chỉ theo màu trạng thái. Với `RFI-INT-052`, đổi người phụ trách có thể là bước điều phối phù hợp trong mô phỏng, nhưng không làm cho thời gian quá mốc trở về không.

Để tránh hai người cùng nhận việc, thao tác nhận cần kiểm tra owner và revision hiện tại. Một lệnh lặp do tải lại màn hình phải trả về kết quả nhận việc đã có, không tạo thêm nhiệm vụ giống hệt.

## Sản phẩm mẫu: ba mục, một lần trả lại

### Dữ kiện đủ để theo dõi

Yêu cầu `RFI-INT-051` được tạo tại `t0`, có `due_tick = 12`, `warning_tick = 8`, và không đổi mốc trong tình huống. Nó gắn với:

```text
reconciliation_line_ref: REC-L-051
source_set_ref: SSET-051-V1
allocation_snapshot_ref: ALLOC-051-V1
owner_id: OP-A
reviewer_id: RV-B
```

`OP-A` và `RV-B` là hai tài khoản giả lập độc lập. Các nhóm xử lý mục con là `TEAM-A`, `TEAM-B`, `TEAM-C`. Không có thông tin nhận diện người bệnh, số tiền hoặc nội dung tài liệu.

Ba mục đều bắt buộc:

| Mục | Loại công việc | Nhóm phụ trách | Điều kiện sẵn sàng giả lập |
|---|---|---|---|
| A | Làm rõ quan hệ mã lượt khám | `TEAM-A` | Có tham chiếu đúng phạm vi `SSET-051-V1`, phiên bản liên kết đã được kiểm tra |
| B | Kiểm tra liên kết chỉ định với dòng đối soát | `TEAM-B` | Metadata phân loại khớp, không còn cờ liên kết thiếu |
| C | Bổ sung tham chiếu kiểm tra phiên bản nguồn | `TEAM-C` | Có mã mờ hiện hành và lần kiểm tra khớp phiên bản liên kết |

Các điều kiện này là quy ước dữ liệu bài tập, không yêu cầu người học đọc hồ sơ hoặc đánh giá dịch vụ y tế.

### Chuỗi sự kiện

| Nhịp | Sự kiện | Kết quả mong đợi |
|---|---|---|
| `t0` | Đăng ký `RFI-INT-051` | `REGISTERED`, ba mục chưa sẵn sàng |
| `t1` | Giao `OP-A`, phân nhóm mục A/B/C | `ASSIGNED`; có một owner chính |
| `t2` | Bắt đầu công việc | `IN_PROGRESS` |
| `t4` | A sẵn sàng với `EVR-A11`, liên kết revision 1 | A được kiểm tra ở revision 1 |
| `t6` | B sẵn sàng với `EVR-B21`, liên kết revision 1 | B được kiểm tra ở revision 1 |
| `t7` | C ở trạng thái chờ `TEAM-C` | Yêu cầu `WAITING_INTERNAL`, đích vẫn `t12` |
| `t8` | Chạm mốc cảnh báo nội bộ | Có một tín hiệu điều phối; không đổi đích |
| `t9` | C gắn `EVR-C31`, liên kết revision 1; ba mục được rà soát | Trở lại `IN_PROGRESS`, rồi chuyển `READY_FOR_REVIEW` qua cổng kiểm tra |
| `t10` | `EVR-C31` bị thay bằng `EVR-C32`, liên kết revision 2 trước khi hoàn tất | Kiểm tra cũ cho C không còn khớp; trả lại `REWORK` với mã `BINDING_CHANGED` |
| `t11` | C được kiểm tra lại ở revision 2; kiểm tra lại toàn bộ cổng vào | Trở lại `IN_PROGRESS`, rồi có thể chuyển lại `READY_FOR_REVIEW` |
| `t12` | `RV-B` hoàn tất trên request revision hiện hành và đúng tập nguồn | `COMPLETED_INTERNAL`, `completed_tick = 12` |

Trong chuỗi này, tỉ lệ có mã tham chiếu tại `t10` vẫn là 3/3, nhưng số mục được kiểm tra đúng phiên bản hiện hành chỉ là 2/3. Nếu giao diện chỉ hiển thị “đã có đủ ba tài liệu”, nó sẽ che mất lý do chưa thể hoàn tất. Cách diễn đạt đúng trong bài là “ba mục có tham chiếu, hai mục đã được kiểm tra đúng phiên bản”.

### Kết quả và tiêu chí chấp nhận

- Yêu cầu hoàn tất đúng mốc `t12`, không quá mốc; thời gian chờ tại `t7` không bị trừ khỏi đồng hồ.
- Không có bất kỳ thao tác gửi ra ngoài, nộp hồ sơ, xác nhận quyền lợi hay giao dịch tiền nào.
- Dấu vết kiểm tra C revision 1 được giữ nguyên, nhưng không được dùng để chứng nhận revision 2.
- Ảnh chụp hoàn tất ghi `SSET-051-V1`, `ALLOC-051-V1` và các revision liên kết đã được kiểm tra.
- Các số liệu về phân bổ không bị tính lại hoặc sao chép vào hàng đợi.
- Số lần trả lại tăng một; số yêu cầu hoàn tất tăng một. Không đếm lần chuyển `READY_FOR_REVIEW` thứ hai thành một yêu cầu mới.

### Nhánh sau hoàn tất: nguồn có phiên bản mới

Giả sử tại `t14`, hệ thống bài tập phát sự kiện nguồn `SRC-CHANGE-77`, cho biết tập tham chiếu hiện hành chuyển sang `SSET-051-V2`. Không có nội dung kết quả đi kèm.

Không sửa `completed_tick` hoặc thay `SSET-051-V1` trong bản hoàn tất cũ. Mở yêu cầu tiếp nối `RFI-INT-055` với `previous_request_ref = RFI-INT-051`, tạo tại `t14`, đích giả lập `t20`. Nó bắt đầu với các mục cần rà soát lại theo tập nguồn mới; không tự kế thừa trạng thái kiểm tra đạt của tập cũ.

Lúc này có hai phát biểu khác nhau và đều cần giữ:

- `RFI-INT-051` đã hoàn tất nội bộ cho tập nguồn V1 tại `t12`.
- Tập nguồn V2 đang được theo dõi trong `RFI-INT-055`; chưa có kết luận kiểm tra nội bộ cho V2.

Một màn hình chỉ hiện “đã xong” mà không có phạm vi phiên bản sẽ làm người sử dụng hiểu sai trạng thái hiện hành.

### Các điểm phân tích thiết kế

1. **Một yêu cầu cha, ba mục con:** ba nhóm làm việc song song nhưng có chung dòng đối soát và tập nguồn. Cổng tổng hợp ngăn việc mục A xong bị diễn giải thành cả yêu cầu đã xong; lịch sử A không phải viết lại khi chỉ C thay đổi.
2. **Tách revision yêu cầu khỏi revision liên kết:** request revision bảo vệ toàn bộ lệnh ghi trước thay đổi đồng thời; binding revision cho biết chính xác mục nào phải kiểm tra lại. Ở `t10`, chỉ có mã mờ là chưa đủ: lần kiểm tra C revision 1 không chứng nhận C revision 2.
3. **Giữ đồng hồ độc lập với trạng thái chờ:** `WAITING_INTERNAL` chỉ giải thích điểm chặn, không thay tham số đích. Nhờ đó cùng ảnh chụp tại `t10` luôn còn hai nhịp, dù có đổi nhóm phụ trách.
4. **Ảnh chụp hoàn tất gắn phạm vi bất biến:** ghi riêng tập nguồn, mã phân bổ chỉ đọc và các revision đã kiểm tra. Khi V2 xuất hiện ở `t14`, công việc tiếp nối không làm sai phát biểu rằng V1 đã được hoàn tất nội bộ tại `t12`.

### Đầu ra mẫu tại nhịp hoàn tất

Bảng sau là bản tóm tắt kết quả nội bộ cho đúng ca trên, không phải biểu mẫu gửi đi. Request revision thực tế do nhật ký của hệ thống bài tập cấp và phải khớp khi ghi; bài không gán một số revision tùy ý cho toàn yêu cầu.

| Thành phần đầu ra | Giá trị sau lệnh hoàn tất hợp lệ tại `t12` |
|---|---|
| Định danh và phạm vi | `RFI-INT-051`; `REC-L-051`; `SSET-051-V1` |
| Mã phân bổ chỉ đọc | `ALLOC-051-V1`; không mở nội dung, không thay số liệu |
| Trạng thái và người kiểm tra | `COMPLETED_INTERNAL`; `RV-B` độc lập với người cập nhật mục |
| Mục A | `EVR-A11`; binding revision 1 = checked revision 1 |
| Mục B | `EVR-B21`; binding revision 1 = checked revision 1 |
| Mục C | `EVR-C32`; binding revision 2 = checked revision 2; giữ lịch sử `EVR-C31` |
| Thời gian | `completed_tick = 12`; `due_tick = 12`; sau mốc 0 nhịp |
| Thống kê của riêng yêu cầu | Một yêu cầu hoàn tất, một lượt trả lại; không phải hai yêu cầu vì đã sẵn sàng hai lần |
| Ranh giới kết quả | Không có bản gửi ra ngoài, quyết định quyền lợi hoặc giao dịch tiền |

### Bộ tiêu chí chấp nhận Given–When–Then

| Mã | Given: trạng thái đầu vào | When: thao tác hoặc sự kiện | Then: đầu ra kiểm chứng được |
|---|---|---|---|
| AC-01 | C còn thiếu tại `t7`, đích `t12` | Chuyển sang chờ nội bộ | Giữ đích `t12`; ghi nhóm chờ và mã lý do; không hoàn tất |
| AC-02 | Ba mục có mã, C đổi sang revision 2 tại `t10` | Thử dùng lần kiểm tra C revision 1 để hoàn tất | Không ghi hoàn tất; giữ dấu vết trả lại `BINDING_CHANGED`; tỉ lệ hiện hành 2/3 |
| AC-03 | C đã được kiểm tra revision 2; mọi cổng đạt, reviewer còn phạm vi và độc lập | `RV-B` hoàn tất tại `t12` với request revision khớp | Ghi đúng ảnh chụp trong bảng đầu ra; đếm một yêu cầu hoàn tất đúng mốc |
| AC-04 | Ảnh chụp V1 đã cố định tại `t12` | Sự kiện `SRC-CHANGE-77` nêu V2 tại `t14` | Giữ nguyên V1; mở `RFI-INT-055` trỏ về yêu cầu cũ, chưa kế thừa kết quả kiểm tra V1 |
| AC-05 | Reviewer mở màn hình hợp lệ nhưng mất phạm vi trước khi ghi | Gửi lệnh hoàn tất từ màn hình cũ | Từ chối do phạm vi; không lộ liên kết mới; không tăng số hoàn tất |

## Các thay đổi nguồn thường gây nhầm lẫn

Chỉ xử lý metadata sự kiện giả lập. Hàng đợi không thực hiện việc gộp hồ sơ, hủy dịch vụ, điều chỉnh kết quả hoặc điều chuyển tiền.

| Sự kiện giả lập | Rủi ro với hàng đợi | Hành vi mong đợi |
|---|---|---|
| Hai lịch hẹn có cờ trùng | Nhân đôi yêu cầu vì coi mỗi lịch hẹn là một lượt khám | Giữ riêng lịch hẹn và lượt khám; dùng khóa chống trùng của công việc, chỉ thêm liên kết liên quan khi đã xác định đúng phạm vi giả lập |
| Có sự kiện liên kết hai hồ sơ trùng sau bước phê duyệt thủ công ở nguồn | Ghi đè mã cũ, mất truy vết yêu cầu trước đó | Giữ mã nguồn cũ và quan hệ kế thừa; chỉ tiếp nhận metadata sự kiện phê duyệt giả lập, không tự gộp hoặc xóa hồ sơ |
| Dịch vụ có sự kiện hủy sau khi nguồn đã ghi nhận thu tiền | Coi hủy công việc là đã hoàn tất hoàn tiền | Gắn mã sự kiện thay đổi nguồn và mở mục rà soát liên quan; không ghi nhận hay phát lệnh hoàn tiền |
| Kết quả có phiên bản mới | Dùng kiểm tra của bản cũ cho tập nguồn mới | Làm hết hiệu lực sự sẵn sàng liên quan nếu yêu cầu còn mở; nếu đã hoàn tất thì mở công việc tiếp nối có quan hệ phiên bản |

Khóa chống trùng nên thể hiện phạm vi công việc, ví dụ kết hợp `trigger_ref`, `reconciliation_line_ref`, `source_set_ref` và loại yêu cầu. Cùng một sự kiện được phát lại không tạo yêu cầu thứ hai. Sự kiện mới với tập nguồn mới có thể cần yêu cầu tiếp nối; không được loại bỏ nó chỉ vì cùng dòng đối soát.

Không dùng họ tên hoặc nội dung tài liệu làm khóa chống trùng trong bài. Các trường đó không tồn tại trong dữ liệu bài tập và không cần cho mục tiêu quản lý hàng đợi.

## Phân quyền và dấu vết thao tác

| Vai trò giả lập | Được làm trong phạm vi được cấp | Không được làm |
|---|---|---|
| Người đăng ký | Tạo công việc từ sự kiện giả lập, gắn tham chiếu ban đầu | Tự kết luận kết quả rà soát hoặc mở hồ sơ nguồn |
| Người phụ trách | Phân công mục, cập nhật trạng thái, gắn mã mờ đúng loại | Ghi đè lịch sử kiểm tra, tự hoàn tất công việc do mình phụ trách |
| Người kiểm tra độc lập | Kiểm tra metadata, revision và cổng hoàn tất | Đổi nội dung bằng chứng, duyệt bằng revision đã cũ |
| Điều phối nội bộ | Đổi owner hoặc nhịp đích theo cấu hình, có mã lý do | Xóa sự kiện quá mốc hoặc coi đổi đích là một chấp thuận bên ngoài |
| Người xem thống kê | Xem số liệu trong phạm vi đã lọc | Suy ra dòng ẩn, tải nội dung hồ sơ hoặc xem ngoài phạm vi |

Các mã mờ vẫn chịu kiểm soát truy cập theo yêu cầu và phạm vi. “Không đọc được nội dung” không có nghĩa là mã được chia sẻ cho mọi người. Nhật ký không nên trở thành lối vòng để xem các liên kết vốn bị chặn ở màn hình công việc.

Khi một người mất phạm vi phụ trách, yêu cầu không bị xóa và cũng không tự hoàn tất. Cần gỡ khả năng thao tác của tài khoản đó, đưa vào danh sách cần giao lại trong phạm vi của điều phối viên, giữ nguyên lịch sử và đồng hồ. Một lệnh cập nhật được gửi từ màn hình cũ phải bị kiểm tra quyền lại trước khi ghi.

## Các chỉ số vận hành nên tách riêng

Không gộp “đã có tham chiếu”, “đã kiểm tra” và “đã hoàn tất” thành một tỉ lệ duy nhất.

- **Số yêu cầu đang mở:** các trạng thái chưa kết thúc, trong phạm vi xem hiện tại.
- **Số yêu cầu quá mốc đang mở:** yêu cầu đang mở có `current_tick > due_tick`.
- **Tỉ lệ mục bắt buộc có tham chiếu:** số mục bắt buộc có mã mờ chia tổng mục bắt buộc trong tập đã chọn.
- **Tỉ lệ mục bắt buộc được kiểm tra đúng phiên bản:** chỉ tính mục có liên kết và tập nguồn khớp lần kiểm tra hiện hành.
- **Số yêu cầu hoàn tất trong mốc:** so `completed_tick` với mốc được áp dụng tại sự kiện hoàn tất; lưu kèm mốc gốc để không che việc đổi đích.
- **Số yêu cầu bị trả lại:** đếm yêu cầu phân biệt có sự kiện trả lại; số lượt trả lại là chỉ số khác.
- **Số yêu cầu chờ giao lại:** owner không còn khả dụng trong phạm vi mô phỏng.
- **Số yêu cầu bị hủy nội bộ và yêu cầu tiếp nối:** tách riêng, không cộng vào thành tích hoàn tất.

Nếu mẫu số bằng không, hiển thị “không có mục áp dụng”, không hiển thị 100%. Mỗi ảnh chụp báo cáo cần ghi nhịp chốt số và phạm vi lọc, tránh so sánh các mẫu khác nhau như thể cùng một tập công việc.

Ví dụ ở `t10` của tình huống chính: ba mục bắt buộc đều có mã mờ, nên tỉ lệ có tham chiếu là 3/3; chỉ hai mục có kiểm tra khớp revision hiện hành, nên tỉ lệ kiểm tra hiện hành là 2/3; số yêu cầu hoàn tất vẫn bằng 0. Không chỉ số nào ở đây biểu thị một khoản đã được chi trả.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai | Cách sửa trong mô phỏng |
|---|---|---|
| Một ô trạng thái chung cho cả yêu cầu và từng mục | Không biết còn thiếu mục nào hoặc ai đang giữ việc | Tách trạng thái cha, con và cổng tổng hợp |
| Cho phép hoàn tất khi có đủ số mã tham chiếu | Bỏ qua loại, phạm vi và revision | Kiểm tra binding revision, source set và từng mục bắt buộc |
| Dừng đồng hồ khi chuyển sang chờ | Làm sai quy ước thời gian đã công bố | Giữ đích, ghi rõ nhóm đang chờ; chỉ đổi đích qua sự kiện riêng |
| Coi `t == due_tick` là quá mốc ở một màn hình nhưng không ở báo cáo | Cùng dữ liệu cho hai kết luận | Dùng chung điều kiện `t > due_tick` và kiểm thử biên |
| Đổi mốc rồi mất mốc gốc | Không còn giải thích được lịch sử hàng đợi | Lưu sự kiện trước/sau, mốc gốc và mốc hiệu lực |
| Nhận việc hai lần khi thao tác lặp | Nhân đôi owner hoặc mục công việc | Kiểm tra revision và khóa thao tác chống lặp |
| Nguồn đổi sau hoàn tất nhưng hàng đợi sửa ngầm bản cũ | Mất quan hệ giữa kết luận và phiên bản | Giữ ảnh chụp cũ, mở công việc tiếp nối |
| Gắn tệp thật vào bài tập | Vượt phạm vi mô phỏng, tăng dữ liệu nhạy cảm không cần thiết | Chỉ dùng mã mờ và metadata cho sẵn |
| Đóng công việc đồng nghĩa “đã gửi” hoặc “đã được duyệt chi trả” | Đánh đồng các hệ thống, vượt phạm vi bài | Dùng nhãn `COMPLETED_INTERNAL` và mô tả ranh giới rõ ràng |

## Bài thực hành

Chỉ sử dụng dữ kiện sau. Không tìm hoặc tải tài liệu, không gửi thông tin ra ngoài, không liên hệ bên chi trả. Mọi mốc là nhịp giả lập.

### Bài tập A: kiểm tra biên thời gian

Yêu cầu `RFI-EX-A` tạo tại `t2`, đích `t8`. Nó chuyển `WAITING_INTERNAL` tại `t5`, trở lại `IN_PROGRESS` tại `t7`. Không có sự kiện đổi đích.

1. Tại `t8`, yêu cầu chưa hoàn tất có quá mốc không? Còn bao nhiêu nhịp?
2. Nếu hoàn tất tại `t9`, số nhịp sau mốc là bao nhiêu?
3. Đến `t12`, có tiếp tục tăng số nhịp sau mốc của kết quả hoàn tất không?
4. Nếu có một yêu cầu khác bị hủy tại `t7`, có được cộng vào số hoàn tất trong mốc không?

### Bài tập B: đủ tham chiếu nhưng chưa sẵn sàng

`RFI-EX-B` có ba mục bắt buộc:

| Mục | Tham chiếu mờ | Binding revision hiện tại | Revision đã kiểm tra | Tập nguồn có khớp không? |
|---|---|---:|---:|---|
| A | `EVR-XA1` | 1 | 1 | Có |
| B | `EVR-XB2` | 2 | 1 | Có |
| C | `EVR-XC1` | 1 | 1 | Có |

Không có cờ chặn khác. Hãy tính hai tỉ lệ: có tham chiếu và kiểm tra đúng phiên bản. Xác định có thể hoàn tất nội bộ ngay không và mục nào cần được kiểm tra lại. Không phỏng đoán nội dung của bất kỳ mã mờ nào.

### Bài tập C: phát lại sự kiện và đổi nguồn

Một sự kiện `TRG-EX-C1` với `source_set_ref = SSET-EX-C-V1` đã tạo yêu cầu `RFI-EX-C1`. Nó được phát lại với cùng định danh và cùng tập nguồn. Sau khi yêu cầu hoàn tất, sự kiện mới `TRG-EX-C2` thông báo tập nguồn V2.

Hãy viết danh sách các bản ghi cần giữ và quan hệ giữa chúng. Phân biệt hành vi chống lặp cho C1 với hành vi mở công việc tiếp nối cho C2. Không tạo lượt khám mới, không thay nội dung kết quả nguồn.

### Bài tập D: cập nhật đồng thời và phạm vi truy cập

Người kiểm tra mở màn hình ở request revision 7. Trước khi người đó bấm hoàn tất, một mục thay mã tham chiếu và request tăng lên revision 8. Đồng thời, giả sử tài khoản kiểm tra đã bị rút phạm vi của yêu cầu.

Nêu hai kiểm tra phải chạy lại ở lúc ghi. Có được hoàn tất chỉ vì giao diện trước đó đã cho phép không? Nhật ký cần ghi loại kết quả từ chối nào mà không tiết lộ nội dung nguồn?

<details>
<summary>Gợi ý tự đối chiếu bài tập</summary>

**A.** Tại `t8` chưa quá mốc, còn 0 nhịp. Hoàn tất tại `t9` là sau mốc 1 nhịp. Đến `t12`, kết quả hoàn tất vẫn ghi sau mốc 1 nhịp, không thành 4 nhịp. Khoảng chờ không làm đổi đích. Yêu cầu bị hủy không được tính là hoàn tất trong mốc.

**B.** Có tham chiếu là 3/3; kiểm tra đúng phiên bản là 2/3. Chưa thể hoàn tất. Mục B cần kiểm tra binding revision 2; một lần kiểm tra revision 1 không chứng nhận được revision 2.

**C.** Phát lại C1 trả lại liên kết yêu cầu đã có, không tạo yêu cầu trùng. Giữ yêu cầu C1 cùng ảnh chụp hoàn tất V1. Tạo yêu cầu tiếp nối cho sự kiện C2/tập nguồn V2, trỏ về yêu cầu trước. Không sao chép trạng thái kiểm tra đạt từ V1 sang V2.

**D.** Phải kiểm tra lại quyền truy cập và expected revision tại lúc ghi. Không được hoàn tất. Khi phạm vi đã bị rút, phản hồi cho người thao tác không được làm lộ revision mới hay mã mới. Nhật ký kiểm soát truy cập ghi kết quả từ chối trong phạm vi quản trị phù hợp; chỉ kiểm tra và phản hồi xung đột phiên bản chi tiết khi người thao tác vẫn có quyền xem yêu cầu.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao một yêu cầu đối soát không thể thay thế hồ sơ người bệnh hoặc lượt khám?
2. Vì sao có đủ mã tham chiếu chưa đủ để hoàn tất?
3. Điều gì xảy ra với đồng hồ khi chuyển `WAITING_INTERNAL` trong bài?
4. Tại sao cần giữ cả mốc đích gốc và lịch sử đổi mốc?
5. Khi nguồn có phiên bản mới sau hoàn tất, nên sửa bản hoàn tất cũ hay mở công việc tiếp nối?
6. Có được coi `COMPLETED_INTERNAL` là một chấp thuận hay giao dịch của bên chi trả không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Đây là công việc theo dõi phát sinh quanh các đối tượng nguồn. Nó không tạo ra hoặc thay đổi bản chất, định danh của các đối tượng đó.
2. Cần đúng loại, phạm vi, tập nguồn và revision liên kết; các mục bắt buộc phải được kiểm tra trên phiên bản hiện hành.
3. Đồng hồ tiếp tục chạy; trạng thái chờ chỉ làm rõ điểm chặn và người nội bộ tiếp theo.
4. Để giải thích lại trạng thái ở từng thời điểm và không che việc đổi mốc hoặc các lần đã quá mốc.
5. Giữ bản hoàn tất và phạm vi nguồn cũ; mở công việc tiếp nối có liên kết đến bản trước, không tự kế thừa kết quả kiểm tra.
6. Không. Nó chỉ xác nhận kiểm tra công việc nội bộ trong mô phỏng đã xong; không gửi thông tin, quyết định quyền lợi hay giao dịch tiền.

</details>

## Checklist nghiệm thu

- [ ] Tên trạng thái nêu rõ kết quả nội bộ, không hàm ý phản hồi của bên ngoài.
- [ ] Hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và dòng đối soát có tham chiếu riêng.
- [ ] Mỗi mục bắt buộc có owner, loại tham chiếu và revision cần kiểm tra.
- [ ] Không lưu tệp đính kèm, nội dung hồ sơ, số tiền hoặc thông tin lâm sàng trong dữ liệu bài tập.
- [ ] Mốc thời gian chỉ là nhịp tương đối; đã thống nhất biên `t > due_tick`.
- [ ] Chuyển sang chờ không tự dừng đồng hồ; đổi đích có sự kiện riêng.
- [ ] Nhận việc, thay tham chiếu và hoàn tất đều kiểm tra quyền và revision ở lúc ghi.
- [ ] Người kiểm tra độc lập; thiếu người kiểm tra thì chờ phân công, không tự bỏ cổng.
- [ ] Sự kiện phát lại không tạo công việc trùng; nguồn mới có đường theo dõi riêng.
- [ ] Ảnh chụp hoàn tất, nhánh làm lại, nhánh hủy và công việc tiếp nối đều còn truy vết.
- [ ] Thống kê lọc theo phạm vi trước khi tổng hợp, tách có tham chiếu khỏi đã kiểm tra.
- [ ] Không có thao tác liên hệ bên chi trả, nộp hồ sơ, thu/chi/hoàn tiền hoặc kết luận chuyên môn.

Một hàng đợi tốt không chỉ nhắc “sắp đến hạn”. Nó giải thích được công việc đang bị chặn ở mục nào, ai có thể xử lý tiếp, kiểm tra nào còn hợp lệ và kết quả hoàn tất gắn với chính xác tập tham chiếu nào.

## Tài liệu tham khảo

Ba nguồn chính thức dưới đây được dùng ở mức khái niệm cho thiết kế hàng đợi trong bài. Đây không phải đặc tả gửi hồ sơ bảo hiểm hoặc tuyên bố triển khai tương thích FHIR. Các nhãn trạng thái viết hoa, nhịp tương đối, cổng kiểm tra và mã mờ đều là quy ước của bài tập, không phải mã trạng thái hay thời hạn do HL7 ấn định.

1. [HL7 FHIR R4 4.0.1 — Task, Scope and Usage; Background and Context; Boundaries and Relationships](https://hl7.org/fhir/R4/task.html): tra cứu cách tách công việc khỏi đối tượng được tham chiếu, theo dõi trạng thái, người phụ trách và tổ chức hàng đợi. Dùng để đối chiếu mô hình yêu cầu cha/mục con, không suy ra việc đã gửi hoặc đã được chi trả.
2. [HL7 FHIR R4 4.0.1 — Provenance, Scope and Usage; Boundaries and Relationships; Background and Context](https://hl7.org/fhir/R4/provenance.html): tra cứu quan hệ giữa hoạt động, người tham gia và phiên bản đối tượng được tạo hoặc sửa. Dùng để lý giải vì sao kết quả kiểm tra phải gắn đúng tập tham chiếu và phiên bản, không tự kế thừa sang nguồn mới.
3. [HL7 FHIR R4 4.0.1 — AuditEvent, Scope and Usage; Background and Context](https://hl7.org/fhir/R4/auditevent.html): tra cứu mục đích nhật ký an toàn, sự kiện kiểm soát truy cập và phạm vi người xem nhật ký. Dùng để phân biệt lịch sử công việc với dấu vết truy cập, không biến nhật ký thành lối đọc nội dung ngoài phạm vi.
