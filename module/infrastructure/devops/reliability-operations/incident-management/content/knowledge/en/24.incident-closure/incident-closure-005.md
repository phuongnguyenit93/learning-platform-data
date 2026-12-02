# Hoàn tất thông báo cho các nhóm và kênh liên quan

Một sự cố không kết thúc đối với các bên liên quan chỉ vì dashboard chuyển sang màu xanh hoặc Incident Commander (IC) chuyển ticket sang trạng thái `Resolved`. Khách hàng có thể vẫn nhìn thấy thông báo “dịch vụ đang gián đoạn”; Customer Support chưa biết phải hướng dẫn người dùng có giao dịch chưa rõ trạng thái thế nào; ca trực kế tiếp không biết feature flag nào còn OFF; lãnh đạo nhận một bản tóm tắt “đã sửa triệt để” trong khi bản sửa mới chỉ ở staging. **Thiếu thông báo hoặc thông báo mâu thuẫn có thể biến quá trình phục hồi kỹ thuật thành một sự cố trải nghiệm và điều phối mới.**

**Hoàn tất thông báo cho các nhóm và kênh liên quan** là bước xác minh rằng thông tin kết thúc ứng cứu đã được **phê duyệt, phát hành đúng nơi, đúng nhóm, đúng trạng thái thực, có bằng chứng phân phối và có người tiếp nhận phần việc còn tồn**. Nó không có nghĩa mọi đối tượng đều phải nhận cùng một tin nhắn, hoặc tất cả vấn đề dài hạn đã được giải quyết; mục tiêu là **không ai phải ra quyết định dựa trên một trạng thái lỗi thời hoặc sai lệch**.

Bài học thuộc chương **Đóng sự cố** của module `DEVOPS_INCIDENT_MANAGEMENT`. Năng lực truyền thông khi kết thúc sự cố gắn với phát hiện, phân cấp mức ảnh hưởng, tổ chức Incident Command, điều tra và giảm thiểu, xác nhận khôi phục, chuẩn bị postmortem không đổ lỗi, cập nhật runbook và diễn tập ứng phó. Bài này tập trung vào bước **đóng vòng thông tin** sau khôi phục, thay vì lặp lại toàn bộ quy trình chẩn đoán hay chữa lỗi.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Xác định đúng **đối tượng, thông điệp, kênh, người gửi/phê duyệt, mức độ bảo mật và bằng chứng hoàn tất** cho từng nhóm liên quan.
2. Phân biệt các mốc **đã giảm thiểu, phục hồi luồng chính, khôi phục đầy đủ, đóng điều phối** và chưa có bản sửa lâu dài; diễn đạt đúng ở thông báo cuối.
3. Xây dựng ma trận truyền thông giữa incident channel, status page, Customer Support, khách hàng chịu ảnh hưởng, on-call, Product/Business, leadership, vendor và các luồng chuyên biệt khi cần.
4. Ghi timeline, phạm vi tác động, độ chắc chắn, phần chức năng còn suy giảm, rủi ro tồn dư và hành động khách hàng cần thực hiện mà không đưa thông tin nhạy cảm sai kênh.
5. Xác minh **gửi thành công khác nhận được, đọc và hiểu khác xác nhận tiếp nhận trách nhiệm**, từ đó xử lý kênh thất bại hoặc thiếu người nhận.
6. Sử dụng checklist, runbook và bằng chứng để chốt thông báo theo quyết định của IC, rồi duy trì khả năng cập nhật hoặc kích hoạt ứng cứu nếu lỗi tái phát.

## 1. “Thông báo cuối” không phải một nút đóng ticket

Trong thực tế cần tách ba công việc:

- **Xác minh trạng thái dịch vụ:** luồng nghiệp vụ quan trọng, dữ liệu và hệ thống phụ thuộc có đáp ứng tiêu chí phục hồi/đóng sự cố hay chưa?
- **Quyết định điều phối:** IC hoặc vai trò được ủy quyền đã phê duyệt trạng thái thông báo nào, tại mốc nào, còn ngoại lệ gì?
- **Hoàn tất phân phối thông tin:** đúng nhóm đã được cập nhật trên đúng kênh, bản cũ đã được chỉnh, trách nhiệm hậu sự cố đã chuyển giao chưa?

Một thông báo “Resolved” trên status page có thể được phát **sau** khi hệ thống phục hồi; thời gian đăng status page **không** tự động là thời gian người dùng bắt đầu được phục vụ bình thường. Ngược lại, nếu status page chưa được cập nhật, không nên tự kéo dài mốc phục hồi kỹ thuật chỉ để số liệu trùng khớp. Cả hai mốc cần được ghi riêng.

### Các trạng thái không được đánh đồng

| Trạng thái | Bằng chứng cần có | Cách diễn đạt phù hợp | Điều không được suy ra |
|---|---|---|---|
| **Mitigated** — đã giảm thiểu | Một đường gây hại được chặn; tác động giảm, còn workaround | “Chúng tôi đã giảm ảnh hưởng và tiếp tục xác minh.” | Mọi chức năng đã phục hồi |
| **Core recovered** — luồng chính phục hồi | Hành trình người dùng cốt lõi đạt ngưỡng trong cửa sổ phù hợp; dữ liệu an toàn | “Chức năng chính đã phục hồi; một số chức năng phụ vẫn hạn chế.” | Đã sửa triệt để nguyên nhân |
| **Fully restored** — phục hồi đầy đủ | Những chức năng thuộc phạm vi công bố không còn suy giảm vượt cam kết | “Các chức năng được xác định đã hoạt động trở lại.” | Không còn bất kỳ công việc phòng ngừa dài hạn nào |
| **Incident closed** — kết thúc ứng cứu chủ động | Closure gates được phê duyệt; residual risks và follow-up được giao | “Đội đã kết thúc giai đoạn ứng cứu; công việc cải tiến/đối soát tiếp tục theo owner.” | Không thể tái phát |
| **Fix verified** — bản sửa được kiểm chứng | Thay đổi có hiệu lực trong phạm vi production và đạt tiêu chí kiểm chứng | “Bản sửa đã được xác minh đối với kịch bản và phạm vi đã kiểm tra.” | Bao phủ mọi biến thể lỗi, mọi tải tương lai |

Tên trạng thái và quyền công bố khác nhau giữa tổ chức; **ưu tiên định nghĩa trong incident policy**. Khi quy trình cho phép đóng với chức năng thứ yếu còn suy giảm, bản thông báo phải nói rõ **suy giảm ấy**. Không dùng nhãn `Resolved` của hệ thống quản trị để viết “mọi thứ đã bình thường” nếu điều đó chưa được chứng minh.

## 2. Chốt một bộ sự thật được phép công bố

Trước khi gửi nhiều kênh, Communications Lead cùng IC và các owner liên quan cần có một **factsheet hoặc closure snapshot** để tránh mỗi người tự viết một phiên bản.

### Bộ dữ kiện tối thiểu

| Thành phần | Câu hỏi xác minh | Bằng chứng điển hình |
|---|---|---|
| **Incident ID và tên dễ hiểu** | Đang nói về sự cố nào, dịch vụ nào? | Incident record, status-page incident ID |
| **Trạng thái tại thời điểm công bố** | Core recovered, fully restored hay vẫn degraded? | Closure decision, SLI nghiệp vụ, dữ liệu |
| **Khoảng thời gian tác động** | Onset ước tính/đã xác nhận, recovery, thời điểm công bố? | Timeline có timezone và confidence |
| **Phạm vi người dùng/chức năng** | Region, cohort, hành trình nào bị ảnh hưởng? | Edge/client SLI, logs, business ledger, Support |
| **Điều đã thực hiện** | Rollback/traffic shift/giảm tải, đã có hiệu lực hay mới phát lệnh? | Change audit, routing telemetry, guardrails |
| **Phần còn suy giảm** | Feature flag, backlog, sự kiện xử lý chậm, kết nối còn tồn? | Mitigation inventory, queue age, owner |
| **Dữ liệu và giao dịch chưa rõ** | Có giao dịch pending, đối soát, quyền lợi đang chờ không? | Payment/Data owner, ledger, reconciliation |
| **Hành động khách hàng cần thực hiện** | Có cần làm gì? Có cần tránh retry? Kênh trợ giúp? | Domain owner/Support xác nhận |
| **Điều chưa biết** | Có khoảng không đo được, phản ánh cần kiểm tra không? | Evidence/confidence register |
| **Chủ sở hữu và lần cập nhật tiếp** | Ai tiếp nhận các residual? Còn thông báo theo lịch không? | Handoff, follow-up tracker, review date |

**Factsheet không phải nguyên văn thông báo gửi cho tất cả đối tượng.** Nó chứa dữ kiện được xác minh và nhãn bảo mật; mỗi nhóm sẽ nhận một phiên bản phù hợp nhu cầu, quyền truy cập và mức độ chi tiết. Số liệu chưa chắc chắn phải được ghi là *ước tính* hoặc *đang xác minh*, không “làm tròn thành chắc chắn” cho dễ truyền đạt.

### Giữ mốc thời gian nhất quán

Một ví dụ về ba mốc khác nhau:

- `09:24 UTC`: valid checkout completions bắt đầu đạt điều kiện phục hồi trong phạm vi đo.
- `09:31 UTC`: IC chốt thông điệp “luồng chính đã phục hồi, báo cáo còn chậm”.
- `09:35 UTC`: status page công bố bản cập nhật đã phê duyệt.

Không được lấy `09:35` làm thời điểm dịch vụ phục hồi nếu metric chứng minh phục hồi từ `09:24`; cũng không được ghi thông báo đã gửi lúc `09:31` nếu lúc ấy mới được duyệt. Bản chốt nên lưu **event time, approval time và publish time** riêng, kèm múi giờ.

### Nguyên tắc phát ngôn theo độ chắc chắn

