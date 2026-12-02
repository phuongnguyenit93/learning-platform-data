# Đánh giá rollback so với sửa tiếp trên phiên bản đang chạy

Một bản phát hành mới của hệ thống thanh toán được đưa lên production. Mười phút sau, tỷ lệ giao dịch không hoàn tất tăng mạnh. Technical lead đề nghị **rollback** về phiên bản trước vì đó là con đường đã thực hiện nhiều lần. Kỹ sư phụ trách bản phát hành cho rằng chỉ cần đổi một nhánh xử lý và phát hành **hotfix**; bản cũ hiện không đọc được một loại dữ liệu vừa xuất hiện. Trong khi hai bên tranh luận, khách hàng tiếp tục gặp lỗi và một số giao dịch có trạng thái chưa rõ.

Quyết định tốt không thể dựa vào khẩu hiệu “luôn rollback” hoặc “cứ sửa tiếp cho nhanh”. **Rollback** có thể là biện pháp giảm thiểu nhanh, ít rủi ro nhất nếu trạng thái cũ vẫn tương thích. Nhưng rollback cũng có thể làm mất dữ liệu, khởi động lại tác vụ gây side effect hoặc khiến ứng dụng không đọc được schema mới. Ngược lại, **sửa tiếp trên phiên bản đang chạy** có thể bảo vệ được trạng thái dữ liệu hiện tại, nhưng việc viết và triển khai bản vá chưa đủ kiểm thử giữa incident có thể mở ra một chuỗi lỗi mới.

Trong chương **Ứng phó thay đổi** của module **DEVOPS_INCIDENT_MANAGEMENT**, bài này xây dựng phương pháp đánh giá hai hướng hành động theo tác động thực với người dùng, tính khả thi kỹ thuật, khả năng đảo ngược, bảo vệ dữ liệu, bằng chứng có sẵn và thời hạn giảm hại. Cách quyết định gắn với phát hiện, phân cấp SEV, Incident Command, điều tra, mitigation, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập.

> **Nguyên tắc:** Chọn con đường **giảm tác động nhanh nhất trong số các phương án đủ an toàn và có thể kiểm chứng**, chứ không chọn phương án nghe quen thuộc nhất. Đừng dùng uptime để đánh đổi tính đúng đắn của dữ liệu, cũng đừng đợi root cause hoàn chỉnh nếu đã có mitigation an toàn.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Định nghĩa chính xác rollback, revert, fix-forward, roll-forward, hotfix, configuration mitigation, feature flag và in-place patch.
2. Giải thích sự khác biệt giữa **khôi phục trạng thái phục vụ** với **quay lại một artifact cũ**, đặc biệt khi dữ liệu và phụ thuộc đã thay đổi.
3. Đặt câu hỏi đúng về **schema, dữ liệu đã ghi, API contracts, queue, cache, session, provider, IAM, hạ tầng và tác vụ nền** trước rollback.
4. So sánh các phương án theo **thời gian đạt hiệu quả, rủi ro hành động, phạm vi ảnh hưởng, tính đảo ngược, nguồn lực, độ tin cậy và mức tác động tiếp diễn nếu chờ**.
5. Thiết kế phương án sửa tiếp trên phiên bản hiện tại mà không biến production thành môi trường thử nghiệm không kiểm soát.
6. Phân vai IC, technical lead, release engineer, data owner, subject matter expert và communications lead; ghi quyết định và điều kiện dừng.
7. Xác minh khôi phục ở mức **người dùng và dữ liệu**, không chỉ pipeline hoặc Pod Ready.
8. Vận dụng decision tree, runbook, các tình huống và bài diễn tập để ra quyết định khi thông tin chưa đầy đủ.

## 2. Thuật ngữ và bản chất của các chiến lược

| Khái niệm | Định nghĩa vận hành | Ví dụ | Hiểu nhầm cần tránh |
|---|---|---|---|
| **Rollback application** | Triển khai lại artifact/phiên bản ứng dụng trước đó được chọn | Từ checkout v2.8 về v2.7 | Không có nghĩa dữ liệu tự quay về trạng thái v2.7 |
| **Revert code** | Hoàn tác thay đổi trong mã nguồn, thường bằng commit mới, rồi build/deploy lại | Revert commit đổi timeout | Chưa chắc là rollback artifact đang chạy |
| **Revert configuration** | Áp lại revision cấu hình trước, theo cơ chế và quyền của hệ thống | Timeout 1s trở lại 5s | Cache và cấu hình runtime có thể chưa đổi ngay |
| **Fix-forward / roll-forward** | Giữ hướng tiến hóa hiện tại, sửa lỗi bằng một bản thay đổi mới và triển khai tiếp | Checkout v2.8.1 sửa lỗi trong v2.8 | Không mặc nhiên an toàn vì “chỉ đổi một dòng” |
| **Hotfix** | Bản sửa được ưu tiên triển khai khẩn, vẫn cần kiểm tra và truy vết | Patch điều kiện xác nhận giao dịch | Không đồng nghĩa sửa trực tiếp production không có audit |
| **In-place patch** | Sửa trực tiếp tiến trình, host hoặc dữ liệu đang chạy thay vì phát hành artifact được quản lý | Sửa tay file config trong container | Có thể tạo drift, bị controller ghi đè và khó tái tạo |
| **Feature flag mitigation** | Tắt/bật một nhánh hành vi để giới hạn lỗi, không nhất thiết đổi artifact | Tắt flow xác nhận mới | Side effect trước lúc tắt vẫn còn |
| **Traffic shift / degrade** | Chuyển lưu lượng hoặc tạm hạ chức năng để bảo vệ luồng quan trọng | Chỉ đọc, rate limit, chuyển sang pool khỏe | Có thể đổi traffic mix, capacity và nghĩa vụ với người dùng |
| **Permanent fix** | Sửa lâu dài cơ chế/điều kiện góp phần, có test và phòng vệ | Kiểm thử tính đúng transaction state, thêm guardrail rollout | Không bắt buộc hoàn thành trước khi incident được mitigated |

“**Sửa tiếp trên phiên bản đang chạy**” trong bài này chủ yếu nghĩa là **phát hành một sửa đổi có kiểm soát trên nền phiên bản hiện tại** (*fix-forward*), có mã nguồn, artifact, kiểm thử, quyền và đường hoàn tác rõ. Đó **không phải** khuyến nghị SSH vào production sửa file hoặc dữ liệu trực tiếp. Trong một số hạ tầng đặc biệt có quy trình live patch an toàn, cần áp dụng chính sách và kiểm chứng riêng.

### 2.1. Rollback không phải cỗ máy quay ngược thời gian

Một bản release v2 có thể đã:

- Ghi bản ghi theo schema mới.
- Tạo message mà consumer v1 không hiểu.
- Gửi email, webhook, SMS hoặc lệnh thanh toán ra bên ngoài.
- Ghi một định dạng cache/session mới.
- Bật flag ở control plane và cập nhật policy.
- Chạy migration hoặc backfill không thể đảo ngược thông tin.

Triển khai v1 **không thể tự xóa các side effect đó**. Rollback phần mềm chỉ đổi mã chạy; xử lý hậu quả dữ liệu có thể cần bước khác, do người có thẩm quyền sở hữu.

### 2.2. Fix-forward không phải luôn nhanh hơn

Một bản vá tưởng như nhỏ có thể phải trải qua:

1. Tái hiện lỗi trên nhánh code hiện tại.
2. Sửa và review.
3. Chạy các bài test quan trọng và build artifact.
4. Kiểm tra tương thích dữ liệu, bảo mật và dependency.
5. Canary và theo dõi SLI.
6. Promotion vào các vùng, cùng điều kiện dừng.
7. Xác minh lại backlog và trạng thái giao dịch.

Nếu rollback đã diễn tập tốt, quãng thời gian để đạt phục hồi có thể ngắn hơn nhiều. Ngược lại, nếu rollback sẽ phá tương thích dữ liệu, **thời gian nhanh trên giấy không còn là phương án chấp nhận được**.

## 3. Mục tiêu chính: mitigation, restoration và permanent repair

Cần phân biệt ba kết quả:

| Kết quả | Câu hỏi cần trả lời | Bằng chứng điển hình |
|---|---|---|
| **Mitigation** | Người dùng đã bớt chịu tác động hoặc nguy cơ được giới hạn đáng kể? | Lỗi giảm, tắt một flow nguy hiểm, dừng rollout, hạn chế ghi |
| **Restoration** | Hành trình quan trọng có hoạt động đúng, đủ ổn định trong phạm vi công bố? | SLI, synthetic/end-to-end, data integrity, lượng traffic và backlog |
| **Permanent repair** | Cơ chế lỗi và điều kiện góp phần đã được sửa, có kiểm chứng chống tái diễn? | Test, guardrail, code fix, rollout an toàn, action item validated |

Rollback có thể giúp đạt *mitigation/restoration* mà **không** giải quyết nguyên nhân gốc. Fix-forward cũng có thể chỉ là mitigation tạm, ví dụ tắt một tính năng rủi ro rồi bổ sung sửa lâu dài sau. Không nên dùng từ “đã sửa xong” nếu còn dữ liệu chưa đối soát, nhóm người dùng chưa được kiểm tra hoặc bản vá chỉ khắc phục một triệu chứng.

**Thứ tự ưu tiên trong incident:** bảo vệ người dùng và tính đúng dữ liệu → giảm tác động → xác minh khôi phục → xử lý hậu quả tồn → nghiên cứu root cause và sửa lâu dài. Một số bước có thể chạy song song; không cần đợi toàn bộ postmortem mới khôi phục.

## 4. Đầu vào quyết định: tác động, SEV và chi phí chờ đợi

Trước khi tranh luận rollback hay fix-forward, technical lead và IC phải thống nhất **dịch vụ đang hỏng thế nào**.

