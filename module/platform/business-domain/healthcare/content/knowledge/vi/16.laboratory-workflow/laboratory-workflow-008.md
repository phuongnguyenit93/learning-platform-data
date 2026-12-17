# Chia mẫu và gửi xét nghiệm ra cơ sở đối tác

> **Trọng tâm bài học:** Tách quan hệ tham chiếu cha–con có sẵn, phiếu giao việc có phiên bản và sổ nghĩa vụ phí trong một mô hình hành chính. **Nguyên tắc cốt lõi:** Có thêm thẻ, lần gửi hoặc bản báo cáo không tự tạo việc hay phí mới; mọi xác nhận phải đúng phạm vi, quyền và phiên bản, còn sửa sai phải giữ lịch sử.

## Mục tiêu học tập

- Phân biệt hồ sơ, thẻ tham chiếu, bản phát hành, dòng việc, thông điệp, xác nhận, báo cáo và sự kiện phí trên bộ mã giả lập.
- Thiết kế xác nhận theo từng dòng với phiên bản, dấu nội dung, người có quyền và trạng thái chưa đủ căn cứ.
- Kiểm chứng bản đính chính hoặc phản hồi đến muộn không thay đổi sai quan hệ nguồn, phạm vi hiện hành hay số dòng phí.
- Tính riêng phí hợp lệ, khoản K đã nộp, khoản còn phải hoàn K và phần A đã/còn phải trả B trong hai nhánh độc lập.
- Viết tiêu chí nghiệm thu về gửi lặp, rút dòng, giới hạn quyền và dấu vết để đối chiếu được kết quả cuối.

> **Phạm vi bài học:** Tiêu đề giữ theo danh mục của chương **Luồng xét nghiệm** trong module `BUSINESS_DOMAIN_HEALTHCARE`. Toàn bộ bài này chỉ dạy **mô hình dữ liệu hành chính mô phỏng** bằng thẻ giấy phi sinh học và phiếu giao việc điện tử giả lập. Các quan hệ cha–con là dữ kiện có sẵn, không phải hướng dẫn tạo ra hay thao tác trên đối tượng vật lý. Không suy diễn ví dụ này thành quy trình chuyên môn hoặc quy trình ngoài bài học.

## 1. Bối cảnh và ranh giới

Module bao quát vận hành dữ liệu từ hồ sơ, lịch, lượt, chỉ định và kết quả đến viện phí/bảo hiểm. Ở bài này, ta chỉ quan sát một lát cắt hẹp: một bên sở hữu hồ sơ hành chính giao một phần công việc kiểm tra dữ liệu cho một bên đối tác giả lập, rồi đối chiếu xác nhận, phiên bản, quyền xem và phí của từng bên.

Các khái niệm BA nền tảng như bên liên quan, yêu cầu, thực thể và tiêu chí chấp nhận đã có trong `BUSINESS_ANALYSIS`. Bài học dùng các khái niệm đó để trả lời các câu hỏi cụ thể:

- Ba thẻ đã có quan hệ cha–con thì lưu quan hệ thế nào mà không làm mất nguồn gốc?
- Đối tác xác nhận đúng phiên bản, đúng phạm vi bằng dữ liệu nào?
- Một phản hồi điện tử đến hai lần có làm tăng số lượt công việc hoặc số phí không?
- Một phạm vi bị rút lại thì quyền truy cập, phiên bản và nghĩa vụ phí thay đổi ra sao?
- Ai được sửa dữ liệu mình sở hữu, ai chỉ được phản hồi và ai được duyệt?

Bài không cung cấp thông số, tiêu chí phòng thí nghiệm, kỹ thuật, danh sách dụng cụ hay hướng dẫn chẩn đoán/điều trị. Mọi tên đơn vị, mã thẻ, trạng thái và con số dưới đây đều thuộc một bộ dữ liệu huấn luyện đóng, hoàn toàn giả lập. Chỉ thao tác với bản ghi hành chính; không có bước thao tác hay luân chuyển vật liệu sinh học.

Sau khi học, người học cần mô tả được mô hình có ba tầng độc lập: **quan hệ tham chiếu**, **giao việc có phiên bản**, và **sổ phí có khóa chống trùng**.

## 2. Bộ dữ kiện đóng của tình huống

### 2.1. Hai đơn vị và các vai trò giả lập

- **Đơn vị A:** sở hữu hồ sơ hành chính, phạm vi giao việc và bản phát hành gửi B.
- **Đơn vị B:** đối tác chỉ được xác nhận và trả lời phần dữ liệu được giao.
- **Tài khoản huấn luyện K:** bên chịu tổng phí giả lập theo thỏa thuận trong bộ đề.

| Vai trò | Trách nhiệm trong bài | Không được tự làm |
|---|---|---|
| A-soạn | Lập phiên bản nháp và kiểm tra tính đầy đủ của dữ liệu hành chính | Tự thay xác nhận của B hoặc tự duyệt bản mình soạn |
| A-duyệt | Duyệt phát hành, duyệt phản hồi hành chính và yêu cầu thay đổi | Sửa âm thầm một bản đã phát hành |
| B-tiếp nhận | Xác nhận đã nhận đúng mã, phiên bản và phạm vi | Xác nhận thay cho A hoặc mở rộng phạm vi |
| B-phản hồi | Lập báo cáo dữ liệu giả lập cho dòng việc đang có hiệu lực | Ghi đè quan hệ cha–con hoặc sửa giá của A |
| A-đối soát | Đối chiếu sổ phí, khoản nhận, khoản hoàn và phần phải trả B | Tạo thêm khoản phí chỉ vì có thêm phản hồi |
| Kiểm tra viên | Xem nhật ký trong phạm vi được cấp để giải thích một sự kiện | Dùng quyền xem nhật ký để thay đổi hồ sơ nghiệp vụ |

Mỗi người dùng có mã tài khoản riêng. Hệ thống không dùng một tài khoản chung cho cả A hoặc B vì khi đó không thể xác định ai đã xác nhận điều gì.

### 2.2. Thẻ giấy phi sinh học và quan hệ có sẵn

Ba thẻ sau chỉ là nhãn minh họa trong lớp học. Nội dung của thẻ được biểu diễn bằng các hàng dữ liệu; bài không có hoạt động xử lý thẻ vật lý.

| `card_id` | `parent_card_id` đã cho | `record_owner` | Nội dung hiển thị giả lập |
|---|---|---|---|
| `CARD-P01` | Rỗng | A | Hồ sơ gốc của bài tập |
| `CARD-C01` | `CARD-P01` | A | Nhãn hành chính Nhánh Một |
| `CARD-C02` | `CARD-P01` | A | Nhãn hành chính Nhánh Hai |

**Quan hệ trên là đầu vào cố định.** Bài học không xây quy tắc phát sinh thẻ con và không suy ra bất kỳ đặc điểm vật lý nào từ quan hệ này. Các mã chỉ trả lời: “Bản ghi tham chiếu này thuộc hồ sơ hành chính nào?”.

Có hai thẻ con không có nghĩa là có hai hồ sơ gốc, hai lượt thu phí hay hai nhiệm vụ. Đếm ở tầng nào phải dùng khóa của tầng đó.

### 2.3. Phiếu giao việc điện tử và bảng giá bài tập

A lập phiếu `TASK-01`, phiên bản đầu là `v1`. Bảng giá giả lập `PRICE-DEMO-v1` chỉ dùng đơn vị **ĐV** của bài tập, không phải tiền thật hoặc mức giá tham khảo.