- **Đã xác minh:** “Checkout đã đạt tiêu chí phục hồi trong cửa sổ đã quan sát.”
- **Ước tính có cơ sở:** “Sự cố bắt đầu khoảng 09:02–09:04 UTC theo dữ liệu giám sát hiện có.”
- **Đang điều tra:** “Chúng tôi vẫn đang đối soát một nhóm kết quả thanh toán đến muộn.”
- **Chưa thể kết luận:** “Chúng tôi chưa có bằng chứng đủ để xác định ảnh hưởng đối với các kết nối không tới edge.”
- **Không nên nói:** “Không có dữ liệu nào bị ảnh hưởng” khi nguồn đối soát chưa bao phủ toàn bộ giao dịch.

## 3. Ma trận nhóm liên quan và kênh cần hoàn tất

Đối tượng của một incident không chỉ là người dùng cuối. Hãy lập **communication matrix** dựa trên blast radius và policy.

| Nhóm liên quan | Mục tiêu nhận thông tin | Kênh thường dùng | Owner/phê duyệt | Bằng chứng hoàn tất |
|---|---|---|---|---|
| **Incident Command và đội ứng trực** | Đồng bộ quyết định closure, rủi ro còn tồn, điểm escalation | Incident channel, incident record | IC, scribe | Quyết định có timestamp, snapshot và link |
| **Ca trực kế tiếp / service owners** | Tiếp nhận các chế độ tạm, cảnh báo, runbook và nhiệm vụ còn mở | On-call handoff, pager notes, issue tracker | Technical Lead/Operations | Handoff acknowledgement và ticket owner |
| **Customer Support / CS** | Có câu trả lời đúng và phương án hỗ trợ từng loại case | Support knowledge base, internal bulletin, ticket queue | Support Lead + Comms | Bản cập nhật được nhận, macro/FAQ đã cập nhật |
| **Người dùng/khách hàng nói chung** | Biết chức năng hiện tại, phần còn hạn chế, cách nhận hỗ trợ | Status page, app notice, email theo chính sách | Communications Lead | Entry được publish/kiểm tra hiển thị |
| **Khách hàng chịu ảnh hưởng cụ thể** | Nhận thông tin về hành trình hoặc nghĩa vụ thực sự bị ảnh hưởng | Targeted email, in-app, account manager hoặc support case | Customer Success/Comms, domain owner | Cohort/coverage được đối soát, gửi có trace |
| **Product/Business/Leadership** | Hiểu tác động, thời điểm phục hồi, rủi ro, việc cần phê duyệt | Internal summary, business channel, review note | IC/Comms/Product | Thông điệp được gửi tới nhóm cần quyết định |
| **Data/Payment/Security/Compliance** | Xác nhận bất biến, rủi ro dữ liệu, nghĩa vụ thông báo và ngoại lệ | Kênh hạn chế quyền, case chuyên biệt | Owner chuyên môn | Phê duyệt/ack hoặc record theo quy trình |
| **Vendor/đối tác tích hợp** | Hủy/giảm escalation, xử lý callback, quota hoặc dependency còn lỗi | Support case, partner portal, bridge | Vendor liaison/Technical Owner | Case state hoặc phản hồi được ghi |
| **Đội phụ thuộc cùng hệ thống** | Biết API, quota, routing và chế độ phục vụ mới | Team channel, change record, shared runbook | Service Owner | Owner xác nhận trạng thái mới |
| **Postmortem/follow-up owners** | Có timeline, evidence và nhiệm vụ sau sự cố | Issue tracker, review invitation | IC/scribe, facilitator | Owner acknowledged, lịch/tiêu chí ghi rõ |

Không phải mọi sự cố cần thông báo tới từng hàng. **Ma trận phải được điều chỉnh theo mức SEV, phạm vi và chính sách thông báo**. Ví dụ lỗi nội bộ không tác động khách hàng có thể không cần status page công khai; một sự cố dữ liệu cá nhân có thể cần luồng chuyên biệt chứ không công bố chi tiết kỹ thuật ra kênh rộng.

### Ba nguyên tắc lựa chọn người nhận

1. **Bị tác động:** ai đã chịu ảnh hưởng hoặc có thể cần hành động?
2. **Có trách nhiệm:** ai phải vận hành, theo dõi, hỗ trợ, phê duyệt hoặc xử lý phần còn lại?
3. **Có quyền biết:** mức nhạy cảm và mục đích công việc cho phép chia sẻ đến đâu?

Không dùng danh sách “gửi cho tất cả mọi người” để thay phân tích phạm vi: điều này có thể phát tán thông tin nhạy cảm, gây quá tải thông báo và khiến nhóm cần hành động bỏ sót tin thật sự quan trọng.

## 4. Các kênh có chức năng khác nhau

### 4.1. Incident channel: bằng chứng điều phối

Kênh ứng cứu nội bộ cần chứa:

- Quyết định IC, thời điểm và mức trạng thái đã phê duyệt.
- Link closure snapshot, user SLI, dữ liệu đã đối soát và điểm còn chưa rõ.
- Danh sách mitigation còn active, owner, guardrail và điều kiện dừng/gỡ.
- Những kênh đã cập nhật, những kênh còn chờ, người phụ trách và hạn.
- Link postmortem/follow-up tracker, on-call handoff và quy tắc tái kích hoạt incident.

Không chỉ viết `Incident closed` rồi để mọi người tự tìm số liệu trong hàng trăm tin nhắn cũ. Tuy nhiên, cũng không nhúng transaction IDs hoặc bí mật vận hành vào kênh nhiều người không cần biết.

### 4.2. Status page: trạng thái dịch vụ cho đối tượng đăng ký

Status page thường cần ngắn, có phạm vi, không đổ lỗi và phản ánh đúng khả năng sử dụng. Một update tốt cho biết:

1. Thành phần hoặc hành trình bị ảnh hưởng.
2. Trạng thái đã xác minh và thời điểm cập nhật.
3. Có còn suy giảm, pending hoặc bước khôi phục nào không.
4. Người dùng có cần hành động gì hay không.
5. Kênh hỗ trợ hoặc nơi theo dõi các cập nhật tiếp theo.

**Đừng xóa quá khứ bằng cách chỉ sửa trạng thái hiện tại.** Lịch sử incident cần phản ánh từng mốc theo chức năng của nền tảng. Nếu status page có subscription hoặc webhook, việc thay đổi trạng thái có thể gửi hàng loạt thông báo; xem lại nội dung và quyền phát hành trước khi bấm publish.

### 4.3. Customer Support: khả năng giải quyết câu hỏi cụ thể

CS cần nhiều hơn “dịch vụ đã tốt”:

- Cách nhận diện trường hợp thuộc incident và nhóm không thuộc incident.
- Các lỗi hoặc hành trình đã phục hồi, phần còn suy giảm.
- Hướng dẫn **không retry giao dịch thanh toán chưa rõ** trước khi tra cứu trạng thái.
- Cách tra cứu và escalation tới Payment/Data owner khi có ngoại lệ.
- Cách xử lý báo cáo/điểm thưởng chậm, hạn và cách diễn đạt chưa có ETA.
- Nơi xem factsheet mới nhất và cách báo case mới cho đội kỹ thuật.

Một **support macro** cũ nói “hãy thử lại ngay” có thể gây thu tiền trùng, dù trang trạng thái công khai đã được cập nhật chính xác. Vì vậy, khi có hậu quả dữ liệu hoặc retry, việc cập nhật công cụ hỗ trợ là một **điều kiện an toàn**, không chỉ vấn đề thẩm mỹ.

### 4.4. Handoff cho on-call và đội kỹ thuật

Ca trực tiếp theo phải biết hệ thống đang **khác baseline** ở đâu:

- Các flag còn OFF, traffic shift, rollback release, rate/concurrency limit, paused workers.
- Các lỗi/rủi ro được giữ bằng workaround và điều kiện không được gỡ vội.
- Data reconciliation còn mở, queue oldest age, retention/TTL, DR readiness.
- Alert đang bị silence, chỉ số cần watch và thời hạn hết hiệu lực của cơ chế bảo vệ.
- DRI, người dự phòng, đường escalation, bản sửa đang ở trạng thái nào.

Handoff phải được người nhận **acknowledge** nếu quy trình yêu cầu; một tin nhắn đã gửi vào kênh không chứng minh người trực đã tiếp nhận.

### 4.5. Vendor và đối tác

Nếu trước đó đã mở case hoặc bridge với vendor, khi dịch vụ nội bộ phục hồi cần cập nhật **tác động còn lại và trạng thái case**. Có trường hợp vendor vẫn phải cung cấp bằng chứng transaction/replication/quota để xử lý hậu quả; lúc đó **không đóng case chỉ vì app của mình đang xanh**.

Cần phân biệt:

- **Ứng dụng của mình đã phục hồi.**
- **Vendor xác nhận phần dịch vụ của họ đã phục hồi.**
- **Các giao dịch/callback phụ thuộc vendor đã được đối soát.**

Ba điều này có thể xảy ra ở những thời điểm khác nhau.

## 5. Vòng đời thông báo từ phê duyệt đến hoàn tất

```mermaid
flowchart TD
    A["Technical/Data owners cung cấp bằng chứng phục hồi"] --> B["IC xác nhận trạng thái được phép công bố"]
    B --> C["Communications Lead chốt factsheet + phạm vi đối tượng"]
    C --> D["Soạn các phiên bản theo kênh và quyền truy cập"]
    D --> E{"Thông điệp có mâu thuẫn hoặc vượt bằng chứng?"}
    E -->|Có| F["Sửa/đối chiếu owner và duyệt lại"]
    F --> D
    E -->|Không| G["Phê duyệt theo policy"]
    G --> H["Publish theo thứ tự và cập nhật status"]
    H --> I["Kiểm tra hiển thị, delivery và coverage"]
    I --> J{"Kênh cần nhận/ack còn thiếu?"}
    J -->|Có| K["Retry kênh an toàn hoặc dùng đường thay thế"]
    K --> I
    J -->|Không| L["Lưu audit, time, owner và link evidence"]
    L --> M["IC xem communication gate để quyết định closure"]
    M --> N["Theo dõi phản hồi, sửa sai và cập nhật khi có dữ kiện muộn"]
```

