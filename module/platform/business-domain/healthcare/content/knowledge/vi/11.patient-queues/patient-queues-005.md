# Chuyển hàng đợi khi phòng khám đổi hoặc đóng đột xuất

> **Trọng tâm:** Chuyển một mục hàng đợi là bàn giao trách nhiệm phục vụ, không chỉ đổi mã phòng trên màn hình. Đích phải xác nhận nhận và có năng lực vận hành phù hợp; thứ tự gốc, trạng thái đang xử lý và lịch sử thay đổi phải còn truy vết được. Không được để việc đóng phòng làm mất người đang chờ.
>
> Toàn bộ mã, thời gian, con số và quy tắc trong bài là **giả lập để học phân tích nghiệp vụ**. Bài chỉ bàn về vận hành hàng đợi, không phân loại lâm sàng, không xác định mức độ khẩn cấp và không hướng dẫn chẩn đoán hoặc điều trị. Quy tắc giả lập không thay thế quy trình được cơ sở phê duyệt.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt đổi địa điểm phục vụ của cùng hàng đợi với chuyển mục chờ sang một hàng đợi khác.
2. Mô tả điều kiện được chuyển: mục chờ hợp lệ, đúng thẩm quyền, phòng đích đang nhận, có năng lực và có chỗ được giữ cho giao dịch.
3. Thiết kế bàn giao hai phía mà mỗi mục chỉ có một nơi chịu trách nhiệm phục vụ ở một thời điểm.
4. Tính lại thứ tự hiển thị theo quy tắc giả lập nhưng giữ nguyên thời điểm bắt đầu chờ và thứ tự gốc.
5. Xử lý chuyển một phần, thông báo thất bại, yêu cầu lặp, phòng đích đóng tiếp và mục đã được gọi nhưng chưa xác nhận.
6. Đối chiếu trước và sau sự cố để chứng minh không mất, không nhân đôi và không tự hủy lượt khám, chỉ định hay khoản thu.

## 1. Bối cảnh và phạm vi

Phạm vi module **BUSINESS_DOMAIN_HEALTHCARE** là phân tích vận hành cơ sở y tế từ đặt lịch, tiếp nhận, quản lý lượt khám đến chỉ định dịch vụ, trả kết quả, cấp phát thuốc, viện phí và đối chiếu quyền lợi bảo hiểm. Trong bài này, chỉ các mối liên kết cần thiết để chuyển hàng đợi được sử dụng. Không chuyển một sự cố đổi phòng thành thay đổi phạm vi dịch vụ hoặc quyết định chuyên môn.

## 2. Nhận diện đúng đối tượng cần thay đổi

### 2.1. Đổi phòng không phải lúc nào cũng là đổi hàng đợi

| Tình huống | Thay đổi nghiệp vụ | Điều cần giữ |
|---|---|---|
| Cùng đơn vị phục vụ chuyển từ phòng R-A sang R-B, giữ cùng đội vận hành và cùng hàng đợi Q-A | Đổi địa điểm của hàng đợi trong một khoảng hiệu lực | Mã mục chờ, thứ tự, nơi chịu trách nhiệm và lịch sử địa điểm |
| Q-A ngừng hoạt động, Q-B nhận một số người chờ | Bàn giao từng mục từ Q-A sang Q-B | Danh tính mục chờ, thời gian chờ gốc, vết chuyển và xác nhận đích |
| Một phần Q-A sang Q-B, phần còn lại sang Q-C | Chuyển tách lô theo phương án được duyệt | Ánh xạ từng mục sang đúng đích; không coi cả lô thành công khi còn mục bị giữ |
| Chưa có phòng nào đủ điều kiện nhận | Giữ chờ có người phụ trách bàn giao | Người chờ vẫn xuất hiện trong danh sách tồn; không bị đánh dấu hoàn thành hoặc tự vắng mặt |

Nếu chỉ đổi địa điểm, vẫn cần xác nhận phòng mới sẵn sàng, cập nhật chỉ dẫn và kiểm tra người đã được gọi. Tuy nhiên, không tạo giao dịch chuyển hàng đợi giả chỉ để đổi nhãn phòng. Ngược lại, nếu đổi cả bên nhận trách nhiệm, sửa trường `room_id` là không đủ.

### 2.2. Không gộp nhầm các thực thể

| Thực thể | Ý nghĩa trong bài | Tác động mặc định của đổi/đóng phòng |
|---|---|---|
| Hồ sơ người bệnh | Định danh người đã được tiếp nhận | Không tạo hồ sơ mới; không tự gộp hồ sơ nghi trùng |
| Lịch hẹn | Cam kết thời gian/dịch vụ trước buổi đến | Không tự hủy hoặc đặt lại chỉ vì đổi phòng |
| Lượt khám | Ngữ cảnh phục vụ của lần đến | Giữ liên kết; chưa được phép chuyển thành hoàn thành/hủy chỉ do bàn giao |
| Mục hàng đợi | Một đơn vị chờ thực hiện một công việc trong một bước | Là đối tượng được giữ, chuyển hoặc đối soát |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ theo quy trình riêng | Không tự thay mã, số lượng hay bên thực hiện khi chỉ chuyển mục chờ |
| Kết quả | Đầu ra gắn với công việc đã thực hiện | Không sửa nội dung hay phiên bản vì người chờ đổi phòng |
| Chứng từ thu, phân bổ quyền lợi | Theo dõi tiền đã thu và phần từng bên chịu | Không phát sinh thu lại, hoàn tiền hay phân bổ lại tự động |

Một người có thể có nhiều mục hàng đợi cho các công việc khác nhau. Lệnh chuyển phải định danh **mục chờ**, không dùng mỗi mã hồ sơ để chuyển tất cả công việc của người đó. Nếu phát hiện hai hồ sơ nghi trùng, chỉ ghi nhận để xử lý theo luồng đối chiếu hồ sơ riêng; không dùng chuyển hàng đợi làm thao tác gộp hồ sơ.

## 3. Các bất biến phải thống nhất trước khi dựng màn hình

Bất biến là điều vẫn phải đúng khi nhân viên bấm lặp, mất kết nối hoặc phòng đóng tiếp.

- **Không mất người chờ:** Mọi mục trong phạm vi sự cố phải có kết cục rõ: đã chuyển, đang giữ có người chịu trách nhiệm, hoặc đã kết thúc theo một nghiệp vụ riêng có bằng chứng. Không có nhóm “không còn trên màn hình nên coi như xong”.
- **Một quyền gọi phục vụ:** Mỗi mục có tối đa một hàng đợi được phép gọi/nhận phục vụ. Việc đích giữ chỗ chưa tạo quyền gọi.
- **Có bên chịu trách nhiệm:** Khi nguồn đã đóng, danh sách tồn vẫn thuộc đầu mối bàn giao. Đóng phòng vật lý không đồng nghĩa xóa hàng đợi nghiệp vụ.
- **Có nhận mới có giao:** Chỉ ghi nhận chuyển thành công khi có xác nhận đích còn hiệu lực, quyền phê duyệt hợp lệ và kiểm tra phiên bản đạt yêu cầu.
- **Lịch sử không bị thay:** Giữ nguồn ban đầu, nguồn ngay trước lần chuyển, đích, lý do, thời điểm, người duyệt và chuỗi lần chuyển. Không ghi đè nguồn ban đầu bằng đích mới.
- **Không xóa thời gian đã chờ:** Thời điểm bắt đầu chờ gốc không đổi. Thời điểm vào đích là dữ kiện bổ sung, không thay thế dữ kiện gốc.
- **Không suy diễn hoàn tất:** Đóng phòng, gửi thông báo thành công hoặc người chưa xuất hiện ở đích không chứng minh công việc đã được phục vụ.
- **Không đổi nghĩa công việc:** Đổi phòng không tự đổi chỉ định, kết quả, trạng thái thu tiền hoặc phần chi trả của người bệnh/bảo hiểm/bên khác.

Trong thiết kế dữ liệu, một mục có thể có nhiều bản ghi lịch sử. “Một quyền gọi” không có nghĩa phải xóa bản ghi ở nguồn; nguồn giữ bản ghi đã chuyển nhưng không còn được thao tác phục vụ trên đó.