| Đầu vào | Câu hỏi thực tế |
|---|---|
| **Hành trình người dùng** | Đăng nhập, thanh toán, tạo đơn, tra cứu hay xử lý batch nào thất bại? |
| **Phạm vi** | Vùng, tenant, cohort, phiên bản, loại thiết bị hay nhà cung cấp nào bị ảnh hưởng? |
| **Tác động định lượng** | Tỷ lệ good/bad, lượng giao dịch, độ trễ, số ticket, giá trị nghiệp vụ và xu hướng? |
| **Tác động định tính** | Dữ liệu sai, giao dịch trùng, vi phạm nghĩa vụ, mất niềm tin, an toàn hay bảo mật? |
| **Thời điểm** | Impact start, detected, declared và tốc độ lan rộng? |
| **SEV** | Mức điều phối và huy động nào theo quy trình tổ chức? Có cần leo thang? |
| **SLI/SLO** | Chỉ số nào gần trải nghiệm người dùng? Burn rate có ý nghĩa với cửa sổ đo và traffic này không? |
| **Workaround hiện có** | Dừng flow nguy hiểm, chỉ đọc, tắt flag hoặc degrade có giữ được chức năng cốt lõi không? |

**Không chờ xác định root cause mới khai báo incident hoặc dừng promotion có nguy cơ lan rộng.** Phân cấp SEV ban đầu dựa trên tác động/rủi ro và có thể thay đổi khi thông tin tốt hơn.

### 4.1. Ví dụ tính chi phí của việc chờ

Giả sử hệ thống nhận 2.000 giao dịch **hợp lệ** mỗi phút, tỷ lệ lỗi hiện tại 12%, mức bình thường 0,2%. Nếu điều kiện tải và tỷ lệ giữ nguyên trong 10 phút, số giao dịch lỗi **vượt nền bình thường** xấp xỉ:

\[
2\,000\ \text{giao dịch/phút}\times(12\%-0{,}2\%)\times10\ \text{phút}
=2\,360\ \text{giao dịch}.
\]

Đây chỉ là **ước lượng để nhìn chi phí chờ**, không phải dự báo chính xác hay bằng chứng có 2.360 khách hàng khác nhau: cùng khách hàng có thể retry nhiều lần, traffic và mức lỗi thay đổi, và cần kiểm tra cách đo eligible transaction. Nếu lỗi có nguy cơ ghi trùng tiền, mức thiệt hại không thể chỉ tính bằng số response thất bại.

**Câu hỏi của IC:** “Thông tin nào nếu có trong vài phút sẽ thay đổi quyết định? Nếu không có, chúng ta có thể bắt đầu một mitigation an toàn nào ngay không?”

## 5. Phân biệt bốn loại bằng chứng

Đội trực thường nói “chưa đủ bằng chứng”, nhưng cần phân biệt bằng chứng cho mục đích nào:

1. **Bằng chứng tác động:** SLI giao dịch, synthetic checks, phản hồi support hoặc dữ liệu nghiệp vụ đủ để triage/SEV.
2. **Bằng chứng chẩn đoán:** trace, change marker, diff, config revision và provider status giúp hình thành giả thuyết.
3. **Bằng chứng an toàn hành động:** backward compatibility, phạm vi ảnh hưởng, đường hoàn tác, nguồn ghi dữ liệu, quyền và điểm dừng.
4. **Bằng chứng khôi phục:** hành trình end-to-end, SLI theo cohort, traffic, kiểm tra dữ liệu và khoảng quan sát thích hợp.

Tình huống lỗi ngay sau deployment là **gợi ý về nguyên nhân**, không tự động chứng minh rollback an toàn. Một rollback thành công trên pipeline là **bằng chứng thao tác hoàn tất**, không tự động chứng minh người dùng đã phục hồi.

### 5.1. Ngưỡng bằng chứng thay đổi theo rủi ro hành động

| Phương án | Có thể bắt đầu với | Bắt buộc kiểm chứng thêm |
|---|---|---|
| Dừng mở rộng rollout | Impact/canary guardrail đáng tin và quyền phù hợp | Promotion thực sự dừng, cohort hiện tại còn chịu lỗi không |
| Tắt feature flag không có side effect | Triệu chứng gắn cohort, flag có đường tắt an toàn | Scope, config effective, hành trình sau flag-off |
| Rollback bản ứng dụng tương thích | Có dấu hiệu release gây suy giảm, artifact cũ sẵn sàng | Schema/API/event/cache compatibility, capacity và test thực |
| Hotfix sửa một lỗi rõ | Có cơ chế được chứng cứ hỗ trợ, test đại diện | Review, test, canary, rủi ro regression và fallback |
| Failover/restore có ghi dữ liệu | Tác động lớn, vùng chính không đáp ứng | Fencing, replication, nguồn ghi, RPO, tính toàn vẹn, quyền |
| Replay giao dịch pending | Không được chỉ dựa vào timeout | Trạng thái có thẩm quyền, idempotency, chống tác dụng phụ trùng |

Ngưỡng không nhất thiết đo bằng số lượng log. Một phép kiểm tra tương thích schema đáng tin có thể quan trọng hơn hàng nghìn dòng log khi lựa chọn rollback.

## 6. Cây quyết định rollback so với fix-forward

~~~mermaid
flowchart TD
    A["Phát hiện suy giảm và đánh giá SEV/tác động"] --> B["Dừng mở rộng thay đổi rủi ro, phân vai IC/technical"]
    B --> C{"Có mitigation an toàn không cần đổi artifact?"}
    C -- "Có" --> D["Flag-off, hạn chế tải, read-only hoặc routing có kiểm soát"]
    C -- "Không / chưa đủ" --> E["Đánh giá rollback và fix-forward song song"]
    D --> E
    E --> F{"Phiên bản trước tương thích dữ liệu, API, state và phụ thuộc?"}
    F -- "Có" --> G{"Rollback đạt mục tiêu sớm với rủi ro chấp nhận được?"}
    G -- "Có" --> H["Rollback có kiểm soát; giữ artifact và bằng chứng"]
    G -- "Không" --> I["So sánh hotfix/roll-forward hoặc phương án degrade"]
    F -- "Không / chưa đủ" --> I
    I --> J{"Bản vá có cơ chế rõ, test đủ, rollout/stop an toàn?"}
    J -- "Có" --> K["Fix-forward canary; kiểm tra theo cohort"]
    J -- "Không" --> L["Bảo vệ dữ liệu, suy giảm có kiểm soát; leo thang SME"]
    H --> M["Xác minh runtime, SLI, traffic, hành trình và dữ liệu"]
    K --> M
    L --> M
    M --> N{"Tác động đã giảm và phục vụ an toàn?"}
    N -- "Không" --> E
    N -- "Có" --> O["Công bố restored đúng phạm vi, bàn giao tồn đọng"]
    O --> P["Postmortem, fix lâu dài, guardrail và diễn tập"]
~~~

Sơ đồ nhấn mạnh **quyết định có thể quay lại khi xuất hiện bằng chứng mới**. Nó không buộc chọn duy nhất một phương án: đội có thể tắt flag để giảm hại ngay, sau đó rollback code cho phần còn lại, hoặc fix-forward trong một subsystem trong khi giữ hệ thống khác ở phiên bản ổn định.

### 6.1. Hai câu hỏi quyết định đầu tiên

**Có phương án giảm hại ít rủi ro hơn cả rollback và hotfix không?** Ví dụ dừng promotion, tắt tính năng phụ, cô lập một tenant, chuyển sang chỉ đọc hoặc hạ tải có kiểm soát. Những phương án này thường giảm áp lực thời gian và tạo khoảng trống để đánh giá dữ liệu.

**Trạng thái cũ có còn “đúng” không?** Nếu schema đã đổi, event format đã mới, dữ liệu đã chuyển trạng thái hoặc đối tác đã nâng protocol, việc chạy lại binary cũ có thể gây lỗi mới. Đây là rào chắn bắt buộc trước khi coi rollback là lựa chọn mặc định.

## 7. Bảng so sánh đa chiều giữa hai lựa chọn

| Tiêu chí | Rollback | Fix-forward |
|---|---|---|
| **Thời gian bắt đầu** | Thường nhanh nếu artifact cũ sẵn, runbook được thử | Có thể chậm hơn vì phải sửa/build/test/review |
| **Độ tin cậy mã** | Bản cũ từng chạy tốt trong một số điều kiện | Bản vá mới chưa có nhiều dữ liệu sản xuất |
| **Tính tương thích state** | Có rủi ro nếu dữ liệu, schema hoặc API đã tiến hóa | Có thể giữ định dạng hiện hành, nhưng bản vá vẫn có rủi ro |
| **Phạm vi thay đổi** | Hoàn tác cả release, có thể mất những cải tiến khác | Có thể chỉ sửa logic lỗi; nhưng diff nhỏ không bảo đảm blast radius nhỏ |
| **Tác dụng phụ đã xảy ra** | Không tự hoàn tác dữ liệu, giao dịch và thông điệp đã gửi | Cũng không tự sửa dữ liệu cũ; cần reconciliation |
| **Rollback path từ phương án** | Có thể rollback tiếp tới bản ổn định, nếu vẫn tương thích | Cần đường đảo ngược hotfix, flag hoặc cách suy giảm |
| **Năng lực nhân sự** | Đòi người biết pipeline, version và data compatibility | Đòi SME code, reviewer, test và người vận hành |
| **Khả năng chứng minh hiệu quả** | So sánh SLI trước/sau và cohort cũ/mới | Kiểm chứng bằng test, canary và quan sát cùng SLI |
| **Nguy cơ đổi nguyên nhân** | Rollback có thể ảnh hưởng phụ thuộc/version khác | Fix có thể tạo bug mới trong lúc production chịu áp lực |
| **Mục tiêu cuối** | Khôi phục phục vụ mà không phá dữ liệu | Khôi phục phục vụ và có thể đồng thời sửa một cơ chế |

Không có cột nào luôn thắng. Phương án được chọn phụ thuộc **bằng chứng, rủi ro và thời gian** của đúng hệ thống, đúng thời điểm.

### 7.1. Khung so sánh có điều kiện

Có thể ghi:

| Câu hỏi | Rollback về vN-1 | Fix-forward lên vN+1 |
|---|---|---|
| ETA đạt mức phục vụ có thể kiểm chứng? | Có căn cứ từ runbook/test hay chỉ phỏng đoán? | Có test/build/review/canary trong khoảng thời gian nào? |
| Rủi ro dữ liệu xấu nhất? | Schema/read compatibility, pending transactions, events | Bản vá ghi dữ liệu ra sao, có tạo side effects mới không? |
| Nếu không hiệu quả? | Phương án khác, có giữ trạng thái ổn định được không? | Dừng canary, flag-off, artifact cũ còn dùng được không? |
| Phạm vi thay đổi? | Toàn release hay chỉ một component? | Bao nhiêu service/vùng/cohort phải thay? |
| Tín hiệu quyết định? | SLI người dùng, traffic, cache, queue, data integrity | Những tín hiệu trên và regression test tập trung |
| Quyền và nguồn lực? | Release owner, Data Owner, technical lead | Code SME, reviewer, release authority, on-call |

Các giá trị “ETA 10 phút” phải tách **thời gian chạy pipeline** khỏi **thời gian để chức năng thật phục vụ và được kiểm chứng**.

## 8. Dữ liệu và schema: điểm có thể làm rollback không an toàn

Một trong những câu hỏi quan trọng nhất là: **“Phiên bản cũ còn hiểu dữ liệu đã được phiên bản mới tạo ra không?”**

### 8.1. Các mẫu không tương thích

| Thay đổi ở vN | Rủi ro khi rollback về vN-1 |
|---|---|
| Thêm enum value mới | Code cũ có thể từ chối hoặc xử lý sai giá trị mới |
| Chuyển từ string sang object lồng nhau | Reader cũ parse sai hoặc bỏ trường quan trọng |
| Xóa/đổi tên cột | Query cũ lỗi hoặc truy cập dữ liệu thiếu |
| Backfill dữ liệu chưa hoàn tất | Cả hai phiên bản có thể thấy tập dữ liệu không nhất quán |
| Chuyển khóa định danh hoặc phân vùng | Code cũ không tìm đúng record |
| Consumer mới ack message theo quy tắc khác | Consumer cũ có thể replay/ghi trùng |
| Thay đổi quy tắc tính tiền | Đơn phát sinh ở vN có thể sai nếu vN-1 xử lý tiếp |
| Secret hoặc token rotation | Version cũ có thể dùng reference/quyền đã hết hiệu lực |

**Không mặc định một migration thành công nghĩa là rollback được.** Ngay cả khi SQL downgrade tồn tại, nó có thể làm mất thông tin không thể tái tạo.

### 8.2. Expand–migrate–contract

Đối với thay đổi schema dài hạn, một cách thiết kế hỗ trợ rollback là:

1. **Expand:** mở rộng schema theo hướng tương thích ngược.
2. **Dual compatibility:** code mới và cũ có thể đọc/ghi dữ liệu trong cửa sổ chuyển tiếp theo thiết kế.
3. **Migrate/backfill:** chuyển dần dữ liệu, đo tình trạng và xử lý ngoại lệ.
4. **Switch behavior:** chuyển luồng đọc/ghi với feature flag hoặc version gate.
5. **Contract:** chỉ xóa cấu trúc cũ sau khi chắc không còn dependency.

Không phải hệ thống nào cũng có thể áp dụng đúng mô hình này, nhưng tư tưởng là **chừa đường an toàn để chạy mixed versions** và kiểm thử đường đảo ngược trước production.

### 8.3. Mẫu câu hỏi compatibility trước thao tác

~~~text
Rollback safety check — application vN -> vN-1

1. Runtime: vN-1 artifact còn sẵn và được xác minh digest?
2. Schema: migrations kể từ vN-1 có tương thích đọc/ghi không?
3. Data: có giá trị mới, format mới, state mới được ghi không?
4. API: mobile/client/producer mới có gọi những endpoint không còn ở vN-1?
5. Events: message vN có được consumer vN-1 đọc an toàn không?
6. Cache/session: format, TTL, invalidation và user sessions có tương thích?
7. Secrets/IAM: identity, key, token và credential reference còn hợp lệ?
8. Infra: DNS/routing, database, queue, deployment manifest còn phù hợp?
9. Side effects: pending transaction, email/webhook, external payments?
10. Validation: end-to-end test và số liệu nào chứng minh restored?
11. Failure plan: nếu rollback lỗi, có thể dừng và chuyển phương án nào?
12. Authority: ai phê duyệt những bước dữ liệu/production rủi ro?
~~~

Nếu một điều kiện **có thể phá dữ liệu** chưa được làm rõ, không biến sự thiếu chắc chắn thành “chắc là không sao”. Có thể thu thông tin ngắn, chọn phương án suy giảm an toàn hoặc yêu cầu Data Owner tham gia.

## 9. API, phiên bản client và các phụ thuộc liên dịch vụ

Rollback một backend không tự rollback những client đang được dùng:

- Mobile app đã phát hành có thể gọi endpoint chỉ có trong bản mới.
- Producer của queue có thể tạo message mà consumer cũ không hiểu.
- Một microservice khác đã chuyển sang API mới và không tương thích với bản cũ.
- Proxy/ingress/mesh policy đã đổi và vẫn áp dụng cho backend cũ.
- JWT claims, service identity hoặc secret rotation có thể khiến bản cũ từ chối.
- Có thể vẫn có session/cache được tạo bằng định dạng mới.

### 9.1. Compatibility matrix minh họa

| Thành phần | Trạng thái hiện tại | Quay checkout về v2.7 | Cần làm trước |
|---|---|---|---|
| Web client | v4.1 | Tương thích nếu API cũ vẫn hỗ trợ field tùy chọn | Smoke test hành trình |
| Mobile client | v5.0 đã phát hành rộng | Có thể dùng endpoint v2.8-only | Kiểm tra hoặc bật fallback |
| Order DB | Schema 21, có enum mới | v2.7 chưa hỗ trợ enum | Không rollback nếu chưa bảo đảm đọc/ghi đúng |
| Payment adapter | v3.3 | Giao diện cơ bản tương thích | Kiểm tra pending/idempotency |
| Queue | Message format 4 | Consumer v2.7 chỉ hiểu format 3 | Cần adapter hoặc giữ consumer mới |
| Feature flags | Có nhánh checkout mới | Có thể tắt nhánh nếu không phá trạng thái | Xác nhận flag effective |

Bảng chỉ là ví dụ. **Chỉ một incompatibility quan trọng cũng có thể khiến rollback toàn bộ không phù hợp**, dù các thành phần còn lại đều ổn.

### 9.2. Rollback từng service có thể tạo phiên bản hỗn hợp mới

Trong microservices, một incident có thể nặng thêm khi nhóm đồng loạt rollback nhiều service. Để tránh điều này, cần có:

- Ma trận dependency và contract.
- Thứ tự deploy/rollback theo producer–consumer hoặc server–client.
- Bài kiểm thử với **mixed versions**, không chỉ từng service đơn lẻ.
- Điều kiện fallback khi một phiên bản không tương thích.
- Theo dõi SLI và dữ liệu theo phiên bản để đánh giá mỗi bước.

Thao tác “quay tất cả về hôm qua” nghe đơn giản nhưng thường không xác định được trạng thái dữ liệu và phụ thuộc đã tiến hóa.

## 10. Giao dịch và hệ thống bất đồng bộ: không replay mù quáng

Ví dụ checkout gọi payment provider. Client timeout sau 2 giây; provider có thể đã xử lý giao dịch ở giây thứ ba. Sau rollback, hàng đợi nội bộ có 500 giao dịch ở trạng thái chưa rõ.

**Không suy ra “timeout = thanh toán thất bại”.** Replay tất cả có thể trừ tiền hai lần hoặc tạo đơn trùng.

Quy trình bảo vệ cần:

1. Nhận diện giao dịch bằng **business transaction ID/idempotency key**, không dựa vào mỗi request ID.
2. Xác định **nguồn trạng thái có thẩm quyền**: provider ledger, payment record hoặc hệ thống được chính sách chỉ định.
3. Phân loại success, failed, pending, unknown và trạng thái mâu thuẫn.
4. Chỉ retry/replay những trường hợp được quy tắc idempotency và workflow cho phép.
5. Giữ audit cho mọi đối soát, sửa dữ liệu và thông báo khách hàng.
6. Không xóa DLQ hoặc purge message để làm dashboard “sạch”.

### 10.1. Rollback có thể làm backlog tăng

Nếu consumer mới đã tạo message format 4 mà consumer cũ chỉ hiểu format 3, rollback consumer về v2.7 có thể khiến toàn bộ queue dồn lại. Có thể phải:

- Giữ consumer mới nhưng tắt nhánh gây hại.
- Roll-forward adapter tương thích cả hai format.
- Tạm dừng intake hoặc drain tới checkpoint.
- Cô lập DLQ và xử lý dần dưới kiểm soát.

Chọn phương án phụ thuộc tính đúng dữ liệu, thứ tự message, thời hạn nghiệp vụ và năng lực xử lý backlog.

## 11. Cấu hình, feature flag và rollback không đổi artifact

Một lựa chọn thứ ba thường hữu ích là **giảm thiểu ở lớp cấu hình/hành vi**, không cần chọn ngay giữa hai version code.

| Phương án | Lợi ích | Giới hạn |
|---|---|---|
| **Flag-off** | Có thể cô lập nhánh lỗi nhanh, không build lại | Side effect đã ghi không bị xóa; targeting/TTL có thể trễ |
| **Revert config** | Trở về tham số đã từng chạy ổn định | Thứ tự ưu tiên config, cache/reload, giá trị cũ có thể không phù hợp tải hiện tại |
| **Rate limit/load shedding** | Bảo vệ phụ thuộc đang bão hòa | Từ chối yêu cầu hợp lệ; cần ưu tiên luồng quan trọng |
| **Read-only mode** | Hạn chế ghi sai dữ liệu trong lúc điều tra | Gián đoạn chức năng ghi, cần hướng dẫn người dùng |
| **Traffic shift** | Tránh một vùng/instance hỏng | Năng lực vùng đích, dữ liệu/replication và DNS/TTL |
| **Pause rollout** | Ngăn ảnh hưởng lan thêm | Không loại bỏ bản lỗi đã chạy và lưu lượng hiện tại |

### 11.1. Vì sao phải đo thời điểm có hiệu lực?

Một người tắt flag lúc 10:05 nhưng SDK client cache trong 10 phút. Nếu lỗi chưa giảm lúc 10:07, không thể tự kết luận flag-off vô ích. Kiểm tra **effective revision theo instance/cohort, TTL, exposure và SLI** trước khi làm bước khác.