### Bước 1 — Xác nhận có đủ bằng chứng để nói đến mức nào

Technical Lead xác minh SLI người dùng, độ trễ, lỗi, phụ thuộc và thời gian quan sát. Data/Domain Owner xác minh bất biến dữ liệu và giao dịch chưa rõ. Incident Commander quyết định trạng thái có thể dùng: đang giám sát, luồng chính đã phục hồi hay khôi phục đầy đủ. **Không để Communications Lead tự suy root cause hoặc tự nâng trạng thái** khi phần kỹ thuật còn thiếu bằng chứng.

Nếu hiện chưa đủ điều kiện công bố `Resolved`, có thể gửi **update trung thực**: “tác động đã giảm, đang xác minh; chức năng X còn suy giảm”, rồi tiếp tục kiểm tra. Yêu cầu phải “gửi thông báo cuối ngay” không vượt qua điều kiện an toàn.

### Bước 2 — Xác định audience dựa trên phạm vi và nghĩa vụ

Chọn các nhóm đã bị ảnh hưởng và nhóm cần thực hiện bước tiếp. Với khách hàng chịu ảnh hưởng theo tenant, cần nguồn cohort đáng tin; nếu danh sách chưa đầy đủ, ghi độ bao phủ và có kế hoạch xử lý phản ánh đến muộn. Các nghĩa vụ thông báo bảo mật/pháp lý/điều khoản hợp đồng phải đi theo **quy trình và thẩm quyền chuyên biệt**; không dùng bản mẫu public chung thay thế.

### Bước 3 — Soạn từ cùng factsheet

Thông điệp gửi khách hàng có thể bỏ chi tiết deployment digest hoặc tên database; thông điệp on-call cần những thông tin này. Nhưng các **khẳng định cốt lõi** phải nhất quán: chức năng nào hoạt động, chức năng nào còn chậm, khi nào người dùng được phục vụ và còn hành động cần làm không.

### Bước 4 — Phê duyệt đúng vai trò

Theo mức SEV và quy trình tổ chức:

- IC xác nhận trạng thái incident và phạm vi.
- Communications Lead chịu trách nhiệm chất lượng ngôn ngữ, trình tự, kênh gửi.
- Product/Support xác nhận hướng dẫn và thuật ngữ người dùng.
- Payment/Data/Security/Legal kiểm tra nội dung cần chuyên môn hoặc nghĩa vụ thông báo.

Không phải mọi bài đăng status page cần một chuỗi phê duyệt dài; nhưng **rủi ro tài chính, dữ liệu cá nhân và sự kiện an ninh** phải theo chính sách riêng. Nếu chưa rõ thẩm quyền, escalations thay vì tự điền “approved”.

### Bước 5 — Gửi và kiểm chứng phân phối

Kiểm tra trên **kênh đích thực tế**:

- Status page đã publish, trạng thái và mô tả hiển thị đúng?
- Email/in-app message đã được hệ thống gửi tới cohort đúng? Có lỗi bounce/suppressions?
- Support macro/FAQ hiện là phiên bản mới và người trực hỗ trợ biết thay đổi?
- Internal channel/leadership đã nhận summary đúng time range và người chịu trách nhiệm?
- On-call handoff có acknowledgment và link tracker/runbook?
- Vendor case còn mở cần follow-up hay có thể đóng sau đối soát?

Lưu bằng chứng thích hợp: message ID, published URL, time, recipient cohort, delivery report, ticket audit hoặc acknowledgement. **Không lưu danh sách email/transaction của khách hàng trong incident chat công khai.**

### Bước 6 — Đánh dấu hoàn tất và tiếp tục theo dõi ngoại lệ

Một kênh có thể báo `Sent` nhưng chưa hiển thị vì cache hoặc bị hệ thống mail chặn. Nếu lỗi phân phối ảnh hưởng một nhóm có nghĩa vụ phải nhận thông báo, cần có **đường gửi lại an toàn** và người theo dõi, thay vì đánh dấu PASS cho đẹp. Nếu chỉ một số phản hồi đến muộn sau closure, ghi amendment/update theo chính sách; nếu lỗi dịch vụ hoặc nguy cơ dữ liệu đang tiếp diễn, kích hoạt ứng cứu lại.

## 6. “Sent”, “Delivered”, “Read” và “Acknowledged” khác nhau

Đây là một trong những nguồn hiểu nhầm lớn khi xác minh communication gate.

| Trạng thái | Điều nó thực sự chứng minh | Chưa chứng minh |
|---|---|---|
| **Drafted** | Có bản thảo | Nội dung đã được phê duyệt |
| **Approved** | Người có thẩm quyền cho phép phát hành bản cụ thể | Tin đã tới người nhận |
| **Sent/submitted** | Hệ thống gửi chấp nhận yêu cầu | Kênh đã phân phối hoặc người dùng thấy |
| **Published/visible** | Tin hiện trên trang/kênh theo kiểm tra | Người chịu ảnh hưởng đã truy cập hoặc đọc |
| **Delivered** | Provider/kênh xác nhận phát tới đích theo nghĩa của họ | Người thật đã đọc/hiểu |
| **Read/opened** | Có tín hiệu người nhận mở tin, nếu kênh hỗ trợ | Người nhận hiểu hoặc đồng ý; telemetry có thể không tin cậy |
| **Acknowledged** | Người nhận xác nhận nội dung/trách nhiệm khi yêu cầu | Việc follow-up đã hoàn tất |
| **Action completed** | Một hướng dẫn hoặc nghĩa vụ đã được thực hiện và nghiệm thu | Không còn rủi ro nào ngoài phạm vi kiểm chứng |

Với **thông báo một chiều tới công chúng**, không thể buộc từng người dùng xác nhận đã đọc. Mục tiêu thường là publish đúng kênh theo chính sách, kiểm tra khả năng tiếp cận và xử lý lỗi phân phối có ý nghĩa. Với **bàn giao nhiệm vụ** hoặc **hướng dẫn quan trọng cho nhóm chuyên môn**, acknowledgment có thể là điều kiện bắt buộc. **Đừng tự đặt mọi khách hàng phải bấm “đã đọc” để được đóng incident**.

### Một ma trận trạng thái thực hành

| Kênh | Required? | Minimum completion evidence | Nếu chưa đạt |
|---|---|---|---|
| Incident record | Có trong mọi incident có hồ sơ | IC decision và timestamp, link evidence | Không chốt communication gate |
| Public status page | Tùy phạm vi/policy | Entry published đúng component, history còn nguyên | Communications Lead sửa/publish khi được duyệt |
| Targeted customers | Khi có nghĩa vụ/nhóm cần hành động | Cohort được xác minh, gửi thành công theo chính sách, lỗi phân phối được xử lý | Retry hoặc dùng kênh được phép khác |
| Customer Support | Khi có thể nhận case sau incident | Macro/FAQ và hướng dẫn escalation đã cập nhật | Support Lead nhận và xác minh phiên bản |
| On-call handoff | Khi còn workaround/rủi ro | Người nhận acknowledge, alert/runbook/ticket hoạt động | Chưa giải tán trách nhiệm giám sát |
| Vendor case | Khi có case mở hoặc dữ liệu đang chờ | Cập nhật case và next action/owner | Giữ case với internal DRI theo dõi |
| Leadership/Business | Theo mức SEV/policy | Summary có nguồn và residual rõ, đã gửi nhóm cần quyết định | Gửi bổ sung, không suy đoán thay quyết định |

## 7. Mức độ chi tiết và bảo mật theo đối tượng

Thông điệp đúng về kỹ thuật nhưng **sai phạm vi chia sẻ** vẫn có thể gây hại.

### 7.1. Phân loại nội dung

| Loại thông tin | Kênh thích hợp | Điều cần tránh |
|---|---|---|
| Trạng thái phục vụ, tính năng bị ảnh hưởng, hành động người dùng | Status page/Support/public tùy policy | Từ ngữ gây hiểu nhầm như “fully normal” khi còn suy giảm |
| Thông số nội bộ, topology, config revision, dashboard riêng | Incident channel/On-call/Engineering có phân quyền | Đăng nguyên log, token, URL nội bộ lên public |
| Giao dịch cần đối soát, tài khoản bị tác động | Hệ thống Data/Payment/Support có phân quyền | Đưa transaction ID/email/số thẻ vào kênh rộng |
| Dữ liệu cá nhân, sự kiện bảo mật, khả năng truy cập trái quyền | Luồng Security/Legal/Privacy được phê duyệt | Tự kết luận “không có rò rỉ” hoặc nêu chi tiết khai thác |
| Rủi ro tài chính, SLA/contract, quyết định bù trừ | Product/Finance/Legal/Account Management | Hứa hoàn tiền/đền bù khi chưa có quyền và kế hoạch |
| Root cause đang điều tra | Internal technical/postmortem; công bố khi được duyệt | Gán lỗi cho cá nhân hoặc vendor khi chưa có bằng chứng |

### 7.2. Tối thiểu hóa dữ liệu

Không cần đưa raw request logs hay danh sách khách hàng đầy đủ vào mỗi bản tin. Thay vào đó:

- Dùng tổng hợp theo **khoảng thời gian, cohort, chức năng và mức tác động**.
- Chỉ đưa liên kết nguồn có kiểm soát quyền cho người cần xem chi tiết.
- Dùng tên dịch vụ/chức năng mà khách hàng hiểu, không dùng codenames nội bộ.
- Kiểm tra recipient list, cc/bcc, quyền truy cập của attachment và URL dashboard trước khi gửi.
- Tránh sao chép stack trace, token, cookies, khóa API, dữ liệu thanh toán hoặc ID bí mật.

### 7.3. Ngôn ngữ, khả năng tiếp cận và múi giờ

