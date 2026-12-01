# Giao nhiệm vụ có người nhận, mục tiêu và điểm báo cáo lại

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Biến một nhu cầu ứng phó còn mơ hồ thành **nhiệm vụ cụ thể**, có một đầu mối chịu trách nhiệm, mục tiêu có thể kiểm chứng và phạm vi rõ ràng.
2. Giao nhiệm vụ theo vòng **giao → xác nhận (ACK) → thực hiện → báo lại → kiểm chứng → đóng hoặc giao tiếp**, không coi việc gắn tên một người là đã có trách nhiệm thực tế.
3. Phân biệt **thời điểm báo cáo lại** với **hạn hoàn thành** và **ETA khôi phục**; quy định lúc nào phải báo ngay dù chưa đến lịch.
4. Theo dõi nhiệm vụ phụ thuộc, bị chặn, thay đổi người phụ trách và có nguy cơ xung đột với thao tác của nhóm khác.
5. Viết và đánh giá thông điệp giao việc, nhận việc, báo kết quả, chuyển cấp và bàn giao trong môi trường Incident Command.

Bài học thuộc chương **Điều phối ứng phó** của năng lực **DEVOPS_INCIDENT_MANAGEMENT**, gắn với quy trình phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi và cải tiến runbook qua diễn tập.

> **Nguyên tắc:** Một nhiệm vụ trong sự cố chỉ thực sự được quản lý khi có **người nhận đã xác nhận**, **kết quả cần đạt**, **giới hạn an toàn**, **điểm báo cáo lại** và **người/nguồn ghi nhận kết quả**. Gửi một câu “ai đó kiểm tra giúp” là lời kêu gọi, chưa phải giao việc hoàn chỉnh.

## 1. Vì sao giao việc trong sự cố cần chặt chẽ?

Trong điều kiện thường, một nhóm có thể thảo luận trong ticket và quyết định phân công sau. Khi dịch vụ đang suy giảm, nhiều nhóm làm song song dưới áp lực thời gian: người kiểm tra dashboard, người đề xuất rollback, người theo dõi database, người liên lạc khách hàng. Nếu không rõ ai nhận việc và cần báo lại điều gì, toàn đội dễ:

- **Bỏ trống nhiệm vụ quan trọng:** mọi người tưởng người khác đang xử lý.
- **Làm trùng:** hai kỹ sư điều tra cùng giả thuyết hoặc cùng đổi một cấu hình.
- **Làm xung đột:** một người rollback trong khi người khác deploy hotfix.
- **Đánh đồng thao tác với kết quả:** “đã chạy lệnh” bị coi là “người dùng đã khôi phục”.
- **Mất kiểm soát thời gian:** Incident Commander (IC) không biết nên chờ, gọi người dự phòng hay đổi ưu tiên.
- **Thiếu dấu vết:** postmortem khó tái dựng ai biết gì, làm gì, vì sao và tác động của quyết định.

Giao việc rõ ràng hỗ trợ cả ba luồng **điều tra, giảm thiểu và truyền thông**. Luồng điều tra cần trả về bằng chứng; luồng giảm thiểu cần trả về kết quả đo và tác dụng phụ; luồng truyền thông cần trả về nội dung/phạm vi đã gửi và phản hồi quan trọng. Mọi luồng vẫn sử dụng **một incident ID** và kênh điều phối chính.

### 1.1. Vai trò, mục tiêu và nhiệm vụ là ba thứ khác nhau

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Vai trò (role)** | Người này chịu trách nhiệm điều phối loại công việc nào? | @ops-a nhận vai trò Operations Lead. |
| **Mục tiêu (objective)** | Trạng thái hoặc kết quả nào cần đạt để giảm tác động người dùng? | Khôi phục checkout an toàn tại APAC mà không tạo giao dịch trùng. |
| **Nhiệm vụ (task/action)** | Ai thực hiện bước cụ thể nào để cung cấp bằng chứng hoặc tiến tới mục tiêu? | @db-b đối soát mẫu request timeout với trạng thái giao dịch và báo IC kết quả. |

Nhận **vai trò Ops** không mặc nhiên có nghĩa đã nhận tất cả nhiệm vụ Ops. Ngược lại, một chuyên gia có thể nhận một nhiệm vụ phân tích cụ thể mà không trở thành Operations Lead. Cả hai cấp độ nhận trách nhiệm đều cần rõ ràng khi phối hợp.

Một mục tiêu có thể có nhiều nhiệm vụ độc lập. Một nhiệm vụ có thể thay đổi hoặc bị hủy khi bằng chứng mới xuất hiện, trong khi mục tiêu bảo vệ người dùng vẫn giữ nguyên.

### 1.2. Mục tiêu không đồng nghĩa phương án

Phát biểu “rollback ngay” là một **phương án hoặc hành động**. Phát biểu “giảm tỷ lệ checkout thất bại và xác minh giao dịch không bị ghi trùng” là **mục tiêu**. Nếu rollback không hiệu quả hoặc có nguy cơ với schema dữ liệu, IC cần đổi phương án mà không mất định hướng.

Người giao việc nên nêu cả:

- **Tại sao:** vấn đề/mục tiêu nào nhiệm vụ phục vụ.
- **Cần làm gì:** phạm vi hành động hoặc kiểm chứng cụ thể.
- **Khi nào có tín hiệu để quyết định tiếp:** điểm báo cáo, tiêu chí hoàn thành và điều kiện leo thang.

## 2. “Hợp đồng giao việc” tối thiểu

Trong Incident Command, một nhiệm vụ hiệu quả là một **cam kết hành động có thể theo dõi**, dù ghi bằng chat, incident tool hay ticket.

| Trường | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| `incident_id` | Gắn việc với bản ghi sự cố chuẩn | `INC-20260416-0042` |
| `task_id` | Mã nhiệm vụ ổn định trong incident, giúp tìm lại | `INV-03` |
| `purpose` | Mục tiêu/rủi ro cần xử lý | Xác định có giao dịch bị ghi hai lần hay không |
| `action_or_question` | Việc phải làm hoặc câu hỏi phải trả lời | Đối soát request timeout với transaction ID trong phạm vi được phép |
| `scope` | Service, vùng, cửa sổ thời gian, dữ liệu/phiên bản | Payments API, APAC, 09:09–09:20 ICT |
| `owner` | **Một** người/đầu mối chịu trách nhiệm báo kết quả | `@db-oncall` |
| `acceptance` | Đã nhận hay đang chờ ACK, khi nào nhận | `ACK lúc 09:17 ICT` |
| `expected_output` | Bằng chứng/sản phẩm cần trả lại, cách biết đạt | Bảng đối soát, kết luận có giới hạn, rủi ro replay |
| `report_by` | **Điểm báo cáo lại**, kể cả khi chưa hoàn thành | `09:25 ICT` |
| `completion_target` *(nếu có)* | Hạn/kỳ vọng hoàn thành có cơ sở | “Khi có kết quả kiểm chứng đủ tin cậy” |
| `constraints` | Điều kiện an toàn, quyền, điều không được tự làm | Không tự replay hoặc sửa trạng thái giao dịch |
| `dependencies` | Cần đầu vào/quyết định từ ai; điều gì chặn việc | Quyền truy vấn chỉ đọc, mẫu dữ liệu từ Payments |
| `escalate_on` | Tình huống phải báo ngay | Có dấu hiệu ghi trùng hoặc mất dữ liệu |
| `record_url` | Nơi lưu thông tin và bằng chứng | Incident timeline/task record |

Không nhất thiết gõ đủ 14 nhãn trong mọi tin nhắn. Khi sự cố đang tăng tác động, ưu tiên một mẫu ngắn có **owner, đầu ra, thời điểm báo lại, rủi ro và incident ID**; thông tin bổ sung có thể nằm trong task board.