## 4. Quy tắc vận hành giả lập dùng xuyên suốt bài

Các quy tắc sau được giả định là đã được cơ sở mô phỏng phê duyệt để người học có đáp án xác định:

1. Nhân viên điều phối được đóng băng gọi số khi phát hiện phòng ngừng hoạt động và phải ghi mã sự cố. Đóng băng để chặn thao tác mới, không phải phê duyệt chuyển.
2. Trưởng ca vận hành duyệt phạm vi, đích, cách xếp thứ tự và cách xử lý mục ngoại lệ. Mọi chuyển đích ngoài phương án phải xin duyệt lại.
3. Người được phân quyền của từng đích xác nhận nhận, bao gồm loại công việc có thể tiếp nhận, ca đang hoạt động và số chỗ nhận thêm. Nguồn không được tự thay cho xác nhận này.
4. Chỉ mục `WAITING` chưa có người nhận xử lý mới được chuyển tự động theo phương án đã duyệt. Mục `CALLED` chưa xác nhận hoặc `IN_PROGRESS` đi qua đối soát riêng với nhân sự phụ trách; không chuyển hàng loạt.
5. Trong ví dụ, các mục đều cùng nhóm vận hành, không có phân loại ưu tiên lâm sàng. Ở từng đích, xếp tăng dần theo `original_wait_started_at`, rồi mã thứ tự gốc để phá hòa. Không tự cho mục chuyển đến đứng trước toàn bộ mục sẵn có hoặc xuống cuối chỉ vì vừa chuyển.
6. Khi chia sang nhiều đích, giữ thứ tự tương đối của các mục cùng đi vào một đích. Hai hàng đợi song song không có cam kết gọi chung một thứ tự toàn cơ sở; hạn chế này phải được trình bày khi duyệt phương án.
7. Chỗ được đích giữ chỉ có hiệu lực trong thời hạn ghi trên xác nhận. Hết hạn, đích thay đổi phiên bản năng lực hoặc thu hồi nhận thì không được chốt giao dịch cũ.
8. Không có đích phù hợp thì tiếp tục giữ chờ, giao đầu mối và hẹn thời điểm cập nhật trạng thái. Không tự chuyển sang vắng mặt, hủy lịch hoặc chuyển dịch vụ khác.

Nếu cơ sở thực có các nhóm ưu tiên vận hành đã được duyệt, BA phải thu thập rõ cách hợp nhất nhóm, cách phá hòa và thẩm quyền thay đổi. Bài này không định nghĩa nhóm ưu tiên lâm sàng và không dùng người điều phối để tự quyết định nhóm đó.

## 5. Kiểm tra năng lực và chỗ nhận của đích

Một phòng “đang mở” chưa đủ để nhận mọi loại mục chờ. Tại thời điểm nhận, phải kiểm tra tối thiểu:

| Nhóm điều kiện | Câu hỏi nghiệp vụ cần trả lời | Bằng chứng lưu cùng giao dịch |
|---|---|---|
| Địa điểm và thời gian | Phòng có hoạt động ở thời điểm chuyển? Có dự kiến kết thúc nhận trước khi xử lý lô? | Phiên bản trạng thái phòng, khoảng hiệu lực |
| Phạm vi công việc | Đích được cấu hình nhận đúng mã công việc/dịch vụ của từng mục? | Mã cấu hình tương thích đã được duyệt |
| Nhân sự | Có người được phân công và được phép nhận công việc trong ca? | Ca và vai trò nhận, không chỉ tên người bấm |
| Phương tiện vận hành | Các điều kiện vận hành cần thiết được đầu mối phụ trách xác nhận sẵn sàng? | Mã kiểm tra sẵn sàng của đích |
| Chỗ nhận thêm | Sau khi trừ người đang chờ và các chỗ đã giữ, còn nhận thêm bao nhiêu mục? | Số lượng giữ, thời hạn giữ, mã xác nhận |
| Quyền dữ liệu | Nhân sự đích có quyền xem thông tin tối thiểu cho nhiệm vụ nhận? | Phạm vi quyền, căn cứ cấp và thời hạn nếu có |

“Năng lực” ở đây là điều kiện vận hành đã được người có trách nhiệm xác nhận, không phải đánh giá tình trạng sức khỏe của người bệnh. BA không tự kết luận hai phòng thay thế nhau chỉ vì có tên gần giống nhau.

Trong ví dụ, **chỗ nhận thêm** là số mục chờ có thể bổ sung ngay theo giới hạn danh sách chờ đã duyệt, không phải số lượt có thể phục vụ mỗi giờ. Nếu dùng dự báo thời gian phục vụ để lập kế hoạch thì phải ghi đó là ước tính riêng, không coi số chỗ là cam kết thời gian hoàn thành.

Đích có thể chấp nhận một phần. Ví dụ nhận 3 trong 6 mục phải trả danh sách chính xác 3 mã được giữ chỗ, không chỉ trả lời “đã nhận lô”. Nhóm chưa được nhận vẫn thuộc danh sách tồn ở nguồn/đầu mối bàn giao.

## 6. Quy trình bàn giao có xác nhận hai phía

### 6.1. Các bước nghiệp vụ

**Bước 1 — Ghi nhận và đóng băng phạm vi ảnh hưởng.**

- Tạo mã sự cố, ghi thời điểm phát hiện, phòng/hàng đợi bị ảnh hưởng và lý do vận hành.
- Chặn gọi mới từ nguồn. Không xóa người đang hiển thị hoặc đang chờ xác nhận.
- Tiếp nhận mới phải được điều hướng theo phương án riêng; không âm thầm thêm vào hàng đợi đã đóng băng.
- Chụp danh sách nền có phiên bản gồm các mục chờ, mục đã gọi và mục đang xử lý. Danh sách nền để đối soát, không thay kiểm tra lại dữ liệu sống trước khi chốt.

**Bước 2 — Phân nhóm theo trạng thái công việc.**

- `WAITING`: ứng viên bàn giao nếu chưa có người nhận xử lý và đủ điều kiện.
- `CALLED` chưa xác nhận: đưa vào giữ để đối soát việc đã gọi/đã gặp nhân viên; không tự coi là không có mặt.
- `IN_PROGRESS`: nhân sự đang phụ trách phối hợp đầu mối theo quy trình được duyệt; không tạo thêm một mục phục vụ ở đích.
- Mục vừa hủy hoặc hoàn tất qua nghiệp vụ hợp lệ sau khi chụp nền: loại khỏi phần sắp chuyển nhưng ghi rõ sự kiện giải thích chênh lệch.

**Bước 3 — Lập và duyệt phương án.**

Chọn đích tương thích, xác định danh sách từng đích, cách giữ thứ tự, giới hạn nhận, đầu mối xử lý phần tồn và kịch bản khi đích từ chối. Trưởng ca duyệt phiên bản phương án. Sửa đích hoặc thay quy tắc xếp thứ tự là một phiên bản mới, không chỉnh ngầm sau chữ ký duyệt.

**Bước 4 — Đích xác nhận và giữ chỗ.**

Đích xác nhận danh sách/mã công việc và số chỗ. Hệ thống ghi mã giữ chỗ, người nhận, thời hạn và phiên bản năng lực. Mục vẫn chưa được gọi ở đích. Nếu cần cấp quyền dữ liệu, phải qua luồng cấp quyền được duyệt; không mở toàn bộ hồ sơ chỉ để xem danh sách chờ.

**Bước 5 — Kiểm tra lại và chốt bàn giao từng mục.**

Ngay trước khi chốt, kiểm tra phiên bản mục, trạng thái nguồn, người đang xử lý, quyền duyệt, xác nhận đích và hiệu lực giữ chỗ. Nếu một điều kiện thay đổi, dừng mục đó và ghi lý do, không tự sửa để ép thành công.

Khi chốt thành công, phải cập nhật nhất quán: nguồn hết quyền gọi, đích trở thành nơi nhận quyền gọi, chỗ giữ được sử dụng, lịch sử được nối và sự kiện thông báo được ghi nhận. Mã mục chờ không đổi; nếu hệ thống buộc tạo mã hiển thị đích mới, phải có ánh xạ một-một tới mã gốc và không tồn tại hai mục hoạt động độc lập.