Một dịch vụ đa quốc gia có thể cần các phiên bản ngôn ngữ khác nhau, nhưng mỗi bản dịch phải giữ nguyên **trạng thái, phạm vi và điều chưa chắc chắn**. Không chuyển “đã giảm tác động” thành “đã giải quyết hoàn toàn” khi dịch. Với mốc thời gian, dùng ISO 8601 có offset, ví dụ `2026-11-20T09:24:00Z`, hoặc nêu rõ múi giờ địa phương.

Thông báo nên có cấu trúc dễ đọc, tiêu đề mô tả trạng thái, không chỉ dùng màu xanh/đỏ; nếu kênh hỗ trợ, bảo đảm nội dung không phụ thuộc ảnh chụp dashboard để người dùng hiểu. Chọn những thuật ngữ rõ ràng như “đặt hàng”, “thanh toán”, “báo cáo” thay cho tên microservice ít ý nghĩa với khách hàng.

## 8. Cấu trúc thông báo cuối có thể tái sử dụng

Một thông điệp tốt thường trả lời bảy câu hỏi trong phạm vi phù hợp:

1. **Chuyện gì:** sự cố nào, chức năng nào đã bị ảnh hưởng?
2. **Hiện ra sao:** đã giảm tác động, luồng chính phục hồi hay khôi phục đầy đủ?
3. **Khi nào:** khoảng ảnh hưởng và mốc phục hồi, kèm múi giờ và mức chắc chắn nếu cần.
4. **Ai:** nhóm người dùng/region/tenant nào chịu tác động, với ngôn ngữ bảo vệ quyền riêng tư.
5. **Còn gì:** backlog, giới hạn, dữ liệu chưa rõ, tính năng chưa mở.
6. **Người nhận cần làm gì:** không cần hành động, kiểm tra trạng thái, liên hệ hỗ trợ hay chờ xử lý theo kênh chính thức.
7. **Tiếp theo:** nơi xem cập nhật, owner xử lý phần còn tồn, điều kiện thông báo bổ sung.

Không cần nhồi cả bảy mục vào status page vài dòng; cần **một factsheet đầy đủ để các kênh chọn phần phù hợp mà vẫn nhất quán**.

### Tránh các câu tuyên bố quá mức

| Câu dễ gây hiểu nhầm | Điều có thể sai | Cách nói chính xác hơn |
|---|---|---|
| “Đã sửa hoàn toàn lỗi.” | Chỉ rollback, fix chưa production | “Dịch vụ đã phục hồi qua rollback; bản sửa lâu dài còn được kiểm chứng.” |
| “Không khách hàng nào còn bị ảnh hưởng.” | Có pending, backlog, long-lived sessions | “Luồng chính đã phục hồi trong phạm vi giám sát; các trường hợp tồn đang được xử lý.” |
| “Không có dữ liệu nào bị mất.” | Reconciliation chưa xong | “Chúng tôi đang xác minh những thao tác chưa rõ trạng thái và sẽ cập nhật khi có bằng chứng.” |
| “Hãy thử thanh toán lại.” | Giao dịch trước có thể đã commit | “Kiểm tra trạng thái giao dịch qua kênh chính thức trước khi gửi lại yêu cầu.” |
| “Sẽ khắc phục vào đúng 14:00.” | Chưa có dự báo đủ tin cậy | “Chúng tôi sẽ cập nhật theo mốc tiếp theo đã được xác nhận.” |
| “Vendor gây ra toàn bộ sự cố.” | Root cause chưa kiểm chứng | “Sự cố liên quan đến đường phụ thuộc đang được điều tra; nguyên nhân sẽ được công bố khi đủ bằng chứng.” |
| “Queue đã hết, mọi việc hoàn tất.” | Message có thể drop/TTL/DLQ | “Công việc đã được đối soát theo số lượng accepted/completed và các ngoại lệ còn lại.” |

## 9. Mẫu thông báo theo từng kênh

Các đoạn sau là **mẫu giả định để học cách soạn**, không xác nhận có sự cố thật. Khi dùng phải điền dữ kiện đã kiểm chứng, thời điểm và chính sách công bố của tổ chức.

### 9.1. Thông điệp chốt trong incident channel

> **INC-EXAMPLE-2405 — Closure communications snapshot (UTC).** IC đã xác nhận luồng đặt hàng chính phục hồi từ cửa sổ quan sát 09:24–09:26. Checkout v1 đang phục vụ; v2 tiếp tục được cô lập. Recommendation vẫn OFF và Report worker concurrency còn hạn chế. Payment owner đang đối soát các giao dịch chưa rõ, Reporting owner theo dõi backlog/deadline; thông tin chi tiết có trong các ticket được liên kết. Status page, CS macro và on-call handoff đã được cập nhật theo ma trận kênh bên dưới. Nếu phát hiện duplicate payment, queue chạm ngưỡng hoặc checkout lỗi tái diễn, kích hoạt lại ứng cứu theo policy. Quyết định đóng sẽ được ghi riêng sau khi các gate bắt buộc đạt.

Đoạn này không nên đăng công khai vì có chi tiết điều khiển và owner nội bộ.

### 9.2. Bản cập nhật trên status page khi luồng chính đã phục hồi nhưng chưa đầy đủ

> **Đặt hàng đã phục hồi; một số cập nhật còn chậm.** Chúng tôi đã xác minh chức năng đặt hàng chính hoạt động trở lại trong phạm vi giám sát hiện tại sau giai đoạn gián đoạn ảnh hưởng đến một phần yêu cầu. Một số cập nhật báo cáo hoặc điểm thưởng có thể tiếp tục đến muộn trong khi chúng tôi xử lý công việc tồn. Nếu bạn không chắc kết quả thanh toán, vui lòng kiểm tra trạng thái qua kênh hỗ trợ chính thức trước khi thử lại. Chúng tôi sẽ cập nhật khi các phần còn hạn chế được khôi phục.

Đừng dùng nút trạng thái `Resolved` nếu quy trình status page của tổ chức đòi hỏi mọi component phải khôi phục đầy đủ trong khi thực tế còn suy giảm. Có thể sử dụng `Monitoring` hoặc `Partial Outage` theo định nghĩa chính thức và phạm vi ứng dụng.

### 9.3. Thông báo sau khi đã khôi phục đầy đủ

> **Dịch vụ đã khôi phục trong phạm vi sự cố được xác nhận.** Các chức năng [tên chức năng] đã đạt tiêu chí vận hành trong cửa sổ kiểm chứng từ [mốc có múi giờ]. Gián đoạn trước đó ảnh hưởng đến [nhóm/phạm vi đã được phép công bố]. Hiện không còn suy giảm đang được theo dõi thuộc sự cố này theo dữ liệu đã xác minh; chúng tôi tiếp tục các hoạt động phòng ngừa và rà soát sau sự cố. Nếu bạn còn gặp vấn đề, vui lòng liên hệ [kênh hỗ trợ chính thức].

Chỉ dùng thông điệp này nếu **full restoration đã có bằng chứng**. Nếu đang có những trường hợp chưa đối soát có thể tác động khách hàng, phải ghi ngoại lệ thay vì xóa khỏi lời công bố.

### 9.4. Bulletin cho Customer Support

> **Tình trạng:** Checkout đã phục hồi. Một số hóa đơn/điểm thưởng có thể cập nhật chậm; các giao dịch có kết quả chưa rõ được đối soát theo danh sách có phân quyền. **Khi khách hàng liên hệ:** xác định thời điểm và loại operation, tra cứu trạng thái bằng công cụ chính thức, không hướng dẫn retry thanh toán mù quáng. **Escalation:** chuyển Payment case có trạng thái không thống nhất tới Payment owner; report quá hạn tới Reporting owner. **Không hứa ETA** khi hệ thống chưa có thông tin đáng tin. FAQ/macro phiên bản [revision] là nguồn hướng dẫn hiện hành.

Nhóm Support không nhất thiết cần xem danh sách transaction IDs trong kênh rộng. Các case riêng cần quyền truy cập và quy trình xử lý phù hợp.

### 9.5. Bản tóm tắt cho leadership và Product

> **Trạng thái:** Luồng đặt hàng chính đã được xác minh phục hồi trong [cửa sổ]. **Tác động đã biết:** [nhóm hành trình, vùng, khoảng thời gian, chỉ số với phương pháp/giới hạn]. **Điều đã thực hiện:** rollback và giảm tải nền. **Còn tồn:** [tính năng suy giảm, backlog, dữ liệu cần đối soát] với owner và thời hạn review. **Rủi ro:** [điều kiện tái phát, giới hạn an toàn, quyết định chấp thuận theo authority]. **Tiếp theo:** [kênh/tracker, kế hoạch bản sửa và postmortem]. Thông báo khách hàng đã được phát hành theo [phạm vi/kênh] và các ngoại lệ đang được quản lý.

Không cần biến thông điệp leadership thành một bản postmortem hoàn chỉnh hoặc kết luận root cause chưa được kiểm chứng.

### 9.6. Thông báo riêng cho nhóm khách hàng bị ảnh hưởng

> “Trong khoảng [thời gian và múi giờ], một phần thao tác [hành trình] của tài khoản/tổ chức bạn có thể bị chậm hoặc chưa rõ kết quả. Chúng tôi đã xác minh luồng mới hoạt động trở lại; những thao tác trong khoảng ảnh hưởng đang được xử lý theo quy trình [tên hướng dẫn hỗ trợ phù hợp]. Để tránh thao tác lặp, vui lòng kiểm tra trạng thái qua [kênh chính thức] trước khi gửi lại. Nếu bạn thấy một kết quả không khớp, hãy liên hệ [kênh hỗ trợ].”

Chỉ gửi khi cohort được xác định/được phép liên hệ và nội dung không tiết lộ dữ liệu của khách hàng khác. Khi không đủ thông tin để khẳng định một tài khoản cụ thể bị ảnh hưởng, dùng ngôn ngữ có điều kiện thay vì khẳng định tuyệt đối.

### 9.7. Kết thúc bridge hoặc case với vendor

> “Our user-facing service has recovered within the observed scope. We are retaining this case for outstanding [callback/reconciliation/quota] evidence and will confirm closure after the agreed validation. Please keep the designated technical contact and case reference active.”