**Điểm tối quan trọng:** “@db-oncall kiểm tra DB” thiếu cả mục tiêu, phạm vi, bằng chứng cần trả lại lẫn điểm báo cáo. Câu này dễ khiến IC phải hỏi nhiều lần hoặc hiểu nhầm việc “đang xem” là đã hoàn thành.

### 2.1. Nguyên tắc một owner chính

Mỗi nhiệm vụ nên có **một đầu mối chịu trách nhiệm báo lại** (directly responsible individual, DRI), dù nhiều người cùng thực hiện.

Ví dụ “@db-a và @payments-b cùng làm, ai có kết quả thì báo” thường mơ hồ. Rõ hơn:

- **Owner:** @db-a tổng hợp và báo IC.
- **Collaborator:** @payments-b cung cấp log/traces theo phạm vi được cấp quyền.
- **Đầu ra:** @db-a gửi kết luận đối soát, nêu giới hạn mẫu và đường dẫn chứng cứ.
- **Điểm báo cáo:** 09:25 ICT hoặc ngay khi phát hiện khả năng mất/ghi trùng dữ liệu.

Một người có thể đồng thời làm owner nhiều việc nhỏ, nhưng IC phải cân nhắc tải thực tế và mức ưu tiên. Nếu chủ việc không thể nhận, tìm người khác hoặc giảm số việc đang giao, tránh “giao cho cả nhóm” để che khoảng trống trách nhiệm.

### 2.2. Giao việc không trao thêm quyền ngoài chính sách

Một task được IC giao **không tự động cho phép** người nhận chạy lệnh thay đổi production, truy xuất dữ liệu nhạy cảm, công bố ra ngoài hoặc bỏ qua quy trình emergency change. Người giao phải phân biệt:

- **Quyền điều phối:** IC quyết định ưu tiên, thứ tự và phụ thuộc.
- **Quyền thao tác:** người/nhóm có thẩm quyền triển khai theo runbook.
- **Quyền phê duyệt:** vai trò được giao quyền với hành động rủi ro cao.
- **Quyền truyền thông:** người được phép phát hành thông tin cho từng đối tượng.

Nếu quyền chưa đủ, nhiệm vụ ban đầu có thể là **chuẩn bị đề xuất, đánh giá rủi ro và xin phê duyệt**; không mô tả như đã được quyền thực hiện.

## 3. Giao → ACK → làm → báo lại → xác minh

Một vòng đời rõ ràng giúp IC biết **việc đã được nhận chưa, đang tiến triển hay bị chặn, kết quả có đáp ứng mục tiêu không**.

```mermaid
flowchart TD
    A["IC/Ops xác định mục tiêu và việc cần làm"] --> B["Giao task có ID, owner, đầu ra, report_by, guardrail"]
    B --> C{"Người được giao ACK nhận?"}
    C -- "Không/không thể" --> D["Bố trí owner khác, backup hoặc chia lại phạm vi"]
    D --> B
    C -- "Có" --> E["Owner thực hiện trong phạm vi được phép"]
    E --> F{"Có blocker, rủi ro hoặc ảnh hưởng lớn?"}
    F -- "Có" --> G["Báo ngay, đề xuất quyết định hoặc escalation"]
    G --> H["IC điều chỉnh ưu tiên/phạm vi/quyền/owner"]
    H --> E
    F -- "Không" --> I["Đến report_by hoặc có kết quả"]
    I --> J["Báo bằng chứng, giới hạn, trạng thái và đề xuất bước tiếp"]
    J --> K{"Đầu ra đã được xác minh, đạt tiêu chí?"}
    K -- "Chưa" --> H
    K -- "Rồi" --> L["Ghi timeline, đóng task hoặc giao tiếp việc kế"]
```

Quy trình thực hành:

1. **Chuẩn bị:** IC/Ops chọn việc có tác động rõ tới mục tiêu, kiểm tra trùng lặp và phụ thuộc.
2. **Giao:** tin nhắn chứa ID sự cố, mã việc, mục tiêu, phạm vi, đầu ra, người nhận, điểm báo cáo lại và giới hạn.
3. **Nhận:** người được gọi phản hồi **ACK** hoặc **DECLINE/BLOCKED**; im lặng không phải nhận.
4. **Thực hiện:** owner chủ động làm trong quyền được giao, ghi các phép thử/thay đổi đáng kể.
5. **Báo lại:** tại mốc đã hẹn, hoặc sớm hơn khi có phát hiện quan trọng; báo cả khi **chưa hoàn thành**.
6. **Kiểm chứng và quyết định:** người điều phối/đầu mối kỹ thuật xác nhận kết quả đã đủ, cập nhật SITREP, giao bước tiếp hoặc đóng việc.
7. **Ghi nhận:** timeline lưu kết luận, thời điểm, owner và link nguồn chứng cứ.

Ở sự cố nghiêm trọng, một số bước có thể diễn ra trong vài câu chat hoặc cuộc gọi. **Nhanh không đồng nghĩa bỏ qua xác nhận**: nếu quyết định qua lời nói, người ghi timeline cần tóm tắt lại và được các bên liên quan xác nhận khi có thể.

## 4. Mẫu giao việc có thể dùng ngay

### 4.1. Mẫu ngắn cho nhiệm vụ điều tra

```text
[ASSIGN][INV-03] INC-20260416-0042 | 09:17 ICT
To: @db-oncall
Mục tiêu: Xác định nguy cơ ghi trùng/mất giao dịch khi checkout timeout.
Việc cần làm: Đối soát mẫu request timeout 09:09–09:16 ICT với trạng thái
              giao dịch backend trong phạm vi dữ liệu được cấp quyền.
Đầu ra: Số mẫu đối soát, kết quả, giới hạn kết luận, rủi ro với retry/replay.
Giới hạn: Chỉ đọc; không tự sửa dữ liệu hoặc replay hàng đợi.
Báo lại: Trước 09:25 ICT dù chưa xong; báo NGAY nếu có dấu hiệu ghi trùng.
Xin phản hồi [ACK INV-03] hoặc [DECLINE INV-03].
```

### 4.2. Mẫu cho phương án giảm thiểu cần phê duyệt

```text
[ASSIGN][MIT-02] INC-20260416-0042 | 09:18 ICT
To: @ops-lead
Mục tiêu: Giảm lỗi checkout APAC an toàn.
Việc cần làm: Đánh giá chuyển traffic khỏi pool A, capacity pool B,
              tác dụng phụ với trạng thái giao dịch và phương án đảo ngược.
Đầu ra: Đề xuất GO/NO-GO kèm bằng chứng, phạm vi, guardrail, phép đo sau đổi.
Giới hạn: Chưa thực thi trước khi được người có thẩm quyền theo runbook duyệt.
Báo lại: 09:23 ICT, hoặc ngay nếu rủi ro mở rộng.
Phụ thuộc: Kết quả sơ bộ INV-03; quyền phê duyệt @authorized-operator.
Xin ACK/DECLINE.
```

Giao nhiệm vụ `MIT-02` chỉ yêu cầu **đánh giá và đề xuất**. Khi quyết định thực thi được duyệt, IC/Ops có thể ghi một task thực thi riêng với operator, điểm dừng, người giám sát và phép đo; tránh để một thông điệp đánh giá bị hiểu nhầm là lệnh thay đổi production.

### 4.3. Mẫu nhiệm vụ truyền thông