**Bước 6 — Hướng dẫn theo quyền và xác minh vận hành.**

Nhân viên thấy đúng danh sách được nhận; người chờ nhận thông tin đích có hiệu lực. Kiểm tra bảng gọi, quầy hướng dẫn và màn hình nội bộ đã thống nhất. Thất bại thông báo không đảo ngược quyền gọi hoặc làm mất mục chờ; giao đầu mối hướng dẫn bằng kênh phù hợp.

**Bước 7 — Đối soát, sau đó mới đóng sự cố.**

So khớp toàn bộ mã trong danh sách nền với kết cục hiện tại, xác nhận không còn mục thiếu chủ trách nhiệm, không có quyền gọi đồng thời và phần tồn đã có phương án. Có thể báo “đã bàn giao 5/6 mục đủ điều kiện, còn 1 đang chờ đích” trong khi sự cố vẫn mở. Không báo hoàn tất toàn bộ chỉ vì 5 giao dịch đầu thành công.

### 6.2. Sơ đồ luồng

```mermaid
flowchart TD
    A[Phòng đổi hoặc ngừng hoạt động] --> B[Đóng băng gọi mới và ghi sự cố]
    B --> C[Chốt danh sách nền có phiên bản]
    C --> D{Mục đủ điều kiện chuyển?}
    D -->|Chưa rõ hoặc đã bắt đầu| E[Giữ có đầu mối và đối soát riêng]
    D -->|Đang chờ hợp lệ| F[Lập phương án và xin duyệt]
    F --> G{Đích tương thích và xác nhận giữ chỗ?}
    G -->|Không| E
    G -->|Có| H{Phiên bản và xác nhận còn hiệu lực?}
    H -->|Không| E
    H -->|Có| I[Chốt bàn giao một mục]
    I --> J[Nguồn hết quyền gọi, đích có quyền gọi]
    J --> K[Thông báo theo quyền và kiểm tra hiển thị]
    K --> L[Đối soát toàn bộ danh sách nền]
    E --> L
    L --> M{"Còn mục bàn giao tồn hoặc chưa rõ kết cục?"}
    M -->|Có| N[Giữ sự cố mở và giao người xử lý]
    M -->|Không| O[Đóng sự cố với biên bản đối soát]
```

## 7. Trạng thái, dữ liệu và ranh giới giao dịch

### 7.1. Tách trạng thái công việc khỏi trạng thái chuyển

Không nên dùng một nhãn “đã chuyển” để thay cho tất cả trạng thái nghiệp vụ. Một mục có thể đã chuyển thành công nhưng vẫn đang chờ phục vụ.

| Lớp trạng thái | Ví dụ trong mô hình giả lập | Ý nghĩa |
|---|---|---|
| Khả năng nhận của hàng đợi | `OPEN`, `FROZEN`, `CLOSED` | Có được thêm/gọi mục tại đó hay không |
| Công việc của mục chờ | `WAITING`, `CALLED`, `IN_PROGRESS`, `COMPLETED`, `CANCELLED` | Tiến trình của công việc phục vụ |
| Tạm giữ vận hành | Không giữ, `TRANSFER_HOLD`, `RECONCILIATION_HOLD` | Tạm chặn gọi/thao tác trong khi vẫn giữ công việc chưa kết thúc |
| Yêu cầu chuyển | `REQUESTED`, `APPROVED`, `RESERVED`, `COMMITTED`, `REJECTED`, `EXPIRED`, `ABORTED` | Tiến trình của riêng yêu cầu bàn giao |
| Thông báo | `PENDING`, `DELIVERED`, `FAILED`, `MANUAL_FOLLOW_UP` | Tình trạng hướng dẫn, không quyết định công việc đã phục vụ hay chưa |

Trong mô hình này, mục `CALLED` có thể giữ nguyên dấu mốc “đã gọi” nhưng gắn `RECONCILIATION_HOLD` để chặn gọi tiếp. Sau đối soát, người có quyền mới quyết định tiếp tục, trả về chờ hoặc bàn giao. Không làm mất sự kiện đã gọi.

Các nhãn trên chỉ là mô hình đề xuất trong bài, không được trình bày như mã trạng thái bắt buộc của một tiêu chuẩn tích hợp.

### 7.2. Dữ liệu tối thiểu cần truy vết

| Nhóm dữ liệu | Trường gợi ý | Lưu ý nghiệp vụ |
|---|---|---|
| Định danh | `queue_item_id`, `patient_record_id`, `encounter_id`, `appointment_id`, `service_request_id` nếu có | Trường không áp dụng để trống; không ép có chỉ định cho mọi bước chờ |
| Thứ tự gốc | `origin_queue_id`, `origin_sequence`, `original_wait_started_at` | Bất biến khi chuyển; có quy tắc phá hòa |
| Nơi chịu trách nhiệm | `current_queue_id`, `handover_owner_id`, `call_authority` | Trước khi chuyển thành công, đích không có quyền gọi |
| Phương án | `incident_id`, `plan_id`, `plan_version`, danh sách mục theo đích | Không duyệt bằng lời mà thiếu phạm vi có thể đối chiếu |
| Bàn giao | `transfer_id`, `from_queue_id`, `to_queue_id`, `reason_code`, `requested_at`, `committed_at` | Mỗi lần chuyển một bản ghi; giữ chuỗi nhiều lần |
| Kiểm soát nhận | `destination_acceptance_id`, `reservation_id`, `reservation_expires_at`, `capacity_version` | Từ chối hoặc hết hạn không phải kết quả thành công |
| Kiểm soát đồng thời | `expected_item_version`, `idempotency_key` | Chống hai nhân viên chuyển/gọi cùng một mục |
| Phê duyệt và bảo mật | Người đề nghị, người duyệt, vai trò, phạm vi quyền, thời hạn | Không lưu thông tin nhạy cảm không phục vụ truy vết |
| Thông báo | Phiên bản nội dung/đích, kênh, thời điểm, kết quả, đầu mối hướng dẫn | Phân biệt gửi, giao tới thiết bị và người đã được hướng dẫn |

### 7.3. Các bảo đảm cần yêu cầu ở hệ thống

- **Thao tác lặp không nhân đôi:** Gửi lại cùng khóa yêu cầu phải trả về cùng kết quả hoặc trạng thái đang xử lý, không tạo chuyển lần hai.
- **Kiểm tra phiên bản:** Hai nhân viên cùng đọc phiên bản 7 thì chỉ một giao dịch được chốt trên phiên bản đó. Giao dịch còn lại phải đọc lại, không tự ghi đè.
- **Giữ chỗ có kiểm soát:** Hai lô không được sử dụng cùng một chỗ nhận thêm. Khi hủy hoặc hết hạn trước chốt, giải phóng đúng chỗ đã giữ.
- **Ranh giới nhất quán:** Không được có khoảng hở cho phép cả nguồn và đích cùng gọi. Nếu các hệ thống cập nhật bất đồng bộ, cần một nơi quyết định quyền gọi, trạng thái trung gian bị khóa và tiến trình đối soát, thay vì coi gửi thông điệp là đã bàn giao.
- **Sự kiện thông báo bền vững:** Ghi việc cần thông báo cùng kết quả chốt; có thể gửi lại khi kênh lỗi. Sự kiện cũ không được ghi đè chỉ dẫn của lần chuyển mới hơn.
- **Kết quả theo từng mục:** Lô có 10 mục nhưng 2 mục xung đột phải thể hiện 8 kết quả thành công và 2 mục còn tồn. Không dùng một cờ thành công của lô để che lỗi từng mục.

Nếu nguồn không nhận được phản hồi sau khi chốt, phải tra theo `transfer_id`/khóa yêu cầu trước khi thử lại. Mất phản hồi là “chưa biết kết quả”, không phải bằng chứng giao dịch thất bại.

## 8. Sản phẩm mẫu: phòng R-A đóng, bàn giao có giới hạn nhận

### 8.1. Dữ kiện trước sự cố