Nếu mọi nghĩa vụ với vendor đã hoàn tất, có thể đóng case theo quy trình, nhưng phải ghi nguồn xác minh. Một case còn cần vendor đối soát không nên bị tự động đóng chỉ vì application SLI đã tốt.

## 10. Thứ tự thông báo để tránh mâu thuẫn

Không phải luôn có một thứ tự cứng cho mọi incident, nhưng một nguyên tắc là **đồng bộ người phải hành động trước khi để thông báo gây ra hành động họ chưa chuẩn bị xử lý**.

Ví dụ khi xử lý giao dịch thanh toán chưa rõ:

1. IC, Technical Lead và Data/Payment Owner xác nhận trạng thái người dùng, biện pháp bảo vệ và kịch bản cần hướng dẫn.
2. Support Lead cập nhật macro/FAQ và đường escalation để sẵn sàng tiếp nhận case.
3. Communications Lead công bố bản cập nhật phù hợp trên status page và các kênh khách hàng, theo policy.
4. Nhóm account/customer success gửi thông báo mục tiêu tới cohort có nghĩa vụ được liên hệ.
5. On-call handoff, các đội phụ thuộc và leadership nhận bản tóm tắt cùng mốc, và đủ quyền xem details khi cần.
6. Scribe kiểm tra kênh đã publish, gửi lỗi, acknowledgements bắt buộc, rồi báo IC tình trạng communication gate.

Với sự cố nghiêm trọng đang diễn ra, **không trì hoãn cảnh báo khẩn cấp tới người dùng chỉ để chờ hoàn thiện toàn bộ tài liệu nội bộ**. Thứ tự ở trên là hướng dẫn cho **giai đoạn closure** khi đội đã có bằng chứng phục hồi và cần công bố nhất quán; trách nhiệm cảnh báo an toàn/tuân thủ có thể có quy trình ưu tiên riêng.

### Dùng một phiên bản thông điệp làm điểm tham chiếu

Lưu `message_version` hoặc `closure_snapshot_id` ở các kênh. Ví dụ factsheet v3 tạo ra:

- Status page update v3–public.
- Support macro v3–support.
- On-call handoff v3–operations.
- Leadership summary v3–leadership.

Nếu Data Owner bổ sung bằng chứng rằng một nhóm payment pending đã được giải quyết, tạo factsheet v4 rồi xác định **những kênh nào cần amendment**. Đừng âm thầm sửa bản public cũ trong khi Support vẫn dùng v3.

## 11. Đo độ đầy đủ truyền thông bằng ma trận coverage

Điều quan trọng là **đúng các nhóm bắt buộc nhận đúng nội dung**, không phải số lượng thông báo càng nhiều càng tốt.

### 11.1. Khung coverage đơn giản

| Audience | Required? | Channel | Content version | Sent/published | Verified/ack | Owner |
|---|---|---|---|---|---|---|
| Internal Incident Command | Yes | Incident record | v3-internal | Yes | IC approval logged | IC/scribe |
| On-call next shift | Yes | Handoff + tracker | v3-ops | Yes | **Pending** | Operations |
| Customer Support | Yes | Bulletin + macro | v3-support | Yes | Support Lead confirmed | Support |
| Public service status | According to policy | Status page | v3-public | Yes | Published URL checked | Comms |
| Affected account cohort | When required | Targeted email/portal | v3-targeted | Partial | Bounce/coverage review pending | Customer Success |
| Vendor | If open case | Vendor portal | v3-vendor | Yes | Next action case remains open | Vendor liaison |
| Security/Legal | If separate duty triggered | Restricted workflow | Approved restricted version | Per workflow | Authority confirms | Designated owner |

**Ở bảng ví dụ, communication gate chưa hoàn tất** đối với on-call handoff cần acknowledgment và nhóm targeted customer còn gửi thiếu. Không được đổi các dòng Pending thành PASS chỉ vì những kênh khác đã xong.

### 11.2. Chỉ số hỗ trợ theo dõi

Với tập các kênh **bắt buộc** \(R\) đã xác nhận theo policy, có thể dùng một chỉ số vận hành nội bộ:

\[
\text{Coverage} = \frac{\text{số mục bắt buộc có bằng chứng hoàn tất đạt yêu cầu}}{\text{tổng số mục bắt buộc}}\times100\%.
\]

Tuy nhiên, **coverage 90% không đồng nghĩa đủ an toàn để đóng** nếu 10% còn thiếu là Payment on-call chưa nhận bàn giao hoặc một thông báo khách hàng bắt buộc chưa được gửi. Sử dụng từng **gate trọng yếu**, không chỉ điểm trung bình. Không tính những kênh không cần thiết vào mẫu số để làm đẹp tỷ lệ.

### 11.3. Xử lý gửi thất bại

- **Email bounce/suppress:** xác minh cohort, tránh gửi lại hàng loạt không kiểm soát; dùng kênh thay thế được cho phép.
- **Status page publish lỗi:** xác minh revision, retry an toàn hoặc chọn kênh công bố dự phòng theo policy; ghi chênh thời gian.
- **Support không nhận bulletin:** gọi/nhắn theo escalation và yêu cầu xác nhận bản macro đang dùng.
- **On-call không acknowledge:** chưa coi rủi ro đã bàn giao; escalate tới người trực thực tế hoặc quản lý ca.
- **Vendor case auto-closed:** mở lại hoặc tạo case liên kết nếu còn cần bằng chứng, có internal owner theo dõi.
- **Thông báo sai cohort:** dừng phát bổ sung, đánh giá rủi ro bảo mật và sửa sai theo quy trình trước khi gửi lại.

Mọi hành động gửi lại phải tránh **thông điệp trái ngược hoặc gửi lặp gây hoang mang**. Khi cần corrigendum, ghi rõ đây là **bản đính chính** và mô tả phần thay đổi, thay vì giả vờ chưa từng gửi bản đầu.

## 12. Truyền thông về residual risk, workaround và follow-up

Trong closure, một phần khó là nói chính xác về **những gì chưa xong** mà không gây báo động quá mức hoặc che giấu ảnh hưởng.

### 12.1. Phân tách ba lớp

- **Khách hàng cần biết:** chức năng nào còn hạn chế, thao tác có thể chậm, họ nên làm gì và nơi nhận hỗ trợ.
- **Đội vận hành cần biết:** flag/quota/route/worker hiện tại, guardrails, điều kiện gỡ, owner và thời hạn theo dõi.
- **Người có thẩm quyền cần quyết định:** residual risk nào cần chấp thuận, ảnh hưởng/chi phí, hạn và điều kiện tái đánh giá.

Không cần đưa tên biến `recommendation_enabled=false` hoặc mức pool connection vào thông báo public. Ngược lại, một câu “một số chức năng còn bị giới hạn” **không đủ** cho on-call phải trực tiếp gỡ mitigation.

### 12.2. Bảng trạng thái gắn với nội dung thông báo

| Trạng thái còn tồn | Thông báo người dùng | Nội bộ/owner |
|---|---|---|
| Gợi ý sản phẩm đang OFF | “Tính năng gợi ý tạm thời chưa khả dụng.” | Flag/revision, dependency health, canary ON, điều kiện dừng |
| Report queue còn backlog | “Báo cáo có thể cập nhật chậm.” | Accepted/completed, oldest age, DLQ, retention, DRI |
| Payment status chưa rõ | “Kiểm tra trạng thái qua kênh hỗ trợ trước khi thử lại.” | Idempotency, vendor reconciliation, case owner, giới hạn retry |
| Traffic đang ở region dự phòng | Thường không cần nêu topology, trừ khi ảnh hưởng trải nghiệm | Writer ownership, data lag, capacity, failback runbook |
| Fix dài hạn chưa production | Không tuyên bố đã sửa nguyên nhân triệt để | Commit/digest, validation, change owner, release gate |
| Cảnh báo còn bị silence | Thường không liên quan trực tiếp thông báo public | Owner phải khôi phục alert/watch trước handoff |

Mọi residual được chuyển giao cần có **mốc review và điều kiện tái thông báo**: ví dụ nếu báo cáo vẫn chậm quá cam kết, đội phải cập nhật người dùng và có người xử lý, không để một bản “đang phục hồi” cũ tồn tại vô thời hạn.

## 13. Tình huống xuyên suốt: checkout phục hồi, thanh toán cần đối soát

**Bối cảnh giả định:** Trong giờ cao điểm, Checkout API phát sinh timeout do một phiên bản mới retry nhiều lần khi Inventory chậm. IC cho rollback, tắt nhánh Recommendation tùy chọn và giảm Report worker concurrency để bảo vệ database. Checkout phục hồi, nhưng một nhóm giao dịch Payment trước rollback có trạng thái chưa rõ và Report queue còn việc tồn.

Mốc và số liệu sau chỉ để **học quy trình**, không phải dữ liệu thực hay ngưỡng mặc định cho production.

### 13.1. Factsheet trước khi gửi

| Trường | Giá trị minh họa |
|---|---|
| Incident | INC-EXAMPLE-2405 — checkout timeout |
| Mức trạng thái | **Core recovered**, chưa fully restored |
| Onset | Ước tính 09:02–09:04 UTC từ edge SLI |
| Phát hiện/tuyên bố | 09:06 alert; 09:09 IC declared |
| Khôi phục checkout | Điều kiện valid completion đạt trong cửa sổ 09:24–09:26 UTC |
| Phạm vi đã biết | Checkout ở region A, một phần logical operations; không đồng nghĩa mọi người dùng |
| Mitigation active | Checkout về revision ổn định; Recommendation OFF; Report worker giảm concurrency |
| Tác động còn tồn | Report có thể chậm; payment operations cần đối soát trong tập xác định |
| Data safety | Không khẳng định “0 giao dịch trùng” trước khi domain owner xác minh |
| Khách hàng nên làm | Tra cứu kết quả payment qua kênh đáng tin trước khi thử lại |
| Next actions | Payment DRI đối soát; Reporting DRI theo dõi queue age; Checkout DRI kiểm chứng fix |
| Message version | closure-v3, as-of 09:31 UTC |