Ngược lại, nếu flag-off áp dụng ngay mà lỗi vẫn cao, cần xem lại giả thuyết hoặc có cơ chế lỗi khác. Không nhấn bật/tắt liên tục chỉ để thấy chỉ số đổi.

### 11.2. Mitigation nhanh không có nghĩa được bỏ qua kiểm soát

Một flag có thể tác động tới việc tính tiền, cấp quyền hoặc commit dữ liệu. Tắt flag có thể bỏ qua kiểm soát quan trọng hoặc làm sai trạng thái. Cần biết chức năng và side effects thực sự, không mặc định “feature flag là an toàn”.

## 12. Hạ tầng và IaC: rollback trạng thái mong muốn khác khôi phục trạng thái thực

Khi sự cố liên quan network, IAM, routing, cluster hoặc database resource, “rollback” không nhất thiết là deploy binary cũ:

~~~text
IaC commit/plan -> Apply request -> Cloud/provider state
        |                                  |
        v                                  v
 Desired state                    Observed runtime state
        |                                  |
        +------------- user traffic -------+
~~~

- **Revert IaC commit** thay đổi trạng thái mong muốn; controller/apply phải hội tụ tới trạng thái thực.
- **Hủy apply** có thể chỉ ngừng bước tiếp theo, để lại resource đã thay đổi từng phần.
- **Restore state file** không tự phục hồi tài nguyên hay dữ liệu ngoài đời.
- **Rollback IAM policy** có thể xóa quyền cần thiết hoặc mở lại quyền quá rộng.
- **Chuyển route/region** có thể làm thay đổi nguồn ghi dữ liệu và trạng thái session.

Khi khôi phục hạ tầng, phải kiểm tra cloud audit, resource state, dependency health, traffic, data integrity và các thay đổi phát sinh sau thời điểm muốn quay về.

### 12.1. Khi fix-forward hạ tầng hợp lý hơn rollback

Ví dụ database instance class đã được thay đổi; quay lại class cũ có thể mất nhiều thời gian và không đủ capacity cho traffic hiện tại. Một thay đổi mới tăng connection pool guardrail hoặc định tuyến tải sang cluster đã sẵn sàng có thể an toàn hơn, nếu chứng minh được khả năng chịu tải và dữ liệu. Đây là **so sánh theo tình huống**, không phải gợi ý áp dụng cho mọi sự cố database.

## 13. Rủi ro của hotfix trong khi incident vẫn đang diễn ra

Fix-forward có lợi nếu giữ được trạng thái dữ liệu và bản vá rất có mục tiêu. Tuy nhiên, rủi ro dễ bị xem nhẹ vì áp lực “chỉ sửa một dòng”.

### 13.1. Các nguồn rủi ro phổ biến

- **Thiếu môi trường tái hiện:** lỗi chỉ có ở traffic/tenant/phụ thuộc production.
- **Mã đang thay đổi bởi nhiều nhóm:** cherry-pick nhầm commit, build không đúng branch, thiếu version pin.
- **Kiểm thử hạn chế:** chỉ test happy path, bỏ transaction state, retry và lỗi liên vùng.
- **Bản vá thay đổi logic stateful:** sửa một câu điều kiện nhưng làm dữ liệu đã ghi theo hai cách khác nhau.
- **Rollout quá nhanh:** canary thiếu sample hoặc nhãn version, promotion tự động bỏ qua lỗi của một tenant.
- **Thiếu đường hoàn tác:** không thể quay lại vì fix đã đổi schema/data.
- **Không ghi bằng chứng:** thay đổi trực tiếp trên host không có artifact/review/audit.
- **Mệt mỏi và quá tải:** người vừa incident response vừa code/review/deploy khó đảm bảo tập trung.

### 13.2. Quy trình hotfix tối thiểu có kiểm soát

1. Chỉ rõ **cơ chế lỗi** bản vá định thay đổi và bằng chứng hỗ trợ.
2. Chọn **diff nhỏ nhất có ích**, tránh gộp refactor hoặc dependency upgrade không cần.
3. Xác nhận branch, dependency, build inputs và artifact digest.
4. Review bởi người hiểu domain và rủi ro dữ liệu quan trọng.
5. Chạy test ưu tiên: regression liên quan, backward compatibility, failure mode, idempotency, end-to-end.
6. Deploy canary/phạm vi nhỏ đủ đại diện, có guardrail và điều kiện dừng.
7. Quan sát **tín hiệu người dùng và trạng thái dữ liệu**, không chỉ health check.
8. Promotion từng bước và chỉ công bố restored sau khi xác minh.
9. Giữ rollback/fallback path và định danh chính xác mọi release.

Nếu không thể thực hiện các bước an toàn tối thiểu do công cụ/năng lực thiếu, cần cân nhắc mitigation khác trong lúc khắc phục những giới hạn ấy.

## 14. Đừng sửa trực tiếp production mà không quản lý drift

Ở một số môi trường, người trực có thể SSH vào host hoặc sửa thủ công biến môi trường để “nhanh hơn build”. Những thao tác này có nhiều rủi ro:

| Rủi ro | Hậu quả |
|---|---|
| **Không có artifact bất biến** | Khó biết chính xác phiên bản đang chạy và tái tạo |
| **GitOps/IaC tự reconcile** | Thay đổi tay bị ghi đè hoặc đối chọi control plane |
| **Không được test đồng nhất** | Một instance khác hành vi nhưng load balancer vẫn phân phối |
| **Không có audit rõ** | Incident timeline và postmortem thiếu bằng chứng |
| **Không triển khai đồng đều** | Một số Pod/host vẫn chứa bản cũ; lỗi khó tái hiện |
| **Không có rollback path** | Muốn hoàn tác phải nhớ lệnh hoặc trạng thái thủ công |
| **Nguy cơ secret và quyền** | Sao chép dữ liệu nhạy cảm, dùng break-glass ngoài chính sách |

Ưu tiên **sửa mã/cấu hình tại nguồn quản lý, build artifact xác định, triển khai có kiểm soát**. Nếu tổ chức thật sự cho phép emergency in-place change trong tình huống đặc biệt, phải theo runbook có thẩm quyền, ghi đầy đủ diff/effective state và lập kế hoạch đưa trạng thái về nguồn quản lý sau đó.

## 15. Vai trò và quyền quyết định trong Incident Command

| Vai trò | Đóng góp khi chọn rollback hay fix-forward |
|---|---|
| **Incident Commander (IC)** | Bảo vệ mục tiêu khôi phục, phân vai, theo dõi chi phí chờ, quyết định checkpoint và thông điệp thống nhất |
| **Technical/Operations Lead** | So sánh phương án, đánh giá kỹ thuật, xác định expected signals và điều kiện dừng |
| **Release/Deployment Owner** | Xác minh artifact cũ/mới, pipeline, canary, khả năng dừng promotion, rollback path |
| **Code/Domain SME** | Giải thích cơ chế lỗi, phạm vi của hotfix, test và ảnh hưởng contract |
| **Data Owner** | Xác nhận schema, transactional correctness, queue, idempotency, replication và những bước không thể đảo ngược |
| **Platform/Infra Owner** | Kiểm tra GitOps, IaC, runtime, capacity, routing và trạng thái hạ tầng quan sát được |
| **Security/Change Authority** | Thẩm quyền thao tác khẩn khi có quyền/bảo mật/dữ liệu nhạy cảm theo chính sách |
| **Communications Lead** | Cập nhật tác động và tiến độ có chứng cứ, không hứa thời gian phục hồi chưa chắc chắn |
| **Support/Business Liaison** | Xác nhận hậu quả người dùng, ảnh hưởng tới đơn/ticket và việc đối soát |
| **Scribe** | Ghi timeline, quyết định, giả thuyết, người thao tác, bằng chứng trước/sau và điểm đánh giá lại |

Một tổ chức nhỏ có thể kiêm vai, nhưng **phải rõ ai điều phối, ai có quyền và ai thực hiện**, đặc biệt với rollback có thay đổi dữ liệu. IC không mặc nhiên được phép bỏ qua data/security authority.

### 15.1. Chống thao tác chồng chéo

Trong incident, nhiều người có thể:
- Một nhóm rollback code.
- Một nhóm revert config timeout.
- Một nhóm tắt flag.
- Một nhóm sửa policy gateway.

Nếu thực hiện đồng thời không điều phối, khó đo tác dụng và có thể gây tương tác ngoài dự kiến. IC nên yêu cầu **một nguồn decision log và danh sách thay đổi đang thực hiện**. Trong tình huống tác động rất nghiêm trọng, các hành động song song vẫn có thể cần thiết; khi đó phải ghi rõ phạm vi, owner, phụ thuộc và rủi ro.

## 16. Mẫu decision record cho hai phương án

Dữ liệu dưới đây minh họa cách ghi quyết định, **không phải schema bắt buộc** của công cụ ITSM.

~~~yaml
incident:
  id: INC-EXAMPLE-301
  service: checkout
  severity: SEV1
  impact_since: "2026-12-01T09:05:00+07:00"
  commander: incident-commander

facts:
  - "Checkout good-event rate dropped in region A"
  - "Release v2.8 exposure started before degradation"
  - "Schema 21 is active and contains values absent from schema 20"
hypotheses:
  - "Timeout handling in v2.8 contributes to failures"
unknowns:
  - "Exact outcome of some pending payment attempts"

options:
  rollback:
    target: "v2.7"
    estimated_time: "short if schema compatible"
    critical_risk: "v2.7 cannot read newer enum values"
    status: "blocked_pending_compatibility"
  fix_forward:
    target: "v2.8.1"
    proposed_change: "Handle pending payment status safely"
    critical_risk: "new logic requires regression and idempotency tests"
    status: "candidate_after_validation"
  interim_mitigation:
    target: "disable risky checkout retry feature"
    safety_check: "confirm flag scope and already-committed side effects"
    status: "proposed"

decision:
  id: DEC-04
  selected: "interim_mitigation_and_prepare_fix_forward"
  rationale: "Rollback currently violates a data compatibility constraint"
  action_owner: checkout-technical-lead
  data_owner: payment-data-owner
  expected_signals:
    - "Affected checkout SLI improves"
    - "No duplicate payment evidence"
    - "Queue of unknown transactions does not grow unchecked"
  stop_conditions:
    - "New data integrity violation"
    - "Canary worsens or telemetry cannot verify outcome"
  next_review: "at completion of flag change and defined observation window"