Ngày giả lập 18/03/2030, mọi thời gian theo giờ Việt Nam UTC+07. Lúc 09:10, phòng **R-A**, hàng đợi **Q-A**, ngừng hoạt động vì sự cố cơ sở vật chất. Điều phối ghi sự cố **INC-018**, chặn gọi mới và chịu trách nhiệm danh sách tồn. Tất cả mục dưới đây là dữ liệu giả lập, cùng loại công việc vận hành **CV-01**, không có nhóm ưu tiên lâm sàng.

| Mục tại Q-A | Thứ tự gốc | Bắt đầu chờ gốc | Trạng thái trước đóng băng | Xử lý ban đầu |
|---|---:|---|---|---|
| QA-101 | 101 | 08:56 | `WAITING` | Đủ điều kiện lập phương án chuyển |
| QA-102 | 102 | 08:58 | `WAITING` | Đủ điều kiện lập phương án chuyển |
| QA-103 | 103 | 09:00 | `WAITING` | Đủ điều kiện lập phương án chuyển |
| QA-104 | 104 | 09:01 | `WAITING` | Đủ điều kiện lập phương án chuyển |
| QA-105 | 105 | 09:03 | `WAITING` | Đủ điều kiện lập phương án chuyển |
| QA-106 | 106 | 09:04 | `WAITING` | Đủ điều kiện lập phương án chuyển |
| QA-107 | 107 | 09:05 | `CALLED`, chưa xác nhận tiếp nhận | Giữ để đối soát, chưa đưa vào lô |
| QA-108 | 108 | 09:06 | `IN_PROGRESS` | Giữ đầu mối đang phụ trách, không chuyển tự động |

Không suy luận từ thứ tự gốc rằng mọi mục bắt buộc đã được gọi theo bảng. Danh sách là ảnh chụp trạng thái của những công việc đang mở; bài chỉ kiểm chứng việc bàn giao sau thời điểm sự cố.

Trước khi nhận lô:

- **Q-B/R-B:** Có QB-201 bắt đầu chờ 08:55 và QB-202 bắt đầu chờ 09:02. Giới hạn chờ đang áp dụng là 5 mục, chưa có chỗ giữ khác, nên nhận thêm được **3** mục.
- **Q-C/R-C:** Có QC-301 bắt đầu chờ 08:57. Giới hạn chờ đang áp dụng là 3 mục, chưa có chỗ giữ khác, nên nhận thêm được **2** mục.
- Người có quyền của Q-B và Q-C xác nhận đủ điều kiện vận hành cho CV-01, ca đang hoạt động và quyền dữ liệu cần thiết. Không có thay đổi công việc, lịch hẹn, chỉ định hoặc chi phí.

### 8.2. Phương án được duyệt và xác nhận đích

Lúc 09:12, trưởng ca duyệt **PLAN-018 phiên bản 1**:

| Nhóm | Đích | Phạm vi | Kết quả cần có trước khi chốt |
|---|---|---|---|
| Lô B | Q-B | QA-101, QA-103, QA-105 | Đích xác nhận 3 mã và giữ 3 chỗ |
| Lô C | Q-C | QA-102, QA-104 | Đích xác nhận 2 mã và giữ 2 chỗ |
| Tồn chờ | Đầu mối bàn giao Q-A | QA-106 | Giữ chờ, tìm chỗ nhận mới; không tự chuyển sang C/B |
| Ngoại lệ đã gọi | Đầu mối đối soát | QA-107 | Xác minh có ai đang nhận xử lý trước quyết định tiếp |
| Ngoại lệ đang xử lý | Nhân sự phụ trách và đầu mối bàn giao | QA-108 | Không tạo bản sao ở đích; xử lý theo quy trình riêng được duyệt |

Đây là phân bổ cụ thể được duyệt, không phải thuật toán ưu tiên người bệnh. Hai đích xác nhận danh sách và giữ chỗ đến 09:20. Hệ thống chốt 5 mục lúc 09:14 sau khi kiểm tra lại trạng thái, phiên bản và số chỗ.

### 8.3. Thứ tự sau bàn giao

Giả định không có mục nào được gọi, hủy hoặc thêm giữa lúc chụp dữ liệu và lúc kiểm chứng; nếu có thì phải đối chiếu bằng sự kiện thay đổi.

**Q-B**, sắp theo thời điểm chờ gốc:

| Vị trí hiển thị mới | Mục | Chờ gốc | Xuất xứ |
|---|---|---|---|
| 1 | QB-201 | 08:55 | Đã có ở Q-B |
| 2 | QA-101 | 08:56 | Chuyển từ Q-A |
| 3 | QA-103 | 09:00 | Chuyển từ Q-A |
| 4 | QB-202 | 09:02 | Đã có ở Q-B |
| 5 | QA-105 | 09:03 | Chuyển từ Q-A |

**Q-C:**

| Vị trí hiển thị mới | Mục | Chờ gốc | Xuất xứ |
|---|---|---|---|
| 1 | QC-301 | 08:57 | Đã có ở Q-C |
| 2 | QA-102 | 08:58 | Chuyển từ Q-A |
| 3 | QA-104 | 09:01 | Chuyển từ Q-A |

Vị trí hiển thị mới không thay thế số thứ tự gốc. Q-B giữ thứ tự tương đối QA-101 → QA-103 → QA-105; Q-C giữ QA-102 → QA-104. Không cam kết QA-101 luôn được gọi trước QA-102 vì hai đích phục vụ song song. Nếu yêu cầu nghiệp vụ là một thứ tự gọi toàn cục tuyệt đối, phải thiết kế một bộ điều phối chung; không thể chỉ chia danh sách rồi khẳng định yêu cầu đó vẫn được bảo đảm.

### 8.4. Đối soát kết quả và thông báo

Đối với **8 mục ảnh hưởng ban đầu tại Q-A**:

```text
8 mục = 5 mục chuyển thành công
      + 1 mục chờ chưa có đích (QA-106)
      + 1 mục đã gọi đang đối soát (QA-107)
      + 1 mục đang xử lý có đầu mối (QA-108)
```

Đối với **6 mục đủ điều kiện chuyển**: `6 = 5 đã chuyển + 1 đang giữ`. Không dùng kết quả này để nói đã xử lý xong 8 mục.

Các mục sẵn có ở Q-B/Q-C không thuộc 8 mục nguồn. Sau bàn giao, Q-B có 5 mục chờ và Q-C có 3 mục chờ, không vượt giới hạn đã nêu. Danh sách nguồn vẫn hiển thị 5 dấu vết đã chuyển, nhưng chúng không được tính là 5 quyền gọi còn hoạt động tại Q-A.

Thông báo theo phiên bản PLAN-018/1 và kết quả chốt:

- QA-101/103/105: chỉ dẫn đến R-B, mã hiển thị hợp lệ, nơi hỏi hỗ trợ.
- QA-102/104: chỉ dẫn đến R-C, không dùng thông báo chung “tất cả sang R-B”.
- QA-106: thông báo phòng cũ tạm ngừng, tiếp tục chờ hướng dẫn tại đầu mối vận hành được chỉ định; cập nhật tiếp lúc 09:25. Không hứa giờ phục vụ chưa được xác nhận.
- QA-107/108: nhân sự có nhiệm vụ liên hệ/hướng dẫn theo kết quả đối soát riêng, không phát lệnh di chuyển tự động.

Nếu thông báo QA-103 thất bại, mục vẫn nằm Q-B ở vị trí theo quy tắc; tạo việc hướng dẫn thủ công. Không chuyển lại nguồn hoặc xếp xuống cuối vì chưa nhận được tin.

Nếu về sau QA-101 chuyển tiếp từ Q-B sang Q-D, lịch sử phải thể hiện **Q-A → Q-B → Q-D**, thời điểm từng lần và hai xác nhận nhận tương ứng. Không sửa lịch sử thành Q-A → Q-D để làm đẹp báo cáo.

### 8.5. Điểm phân tích thiết kế và kết quả nghiệm thu

Sản phẩm bàn giao của ca này gồm PLAN-018/1, danh sách đích đã xác nhận ở mục 8.2, hai danh sách sau chốt ở mục 8.3, biên bản đối soát ở mục 8.4 và các phép thử ở mục 11. Mỗi giao dịch chốt phải tham chiếu mã xác nhận/giữ chỗ thực tế của đúng đích; bảng phương án không thay được bằng chứng đó.