### 13.2. Timeline truyền thông

| Thời gian UTC | Kênh / hành động | Ai chịu trách nhiệm | Điều xác minh |
|---|---|---|---|
| 09:26 | Technical Lead trình bày SLI phục hồi, Data Owner nêu ngoại lệ | Technical/Data | Không dùng từ fully restored |
| 09:29 | IC phê duyệt thông điệp “core recovered, báo cáo còn chậm” | IC | Có quyết định và link bằng chứng |
| 09:31 | Communications Lead chốt factsheet v3 | Comms | Các số liệu và timezone khớp snapshot |
| 09:33 | Support cập nhật macro về payment pending, không retry mù | Support Lead | Macro hiện hành đã được kiểm tra |
| 09:35 | Status page cập nhật trạng thái theo định nghĩa policy | Comms | Published URL và component đúng |
| 09:38 | Gửi thông báo có mục tiêu tới cohort cần hỗ trợ | Customer Success | Danh sách đích/coverage và lỗi gửi |
| 09:40 | Leadership/on-call nhận bản tóm tắt và MIT/RISK tracker | IC/Ops | Ca tiếp theo cần acknowledge |
| 09:45 | Scribe kiểm communication matrix, nhận thấy một nhóm targeted delivery lỗi | Scribe/Comms | Chưa PASS toàn bộ; có owner xử lý |
| 09:52 | Đường gửi thay thế được phê duyệt, Support/on-call acknowledge | Owners | Bằng chứng lưu và gate được review |

Trong ví dụ, **không được tự chuyển incident sang Closed lúc 09:35 chỉ vì status page đã cập nhật**, nếu các gate bắt buộc khác chưa đạt. Ngược lại, sự chậm vài phút khi đăng thông báo không thay đổi mốc core recovery 09:24–09:26 đã được chứng minh.

### 13.3. Một mâu thuẫn cần tránh

Giả sử:

- Status page: “Dịch vụ đã phục hồi hoàn toàn.”
- Support macro: “Thanh toán vẫn có thể chưa rõ trạng thái, không gửi lại.”
- Leadership summary: “Chúng ta đang giữ feature flag OFF, bug retry chưa được fix.”

Ba câu này **không cùng một định nghĩa phục hồi**. Trước khi phát, Comms phải đưa chúng về factsheet thống nhất: **luồng đặt hàng chính đã phục hồi; một số chức năng và giao dịch cũ vẫn được xử lý; bản sửa lâu dài chưa production**. Mỗi nhóm nhận chi tiết khác nhau nhưng không phủ định nhau.

## 14. Tình huống: một tenant nhỏ vẫn bị ảnh hưởng

Toàn hệ thống có 99,9% request thành công; status page được đề xuất “Resolved”. Nhưng Support nhận bằng chứng một tenant dùng NAT chung bị rate limit trên 60% thao tác.

**Điều cần làm trước khi hoàn tất thông báo:**

1. Xác minh phạm vi tenant, số logical operations, thời gian và nguyên nhân rate limit.
2. Không lấy trung bình toàn hệ thống làm căn cứ tuyên bố “tất cả khách hàng đã phục hồi”.
3. Gửi thông tin có mục tiêu và hướng dẫn hỗ trợ phù hợp nếu tenant đã được xác nhận chịu ảnh hưởng.
4. Sửa trạng thái public theo chính sách: có thể một component/nhóm vẫn degraded, không bắt buộc mọi kênh dùng cùng một nhãn.
5. Chỉ kết thúc communication gate khi **các đối tượng có nghĩa vụ nhận thông tin** đã được xử lý đúng mức.

Một khách hàng ít traffic vẫn có thể chịu tác động nghiêm trọng. Trong thông báo, **tỷ lệ và mẫu số theo cohort** có ích hơn một trung bình làm che vùng lỗi.

## 15. Tình huống: failover thành công nhưng rủi ro DR chưa hết

Region A ngừng phục vụ; Region B nhận traffic và trở thành writer. Người dùng đã hoạt động ổn định, nhưng A chưa được đồng bộ đủ để failback.

- **Thông báo khách hàng:** nói rõ chức năng đã phục hồi trong phạm vi đo; chỉ nêu suy giảm trải nghiệm hoặc nghĩa vụ liên quan. Không cần công bố writer topology nếu không cần thiết.
- **On-call/Data Platform:** phải biết B là writer hiện tại, fencing đã được xác minh ra sao, replication lag, DR readiness, điều kiện failback và người có quyền duyệt.
- **Leadership/Business:** nhận rủi ro mất năng lực dự phòng, mức phơi nhiễm, biện pháp bù và owner.
- **Vendor:** nếu có support case về replication/quota, giữ case mở tới khi nhận bằng chứng cần thiết.
- **IC:** quyết định closure theo chính sách chấp nhận residual DR risk; không dùng việc public status page “Operational” thay đánh giá dữ liệu.

**Không gửi thông điệp “đã quay về trạng thái ban đầu” nếu vùng B vẫn đang primary.** Khôi phục khả năng phục vụ và khôi phục topology ban đầu là hai kết quả khác nhau.

## 16. Tình huống: bảo mật, dữ liệu cá nhân và nghĩa vụ thông báo riêng

Một sự cố authentication hoặc phân quyền có thể vừa gây gián đoạn dịch vụ vừa có nguy cơ lộ thông tin. Dù HTTP error đã hết, việc truyền thông phải tách:

1. **Trạng thái dịch vụ:** người dùng có thể đăng nhập/truy cập lại trong điều kiện nào.
2. **Đánh giá an ninh:** có bằng chứng truy cập trái phép không, phạm vi xác định đến đâu, còn đang điều tra gì.
3. **Nghĩa vụ thông báo chuyên biệt:** ai có thẩm quyền quyết định, đối tượng, nội dung, thời hạn và kênh theo luật/hợp đồng/policy áp dụng.
4. **Khắc phục cho người dùng:** nếu cần đổi phiên, mật khẩu, token hoặc hành động khác, chỉ phát hướng dẫn đã được Security/Privacy/Legal xác nhận.

Không sử dụng mẫu “không có dữ liệu bị ảnh hưởng” khi đội chưa đủ bằng chứng. Cũng không suy đoán một nghĩa vụ pháp lý hoặc deadline chung cho mọi địa phương; **tham chiếu chính sách và tư vấn chuyên môn có thẩm quyền**. Không đưa hướng dẫn về lỗ hổng có thể bị khai thác vào status page nếu điều đó tạo thêm rủi ro an ninh.

## 17. Khi có bằng chứng muộn sau thông báo cuối

Thực tế có thể xuất hiện callback thanh toán, ticket khách hàng, lỗi ở client phiên bản cũ hoặc bản đối soát dữ liệu sau khi đã đăng “resolved”.

### Quy trình amendment

```mermaid
flowchart TD
    A["Có bằng chứng mới sau thông báo"] --> B["Owner xác minh nguồn, phạm vi và mức độ tác động"]
    B --> C{"Có hại đang tiếp diễn hoặc tái phát?"}
    C -->|Có| D["Kích hoạt/tiếp tục ứng cứu theo policy"]
    C -->|Không| E["Đánh giá có thay đổi kết luận/trách nhiệm công bố không"]
    D --> F["IC + domain owner quyết định trạng thái mới"]
    E --> F
    F --> G{"Cần đính chính hoặc cập nhật kênh nào?"}
    G -->|Có| H["Soạn message v mới, nêu điều chỉnh và được duyệt"]
    H --> I["Cập nhật kênh cần thiết, kiểm coverage"]
    G -->|Không| J["Ghi lý do, bằng chứng và owner vào record"]
    I --> K["Lưu version, timestamp, links và phản hồi"]
    J --> K
```

**Ví dụ:** lúc 10:05 đội nghĩ mọi payment pending đã được đối soát, nhưng 12:00 vendor gửi callback bổ sung chỉ ra một transaction còn kết quả mâu thuẫn. Không âm thầm sửa factsheet v3 rồi giả vờ v3 luôn đúng. Ghi bằng chứng, phân loại mức nguy hiểm, áp dụng containment nếu cần, tạo bản đính chính tới nhóm chịu ảnh hưởng theo chính sách và giữ mốc as-of của phiên bản trước.

### Thế nào là sửa sai tốt?

Một corrigendum ngắn nên:

- Nêu **thông tin trước đó cần cập nhật**.
- Nêu **kết luận mới đã xác minh** và phạm vi thay đổi.
- Nêu **người dùng cần làm gì** nếu khác với hướng dẫn trước.
- Ghi mốc và nơi xem thông tin hiện hành.
- Không đổ lỗi cá nhân hoặc đổ lỗi vendor khi chưa có bằng chứng.

Nếu thông điệp trước đã khiến khách hàng thực hiện hành động sai, cần đánh giá nghĩa vụ hỗ trợ/khắc phục, không chỉ sửa câu chữ.

## 18. Mẫu runbook YAML: đóng vòng thông báo

Đây là **khung ghi quyết định minh họa**, không phải cấu hình tự thực thi của một nền tảng incident management hoặc hệ thống gửi email. Các kênh bắt buộc, quyền phê duyệt, dữ liệu khách hàng và các hạn pháp lý phải theo policy thật.

