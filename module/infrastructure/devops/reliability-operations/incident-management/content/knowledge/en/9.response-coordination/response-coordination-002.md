# Kích hoạt kênh điều phối và xác nhận các vai trò đang đảm nhiệm

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Thiết lập **một kênh điều phối chính thức** ngay sau khi sự cố được tuyên bố, liên kết kênh với định danh sự cố và bản ghi vận hành.
2. Phân biệt kênh điều phối trực tiếp, bản ghi sự cố, kênh thông báo và các cuộc trao đổi kỹ thuật phụ trợ; tránh phân mảnh thông tin.
3. Xác định vai trò cần có trong Incident Command, biết cách **giao vai trò, nhận xác nhận thực sự và ghi nhận trách nhiệm**.
4. Vận hành kênh với quy tắc cập nhật, ra quyết định, giao hành động, kiểm soát thông tin và xử lý trục trặc liên lạc.
5. Bàn giao vai trò, huy động dự phòng, phân bổ lại nhân lực và duy trì điều phối khi nhiều nhóm hoặc nhiều sự cố cùng diễn ra.

Bài học thuộc chương **Điều phối ứng phó** của năng lực **DEVOPS_INCIDENT_MANAGEMENT**. Trong quy trình quản lý sự cố dịch vụ, việc tổ chức một nơi điều phối rõ ràng là cầu nối giữa phát hiện/phân cấp ảnh hưởng và các hoạt động tiếp theo: điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, viết postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

> **Nguyên tắc trung tâm:** Có kênh không có nghĩa là đã có điều phối; có tên người trong danh sách cũng không có nghĩa người đó đã nhận vai trò. Một kênh chỉ phát huy hiệu quả khi người tham gia biết **mã sự cố, ai quyết định, ai thực hiện, thông tin nào đã xác minh và khi nào cập nhật tiếp**.

## 1. Kênh điều phối giải quyết vấn đề gì?

Trong một sự cố ảnh hưởng dịch vụ, thông tin thường xuất hiện ở nhiều nơi: cảnh báo của monitoring, ticket hỗ trợ, dashboard SLO, các nhóm chat on-call, cuộc gọi với nhà cung cấp, bản ghi triển khai và báo cáo của khách hàng. Nếu không có một điểm tập hợp, các nhóm có thể:

- Điều tra cùng một giả thuyết mà không biết nhau.
- Triển khai các thao tác trái chiều, ví dụ một nhóm rollback trong khi nhóm khác tiếp tục rollout.
- Lẫn lộn giữa cảnh báo mới, tác động thực tế và kết luận chưa được chứng minh.
- Gửi nhiều thông báo với severity hoặc thời điểm khôi phục khác nhau.
- Không biết ai có quyền chấp thuận một hành động rủi ro.
- Mất dấu thời điểm quyết định và căn cứ để phục vụ postmortem.

**Kênh điều phối sự cố (incident coordination channel)** là nơi các vai trò ứng phó giao tiếp và đưa ra quyết định vận hành trong thời gian thực. Kênh có thể là phòng chat chuyên biệt, một cầu hội nghị thoại kèm chat hoặc một không gian trong công cụ quản lý sự cố.

Một kênh chính thức cần được:

- **Định danh:** trỏ đến đúng incident ID, không chỉ mang tên dịch vụ hoặc tên người.
- **Truy cập được:** những người có trách nhiệm biết đường vào và quyền tham gia.
- **Điều hành:** có Incident Commander (IC) được xác nhận hoặc IC tạm thời.
- **Có ngữ cảnh:** thành viên đến muộn có thể xem trạng thái, ảnh hưởng, quyết định và tác vụ hiện tại.
- **Truy vết:** các quyết định, mốc thời gian và liên kết cần thiết được lưu trong incident record/timeline.

### 1.1. Phân biệt các không gian thông tin

| Không gian | Mục đích chính | Quy tắc sử dụng |
| --- | --- | --- |
| **Bản ghi sự cố chuẩn (incident record/registry)** | Lưu ID bất biến, trạng thái, severity, người phụ trách, đường dẫn và lịch sử | Là nơi tra cứu bền vững; mọi kênh khác liên kết về đây. |
| **Kênh điều phối chính (command channel/war room)** | Điều phối quyết định, phân công, chốt kết quả, giải quyết phụ thuộc | Một kênh chính được công bố cho incident; lời chỉ huy và trạng thái cần rõ. |
| **Cuộc gọi/bridge** | Đồng bộ nhanh khi cần tương tác liên tục hoặc giao tiếp bằng lời | Đăng tóm tắt quyết định vào kênh và timeline; cuộc gọi không thay thế bản ghi. |
| **Nhóm kỹ thuật phụ** | Debug chuyên sâu, log, trace, triển khai phương án trong phạm vi giao việc | Báo lại phát hiện, rủi ro và kết quả vào kênh chính. |
| **Kênh cập nhật nội bộ** | Thông tin đến hỗ trợ khách hàng, quản lý, nhóm liên quan | Nhận bản tóm tắt do Communications Lead/IC thống nhất. |
| **Status page / thông báo bên ngoài** | Cho khách hàng và đối tác biết mức ảnh hưởng, tiến triển | Thông tin được kiểm tra và công bố theo quy trình phê duyệt; không sao chép nguyên nội dung kỹ thuật nhạy cảm. |

**Một điểm chỉ huy không đồng nghĩa chỉ có một cuộc trò chuyện.** Nhóm kỹ thuật vẫn có thể thảo luận sâu tại nơi phù hợp, nhưng thông tin ảnh hưởng đến quyết định chung phải quay lại kênh chính. Phần lịch sử bền vững thuộc về incident record và timeline, không nên phụ thuộc hoàn toàn vào bộ nhớ chat.

## 2. Khi nào và ai kích hoạt kênh?

Thông thường, **ngay khi incident được tuyên bố** hoặc khi chính sách cho phép kích hoạt cầu điều phối khẩn cấp trong lúc hoàn tất bước tuyên bố, người trực phải mở hoặc chọn kênh chính thức.