```text
[ASSIGN][COM-01] INC-20260416-0042 | 09:19 ICT
To: @comms-oncall
Mục tiêu: Đưa thông tin nhất quán đến CS và khách hàng bị ảnh hưởng.
Việc cần làm: Soạn bản cập nhật dựa trên SITREP 09:16, nêu tác động
              đã xác minh, tiến trình và lần cập nhật tiếp.
Đầu ra: Bản dự thảo cho CS, bản đối ngoại nếu thuộc phạm vi cần phát;
        nêu người có quyền duyệt và trạng thái đã gửi/chưa gửi.
Giới hạn: Không kết luận root cause hoặc đưa ETA chưa xác minh.
Báo lại: 09:24 ICT; bản phát hành theo lịch/phê duyệt đã thống nhất.
Xin ACK/DECLINE.
```

**Trách nhiệm “soạn thông điệp” và “phát hành thông điệp” có thể khác owner.** Khi có cơ chế phê duyệt, task phải nêu người quyết định và tình trạng duyệt; “đã soạn” chưa đồng nghĩa “đã gửi”.

## 5. ACK nghĩa là chấp nhận trách nhiệm thực tế

IC chỉ được tính là có owner khi người nhận trả lời rõ ràng. Cần phân biệt **ACK lời gọi**, **ACK vai trò** và **ACK nhiệm vụ**.

| Phản hồi | Đủ xác nhận nhiệm vụ? | Hành động tiếp |
| --- | --- | --- |
| “`[ACK INV-03]` Tôi nhận đối soát, báo lúc 09:25.” | **Có** | Ghi owner và thời điểm nhận. |
| “Đã thấy page.” | **Chưa** | Hỏi có nhận được task, phạm vi và điểm báo cáo không. |
| Emoji đã xem, tham gia bridge nhưng không phản hồi | **Chưa** | Gửi yêu cầu ACK rõ ràng hoặc chuyển cấp. |
| “Tôi chỉ có quyền đọc metrics, không truy vấn giao dịch.” | **Chưa nhận nguyên nhiệm vụ** | Chia scope hoặc tìm người được cấp quyền. |
| “`[ACK INV-03]` nhưng chỉ làm đến 09:22; sau đó cần người khác.” | **Nhận có điều kiện** | Ghi giới hạn và lập bàn giao/owner kế nhiệm. |
| “`[DECLINE MIT-02]` vì đang xử lý incident khác.” | **Không** | Chọn backup hoặc điều chỉnh ưu tiên. |
| “Tôi đã nhận vai Ops Lead.” | **Không tự động** đối với task mới | Xác nhận riêng khi việc có rủi ro hoặc đầu ra/hạn riêng. |

Một mẫu ACK tốt:

```text
[ACK INV-03] INC-20260416-0042 | 09:18 ICT
Tôi nhận nhiệm vụ điều tra đối soát trong phạm vi được cấp quyền.
Đầu ra: kết luận theo mẫu + các rủi ro retry/replay.
Báo lại: trước 09:25 ICT; sẽ báo ngay nếu phát hiện nguy cơ ghi trùng.
Blocker hiện tại: chưa có.
```

Nếu người nhận thấy scope quá lớn hoặc không khả thi, phải nói ngay. Đó là thông tin giúp IC phân công lại, **không phải thất bại cá nhân**.

### 5.1. Thời gian chờ ACK và đường chuyển cấp

Thời hạn chờ ACK phải theo quy định lịch trực, mức severity và cơ chế paging của tổ chức. Không có con số cố định áp dụng cho mọi hệ thống. Khi quá mốc:

1. Xác nhận thông điệp đã đến đúng on-call hiện hành và không gửi trùng sang người đã hết ca.
2. Dùng kênh escalation/backup được chỉ định.
3. Trong lúc chờ, công khai task đang **PENDING_ACK** và ai xử lý tạm nếu cần.
4. Điều chỉnh ưu tiên hoặc thu hẹp phạm vi cho người đang khả dụng.
5. Ghi thời điểm gọi, kết quả liên lạc và khi nào nhiệm vụ thật sự có owner.

Không tự ghi `IN_PROGRESS` khi chưa có ACK chỉ vì ticket đã được tạo. Hệ thống tự động có thể gợi ý owner nhưng không thay thế sự xác nhận người chịu trách nhiệm.

## 6. Mục tiêu, đầu ra và điều kiện hoàn thành

Một nhiệm vụ cần có **đầu ra dùng được để quyết định**. Câu “điều tra database” chưa cho biết khi nào xong hoặc báo gì. Câu “đối chiếu trace timeout với saturation của DB pool trong cửa sổ 09:09–09:20, gửi kết luận ủng hộ/bác bỏ giả thuyết và mức độ tin cậy” rõ hơn.

### 6.1. Thiết kế điều kiện kiểm chứng theo loại nhiệm vụ

| Loại việc | Đầu ra mong đợi | Cách xác minh trước khi đóng |
| --- | --- | --- |
| **Điều tra** | Quan sát/bằng chứng, giả thuyết đã kiểm tra, phần chưa rõ | Có nguồn, cửa sổ dữ liệu, phạm vi và kết luận không vượt quá bằng chứng. |
| **Giảm thiểu** | Hành động đã thực hiện trong phạm vi được phép; kết quả trước/sau và rủi ro phụ | Metric, synthetic, kiểm tra dữ liệu/khách hàng đáp ứng điều kiện đã thống nhất. |
| **Kiểm tra phục hồi** | Đánh giá end-to-end sau mitigation | Không chỉ “hết alert”; xác minh luồng người dùng, dependency và backlog phù hợp. |
| **Truyền thông** | Bản tin đã duyệt/gửi cho đúng nhóm, đúng thời điểm | Có bằng chứng phê duyệt, nơi gửi, thời điểm và mốc cập nhật tiếp. |
| **Gọi chuyên gia** | Chuyên gia ACK đúng phạm vi và tham gia theo đầu mối | Xác nhận nhận việc/role, kênh, task giao và người phụ trách. |
| **Bảo toàn chứng cứ** | Dữ liệu quan sát được lưu phù hợp chính sách | Đúng quyền, nguồn, thời điểm và quy trình bảo mật; không sao chép nhạy cảm tràn lan. |

Để giao việc rõ hơn, có thể kiểm tra năm yếu tố:

- **Cụ thể:** hành động/câu hỏi gắn một phần của sự cố.
- **Đo được:** biết loại bằng chứng nào chứng minh đã làm được.
- **Khả thi:** owner có quyền, năng lực, thời gian và công cụ hay không.
- **Phù hợp:** việc này tiến gần mục tiêu bảo vệ người dùng hoặc giảm bất định quan trọng.
- **Có mốc:** có thời điểm báo lại và điều kiện leo thang.

Đây là cách vận dụng tư duy mục tiêu có thể kiểm chứng trong bối cảnh sự cố; không biến thành yêu cầu điền biểu mẫu dài mỗi lần giao việc.

### 6.2. Tách “đã làm” khỏi “đã đạt”

Ví dụ sau khi có người chạy rollback:

| Mệnh đề | Đã chứng minh điều gì? |
| --- | --- |
| “Lệnh rollback chạy thành công.” | Công cụ hoàn tất thao tác; **chưa chứng minh** dịch vụ đã phục hồi. |
| “Phiên bản chạy đã quay về bản cũ ở toàn bộ instance dự kiến.” | Thay đổi cấu hình/version hoàn tất theo phạm vi kiểm chứng. |
| “Error rate giảm trong hai cửa sổ đo liên tiếp.” | Chỉ số lỗi cải thiện; cần xem mẫu số, synthetic, thời gian và dịch vụ khác. |
| “Checkout end-to-end, transaction integrity và backlog đạt ngưỡng runbook.” | Có bằng chứng mạnh hơn về khôi phục, IC vẫn phải xác nhận theo quy trình. |

**Đóng một task** và **đóng incident** là hai quyết định khác nhau. Task rollback có thể hoàn tất, trong khi incident vẫn đang theo dõi vì hậu quả tồn đọng hoặc nguy cơ dữ liệu chưa được xử lý.