| Lựa chọn thiết kế | Vì sao cần | Bằng chứng đạt trong ca INC-018 |
|---|---|---|
| Chốt từng mục, không dùng một cờ thành công cả lô | Một mục đổi trạng thái không được kéo theo các mục khác hoặc che lỗi | Có 5 kết quả chốt theo mã; QA-106/107/108 vẫn có trạng thái và đầu mối riêng |
| Tách thời điểm chờ gốc với thời điểm vào đích | Đặt lại mốc chờ làm sai quyền xếp hàng và báo cáo | QA-103 giữ 09:00 dù chuyển lúc 09:14; thứ tự ở Q-B được kiểm chứng bằng cả QB-201/202 |
| Xác nhận năng lực đi cùng giữ chỗ có thời hạn | Phòng mở không chứng minh đủ điều kiện nhận; hai lô có thể tranh cùng chỗ | Q-B giữ đúng 3 mã, Q-C giữ đúng 2 mã, hiệu lực đến 09:20; kiểm tra lại trước chốt 09:14 |
| Tách quyền gọi, trạng thái công việc và thông báo | Chuyển thành công chưa có nghĩa người đã đến hoặc công việc hoàn thành | QA-103 vẫn chờ ở Q-B nếu thông báo lỗi; phát sinh nhiệm vụ hướng dẫn thay vì trả về Q-A |

**Kết quả nghiệm thu tại 09:14:** Bàn giao thành công 5/6 mục `WAITING`, đối soát được đủ 8 mã nguồn, Q-B có 5 và Q-C có 3 mục chờ. **INC-018 vẫn mở** vì QA-106 chưa có đích nhận, QA-107 cần đối soát và QA-108 còn đầu mối đang xử lý. Đối soát đủ mã là điều kiện cần để quản lý tồn, không đủ để tuyên bố mọi công việc đã xong. Nếu hết hạn giữ chỗ trước chốt, không được dùng lại kết quả mẫu này; phải lập kết quả theo nhánh thực sự xảy ra.

## 9. Thông báo và quyền truy cập

### 9.1. Ai cần thấy gì?

| Người/nhóm nhận | Nội dung đủ dùng | Nội dung không mặc định được xem |
|---|---|---|
| Người đang chờ/người đại diện đã xác minh theo quy trình | Mã chờ, phòng hiện tại, nơi đến đã chốt, hướng dẫn, đầu mối | Danh sách người chờ khác, thông tin hồ sơ ngoài nhu cầu hướng dẫn |
| Nhân viên nguồn/đầu mối bàn giao | Tình trạng từng mục trong phạm vi phụ trách, kết quả đích, phần tồn | Toàn bộ hồ sơ hoặc kết quả không phục vụ bàn giao |
| Nhân viên đích được phân công | Mục đã nhận, thông tin định danh tối thiểu cần để tiếp nhận đúng người, nhiệm vụ liên quan | Hồ sơ ngoài phạm vi nhiệm vụ, các dịch vụ khác chưa được giao |
| Người duyệt/trưởng ca | Phương án, giới hạn nhận, lỗi, số lượng tồn và dấu vết phê duyệt | Chi tiết chuyên môn không cần cho quyết định vận hành |
| Màn hình/bảng hướng dẫn công cộng | Mã gọi và địa điểm theo cấu hình công bố của cơ sở | Chẩn đoán, nội dung kết quả, số điện thoại, thông tin viện phí cá nhân |

Đổi đích không tự cấp vai trò rộng. Nếu đích thiếu quyền tối thiểu, yêu cầu cấp quyền đúng quy trình hoặc chọn phương án hợp lệ khác; không dùng tài khoản chung, ảnh chụp hồ sơ hoặc danh sách xuất tự do để lách quyền.

Quyền tạm nếu có phải gắn nhiệm vụ, phạm vi, thời hạn và có thu hồi khi hết căn cứ. Thu hồi không xóa nhật ký đã truy cập hợp lệ. Việc gửi thông báo phải dùng kênh và thông tin liên hệ đã được phép sử dụng trong ngữ cảnh này; không gửi hồ sơ qua kênh chỉ dùng để báo đổi phòng.

### 9.2. Thông báo là một tiến trình riêng

- Chỉ gửi chỉ dẫn “đã chuyển sang…” sau khi bàn giao tương ứng đã chốt. Thông báo sự cố ban đầu có thể gửi sớm nhưng phải nói rõ đang chờ phương án.
- Mỗi thông báo gắn mã mục, lần chuyển và phiên bản đích, để loại bỏ tin cũ bị chậm sau khi đã chuyển tiếp.
- “Hệ thống đã gửi”, “kênh báo phát thành công” và “người chờ đã được hướng dẫn” là ba mức bằng chứng khác nhau.
- Không nhận được phản hồi không đủ căn cứ đánh dấu vắng mặt. Đặc biệt, không dùng lần gọi tại phòng cũ sau khi đóng băng làm bằng chứng vắng mặt.
- Nếu dùng bảng chỉ dẫn tại phòng cũ, phải được phép công bố đúng lượng thông tin tối thiểu và có người cập nhật khi phương án thay đổi.

## 10. Ngoại lệ và cách xử lý có kiểm soát

| Ngoại lệ | Không được làm | Cách xử lý và bằng chứng cần giữ |
|---|---|---|
| Đích từ chối hoặc chỉ nhận một phần | Chuyển toàn lô rồi yêu cầu đích tự xử lý | Chốt đúng danh sách được nhận; phần còn lại giữ có đầu mối và lý do từ chối |
| Giữ chỗ hết hạn trước chốt | Sử dụng mã xác nhận cũ | Xin giữ chỗ mới, kiểm tra lại năng lực và phiên bản mục |
| Nhân viên khác vừa gọi/nhận xử lý mục | Ghi đè trạng thái về chờ để chuyển | Từ chối giao dịch cũ, đưa về đối soát, giữ sự kiện đồng thời |
| Mất mạng sau khi bấm chốt | Tạo chuyển mới vì chưa thấy phản hồi | Tra cứu yêu cầu cũ bằng khóa chống lặp; chỉ thao tác tiếp khi biết kết quả |
| Phòng đích đóng trước chốt | Vẫn chốt vì từng có xác nhận | Làm mất hiệu lực giữ chỗ theo phiên bản mới; giữ mục và lập lại phương án |
| Phòng đích đóng sau chốt | Xóa giao dịch đã hoàn tất hoặc tự trả về phòng nguồn đang đóng | Lập lần chuyển tiếp/giữ mới, có phê duyệt và nhận mới, nối lịch sử |
| Nguồn mở lại | Tự kéo tất cả mục đã chuyển về | Chỉ khôi phục khả năng nhận mới theo quyết định; mục đã chuyển muốn quay lại phải có bàn giao mới |
| Người chờ đến sai phòng do tin cũ | Tạo lại mục hoặc coi là đến muộn | Tra đích hiện hành, xác minh đúng người theo quyền, hướng dẫn lại và ghi vấn đề thông báo |
| Người chờ không đồng ý phương án | Tự hủy lịch, tự ghi bỏ về | Ghi ý kiến tối thiểu, giao người có thẩm quyền xử lý lựa chọn riêng; giữ trạng thái đúng cho đến khi có quyết định |
| Chuyển đích làm thay đổi công việc hoặc mức thu dự kiến | Thu thêm/hoàn tiền hoặc đổi bên chịu phí âm thầm | Dừng phần thay đổi ngoài phạm vi, đưa qua luồng duyệt dịch vụ/tài chính riêng trước khi thực hiện |
| Phát hiện hai mục hoặc hồ sơ nghi trùng | Gộp/xóa cho đủ tổng số | Giữ định danh, xác minh qua luồng xử lý trùng riêng có phê duyệt và nhật ký |

**Hủy trước chốt** và **bù trừ sau chốt** khác nhau. Trước chốt có thể hủy yêu cầu và giải phóng chỗ; nguồn vẫn chịu trách nhiệm. Sau chốt, muốn thay đổi tiếp phải tạo sự kiện bàn giao/giữ mới. Không dùng “hoàn tác” để xóa sự thật rằng đích từng nhận.

## 11. Tiêu chí chấp nhận minh họa