Quyền kích hoạt cần được nêu trước trong runbook: người trực on-call, người tuyên bố sự cố, công cụ tự động hóa hoặc IC được chỉ định. Không chờ đủ tất cả thành viên mới tạo kênh.

Với sự cố mức độ thấp, chính sách có thể cho phép một luồng ticket nhẹ. Khi ảnh hưởng vượt ngưỡng, nhiều nhóm cần phối hợp hoặc quyết định phải được thống nhất nhanh, kênh điều phối chuyên biệt giúp giảm nguy cơ bỏ sót. Không dùng bài học này để áp đặt thời hạn phản hồi, tiêu chí severity hoặc số lượng người bắt buộc cho mọi tổ chức; các yêu cầu đó do chính sách ứng phó quy định.

### 2.1. Điều kiện cần trước khi mời người

Tối thiểu cần biết:

- **ID sự cố chuẩn** từ hệ thống quản lý sự cố, hoặc alias tạm có ghi nhận nếu registry đang lỗi.
- **Triệu chứng và ảnh hưởng đã biết**, với sự phân biệt giữa dữ kiện, ước lượng và giả thuyết.
- **Severity tạm thời** và trạng thái điều tra/giảm thiểu.
- **Người điều phối ban đầu**; nếu IC chính thức chưa nhận, người có trách nhiệm trực ghi rõ mình là IC tạm.
- **Danh sách nhóm/role cần huy động** theo dịch vụ bị ảnh hưởng, mức độ và runbook.
- **Quy định truy cập** nếu có dữ liệu cá nhân, thông tin an ninh hoặc nội dung pháp lý nhạy cảm.

Định danh chuẩn có thể theo một quy ước minh họa như `INC-20260416-0042`. Nếu công cụ có chức năng tạo tự động, hệ thống phải chống tạo trùng, đồng bộ liên kết và kiểm tra sự cố đang mở.

## 3. Kích hoạt kênh theo một trình tự có thể lặp lại

```mermaid
flowchart TD
    A["Sự cố được tuyên bố hoặc kích hoạt ứng phó khẩn"] --> B["Tra cứu incident record và kênh hiện có"]
    B --> C{"Đã có kênh điều phối chuẩn?"}
    C -- "Có" --> D["Tham gia kênh hiện có; xác nhận chủ trì"]
    C -- "Chưa" --> E["Tạo kênh chính và gắn incident ID"]
    E --> F["Công bố entry point, ghim thông tin khởi đầu"]
    D --> F
    F --> G["Gọi người trực và chỉ định vai trò tạm"]
    G --> H{"Vai trò then chốt đã ACK?"}
    H -- "Chưa" --> I["Nhắc/leo thang đến người dự phòng; IC tạm giữ điều phối"]
    I --> H
    H -- "Rồi" --> J["Ghi bảng vai trò, quyết định ưu tiên, mốc cập nhật"]
    J --> K["Điều tra, giảm thiểu, truyền thông; ghi timeline"]
    K --> L["Bàn giao vai trò hoặc thay đổi phạm vi khi cần"]
    L --> J
```

Thực hiện theo các bước sau:

**Bước 1 — Kiểm tra có kênh/bản ghi đang hoạt động hay chưa.** Tra cứu incident ID và những kênh liên quan được công bố. Nếu một nhóm khác đã kích hoạt kênh đúng sự cố, gia nhập và thông báo trong đó; không tạo thêm “war room” cạnh tranh.

**Bước 2 — Tạo kênh với tên có thể tìm kiếm.** Ví dụ: `#inc-20260416-0042-payments`. Thành phần quan trọng là ID chuẩn; phần mô tả chức năng chỉ để nhận biết nhanh, có thể cập nhật khi phát hiện thêm ảnh hưởng. Không đưa tên khách hàng, mật khẩu, email, thông tin cá nhân hoặc nguyên nhân chưa chứng minh vào tên.

**Bước 3 — Gắn liên kết và thông tin mở đầu.** Trong incident record, lưu URL kênh/bridge, IC tạm, severity và thời gian khởi tạo. Tại kênh, ghim ID, trạng thái, phạm vi ảnh hưởng, link incident record, timeline, dashboard cần thiết và hướng dẫn cách tham gia. Link phải có quyền truy cập phù hợp với người trực được gọi.

**Bước 4 — Mời đúng người theo vai trò.** Gọi on-call service chịu ảnh hưởng, IC/backup, Communications Lead, người ghi timeline và chuyên gia hệ thống liên quan. Ưu tiên đúng người có trách nhiệm thay vì tag toàn công ty; với nghi vấn an ninh, chỉ mời người trong phạm vi được phép.

**Bước 5 — Giao vai trò và đợi xác nhận.** Người được tag phải trả lời rõ ràng mình **nhận** hoặc **không thể nhận** vai trò. Trong thời gian chưa được xác nhận, người trực/IC tạm phải chỉ rõ ai đang đảm nhiệm thực tế.

**Bước 6 — Công bố bản trạng thái đầu tiên và nhịp phối hợp.** IC tóm tắt “biết gì/chưa biết gì”, mục tiêu đầu tiên, chủ sở hữu hành động và lần cập nhật tiếp theo. Đặt quy ước thông báo thay đổi nghiêm trọng ngay, không phải chờ tới lần cập nhật định kỳ.

**Bước 7 — Duy trì hồ sơ quyết định.** Các phát hiện và quyết định quan trọng phải có thời điểm, người phụ trách, căn cứ và kết quả. Sau khi bridge kết thúc hoặc kênh tạm thay đổi, timeline vẫn đầy đủ.

### 3.1. Mẫu thông tin ghim khi kích hoạt