### 6.3. Hỏi “bằng chứng nào đủ để ra quyết định tiếp?”

Đầu ra hữu ích không luôn là một con số. Khi chưa đo được toàn bộ ảnh hưởng, nhiệm vụ có thể yêu cầu:

- Chứng minh giả thuyết A không phù hợp với dữ kiện hiện có.
- Xác nhận một phương án **không an toàn**, nêu lý do và đề xuất phương án khác.
- Xác định phần dữ liệu **chưa thể kết luận**, cùng rủi ro và kế hoạch thu thập.
- Kết luận **không đủ quyền thực hiện**, xác định người có thẩm quyền cần gọi.

Những kết quả này vẫn có thể được **đóng đúng nghĩa** nếu đáp ứng hợp đồng đầu ra: chúng làm giảm bất định hoặc giúp IC ra quyết định an toàn.

## 7. Điểm báo cáo lại, hạn hoàn thành và ETA khôi phục

Đây là ba mốc khác nhau, cần phân biệt ngay trong tin nhắn:

| Mốc | Ý nghĩa | Có nhất thiết đồng nghĩa việc hoàn thành? |
| --- | --- | --- |
| **`report_by` — báo lại** | Thời điểm owner cập nhật dù đã xong, đang làm hay bị chặn | **Không** |
| **`completion_target` — kỳ vọng hoàn thành** | Hạn dự kiến để có đầu ra; có thể thay đổi khi có phụ thuộc hoặc dữ liệu mới | **Không đảm bảo** |
| **`next_incident_update` — SITREP/Comms** | Khi IC/Comms công bố tình hình chung tới nhóm liên quan | **Không** |
| **ETA khôi phục** | Ước lượng thời gian hệ thống phục hồi đủ điều kiện | Chỉ dùng khi có cơ sở hợp lý, không suy ra từ mốc báo lại |

Ví dụ:

```text
Task INV-03:
  Báo lại: 09:25 ICT, kể cả chưa đối soát xong.
  Hoàn thành dự kiến: chưa đủ dữ liệu để ước lượng.
  Báo ngay: nếu phát hiện khả năng trùng giao dịch.
Incident SITREP:
  Lần cập nhật tiếp: trước 09:27 ICT.
  ETA khôi phục: chưa xác định.
```

Một task có thể báo **“chưa xong nhưng đã loại trừ giả thuyết X, còn chờ quyền truy cập Y”**. Việc này vẫn có giá trị vì IC có thể tiếp tục giao song song các nhiệm vụ khác hoặc đổi ưu tiên.

### 7.1. Khi nào phải báo trước lịch?

Những điều kiện thường cần báo ngay:

- Tác động người dùng lan rộng, severity hoặc rủi ro dữ liệu/an ninh tăng.
- Giả thuyết quan trọng bị bác bỏ hoặc có bằng chứng mới làm thay đổi hướng khắc phục.
- Thao tác gây hậu quả không mong đợi, chạm điều kiện dừng, hoặc không thể đảo ngược như dự kiến.
- Việc đang làm xung đột với hành động của workstream khác.
- Thiếu quyền, thiếu chuyên gia, công cụ không khả dụng, blocker khiến báo trễ.
- Phát hiện thông tin cần thay đổi hướng dẫn khách hàng hoặc thông báo đã phát.
- Task đã hoàn tất sớm và kết quả đủ ảnh hưởng đến quyết định hiện tại.

Khi báo sớm, người nhận cần nêu cụ thể điều gì đã xảy ra và **IC cần quyết định gì**. Một cảnh báo “gấp” nhưng thiếu nội dung có thể tạo thêm tải cho kênh.

### 7.2. Điểm báo cáo phải phù hợp nhịp điều phối

Nếu bản SITREP định phát lúc 09:27, các đầu ra quan trọng có thể được hẹn trước mốc đó để IC tổng hợp và Comms kiểm chứng. Tuy nhiên, không ép mọi task phải hoàn thành trước 09:27. Chỉ cần cung cấp tình trạng, bằng chứng hiện có và dự kiến tiếp theo. Các thời điểm trong bài đều mang tính minh họa; **runbook/severity nội bộ mới quyết định cadence và escalation thực tế**.

## 8. Báo lại có cấu trúc: đã làm gì, biết gì, cần gì

Để IC tiếp nhận nhiều luồng mà không phải đọc toàn bộ log, mỗi owner nên báo ngắn nhưng có thể hành động.

### 8.1. Mẫu báo cáo đang tiến hành

```text
[REPORT][INV-03] INC-20260416-0042 | 09:25 ICT
Trạng thái: IN_PROGRESS (đã ACK lúc 09:18)
Đã làm: Đối soát 40 request timeout APAC trong cửa sổ 09:09–09:16.
Kết quả xác nhận: 6 request đã ghi giao dịch thành công dù client timeout.
Giới hạn: Đây là mẫu kiểm tra, chưa đại diện toàn bộ APAC.
Rủi ro: Replay thiếu idempotency có thể gây ghi trùng.
Blocker: Chưa truy cập được phần log callback (đang xin quyền).
Đề xuất: Không replay batch; nhờ @payments-primary xác minh retry semantics.
Cần IC: Điều phối quyền truy cập và xác nhận owner đối soát mở rộng.
Báo lại tiếp: 09:35 ICT, hoặc ngay nếu xác minh có giao dịch trùng.
Bằng chứng: <link dashboard/timeline đã cấp quyền>
```

Đây là một **bản báo lại thành công** theo đúng `report_by` dù nhiệm vụ chưa hoàn thành. Người chỉ huy biết bằng chứng mới, rủi ro, blocker và quyết định cần thực hiện.

### 8.2. Mẫu kết quả hoàn thành

```text
[RESULT][MIT-02] INC-20260416-0042 | 09:29 ICT
Owner: @ops-lead | Trạng thái đề nghị: AWAITING_VERIFICATION
Đã thực hiện: Chuyển traffic theo phạm vi được duyệt từ 09:24–09:26.
Approval/decision: D-03, người duyệt <link>.
Trước: Gateway 5xx ~16% ở APAC, 09:19–09:23 ICT.
Sau: Gateway 5xx ~5%, 09:26–09:29 ICT; synthetic còn lỗi ở một vùng.
Tác dụng phụ: Chưa thấy pool B quá tải; backlog chưa xác minh.
Đánh giá: Mitigation cải thiện một phần, chưa kết luận phục hồi.
Cần: @ops-secondary tiếp tục synthetic và @db-oncall đối soát backlog.
Review tiếp: 09:38 ICT; ghi vào timeline <link>.
```

Trong trường hợp này, **nhiệm vụ thực thi chuyển traffic** có thể được ghi hoàn tất sau khi xác nhận cấu hình và phạm vi, còn **nhiệm vụ xác minh kết quả** vẫn mở. Không dùng từ “DONE/RESOLVED” chung cho cả thao tác và tác động nếu không rõ phạm vi.

### 8.3. Mẫu khi bị chặn

```text
[BLOCKED][INV-04] INC-20260416-0042 | 09:22 ICT
Owner: @payments-sme
Đã hoàn thành: Thu thập trace từ Gateway.
Blocker: Không có quyền đọc trạng thái hàng đợi callback; cần @queue-oncall.
Ảnh hưởng: Chưa thể kết luận có backlog cần xử lý.
Phương án trong lúc chờ: Tiếp tục phân tích trace và retry pattern.
Yêu cầu IC/Ops: Gọi queue-oncall có quyền; chưa tự thao tác hàng đợi.
Điểm báo tiếp: 09:30 ICT hoặc ngay khi có quyền/dữ kiện.
```