| Dòng phí | Bên hưởng | Nội dung hành chính | Tham chiếu dùng trong dòng việc | Số lượng tính phí | Đơn giá ĐV | Thành tiền ĐV |
|---|---|---|---|---:|---:|---:|
| `L-A` | A | Lập bộ hồ sơ điện tử | `CARD-P01` | 1 | 30 | 30 |
| `L-B1` | B | Đối chiếu mã nhãn `F1` | `CARD-C01` | 1 | 80 | 80 |
| `L-B2` | B | Đối chiếu trường mô tả `F2` | `CARD-C02` | 1 | 40 | 40 |
| **Tổng** | | | | | | **150** |

`F1` và `F2` chỉ là hai mã tác vụ kiểm tra trường văn bản. Chúng không đại diện cho hoạt động chuyên môn. B chỉ được xem hai dòng của B và các trường dữ liệu tối thiểu để trả lời chúng. Dòng nội bộ `L-A` và thông tin tài khoản K không nằm trong bản dữ liệu gửi B.

Quy ước riêng của bộ đề:

1. Mỗi dòng chỉ có một đơn vị tính phí; số thẻ tham chiếu và số lần gửi thông điệp không tạo thêm đơn vị.
2. Phí chỉ được ghi nhận khi A-duyệt đã chấp thuận phản hồi hành chính hợp lệ của dòng đó. Riêng `L-A` cần sự kiện duyệt hoàn tất hồ sơ nội bộ.
3. Xác nhận tiếp nhận của B chưa phải sự kiện ghi nhận phí.
4. Gửi lại cùng dữ liệu, sửa lỗi diễn đạt của báo cáo hoặc duyệt lại cùng một sự kiện không tạo phí mới.
5. Một dòng bị hủy theo nhánh ngoại lệ ở mục 9 trước khi được duyệt thì phí dòng đó bằng 0. Nếu đã ghi phí thì điều chỉnh phải trỏ khoản gốc; khoản nhận trước thừa được xử lý hoàn theo phê duyệt riêng. Không lập dòng giảm phí cho một đề xuất chưa từng ghi sổ.

Đây là chính sách giả định để mô hình có câu trả lời xác định. Không suy rộng thành chính sách của bất kỳ cơ sở hay hợp đồng nào.

## 3. Phân biệt các đối tượng dữ liệu

### 3.1. Không gộp mọi mã thành một “mã gửi”

| Đối tượng | Khóa ví dụ | Câu hỏi mà đối tượng trả lời |
|---|---|---|
| Hồ sơ hành chính | `CASE-01` | Các bản ghi này thuộc tình huống nào? |
| Thẻ tham chiếu | `CARD-C01` | Dòng việc đang nói đến tham chiếu nào? |
| Quan hệ tham chiếu | `CARD-C01 → CARD-P01` | Tham chiếu con gắn với bản ghi cha đã cho nào? |
| Phiếu giao việc | `TASK-01` | A giao cho B việc gì trong suốt vòng đời phiếu? |
| Bản phát hành | `TASK-01/v1` | Chính xác nội dung nào đã được duyệt gửi? |
| Dòng việc | `L-B1` | Phạm vi nhỏ nhất có thể xác nhận hoặc đối soát là gì? |
| Lần phát thông điệp | `MSG-01` | Lần trao đổi điện tử nào đang được theo dõi? |
| Xác nhận của B | `ACK-01` | B đã xác nhận nội dung nào và với tư cách gì? |
| Báo cáo dữ liệu | `REP-01/v1` | B trả lời những trường hành chính nào? |
| Sự kiện phí | `FEE-01` | Nghĩa vụ phí nào đã phát sinh từ sự kiện được duyệt? |

`TASK-01` giữ nguyên khi có `v2`. `MSG-02` có thể chỉ là lần gửi lại `v1`, không phải một phiếu khác. `REP-01/v2` có thể chỉ sửa câu mô tả, không phải một dòng việc mới. Giữ các lớp nhận diện riêng giúp tránh đếm nhầm.

### 3.2. Sơ đồ quan hệ hành chính

```mermaid
flowchart TD
    CASE["CASE-01: hồ sơ giả lập"] --> P[CARD-P01]
    P --> C1[CARD-C01: tham chiếu cố định]
    P --> C2[CARD-C02: tham chiếu cố định]
    CASE --> TASK[TASK-01]
    TASK --> V1[Bản phát hành v1]
    V1 --> B1[L-B1: trường F1]
    V1 --> B2[L-B2: trường F2]
    B1 --> C1
    B2 --> C2
    V1 --> ACK[Xác nhận dữ liệu của B]
    V1 --> REP[Báo cáo dữ liệu có phiên bản]
    REP --> APPROVE[Quyết định duyệt hành chính của A]
    APPROVE --> LEDGER[Sổ phí chống trùng]
```

Mũi tên trong sơ đồ chỉ là quan hệ dữ liệu. Không mũi tên nào mô tả một thao tác vật lý.

### 3.3. Các trường cần giữ

Một thiết kế tối thiểu có thể tách thành các nhóm sau:

| Nhóm bản ghi | Trường chính | Điều cần bảo toàn |
|---|---|---|
| `ReferenceCard` | `card_id`, `case_id`, `parent_card_id`, `owner_org` | Quan hệ được đối chiếu với bộ dữ kiện cố định; không tự đổi cha |
| `TaskRelease` | `task_id`, `revision`, `issuer_org`, `receiver_org`, `status`, `payload_fingerprint`, `approved_by` | Nội dung phát hành và người duyệt xác định được |
| `TaskLine` | `line_id`, `task_id`, `revision`, `action_code`, `card_ref`, `line_status`, `price_rule_ref` | Mỗi dòng có phạm vi và quy tắc phí rõ ràng |
| `Acknowledgement` | `ack_id`, `task_id`, `revision`, `payload_fingerprint`, `line_decisions`, `actor_id` | Không dùng xác nhận chung cho một phiên bản khác |
| `AdministrativeReport` | `report_id`, `report_revision`, `task_revision`, `covered_line_ids`, `supersedes`, `status` | Biết báo cáo nào thay thế báo cáo nào |
| `FeeEntry` | `entry_id`, `charge_key`, `line_id`, `beneficiary_org`, `amount`, `source_event_id`, `reverses_entry_id` | Chống ghi trùng và truy ngược được căn cứ |
| `AuditEvent` | `event_id`, `actor_id`, `org_id`, `event_type`, `object_ref`, `before_ref`, `after_ref`, `reason`, `occurred_at`, `recorded_at` | Giải thích được ai làm gì, ở bản nào, vì sao |

`payload_fingerprint` là dấu kiểm tra định danh nội dung bản phát hành trong mô hình bài tập. Nó giúp phát hiện hai gói tự nhận cùng phiên bản nhưng khác nội dung; nó không tự chứng minh người gửi có thẩm quyền. Việc xác thực vai trò và quyền gửi vẫn là kiểm tra riêng.

`occurred_at` và `recorded_at` phân biệt thời điểm sự kiện được khai báo với thời điểm hệ thống ghi nhận. Thứ tự nghiệp vụ vẫn phải dựa vào phiên bản và trạng thái, không chỉ dựa vào một dấu thời gian.

## 4. Ai xác nhận dữ liệu nào?

Một trường “đã nhận” không đủ diễn đạt các trách nhiệm. Bài tách bốn loại xác nhận:

| Loại xác nhận | Người có thẩm quyền | Nội dung xác nhận | Không có nghĩa là |
|---|---|---|---|
| Duyệt phát hành | A-duyệt | Phiếu đúng hồ sơ, đúng quan hệ tham chiếu đã cho, đúng bên nhận và đúng phạm vi được phép chia sẻ | B đã chấp nhận công việc |
| Tiếp nhận dữ liệu | B-tiếp nhận | Nhận được đúng `TASK-01/v1`, đúng dấu nội dung, các dòng và trường bắt buộc đọc được | Tất cả dòng đã hoàn thành hoặc đã phát sinh phí |
| Chấp thuận phạm vi | B-tiếp nhận có quyền | B nhận trách nhiệm hành chính cho từng dòng được liệt kê | B được dùng dữ liệu ngoài những dòng đó |
| Duyệt phản hồi | A-duyệt | Báo cáo trỏ đúng phiên bản và đúng dòng; trường hành chính đáp ứng yêu cầu giả lập | Mọi phản hồi sau này tự được duyệt theo |

B có thể tiếp nhận được dữ liệu nhưng từ chối một dòng vì thiếu quyền hoặc ngoài phạm vi thỏa thuận giả lập. Khi đó phải lưu quyết định **theo dòng**, thay vì đánh dấu cả phiếu “thành công” và để người dùng tự đoán.

Ví dụ một xác nhận đủ nghĩa:

```text
ack_id: ACK-01
task_ref: TASK-01/v1
payload_fingerprint: DEMO-DIGEST-V1
receiver_org: B
actor_id: B-USER-01
receipt: DATA_RECEIVED
line_decisions:
  L-B1: SCOPE_ACCEPTED
  L-B2: SCOPE_ACCEPTED
reason: Hai dòng thuộc quyền xác nhận của tài khoản giả lập
```

Nếu xác nhận thiếu `revision`, hệ thống không tự gắn nó với “bản mới nhất”. Một bản cũ có thể vẫn đang được xem ở B trong khi A đã phát hành bản thay đổi. Cách an toàn cho dữ liệu là đưa xác nhận mơ hồ vào hàng chờ đối chiếu, không cập nhật trạng thái nghiệp vụ và không tính phí.

## 5. Phiên bản, trạng thái và ranh giới thay đổi

### 5.1. Phiếu được soạn khác với bản đã phát hành

- **Nháp:** A-soạn có thể sửa trong phạm vi quyền của mình.
- **Chờ duyệt:** khóa phần cần xét duyệt theo quy tắc ứng dụng; mọi lần sửa phải quay lại bước duyệt phù hợp.
- **Đã phát hành:** nội dung bất biến. Thay đổi phải tạo bản phát hành mới.
- **Được xác nhận:** B đã xác nhận chính bản đó và các dòng cụ thể.
- **Đã có phản hồi:** có báo cáo hành chính hợp lệ về nhận diện, chưa mặc nhiên đã được A duyệt.
- **Đã duyệt/đóng:** A đã quyết định với những dòng đủ điều kiện, phí được ghi theo quy tắc bài tập.
- **Bị thay thế/hủy:** giữ lại lịch sử nhưng không dùng làm căn cứ mới ngoài những sự kiện đã phát sinh hợp lệ trước đó.

```mermaid
stateDiagram-v2
    [*] --> Nhap
    Nhap --> ChoDuyet
    ChoDuyet --> Nhap: yeu cau sua
    ChoDuyet --> PhatHanh: A duyet
    PhatHanh --> DaXacNhan: B xac nhan dung ban
    DaXacNhan --> CoPhanHoi: B nop bao cao du lieu
    CoPhanHoi --> DaDuyet: A duyet theo dong
    CoPhanHoi --> CanDinhChinh: sai tham chieu hoac dien dat
    CanDinhChinh --> CoPhanHoi: bao cao phien ban moi
    DaDuyet --> Dong
```

Sơ đồ là luồng thông thường của một bản phát hành. Thay đổi phạm vi tạo nhánh phiên bản mới có quyết định của A và xác nhận của B, không phải quay ngược nội dung của bản cũ để xóa lịch sử.

### 5.2. Ba loại thay đổi không được đánh đồng

| Thay đổi | Cách biểu diễn | Ảnh hưởng phí trong bộ đề |
|---|---|---|
| Gửi lại đúng bản phát hành | Thêm lần phát thông điệp, giữ nguyên `task_id/revision` và dấu nội dung | Không tạo phí |
| Sửa diễn đạt trong báo cáo B | Tạo `REP-01/v2`, trỏ `supersedes=REP-01/v1`, nêu lý do | Không tăng số lượng dòng phí |
| Rút một dòng khỏi phạm vi | Tạo `TASK-01/v2`, liệt kê dòng bị rút, chờ B xác nhận đúng bản | Điều chỉnh theo tình trạng của dòng và quy tắc đã cho |

Các phiên bản cũ được giữ lại để kiểm tra viên giải thích lịch sử. Màn hình phải phân biệt “bản hiện hành” với “bản lịch sử”, không chỉ sắp xếp danh sách theo ngày rồi để người đọc tự chọn.

### 5.3. Xử lý cạnh tranh và thông điệp đến muộn

Giả sử A phát hành `TASK-01/v2` trong khi B đang đọc `v1`:

1. B gửi xác nhận có `revision=v1`.
2. Hệ thống ghi lại lần nhận và nhận diện đây là bản đã bị thay thế đối với phạm vi đang thay đổi.
3. Xác nhận đó không làm cho `v2` thành “đã xác nhận”.
4. B cần xem và xác nhận phạm vi `v2` bằng một sự kiện mới.
5. Nếu có nghĩa vụ đã phát sinh hợp lệ ở `v1`, việc chuyển bản không tự xóa nghĩa vụ đó; phải có quyết định và bút toán điều chỉnh riêng nếu chính sách của nhánh cho phép.

Với hai thông điệp cùng khai báo `TASK-01/v1` nhưng có dấu nội dung khác nhau, dừng cập nhật tự động và chuyển đối chiếu. Không chọn bản “đến sau” làm đúng chỉ vì nó mới được ghi nhận.

## 6. Quyền riêng tư và quyền thay đổi dữ liệu

### 6.1. Bản gửi B là một góc nhìn có giới hạn

B không nhận toàn bộ hồ sơ A. Bản phát hành cho B chỉ chứa:

- Mã hồ sơ giả lập và mã phiếu cần để liên hệ phản hồi.
- Mã thẻ tham chiếu thuộc các dòng B được giao.
- Quan hệ cha–con tối thiểu cần để kiểm tra liên kết hành chính.
- Các trường văn bản `F1`, `F2` thuộc phạm vi đã cho.
- Phiên bản, mã dòng và thông tin quyền cần thiết cho việc xác nhận.

Thông tin tài khoản K, dòng phí nội bộ A, ghi chú nội bộ và các bản nháp chưa phát hành không thuộc góc nhìn của B. Ví dụ chỉ dùng mã giả; không đưa danh tính hoặc dữ liệu cá nhân thật vào bài tập.

### 6.2. Kiểm tra quyền tại từng hành động

Quyền xem lúc nhận phiếu không đồng nghĩa với quyền xem mãi mãi. Hệ thống kiểm tra đơn vị, vai trò, dòng đang có hiệu lực và mục đích của thao tác ở các điểm xem, tải dữ liệu, xác nhận, lập báo cáo và duyệt.