```text
[INCIDENT CONTROL] INC-20260416-0042
Tiêu đề: Tăng lỗi thanh toán tại khu vực APAC
Severity: SEV-2 (tạm) | Trạng thái: INVESTIGATING
Được tuyên bố: 2026-04-16 09:12 ICT (UTC+07:00)
Ảnh hưởng đã xác nhận: Một phần yêu cầu checkout thất bại.
Chưa rõ: Nguyên nhân, phạm vi khách hàng chính xác.
IC hiện tại: payments-oncall (tạm, đang chờ ACK bàn giao)
Operations: đang gọi payments-primary
Communications: đang gọi comms-oncall
Scribe: đang gọi sre-secondary
Incident record / timeline: <đường dẫn nội bộ>
Dashboard: <đường dẫn được cấp quyền>
Bridge: <đường dẫn nếu sử dụng>
Lần cập nhật điều phối kế tiếp: 09:27 ICT
Quy tắc: Quyết định và thay đổi ảnh hưởng phải báo ở kênh chính.
```

Nếu chưa biết một trường, ghi **“chưa xác minh”, “đang gọi”** hoặc **“chưa có”** cùng người chịu trách nhiệm cập nhật. Tránh điền tên người khi họ chưa chấp nhận vai trò.

## 4. Các vai trò cốt lõi trong Incident Command

Tên vai trò và phạm vi có thể thay đổi theo quy mô tổ chức. Điều quan trọng là tách **quyền quyết định**, **thực hiện kỹ thuật**, **truyền thông** và **ghi chép** đủ rõ để không ai phải suy đoán.

| Vai trò | Trách nhiệm chính trong kênh | Dấu hiệu đã đảm nhiệm tốt |
| --- | --- | --- |
| **Incident Commander (IC)** | Thiết lập ưu tiên, phân công, quyết định hướng xử lý chung, xử lý xung đột, chốt cập nhật tình trạng; triệu tập người hỗ trợ khi cần | Nêu được mục tiêu hiện tại, ai đang làm gì, quyết định kế tiếp vào lúc nào. |
| **Operations Lead (Ops)** | Điều phối điều tra và thực thi các hành động kỹ thuật, gom kết quả từ nhiều kỹ sư, nêu rủi ro khi thay đổi | Hành động có chủ sở hữu, giả thuyết được kiểm chứng, kết quả quay lại kênh chính. |
| **Communications Lead (Comms)** | Chuẩn bị thông báo nội bộ, phối hợp CS/đối tác/status page và quy trình duyệt nội dung | Các bên nhận thông tin nhất quán, nêu tác động và mốc cập nhật, không công bố suy đoán. |
| **Scribe / Timeline Keeper** | Ghi diễn biến, quyết định, thời điểm và người thực hiện; chỉ ra dữ liệu còn thiếu | Timeline tái dựng được và liên kết đến bằng chứng mà không làm gián đoạn IC. |
| **Subject Matter Expert (SME)** | Cung cấp chẩn đoán/chuyên môn theo lĩnh vực; thực hiện việc được Ops/IC giao | Trả về quan sát, độ tin cậy, phương án, rủi ro và kết quả có thời gian. |
| **Security/Privacy Lead** *(khi cần)* | Điều phối hành động theo quy trình bảo mật, phân loại thông tin và xử lý bằng chứng nhạy cảm | Quyền truy cập và chia sẻ phù hợp; các quyết định an ninh tuân thủ playbook. |

Không phải mọi sự cố đều cần sáu người riêng biệt. Với sự cố nhỏ, IC có thể tạm kiêm Ops và Scribe hoặc điều phối Comms theo chính sách. Khi sự cố kéo dài, ảnh hưởng mở rộng hoặc tải thông tin quá cao, cần tách nhiệm vụ.

**Cảnh báo về kiêm nhiệm:** IC trực tiếp gõ lệnh sửa lỗi đồng thời ra quyết định liên tục dễ mất khả năng quan sát toàn cảnh. Nếu phải kiêm, hãy ghi rõ thời điểm kiêm và điều kiện tách vai; ưu tiên bàn giao kỹ thuật cho Ops khi có người phù hợp.

### 4.1. Ma trận trách nhiệm minh họa

| Công việc | Người chịu trách nhiệm chính | Người phối hợp / cần được biết |
| --- | --- | --- |
| Chốt mục tiêu ứng phó và thứ tự ưu tiên | IC | Ops, Comms |
| Điều tra/đề xuất rollback hoặc failover | Ops | SME, IC |
| Phê duyệt hành động rủi ro cao | Vai trò có thẩm quyền theo runbook, phối hợp IC | Ops, Security nếu liên quan |
| Tóm tắt trạng thái nội bộ | Comms, thống nhất cùng IC | Scribe, CS/on-call liên quan |
| Ghi quyết định và timeline | Scribe | IC và người ra quyết định |
| Xác minh chức năng phục hồi | Ops và đầu mối sở hữu dịch vụ | IC, nhóm quan sát SLO |
| Công bố hết sự cố | Vai trò được chính sách giao quyền, phối hợp IC/Comms | Ops, CS, người theo dõi |

Bảng này không tự trao quyền cho IC vượt quy trình triển khai, bảo mật, vận hành dữ liệu hoặc phê duyệt thay đổi. **Vai trò điều phối không thay thế quyền hạn kỹ thuật/chính sách có sẵn.** Nếu người có thẩm quyền chưa có mặt, ghi hạn chế đó và tìm người dự phòng đúng quy định.

## 5. Xác nhận vai trò bằng cơ chế giao–nhận–công bố–ghi nhận

Một sai sót phổ biến là nghĩ rằng “đã tag tên” hoặc “đã nhìn thấy tin nhắn” đồng nghĩa người đó đang chịu trách nhiệm. Để không có khoảng trống chỉ huy, nên áp dụng **role acknowledgment handshake** gồm bốn thao tác:

1. **ASSIGN — Giao:** IC hoặc người trực nêu rõ vai trò, phạm vi, incident ID, người được gọi và yêu cầu xác nhận.
2. **ACK / DECLINE — Trả lời:** Người nhận trả lời rõ **đồng ý nhận**, **không thể nhận**, hoặc nêu điều kiện giới hạn. Sự im lặng không phải ACK.
3. **ANNOUNCE — Công bố:** IC cập nhật danh sách vai trò hiện hành, giải quyết các trường hợp trùng vai hoặc không ai nhận.
4. **RECORD — Ghi nhận:** Scribe hoặc công cụ lưu thời điểm bắt đầu, kết thúc, người nhận và đường dẫn thông điệp xác nhận.

```text
[ASSIGN] INC-20260416-0042
@ops-primary — đề nghị nhận Operations Lead.
Phạm vi: gom kết quả debug Payments API, đề xuất phương án giảm thiểu.
Vui lòng trả lời [ACK OPS] hoặc [DECLINE OPS] ngay khi nhận.

[ACK OPS] INC-20260416-0042 — Tôi nhận Operations Lead lúc 09:15 ICT.
Tôi sẽ tổng hợp kết quả từ nhóm Payments và báo IC trước 09:22.

[ROLE UPDATE] INC-20260416-0042 — 09:15 ICT
IC: @payments-oncall (tạm, đã nhận)
Ops: @ops-primary (đã ACK)
Comms: @comms-oncall (chờ ACK)
Scribe: @sre-secondary (đã ACK)
Người điều phối đầu mối: @payments-oncall
```

Định dạng trên là mẫu minh họa, có thể thay bằng tính năng role assignment của công cụ. Dù dùng bot hay thao tác thủ công, cần lưu **kết quả xác nhận thực** và người đang có trách nhiệm ở thời điểm đó.

### 5.1. Điều gì được tính là ACK?

| Phản hồi | Có thể coi là xác nhận nhận vai? | Việc tiếp theo |
| --- | --- | --- |
| “Tôi nhận IC cho INC-… từ 09:18 ICT.” | **Có** | Công bố chuyển vai, cập nhật registry/timeline. |
| “Đã nhận thông báo nhưng đang xử lý incident khác.” | **Không** | Tìm người dự phòng hoặc hỏi khả năng đảm nhiệm rõ ràng. |
| Emoji/seen hoặc tham gia bridge nhưng im lặng | **Không đủ** | Yêu cầu xác nhận bằng lời hoặc qua thao tác nhận vai có lưu thời gian. |
| “Tôi hỗ trợ debug 10 phút; không thể làm Ops Lead.” | **Không** đối với Ops | Giao nhiệm vụ SME cụ thể và tìm Ops khác. |
| “Nhận Comms sau 09:30; hiện không khả dụng.” | **Chưa** | Giữ người phụ trách tạm; lên lịch bàn giao đúng lúc. |
| Bot báo “đã gửi page” | **Không** | Đợi người trực phản hồi hoặc áp dụng escalation. |

Trong môi trường tự động hóa, “ACK” có thể là thao tác trong pager/incident tool; nên lưu cả **thời gian phản hồi** lẫn **vai trò nào được nhận**. Xác nhận paging chỉ cho biết đã thấy cảnh báo nếu công cụ không hỗ trợ nhận vai trò riêng; không tự suy ra thành chấp nhận chức trách IC.

### 5.2. Nếu người được gọi không phản hồi

- Nhắc lại theo kênh trực đã quy định, tránh gửi quá nhiều tin nhắn vào các công cụ khác nhau mà không có đầu mối.
- Dùng chuỗi escalation đến backup hoặc quản lý ca trực theo **thời hạn của runbook**; không tự áp một thời gian cố định.
- Trong lúc chờ, công khai **ai đang làm IC tạm**, ai đang điều phối kỹ thuật, hoạt động nào đã có chủ sở hữu.
- Nếu một người phải kiêm nhiều vai trò, nêu rõ phạm vi và giới hạn. Yêu cầu thêm hỗ trợ nếu tình hình phức tạp.
- Ghi lại mốc page, phản hồi, chuyển cấp và việc ai đã nhận. Điều này giúp cải thiện lịch trực và diễn tập về sau, không nhằm đổ lỗi cá nhân.

### 5.3. Không tạo “hai IC” cho một quyết định

Trong tình huống hai người cùng xuất hiện và tự nhận điều phối, IC đang được ghi nhận phải chốt chuyển giao công khai. Nếu hai tổ chức có quyền hạn khác nhau, xác định một **incident commander điều phối** và mô tả rõ các đầu mối đồng hành cho từng hệ thống; tránh hai luồng chỉ đạo mâu thuẫn. Với sự cố an ninh hoặc khủng hoảng có mô hình chỉ huy riêng, ưu tiên cơ cấu theo chính sách đã ban hành và liên kết rõ người có quyền phê duyệt.

## 6. Quy tắc giao tiếp giúp kênh không trở thành tiếng ồn

Trong áp lực sự cố, người tham gia có xu hướng gửi ảnh chụp dashboard, log dài, phỏng đoán và tin nhắn “đang xem” cùng lúc. Cần một cấu trúc đủ nhẹ để mọi người hiểu bức tranh chung.

### 6.1. Quy ước nhãn tin nhắn

| Nhãn | Dùng khi nào? | Thông tin cần có |
| --- | --- | --- |
| `[STATUS]` | Cập nhật trạng thái chung, theo nhịp hoặc khi có thay đổi lớn | Thời điểm, ảnh hưởng, việc đã làm, rủi ro, mốc cập nhật tiếp. |
| `[FINDING]` | Có dữ kiện mới đã xác minh | Nguồn chứng cứ, thời điểm, vùng/dịch vụ liên quan, độ tin cậy. |
| `[HYPOTHESIS]` | Đề xuất giả thuyết cần kiểm tra | Giả thuyết, bằng chứng ủng hộ/phản bác, cách xác minh, người thực hiện. |
| `[ACTION]` | Giao việc cụ thể | Người nhận, việc cần làm, hạn hoặc thời điểm báo lại. |
| `[DECISION]` | Chốt một quyết định có ảnh hưởng | Người quyết định, lý do, giới hạn, phương án và thời điểm. |
| `[RISK]` | Phát hiện rủi ro khi giảm thiểu hoặc khôi phục | Tác động nếu tiếp tục, điều kiện dừng/rollback. |
| `[ROLE UPDATE]` | Vai trò đổi người hoặc phạm vi | Ai nhận, ai rời, lúc nào, đã ACK hay chưa. |
| `[HANDOFF]` | Bàn giao trách nhiệm | Trạng thái hiện tại, hành động đang chạy, điểm cần chú ý. |