Thay vì nhắn “đang bị block”, owner cần nêu **blocker nào, đang chặn kết quả nào và cần ai quyết định/cung cấp điều gì**. IC có thể xử lý blocker bằng gọi người dự phòng, chia lại nhiệm vụ hoặc sửa mục tiêu.

## 9. Trạng thái task và một bảng việc dễ quan sát

Sử dụng bộ trạng thái đơn giản, tên cụ thể có thể khác giữa các công cụ:

| Trạng thái gợi ý | Ý nghĩa vận hành | Hành động tiếp |
| --- | --- | --- |
| `PROPOSED` | Có ý tưởng việc, chưa chốt ưu tiên/owner | IC/Ops xác định có cần làm. |
| `PENDING_ACK` | Đã gửi yêu cầu giao, chưa ai chính thức nhận | Nhắc/escalate theo runbook, ghi người phụ trách tạm. |
| `IN_PROGRESS` | Owner đã ACK và đang làm | Theo dõi `report_by` và điều kiện báo khẩn. |
| `BLOCKED` | Không thể tiếp tục phần quan trọng vì phụ thuộc, quyền hoặc rủi ro | Giao người gỡ blocker, đánh giá đổi scope/owner. |
| `AWAITING_VERIFICATION` | Đã cung cấp đầu ra/hành động nhưng cần kiểm chứng | Người có trách nhiệm xác nhận theo tiêu chí. |
| `DONE` | Đầu ra đạt điều kiện task, bằng chứng đã được ghi | Cập nhật SITREP/timeline; đóng việc. |
| `CANCELLED` / `SUPERSEDED` | Việc không còn phù hợp hoặc được thay bằng nhiệm vụ khác | Ghi lý do, liên kết task mới, hủy thao tác dở đúng cách. |

Trạng thái giúp nhìn tổng quan, nhưng **không thay thế nội dung báo lại**. “IN_PROGRESS” trong 20 phút không đủ để biết tiến độ. “DONE” không có bằng chứng khiến IC không thể kết luận đã giảm ảnh hưởng.

### 9.1. Action board minh họa

| Task | Luồng | Owner và ACK | Đầu ra | Báo lại | Trạng thái / phụ thuộc |
| --- | --- | --- | --- | --- | --- |
| `INV-03` | Điều tra dữ liệu | @db-oncall, ACK 09:18 | Đối soát timeout/commit, rủi ro replay | 09:25 | IN_PROGRESS; cần log callback |
| `INV-04` | Điều tra tracing | @payments-sme, ACK 09:19 | Tương quan lỗi theo route và version | 09:24 | BLOCKED; cần quyền queue |
| `MIT-02` | Giảm thiểu | @ops-lead, ACK 09:19 | Đề xuất chuyển traffic có guardrail; sau đó đo hiệu quả | 09:23 | AWAITING_APPROVAL *(nếu công cụ hỗ trợ)* |
| `COM-01` | Truyền thông | @comms-oncall, ACK 09:20 | Dự thảo cập nhật CS, trạng thái duyệt/gửi | 09:24 | IN_PROGRESS; cần SITREP |
| `VER-01` | Xác minh | @ops-secondary, ACK 09:26 | Synthetic, backlog và số liệu sau thay đổi | 09:38 | IN_PROGRESS; phụ thuộc MIT-02 |

Khi triển khai bảng thật, nên đồng bộ trạng thái chính thức trong một incident tool hoặc một nơi tra cứu chuẩn. Bảng có thể cập nhật tự động từ chat, nhưng task owner phải kiểm tra các trường bị suy diễn sai và phản hồi các trạng thái quan trọng.

### 9.2. Không lạm dụng số lượng task

Nếu IC tạo hàng chục nhiệm vụ ngang hàng, chi phí theo dõi có thể vượt lợi ích. Tách nhiệm vụ khi:

- Có **owner khác**, đầu ra khác hoặc quyền thao tác khác.
- Một phần có thể hoàn thành và kiểm chứng độc lập.
- Có phụ thuộc hoặc mốc báo quan trọng cần theo dõi riêng.

Ngược lại, các thao tác nhỏ như “mở dashboard, chọn region, xem biểu đồ” có thể là các bước trong một nhiệm vụ điều tra duy nhất. Dùng khả năng phán đoán để giữ bảng việc gọn, theo mục tiêu ưu tiên hiện tại.

## 10. Phụ thuộc, thay đổi ưu tiên và tránh thao tác xung đột

### 10.1. Khi một nhiệm vụ phải chờ nhiệm vụ khác

Không phải mọi thứ đều phải chờ tuần tự. Phân biệt:

- **Phụ thuộc cứng:** MIT-02 không được chuyển traffic trước khi có phê duyệt kỹ thuật bắt buộc.
- **Phụ thuộc dữ liệu:** VER-01 cần số liệu sau thao tác MIT-02.
- **Phụ thuộc một phần:** Ops có thể chuẩn bị rollback và đánh giá capacity trong khi Investigation tiếp tục kiểm tra nguyên nhân.
- **Không phụ thuộc:** Comms có thể soạn bản tin ảnh hưởng đã xác nhận dù chưa rõ root cause.

Mẫu mô tả phụ thuộc:

```text
[DEPENDENCY] MIT-02 cần:
- [HARD] Quyền phê duyệt chuyển traffic từ authorized operator.
- [SOFT] Kết quả INV-03 về rủi ro transaction để chỉnh guardrail.
Song song: Ops kiểm tra capacity pool B và chuẩn bị tiêu chí rollback.
Không thực thi phần có rủi ro cho đến khi các điều kiện bắt buộc được đáp ứng.
```

Ghi rõ **nhiệm vụ chờ cái gì** và **phần nào vẫn làm được** giúp giảm thời gian nhàn rỗi mà không vi phạm an toàn.

### 10.2. Hai người cùng thay đổi một thành phần

Giả sử một SME muốn restart database pool để kiểm tra giả thuyết, trong khi Ops chuẩn bị chuyển traffic và người khác muốn deploy hotfix. IC/Ops phải chốt thứ tự thao tác, phạm vi, người có quyền và người theo dõi. Những thay đổi production có thể cần cơ chế khóa/thỏa thuận duy nhất theo runbook.

Một nhiệm vụ giao ra nên nêu **không tự tạo thay đổi production mới** khi đang có hành động khác chưa được phối hợp. Khi phát hiện xung đột, owner báo ngay và tạm dừng phần liên quan theo quy trình an toàn.

### 10.3. Khi severity, ảnh hưởng hoặc ưu tiên thay đổi

IC có thể dừng hoặc thay một task, nhưng cần ghi:

1. Thay đổi nào trong SITREP hoặc rủi ro khiến ưu tiên đổi.
2. Task nào còn làm, task nào dừng/hủy, task nào cần bổ sung.
3. Owner mới có ACK chưa; có thao tác dở cần đưa về trạng thái an toàn không.
4. Thời điểm báo lại và người cần nhận thông tin có thay đổi không.
5. Liên kết giữa task cũ và task mới để postmortem tái dựng quyết định.

Không âm thầm bỏ một nhiệm vụ đã giao; người nhận có thể đang tiếp tục làm trên production theo ưu tiên cũ. Thông báo `CANCELLED`/`SUPERSEDED` cần được ACK khi có khả năng thao tác đang diễn ra.

## 11. Bàn giao nhiệm vụ khi đổi người hoặc đổi ca

Bàn giao bảo đảm **trách nhiệm và hiểu biết không bị đứt đoạn**. Một hành động gần hoàn tất có thể vẫn nguy hiểm nếu owner rời mà người mới không biết điều kiện dừng hoặc phạm vi thay đổi.

### 11.1. Hợp đồng bàn giao

Một bản bàn giao cần có:

- Incident ID, task ID, mục tiêu và độ ưu tiên hiện tại.
- Trạng thái, việc đã hoàn tất và điều gì còn mở.
- Bằng chứng, giả thuyết, kết luận bị bác bỏ và các đường dẫn cần thiết.
- Các rủi ro, guardrail, thao tác production đang thực hiện hoặc chờ phê duyệt.
- Phụ thuộc, chủ sở hữu liên quan và mốc báo lại mới.
- Người nhận kế nhiệm **ACK rõ ràng** và đã có quyền/công cụ cần dùng.
- Thời điểm chuyển trách nhiệm được công bố trong kênh/timeline.

```text
[HANDOFF PROPOSED] INC-20260416-0042 | INV-03 | 10:00 ICT
Owner cũ: @db-a -> đề xuất owner mới: @db-b
Mục tiêu: Đối soát timeout/commit, xác minh không ghi trùng.
Đã làm: Kiểm tra 120 request mẫu; có một số client timeout nhưng commit.
Chưa làm: Đối chiếu callback backlog và phạm vi retry.
Guardrail: Không replay/sửa trạng thái giao dịch nếu chưa có phê duyệt.
Bằng chứng: <link>, timeline: <link>
Phụ thuộc: @queue-oncall xác nhận quyền truy vấn.
Báo lại kế tiếp: 10:12 ICT; báo ngay khi phát hiện ghi trùng.
@db-b xin phản hồi [ACK HANDOFF INV-03] sau khi đọc và có quyền truy cập.

[ACK HANDOFF INV-03] Tôi nhận INV-03 từ 10:00 ICT;
đã xem bằng chứng, xác nhận guardrail và mốc báo 10:12.

[OWNER UPDATE] INV-03: @db-a -> @db-b, hiệu lực 10:00 ICT.
```

Nếu chưa có ACK, trách nhiệm không được coi là đã bàn giao. Người cũ hoặc người được quy định trong quy trình trực phải giữ đầu mối tạm/escalate, đồng thời tránh khiến ca cũ tiếp tục vô thời hạn mà không huy động dự phòng.

### 11.2. Khi chủ việc đột ngột không liên lạc được

IC/Ops kiểm tra tình trạng thực tế từ task board và timeline, gọi backup, xác định có thao tác đang thực thi cần giám sát hoặc dừng an toàn. Không suy đoán chủ việc đã hoàn thành vì không phản hồi. Người nhận mới phải nêu rõ đã tiếp quản **việc cụ thể nào**, những tác vụ khác cần phân công lại ra sao.

## 12. Tình huống xuyên suốt: checkout lỗi và nguy cơ giao dịch trùng

Giả sử một dịch vụ thương mại điện tử có Checkout API, Payments Service và hàng đợi callback. Tại APAC, lỗi 5xx tăng bất thường, synthetic checkout thất bại và hỗ trợ khách hàng nhận phản ánh không thể hoàn tất thanh toán. Các con số, mã, vai trò và thời điểm dưới đây là **dữ liệu mô phỏng**.

Incident được tuyên bố với ID `INC-20260416-0042`, severity tạm `SEV-2` và IC đã nhận điều phối. Mục tiêu chung: **giảm checkout thất bại, tránh mất/ghi trùng giao dịch và kiểm chứng khôi phục bằng dữ liệu người dùng thực tế**.

### 12.1. Giao việc theo các mục tiêu ngắn hạn

| Giờ ICT | Task và người nhận | Kết quả phải báo | Điểm báo lại |
| --- | --- | --- | --- |
| **09:16** | `INV-01`: @sre-a xác nhận phạm vi lỗi theo route/region, ACK 09:17 | Metric có cửa sổ và mẫu số; vùng/version bị ảnh hưởng | 09:22 |
| **09:17** | `INV-03`: @db-a đối soát timeout/commit, ACK 09:18 | Kết luận theo mẫu, rủi ro retry/replay, giới hạn dữ liệu | 09:25 |
| **09:18** | `MIT-02`: @ops-a đánh giá phương án chuyển traffic, ACK 09:19 | Đề xuất, capacity, điều kiện dừng, phê duyệt cần thiết | 09:23 |
| **09:19** | `COM-01`: @comms-a soạn bản tin CS, ACK 09:20 | Dự thảo dựa trên tác động đã xác minh, nơi cần duyệt | 09:24 |
| **09:26** | `VER-01`: @ops-b xác minh kết quả sau can thiệp, ACK 09:26 | Synthetic, 5xx theo vùng, backlog và rủi ro còn lại | 09:38 |

Trong các task trên, **INV-03** có thể phát hiện rủi ro khiến **MIT-02** phải đổi phương án. **COM-01** không cần chờ tìm ra nguyên nhân mới bắt đầu soạn thông báo; chỉ cần biết tác động và điều chưa rõ.

### 12.2. Báo sớm một phát hiện làm đổi kế hoạch

```text
09:21 [EARLY REPORT][INV-03]
Một số request checkout timeout ở client nhưng được ghi giao dịch thành công.
Mẫu đối soát chưa đủ để định lượng tất cả request; chưa có bằng chứng ghi trùng.
Đề nghị không replay batch cho đến khi xác minh retry/idempotency.
Owner vẫn đang điều tra, report_by 09:25 không đổi.

09:21 [IC DECISION]
Ghi rủi ro vào SITREP. MIT-02 phải đánh giá tác động dữ liệu;
không mở task replay hàng đợi khi chưa có chứng cứ và phê duyệt.
@comms-a được thông báo có rủi ro chưa xác minh; không công bố suy đoán.

09:23 [REPORT][MIT-02]
Đã chuẩn bị phương án chuyển traffic từng phần, có capacity và đường lui.
Cần approval theo runbook; chưa thực thi. Owner @ops-a chờ quyết định.

09:24 [DECISION]
Người có thẩm quyền cho phép thực hiện trong phạm vi ghi tại D-03.
Ops tiến hành từng phần, ghi before/after; nếu pool đích quá tải thì dừng.
```

Tin báo `EARLY REPORT` có giá trị dù task chưa tới `report_by` và chưa hoàn tất; nó ngăn một hành động nguy hiểm. IC phản hồi bằng quyết định rõ ràng có người thực hiện, giới hạn và nơi ghi.

### 12.3. Hoàn thành thao tác nhưng chưa hoàn thành mục tiêu

```text
09:29 [RESULT][MIT-02]
Chuyển traffic đã thực hiện đúng phạm vi phê duyệt; Gateway 5xx giảm
từ ~16% xuống ~5% trong cửa sổ so sánh. Synthetic còn thất bại tại một vùng.
Đề nghị đóng phần "thực thi chuyển traffic" sau xác minh cấu hình;
chuyển task VER-01 tiếp tục kiểm tra khôi phục.

09:30 [STATUS][VER-01]
IN_PROGRESS; cần đủ cửa sổ quan sát, theo dõi backlog và kết quả đối soát.
Báo lại trước 09:38; chưa đủ bằng chứng để nói phục hồi hoàn toàn.

09:31 [COMMS UPDATE][COM-01]
Thông tin đã duyệt: dịch vụ đang cải thiện, vẫn tiếp tục kiểm tra.
Cập nhật tiếp theo đúng mốc công bố; không đưa ETA chưa có cơ sở.
```

Điểm mấu chốt: **“hoàn thành MIT-02” không phải “đã khôi phục incident”**. Kết quả một nhiệm vụ tạo đầu vào cho task khác và cho SITREP mới. Mọi task dùng cùng mã incident; thông báo không thể đi xa hơn bằng chứng.

### 12.4. Xử lý nhiệm vụ trễ vì blocker

Nếu 09:25 `INV-03` chưa đối soát xong vì thiếu quyền truy vấn callback, owner vẫn phải gửi báo cáo đúng giờ:

```text
[REPORT][INV-03] 09:25 ICT
Đã đối soát 40 request; phần callback chưa kiểm tra vì thiếu quyền.
Không có cơ sở kết luận ảnh hưởng toàn vùng.
Đề nghị IC gọi queue-oncall có quyền, tiếp tục đối soát phần đã truy cập.
Báo lại: 09:35 ICT; cảnh báo ngay nếu có dấu hiệu ghi trùng.
```

IC có thể giao `INV-05` cho queue-oncall để xử lý blocker hoặc chuyển phần đó sang SME có quyền, đồng thời giữ @db-a chịu trách nhiệm tổng hợp kết quả `INV-03`. Cách này tránh đánh dấu “quá hạn” như một kết luận lỗi cá nhân, mà làm rõ vấn đề nguồn lực và quyền truy cập cần giải quyết.

### 12.5. Khi chuyển sang xác nhận khôi phục

Ops tổng hợp bằng chứng synthetic, error rate, giao dịch, backlog và các phép đo theo tiêu chí runbook. Người có thẩm quyền xác nhận khôi phục và IC cập nhật trạng thái incident, sau đó Comms truyền thông. Các công việc hậu kiểm như root cause, cải tiến runbook, quan sát transaction và diễn tập được chuyển thành **action items sau sự cố** có owner và lịch thực hiện riêng. Không giữ một task “đang làm” vô hạn chỉ vì có cải tiến dài hạn.

## 13. Dùng công cụ và tự động hóa mà vẫn giữ tính trách nhiệm

Trong công cụ quản lý sự cố, một task có thể tồn tại dưới dạng issue, checklist, board card hoặc đối tượng con của incident. Ví dụ dữ liệu có cấu trúc:

```yaml
incident_id: INC-20260416-0042
task_id: INV-03
title: "Đối soát request checkout timeout với transaction commit"
objective: "Xác minh rủi ro ghi trùng và dữ liệu khi retry"
workstream: investigation
owner: db-oncall
acknowledged_at: "2026-04-16T09:18:00+07:00"
state: IN_PROGRESS
scope:
  service: Payments API
  region: APAC
  window: "2026-04-16T09:09:00+07:00/2026-04-16T09:16:00+07:00"
expected_output:
  - "Kết quả đối soát theo mẫu và nguồn chứng cứ"
  - "Giới hạn kết luận và đề xuất an toàn với retry/replay"
guardrails:
  - "Chỉ dùng truy vấn và quyền đã được cấp"
  - "Không sửa dữ liệu hoặc replay nếu chưa có phê duyệt"
report_by: "2026-04-16T09:25:00+07:00"
escalate_on:
  - "Dấu hiệu ghi trùng hoặc mất dữ liệu"
  - "Không thể truy cập dữ liệu cần thiết"
dependencies:
  - "Quyền đọc callback từ queue-oncall"
incident_timeline_url: "<đường dẫn nội bộ>"
```

Đây chỉ là **mẫu minh họa của bản ghi vận hành**, không phải định dạng metadata bài học và không yêu cầu mọi công cụ dùng chính xác các khóa trên. Khi hệ thống tự động tạo task, cần kiểm soát trạng thái ACK, kết nối đến incident chuẩn và tránh tạo nhiệm vụ trùng do retry; đặc biệt không tự chuyển sang DONE chỉ vì bot nhận được một tin nhắn có từ “xong”.

### 13.1. Kiểm tra tự động hữu ích

- Task có ID, incident ID, owner và đường dẫn đến nguồn sự thật chuẩn.
- Owner đã ACK trước khi chuyển trạng thái thực hiện, hoặc có nhãn tạm rõ.
- `report_by` có timestamp kèm múi giờ và cơ chế nhắc/chuyển cấp theo chính sách.
- Task hoàn tất có bằng chứng/đầu ra, người xác minh hoặc lý do hủy.
- Thao tác có rủi ro nêu rõ yêu cầu phê duyệt và điểm dừng.
- Task phụ thuộc có chủ sở hữu gỡ blocker; không đợi vô hạn.
- Task đổi owner có ACK bàn giao và lịch sử người phụ trách.
- Trạng thái task/incident không mâu thuẫn: đóng task kỹ thuật không tự đóng incident.

Tự động hóa giúp tránh quên và bớt thủ công, **không thay thế phán đoán an toàn**, quy trình quyền hạn và con người xác nhận trách nhiệm.

## 14. Các lỗi thường gặp và cách sửa

| Phản mẫu | Hệ quả | Cách sửa |
| --- | --- | --- |
| “@team ai rảnh kiểm tra giúp” | Không có người chịu trách nhiệm thực tế | Chỉ định một owner, yêu cầu ACK hoặc gọi backup. |
| “Xem database đi” | Không rõ câu hỏi, phạm vi, kết quả | Nêu metric/giao dịch/giả thuyết cần kiểm chứng và đầu ra. |
| “Báo khi nào xong” | IC không biết tiến độ, bỏ lỡ quyết định | Đặt `report_by` và điều kiện báo khẩn. |
| “Đã tag” = “đã nhận việc” | Có khoảng trống owner | Đặt `PENDING_ACK` tới khi có chấp nhận rõ ràng. |
| Hai người đều được giao sửa cùng cấu hình | Hành động xung đột hoặc làm nhiễu kiểm chứng | Một đầu mối phối hợp, thứ tự tác vụ, quyền thay đổi và guardrail. |
| “Deploy/rollback đã chạy nên task và incident DONE” | Bỏ qua kiểm chứng ảnh hưởng thực tế | Tách task thực thi với task xác minh và trạng thái incident. |
| Khi không hoàn thành thì im lặng | Blocker không được giải quyết, tải IC tăng | Báo đúng `report_by` với việc đã làm, rào cản và quyết định cần. |
| Tự đổi người nhận trong ticket | Người mới chưa ACK, việc có thể bị bỏ | Gửi handoff rõ và cập nhật owner sau khi xác nhận. |
| Đặt một ETA khôi phục từ hạn công việc | Gây kỳ vọng sai, thúc đẩy hành động vội | Dùng mốc báo lại; chỉ đưa ETA dựa trên bằng chứng. |
| Kết luận “chắc do deploy” khi chưa kiểm chứng | Điều tra thiên lệch, quyết định sai | Ghi giả thuyết, bằng chứng ủng hộ/phản bác và phép thử. |
| Nhiệm vụ được gọi hoàn tất nhưng không lưu kết quả | Timeline không thể tái dựng | Ghi nguồn, thời điểm, phạm vi, kết luận và người xác nhận. |
| Chỉ đo tốc độ ACK để đánh giá cá nhân | Khuyến khích xác nhận cho có | Xem tải, quyền truy cập, hiệu quả đầu ra và điều kiện hệ thống. |

Các phản mẫu là điểm quan sát để cải tiến tổ chức: lịch trực, runbook, quyền truy cập, mẫu assignment, công cụ theo dõi và điều phối. Trong **postmortem không đổ lỗi**, cần hỏi vì sao một người không thể nhận task hoặc vì sao lời giao việc khó hiểu, thay vì quy trách nhiệm chỉ từ timestamp.

## 15. Checklist dùng ngay trong ca trực

**Trước khi giao:**

- [ ] Có incident ID, mục tiêu ưu tiên và kênh điều phối chính.
- [ ] Việc có ý nghĩa đối với giảm ảnh hưởng, điều tra rủi ro hoặc truyền thông.
- [ ] Một owner chính được gọi đích danh, có quyền/năng lực phù hợp; chưa ACK thì vẫn ghi chờ nhận.
- [ ] Có phạm vi, đầu ra cần trả lại và điều kiện kiểm chứng.
- [ ] Có điểm báo cáo lại, khác với hạn hoàn thành hay ETA khôi phục.
- [ ] Giới hạn an toàn, quyền phê duyệt, phụ thuộc và điều kiện báo ngay đã rõ.
- [ ] Không trùng hoặc xung đột với task đang làm khác.