~~~

Điểm quan trọng là trạng thái **blocked_pending_compatibility** không biến một giả thuyết thành sự thật vĩnh viễn: nếu Data Owner và test chứng minh rollback an toàn, lựa chọn có thể mở lại. Tương tự, “candidate” không có nghĩa fix-forward đã được phê duyệt.

## 17. Một thang quyết định sử dụng được trong incident

Không dùng một điểm số tính ra rồi cho phép bỏ qua ràng buộc dữ liệu. Thay vào đó dùng **hai tầng**:

### Tầng A — Safety gate (bắt buộc)

Phương án chỉ được xét tiếp nếu:

- Không có rủi ro không thể chấp nhận về dữ liệu, an ninh hoặc nghĩa vụ kinh doanh.
- Phạm vi và side effects đã được mô tả đủ rõ.
- Có người có thẩm quyền và năng lực thực hiện.
- Có tín hiệu kiểm chứng và cách dừng/leo thang khi kết quả khác dự kiến.
- Những điểm chưa biết có tính quyết định đã được kiểm chứng hoặc có biện pháp bảo vệ thích hợp.

### Tầng B — So sánh các phương án còn hợp lệ

| Yếu tố | Điểm cần đánh giá |
|---|---|
| **Thời gian hiệu quả thực** | Đến lúc người dùng phục hồi, bao gồm propagation và validation |
| **Mức giảm hại** | Bao nhiêu người dùng/giao dịch được bảo vệ và giới hạn dữ liệu ra sao |
| **Khả năng đảo ngược** | Có dừng hoặc hoàn tác nếu sai không, side effects nào tồn tại |
| **Độ chắc chắn kỹ thuật** | Đã có runbook/test/diễn tập hay chỉ là phỏng đoán |
| **Blast radius** | Có thể thử ở canary nhỏ đại diện không |
| **Nguồn lực** | Có người thực hiện, review, quan sát và hỗ trợ trực không |
| **Rủi ro thứ cấp** | Backend khác, cache, queue, retries, provider, vùng dự phòng |
| **Chi phí trì hoãn** | Tác động đang tiếp diễn thế nào nếu phải chờ build/test |

Ví dụ: phương án rollback nhanh hơn 15 phút nhưng không vượt qua safety gate về dữ liệu thì **không được chọn chỉ vì nhanh**. Nếu cả hai đều an toàn và rollback được diễn tập, có thể ưu tiên rollback trước rồi fix-forward sau.

### 17.1. Thời gian tới khi có kết quả khác thời gian thực hiện lệnh

~~~text
Rollback:
  T_prepare + T_rollout + T_propagation + T_validate

Fix-forward:
  T_diagnose + T_code + T_review/test/build
  + T_canary + T_promote + T_validate

Interim mitigation:
  T_safety_check + T_flag/config/routing + T_effective + T_validate
~~~

Các số hạng có thể **chồng lấn thời gian** khi phân vai song song. Không lấy “job rollback chỉ mất 3 phút” làm ETA phục hồi nếu client SDK cache trong 10 phút hoặc queue cần 20 phút để catch up.

## 18. Case study chính: lỗi thanh toán sau phát hành có schema mới

**Giả định để học:** hệ thống checkout v2.8 đã tạo dữ liệu với trạng thái thanh toán mới. Bản v2.7 không hiểu trạng thái này; v2.8 có lỗi xử lý timeout dưới tải cao. Không có khẳng định về một hệ thống production thật.

### 18.1. Bối cảnh và tiêu chí

- Dịch vụ checkout có SLI giao dịch hợp lệ hoàn tất đúng.
- SLO minh họa là 99,9% trên cửa sổ 30 ngày, nhưng **SEV căn cứ tác động hiện tại**.
- v2.8 có thay đổi schema và đường xử lý trạng thái pending.
- Một số giao dịch timeout ở client nhưng provider có thể đã ghi nhận.
- Feature flag có khả năng tạm ngắt một phần đường retry mới.
- Rollback v2.7 đã từng nhanh, nhưng chưa được test với enum/data mới.

### 18.2. Timeline minh họa

| Mốc (UTC+7) | Sự kiện và dữ kiện | Quyết định / ý nghĩa |
|---|---|---|
| **09:00** | v2.8 bắt đầu rollout 10% | Đánh dấu artifact và cohort |
| **09:05** | Checkout failure tại cohort mới tăng từ nền 0,2% lên 14% | Xác nhận impact, không chờ root cause |
| **09:07** | On-call nhận alert; support xác nhận khách hàng không rõ trạng thái | Kiểm tra SLI và nguy cơ dữ liệu |
| **09:10** | IC khai báo incident theo tiêu chí SEV, chỉ định roles | Một nguồn điều phối |
| **09:12** | Pause promotion, 10% canary vẫn nhận traffic | Giới hạn blast radius, chưa phải restored |
| **09:15** | Release owner đề xuất rollback v2.7 trong vài phút | Technical lead yêu cầu compatibility check |
| **09:18** | Data Owner phát hiện v2.7 không hiểu enum đã ghi bởi v2.8 | Rollback bị chặn vì rủi ro dữ liệu |
| **09:20** | Nhánh retry mới được tắt theo runbook sau safety check | Mitigation tạm và giảm side effects |
| **09:27** | Lỗi canary giảm nhưng vẫn còn 4% giao dịch sai | Cần fix hoặc phương án phục vụ khác |
| **09:30** | SME tái hiện lỗi timeout; đề xuất hotfix không đổi schema | Fix-forward candidate |
| **09:40** | Review, test idempotency và hợp đồng API hoàn tất trong ví dụ | Phê duyệt canary theo quyền |
| **09:45** | v2.8.1 deploy tới canary đại diện, giám sát SLI/dữ liệu | Không mở 100% ngay |
| **09:53** | SLI canary ổn định, giao dịch thử an toàn thành công | Chuẩn bị promotion có guardrail |
| **10:05** | Promotion theo từng bước; SLI vùng kiểm tra đạt tiêu chí | Đánh giá phạm vi restored |
| **10:15** | IC xác nhận luồng checkout mới restored, 73 giao dịch cũ cần đối soát | Giao owner và truyền thông hậu quả |
| **Sau đó** | Postmortem và action items về compatibility/canary | Khắc phục điều kiện hệ thống |

Mốc thời gian và kết quả hoàn toàn giả định, dùng để thực hành phân tích.

### 18.3. Tại sao không chọn rollback ở 09:18?

Điều kiện an toàn **không đạt**: v2.7 thiếu hiểu biết về trạng thái mới, có khả năng xử lý sai hoặc làm rơi giao dịch. Nếu rollback, hạ tầng có thể xanh nhưng kết quả người dùng sẽ không đáng tin. Điều này làm bản cũ không phù hợp cho phục hồi ngay trong trạng thái hiện tại, dù có thể là phương án tốt trong một kịch bản khác.

### 18.4. Tại sao chưa fix-forward ngay ở 09:20?

Chưa có bằng chứng đủ rõ về cơ chế, bản vá, tính đúng idempotency và regression. Lúc đó, tắt nhánh retry rủi ro theo runbook đã kiểm chứng có thể giảm hại trước. **Mitigation tạm** tạo thời gian để review và test fix-forward; không buộc phải chọn một phương án đơn lẻ từ phút đầu.

### 18.5. Tại sao 09:53 chưa tuyên bố restored toàn bộ?

Canary khỏe là tín hiệu mạnh nhưng chưa chứng minh toàn bộ người dùng và vùng đã phục hồi; có thể còn phân đoạn không được kiểm thử, traffic khác hoặc pending transaction. Chỉ sau promotion và đánh giá các hành trình mới, IC mới công bố phục hồi **đúng phạm vi**. 73 giao dịch cũ cần đối soát có chủ sở hữu và mốc kiểm tra.

## 19. Case study đối chiếu: rollback là lựa chọn tốt hơn hotfix

**Giả định thứ hai:** một thay đổi cấu hình timeout của API search làm 25% truy vấn bị lỗi. Không có migration hay side effect dữ liệu; config revision trước còn sẵn, đường revert đã diễn tập, request idempotent và rollback có guardrail.

So sánh:

| Tiêu chí | Revert config | Viết hotfix code |
|---|---|---|
| Độ sẵn sàng | Revision cũ và runbook có sẵn | Cần xác định chỗ sửa, code review, test |
| An toàn dữ liệu | Không thay đổi định dạng/ghi dữ liệu trong giả định | Bản mới thêm regression risk |
| Thời gian dự kiến tới hiệu quả | Ngắn, có phương pháp đo effective revision | Không chắc vì quá trình build/test |
| Rủi ro chính | TTL/propagation và điều kiện tải khác | Code mới trong tình trạng khẩn |
| Quyết định hợp lý | Ưu tiên revert khi đã xác minh các điều kiện trên | Nghiên cứu fix lâu dài sau mitigation |

Ở đây, **revert cấu hình** hợp lý hơn. Không nên viết hotfix chỉ để không “mang tiếng rollback”. Việc rollback/revert là năng lực vận hành tích cực khi được thiết kế an toàn.

### 19.1. Nếu revert không giảm lỗi?

Kiểm tra:

- Runtime đã đọc revision cũ chưa?
- Traffic và cohort có thật sự giống trước không?
- Còn một cấu hình khác ghi đè không?
- Có deployment/infra/provider change đồng thời?
- Metric có độ trễ hoặc bị mất request không?

Nếu không đạt expected signal trong cửa sổ phù hợp, dừng giả định “vì revert nên phải tốt” và quay lại vòng triage với dữ kiện mới. Đừng lặp thao tác đảo cấu hình vô hạn.

## 20. Case study bổ sung: rollback infrastructure gây rủi ro cao

**Kịch bản giả định:** đội đã nâng cấp network routing và IAM policy cho vùng dự phòng. Sau thay đổi, một phần request trả 403 và timeout. Đề xuất đầu tiên là “revert toàn bộ IaC commit”.

Rủi ro cần đánh giá:

- IaC apply có thể chỉ hoàn tất một phần, state cần đối chiếu observed state.
- Revert policy có thể mở quyền quá rộng hoặc xóa quyền mới cần thiết.
- DNS/TTL và routing có propagation; rollback lúc này có thể tạo traffic shift không dự đoán.
- Vùng dự phòng đang phục vụ dữ liệu mới; thay route ngược có nguy cơ split-brain nếu có ghi dữ liệu.
- Có thể sửa một rule quyền cụ thể theo least privilege, giữ những phần khác ổn định.

**Quyết định hợp lý không nhất thiết là rollback hạ tầng toàn bộ**; technical lead, platform owner, data/security authority cần so sánh fix-forward mục tiêu với revert có kiểm chứng, theo tình trạng resource và dữ liệu thực.

## 21. Kịch bản “rollback rồi sửa tiếp”: kết hợp hai hướng

Rollback và fix-forward không phải hai phe đối lập. Chiến lược thực tế có thể là:

1. Dừng promotion để không mở rộng tác động.
2. Tắt feature flag hoặc chọn degraded mode bảo vệ dữ liệu.
3. Rollback code/config nếu tương thích và có runbook an toàn.
4. Xác minh luồng hiện tại đã phục hồi và hậu quả tồn đọng có owner.
5. Điều tra nguyên nhân và phát triển bản sửa lâu dài trên nhánh mới.
6. Triển khai fix-forward bằng canary/guardrail với thử nghiệm phù hợp.
7. Đánh giá resume rollout sau khi chứng minh rủi ro đã giảm.

Một số hệ thống cần **không rollback** ở bước 3 mà giữ vN ở chế độ an toàn và fix-forward. Điều cốt lõi là **hành động được xếp theo mức giảm tác hại và ràng buộc dữ liệu**, không theo danh xưng kỹ thuật.

### 21.1. Không bao giờ chọn rollback chỉ để dọn lịch sử sự cố

Lịch sử Git, dashboard hoặc báo cáo change failure có thể khiến nhóm muốn “xóa vN khỏi production” càng nhanh càng tốt. Nhưng rollback không làm biến mất:
- Giao dịch pending.
- Các job đã gửi tới bên ngoài.
- Dữ liệu không tương thích.
- Các nhóm khách hàng vẫn gặp tác động.
- Cơ chế lỗi và guardrail yếu.

Thành công đo bằng **trạng thái người dùng và tính đúng dữ liệu**, không phải trạng thái ticket hoặc bảng deployment.

## 22. Tiêu chí xác minh restored sau rollback hay fix-forward

| Lớp | Kiểm tra | Sai lầm cần tránh |
|---|---|---|
| **Runtime revision** | Artifact/digest, config revision, flag effective, instance thực | Pipeline “success” nhưng một số instance vẫn bản lỗi |
| **Traffic** | Lưu lượng theo vùng, tenant, phiên bản, ingress/client | SLI 100% vì request không vào backend |
| **Business journey** | Đăng nhập, đặt hàng, thanh toán, tra cứu theo ca test an toàn | Chỉ nhìn HTTP 200 hoặc CPU bình thường |
| **SLI và SLO** | Good/bad events, latency, error rate theo phân đoạn và độ mới số đo | Rolling SLO 30 ngày thay cho sức khỏe hiện tại |
| **Data integrity** | Giao dịch duplicate, missing, unknown, đối soát provider | Timeout được coi như giao dịch thất bại tuyệt đối |
| **Asynchronous work** | Queue age, consumer lag, DLQ, scheduled job, event compatibility | API khỏe nhưng hàng đợi không xử lý được |
| **Capacity và phụ thuộc** | Connections, saturation, quota, DNS, provider latency, region health | Canary 1% khỏe nhưng production full load không chịu được |
| **Stability window** | Thời gian đủ nhìn cache/TTL/retry/batch và luồng chậm | Công bố restored ngay sau một request thành công |
| **Outstanding impact** | Ticket, pending, backlog, hạn chế degraded mode | Đóng incident rồi không ai xử lý hậu quả |
| **Communication** | Trạng thái, phạm vi, thời điểm và hướng dẫn được xác nhận | Hứa “mọi dữ liệu an toàn” khi chưa đối soát |

**Restored không nhất thiết đồng nghĩa permanent fix đã hoàn thành**. Nếu rollback phục hồi chức năng nhưng phiên bản lỗi vẫn chưa được sửa, incident có thể chuyển sang follow-up theo chính sách; cần giữ guardrail để tránh phát hành lại lỗi.

## 23. Decision log và bảng điều phối trong Incident Command

Một câu quyết định tốt phải trả lời: *tại sao, ai, làm gì, rủi ro, đo hiệu quả và khi nào đánh giá lại*.

~~~text
INCIDENT DECISION — 09:18 UTC+7

Impact:
  Checkout success SLI at canary cohort degraded since 09:05.
  Some payment results remain unknown.

Facts:
  Release v2.8 exposure preceded degradation.
  Schema 21 contains a new payment-state value.
  v2.7 compatibility with that value is not established.

Options:
  A) Roll back to v2.7 now.
  B) Disable high-risk retry flow while preserving v2.8.
  C) Prepare reviewed v2.8.1 hotfix and deploy via canary.

Risk decision:
  A is blocked pending data compatibility.
  B passes limited mitigation safety check in this scenario.
  C is prepared, not yet authorized for full production.

Owner and authority:
  Technical Lead executes B.
  Data Owner validates pending-payment semantics.
  Release Owner prepares canary C.
  IC coordinates status and next checkpoint.

Expected evidence:
  Fewer failed checkout attempts, no duplicate payment trend.
  Runtime flag revision applied; traffic and eligible count stable.

Stop conditions:
  Data inconsistency, increased impact or missing recovery telemetry.

Reassessment:
  After flag effective time and an observation window
  appropriate to request/queue latency.
~~~

**Một decision log không phải giấy phép để làm mọi điều được ghi trong mục “options”.** Nó phải chỉ rõ phương án nào được chọn, phương án nào đang bị chặn, ai có quyền ra quyết định và điều kiện nào cho phép thay đổi kế hoạch.

### 23.1. Mẫu cập nhật ngắn cho IC

> **09:23 (UTC+7)** — Tỷ lệ checkout lỗi tại canary v2.8 còn cao; chúng tôi đã tạm dừng mở rộng rollout. Rollback về v2.7 chưa được thực hiện vì chưa xác minh tương thích với trạng thái thanh toán mới. Technical lead đang áp dụng mitigation ở nhánh retry theo phạm vi đã kiểm tra; Data Owner đánh giá giao dịch chưa rõ trạng thái. Chúng tôi sẽ cập nhật SLI và dữ liệu sau bước thay đổi.

Nội dung không quy lỗi người deploy, không nói “đã rollback” khi chỉ pause rollout, không giả định lỗi đã khắc phục.

## 24. Truyền thông khách hàng khi chưa quyết định phương án

Người dùng không cần biết tất cả tranh luận rollback/hotfix, nhưng cần thông tin kịp thời, chính xác:

- **Phạm vi và chức năng bị ảnh hưởng**, với mức tin cậy phù hợp.
- **Hành động đã thực hiện để giảm hại**, không nói quá khả năng khôi phục.
- **Hướng dẫn an toàn** nếu thao tác có trạng thái chưa rõ, tránh tạo side effect.
- **Thời điểm cập nhật tiếp theo** thay cho ETA chắc chắn khi chưa có căn cứ.
- **Phần việc còn tồn** sau restored, như đối soát giao dịch, khi đã xác minh.

### 24.1. Thông điệp đang xử lý

> **09:25 (UTC+7) — Đang xử lý sự cố thanh toán.** Chúng tôi đã xác nhận một số người dùng gặp lỗi hoàn tất giao dịch từ khoảng 09:05. Đội kỹ thuật đã giới hạn phạm vi thay đổi đang triển khai và đang kiểm tra một phương án phục hồi an toàn. Với giao dịch hiển thị trạng thái chưa rõ, vui lòng kiểm tra trong tài khoản hoặc liên hệ hỗ trợ trước khi tạo lại cùng yêu cầu. Chúng tôi sẽ cập nhật tiếp lúc **09:40 (UTC+7)**.

Hướng dẫn kiểm tra/thử lại phải được chủ nghiệp vụ xác nhận đúng với sản phẩm thực, nhất là giao dịch có thể đã được provider xử lý.

### 24.2. Thông điệp sau khi xác minh

> **10:15 (UTC+7) — Các giao dịch mới đã được khôi phục.** Chúng tôi đã xác minh chức năng thanh toán đối với các luồng đang mở lại và tiếp tục theo dõi độ ổn định. Một số giao dịch phát sinh trong khoảng gián đoạn cần đối soát kết quả; chúng tôi đang xử lý và sẽ liên hệ những trường hợp bị ảnh hưởng theo kênh phù hợp.

Không khẳng định “không có dữ liệu mất” hoặc “mọi giao dịch đã được xử lý” nếu chưa có bằng chứng.

## 25. Runbook: đánh giá rollback so với fix-forward trong incident

~~~text
RUNBOOK: Choose safe rollback vs fix-forward

TRIGGER:
- User-facing SLI/business journey degraded after a change.
- On-call considers reverting deployed code/config or releasing a hotfix.
- Incident declared/escalated according to impact and risk.

1. IMPACT & COMMAND
   - Confirm service, affected cohort, traffic, data safety, SEV.
   - Identify IC, Technical Lead, Release Owner, Data Owner if needed.
   - Open timeline and single change/decision log.
   - Pause further promotion if it may increase blast radius and is safe.

2. FACTS & CHANGE SCOPE
   - Capture deployment ID/artifact digest, config revision, versions.
   - Record impact start vs build/deploy/exposure/effective time.
   - Check provider, infra, concurrent change and telemetry health.
   - Treat proximity to deployment as hypothesis, not proof.

3. ROLLBACK SAFETY GATE
   - Verify prior artifact and runbook are available.
   - Test/read schema/API/event/cache/session backward compatibility.
   - Check durable data, pending payments, queues and external side effects.
   - Check IAM, routing, region and capacity differences.
   - Obtain owner/authority; define expected signal and stop condition.