Có thể dùng thread để thảo luận kỹ thuật, nhưng **kết luận có tác động đến incident phải được đăng lại ở kênh chính**, có liên kết tới bằng chứng. Cấm đặt khóa truy cập, token, thông tin xác thực, dữ liệu cá nhân hoặc dữ liệu điều tra bảo mật vào kênh đông người chỉ để tiết kiệm một bước.

### 6.2. Một cập nhật tốt trông như thế nào?

```text
[STATUS] INC-20260416-0042 | 09:27 ICT
Severity: SEV-2 | State: MITIGATING
Ảnh hưởng: Checkout APAC còn lỗi khoảng 6% yêu cầu (theo dashboard 09:25–09:27).
Đã xác minh: 5xx giảm từ mức đỉnh sau khi ngừng rollout.
Đang làm: Ops theo dõi rollback và hàng đợi, owner @ops-primary.
Chưa rõ: Backlog có chứa giao dịch cần replay hay không.
Rủi ro: Không tự replay trước khi xác minh idempotency.
Quyết định cần IC: Có mở rộng rollback sang region còn lại không?
Cập nhật tiếp theo: trước 09:42 ICT.
```

Ở tin nhắn trên, số liệu và thời gian được ghi cụ thể; ý kiến chuyên môn được tách khỏi phần đã quan sát. **Một cập nhật trạng thái không phải báo cáo toàn bộ log**; nó phải giúp IC hiểu tác động, tiến độ và quyết định sắp cần đưa ra.

### 6.3. Giao việc có điểm kết thúc

Tin nhắn “@A kiểm tra database” thường thiếu điều kiện hoàn thành. Nên viết:

```text
[ACTION] INC-20260416-0042
Owner: @db-oncall
Nhiệm vụ: Kiểm tra lỗi connection pool và khả năng gây timeout checkout.
Đầu ra: báo số liệu, xác nhận/loại trừ giả thuyết, rủi ro và đề xuất.
Báo lại: trước 09:25 ICT hoặc ngay nếu phát hiện ảnh hưởng lan rộng.
```

Người được giao nên phản hồi nhận nhiệm vụ; Scribe hoặc Ops theo dõi trạng thái đang làm/đã xong/bị chặn. Những thao tác có thể ảnh hưởng dữ liệu hoặc dịch vụ phải đi qua quyền chấp thuận trong runbook.

### 6.4. Nhịp cập nhật và thông báo khẩn

IC đặt nhịp cập nhật dựa trên mức độ ảnh hưởng và chính sách. Nhịp có thể dày với sự cố nghiêm trọng, thưa hơn khi đã giảm thiểu ổn định. Dù hẹn cập nhật vào một giờ cố định, **các sự kiện lớn phải được thông báo ngay**: ảnh hưởng mở rộng, mất dữ liệu nghi ngờ, rollback thất bại, thay đổi severity, phát hiện rủi ro an ninh hoặc khôi phục đã được xác nhận.

Communications Lead dùng dữ kiện thống nhất để soạn thông tin đến các bên liên quan; câu chữ đối ngoại nên tập trung vào ảnh hưởng, hành động đang làm và lần cập nhật tiếp theo. Không đăng giả thuyết nguyên nhân như kết luận.

## 7. Bàn giao vai trò khi ca trực thay đổi hoặc tải tăng

Bàn giao không chỉ là đổi tên trong bảng phân công. Phải bảo đảm **người mới hiểu tình hình và chấp nhận trách nhiệm trước khi người cũ rời**. Một quy trình chặt chẽ:

1. Người đang giữ vai trò thông báo ý định bàn giao và người kế nhiệm được đề xuất.
2. Người cũ tóm tắt ảnh hưởng, giả thuyết, quyết định, hành động đang diễn ra, rủi ro, deadline và các đầu mối liên quan.
3. Người mới đọc tóm tắt, đặt câu hỏi, xác nhận có quyền truy cập kênh/dashboard và trả lời **ACK** với thời gian nhận vai.
4. IC hoặc người có quyền điều phối công bố thay đổi; registry và timeline cập nhật `role_started_at`/`role_ended_at`.
5. Người cũ xác nhận đã bàn giao; nếu điều kiện chưa đạt, giữ quyền điều phối hiện hành hoặc dùng người dự phòng theo runbook.

```text
[HANDOFF PROPOSED] INC-20260416-0042 | IC
Từ: @ic-a -> Đề xuất: @ic-b
Thời điểm dự kiến: 10:00 ICT
Trạng thái: MITIGATING; tỷ lệ lỗi đang giảm, cần xác minh backlog.
Quyết định gần nhất: rollback Payments API release 2026.04.16-1.
Đang chờ: @db-oncall báo tính toàn vẹn giao dịch; Comms cập nhật 10:05.
Rủi ro: Không replay hàng đợi trước khi có xác nhận idempotency.
Incident record/timeline: <link>
@ic-b vui lòng trả lời [ACK IC HANDOFF] sau khi đọc.

[ACK IC HANDOFF] Tôi nhận IC cho INC-20260416-0042 từ 10:00 ICT.
Đã kiểm tra timeline, dashboard và các đầu việc mở.

[ROLE UPDATE] IC chuyển @ic-a -> @ic-b lúc 10:00 ICT.
Bàn giao hoàn tất; @ic-a rời vai trò IC, có thể hỗ trợ SME khi cần.
```