**Trong khi thực hiện:**

- [ ] Owner đã ACK, trạng thái/đường dẫn được cập nhật.
- [ ] Có báo cáo đúng giờ dù chưa xong; thay đổi lớn/rủi ro được báo ngay.
- [ ] Mọi blocker được nêu rõ cùng người/quyền cần xử lý.
- [ ] Quyết định production quan trọng có người có thẩm quyền, owner và bằng chứng.
- [ ] IC/Ops cân bằng lại nhiệm vụ khi severity/phạm vi hoặc nguồn lực thay đổi.

**Khi kết thúc, hủy hoặc bàn giao:**

- [ ] Kết quả được đánh giá so với mục tiêu và điều kiện hoàn thành của task.
- [ ] Timeline lưu thời điểm, phạm vi, chứng cứ và kết luận.
- [ ] Phân biệt task kỹ thuật DONE với incident RECOVERED/RESOLVED.
- [ ] Task bị hủy có lý do và người nhận thông báo, thao tác đang chạy được xử lý an toàn.
- [ ] Chủ nhiệm vụ mới ACK trước khi chủ cũ rời; mốc báo tiếp theo vẫn còn hiệu lực.
- [ ] Việc hậu kiểm dài hạn được chuyển thành action item sau sự cố có owner rõ.

## 16. Bài tập thực hành và tự đánh giá

### Bài tập A — Sửa một lời giao việc thiếu trách nhiệm

IC nhắn: “@backend kiểm tra lỗi đăng nhập giúp, có gì báo.” Thời điểm hiện tại là 14:05 ICT, Auth API ở EU có tỷ lệ 5xx tăng, synthetic login tại Frankfurt thất bại. Chưa rõ nguyên nhân và ảnh hưởng theo loại thiết bị.

**Yêu cầu:** Viết lại lời giao việc với một owner, phạm vi, câu hỏi cần trả lời, đầu ra có nguồn, điểm báo lại và điều kiện báo khẩn. Không giả định người nhận đã ACK.

*Gợi ý đáp án:* Giao `INV-01` cho `@auth-oncall` xác minh lỗi theo region/client/version, so sánh baseline, báo error rate kèm cửa sổ và synthetic end-to-end; yêu cầu ACK, báo lại tại mốc do IC thống nhất (ví dụ 14:13 ICT); báo ngay nếu phát hiện tác động rộng, rủi ro tài khoản hoặc dữ liệu nhạy cảm. Không gọi “do deploy mới” khi chưa có chứng cứ.

### Bài tập B — Báo lại khi chưa hoàn thành

Bạn nhận task đối soát một nhóm request có nguy cơ retry trùng, cam kết báo lúc 09:25. Đến 09:24 mới kiểm tra được 20 mẫu do không có quyền đọc queue. Chưa thấy bằng chứng ghi trùng ở 20 mẫu này.

**Yêu cầu:** Viết bản báo lại lúc 09:25 mà không che giấu blocker hoặc khẳng định quá phạm vi.

*Gợi ý đáp án:* Ghi đã kiểm tra 20 mẫu, **chưa thấy ghi trùng trong mẫu đã kiểm tra**, không suy rộng toàn bộ giao dịch; nêu cần quyền queue, ai có thể cấp và phần nào có thể tiếp tục; đặt mốc báo lại mới, yêu cầu IC/owner có quyền hỗ trợ; không replay khi chưa được phép.

### Bài tập C — Phân biệt task DONE và incident resolved

Ops thông báo “rollback hoàn tất, 5xx giảm từ 15% xuống 4%”. Synthetic checkout vẫn thất bại ở một vùng, backlog chưa kiểm tra. IC có nên đóng cả nhiệm vụ xác minh và incident không?

*Gợi ý đáp án:* Chưa. Có thể xác nhận task thao tác rollback đã hoàn tất nếu version/phạm vi được kiểm chứng; nhưng giao hoặc giữ task xác minh chức năng, transaction/backlog và quan sát ổn định theo runbook. SITREP ghi “đang cải thiện”; Comms không tuyên bố khôi phục hoàn toàn.

### Bài tập D — Bàn giao khi việc đang bị chặn

Owner `INV-03` hết ca lúc 10:00 ICT; đã đối soát 120 giao dịch nhưng còn thiếu callback logs. Người kế nhiệm chưa phản hồi. Hãy viết:

1. Một `[HANDOFF PROPOSED]` có tình trạng, nguồn dữ kiện, blocker, guardrail và `report_by`.
2. Một câu hỏi yêu cầu người mới ACK.
3. Một `[OWNER UPDATE]` chỉ phát hành **sau khi** nhận ACK.

*Gợi ý đáp án:* Không đổi owner hiện hành thành “đã bàn giao” khi người mới còn im lặng. IC gọi người dự phòng theo quy trình, bảo đảm có người giữ đầu mối tạm cho đến lúc tiếp nhận.

### Bài tập E — Diễn tập ba luồng trong 10–15 phút

Chia nhóm thành IC, Investigation owner, Mitigation owner, Comms owner và người ghi timeline (có thể kiêm ở quy mô nhỏ). Phát một kịch bản Auth API suy giảm, rồi thay đổi bằng chứng hai lần:

1. **Ban đầu:** synthetic login lỗi ở EU; chưa rõ nguyên nhân.
2. **Lần thứ hai:** lỗi tăng mạnh tại một route, đề xuất chuyển traffic nhưng thiếu approval.
3. **Lần thứ ba:** sau can thiệp, 5xx giảm nhưng báo cáo khách hàng vẫn nêu đăng nhập thất bại.

Nhóm thực hành:

- Giao tối thiểu ba task với owner, ACK, đầu ra và `report_by`.
- Cho một task bị `BLOCKED` và giải quyết qua escalation.
- Gửi một báo cáo sớm làm thay đổi quyết định giảm thiểu.
- Đóng một task đúng điều kiện, giữ mở task xác minh còn thiếu.
- Ghi một bàn giao owner có ACK và lưu kết quả vào timeline.

Quan sát viên không đánh giá ai nói nhiều hơn. Họ kiểm tra một người đến muộn có biết **task nào đang mở, ai nhận thật, đầu ra nào sắp có, blocker nào cần xử lý, quyết định nào còn chờ và lần cập nhật tiếp khi nào** chỉ từ kênh điều phối và bản ghi sự cố.

### Câu hỏi ôn tập

1. Vì sao “đã tag tên” hoặc “đã ACK pager” chưa đủ để coi một nhiệm vụ đã được nhận?
2. Một task có nhiều người cùng làm thì ai phải tổng hợp kết quả cho IC?
3. Điểm báo lại khác hạn hoàn thành và ETA khôi phục ở chỗ nào?
4. Chủ việc cần báo những gì nếu đến giờ vẫn bị chặn và chưa có kết quả?
5. Lệnh rollback thành công có chứng minh người dùng đã khôi phục không?
6. Khi task A và task B cùng định thay đổi một thành phần, ai cần quyết định thứ tự và giới hạn?
7. Điều gì bảo đảm bàn giao task không làm đứt quãng trách nhiệm?
8. Để postmortem tái dựng quyết định, báo cáo task phải lưu những dữ kiện gì?

**Kết quả mong đợi:** Người học có thể chuyển các yêu cầu ứng phó thành **nhiệm vụ được nhận trách nhiệm thật sự**, với mục tiêu, phạm vi, bằng chứng cần trả lại, mốc báo cáo và giới hạn an toàn; nhờ đó Incident Command điều phối được các hoạt động song song, xử lý blocker kịp thời và xác minh tác động thực tế trước khi kết luận đã khôi phục.