```yaml
incident:
  id: "INC-EXAMPLE-2405"
  service: "checkout-platform"
  module: "DEVOPS_INCIDENT_MANAGEMENT"
  chapter: "Đóng sự cố"
  subject: "Hoàn tất thông báo cho các nhóm và kênh liên quan"
  phase: "closure-communications"
  timezone: "UTC"
  as_of: "2026-11-20T09:31:00Z"
  closure_decision: "PENDING_REQUIRED_GATES"
  incident_commander: "IC theo policy"
  communications_owner: "Communications Lead"

factsheet:
  version: "closure-v3"
  impact_onset: "2026-11-20T09:02:00Z..09:04:00Z (estimated)"
  core_recovery_window: "2026-11-20T09:24:00Z..09:26:00Z"
  service_state: "CORE_RECOVERED_NOT_FULLY_RESTORED"
  affected_journeys:
    - "Checkout production trong phạm vi đã xác minh"
  remaining_impact:
    - "Report có thể hoàn tất chậm"
    - "Một tập payment operations đang đối soát"
  active_mitigations:
    - "Recommendation path OFF"
    - "Report worker concurrency giới hạn"
  root_cause_status: "UNDER_INVESTIGATION_OR_FIX_NOT_YET_VERIFIED"
  customer_action: "Kiểm tra payment status trước khi retry"
  unknowns:
    - "Ảnh hưởng từ client không tới edge chưa định lượng"
  evidence_links:
    - "Link SLI người dùng, time range và region"
    - "Link reconciliation có phân quyền"
    - "Link MIT/RISK tracker"

approval:
  technical_validation: "Technical Lead + Data Owner references"
  ic_approval: "Cần phê duyệt state và scope"
  public_message_approval: "Communications policy"
  restricted_notice_approval: "Security/Legal khi thuộc trường hợp phải áp dụng"
  approved_version: "closure-v3"
  approved_at: "Timestamp sau khi người có quyền xác nhận"

channel_matrix:
  - id: "CH-incident"
    audience: "Incident Command"
    required: true
    owner: "IC/Scribe"
    channel: "Incident record và internal channel"
    message_version: "closure-v3-internal"
    min_evidence: "Decision link, timestamp và trạng thái residual"
    publish_status: "PENDING"
    verification_status: "PENDING"

  - id: "CH-ops"
    audience: "On-call next shift và service owners"
    required: true
    owner: "Operations Lead"
    channel: "Handoff và issue tracker"
    message_version: "closure-v3-ops"
    min_evidence: "Owner acknowledgment, alert và runbook links"
    publish_status: "PENDING"
    verification_status: "PENDING_ACKNOWLEDGMENT"

  - id: "CH-support"
    audience: "Customer Support"
    required: true
    owner: "Support Lead"
    channel: "Support bulletin và FAQ/macro"
    message_version: "closure-v3-support"
    min_evidence: "Macro revision, hướng dẫn payment pending và escalation"
    publish_status: "PENDING"
    verification_status: "PENDING"

  - id: "CH-public"
    audience: "Khách hàng theo incident status page"
    required: "Theo incident communications policy"
    owner: "Communications Lead"
    channel: "Service status page"
    message_version: "closure-v3-public"
    min_evidence: "Published URL, đúng trạng thái và timestamp"
    publish_status: "PENDING"
    verification_status: "PENDING"

  - id: "CH-targeted"
    audience: "Cohort khách hàng cần hành động riêng"
    required: "Theo phân tích impact/hợp đồng/policy"
    owner: "Customer Success"
    channel: "Email, portal hoặc kênh được phép"
    message_version: "closure-v3-targeted"
    min_evidence: "Cohort definition, send report, delivery exceptions"
    publish_status: "PENDING"
    verification_status: "PENDING_COVERAGE_CHECK"

  - id: "CH-leadership"
    audience: "Product/Business/Leadership"
    required: "Theo SEV và escalation policy"
    owner: "IC/Communications Lead"
    channel: "Internal summary"
    message_version: "closure-v3-leadership"
    min_evidence: "Tác động, residual risks, owners, next decision"
    publish_status: "PENDING"
    verification_status: "PENDING"

  - id: "CH-vendor"
    audience: "External provider support case nếu còn liên quan"
    required: "Khi có case/transaction/quota đang chờ"
    owner: "Vendor liaison"
    channel: "Provider support portal"
    message_version: "closure-v3-vendor"
    min_evidence: "Case ID, next action, response và internal DRI"
    publish_status: "PENDING"
    verification_status: "PENDING"

restricted_workflows:
  security_or_privacy:
    evaluate: "Theo chính sách, hợp đồng và yêu cầu pháp lý liên quan"
    owner: "Authorized Security/Privacy/Legal representative"
    public_disclosure: "Chỉ nội dung đã được thẩm quyền duyệt"

completion_rules:
  - "Các channel required có trạng thái và evidence phù hợp"
  - "Thông điệp kênh khác nhau không mâu thuẫn factsheet approved"
  - "Handoff bắt buộc đã được người nhận acknowledge"
  - "Thông báo khách hàng bắt buộc đã được phát đúng cohort"
  - "Ngoại lệ delivery có owner và kế hoạch xử lý"
  - "MIT/RISK/backlog được truyền đạt đúng mức phục hồi"
  - "Các nguồn nhạy cảm chỉ tồn tại trong hệ thống phân quyền"
  - "IC xác nhận communication gate trước closure theo policy"

failure_handling:
  - "Nếu publish lỗi, sửa kênh hoặc dùng phương án được duyệt"
  - "Nếu cohort sai, dừng phát và đánh giá an toàn thông tin"
  - "Nếu có dữ kiện muộn, cập nhật version và kênh cần sửa"
  - "Nếu tác động tái diễn, kích hoạt lại ứng cứu theo policy"

audit:
  final_snapshot_version: "Điền khi IC chốt"
  published_message_links: "Danh sách link theo kênh"
  sent_at: "Mốc gửi thực cho từng kênh"
  verified_at: "Mốc xem được hoặc acknowledge"
  remaining_delivery_exceptions: "Ghi số lượng, owner và trạng thái"
  follow_up_owner: "Communications Lead hoặc người nhận bàn giao"
  next_review: "Mốc theo policy/hạn residual work"
```

Trạng thái `PENDING` trong mẫu được giữ **có chủ đích** để không tạo cảm giác thông báo đã được gửi. Khi sử dụng thật, mỗi mục phải được cập nhật bằng bằng chứng phân phối; những kênh không bắt buộc phải ghi lý do `NOT_APPLICABLE` hoặc giá trị tương đương theo chính sách, không tự xóa khỏi ma trận khi không tiện.

## 19. Mã giả kiểm tra ma trận truyền thông

Đoạn Python dưới đây chỉ minh họa cách **phát hiện mục bắt buộc chưa hoàn tất**, không gửi thông báo, không truy cập thông tin khách hàng và không tự đóng sự cố.

```python
def review_communications(channels, incident):
    blockers = []
    warnings = []

    if not incident.get("ic_state_approved"):
        blockers.append("Incident state not approved for announcement")

    if not incident.get("factsheet_version"):
        blockers.append("No versioned closure factsheet")

    for ch in channels:
        if not ch.get("required"):
            continue

        channel_id = ch.get("id", "<unknown channel>")
        if not ch.get("owner"):
            blockers.append(f"{channel_id}: owner missing")
        if ch.get("message_version") != incident.get("factsheet_version"):
            # Production systems may use version suffixes per audience.
            warnings.append(f"{channel_id}: check version mapping")
        if not ch.get("approved"):
            blockers.append(f"{channel_id}: message not approved")
        if not ch.get("published"):
            blockers.append(f"{channel_id}: not published")
        if not ch.get("delivery_or_visibility_evidence"):
            blockers.append(f"{channel_id}: no delivery/visibility evidence")
        if ch.get("ack_required") and not ch.get("acknowledged"):
            blockers.append(f"{channel_id}: required acknowledgment missing")
        if ch.get("delivery_exceptions") and not ch.get("exception_owner"):
            blockers.append(f"{channel_id}: delivery exceptions have no owner")

    return {
        "ready_for_human_review": len(blockers) == 0,
        "blockers": blockers,
        "warnings": warnings,
    }
```

**Giới hạn:** trạng thái gửi từ provider có thể không phản ánh người dùng đã nhận/đọc; một số kênh không cung cấp delivery receipt; việc phân loại `required` phải theo policy và nghĩa vụ thực. Kết quả `ready_for_human_review=true` chỉ nói hồ sơ có vẻ đủ trường, **không chứng minh nội dung đúng, an toàn, đã đến đúng đối tượng hoặc đáp ứng pháp lý**. Quyết định closure cần người có thẩm quyền xem xét.

## 20. Những sai lầm thường gặp

| Sai lầm | Tác động | Cách phòng tránh |
|---|---|---|
| **Đóng ticket trước khi thông báo liên quan được cập nhật** | Status page/Support tiếp tục báo lỗi, khách hàng không biết trạng thái | Communication matrix có gate và owner |
| **Công bố “fully restored” khi chỉ core recovered** | Người dùng tin mọi chức năng đã bình thường dù queue/flag còn ảnh hưởng | Dùng factsheet và phân biệt trạng thái |
| **Mỗi nhóm tự soạn số liệu** | Timezone, phạm vi, số tác động mâu thuẫn | Snapshot/version chung, reviewer theo chuyên môn |
| **Lấy mốc publish làm mốc recovery** | Sai báo cáo thời gian phục hồi | Lưu hai timestamp riêng |
| **Email sent là đủ** | Bounce hoặc cohort thiếu không được xử lý | Delivery exceptions/visibility check theo kênh |
| **Yêu cầu mọi khách hàng xác nhận đã đọc** | Không khả thi và không cần thiết với public broadcast | Đặt minimum evidence đúng loại kênh |
| **Không cập nhật Support macro** | CS khuyên retry payment mù quáng hoặc báo ETA sai | Support Lead review và acknowledge |
| **Bỏ on-call handoff vì đã gửi internal summary** | Người trực không biết MIT/risk, gỡ flag nguy hiểm | Handoff cụ thể và acknowledgement |
| **Giải tán bridge vendor quá sớm** | Callback/quota/reconciliation còn mở không ai theo dõi | Internal vendor liaison giữ case và next action |
| **Thông báo tất cả đều “không có dữ liệu bị ảnh hưởng”** | Đối soát chưa xong, phát ngôn vượt bằng chứng | Nêu phần đang kiểm tra và phạm vi chắc chắn |
| **Gửi thông tin nhạy cảm ra kênh rộng** | Rò rỉ transaction, topology, dữ liệu cá nhân | Phân loại thông điệp theo quyền |
| **Ghi “Risk accepted” thiếu phê duyệt** | Nghiệp vụ/an toàn không có người chịu trách nhiệm | Authority, giới hạn, thời hạn và record chấp thuận |
| **Không biết status page và email khác phiên bản** | Người dùng nhận thông tin trái nhau | Versioned messages, amendment policy |
| **Đã có tin mới nhưng không sửa tin cũ gây hại** | Người dùng vẫn làm theo hướng dẫn nguy hiểm | Corrigendum có owner và đánh giá nghĩa vụ hỗ trợ |
| **Không có đường trả lời phản hồi sau closure** | Case muộn bị bỏ sót, sự cố tái phát không kích hoạt | Support/watch/escalation và reopen criteria |
| **Dùng closure notice thay postmortem** | Gán nguyên nhân chưa chắc hoặc bỏ qua học tập | Công bố trạng thái đã biết; review nguyên nhân riêng |