4. FIX-FORWARD SAFETY GATE
   - Define specific mechanism the patch addresses and evidence.
   - Minimize diff, review, build immutable artifact.
   - Run focused regression, data/idempotency and compatibility tests.
   - Plan canary, guardrails, rollback/fallback and scope.
   - Confirm owners, permissions and monitoring availability.

5. SELECT INTERIM MITIGATION
   - Consider flag-off, degraded/read-only, rate limit, traffic shift.
   - Do not replay or purge unknown transactions without reconciliation.
   - Pick action that reduces harm safely while deeper work proceeds.

6. DECIDE
   - Compare time-to-user-recovery, risk of action and cost of delay.
   - Block options violating mandatory data/security constraints.
   - Record choice, rationale, owners, checkpoint and stop/fallback.

7. EXECUTE
   - Coordinate changes; avoid uncontrolled concurrent edits.
   - Log exact action, timestamp, scope, pre/post state.
   - If unexpected data or impact appears, stop/rollback/escalate.

8. VERIFY RESTORED
   - Confirm runtime versions/config and actual traffic.
   - Check SLI by affected cohort and end-to-end business results.
   - Inspect provider transactions, queue/DLQ, backlog and data integrity.
   - Observe stability window appropriate for TTL, cache and jobs.
   - Announce restored only within evidence-supported scope.

9. HAND OFF AND LEARN
   - Assign owners for outstanding transaction/customer issues.
   - Keep faulty release blocked until safe reintroduction criteria exist.
   - Run blameless postmortem; update tests, guardrails and runbook.
   - Drill rollback and hotfix paths and verify action effectiveness.
~~~

Runbook là khung quy trình, không chứa lệnh production. Các thao tác trên hệ thống thanh toán, dữ liệu hoặc hạ tầng thật phải theo runbook đã thử nghiệm và thẩm quyền tổ chức.

## 26. Diễn tập tabletop: chọn phương án khi thông tin đổi liên tục

### 26.1. Kịch bản sáu lượt

**Lượt 1 — Canary lỗi:** checkout v2.8 được rollout 10%; SLI nhóm mới giảm. Người học phải triage impact, đánh giá SEV, dừng promotion và không vội nói deployment là nguyên nhân cuối cùng.

**Lượt 2 — Rollback có vẻ nhanh:** v2.7 sẵn sàng, pipeline có bước rollback ba phút. Người học hỏi về schema/API/event compatibility, không nhầm tốc độ pipeline với restoration.

**Lượt 3 — Dữ liệu mới xuất hiện:** v2.8 ghi trạng thái pending mới mà v2.7 chưa hiểu. Người học chặn rollback thiếu an toàn, gọi Data Owner và đề xuất mitigation ít rủi ro hơn.

**Lượt 4 — Hotfix được đề xuất:** developer cho biết chỉ đổi một nhánh xử lý timeout. Người học yêu cầu test idempotency, contract, review, canary và stop condition.

**Lượt 5 — Metric gây nhiễu:** sau flag-off tỷ lệ lỗi backend bằng 0% nhưng traffic tới backend giảm 90%. Người học kiểm tra client/ingress, synthetic checks và mẫu số trước khi tuyên bố restored.

**Lượt 6 — Luồng mới phục hồi, giao dịch cũ chưa rõ:** người học bàn giao đối soát, viết thông điệp khách hàng và đề xuất action items tăng năng lực rollback/fix-forward.

### 26.2. Tiêu chí đánh giá

| Năng lực | Dấu hiệu đạt |
|---|---|
| **Tác động và SEV** | Tóm tắt người dùng/rủi ro, không đợi root cause để ứng phó |
| **Safety gate** | Nêu schema/data/API/queue/side effect trước rollback |
| **Hotfix quality** | Có test, review, artifact, canary và fallback |
| **Giảm tác động** | Có mitigation tạm phù hợp, không chỉ đợi code |
| **Điều phối** | IC, action owner, Data Owner, decision log và checkpoint rõ |
| **Bằng chứng** | Phân biệt fact, hypothesis, safety và restored evidence |
| **Truyền thông** | Không hứa ETA vô căn cứ hoặc giấu hậu quả pending |
| **Khôi phục** | Kiểm tra SLI, traffic, end-to-end, backlog và dữ liệu |
| **Học hỏi** | Hành động cải tiến có owner, hạn và phép thử |

Có thể diễn tập các nhánh kết quả khác nhau: trong một lượt schema tương thích để rollback là phương án tốt; lượt khác không tương thích nên fix-forward tốt hơn. Mục tiêu là **lập luận và kiểm chứng**, không đoán đáp án cố định.

## 27. Postmortem không đổ lỗi: vì sao lựa chọn khi đó có vẻ hợp lý?

Sau sự cố, mọi người đã biết v2.8 lỗi và bản hotfix hoạt động. Nhưng cần tránh **hindsight bias**: người quyết định lúc 09:15 chưa chắc biết mọi thông tin có sau.

Postmortem nên tái dựng:
- Tín hiệu người dùng, SEV và timeline có đáng tin không?
- Vì sao rollback tưởng là nhanh; có thông tin về schema mới ở đâu?
- Vì sao test compatibility không có sẵn để trả lời trong vài phút?
- Bản hotfix dựa vào bằng chứng nào, review/test bị hạn chế ra sao?
- Rào chắn canary và feature flag có giúp giới hạn blast radius không?
- Những trạng thái pending nào cần đối soát và vì sao runbook chưa rõ?
- Nếu người trực khác ở cùng vị trí, với cùng thông tin/công cụ, họ có thể ra quyết định tương tự không?
- Phải đổi điều kiện hệ thống nào để lần sau cả rollback và fix-forward đều an toàn, nhanh, kiểm chứng được?

### 27.1. Mẫu action items

| Điều kiện góp phần | Hành động | Owner theo vai trò | Bằng chứng hoàn thành |
|---|---|---|---|
| Không biết vN-1 đọc được dữ liệu vN | Tự động test backward-compatibility schema/event trong CI | Data/Release owner | Kịch bản enum mới khiến rollback test fail trước production |
| Canary không bắt lỗi nghiệp vụ | SLI thanh toán và alert theo cohort/version | Checkout/SRE | Diễn tập lỗi làm promotion bị dừng trước mở rộng |
| Không có fallback khi rollback bị chặn | Thiết kế flag-off/read-only an toàn cho flow cốt lõi | Service owner | Game day xử lý lỗi mà không tạo side effect |
| Hotfix build/review không ổn định | Nhánh emergency release và guardrail kiểm thử tập trung | Platform/Release | Bài diễn tập phát hành artifact truy vết được, test phù hợp |
| Pending payments không có trạng thái rõ | Dashboard/reconciliation theo transaction ID | Payment operations | Test timeout/provider response không tạo thanh toán trùng |
| Quyền emergency change không rõ | Ma trận thẩm quyền và người dự phòng, tích hợp runbook | Incident process owner | Tabletop chứng minh thao tác được duyệt kịp nhưng đúng quyền |
| Rollback xong không đo client traffic | Bổ sung synthetic/client/ingress signals | Observability | Tình huống backend metric xanh giả bị phát hiện |

Một action item không được coi là hoàn thành chỉ vì có ticket “Done”; cần **bằng chứng kiểm chứng rủi ro giảm hoặc tốc độ phục hồi tăng**.

## 28. Những lỗi lập luận phổ biến

| Kết luận hấp tấp | Vì sao thiếu | Cách xử lý |
|---|---|---|
| “Deployment mới lỗi nên rollback ngay” | Chưa kiểm tra dữ liệu và các thay đổi đồng thời | Chứng minh rollback đủ an toàn, xét flag/degrade |
| “Version cũ đã từng chạy khỏe nên chắc an toàn” | State, schema, clients và provider đã thay đổi | Test compatibility với trạng thái hiện tại |
| “Fix chỉ một dòng nên triển khai nhanh không cần test” | Side effect và regression không phụ thuộc số dòng | Review, test mục tiêu, canary |
| “Rollback mất 3 phút, hotfix mất 15 phút” | Bỏ propagation, warm-up, end-to-end validation | So sánh time-to-user-recovery |
| “Có log xác nhận deploy trước lỗi nên đó là nguyên nhân” | Tương quan thời gian không chứng minh nhân quả | Kiểm tra cơ chế, phân đoạn, giả thuyết thay thế |
| “Pause rollout rồi nghĩa là sự cố dừng” | Cohort đã nhận bản lỗi vẫn có tác động | Kiểm tra runtime và mitigation riêng |
| “HTTP 200 trở lại nghĩa là phục hồi xong” | Có thể dữ liệu sai hoặc request không tới backend | SLI theo người dùng, traffic, đối soát |
| “Rollback là thất bại của developer” | Quy lỗi cá nhân che điều kiện hệ thống | Blameless review, guardrail, action items |
| “Fix-forward tốt hơn vì không phải quay lại” | Có thể thêm code chưa kiểm thử trong incident | Đánh giá rủi ro và lợi ích, không theo danh tiếng |
| “Replay mọi giao dịch lỗi sau rollback” | Timeout có thể đã xử lý thành công ở provider | Idempotency, authoritative status, reconciliation |
| “Có ETA nên phải hứa với khách hàng” | Estimate phụ thuộc validation và rủi ro dữ liệu | Cập nhật trạng thái và thời điểm cập nhật tiếp |
| “Khi restored là mở lại rollout cũ” | Bản lỗi chưa được sửa/kiểm chứng guardrail | Resume có điều kiện và canary mới |

## 29. Bài tập ứng dụng có lời giải

### Bài A — Rollback cấu hình không đổi dữ liệu

Một API tra cứu chỉ đọc bị lỗi sau khi timeout bị giảm từ 5 giây xuống 1 giây. Revision trước sẵn có, đã kiểm thử revert, không thay schema và không gây side effect dữ liệu.

**Câu hỏi:** Ưu tiên rollback/revert hay viết hotfix?

**Gợi ý:** Revert config có thể tốt hơn vì an toàn trong giả định, nhanh và đã có phép kiểm chứng. Đo runtime revision, SLI, traffic và độ trễ sau khi áp dụng; tiếp tục điều tra nguyên nhân dài hạn.

### Bài B — Enum mới chặn rollback