Các tiêu chí dưới đây kiểm chứng quy tắc giả lập, không phải tiêu chí chuyên môn y khoa.

1. **Đích chưa xác nhận:** Khi QA-106 đang giữ và không có mã nhận/giữ chỗ hợp lệ, thao tác chốt bị từ chối; mục vẫn xuất hiện ở danh sách tồn cùng đầu mối phụ trách, không có quyền gọi ở đích.
2. **Thứ tự gốc:** Sau khi chốt PLAN-018/1, QA-103 đứng sau QA-101 và trước QB-202 tại Q-B; thời điểm chờ gốc vẫn là 09:00, không thành 09:14.
3. **Giới hạn nhận:** Sau khi Q-B đã giữ đủ 3 chỗ cho lô B, yêu cầu giữ thêm từ lô khác phải xét số chỗ còn lại là 0, trừ khi có thay đổi hợp lệ được ghi nhận.
4. **Xung đột:** Nếu QA-104 đã được nhân viên nhận xử lý sau khi lập phương án nhưng trước chốt, chuyển QA-104 bị dừng; QA-102 vẫn có thể thành công nếu giao dịch theo từng mục cho phép. Kết quả lô phải chỉ rõ một thành công, một ngoại lệ.
5. **Bấm lặp:** Gửi lại cùng `idempotency_key` của QA-101 không sinh thêm mục, giữ chỗ hoặc lần chuyển. Kết quả trả lại liên kết giao dịch đã có.
6. **Mất phản hồi:** Khi kết quả chốt chưa rõ, giao diện hiển thị đang đối soát; không cho nhân viên hiểu là đã thất bại rồi mở một quyền gọi khác.
7. **Thông báo lỗi:** Khi kênh gửi của QA-103 thất bại sau chốt, mục vẫn ở Q-B; có nhiệm vụ hướng dẫn lại, không đổi trạng thái phục vụ thành hoàn tất/vắng mặt.
8. **Quyền:** Tài khoản bảng gọi công cộng không lấy được hồ sơ hoặc phần viện phí; nhân viên đích chỉ truy cập mục đã được giao trong phạm vi nhiệm vụ.
9. **Đối soát:** Trước đóng sự cố, cả 8 mã nguồn đều có kết cục truy vết và không có cặp nguồn/đích đồng thời có quyền gọi. Nếu QA-106 còn chưa có phương án nhận, không được ghi sự cố đã bàn giao toàn bộ.
10. **Không ảnh hưởng đối tượng liên quan:** Chỉ chuyển hàng đợi không làm phát sinh lịch hẹn mới, hồ sơ mới, sửa kết quả, thay chỉ định hay chứng từ thu/hoàn tiền.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chuyển tất cả theo phòng trên hồ sơ | Một người có nhiều công việc nên chuyển nhầm cả mục chờ ngoài sự cố | Sai: dùng mỗi mã hồ sơ. Đúng: chọn đúng `queue_item_id` và phạm vi được duyệt |
| Giữ số trên bảng nhưng xóa thời gian chờ | Báo cáo trông như giữ thứ tự nhưng thời gian bị tính lại từ đầu | Giữ định danh, số và thời điểm gốc; lưu vị trí hiển thị mới riêng. QA-103 giữ 09:00, không đổi thành 09:14 |
| Cho rằng đích có chỗ là nhận được | Bỏ qua loại công việc, ca, quyền dữ liệu; chuyển tới nơi không nhận được | Kiểm tra đủ các điều kiện mục 5; lấy xác nhận năng lực và giữ chỗ gắn phiên bản trước chốt |
| Thay đích sau khi duyệt mà không tạo phiên bản | Dấu duyệt cũ không còn chứng minh phạm vi và người chịu trách nhiệm | Lập phiên bản phương án mới, ghi thay đổi và người duyệt; xin xác nhận lại ở đích mới |
| Để trạng thái “đang chuyển” vô thời hạn | Khi dịch vụ lỗi, không ai biết nơi chịu trách nhiệm và người chờ bị bỏ quên | Có thời hạn, chủ xử lý, truy vấn giao dịch theo khóa và danh sách đối soát; chưa rõ kết quả thì chặn gọi mới trên mục xung đột |
| Xem chuyển thành công là người đã đến | Nhầm sự kiện hệ thống với tiếp nhận thực tế, dễ ghi hoàn tất/vắng mặt sai | Tách kết quả bàn giao khỏi bằng chứng hướng dẫn/đến đích; thông báo lỗi tạo việc hướng dẫn lại, không kết thúc công việc |
| Đóng sự cố theo tổng số ước tính | Thiếu một mã và thừa một mã khác có thể vẫn cộng đúng tổng | So tập mã duy nhất với danh sách nền, xác nhận chủ trách nhiệm/kết cục từng mục rồi mới đối chiếu số lượng |
| Để phòng cũ tiếp tục gọi cho hết số | Vi phạm đóng băng, màn hình cũ phát chỉ dẫn mâu thuẫn và có nguy cơ nhận trùng | Quyền gọi theo trạng thái hiện hành; chặn gọi mới ở Q-A và kiểm tra màn hình lưu cũ không vượt được chặn đó |

## 12. Theo dõi vận hành và báo cáo

BA nên yêu cầu các góc nhìn khác nhau thay vì một con số “đã xử lý”:

- Số mục ảnh hưởng, số đủ điều kiện chuyển, số đã chuyển, số đang giữ, số ngoại lệ đã gọi/đang xử lý.
- Thời gian từ ghi nhận sự cố đến có phương án, thời gian chờ xác nhận đích và thời gian một mục bị giữ bàn giao.
- Số từ chối vì thiếu năng lực, hết chỗ, hết hạn giữ hoặc xung đột phiên bản.
- Số thông báo giao thất bại và số chưa có bằng chứng hướng dẫn lại.
- Số mục thiếu đầu mối, số mục có quyền gọi trùng và số chênh lệch đối soát theo mã. Ba chỉ số này cần được xem như lỗi vận hành phải xử lý, không phải chỉ là tỷ lệ để làm đẹp báo cáo.

Thời gian chờ tổng thể tiếp tục tính từ mốc gốc; có thể tách riêng phần chờ trước chuyển, giữ bàn giao và chờ tại đích để phân tích. Không đặt lại đồng hồ sau mỗi lần chuyển vì sẽ che tác động sự cố. Nếu báo cáo loại trừ một khoảng thời gian theo quy tắc riêng, phải lưu quy tắc và vẫn giữ dữ kiện gốc để kiểm tra.

## Bài thực hành

Các bài là những kiểm thử độc lập: dùng dữ kiện nền INC-018 đã nêu và chỉ áp dụng thay đổi trong từng đề. Không cộng kết quả của bài này sang bài khác. Nộp đầu ra theo mã mục chờ, không chỉ một tổng số.

### Bài 1 — Tìm mục còn thiếu kết cục

Dùng đúng ca INC-018. Một báo cáo ghi: “Nguồn có 8 mục; 5 chuyển thành công, 1 đang xử lý, 1 đang chờ đích; đã đối soát đủ”.

1. Báo cáo còn thiếu nhóm nào và mã nào?
2. Vì sao tổng số chưa đủ, nhưng chỉ sửa tổng số cũng chưa giải quyết được vấn đề?
3. Viết một dòng trạng thái trung thực để trưởng ca dùng tiếp tục xử lý.

### Bài 2 — Đích giảm chỗ trước chốt

Trong một nhánh độc lập của ca INC-018, chưa có mục nào được chốt. Q-B giảm số chỗ nhận thêm từ 3 xuống 2 lúc 09:13 và làm mất hiệu lực giữ chỗ cũ. Q-C vẫn xác nhận nhận QA-102, QA-104.

1. Có được chốt lô B theo PLAN-018/1 không?
2. Đề xuất phương án trình duyệt lại cho lô B theo thứ tự gốc, không tự đẩy người sang Q-C.
3. Sau khi được duyệt và Q-B xác nhận mới cho 2 mục đầu của lô B, bao nhiêu trong 6 mục `WAITING` được chuyển, bao nhiêu còn giữ? Không cộng dồn nhánh này với kết quả ở mục 8.

### Bài 3 — Phát hiện nhận trùng