Ví dụ, nếu `L-B2` bị rút khỏi phạm vi hiện hành, B không được tiếp tục mở trường `F2` của `CARD-C02` từ giao diện tác nghiệp hiện hành. Nhật ký vẫn phải chứng minh trước đó B đã được cấp quyền gì và quyền thay đổi khi nào. Quyền xem lịch sử phục vụ kiểm tra là quyền riêng, không phải quyền tác nghiệp được giữ mặc định.

Không đưa toàn bộ nội dung nhạy cảm vào nhật ký. Nhật ký có thể giữ tham chiếu bản phát hành và danh sách trường được chia sẻ; nội dung đầy đủ, nếu cần tồn tại trong mô hình, phải nằm trong kho có quyền riêng. Một đường dẫn tới bản cũ cũng phải kiểm tra quyền, tránh việc “đã ẩn trên giao diện” nhưng vẫn mở được qua đường dẫn.

### 6.3. Phân công sửa dữ liệu

- A có thể đề nghị sửa nhãn hành chính thuộc quyền sở hữu A bằng phiên bản mới được duyệt.
- B chỉ phản hồi phát hiện sai; B không ghi đè trực tiếp vào thẻ hoặc quan hệ cha–con của A.
- Báo cáo của B được B đính chính bằng phiên bản báo cáo mới.
- A có thể từ chối hoặc yêu cầu đính chính, nhưng không sửa nội dung báo cáo rồi gắn tên B.
- A-đối soát chỉ cập nhật quyết định và bút toán trong phạm vi tài chính giả lập, không sửa lại căn cứ dữ liệu để làm khớp con số.

Sự tách biệt này bảo toàn cả trách nhiệm nội dung lẫn trách nhiệm tài chính.

## 7. Nhật ký kiểm tra cần giải thích được điều gì?

Nhật ký tốt cho phép trả lời chuỗi câu hỏi cụ thể:

1. A-duyệt đã phát hành chính xác bản nào?
2. Tại thời điểm xác nhận, B-tiếp nhận có quyền với những dòng nào?
3. B xác nhận nhận dữ liệu hay chấp thuận phạm vi, hay cả hai?
4. Báo cáo hiện hành thay thế bản nào, lý do gì?
5. Dòng phí được tạo từ quyết định duyệt nào?
6. Khoản hoàn, nếu có, đảo nghĩa vụ nào và đã hoàn thật trong sổ bài tập chưa?

Ví dụ chuỗi sự kiện hành chính:

| Sự kiện | Người thực hiện | Đối tượng | Nội dung cần lưu |
|---|---|---|---|
| `EV-01` | A-soạn | `TASK-01/v1` | Bản nháp và phạm vi `L-B1`, `L-B2` |
| `EV-02` | A-duyệt | `TASK-01/v1` | Quyết định phát hành, dấu nội dung và bên nhận B |
| `EV-03` | B-tiếp nhận | `ACK-01` | Xác nhận đúng `v1`, quyết định từng dòng |
| `EV-04` | B-phản hồi | `REP-01/v1` | Phản hồi trường `F1`, `F2` và tham chiếu dòng |
| `EV-05` | B-phản hồi | `REP-01/v2` | Sửa diễn đạt, thay thế `REP-01/v1`, giữ nguyên phạm vi |
| `EV-06` | A-duyệt | `REP-01/v2` | Duyệt hành chính theo dòng |
| `EV-07` | Hệ thống theo quyền đã duyệt | Sổ phí | Ghi một lần cho mỗi khóa phí được duyệt |

Sự kiện bị từ chối cũng có giá trị kiểm tra: ai đã cố xác nhận bản cũ, lỗi nhận diện là gì, có cập nhật nghiệp vụ hay không. Tuy nhiên, nhật ký không thay cho quyền duyệt và không tự hợp thức hóa một hành động sai quyền.

## 8. Đếm phí theo nghĩa vụ, không đếm theo bản ghi phụ

### 8.1. Chọn đơn vị đếm trước khi thiết kế màn hình

Trong tình huống `TASK-01/v1`:

- Số hồ sơ hành chính: **1**.
- Số thẻ tham chiếu: **3**, gồm một thẻ cha và hai thẻ con.
- Số phiếu giao việc: **1**.
- Số dòng việc của B: **2**.
- Số dòng phí của cả A và B: **3**.
- Số phiên bản báo cáo có thể lớn hơn 1 mà số dòng phí không đổi.

Không thể dùng chung cột “số lượng” cho cả sáu ý nghĩa trên. Trên giao diện và báo cáo tổng hợp phải ghi rõ đơn vị của mỗi số đếm.

### 8.2. Khóa chống trùng cần bám nghĩa vụ ổn định

Khóa phí trong bài có dạng khái niệm:

```text
charge_key = CASE-01 + TASK-01 + line_id + beneficiary_org + charge_kind
```

`charge_kind` của ba dòng đang xét là `BASE`. Khóa không dùng `message_id`, `ack_id` hay `report_revision` vì các mã đó thay đổi khi gửi lại hoặc đính chính. Hệ thống phải bảo đảm chỉ có một khoản ghi tăng hiệu lực cho cùng khóa nghĩa vụ.

Một phiên bản phiếu mới phải chỉ rõ dòng nào tiếp tục nghĩa vụ cũ, dòng nào bị hủy và dòng nào là nghĩa vụ mới đã được duyệt. Chỉ đổi số phiên bản không phải căn cứ tạo phí mới.

Quy tắc xử lý mang tính khai báo:

```text
Khi nhận một yêu cầu ghi phí:
- Kiểm tra người duyệt, sự kiện nguồn, dòng việc và trạng thái hợp lệ.
- Xác định khóa nghĩa vụ ổn định.
- Nếu sự kiện đã được xử lý: trả lại kết quả đã có, không ghi thêm.
- Nếu khóa nghĩa vụ đã có khoản hiệu lực tương đương: không tạo khoản thứ hai.
- Nếu có xung đột nội dung hoặc số tiền: chuyển đối soát, không tự chọn một số.
- Nếu là điều chỉnh được duyệt: tạo bút toán riêng trỏ khoản gốc.
```

Hai yêu cầu đến đồng thời cũng phải chịu cùng quy tắc duy nhất ở nơi ghi sổ. Chỉ kiểm tra “chưa thấy dòng phí” trên giao diện rồi cho cả hai yêu cầu cùng ghi sẽ vẫn có nguy cơ trùng.

### 8.3. Tách phí, thu trước, phải trả và hoàn

Trong nhánh thông thường, sau khi đủ điều kiện duyệt:

| Nội dung | Giá trị ĐV |
|---|---:|
| Phí thuộc A | 30 |
| Phí thuộc B | 80 + 40 = 120 |
| Tổng tài khoản K chịu | 150 |
| A đã nhận từ K theo giả định của nhánh | 150 |
| A phải trả B | 120 |
| A còn giữ trước khi trả B | 150 |
| A còn giữ sau khi đã trả đủ B | 30 |

Khoản **đã nhận 150** không tự chứng minh **phí hợp lệ 150**. Trước khi các dòng được duyệt, đó chỉ là khoản nhận trước theo giả định của bài; phải được đối chiếu với nghĩa vụ cuối cùng. Tương tự, “phải trả B 120” và “đã trả B 120” là hai dữ kiện khác nhau.

Quan hệ đối chiếu của nhánh hoàn tất là:

```text
Tổng phí hợp lệ = Phần A + Phần B = 30 + 120 = 150 ĐV
Tiền thuần A đã nhận = Khoản nhận - Khoản đã hoàn = 150 - 0 = 150 ĐV
Tiền thuần A đã nhận = Phần A + Đã trả B + Còn phải trả B
```

Nếu chưa trả B thì vế phải là `30 + 0 + 120`. Nếu đã trả đủ thì là `30 + 120 + 0`. Không cộng cả khoản phải trả ban đầu và khoản đã trả như hai chi phí riêng.

## 9. Sản phẩm mẫu: một phiếu có đính chính và các nhánh ngoại lệ

### 9.1. Luồng thông thường: có đính chính, không tăng phí

1. A-soạn lập `TASK-01/v1` từ bảng quan hệ có sẵn, với `L-B1 → CARD-C01` và `L-B2 → CARD-C02`.
2. A-duyệt kiểm tra quan hệ tham chiếu, danh sách trường được chia sẻ, bên nhận B và bảng giá bài tập; duyệt phát hành.
3. B-tiếp nhận tạo `ACK-01`, xác nhận đúng phiên bản và chấp thuận cả hai dòng.
4. Hệ thống nhận lại đúng `ACK-01`. Lần nhận được ghi trong nhật ký trao đổi, nhưng không có quyết định chấp thuận thứ hai và không có dòng phí mới.
5. B-phản hồi lập `REP-01/v1`. Sau đó B phát hiện câu mô tả nhãn của `L-B2` bị gõ nhầm, nên tạo `REP-01/v2`, chỉ rõ thay thế bản cũ và giữ nguyên các mã tham chiếu.
6. A-duyệt duyệt bản báo cáo hiện hành `REP-01/v2` cho từng dòng. Dòng nội bộ `L-A` cũng có sự kiện duyệt riêng.
7. Sổ phí ghi 30, 80 và 40 ĐV theo ba khóa nghĩa vụ. Gửi lại sự kiện duyệt không tăng tổng 150 ĐV.
8. A-đối soát ghi rõ K đã nộp bao nhiêu, A đã trả B bao nhiêu và số dư phải trả còn lại. Chỉ đóng phần đối soát khi các số phù hợp với trạng thái thực tế trong bộ đề.

Kết quả thiết kế cần đạt: ba thẻ vẫn có ba mã riêng; quan hệ cha–con không thay đổi; một phiếu có lịch sử xác nhận; báo cáo có hai phiên bản nhưng chỉ một bản hiện hành; ba dòng phí hợp lệ, tổng 150 ĐV.

### 9.2. Nhánh độc lập: rút `L-B2` trước khi được duyệt

Nhánh này bắt đầu lại từ `TASK-01/v1`, không cộng dồn với nhánh thông thường. Giả định K đã nộp trước 150 ĐV và chưa dòng nào của B được A duyệt. Theo quy tắc bộ đề, B đồng ý rút `L-B2` mà không phát sinh phí dòng này.

- A lập yêu cầu thay đổi, nêu rõ `L-B2` sẽ bị rút; không xóa hàng cũ khỏi lịch sử `v1`.
- A-duyệt phát hành `TASK-01/v2`: `L-B1` tiếp tục nghĩa vụ cũ, `L-B2` ở trạng thái rút phạm vi.
- B xác nhận chính `v2`. Một xác nhận `v1` đến muộn không đáp ứng việc này.
- Góc nhìn tác nghiệp hiện hành của B không còn quyền mở trường `F2` của `CARD-C02` từ dòng đã rút. Quyền đối với `L-B1` không bị mở rộng hoặc hủy nhầm.
- A vẫn có thể duyệt `L-B1` theo đúng căn cứ của phạm vi có hiệu lực. `L-B2` không tạo khoản phí tăng.
- Tổng phí cuối cùng là `30 + 80 = 110 ĐV`. Nghĩa vụ với B là 80 ĐV.
- K được hoàn 40 ĐV. Quyết định hoàn và khoản đã hoàn là hai sự kiện riêng; trước khi hoàn xong phải hiển thị **còn phải hoàn 40 ĐV**.

Sau khi đã hoàn đủ 40 ĐV và đã trả B 80 ĐV:

```text
Phí hợp lệ: 30 + 80 = 110 ĐV
Thuần nhận từ K: 150 - 40 = 110 ĐV
A giữ lại: 110 - 80 = 30 ĐV
Còn phải trả B: 0 ĐV
Còn phải hoàn K: 0 ĐV
```

Nếu báo cáo tài chính giả lập từng ghi tạm phí 150 trước khi rút dòng, khoản điều chỉnh `-40` phải trỏ khoản gốc của `L-B2`. Không xóa khoản gốc và không vừa giảm hai lần nghĩa vụ vừa tạo hai khoản hoàn.

### 9.3. Nhánh sai tham chiếu

B gửi báo cáo có `CARD-C02` nhưng dòng khai báo là `L-B1`, trong khi dữ kiện cố định quy định `L-B1 → CARD-C01`.

Hệ thống giữ báo cáo để kiểm tra, đánh dấu lỗi tham chiếu và không duyệt tự động dòng đó. A không đổi quan hệ thẻ để “làm cho khớp” báo cáo. B phải tạo phiên bản báo cáo đính chính đúng mã, giữ liên kết tới bản bị thay thế và lý do sửa. Không có phí mới chỉ vì thêm phiên bản báo cáo.

### 9.4. Nhánh từ chối một phần

Nếu B chấp thuận `L-B1` nhưng từ chối `L-B2`, trạng thái của phiếu là chấp thuận một phần, không phải chấp thuận đầy đủ. Ghi lý do từ chối theo mã lý do hành chính của bộ đề, chẳng hạn thiếu quyền với trường `F2`. A phải quyết định phạm vi mới và duyệt lại nếu cần. Chưa có quyết định phù hợp thì không coi `L-B2` là hoàn thành và không suy ra nghĩa vụ phí từ sự im lặng.

### 9.5. Bộ đầu ra nghiệm thu của nhánh thông thường

Đầu vào dùng nguyên bộ dữ kiện ở mục 2 và chuỗi sự kiện EV-01 đến EV-07. Chốt sản phẩm sau khi A đã duyệt đủ ba dòng, K đã nộp 150 ĐV, A chưa trả B và không có hoàn K trong nhánh này. Đây là ảnh chụp hành chính giả lập; các khoản sẽ chỉ đổi khi có sự kiện tài chính đã được đối chiếu, không từ một báo cáo mới.