Nếu người được chỉ định vắng mặt, không ghi “đã bàn giao”. Một IC chưa phản hồi không thể được mặc định là người ra quyết định. Trong sự cố nghiêm trọng, yêu cầu **đọc lại mối nguy và quyết định chưa xong** trước khi kết thúc chuyển giao giúp giảm hiểu nhầm.

### 7.1. Đổi vai trò khi phạm vi sự cố lớn dần

Khi có thêm dịch vụ bị ảnh hưởng, IC có thể bổ sung Ops Lead theo workstream, SME hoặc liaison giữa các nhóm. Mỗi workstream nên có đầu mối báo cáo cho Ops/IC và giới hạn quyền điều hành rõ ràng. Với nhiều sự cố độc lập diễn ra đồng thời, tránh gắn một người làm IC toàn thời gian cho hai cuộc ứng phó có tải lớn; điều phối lịch trực và dự phòng, đồng thời giữ mã và kênh riêng cho từng incident.

## 8. Tình huống xuyên suốt: Payments API suy giảm trong giờ cao điểm

Giả sử một nền tảng thương mại điện tử có Payments API, API Gateway, cơ sở dữ liệu giao dịch và nhóm hỗ trợ khách hàng. Các mốc thời gian, con số, tên người trong tình huống sau **chỉ phục vụ học tập**.

| Giờ ICT | Diễn biến | Hành động phối hợp cần thiết |
| --- | --- | --- |
| **09:12** | On-call tuyên bố `INC-20260416-0042`, severity tạm `SEV-2` vì checkout APAC lỗi tăng mạnh. | Xác nhận incident ID, kiểm tra chưa có kênh trùng. |
| **09:13** | Tạo `#inc-20260416-0042-payments`, liên kết registry, timeline và dashboard. | Ghim tác động đã biết, điều chưa rõ, IC tạm và lần cập nhật sau. |
| **09:14** | IC tạm gọi Ops, Comms, Scribe, Payments SME. | Giao từng vai trò bằng thông điệp rõ phạm vi. |
| **09:15** | Ops và Scribe ACK; Comms chưa phản hồi. | Không đánh dấu Comms đã nhận; gọi người dự phòng theo runbook. |
| **09:17** | Comms dự phòng ACK; IC công bố bảng vai trò mới. | CS nhận một đầu mối truyền thông nhất quán. |
| **09:20** | Ops đề xuất rollback sau khi xác minh dấu hiệu lỗi liên quan bản phát hành. | IC ghi quyết định, ai thực thi, điều kiện dừng và thời điểm xác nhận. |
| **09:27** | Lỗi giảm nhưng backlog chưa được kiểm tra. | Đăng `[STATUS]`, giữ trạng thái đang giảm thiểu, không vội báo đã khôi phục. |
| **09:40** | Synthetic checkout, tỷ lệ lỗi và xử lý hàng đợi đạt điều kiện khôi phục. | Ops cung cấp bằng chứng, IC chốt trạng thái theo quy trình, Comms cập nhật. |
| **10:00** | Ca trực đổi người trong giai đoạn theo dõi. | IC mới ACK bàn giao, incident record ghi người chịu trách nhiệm mới. |

Tình huống thể hiện ba điểm:

- Tạo kênh chỉ là **khởi đầu**; nếu Comms chưa ACK thì vai trò vẫn trống và phải chuyển cấp đến người dự phòng.
- Quyết định rollback được công bố rõ trong kênh; thảo luận kỹ thuật riêng chỉ cung cấp bằng chứng và thực thi theo thẩm quyền.
- Sau khi giảm lỗi, kênh vẫn tồn tại đủ lâu để xác nhận khôi phục, thông báo và bàn giao. Không cần tạo ID mới khi chuyển trạng thái hoặc đổi người.

### 8.1. Trích đoạn hội thoại mẫu

```text
09:13 [ACTIVATE] INC-20260416-0042 — Kênh điều phối chính cho Payments.
IC tạm @payments-oncall. Mời các vai trò phản hồi ACK tại đây.

09:14 [ASSIGN] @ops-primary: Ops Lead, điều phối debug và giảm thiểu.
09:14 [ASSIGN] @comms-primary: Communications Lead, cập nhật CS.
09:14 [ASSIGN] @sre-secondary: Scribe, ghi timeline.

09:15 [ACK OPS] @ops-primary nhận Ops Lead; cập nhật đầu tiên trước 09:22.
09:15 [ACK SCRIBE] @sre-secondary nhận timeline.
09:16 [ROLE UPDATE] Comms chưa ACK, gọi @comms-backup.
09:17 [ACK COMMS] @comms-backup nhận Comms từ 09:17.

09:20 [DECISION] IC phê duyệt rollback theo runbook.
Owner: @ops-primary. Điều kiện dừng: phát sinh lỗi dữ liệu hoặc vùng khác xấu đi.
Scribe ghi quyết định vào timeline.

09:27 [STATUS] Tỷ lệ lỗi giảm; tiếp tục theo dõi backlog.
Chưa xác nhận khôi phục. Cập nhật tiếp trước 09:42.
```

Trong thực tế, mỗi dòng cần có timestamp thật của công cụ hoặc timestamp đi kèm, đường dẫn tới chứng cứ và người gửi. Bản ghi điều phối có thể tích hợp bot, nhưng bot phải phân biệt **đã gọi**, **đã phản hồi** và **đã nhận vai trò**.

## 9. Xử lý các tình huống khó

### 9.1. Có hai kênh khác nhau cho cùng sự cố

IC xác định kênh nào đang là kênh chính dựa trên incident registry và thông báo tập trung. Tại kênh còn lại, đăng thông báo chuyển hướng kèm ID, kênh chuẩn và người điều phối, hạn chế quyết định mới tại kênh cũ. Sao chép **các quyết định và dữ kiện quan trọng** còn thiếu vào timeline; không giả định việc đổi channel name tự động hợp nhất lịch sử.