## 21. Bài tập tình huống

**Tình huống A — Status page xanh nhưng Support vẫn nói đang lỗi.** Checkout đã đạt điều kiện core recovery, Comms cập nhật status page, nhưng ca trực CS dùng macro cũ “dịch vụ gián đoạn, thử lại sau”.

*Gợi ý:* Communication gate chưa hoàn tất cho Support. Cần cập nhật macro/FAQ, xác minh người trực nhận phiên bản đúng và hướng dẫn xử lý pending. Không tự khẳng định tất cả đã được thông báo chỉ từ trạng thái status page.

**Tình huống B — Chưa rõ trạng thái thanh toán.** Đội muốn gửi “Mọi giao dịch đã hoạt động bình thường; bạn có thể thử lại mọi thanh toán thất bại” dù còn 40 payment operations chưa đối soát.

*Gợi ý:* Đó là hướng dẫn có thể gây duplicate. Cần Payment/Data owner xác minh giao dịch đã commit hay chưa, soạn hướng dẫn kiểm tra trạng thái trước khi retry, cập nhật Support và kênh khách hàng mục tiêu. Không tuyên bố dữ liệu an toàn khi chưa có bằng chứng.

**Tình huống C — Một tenant bị chặn do NAT.** SLI toàn hệ thống tốt, nhưng một tenant có 60% operation bị rate limit. Status page định “Resolved”.

*Gợi ý:* Phạm vi người dùng chưa được khôi phục đồng đều. Cần phân đoạn, xử lý tenant, thông báo có mục tiêu và trạng thái công bố phù hợp policy; không dùng trung bình toàn hệ thống để phủ nhận tác động rõ.

**Tình huống D — Gửi email theo cohort sai.** Danh sách khách hàng bị ảnh hưởng chứa một số account không thuộc phạm vi và một số account thuộc phạm vi chưa có địa chỉ hợp lệ.

*Gợi ý:* Không gửi toàn bộ bằng danh sách chưa xác minh. Kiểm tra phương pháp xác định cohort, quyền liên hệ, bảo mật, lỗi bounce; phối hợp Account/Support dùng kênh thay thế hợp lệ và lưu coverage theo policy.

**Tình huống E — Vendor case đã được đóng nhưng callback còn thiếu.** Ứng dụng đã phục hồi, vendor tự đóng case hỗ trợ; nhóm Payment vẫn cần xác minh callback muộn.

*Gợi ý:* Vendor liaison nội bộ phải giữ việc đối soát, yêu cầu mở lại/tạo case liên kết theo quy trình và có mốc follow-up. Không coi vendor closed là mọi transaction đã ổn.

**Tình huống F — On-call chưa nhận bàn giao.** Incident channel có thông báo đóng, nhưng người trực tiếp theo không biết Recommendation flag còn OFF và report queue vẫn bị giới hạn.

*Gợi ý:* Chưa có acknowledgement quan trọng. Gửi handoff vận hành có flag/config, guardrails, runbook, owner, mốc review và triggers; chỉ khi người nhận xác nhận mới coi ownership transferred.

**Tình huống G — Phát hiện dữ liệu muộn.** Sau khi status page báo `Resolved`, Data Owner phát hiện một nhóm hóa đơn chưa được phát hành dù queue depth bằng 0.

*Gợi ý:* Kiểm tra accepted–completed–DLQ/TTL, xác định có hại đang diễn ra không để kích hoạt ứng cứu; sửa factsheet, phát đính chính trên kênh liên quan, thông báo nhóm khách hàng bị ảnh hưởng theo nghĩa vụ. Đừng âm thầm sửa lịch sử công bố.

**Tình huống H — Lỗi bảo mật chưa được kết luận.** Cảnh báo xác thực biến mất, đội định viết “không có tài khoản nào bị truy cập trái phép”.

*Gợi ý:* Không được suy từ hết alert sang kết luận về dữ liệu. Bảo mật/Privacy/Legal cần đánh giá evidence và nghĩa vụ thông báo riêng; công bố trạng thái dịch vụ đúng mức đã xác minh, không khẳng định quá mức.

**Tình huống I — Múi giờ gây sai lệch.** Technical log báo recovery `09:24Z`, CS bulletin ghi “09:24 ICT”, status page ghi “16:24 UTC+7”.

*Gợi ý:* `09:24Z` tương ứng `16:24 UTC+7`, không phải `09:24 ICT`. Cần sửa bản CS, giữ audit, thông báo corrigendum nếu ảnh hưởng đến quyết định khách hàng. Sử dụng timestamp có offset.

**Tình huống J — Thông điệp nói “fix deployed”, thực tế mới merged.** PR fix retry đã qua code review nhưng traffic production vẫn đang chạy bản rollback. Leadership summary ghi “root cause fixed”.

*Gợi ý:* Phân biệt core recovered via rollback với candidate fix. Sửa factsheet và các thông báo cần thiết, gắn owner rollout, acceptance và mốc review. Không tự nâng trạng thái để tạo ấn tượng đã hoàn thành.

## 22. Checklist xác nhận kênh trước khi đóng sự cố

**Sự thật và phê duyệt**

- [ ] IC/Technical/Data owners đã xác nhận trạng thái phục hồi, phạm vi và các ngoại lệ trọng yếu.
- [ ] Factsheet có incident ID, version, `as_of`, timezone, nguồn bằng chứng và mức chắc chắn.
- [ ] Không trộn `mitigated`, `core recovered`, `fully restored` và `fix verified`.
- [ ] Mỗi nội dung được phê duyệt theo role/policy; Security/Legal/Privacy được tham vấn khi cần.
- [ ] Thông điệp không đưa thông tin nhạy cảm vượt quyền hoặc kết luận chưa đủ evidence.

**Đối tượng và kênh**

- [ ] Ma trận audience–channel–owner–required–evidence đã có và phản ánh đúng blast radius.
- [ ] Status page/components được cập nhật với đúng trạng thái, lịch sử và thông báo hiển thị.
- [ ] Customer Support macro/FAQ, hướng dẫn pending/retry và escalation đã được cập nhật.
- [ ] Cohort khách hàng có nghĩa vụ nhận tin được xác minh, lỗi gửi/coverage có owner và phương án.
- [ ] Ca trực/Service Owners đã nhận handoff MIT, RISK, alert và runbook; acknowledgment bắt buộc có bằng chứng.
- [ ] Product/Leadership/Business và vendor nhận thông tin nếu cần theo policy và case đang mở.
- [ ] Các thông điệp trên các kênh khác nhau **nhất quán về kết quả**, dù mức chi tiết khác.

**Phân phối và xác minh**

- [ ] Phân biệt drafted/approved/sent/published/delivered/acknowledged; không tự suy người đọc đã hiểu.
- [ ] Lưu timestamp phát hành và link/message ID phù hợp; không lấy publish time làm recovery time.
- [ ] Kiểm tra lỗi publish, email bounce, mailing list sai, tin cũ hoặc alert kênh hỗ trợ chưa cập nhật.
- [ ] Các kênh required có bằng chứng hoàn tất tương ứng; Pending có owner và lộ trình rõ.
- [ ] Có quy trình đính chính/versioning khi dữ liệu hoặc phạm vi thay đổi sau closure.

**Phần còn tồn và đóng điều phối**

- [ ] Workaround, backlog, giao dịch chưa rõ và rủi ro còn lại được diễn đạt đúng theo từng audience.
- [ ] Người dùng biết cần/không cần hành động gì và kênh hỗ trợ chính thức ở đâu.
- [ ] Residual follow-up có DRI, review date, acceptance và ngưỡng escalation.
- [ ] Trạng thái closure thực được IC/người được ủy quyền chấp thuận; communication gate chỉ là một phần của closure.
- [ ] Có người theo dõi phản hồi sau thông báo và điều kiện mở lại/khởi động sự cố khi tái phát.
- [ ] Postmortem không đổ lỗi, cập nhật runbook và diễn tập đã được giao owner theo quy trình.

## Ghi nhớ

**Hoàn tất thông báo không phải gửi một tin cuối rồi đóng kênh ứng cứu.** Đó là xác nhận rằng **đúng sự thật đã đến đúng đối tượng, qua đúng kênh, ở đúng mức bảo mật và với bằng chứng phù hợp**; đồng thời những người phải hành động đã nhận trách nhiệm. Một status page xanh không thay việc cập nhật Customer Support; một email `Sent` không chứng minh người nhận đã được phục vụ; một câu `Resolved` không xóa backlog, giao dịch pending hoặc biện pháp tạm thời.

Trong Incident Command, hãy bắt đầu từ **closure factsheet được phê duyệt**, lập **ma trận audience–channel–owner–completion evidence**, phát hành phiên bản nhất quán, kiểm tra phân phối và xử lý ngoại lệ. Khi có bằng chứng muộn, cập nhật có kiểm soát thay vì sửa lặng lẽ. Những thông báo minh bạch này giúp người dùng hành động an toàn, đội trực tiếp quản lý rủi ro còn lại và tổ chức chuyển sang postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó với một hồ sơ đáng tin cậy.