| Thành phần bàn giao | Kết quả hoàn chỉnh tại mốc chốt | Bằng chứng và việc còn mở |
|---|---|---|
| Sổ tham chiếu | CASE-01 có CARD-P01; CARD-C01 và CARD-C02 cùng trỏ CARD-P01 theo dữ kiện cố định | Giữ ba mã riêng và chủ sở hữu A; không tạo quan hệ mới từ lần gửi |
| Sổ phạm vi | TASK-01/v1 có L-B1 → CARD-C01/F1 và L-B2 → CARD-C02/F2; B chấp thuận cả hai | ACK-01 đúng v1, dấu nội dung và tài khoản có quyền; nhận lặp ACK-01 chỉ thêm dấu vết |
| Sổ phản hồi | REP-01/v2 là bản hiện hành, thay REP-01/v1 vì sửa diễn đạt | Giữ hai phiên bản, tác giả B và lý do; quyết định A duyệt đúng v2 theo từng dòng |
| Sổ phí | Ba nghĩa vụ L-A = 30, L-B1 = 80, L-B2 = 40; tổng 150 ĐV | Một khóa ổn định cho mỗi dòng; sự kiện EV-07 nhận lại không thêm khoản ghi tăng |
| Sổ tiền K | Đã nhận 150, đã hoàn 0, còn phải hoàn 0 ĐV | Có bản ghi khoản nhận trong bộ đề; phí được giải thích bởi ba quyết định hợp lệ, không suy từ đã thu |
| Sổ nghĩa vụ A–B | B được hưởng 120, A đã trả 0, còn phải trả 120 ĐV; A đang giữ 150 = phần A 30 + phải trả B 120 | A-đối soát tiếp tục theo dõi khoản phải trả; không báo đã thanh toán đối tác |
| Bản quyền truy cập | B chỉ thao tác F1/F2 và dòng được giao; không được đọc K hoặc L-A | Bản phát hành có danh sách trường, quyết định quyền từng hành động; lịch sử được xem bằng quyền riêng |
| Biên bản kết luận | Đã đối chiếu phạm vi và phản hồi hành chính; số phí khớp, chưa trả B | A-duyệt chịu trách nhiệm nội dung duyệt; A-đối soát giữ việc tài chính còn mở; không đóng tất cả chỉ vì phiếu xong |

Bốn lựa chọn thiết kế cần giải thích được:

1. **Quan hệ nguồn độc lập với phạm vi giao việc:** CARD-C02 vẫn thuộc CARD-P01 ngay cả khi L-B2 bị rút. Nhờ vậy việc thu hẹp quyền không phá lịch sử hay đổi cha để hợp thức hóa một báo cáo sai.
2. **Xác nhận ràng buộc nội dung và từng dòng:** TASK-01/v1 cùng dấu nội dung, quyết định dòng và tài khoản cho biết B đã nhận chính xác điều gì. Một ACK thiếu phiên bản hoặc của v1 không đủ để xác nhận v2.
3. **Nghĩa vụ phí ổn định, sự kiện trao đổi có thể nhiều lần:** MSG, ACK và REP có đời sống riêng; dùng khóa phí theo dòng/nghĩa vụ giữ đúng 150 ĐV khi ACK lặp hoặc báo cáo có v2.
4. **Đóng theo sản phẩm và bằng chứng của từng sổ:** A có thể duyệt phản hồi trong khi vẫn phải trả B 120 ĐV. Nhánh rút dòng phải giữ khoản phải hoàn K cho đến khi giao dịch thành công, tránh coi tiền đang giữ là toàn bộ phần A được hưởng.

Bộ tiêu chí nghiệm thu có thể đưa vào buổi rà soát mô hình:

| Mã | Given — dữ kiện đã có | When — sự kiện kiểm tra | Then — đầu ra quan sát được |
|---|---|---|---|
| AC-01 | Ba thẻ và quan hệ cố định, TASK-01/v1 đã được A-duyệt phát hành | B có quyền xác nhận hai dòng đúng dấu nội dung | Ghi một ACK có hai quyết định; giữ ba thẻ, một phiếu, hai dòng B; chưa ghi phí chỉ từ ACK |
| AC-02 | ACK-01 đã được lưu; REP-01/v1 được B đính chính thành v2, không đổi phạm vi | Nhận lại ACK-01 rồi A duyệt đúng báo cáo v2 | Một chấp thuận phạm vi; hai bản báo cáo còn truy được; ba dòng phí tổng 150 ĐV sau đủ các quyết định, không tăng theo bản báo cáo |
| AC-03 | Nhánh độc lập 9.2: v2 rút L-B2 và giữ L-B1; chưa có xác nhận v2 | ACK của v1 đến muộn | Lưu phản hồi cũ như lịch sử, không xác nhận v2 hay hồi sinh L-B2; A tiếp tục theo dõi xác nhận bản mới |
| AC-04 | Nhánh 9.2 đã hợp lệ, K nộp 150, được duyệt hoàn 40 nhưng chưa có bằng chứng chi | Chốt sổ khi A cũng chưa trả B | Phí 110; giữ tiền 150; còn phải hoàn K 40, phải trả B 80; 150 = phần A 30 + 80 + 40; không báo đã hoàn/đã trả |
| AC-05 | B chỉ có quyền tác nghiệp L-B1 theo phạm vi mới, không có quyền lịch sử mở rộng | B mở F2 của CARD-C02 bằng một tham chiếu cũ | Từ chối truy cập ngoài phạm vi, lưu kết quả kiểm tra quyền; vẫn giữ dữ liệu và lịch sử nguồn, không xóa thẻ |

**Trường hợp biên cần giữ mở:** Nếu chỉ biết một lệnh hoàn 40 ĐV đã được gửi nhưng phản hồi còn mơ hồ, không kết luận chắc chắn tiền chưa ra hoặc đã ra. Sổ đang ghi chưa có khoản chi đã xác nhận; giữ hồ sơ đối soát có chủ, mã giao dịch gốc và khoản cần xác minh. Không tạo lệnh mới khác mã để vượt việc chưa rõ, không dùng ảnh chụp này như số liệu sau hoàn. Tương tự, khóa quyền mới không chứng minh mọi bản dữ liệu B từng được phép nhận đã biến mất; phạm vi không quan sát được cần được ghi rõ trong việc rà soát.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả trong bộ đề | Cách sửa mô hình |
|---|---|---|
| Dùng thẻ cha và mỗi thẻ con như một lần tính phí riêng | Có thêm phí ngoài ba dòng đã thỏa thuận | Tách `card_id` khỏi khóa nghĩa vụ phí; định nghĩa đơn vị đếm |
| Chỉ lưu một cờ `received=true` | Không biết B nhận bản nào, nhận dữ liệu hay nhận phạm vi | Xác nhận có phiên bản, dấu nội dung và quyết định theo dòng |
| Tự gán phản hồi thiếu phiên bản vào bản mới nhất | Phản hồi `v1` có thể tác động sai `v2` | Chờ đối chiếu, không đoán phiên bản |
| Ghi đè báo cáo sai | Mất khả năng giải thích ai sửa nội dung nào | Tạo phiên bản thay thế, giữ lý do và tác giả |
| Mỗi lần nhận thông điệp đều tăng phí | Gửi lại thành thu trùng | Khóa nghĩa vụ ổn định và nhận diện sự kiện đã xử lý |
| Thu hồi quyền trên màn hình nhưng không kiểm tra khi mở đường dẫn | B còn đọc dữ liệu ngoài phạm vi | Kiểm tra quyền tại từng yêu cầu truy cập |
| Xóa dòng bị rút khỏi cả lịch sử | Không giải thích được xác nhận và khoản thu trước | Giữ dòng lịch sử, ghi quyết định rút và điều chỉnh riêng |
| Cho B sửa dữ liệu nguồn của A | Không phân biệt sai nguồn với sai phản hồi | Tách quyền phản hồi của B và quyền phát hành của A |
| Dùng khoản đã thu làm tổng phí cuối cùng | Rút dòng nhưng vẫn báo nghĩa vụ 150 | Đối chiếu phí hợp lệ, thu trước, hoàn, phải trả và đã trả |
| Dùng nhật ký như bản sao toàn bộ dữ liệu | Mở rộng phạm vi người xem không cần thiết | Ghi tham chiếu và lý do đủ dùng, kiểm soát quyền với nội dung gốc |

## Bài thực hành