Nếu hai incident khác nhau nhưng có quan hệ phụ thuộc, giữ các kênh riêng, chỉ định liaison và cập nhật quyết định liên quan với cả hai ID. Không gộp chỉ vì cùng thời điểm.

### 9.2. Người giữ vai trò biến mất giữa sự cố

Scribe/IC kiểm tra lần phản hồi cuối và nghĩa vụ đang mở. Khi đã vượt quy tắc trực và không thể liên lạc, gọi dự phòng, bàn giao thông qua timeline và các người tham gia còn lại. Ghi rõ mốc thay thế vai, tránh hai người tin rằng người kia đang chịu trách nhiệm.

### 9.3. Kênh chat hoặc công cụ incident-management bị lỗi

Dùng **kênh dự phòng đã được quy định trước**: cuộc gọi thoại, bridge dự phòng, pager hoặc nơi lưu log tạm được kiểm soát. Người điều phối tuyên bố ở kênh dự phòng:

```text
[FALLBACK] INC-20260416-0042
Kênh chat chính đang lỗi từ khoảng 09:28 ICT.
IC: @ic-a (đã xác nhận).
Điểm điều phối tạm: <bridge dự phòng>
Người ghi nhật ký tạm: @scribe-a
Quyết định sẽ được nhập lại vào incident timeline khi công cụ phục hồi.
Cập nhật tiếp: 09:35 ICT qua bridge dự phòng.
```

Khi hệ thống bình thường trở lại, nhập lại mốc thời gian **thực tế xảy ra sự kiện**, đánh dấu thời điểm nhập bổ sung nếu cần, công bố nơi tiếp tục điều phối và đóng luồng dự phòng. Không tạo một ID mới chỉ vì kênh hỏng.

### 9.4. Có thông tin an ninh hoặc dữ liệu cá nhân

Phân tách kênh kỹ thuật hạn chế quyền và thông báo rộng hơn. IC/Comms chỉ chia sẻ dữ kiện phù hợp với người nhận, theo playbook sự cố an ninh và quy định về dữ liệu. Không dán log thô chứa token, dữ liệu giao dịch cá nhân, bí mật hay bằng chứng nhạy cảm vào kênh nhiều người. Khi cần chuyên gia Security/Privacy, ghi vai trò và quyền phê duyệt trong kế hoạch điều phối.

### 9.5. Có nhiều ý kiến trái chiều về phương án giảm thiểu

Ops trình bày các phương án cùng lợi ích, rủi ro, điều kiện rollback và dữ kiện ủng hộ. IC chốt hướng đi hoặc escalte đến người có thẩm quyền kỹ thuật phù hợp; ghi lại lý do quyết định và người thực hiện. Khi chạy một phương án, các nhóm còn lại tránh thao tác xung đột cho tới khi được phối hợp.

### 9.6. Họp bridge dài nhưng kênh không có cập nhật

IC chỉ định Scribe ghi `[DECISION]` và `[STATUS]` sau các bước then chốt; có thể dùng người điều phối cầu nối riêng nếu tải cao. Người đến muộn phải nhìn thấy hiện trạng trong kênh, không cần nghe lại cả cuộc họp. Thông tin đã xác nhận từ bridge cần cập nhật vào bản ghi bền vững.

### 9.7. Hết ảnh hưởng nhưng vẫn chưa đóng vai trò

Sau khi Ops cung cấp bằng chứng khôi phục và IC xác nhận theo chính sách, Comms phát bản cập nhật phù hợp; Scribe hoàn thiện timeline và liên kết postmortem. IC thông báo kết thúc bridge hoặc chuyển sang theo dõi có chủ sở hữu, rồi **giải phóng vai trò công khai**. Nếu còn công việc hậu kiểm, giao sang ticket/action item thay vì giữ on-call trong kênh khẩn cấp vô thời hạn.

## 10. Kiểm tra mức sẵn sàng và cải tiến runbook

Một buổi diễn tập điều phối không cần gây lỗi sản xuất. Có thể mô phỏng cảnh báo, cấp ID thử nghiệm ở môi trường diễn tập, mở kênh, gọi các vai trò được định nghĩa và yêu cầu từng người thực hiện ACK, cập nhật, bàn giao.

Các chỉ số hữu ích để xem xét sau diễn tập hoặc sự cố thật:

| Chỉ số | Câu hỏi cần trả lời | Rủi ro khi diễn giải |
| --- | --- | --- |
| Thời gian từ tuyên bố đến kênh chính hoạt động | Nhóm có một điểm điều phối nhanh không? | Tạo kênh nhanh nhưng không có IC cũng chưa bảo đảm hiệu quả. |
| Thời gian từ page đến **ACK vai trò** | Có khoảng trống trách nhiệm kéo dài không? | ACK nhanh không chứng minh người nhận đủ quyền/năng lực; cần kiểm tra kết quả. |
| Tỷ lệ vai trò trọng yếu có chủ sở hữu | Đã có IC/Ops/Comms/Scribe hoặc người kiêm rõ ràng chưa? | Không buộc mọi sự cố có cùng số người. |
| Số kênh điều phối trùng | Có gây phân mảnh chỉ huy không? | Nhiều nhóm kỹ thuật phụ không mặc nhiên là trùng kênh chỉ huy. |
| Tỷ lệ quyết định được ghi vào timeline | Có thể tái dựng nguyên nhân của hành động không? | Chất lượng ghi chép quan trọng hơn số tin nhắn. |
| Tỷ lệ bàn giao có ACK | Có mất người chịu trách nhiệm giữa ca không? | Cần kiểm tra người mới có nắm được công việc và rủi ro còn mở. |

Dữ liệu này dùng để sửa cấu hình paging, lịch trực, quyền truy cập dashboard, mẫu tin nhắn, quy trình escalation và bố trí nhân sự. **Postmortem không đổ lỗi** tập trung vào điều kiện hệ thống khiến kênh, vai trò hoặc việc bàn giao không hoạt động như mong đợi.