Ở một nhánh độc lập khác, cùng một mã QA-101 xuất hiện ở nguồn với quyền gọi còn bật và ở Q-B với quyền gọi đã bật sau bàn giao. Lịch sử ghi có một `transfer_id` đã chốt.

1. Bất biến nào bị vi phạm?
2. Có nên xóa một bản ghi lịch sử để làm hết trùng không?
3. Nêu dữ kiện cần kiểm tra và trạng thái an toàn trong lúc chưa biết bên nào đang phục vụ.

### Bài 4 — Thông báo đến chậm sau khi đích đổi tiếp

Trong nhánh độc lập, sau bàn giao 09:14, riêng QA-101 được Q-B bàn giao tiếp sang Q-D lúc 09:18 bằng phương án mới đã duyệt, có xác nhận nhận và chốt thành công. R-A vẫn đóng. Lúc 09:19, tin nhắn cũ của lần Q-A → Q-B mới được báo giao thành công; người chờ đang hỏi quầy hướng dẫn.

1. Viết 3 dòng đầu ra: đích hiện hành, trạng thái xử lý tin cũ, hướng dẫn được phép gửi tiếp.
2. Chỉ rõ chuỗi lịch sử phải giữ và dữ kiện quầy cần tra cứu trước hướng dẫn.
3. Có được dùng việc giao tin cũ thành công để đánh dấu đã được hướng dẫn đến Q-D hoặc đã phục vụ không? Giải thích.

### Bài 5 — Thiết kế bộ nghiệm thu cho phần tồn

Trở lại kết quả nền 09:14: QA-106 chưa có đích, QA-107 đang đối soát lần gọi, QA-108 đang xử lý có đầu mối. R-A vẫn đóng. Trưởng ca yêu cầu một bảng kiểm đủ để quyết định việc bàn giao đã hoàn tất hay chưa, nhưng chưa có thêm xác nhận hoặc sự kiện kết thúc nào.

1. Lập bảng 3 dòng gồm mã mục, bằng chứng còn thiếu, vai trò chịu trách nhiệm và hành động tiếp theo. Dùng vai trò thay tên thật; không tự đặt kết quả tiếp nhận.
2. Viết 3 tiêu chí Given–When–Then: thiếu đích cho QA-106, kết quả đối soát QA-107, duy trì một đầu mối QA-108.
3. Viết quyết định đóng/mở INC-018 và nêu hai con số có mẫu số khác nhau cần giữ trên báo cáo. Không dùng thao tác hủy/hoàn tất giả để làm sạch phần tồn.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở sau khi hoàn thành bài tập</summary>

**Bài 1:** Thiếu QA-107, nhóm đã gọi nhưng chưa xác nhận tiếp nhận và đang giữ để đối soát. Các nhóm báo cáo chỉ cộng được 7, trong khi tập nguồn có 8. Cần tìm theo mã và gắn chủ xử lý/kết cục, không chỉ đổi chữ 7 thành 8. Một dòng phù hợp: “Đã chuyển 5/6 mục đang chờ; QA-106 chờ đích, QA-107 đang đối soát lần gọi, QA-108 có nhân sự phụ trách; INC-018 còn mở”.

**Bài 2:** Không được chốt lô B bằng xác nhận cũ. Phải xin duyệt phiên bản mới, đề xuất Q-B nhận QA-101 và QA-103 theo thứ tự gốc của lô B; QA-105 cùng QA-106 tiếp tục giữ có đầu mối. Q-C không tự nhận thêm ngoài 2 mã được xác nhận. Sau khi mọi điều kiện mới hợp lệ và chốt thành công, có 4/6 mục `WAITING` được chuyển, 2/6 mục giữ; hai mục QA-107/108 vẫn là ngoại lệ riêng. Giới hạn chờ của Q-B trong nhánh này phải phù hợp với quyết định giảm chỗ, không dùng lại giả định còn đủ 3 chỗ ở mục 8.

**Bài 3:** Vi phạm một quyền gọi cho một mục và có nguy cơ phục vụ trùng. Không xóa lịch sử. Kiểm tra giao dịch đã chốt, phiên bản, nơi quyết định quyền gọi, trạng thái thực nhận xử lý và các sự kiện sau chốt; giao đầu mối đối soát và chặn gọi mới trên mục đang xung đột cho đến khi xác định được trạng thái chính xác. Không dùng thao tác chặn để tự hủy công việc đã bắt đầu. Sau đối soát, sửa quyền gọi theo kết quả hiện hành bằng sự kiện có lưu vết; không sửa quá khứ cho giống dữ liệu mong muốn.

**Bài 4:** Đích hiện hành là Q-D/R-D theo giao dịch 09:18, không phải R-B. Tin cũ được ghi nhận giao thành công ở lớp kênh nhưng không được thay đích hiện hành hoặc phát lại như chỉ dẫn mới; quầy xác minh đúng người, tra mã mục và lần chuyển mới nhất rồi hướng dẫn tới R-D bằng thông tin tối thiểu được phép. Giữ Q-A → Q-B → Q-D, thời điểm, phương án và xác nhận nhận của từng lần. Việc tin cũ được giao không chứng minh đã hướng dẫn đúng đích Q-D, càng không chứng minh đã phục vụ; cần bằng chứng riêng để cập nhật từng việc này.

**Bài 5:** Bảng hợp lệ có thể là:

| Mục | Bằng chứng còn thiếu | Vai trò chủ trì | Hành động tiếp theo |
|---|---|---|---|
| QA-106 | Phương án đích được duyệt, xác nhận năng lực/giữ chỗ còn hiệu lực và kết quả chốt | Điều phối phối hợp trưởng ca và người nhận ở đích | Giữ danh sách tồn; cập nhật theo hẹn 09:25, tìm đích hợp lệ, không gửi lại R-A |
| QA-107 | Kết quả xác minh có ai thực nhận xử lý sau lần gọi và quyết định có thẩm quyền | Đầu mối đối soát phối hợp nhân sự liên quan | Giữ dấu đã gọi và khóa gọi mới trong lúc đối soát; ghi quyết định và sự kiện tiếp theo |
| QA-108 | Phương án tiếp tục/bàn giao riêng hoặc bằng chứng kết thúc công việc hợp lệ | Nhân sự đang phụ trách phối hợp đầu mối bàn giao | Duy trì một đầu mối, không nhân bản sang đích; xin quyết định riêng trong điều kiện R-A đóng |

- **Given** QA-106 chưa có xác nhận nhận hợp lệ, **When** yêu cầu chốt chuyển, **Then** từ chối chốt, giữ mục có chủ và lý do tồn; vì có chỗ trên màn hình chưa đủ điều kiện bàn giao.
- **Given** QA-107 có `RECONCILIATION_HOLD`, **When** đầu mối có quyền ghi nhận kết quả đối soát, **Then** lưu bằng chứng, người quyết định và trạng thái đúng theo kết quả; nếu vẫn chưa rõ thì tiếp tục giữ, không tự vắng mặt hoặc đưa vào lô `WAITING`.
- **Given** QA-108 có nhân sự phụ trách và công việc đang xử lý, **When** hệ thống nhận lệnh chuyển hàng loạt, **Then** loại khỏi lô, giữ một đầu mối và lịch sử đang xử lý, không tạo quyền phục vụ thứ hai.

INC-018 **còn mở**. Báo cáo giữ “5/6 mục đang chờ đã chuyển” và “8/8 mã nguồn đã được đối chiếu, trong đó 3 mục còn theo dõi riêng”; câu thứ hai không có nghĩa 8/8 đã hoàn tất. Quyết định này tránh nhầm đối soát đủ danh sách với xử lý xong toàn bộ phần tồn.

</details>

## Câu hỏi tự kiểm tra