Mỗi bài dưới đây là một nhánh độc lập với dữ kiện tự chứa. Các mã giống ca mẫu chỉ để đối chiếu khái niệm, không cộng dồn tiền hoặc quyết định giữa các bài. Chỉ dùng bản ghi thẻ giấy phi sinh học, không thêm trường chuyên môn hay suy diễn sang đối tượng vật lý.

### Bài 1. Phân loại mã

Trong ca riêng CASE-EX1, CARD-C01 là một thẻ tham chiếu; TASK-01/v1 là bản phát hành của phiếu; MSG-02 là một lần gửi điện tử; ACK-01 là xác nhận; REP-01/v2 là bản báo cáo; L-B1 là dòng việc. Bảng giá giả lập đã duyệt quy định 80 ĐV cho dòng, chỉ ghi một lần cho cùng nghĩa vụ. Chưa có quyết định duyệt phản hồi đủ căn cứ ghi phí hoặc khoản thu nào.

Lập bảng sáu mã, nêu đối tượng và mã nào gắn với phiên bản. Với mỗi loại mã, giải thích vì sao tạo thêm mã hoặc nhận thêm bản tin cùng phạm vi chưa đủ để ghi 80 ĐV; nêu căn cứ còn thiếu trước ghi phí.

### Bài 2. Chọn hành động theo phiên bản

Trong CASE-EX2, TASK-01/v1 có L-B1/F1 và L-B2/F2. A đã phát hành v2 rút L-B2; L-B1 tiếp tục cùng nghĩa vụ cũ. B chỉ có quyền tác nghiệp phần hiện hành, không có quyền xem lịch sử mở rộng. B gửi xác nhận chỉ có task_id=TASK-01, không có revision, dấu nội dung hay quyết định từng dòng. A chưa có ACK hợp lệ cho v2 và chưa ghi phí.

Lập dòng ngoại lệ gồm trạng thái xử lý, dữ kiện cần bổ sung, chủ theo dõi A và bước B cần thực hiện theo quyền. Nêu điều không được tự suy ra về v2/L-B2/phí và kết quả khi B tiếp tục mở F2 qua tham chiếu cũ.

### Bài 3. Tính nghĩa vụ và số dư

Ca riêng CASE-EX3 đã được hai bên xác nhận rút L-B2 không phí. Nghĩa vụ còn hợp lệ: phần A 30 ĐV, phần B 80 ĐV; không khoản nào khác. K đã nộp 150 ĐV. Tổng hoàn K được duyệt là 40 ĐV, mới có giao dịch hoàn thành công 10 ĐV; A đã trả B thành công 50 ĐV trong nghĩa vụ 80 ĐV. Mọi giao dịch nêu trên đã đối chiếu, không có giao dịch đang chờ khác.

Tính phí hợp lệ, còn phải hoàn K, còn phải trả B và tiền A đang giữ. Phân rã tiền đang giữ thành phần A, phải trả B và phải hoàn K; giải thích vì sao không coi toàn bộ tiền giữ là phần A được hưởng và không báo đã hoàn đủ 40 ĐV.

### Bài 4. Thiết kế tiêu chí tổng hợp

Ca riêng CASE-01 có TASK-01/v1, L-B1 thuộc B, tham chiếu CARD-C01, giá 80 ĐV theo PRICE-DEMO-v1. A-duyệt có quyền đã duyệt báo cáo đúng phiên bản. Sự kiện EV-FEE-01 đủ căn cứ ghi phí với khóa CASE-01/TASK-01/L-B1/B/BASE, số tiền 80 ĐV; sổ chưa có dòng cho khóa này. Hai lần nhận đúng cùng sự kiện và nội dung tới gần như đồng thời. B vẫn chỉ được phản hồi, không được sửa thẻ nguồn A. Không có thu/chi nào.

Viết hai tiêu chí Given–When–Then: một kiểm soát ghi tăng duy nhất tại nơi ghi sổ và dấu vết cả hai lần nhận; một kiểm soát B đề nghị sửa thẻ A để khớp phản hồi. Liệt kê bộ bằng chứng để người kiểm tra kết luận không nhân phí và không sửa nguồn trái quyền.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:**

| Mã | Đối tượng nhận diện | Thông tin phiên bản | Vì sao chưa tự ghi phí? |
|---|---|---|---|
| CARD-C01 | Thẻ tham chiếu | Mã trong đề không chứa số bản | Chỉ là đối tượng tham chiếu, không phải quyết định duyệt dòng |
| TASK-01/v1 | Bản phát hành của phiếu TASK-01 | v1 là bản phát hành cụ thể | Phát hành chưa chứng minh phản hồi đã được duyệt |
| MSG-02 | Lần phát thông điệp | Mã lần gửi phải liên kết tới đúng bản, không thay số bản | Gửi lại không tạo nghĩa vụ mới |
| ACK-01 | Xác nhận | Cần trỏ đúng phiên bản phiếu và từng dòng | Nhận dữ liệu/chấp thuận phạm vi chưa là duyệt phản hồi |
| REP-01/v2 | Phiên bản báo cáo | v2, cần giữ bản bị thay thế | Nộp hoặc đính chính báo cáo chưa là căn cứ ghi tăng mới |
| L-B1 | Dòng việc ổn định | Phạm vi của dòng được tham chiếu qua bản phiếu | Có dòng và giá 80 chưa đủ; cần sự kiện duyệt phù hợp |

Việc phát sinh mã phụ hoặc phiên bản mới không tự tạo nghĩa vụ phí. Cần phản hồi đúng dòng, phiên bản, người duyệt có quyền và sự kiện duyệt đáp ứng chính sách để ghi đúng khóa nghĩa vụ một lần.

**Bài 2:** Chuyển chờ đối chiếu vì xác nhận mơ hồ. Cần phiên bản, dấu nội dung, quyết định từng dòng và người xác nhận có thẩm quyền. A giữ chủ theo dõi ngoại lệ và đề nghị B gửi xác nhận có thẩm quyền cho đúng v2. Không tự gắn xác nhận vào `v2`, không đánh dấu `L-B2` được chấp thuận lại và không tạo phí. Truy cập tác nghiệp F2 theo tham chiếu cũ bị từ chối theo quyền hiện hành; việc đó không xóa dữ liệu hay lịch sử.

**Bài 3:** Phí hợp lệ 110 ĐV; còn phải hoàn `40 - 10 = 30 ĐV`; còn phải trả B `80 - 50 = 30 ĐV`. Tiền A còn giữ là `150 - 10 - 50 = 90 ĐV`, gồm `30 ĐV` phần A, `30 ĐV` còn phải trả B và `30 ĐV` còn phải hoàn K. Phần chưa hoàn không được coi là doanh thu của A.