Một runbook có thể chuẩn bị trước: mẫu kênh/bridge, danh sách role theo severity, on-call và backup, lệnh bot tạo incident, mẫu ghim đầu kênh, checklist xác nhận ACK, kênh dự phòng và điều kiện kết thúc ứng phó. Những phần đó cần được diễn tập định kỳ để bảo đảm có thể thực hiện trong trạng thái áp lực.

## 11. Checklist thao tác nhanh cho người trực

- [ ] Tôi đã có **incident ID chuẩn** hoặc alias tạm được ghi lại, và đã kiểm tra có kênh đang hoạt động chưa.
- [ ] Kênh chính được đặt tên dễ tìm, gắn link vào incident record và truyền đúng cho người cần tham gia.
- [ ] Tin nhắn ghim mô tả sự cố, severity tạm, tác động đã biết, giả thuyết chưa chứng minh, timeline và mốc cập nhật.
- [ ] Có người đang giữ vai trò **IC**, kể cả IC tạm trong lúc chờ bàn giao.
- [ ] Ops, Comms, Scribe và người chuyên môn cần thiết đã được giao vai trò theo mức độ sự cố.
- [ ] Tôi phân biệt người **được page**, người **đã phản hồi** và người **đã ACK nhận vai trò**.
- [ ] Danh sách vai trò hiện tại có thời điểm bắt đầu và đường dẫn xác nhận; khoảng trống có người xử lý/escalation.
- [ ] Quyết định, hành động, rủi ro, owner và kết quả được ghi trong kênh chính/timeline.
- [ ] Có nhịp cập nhật và tiêu chí thông báo ngay khi tình hình thay đổi lớn.
- [ ] Có đường liên lạc dự phòng và quy tắc chia sẻ dữ liệu phù hợp.
- [ ] Mọi bàn giao vai trò có tóm tắt, ACK và công bố trước khi người cũ rời.
- [ ] Khi kết thúc ứng phó, có xác nhận khôi phục, bàn giao công việc sau sự cố và thông báo giải phóng vai trò.

## 12. Bài tập thực hành và tự đánh giá

### Bài tập A — Kênh đã mở nhưng chưa có người điều phối

On-call mở `#inc-20260416-0042-payments` và tag IC dự kiến. Sau một khoảng thời gian theo ngưỡng escalation của runbook, người đó vẫn chưa phản hồi. Ops hỏi có nên rollback không. Bạn làm gì?

*Gợi ý đáp án:* Không đánh dấu IC dự kiến là đã nhận vai. Người có trách nhiệm trực giữ vai trò IC tạm theo chính sách, kiểm tra quyền chấp thuận rollback, ghi người ra quyết định và đánh giá rủi ro; đồng thời kích hoạt backup/escalation và yêu cầu ACK. Mọi quyết định đi qua kênh chính và timeline.

### Bài tập B — ACK mơ hồ

Ba phản hồi nhận được:

1. `@comms-a: "Đã thấy thông báo"`
2. `@ops-b: "Nhận Ops từ 09:18 ICT, sẽ cập nhật trước 09:25"`
3. `@scribe-c: "Đang có việc gấp, tôi chỉ có thể hỗ trợ 5 phút"`

*Gợi ý đáp án:* Chỉ phản hồi thứ hai đủ rõ để ghi nhận Ops. Thứ nhất chưa nhận vai Comms; thứ ba chưa thể mặc định nhận Scribe trong toàn giai đoạn. IC cần yêu cầu làm rõ và bố trí người dự phòng/kiêm nhiệm phù hợp.

### Bài tập C — Bàn giao có nguy cơ mất ngữ cảnh

IC cũ nhắn “Hết ca, @ic-b tiếp nhận nhé” rồi thoát. Trong timeline còn một quyết định rollback đang chờ. Hãy viết thông điệp sửa lại.

*Gợi ý đáp án:* IC cũ nêu severity, trạng thái, ảnh hưởng, giả thuyết, quyết định đang chờ, rủi ro, owner và mốc cập nhật; hỏi người mới đã truy cập dashboard/timeline và yêu cầu ACK. IC cũ hoặc người dự phòng tiếp tục điều phối cho đến khi người mới nhận; sau đó công bố thời điểm chuyển giao.

### Bài tập D — Diễn tập 10 phút

Phân bốn người thành IC, Ops, Comms và Scribe. Giả lập một cảnh báo lỗi API lan rộng, gắn incident ID thử nghiệm, mở kênh, thực hiện chuỗi `ASSIGN → ACK → ROLE UPDATE`, giao hai hành động có owner và hạn báo lại, rồi thực hiện một lần bàn giao IC. Nhóm quan sát đánh giá xem người tham gia muộn có hiểu **ai đang chỉ huy, tác động hiện tại và quyết định nào còn mở** chỉ từ thông tin ghim và timeline hay không.

### Câu hỏi ôn tập

1. Vì sao kênh chat và incident record có vai trò khác nhau?
2. Việc tham gia bridge hoặc nhấn ACK trên pager đã chắc chắn là nhận vai trò IC chưa?
3. Khi hai nhóm mở hai kênh cho cùng sự cố, cần làm gì để tránh “hai nơi chỉ huy”?
4. Một bản giao việc hữu ích cần những trường nào?
5. Trước khi người giữ vai trò cũ rời kênh, phải có bằng chứng gì về việc bàn giao?
6. Khi kênh chính bị gián đoạn, làm thế nào để vẫn giữ một dòng quyết định và timeline liên tục?

**Kết quả mong đợi:** Trong một sự cố có ảnh hưởng dịch vụ, người học có thể nhanh chóng thiết lập nơi điều phối chính thức, xác nhận người chịu trách nhiệm bằng hành động nhận vai rõ ràng và duy trì được quá trình ra quyết định, truyền thông, bàn giao và truy vết từ lúc kích hoạt đến khi khôi phục.