1. Khi nào chỉ cần ghi lịch sử địa điểm của Q-A, khi nào phải có giao dịch bàn giao sang Q-B?
2. Vì sao “đích còn hai chỗ” và “đích xác nhận nhận” là hai kiểm tra khác nhau?
3. Vì sao thời điểm vào đích không được thay thời điểm bắt đầu chờ gốc?
4. Nếu hai mục ở hai nguồn có cùng thời điểm chờ gốc, hợp nhất hàng đợi còn cần chốt điều gì để thứ tự kiểm chứng được?
5. Vì sao hủy yêu cầu trước chốt khác với đổi đích sau một lần chuyển đã chốt?
6. Vì sao bảng gọi công cộng không được có cùng quyền dữ liệu với nhân viên tiếp nhận ở đích?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Cùng Q-A và cùng bên chịu trách nhiệm chỉ đổi địa điểm thì lưu lịch sử địa điểm có hiệu lực, xác nhận sẵn sàng và cập nhật chỉ dẫn. Khi Q-B nhận trách nhiệm mục chờ phải có bàn giao theo mục và xác nhận nhận; sửa nhãn phòng không chứng minh việc chuyển trách nhiệm.
2. Chỗ còn lại là một điều kiện về giới hạn danh sách; xác nhận nhận còn chứng minh đúng loại công việc, ca, nhân sự và quyền phù hợp. Cần giữ chỗ gắn danh sách, phiên bản và thời hạn để chỗ ấy không đồng thời bị lô khác sử dụng.
3. Thay mốc gốc bằng thời điểm vào đích khiến người đã chờ lâu bị xếp lại như mới đến và báo cáo che thời gian trước chuyển. Phải giữ cả hai mốc, dùng mốc gốc theo quy tắc xếp hàng đã duyệt.
4. Cần quy tắc phá hòa ổn định đã duyệt, không tùy ý theo thứ tự phản hồi hệ thống. Bài dùng mã thứ tự gốc sau mốc thời gian; nếu cả mã này trùng giữa các nguồn thì phải chốt thêm khóa phân định duy nhất, chẳng hạn cặp mã nguồn và mã mục, rồi đưa vào kiểm thử trước áp dụng. Không suy ra thứ tự gọi toàn cục từ hai đích chạy song song.
5. Trước chốt, yêu cầu chưa chuyển quyền gọi nên có thể hủy và giải phóng giữ chỗ, bên nguồn/đầu mối bàn giao vẫn chịu trách nhiệm. Sau chốt đã có sự kiện nhận tại đích; phải lập lần giữ/bàn giao tiếp có căn cứ và nối lịch sử, không xóa giao dịch cũ để giả như chưa chuyển.
6. Bảng công cộng chỉ cần mã gọi và địa điểm; cấp thêm hồ sơ, kết quả hay viện phí làm lộ dữ liệu cho người không có nhiệm vụ. Nhân viên đích cũng chỉ được xem phần tối thiểu cho mục đã nhận, không được mở rộng quyền tự động chỉ vì đổi phòng.

</details>

## 13. Câu hỏi cần chốt với cơ sở trước khi đặc tả

1. Trường hợp nào là đổi địa điểm của cùng hàng đợi, trường hợp nào là chuyển trách nhiệm giữa hai hàng đợi?
2. Ai được đóng băng gọi số, ai duyệt phương án và ai được xác nhận nhận tại đích?
3. Tiêu chí tương thích vận hành và cách tính chỗ nhận thêm có căn cứ nào, có giữ chỗ và hết hạn không?
4. Khi hợp nhất các mục từ nhiều nguồn, quy tắc xếp thứ tự và phá hòa chính xác là gì? Cam kết chỉ trong từng đích hay toàn cục?
5. Người đã được gọi hoặc đang xử lý được kiểm tra, giữ và bàn giao qua luồng riêng nào?
6. Khi không còn đích, ai chịu trách nhiệm người chờ và khi nào phải cập nhật tiếp?
7. Bằng chứng nào chứng minh đã nhận, đã hướng dẫn và đã phục vụ? Ba việc này có bị gộp làm một không?
8. Làm thế nào kiểm soát quyền dữ liệu, phòng cũ gọi nhầm, thông báo cũ và các giao dịch chưa rõ kết quả?
9. Điều kiện đóng sự cố là gì, và tập mã nào chứng minh không mất hoặc nhân đôi mục chờ?

**Kết luận:** Một phương án đổi/đóng phòng tốt phải trả lời được với từng mục: đang thuộc trách nhiệm của ai, có quyền gọi ở đâu, xếp theo quy tắc nào, đích đã nhận bằng chứng gì và lịch sử dẫn tới trạng thái hiện tại là gì. Nếu còn một mục chưa trả lời được, công việc bàn giao chưa thể coi là hoàn tất.

## Checklist nghiệm thu

- [ ] Danh sách nền có mã sự cố, phiên bản và đủ 8 mã QA-101 đến QA-108; thay đổi sau chụp có sự kiện giải thích.
- [ ] Q-A đã đóng băng gọi mới; màn hình cũ không thể tạo quyền gọi khi R-A còn đóng.
- [ ] Mỗi mục chuyển có phương án được duyệt, xác nhận năng lực, danh sách giữ chỗ và thời hạn còn hiệu lực tại chốt.
- [ ] Q-B nhận đúng QA-101/103/105, Q-C nhận QA-102/104 ở nhánh nền; tổng chờ tương ứng 5 và 3, không dùng trùng chỗ giữ.
- [ ] Tại từng đích, thứ tự theo thời gian gốc và quy tắc phá hòa đã duyệt; không đặt lại thời gian chờ hay hứa thứ tự toàn cục.
- [ ] QA-106 có đầu mối và mốc cập nhật 09:25; QA-107 có luồng đối soát; QA-108 có người phụ trách, không bị chuyển tự động.
- [ ] Mỗi mục có tối đa một quyền gọi; thử gọi/chuyển đồng thời hoặc dùng màn hình cũ không tạo phục vụ trùng.
- [ ] Thử bấm lặp, mất phản hồi và hết hạn giữ chỗ trả đúng trạng thái theo từng mã; không tạo lần chuyển mới để dò kết quả cũ.
- [ ] Thông báo lỗi hoặc tin cũ đến chậm không đổi quyền gọi, không tự vắng mặt; có việc hướng dẫn lại và kiểm tra đích hiện hành.
- [ ] Màn hình công cộng chỉ có dữ liệu tối thiểu; quyền nhân viên đích gắn nhiệm vụ và mọi quyết định truy cập cần thiết có nhật ký.
- [ ] Chuyển phòng không tự tạo hồ sơ/lịch hẹn, sửa chỉ định/kết quả, phát sinh thu/hoàn tiền hoặc đổi phần từng bên chịu; thay đổi ngoài phạm vi đi qua luồng riêng.
- [ ] Biên bản đối soát khớp tập mã, tách 5/6 mục chờ đã chuyển khỏi 8/8 mã đã đối chiếu; INC-018 còn mở khi phần tồn chưa có kết cục hợp lệ.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu mô hình thông tin và dấu vết vận hành. Chúng **không quy định** cách phân lô INC-018, giới hạn chờ, thời hạn giữ chỗ hay quy tắc xếp hàng trong bài; đó là quy tắc giả lập cần cơ sở phê duyệt khi triển khai. Các trường và nhãn ở mục 7 không phải một hồ sơ tích hợp FHIR hoàn chỉnh.

1. [HL7 FHIR R4 — Task, Scope and Usage; Background and Context](https://hl7.org/fhir/R4/task.html): Tra cứu quản lý trạng thái, bên phụ trách và theo dõi nhiệm vụ trong luồng công việc; hỗ trợ phân biệt nhiệm vụ đang chờ với việc đã hoàn tất.
2. [HL7 FHIR R4 — Location, Scope; Resource Content](https://hl7.org/fhir/R4/location.html): Tra cứu địa điểm vật lý, trạng thái và liên kết địa điểm; không suy từ trạng thái phòng ra số chỗ nhận hay xác nhận bàn giao.
3. [HL7 FHIR R4 — Encounter, Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html): Đối chiếu lượt phục vụ thực tế với lịch hẹn và quan hệ địa điểm; hỗ trợ tránh tạo/hủy lượt khám chỉ vì chuyển mục chờ.
4. [HL7 FHIR R4 — AuditEvent, Scope; Background and Context](https://hl7.org/fhir/R4/auditevent.html): Tra cứu nhật ký truy cập, tác nhân và kết quả sự kiện; dùng cho yêu cầu kiểm toán quyền, không thay biên bản bàn giao nghiệp vụ theo từng mục.