**Bài 4:** Khi một quyết định duyệt hợp lệ cho `L-B1` đã được tiếp nhận, nếu cùng sự kiện được xử lý hai lần thì sổ chỉ có một khoản hiệu lực 80 ĐV cho khóa `CASE-01/TASK-01/L-B1/B/BASE`. Cả hai lần yêu cầu đều có kết quả xử lý truy được; lần lặp trả về tham chiếu khoản đã có hoặc kết quả không tạo mới. Quy tắc duy nhất vẫn giữ khi hai yêu cầu cạnh tranh, không dựa riêng vào kiểm tra trên giao diện. Không phát sinh thêm 80 ĐV. Tiêu chí thứ hai: Given B không sở hữu quyền sửa thẻ A, When B yêu cầu đổi CARD-C01 để khớp phản hồi, Then từ chối ghi nguồn và mở đề nghị đối chiếu cho A; B có thể đính chính báo cáo của mình đúng quyền. Bằng chứng gồm bản phát hành, quyết định duyệt, sự kiện EV-FEE-01, khóa nghĩa vụ và dòng 80 ĐV, kết quả hai lần nhận, nhật ký từ chối sửa và tham chiếu đề nghị; không dùng việc từ chối như lý do mất dấu phản hồi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai thẻ con của cùng thẻ cha không tự chứng minh có hai dòng phí hoặc hai phiếu giao việc?
2. Dấu nội dung đúng có đủ chứng minh người gửi được quyền xác nhận không? Cần giữ thêm điều gì?
3. B đã nhận dữ liệu nhưng chỉ chấp thuận một trong hai dòng. Phiếu và trách nhiệm phần còn lại phải phản ánh thế nào?
4. REP-01/v2 thay v1 do sửa diễn đạt, không đổi phạm vi. Điều gì cần giữ trong lịch sử và điều gì không tự phát sinh?
5. A đã nhận 150 ĐV, rút một dòng làm phí còn 110 ĐV. Vì sao duyệt hoàn 40 ĐV không cho phép ghi ngay tiền thuần đã nhận là 110 ĐV?
6. AuditEvent và bằng chứng nguồn gốc phiên bản có vai trò khác nhau ra sao; vì sao không nên sao toàn bộ dữ liệu vào nhật ký chung?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Thẻ, dòng nghĩa vụ và phiếu có khóa cùng vòng đời khác nhau. Quan hệ cha–con chỉ là tham chiếu cố định; việc và phí cần phạm vi cùng quyết định riêng, nên đếm theo khóa của đúng tầng thay vì số nút con.
2. Không. Dấu nội dung chỉ giúp đối chiếu bản phát hành có giống nhau hay không. Phải kiểm tra danh tính, tổ chức, vai trò, phạm vi và quyền tại hành động; giữ phiên bản, dấu nội dung, quyết định theo dòng và tài khoản xác nhận để truy vết.
3. Phiếu hiển thị chấp thuận một phần với trạng thái từng dòng. A giữ đầu mối theo dõi dòng chưa được nhận, có lý do và bước rà soát phạm vi; không coi im lặng là hoàn thành hoặc cho phát sinh phí chỉ từ nhận dữ liệu.
4. Giữ v1, v2, quan hệ thay thế, tác giả và lý do sửa; quyết định duyệt phải chỉ đúng bản hiện hành. Đính chính không tự tạo dòng việc mới, đổi quan hệ thẻ hoặc thêm khoản ghi tăng vì nghĩa vụ vẫn như cũ.
5. Phê duyệt mới xác lập việc cần hoàn; số chi thực tế chỉ tăng khi giao dịch thành công được đối chiếu. Trước đó sổ vẫn giữ khoản nhận 150 và phải hoàn 40. Không xóa dấu vết nhận trước hoặc coi số phải hoàn đã ra khỏi tiền đang giữ.
6. Dấu vết nguồn gốc giải thích hoạt động/người tạo hay sửa một phiên bản; nhật ký an ninh ghi sự kiện truy cập, thao tác và kết quả kiểm soát. Hai lớp bổ trợ, không thay quyền duyệt hoặc chứng từ. Ghi tham chiếu tối thiểu và cấp quyền riêng cho nội dung giúp tránh lộ dữ liệu qua nhật ký.

</details>

## Checklist nghiệm thu

- [ ] Tiêu đề giữ danh mục; toàn bộ tình huống chỉ là bản ghi/thẻ phi sinh học, không có hướng dẫn thao tác thực tế.
- [ ] Hồ sơ, thẻ, quan hệ cha–con, phiếu, dòng việc, lần gửi, xác nhận, báo cáo và nghĩa vụ phí có khóa riêng.
- [ ] Quan hệ cha–con đúng dữ kiện cố định; không bị sửa để hợp thức hóa phản hồi sai tham chiếu.
- [ ] Phiếu phát hành có phiên bản, dấu nội dung, người duyệt, bên nhận và danh sách trường theo dòng.
- [ ] Xác nhận ghi riêng nhận dữ liệu và chấp thuận phạm vi; thiếu phiên bản thì chuyển đối chiếu, không đoán bản mới.
- [ ] Dòng chưa được chấp thuận hoặc phản hồi chưa đúng vẫn có chủ việc, lý do và bước theo dõi.
- [ ] Báo cáo đính chính giữ bản trước, tác giả và quan hệ thay thế; A không sửa nội dung rồi gắn tên B.
- [ ] Gửi lặp và hai lần nhận đồng thời giữ một khoản ghi tăng cho cùng khóa nghĩa vụ ổn định, có kết quả truy vết từng lần nhận.
- [ ] Quyền xem/sửa được kiểm tra theo hành động và phạm vi hiện hành, kể cả khi mở tham chiếu cũ; quyền lịch sử không mặc định.
- [ ] Nhánh đầy đủ đối chiếu 150 = A30 + B120; khoản phải trả B không bị cộng đôi với khoản đã trả.
- [ ] Nhánh rút L-B2 độc lập đối chiếu phí 110, phải hoàn K40; phần chưa có chứng từ chi không bị báo đã hoàn hoặc đã trả.
- [ ] Nhật ký giữ nguồn/phiên bản/quyền/kết quả tối thiểu; biên bản ghi rõ việc nào đóng, việc tài chính hay quyền nào còn mở.

## Tóm tắt

Một quan hệ cha–con được cho sẵn chỉ giải thích liên kết giữa các bản ghi. Phiếu giao việc điện tử cần thêm bên chịu trách nhiệm, phạm vi theo dòng, phiên bản phát hành, xác nhận có thẩm quyền và lịch sử thay thế. Quyền xem phải theo đúng phạm vi còn hiệu lực. Phí phải theo nghĩa vụ ổn định đã được duyệt, tách khỏi số thẻ, số thông điệp và số phiên bản báo cáo.

Trong bộ đề, nhánh đầy đủ có tổng 150 ĐV, gồm A 30 và B 120. Nhánh rút `L-B2` độc lập có tổng 110 ĐV, gồm A 30 và B 80, kèm nghĩa vụ hoàn 40 ĐV nếu K đã nộp 150. Mọi con số chỉ đúng trong giả định đóng của bài tập và không dùng làm hướng dẫn vận hành ngoài phạm vi dữ liệu hành chính mô phỏng này.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng để đối chiếu cách biểu diễn dữ liệu, không phải để suy ra kỹ thuật chuyên môn. Tên bảng, mã trạng thái, quy tắc giá và điều kiện duyệt của bộ đề là mô hình nội bộ giả lập, không phải schema hoặc chính sách do FHIR quy định.

1. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): tra cách tách công việc, bên phụ trách, đầu vào/đầu ra và trạng thái; đối chiếu phiếu giao việc với hoạt động mà nó theo dõi.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra nguồn gốc của một phiên bản, hoạt động và chủ thể liên quan để thiết kế dấu vết tạo/đính chính báo cáo.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra nhật ký an ninh, tác nhân thao tác, kết quả và phạm vi truy cập; không dùng nhật ký thay cho quyền duyệt.
4. [HL7 FHIR R4 — ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): tra dữ liệu hành chính làm căn cứ tính phí, phân biệt với giao dịch tiền; bảng 150/110 ĐV và khóa chống trùng vẫn là giả định riêng của bài.