Bản v3 ghi enum PAYMENT_PENDING_REVIEW; bản v2 chỉ hiểu PAID và FAILED. Incident xảy ra khi v3 xử lý timeout.

**Câu hỏi:** Có nên redeploy v2 ngay?

**Gợi ý:** Không, trừ khi test và Data Owner xác nhận phương án dữ liệu tương thích. Cân nhắc flag-off/degrade hoặc fix-forward an toàn, giữ dữ liệu mới và đối soát giao dịch.

### Bài C — Fix-forward chưa có test

Developer đề xuất sửa một dòng rồi deploy thẳng 100% traffic vì SEV1.

**Câu hỏi:** Cần tối thiểu điều gì?

**Gợi ý:** Hiểu cơ chế, review, test regression/idempotency/compatibility tương ứng, artifact xác định, canary/guardrail, owner và stop condition. SEV1 tăng tốc điều phối chứ không miễn kiểm soát an toàn.

### Bài D — Pause nhưng canary vẫn lỗi

Rollout đang 10%; pause promotion không đổi tỷ lệ lỗi trong nhóm canary.

**Câu hỏi:** Vì sao và cần gì tiếp?

**Gợi ý:** Pause chỉ ngăn mở rộng; 10% phiên bản mới vẫn phục vụ. Kiểm tra scope, traffic, flag-off/rollback và side effects; xác minh bằng số đo theo cohort.

### Bài E — Response timeout và thanh toán chưa rõ trạng thái

Có 200 request timeout phía client, nhà cung cấp không trả lời kịp. Technical lead muốn replay toàn bộ sau rollback.

**Câu hỏi:** Rủi ro gì?

**Gợi ý:** Timeout không đồng nghĩa provider chưa xử lý; replay có thể trừ tiền trùng. Cần transaction ID, authoritative status, idempotency và data owner.

### Bài F — Khả năng phục hồi bị che bởi metric

Backend SLI báo 100% sau hotfix nhưng traffic tới ứng dụng giảm 85%; khách hàng vẫn không thể đăng nhập.

**Câu hỏi:** Có thể đóng incident chưa?

**Gợi ý:** Không. Kiểm tra ingress/DNS/client, lượng request, synthetic check và hành trình end-to-end. SLI mẫu số nhỏ hoặc thiếu có thể đánh lừa.

### Bài G — Hotfix nhanh hơn rollback theo ước lượng thô

Rollback mất 4 phút deploy + 12 phút propagation + 7 phút kiểm chứng; hotfix mất 8 phút code/test + 5 phút deploy/canary + 10 phút promotion/kiểm chứng, bỏ qua thời gian chồng lấn.

**Câu hỏi:** So sánh thời gian như thế nào?

**Gợi ý:** Cả hai đều xấp xỉ **23 phút** trong giả định cộng tuần tự, không phải rollback “chỉ mất 4 phút”. Sau đó còn phải so sánh rủi ro dữ liệu, tin cậy test, phạm vi ảnh hưởng và khả năng đảo ngược. Đây không phải ETA chắc chắn.

### Bài H — Một fix-forward có thể chồng lấn với migration

V3 triển khai schema mới, job backfill còn 40%. Hotfix dự định đọc trường mới cho mọi record.

**Câu hỏi:** Điều kiện gì cần kiểm tra?

**Gợi ý:** Dữ liệu chưa backfill, quyền ghi/đọc, checkpoint, fallback cho record cũ, mixed-version và tác động tải. Có thể chưa được phép rollout fix cho toàn bộ traffic.

### Bài I — Rollback hạ tầng toàn bộ

Một IAM policy mới làm một service bị 403. Đội muốn revert toàn bộ thay đổi hạ tầng cùng ngày, gồm cả routing region dự phòng.

**Câu hỏi:** Điều gì chưa an toàn?

**Gợi ý:** Revert rộng có thể phá routing, dữ liệu và các quyền đúng khác. Cần xác định effective policy, đổi đúng phạm vi, kiểm tra least privilege và observed state.

### Bài J — Khôi phục nhưng còn 73 giao dịch pending

Luồng tạo giao dịch mới đã ổn định sau fix-forward; 73 giao dịch trước đó chưa xác định kết quả.

**Câu hỏi:** Có được nói restored không?

**Gợi ý:** Có thể công bố **restored cho luồng mới** nếu bằng chứng và chính sách đáp ứng, đồng thời nói rõ pending chưa giải quyết. Chúng phải có owner, kế hoạch đối soát và cập nhật khách hàng. Không nói “mọi giao dịch hoàn tất”.

### Bài K — Chờ root cause hay mitigation?

Một feature flag tắt luồng mới đã được kiểm chứng an toàn, nhưng nhóm muốn chờ thêm 40 phút để tái tạo lỗi sâu trước khi tắt. Tác động người dùng vẫn tăng.

**Câu hỏi:** Điều gì cần cân nhắc?

**Gợi ý:** Bằng chứng cần cho thao tác an toàn đã đủ chưa, có chi phí chờ và giả thuyết khác không? Nếu flag-off thật sự an toàn và có tín hiệu kiểm chứng, có thể mitigation trước và điều tra root cause song song.

### Bài L — Hai nhóm thay đổi đồng thời

Nhóm A rollback code, nhóm B đang đổi retry policy và nhóm C tăng database pool. Không ai ghi timeline.

**Câu hỏi:** Rủi ro điều phối?

**Gợi ý:** Các thao tác có thể tương tác hoặc che kết quả; khó biết cái gì giảm lỗi. IC cần phân vai, một change/decision log, owner, expected signal, điều kiện dừng và checkpoint. Khi bắt buộc làm song song, ghi rõ lý do.

### Bài M — Bản cũ còn được client mới dùng không?

Một mobile app đã phát hành tuần trước gọi endpoint mới; backend rollback về bản trước không có endpoint đó.

**Câu hỏi:** Điều cần chứng minh?

**Gợi ý:** API contract và version compatibility, phạm vi client thực, fallback/adapter, synthetic/mobile journey trước rollback. Không suy từ backend readiness.

### Bài N — Hậu kiểm theo dữ kiện thời điểm quyết định

Postmortem nhận xét “đáng ra không mất 5 phút kiểm tra schema, vì rollback cuối cùng không thực hiện”.

**Câu hỏi:** Cách đánh giá tốt hơn?

**Gợi ý:** Đánh giá quyết định trong bối cảnh: nếu rollback sai có thể hỏng dữ liệu thì kiểm tra schema là bước có giá trị. Có thể cải tiến bằng tự động hóa compatibility test và ghi sẵn trạng thái an toàn, không quy lỗi cho người đặt câu hỏi.

## 30. Checklist quyết định dùng trong ca trực

Trước khi chọn rollback hay fix-forward:

- [ ] **Impact:** Chức năng, người dùng, vùng/cohort, traffic và dữ liệu có rủi ro đã được xác minh?
- [ ] **SEV/Command:** IC, technical lead, release owner, Data Owner và communications lead đã có người nhận vai khi cần?
- [ ] **Change:** Biết chính xác artifact/config/runtime revision, thời điểm có hiệu lực và các thay đổi đồng thời?
- [ ] **Containment:** Đã dừng mở rộng rollout rủi ro, đánh giá flag-off hoặc degrade bảo vệ người dùng?
- [ ] **Rollback artifact:** Bản cũ có sẵn, đáng tin, có phương án triển khai và nguồn dữ liệu để kiểm chứng?
- [ ] **Compatibility:** Schema, dữ liệu mới, API/client, queue/event, cache/session, IAM/secret và infra còn phù hợp?
- [ ] **Side effects:** Payment, webhook, email, job và transaction pending đã được phân loại?
- [ ] **Fix-forward candidate:** Có cơ chế lỗi đủ rõ, diff giới hạn, review, test, artifact và canary?
- [ ] **Safety gate:** Không có rủi ro dữ liệu/an ninh không chấp nhận; người quyết định đúng thẩm quyền?
- [ ] **Time:** Ước lượng từ lúc quyết định tới khi người dùng phục hồi, kể cả propagation và validation, không chỉ deploy?
- [ ] **Blast radius:** Có thể thử ở cohort nhỏ đại diện hoặc chuyển sang đường suy giảm an toàn?
- [ ] **Evidence:** Phân biệt impact, diagnostic, action-safety và recovery evidence?
- [ ] **Execution:** Mỗi thao tác có owner, thời điểm, expected signal, stop condition và đường fallback?
- [ ] **No conflicting changes:** Có nguồn trạng thái chung và kế hoạch phối hợp nếu nhiều nhóm làm?
- [ ] **Verify:** SLI theo phân đoạn, lượng traffic, end-to-end, queue/DLQ, dữ liệu và độ ổn định đã đạt?
- [ ] **Communicate:** Không hứa ETA không có căn cứ, không quy lỗi người deploy, có hướng dẫn an toàn?
- [ ] **Handoff:** Giao dịch pending, dữ liệu/batch/ticket còn tồn có chủ sở hữu và mốc theo dõi?
- [ ] **Learning:** Postmortem blameless, test compatibility, rollout guardrail, runbook và diễn tập có action items kiểm chứng?

Hãy giữ bốn câu hỏi cốt lõi trên incident bridge:

> **Nếu quay về bản cũ, liệu bản cũ có còn xử lý đúng dữ liệu, phụ thuộc và giao dịch đã phát sinh?**  
> **Nếu sửa tiếp, chúng ta có đủ bằng chứng, kiểm thử và khả năng dừng để không tạo sự cố thứ hai?**  
> **Trong khi so sánh hai hướng, biện pháp an toàn nào có thể giảm tác hại cho người dùng ngay?**  
> **Bằng chứng nào chứng minh dịch vụ đã phục hồi, và hậu quả nào vẫn cần được theo dõi?**

**Rollback và fix-forward là các công cụ, không phải mục tiêu.** Tổ chức phản ứng sự cố trưởng thành sẽ thiết kế cả hai con đường đủ truy vết, có kiểm soát dữ liệu, có phép thử và có người chịu trách nhiệm. Khi Incident Command dẫn dắt lựa chọn bằng bằng chứng thay vì cảm tính, đội DevOps có thể phục hồi nhanh mà không đánh đổi tính đúng của giao dịch, đồng thời học hỏi để những lần phát hành sau ít tạo ra sự cố hơn.
