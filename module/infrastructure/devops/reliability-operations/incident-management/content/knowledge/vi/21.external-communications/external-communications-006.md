# Phân biệt ước tính phục hồi với cam kết có đủ cơ sở

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Phân biệt **ước tính thời điểm phục hồi (ETA/forecast)**, mục tiêu nội bộ, mốc cập nhật tiếp theo và cam kết thực sự với khách hàng/đối tác.
2. Xác định thế nào là một ước tính có cơ sở: dựa trên phạm vi tác động, trạng thái xử lý, kế hoạch đã chọn, critical path, phụ thuộc, tiêu chí recovery và dữ liệu kiểm chứng.
3. Trình bày thời gian dưới dạng một mốc hoặc một khoảng phù hợp với mức độ bất định; diễn giải confidence mà không tạo cảm giác chính xác giả.
4. Phân biệt thời điểm khôi phục một hành trình, phục hồi một component, ổn định toàn dịch vụ, xử lý backlog, đối soát giao dịch và hoàn tất follow-up.
5. Quyết định khi nào có thể đưa ra ETA, khi nào chỉ nên nêu range hoặc checkpoint, và khi nào cần nói rõ **chưa có estimate đủ tin cậy**.
6. Giao owner cho estimate, nguồn dữ liệu, giả định, rủi ro, thời điểm xem xét lại và người có thẩm quyền phê duyệt thông tin bên ngoài.
7. Cập nhật estimate khi có thay đổi, thông báo phần nào thay đổi và lý do, giữ lịch sử forecast và tránh âm thầm sửa lời hứa cũ.
8. Viết thông điệp phù hợp cho người dùng, merchant, enterprise customer, partner và Customer Support; xử lý câu hỏi “khi nào xong?” một cách trung thực.
9. Đánh giá estimate sau incident để cải thiện dự báo, runbook, dependency mapping và quy trình truyền thông.

Bài thuộc chương **Truyền thông bên ngoài** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp mức ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời phát triển truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **đưa ra ước tính phục hồi có cơ sở và phân biệt nó với một lời cam kết**.

> **Nguyên tắc:** ETA là dự báo dựa trên hiểu biết hiện tại. Cam kết là lời hứa mà tổ chức chấp nhận trách nhiệm thực hiện. Một dự báo có thể thay đổi khi bằng chứng thay đổi; một cam kết cần thẩm quyền, điều kiện và phương án xử lý khi không thể giữ. Không biến mong muốn, deadline nội bộ hoặc áp lực từ người hỏi thành một thời điểm phục hồi được xác nhận.

Tên dịch vụ, mốc giờ, ID, số liệu, mức confidence và tổ chức trong bài là **ví dụ giả định để đào tạo**. Không xem bất kỳ con số hoặc ngưỡng nào là SLA, nghĩa vụ pháp lý hay policy mặc định. Chính sách incident, hợp đồng, service owner và người có thẩm quyền quyết định nội dung thực tế.

---

## 1. Các khái niệm thời gian cần phân biệt

Trong incident, câu “ETA là mấy giờ?” có thể đang hỏi nhiều điều khác nhau. Trước khi trả lời, xác định người hỏi muốn biết **hành động nào hoàn tất** và **điều kiện nào được xem là hoàn tất**.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Recovery estimate / ETA** | Dự báo thời điểm hoặc khoảng thời gian dịch vụ có thể đạt tiêu chí phục hồi, dựa trên dữ liệu hiện tại | “Ước tính hiện tại là 14:00–15:00 ICT, confidence trung bình.” |
| **Target time** | Mốc mục tiêu để nhóm hướng tới, có thể là mục tiêu vận hành nội bộ | “Nhóm đặt mục tiêu hoàn tất kiểm tra trước 15:00.” |
| **Next update time** | Thời điểm tổ chức sẽ cung cấp thông tin tiếp theo | “Chúng tôi sẽ cập nhật lúc 14:30 ICT.” |
| **Investigation checkpoint** | Mốc nhóm xem xét lại giả thuyết, bằng chứng hoặc phạm vi | “SRE rà soát kết quả test lúc 14:15.” |
| **Mitigation completion estimate** | Dự báo khi một biện pháp giảm ảnh hưởng sẽ được triển khai xong | “Traffic shift dự kiến hoàn tất trong 20–30 phút.” |
| **Recovery commitment** | Cam kết chính thức của tổ chức về kết quả/mốc thời gian, được người có thẩm quyền chấp nhận | “Theo thỏa thuận đã được phê duyệt, chúng tôi cam kết…” |
| **Resolution confirmation** | Xác nhận dịch vụ đạt các tiêu chí phục hồi đã định nghĩa | “Các phép kiểm tra end-to-end trong scope đã đạt; incident được chuyển Resolved.” |

Các khái niệm này không thể thay thế cho nhau. Một target nội bộ không tự trở thành ETA bên ngoài. Một next update time không phải thời gian khôi phục. Một mitigation đã hoàn tất cũng không chứng minh user journey đã phục hồi.

### 1.1. ETA không phải lời hứa

ETA là một **forecast**: kết luận tạm thời từ dữ liệu và giả định tại một thời điểm. ETA có thể thay đổi nếu phạm vi ảnh hưởng lớn hơn dự kiến, biện pháp không đạt hiệu quả, dependency không sẵn sàng, kiểm tra recovery phát hiện lỗi còn sót, backlog hoặc trạng thái dữ liệu cần xử lý lâu hơn, hoặc phát hiện mới làm thay đổi kế hoạch.

Khi forecast thay đổi, cần cập nhật sớm và giải thích phần thay đổi. Việc ETA thay đổi không tự động có nghĩa nhóm làm sai; việc không thông báo khi estimate đã mất cơ sở mới là vấn đề truyền thông.

### 1.2. Cam kết cần thẩm quyền và điều kiện

Một cam kết bên ngoài có thể phát sinh từ hợp đồng, SLA, thông báo chính thức hoặc quyết định của người có thẩm quyền. Trước khi dùng từ “cam kết”, cần xác nhận người nói có quyền đại diện tổ chức; nội dung có thực sự là cam kết hay chỉ là dự báo; scope, dịch vụ, tenant, vùng và điều kiện áp dụng; điều kiện loại trừ, phụ thuộc và cách xử lý khi không đạt; nghĩa vụ thông báo nếu thời hạn thay đổi; và bằng chứng/approval record.

Không dùng từ “cam kết” chỉ vì người nhận yêu cầu một câu trả lời chắc chắn.

## 2. Vì sao ước tính phục hồi quan trọng?

Người dùng có thể cần quyết định tiếp tục giao dịch, chuyển sang quy trình dự phòng, thông báo cho khách hàng của họ, bố trí nhân sự, tạm dừng một tích hợp hoặc chờ dịch vụ trở lại. Một estimate có cơ sở giúp họ lập kế hoạch.

Một estimate thiếu cơ sở có thể khiến khách hàng chờ tới giờ đã nêu rồi phát hiện dịch vụ vẫn lỗi; Support lặp lại một mốc không được kỹ thuật xác nhận; merchant thử lại giao dịch quá sớm, gây duplicate hoặc trạng thái không rõ; partner tăng retry trong khi queue đang backlog; đội vận hành bị áp lực chạy nhanh, bỏ qua recovery checks; hoặc tổ chức mất uy tín vì đã nói chắc điều mình chưa kiểm soát.

### 2.1. Tính hữu ích không đồng nghĩa với độ chính xác giả

Một khoảng thời gian có điều kiện có thể hữu ích hơn một con số đơn lẻ. Ví dụ:

- “Chưa có estimate đủ tin cậy; chúng tôi sẽ cập nhật sau checkpoint 14:30.”
- “Nếu bước chuyển traffic hoàn tất như kế hoạch và kiểm tra đạt, cửa sổ phục hồi dự kiến là 14:00–15:00 ICT.”
- “API đã hoạt động trở lại trong một phần vùng; backlog callback vẫn cần xử lý riêng.”

Các câu này giúp người nhận hiểu điều gì có thể kỳ vọng mà không hứa quá mức.

### 2.2. Không estimate cũng là một kết quả có thể công bố

Khi chưa xác định scope, chưa chọn được mitigation hoặc chưa biết dependency, câu trả lời phù hợp là **chưa có ETA đủ cơ sở**. Điều đó không phải thiếu trách nhiệm nếu nhóm nêu rõ vì sao estimate chưa đáng tin; điều kiện hoặc dữ kiện nào còn thiếu; nhóm đang làm gì để thu hẹp bất định; khi nào đánh giá lại; và khi nào sẽ cập nhật người nhận.

Không bịa một ETA chỉ để lấp khoảng trống trong thông điệp.

## 3. Trước khi estimate, phải định nghĩa “phục hồi” là gì

Một trong những nguyên nhân khiến ETA sai là mọi người dùng từ “khôi phục” cho các kết quả khác nhau. Trước khi tính thời gian, xác định **đích đến của estimate**.

### 3.1. Các mức phục hồi khác nhau

| Kết quả | Điều được hoàn tất | Điều có thể còn mở |
| --- | --- | --- |
| **Mitigation active** | Biện pháp giảm ảnh hưởng đã được thực thi | Chưa xác minh hiệu quả hoặc toàn bộ user journey. |
| **Partial recovery** | Một vùng, client, component hoặc hành trình đã đạt tiêu chí | Phân đoạn khác vẫn bị ảnh hưởng. |
| **Service recovery** | Hành trình/dịch vụ trong scope đã đạt recovery criteria | Backlog, đối soát hoặc follow-up có thể còn. |
| **Stable recovery** | Dịch vụ giữ được điều kiện phục hồi qua cửa sổ theo dõi đã định nghĩa | Có thể còn công việc hậu kiểm không ảnh hưởng dịch vụ. |
| **Data/transaction reconciliation complete** | Trạng thái dữ liệu/giao dịch đã được đối chiếu theo quy trình | Có thể cần support xử lý từng case. |
| **Full incident closure** | Các điều kiện đóng incident theo policy đã đạt | Action items/postmortem vẫn có thể tiếp tục. |

Không gom các mốc này thành một ETA duy nhất nếu người nhận cần biết sự khác nhau.

### 3.2. Recovery criteria phải đo được

Ví dụ với Checkout, tiêu chí có thể bao gồm người dùng hoàn tất được hành trình web/mobile trong scope; error rate và latency trở lại ngưỡng policy trong cửa sổ đo; synthetic test ở vùng/client liên quan đạt; giao dịch timeout có trạng thái được xác minh theo quy trình; không có retry gây duplicate hoặc mất trạng thái; backlog quan trọng nằm trong ngưỡng vận hành cho phép nếu backlog là một phần của định nghĩa recovery; và Business/Payments owner xác nhận các điều kiện nghiệp vụ.

Các tiêu chí cụ thể phụ thuộc dịch vụ. Không tự đặt ngưỡng phần trăm hoặc thời gian quan sát khi policy chưa định nghĩa.

### 3.3. Recovery của component không đồng nghĩa recovery của toàn dịch vụ

Ví dụ Gateway 5xx đã giảm; Web Checkout đã đạt synthetic; Mobile vẫn thất bại; Partner callback queue vẫn backlog; một số giao dịch chưa đối soát. Có thể ước tính thời gian phục hồi riêng cho Web Checkout, Mobile Checkout và callback processing. Status tổng thể phải phản ánh scope rõ ràng.

### 3.4. Phân biệt recovery với cleanup

Đôi khi dịch vụ đã sử dụng được nhưng nhóm còn xử lý backlog, đối soát, bù dữ liệu hoặc kiểm tra hậu kỳ. Cần nói rõ hành trình nào đã phục hồi; công việc nào còn lại; công việc còn lại có ảnh hưởng đến thao tác người dùng hay không; ETA của từng công việc nếu có cơ sở; và khi nào cập nhật tình trạng hoàn tất.

Không giữ một dịch vụ ở trạng thái outage chỉ vì một công việc follow-up nội bộ còn mở; cũng không tuyên bố full recovery nếu người dùng vẫn bị ảnh hưởng.

## 4. Điều kiện để đưa ra một ETA có cơ sở

Không có công thức đơn giản biến số lượng ticket thành thời gian phục hồi. Một estimate đáng tin phải dựa trên một tập dữ kiện có thể kiểm tra.

### 4.1. Bộ điều kiện tối thiểu

Trước khi công bố ETA, nhóm nên biết:

1. **Scope:** dịch vụ, component, vùng, client, tenant và user journey nào đang bị ảnh hưởng.
2. **Current state:** điều tra, mitigation, rollback, failover hay recovery validation đang ở bước nào.
3. **Chosen path:** nhóm đã chọn biện pháp nào, vì sao và ai sở hữu.
4. **Work remaining:** các bước còn lại để đạt recovery criteria.
5. **Critical path:** bước nào quyết định thời điểm sớm nhất có thể phục hồi.
6. **Dependencies:** vendor, network, DNS, database, partner, approval, capacity hoặc data repair.
7. **Verification:** cần test/metric/business sign-off nào trước khi tuyên bố recovery.
8. **Uncertainty:** giả định nào có thể sai, điều gì chưa biết.
9. **Owner:** người chịu trách nhiệm cập nhật estimate và checkpoint kế tiếp.
10. **Authority:** ai duyệt nội dung estimate cho audience/kênh đó.

Nếu thiếu một điều kiện quan trọng, estimate có thể chỉ phù hợp dùng nội bộ hoặc chưa nên công bố.

### 4.2. Phân biệt “đã làm” với “đã đạt kết quả”

- “Rollback đã bắt đầu” không có nghĩa rollback hoàn tất.
- “Traffic shift đã hoàn tất” không có nghĩa lỗi đã hết.
- “Pod đã healthy” không có nghĩa user journey thành công.
- “Queue consumer đã tăng” không có nghĩa backlog đã về bình thường.
- “Database failover hoàn tất” không có nghĩa dữ liệu đã được xác minh.
- “Synthetic test pass một lần” không có nghĩa recovery ổn định.

Estimate cần tính cả bước kiểm tra sau hành động, không dừng ở mốc thực thi.

### 4.3. Nguồn bằng chứng và giới hạn

| Nguồn | Có thể hỗ trợ estimate | Giới hạn |
| --- | --- | --- |
| Incident timeline/SITREP | Trạng thái, quyết định, việc đã hoàn thành và blocker | Có thể trễ so với thực tế nếu không cập nhật. |
| Monitoring/APM | Error rate, latency, throughput, saturation | Không tự chứng minh transaction/business outcome. |
| Synthetic/end-to-end | Kết quả hành trình trong cấu hình/vùng cụ thể | Không bao phủ mọi người dùng. |
| Change/job status | Tiến độ deploy, rollback, failover, migration | Job complete không đồng nghĩa service recovered. |
| Queue/backlog metrics | Khối lượng còn lại và tốc độ xử lý | Thời gian drain có thể thay đổi khi input rate thay đổi. |
| Database/audit records | Transaction/data state trong scope | Cần đúng định nghĩa nghiệp vụ và coverage. |
| Vendor/partner updates | Trạng thái dependency bên ngoài | Có thể là estimate của bên thứ ba, không phải cam kết của tổ chức. |
| Customer Support signals | Triệu chứng và phản hồi thực tế | Ticket count không phải mẫu đại diện toàn bộ người dùng. |

Mỗi estimate nên chỉ rõ nguồn nào hỗ trợ nó và nguồn nào còn thiếu.

## 5. Phân rã công việc để dự báo thời gian

Không estimate chỉ bằng cảm giác “chắc khoảng nửa tiếng”. Hãy chia recovery path thành các bước có owner, duration range và dependency.

### 5.1. Ví dụ critical path

Giả sử một incident Checkout cần hoàn tất traffic shift; xác minh Gateway và API metrics; chạy end-to-end test trên web/mobile; đối chiếu transaction state; theo dõi ổn định qua cửa sổ policy; và xác nhận với Business/Payments owner.

Một số bước có thể chạy song song; một số bước phải chờ bước trước. Critical path là chuỗi quyết định thời điểm hoàn tất sớm nhất.

```mermaid
flowchart TD
    A["Chọn mitigation và xác nhận scope"] --> B["Thực thi traffic shift"]
    B --> C["Kiểm tra Gateway/API"]
    C --> D["Chạy end-to-end Web và Mobile"]
    C --> E["Đối chiếu transaction state"]
    D --> F["Theo dõi ổn định"]
    E --> F
    F --> G["Business/Payments recovery confirmation"]
    G --> H["Công bố recovery trong scope đã xác minh"]
```

Sơ đồ minh họa một dependency chain. Trong thực tế, kiểm tra data và user journey có thể chạy song song hoặc có thêm gate.

### 5.2. Ghi rõ bước song song và bước tuần tự

Nếu hai công việc độc lập có thể chạy cùng lúc, không cộng thời gian của chúng như thể làm nối tiếp. Ngược lại, không rút ngắn estimate bằng cách giả định một bước phụ thuộc có thể bắt đầu trước khi điều kiện tiên quyết đạt.

Mỗi task nên ghi owner, thời gian còn lại dạng range, dependency, exit criteria, rủi ro/blocker và nguồn xác nhận hoàn tất.

### 5.3. Không quên thời gian kiểm tra và rollback an toàn

Estimate thường thiếu thời gian chuẩn bị/duyệt thay đổi, triển khai theo batch, quan sát sau thay đổi, chạy end-to-end, đối chiếu dữ liệu, xác minh từng region/client, rollback nếu biện pháp gây regression, chờ vendor/partner phản hồi và business sign-off.

Không rút ngắn các bước an toàn chỉ để tạo ETA đẹp.

## 6. Dùng khoảng thời gian và mức confidence đúng cách

Một con số đơn lẻ tạo cảm giác chính xác, nhưng có thể che giấu nhiều giả định. Khi uncertainty còn cao, range thường phù hợp hơn.

### 6.1. Ba kiểu estimate

| Kiểu | Cách trình bày | Khi phù hợp |
| --- | --- | --- |
| **Single-point estimate** | “Dự kiến khoảng 15:00 ICT.” | Phạm vi và kế hoạch tương đối ổn định, sai số đã được hiểu và có căn cứ lịch sử. |
| **Time range** | “Ước tính 14:30–15:30 ICT.” | Có các biến số nhưng nhóm có thể xác định khoảng hợp lý. |
| **Checkpoint only** | “Chưa có ETA đủ tin cậy; đánh giá lại sau test lúc 14:30, cập nhật người dùng lúc 14:45.” | Chưa có kế hoạch hoặc dependency đủ rõ để dự báo recovery. |

Không chọn single-point chỉ vì giao diện status page chỉ có một ô ETA. Nếu công cụ giới hạn, dùng nội dung mô tả để giải thích range/uncertainty hoặc không điền ETA.

### 6.2. Confidence phải có nghĩa rõ

Có thể dùng nhãn:

- **High:** scope, kế hoạch và dependency chính đã rõ; các bước còn lại có dữ liệu thực nghiệm tốt; recovery criteria và validation đã định nghĩa.
- **Medium:** kế hoạch đã chọn và có estimate cho phần lớn critical path, nhưng một vài dependency hoặc kiểm tra còn bất định.
- **Low:** scope hoặc kế hoạch còn thay đổi; nhiều dependency chưa xác nhận; estimate chỉ nên dùng nội bộ hoặc không nên công bố.

Định nghĩa nhãn theo policy. Confidence không phải lời đảm bảo và không nên gắn phần trăm tùy ý.

### 6.3. Nếu dùng xác suất, phải có calibration

Không viết “90% chắc chắn” chỉ vì người điều phối cảm thấy tự tin. Chỉ dùng probability khi tổ chức có dữ liệu lịch sử, định nghĩa outcome, phương pháp calibration và người chịu trách nhiệm giải thích.

Nếu chưa có calibration, dùng range, assumptions và confidence label định tính.

### 6.4. Range không phải một lời hứa kéo dài

“14:00–16:00” vẫn là forecast. Nếu tới 14:00 mà điều kiện quan trọng chưa đạt, phải cập nhật range trước khi người nhận tự hiểu rằng mốc đầu đã được đảm bảo.

Nêu rõ range là thời điểm mitigation dự kiến hoàn tất, cửa sổ phục hồi service hay thời gian hoàn tất toàn bộ cleanup. Không dùng cùng một range cho ba kết quả khác nhau.

## 7. Các loại estimate thường gặp trong incident

Một incident có thể có nhiều timeline đồng thời. Đặt tên rõ cho từng estimate.

| Estimate | Câu hỏi | Ví dụ nội dung |
| --- | --- | --- |
| **Mitigation start/complete** | Khi nào biện pháp được thực thi? | “Traffic shift dự kiến hoàn tất trong 20–30 phút.” |
| **Partial recovery** | Khi nào một segment có thể hoạt động? | “Web Checkout có thể được xác minh trước 15:00; Mobile vẫn đang điều tra.” |
| **Service recovery** | Khi nào user journey trong scope đạt tiêu chí? | “Ước tính 15:00–16:00 nếu validation đạt.” |
| **Backlog drain** | Khi nào queue về mức vận hành? | “Backlog dự kiến giảm trong 1–2 giờ sau khi input ổn định.” |
| **Transaction reconciliation** | Khi nào đối chiếu giao dịch hoàn tất? | “Chưa có range đáng tin cho đến khi xác định volume và trạng thái commit.” |
| **Partner callback recovery** | Khi nào callback được xử lý theo contract semantics? | Estimate riêng theo queue và partner dependency. |
| **Security remediation** | Khi nào containment/eradication/verification đạt? | Dùng quy trình và quyền công bố Security chuyên biệt. |
| **Full incident closure** | Khi nào các điều kiện đóng incident đạt? | Có thể muộn hơn service recovery vì còn follow-up. |

### 7.1. Chọn estimate phù hợp câu hỏi

Nếu khách hàng hỏi “khi nào tôi đăng nhập được?”, không trả lời bằng thời gian hoàn tất postmortem. Nếu partner hỏi “khi nào webhook backlog hết?”, không dùng ETA phục hồi API. Hãy làm rõ kết quả mà họ cần.

### 7.2. Partial recovery cần scope cụ thể

Một estimate có thể nói Web đã phục hồi; Mobile đang được xác minh; một vùng chưa có dữ liệu; Partner callback vẫn backlog. Không gộp thành “dịch vụ dự kiến phục hồi lúc 15:00” nếu câu đó làm người nhận hiểu mọi phân đoạn sẽ đồng thời hoạt động.

## 8. Khi nào chưa nên đưa ETA?

Một ETA không có cơ sở có thể nguy hiểm hơn việc chưa có ETA.

### 8.1. Dấu hiệu chưa đủ điều kiện

- Scope đang thay đổi hoặc chưa biết component/user journey nào bị ảnh hưởng.
- Chưa chọn mitigation path.
- Chưa xác nhận thay đổi có thể thực thi an toàn.
- Critical dependency chưa có owner hoặc phản hồi.
- Estimate chỉ dựa trên hy vọng, áp lực hoặc thời gian còn lại của ca.
- Recovery criteria chưa rõ.
- Không có nguồn để kiểm chứng kết quả.
- Dữ liệu mâu thuẫn hoặc monitoring thiếu.
- Chưa biết backlog/transaction state.
- Security/Privacy/Legal review còn mở và claim có thể ảnh hưởng nội dung công bố.

### 8.2. Câu trả lời khi chưa có ETA

```text
[NO RELIABLE ETA — DRAFT]
Hiện chúng tôi chưa có ước tính thời điểm khôi phục đủ tin cậy
để công bố. Nhóm vẫn đang xác định phạm vi ảnh hưởng và đánh giá
các biện pháp phù hợp. Chúng tôi sẽ cập nhật tình hình tiếp theo
vào <ngày, giờ và múi giờ> tại <kênh chính thức>.
```

Câu này không bỏ rơi người nhận: nó nói rõ giới hạn estimate và giữ next update.

### 8.3. Không thay ETA bằng một lời hứa mơ hồ

Tránh “sớm thôi”, “ngay trong hôm nay” khi chưa có cơ sở, “đang xử lý, vui lòng chờ”, “chắc chắn không lâu” hoặc “chúng tôi đảm bảo sẽ ổn định sớm”. Thay bằng trạng thái, điều chưa biết, bước kế và thời điểm cập nhật tiếp.

## 9. Phân biệt forecast, target và commitment trong tổ chức

Một mục tiêu kỹ thuật có thể được đặt để điều phối công việc. Một forecast mô tả kết quả có thể xảy ra. Một commitment tạo kỳ vọng và trách nhiệm bên ngoài. Hãy giữ ranh giới.

### 9.1. Bảng quyết định

| Câu nói | Loại | Có thể công bố? |
| --- | --- | --- |
| “Nhóm đặt mục tiêu hoàn tất rollback trước 15:00.” | Internal target | Chỉ công bố nếu phù hợp và được duyệt; nói rõ là mục tiêu. |
| “Dựa trên tiến độ hiện tại, recovery dự kiến 15:00–16:00.” | Forecast | Có thể công bố nếu có evidence, scope, confidence và approval. |
| “Chúng tôi sẽ cập nhật lại lúc 14:30.” | Next-update commitment | Có thể công bố nếu owner và kênh đã nhận trách nhiệm. |
| “Chúng tôi cam kết dịch vụ phục hồi trước 16:00.” | Recovery commitment | Chỉ dùng khi người có thẩm quyền chấp nhận nghĩa vụ và điều kiện. |
| “Vendor dự kiến khôi phục lúc 15:00.” | Third-party estimate | Phải nói rõ nguồn là vendor và estimate chưa phải xác nhận của tổ chức. |

### 9.2. Điều kiện trước khi đưa ra cam kết

- Có quyền đại diện tổ chức.
- Cam kết đúng đối tượng, service, region và kết quả.
- Các dependency có owner và mức kiểm soát rõ.
- Có buffer/risk assessment phù hợp.
- Có kế hoạch khi không đạt.
- Có nghĩa vụ cập nhật hoặc thông báo thay đổi.
- Có approval record và bản nội dung chính xác.

Nếu không đủ, hãy công bố forecast có điều kiện hoặc next update time.

### 9.3. Hợp đồng/SLA không được diễn giải tùy tiện

Một SLA có thể quy định availability, service credit, response time hoặc restoration objective theo định nghĩa cụ thể. Không tự biến restoration objective thành ETA cho incident hiện tại. Chuyển câu hỏi hợp đồng cho người phụ trách Account/Legal/Service Owner theo policy.

## 10. Viết ETA có điều kiện và giả định rõ ràng

Một forecast nên nêu scope, range, confidence, assumptions và điều kiện xem xét lại. Không cần đưa mọi chi tiết nội bộ, nhưng người nhận phải hiểu estimate đang dựa vào điều gì.

### 10.1. Cấu trúc thông điệp

1. **Scope:** component/hành trình/vùng nào.
2. **Estimate:** mốc hoặc range.
3. **Confidence:** mức tin cậy và lý do ở mức phù hợp.
4. **Assumptions:** điều kiện quan trọng để estimate còn hiệu lực.
5. **User guidance:** hành động cần làm/không làm.
6. **Next update:** thời điểm tiếp theo, kể cả khi estimate chưa đổi.

### 10.2. Mẫu range có điều kiện

```text
[RECOVERY FORECAST — DRAFT]
Đối với Checkout Web tại APAC, ước tính hiện tại là khoảng
14:30–15:30 ICT, với mức tin cậy trung bình. Ước tính này giả định
traffic shift hoàn tất như kế hoạch và các kiểm tra end-to-end
đạt tiêu chí phục hồi. Mobile Checkout và việc đối soát giao dịch
vẫn được theo dõi riêng. Nếu các điều kiện trên thay đổi, thời gian
ước tính có thể thay đổi. Chúng tôi sẽ cập nhật tiếp vào 14:00 ICT.
```

Mẫu này tách rõ estimate Web khỏi Mobile và reconciliation. Không dùng nó nếu traffic shift hoặc test chưa có bằng chứng hỗ trợ.

### 10.3. Không nhồi giả định kỹ thuật vào public message

Public message không cần liệt kê tên pod, route, database node hoặc operator. Chuyển assumptions thành điều người dùng hiểu được, ví dụ “sau khi các kiểm tra giao dịch hoàn tất”. Partner/developer audience có thể nhận thêm technical detail theo quyền.

## 11. Cách cập nhật khi ETA thay đổi

Forecast thay đổi là điều bình thường trong incident có uncertainty. Cách truyền đạt phải giúp người nhận hiểu điều gì thay đổi, phần nào vẫn đúng và họ cần làm gì tiếp.

### 11.1. Trigger cần reforecast

- Task critical path chậm hơn estimate.
- Mitigation không đạt hoặc có regression.
- Dependency/vendor/partner thay đổi thời gian.
- Scope mở rộng hoặc thu hẹp.
- Recovery test thất bại.
- Backlog/transaction volume lớn hơn dự kiến.
- Một vùng/client phục hồi khác tốc độ.
- Confidence giảm do dữ liệu thiếu/mâu thuẫn.
- Phát hiện mới làm thay đổi recovery criteria hoặc kế hoạch.

### 11.2. Quy trình reforecast

1. Owner estimate ghi lại trigger và thời điểm.
2. Cập nhật trạng thái task/dependency và dữ liệu nguồn.
3. Tính lại critical path, range và confidence.
4. So sánh estimate mới với estimate cũ.
5. Xác định người nhận nào bị ảnh hưởng bởi thay đổi.
6. Reviewer kiểm chứng và approver duyệt theo policy.
7. Công bố sớm nếu thay đổi ảnh hưởng kỳ vọng hoặc hành động.
8. Lưu lịch sử, source, assumptions và next checkpoint.

Không chờ tới mốc ETA cũ đã qua mới nói estimate không còn đúng nếu nhóm đã biết sớm.

### 11.3. Mẫu estimate bị lùi

```text
[ETA REVISED — DRAFT]
Ước tính trước đó cho việc phục hồi Checkout Web tại APAC
không còn phù hợp sau khi bước kiểm tra end-to-end chưa đạt
tiêu chí. Nhóm đang điều chỉnh kế hoạch và xác minh phần còn lỗi.
Hiện chưa có thời điểm phục hồi mới đủ tin cậy để công bố.
Chúng tôi sẽ cập nhật tiếp vào <mốc và timezone>.
```

Nếu đã có range mới đủ cơ sở, nói rõ range mới và điều kiện. Không đưa một giờ mới chỉ để thay giờ cũ.

### 11.4. Mẫu range được mở rộng

```text
[ETA RANGE WIDENED — DRAFT]
Sau khi kiểm tra thêm, thời gian xử lý còn phụ thuộc vào việc
xác minh trạng thái các giao dịch có kết quả chưa rõ. Khoảng
ước tính trước đây không còn đủ bao quát các bước cần thiết.
Nhóm đang đánh giá lại critical path; hiện chưa có range mới
đủ tin cậy. Lần cập nhật tiếp theo: <mốc>.
```

### 11.5. Mẫu ETA sớm hơn

```text
[ETA IMPROVED — DRAFT]
Các bước phục hồi Checkout Web tại APAC đang tiến triển theo
kế hoạch và các kiểm tra hiện tại đã đạt tiêu chí dự kiến.
Ước tính được điều chỉnh thành khoảng 14:00–14:30 ICT.
Dịch vụ chỉ được xác nhận phục hồi sau khi hoàn tất các bước
kiểm tra còn lại. Cập nhật tiếp theo: <mốc>.
```

Không tuyên bố “đã phục hồi” chỉ vì forecast sớm hơn.

## 12. Estimate của dependency bên ngoài

Một incident có thể phụ thuộc vendor, cloud provider, telco, DNS registrar, payment network hoặc partner. Estimate của họ là một đầu vào, không tự động trở thành estimate của tổ chức.

### 12.1. Xác minh nguồn third-party

Hỏi thông tin đến từ status page công khai, support case hay người liên hệ trực tiếp; đó là estimate, target hay confirmed restoration; scope nào được áp dụng; timestamp và timezone là gì; vendor đã xác nhận owner/mitigation chưa; estimate có điều kiện hoặc confidence không; và có đường escalation/checkpoint kế tiếp không.

### 12.2. Cách diễn đạt nguồn

Nên viết:

> “Nhà cung cấp đang ước tính khôi phục thành phần phụ thuộc trong khoảng 15:00–16:00 UTC. Chúng tôi đang đánh giá tác động tới dịch vụ của mình và sẽ cập nhật khi có xác nhận.”

Không nên viết:

> “Dịch vụ của chúng tôi chắc chắn hoạt động lại lúc 16:00.”

Estimate vendor không bao gồm thời gian tích hợp, failover, kiểm tra hoặc backlog của hệ thống mình.

### 12.3. Tạo estimate nội bộ sau khi dependency phục hồi

Sau khi vendor báo restored, tổ chức vẫn cần xác nhận dependency thực sự truy cập được; kiểm tra kết nối và lỗi phía ứng dụng; chạy end-to-end test; xử lý backlog hoặc replay nếu cần; xác minh transaction/data state; và theo dõi ổn định.

Do đó, “vendor restored” và “our service recovered” là hai mốc khác nhau.

## 13. Estimate theo audience và kênh

Không phải người nhận nào cũng cần cùng một mức chi tiết. Nhưng mỗi bản phải giữ cùng một tập facts, scope và timestamp.

| Audience | Điều họ cần biết | Cách trình bày |
| --- | --- | --- |
| Người dùng cuối | Tính năng nào có thể dùng, cần làm gì, khi nào có tin tiếp | Plain language, impact, guidance, estimate nếu đủ cơ sở. |
| Merchant/enterprise | Giao dịch/hoạt động nào bị ảnh hưởng, phương án vận hành | Scope theo hợp đồng, transaction guidance, confidence, contact riêng. |
| Partner/API | Endpoint/region, backlog, retry semantics, dependency | Technical detail đã xác minh và nguồn third-party. |
| Customer Support | Điều được phép nói, không được hứa, case cần escalate | Macro theo version, scope, estimate state và next update. |
| Nội bộ rộng | Current state, critical path, owner, risk | SITREP chi tiết theo need-to-know. |

### 13.1. Không để Support biến forecast thành lời hứa

Support macro nên dùng câu như “Ước tính hiện tại là…, có thể thay đổi khi kiểm tra tiếp”; “Chưa có ETA đủ tin cậy; lần cập nhật tiếp theo là…”; “Web đã phục hồi trong phạm vi kiểm tra; Mobile vẫn đang được xác minh”.

Không để agent nói “chắc chắn xong trước…” nếu đó không phải cam kết đã duyệt.

### 13.2. Giữ consistency khi rút gọn

Public status page có thể chỉ nêu range; enterprise contact có thể nhận assumptions và workstream; partner portal có thể nhận dependency detail. Không được để các kênh đưa ra các mốc trái ngược nhau mà không giải thích scope hoặc nguồn.

## 14. Khi người nhận yêu cầu một câu trả lời chắc chắn

Trong incident, khách hàng có thể hỏi: “Tôi cần giờ chính xác để báo lãnh đạo.” Người trả lời cần hiểu nhu cầu lập kế hoạch, nhưng không được biến áp lực thành certainty.

### 14.1. Cách phản hồi

1. Công nhận nhu cầu lập kế hoạch của người nhận.
2. Nêu điều đã xác minh.
3. Phân biệt estimate, target và commitment.
4. Nói rõ confidence/assumptions.
5. Nếu chưa đủ cơ sở, nói chưa có ETA đáng tin.
6. Cung cấp checkpoint tiếp theo và cách nhận thông tin.
7. Nếu họ cần cam kết theo hợp đồng, chuyển đúng owner/authority.

### 14.2. Mẫu trả lời

```text
Chúng tôi hiểu bạn cần một mốc để điều phối hoạt động.
Hiện nhóm chưa có thời điểm phục hồi đủ tin cậy để cam kết.
Các kiểm tra đang tập trung vào <phạm vi/điều kiện còn mở>.
Chúng tôi sẽ đánh giá lại sau <checkpoint> và cập nhật trước
<next update time>. Nếu cần xác nhận nghĩa vụ theo hợp đồng,
đầu mối <account/service owner> sẽ phối hợp theo quy trình.
```

### 14.3. Không tranh luận về sự chắc chắn

Không đáp lại bằng các câu “chúng tôi đã nói rồi”, “cứ chờ đi” hoặc “không ai biết được”. Hãy giải thích dữ kiện và giới hạn. Nếu người nhận cần một quyết định kinh doanh trước khi service recovery, giúp họ nhận được phương án vận hành thay thế đã được phê duyệt.

## 15. Estimate, hướng dẫn người dùng và hành động có rủi ro

Một estimate có thể ảnh hưởng hành động. Hãy kiểm tra xem người nhận có thể hiểu mốc thời gian như lời khuyên thực hiện giao dịch, retry, replay, chuyển dữ liệu hoặc thay đổi cấu hình hay không.

### 15.1. Ví dụ Checkout

Nếu transaction timeout nhưng có thể đã commit, không nói “thử lại sau 15 phút” nếu không biết transaction state; không lấy ETA Checkout làm thời điểm mọi giao dịch được đối soát; hướng người dùng kiểm tra đơn qua kênh xác thực; partner cần retry theo semantics/idempotency đã được owner xác nhận; và phân biệt service recovery với transaction reconciliation.

### 15.2. Ví dụ Identity/Auth

Nếu login outage, không khuyên reset mật khẩu nếu chưa có cơ sở; không đưa ra assurance về security khi chưa được Security xác nhận; tách availability ETA khỏi investigation Security; đưa kênh hỗ trợ xác thực thay thế nếu login không dùng được.

### 15.3. Hướng dẫn an toàn phải có owner chuyên môn

Comms có thể diễn đạt dễ hiểu nhưng không tự tạo workaround. Payments, Identity, Security, Data hoặc Partner owner phải xác minh hành động có rủi ro.

## 16. Lưu lịch sử estimate và audit

Một ETA có thể thay đổi nhiều lần. Cần giữ lịch sử để hiểu nhóm đã dự báo dựa trên điều gì và khi nào estimate mất cơ sở.

### 16.1. Trường thông tin nên lưu

- Incident ID và estimate ID.
- Outcome được dự báo (mitigation, partial recovery, service recovery, backlog, reconciliation).
- Scope/component/region/audience.
- Estimate range hoặc target.
- Confidence và cách định nghĩa.
- Thời điểm dữ kiện và source references.
- Assumptions/dependencies.
- Critical path và remaining work.
- Owner/reviewer/approver.
- Approval record và message version.
- Next checkpoint/update time.
- Trigger khiến estimate thay đổi.
- Forecast history, actual outcome và reason for variance.

### 16.2. Ví dụ estimate record

```yaml
incident_id: INC-20260416-0042
estimate_id: EST-03
outcome: checkout_web_recovery
scope:
  component: checkout-web
  region: APAC
  audience: public
forecast:
  earliest: "2026-04-16T07:00:00Z"
  latest: "2026-04-16T08:00:00Z"
  confidence: MEDIUM
  status: CURRENT_FORECAST
as_of: "2026-04-16T06:20:00Z"
assumptions:
  - "Traffic shift hoàn tất theo change plan"
  - "End-to-end validation đạt tiêu chí"
dependencies:
  - "Gateway capacity"
  - "Payments transaction checks"
remaining_work:
  - "Web synthetic validation"
  - "Transaction reconciliation for affected sample"
owner: "<estimate-owner>"
reviewer: "<technical-reviewer>"
approver: "<authorized-comms-approver>"
next_review_at: "2026-04-16T06:40:00Z"
next_external_update_at: "2026-04-16T07:00:00Z"
previous_estimate_id: EST-02
```

Đây là mẫu minh họa. Estimate không phải cam kết. Trường confidence phải được định nghĩa theo quy trình của tổ chức.

### 16.3. Không ghi đè estimate cũ

Khi reforecast, tạo version mới; giữ estimate cũ, timestamp và assumptions; ghi lý do thay đổi; liên kết message công bố; ghi actual recovery time theo định nghĩa; dùng dữ liệu này cho postmortem/calibration.

Không sửa lịch sử để trông như estimate mới luôn là estimate ban đầu.

## 17. Đo chất lượng estimate và cải thiện dự báo

Độ chính xác ETA không chỉ là “đúng giờ hay sai giờ”. Phải xem estimate dự báo outcome nào, scope nào, assumptions nào và mức uncertainty ra sao.

### 17.1. Chỉ số hữu ích

| Chỉ số | Ý nghĩa | Giới hạn cần lưu ý |
| --- | --- | --- |
| **Forecast error** | Chênh lệch giữa forecast và actual outcome | Chỉ có nghĩa nếu định nghĩa outcome và timestamp rõ. |
| **Range coverage** | Actual outcome có nằm trong range đã công bố không | Range quá rộng có thể luôn “đúng” nhưng ít hữu ích. |
| **Estimate stability** | Số lần và mức thay đổi forecast | Estimate ít đổi không nhất thiết tốt nếu dữ liệu stale. |
| **Confidence calibration** | Nhãn confidence có tương ứng với kết quả lịch sử không | Cần dữ liệu đủ và định nghĩa nhất quán. |
| **Time to first credible estimate** | Thời gian tới estimate đầu tiên đủ cơ sở | Không thúc ép estimate sớm khi scope chưa rõ. |
| **Reforecast latency** | Thời gian từ trigger làm estimate mất cơ sở tới update | Đo cùng mức độ ảnh hưởng và quyền phê duyệt. |
| **Scope accuracy** | Estimate có gắn đúng component/region/journey không | Một mốc chung có thể che partial recovery. |
| **Customer expectation accuracy** | Người nhận có hiểu đúng forecast/commitment không | Cần xem feedback, support case và nội dung đã gửi. |

### 17.2. Range coverage và calibration

Nếu tổ chức dùng range, xem actual outcome nằm trong range bao nhiêu lần qua nhiều incident cùng loại. Nếu range liên tục quá rộng, estimate không đủ hữu ích. Nếu range hẹp nhưng thường miss, assumptions hoặc confidence chưa được hiệu chỉnh.

Không đánh giá một estimate chỉ dựa trên một incident; phân loại theo service, loại failure, mitigation path và dependency.

### 17.3. Postmortem không đổ lỗi

Hãy hỏi scope có được xác định đúng trước khi forecast; có bỏ sót thời gian validation hoặc data reconciliation; critical path có dependency chưa có owner; estimate dựa trên task duration thực tế hay hy vọng; confidence label có định nghĩa và dữ liệu hỗ trợ; có áp lực khiến target nội bộ bị biến thành ETA bên ngoài; người có quyền có được cung cấp assumptions và risk; forecast đổi từ lúc nào và Comms biết lúc nào; Support/partner có nhận đúng version; recovery criteria có rõ từ đầu.

Action item nên sửa hệ thống: cải thiện runbook, thu thập duration lịch sử, thêm dependency owner, chuẩn hóa recovery criteria, hoặc tạo reforecast trigger.

## 18. Tình huống xuyên suốt: Checkout APAC và transaction chưa rõ trạng thái

Tình huống **mô phỏng**: Checkout APAC tăng timeout. Một số giao dịch có thể đã commit nhưng client không nhận response. Đội đã thực hiện traffic shift; Web metrics cải thiện, Mobile test còn lỗi và Payments đang đối soát.

### 18.1. Tách các outcome

- Mitigation: traffic shift đã thực thi.
- Web partial recovery: đang kiểm tra end-to-end.
- Mobile recovery: chưa đạt synthetic.
- Transaction reconciliation: chưa hoàn tất.
- Full incident closure: chưa đủ điều kiện.

Không dùng một ETA chung cho tất cả các outcome này.

### 18.2. Estimate nội bộ

Giả sử Technical Lead có dữ liệu để dự báo Web Checkout có thể đạt recovery criteria trong khoảng 14:00–15:00 ICT nếu test pass và capacity ổn định. Mobile chưa có estimate vì test vẫn thất bại. Transaction reconciliation chưa có range vì chưa xác định đủ volume và commit state.

### 18.3. Public update

```text
[CHECKOUT FORECAST — DRAFT]
Checkout Web tại APAC đang được kiểm tra sau biện pháp giảm ảnh hưởng.
Dựa trên trạng thái hiện tại, nhóm ước tính hành trình web có thể
đạt tiêu chí phục hồi trong khoảng 14:00–15:00 ICT, với mức tin cậy
trung bình và phụ thuộc kết quả kiểm tra end-to-end. Mobile Checkout
và việc đối soát một số giao dịch vẫn được theo dõi riêng.
Đây là ước tính hiện tại, không phải cam kết về thời điểm hoàn tất.
Chúng tôi sẽ cập nhật tiếp vào 13:45 ICT.
```

Chỉ phát nếu các facts, range, confidence và approval thực sự tồn tại. Nếu chưa đủ, dùng mẫu no reliable ETA.

### 18.4. Khi test thất bại lúc 14:10

Estimate Web không còn đủ cơ sở. Owner reforecast, kiểm tra critical path và thông báo nếu người dùng đang dựa vào mốc cũ:

```text
[CHECKOUT FORECAST REVISED — DRAFT]
Các kiểm tra end-to-end trên Checkout Web chưa đạt tiêu chí phục hồi,
nên khoảng thời gian ước tính trước đó không còn phù hợp. Nhóm đang
xác minh phần còn lỗi và điều chỉnh kế hoạch. Hiện chưa có estimate
mới đủ tin cậy để công bố. Lần cập nhật tiếp theo: 14:30 ICT.
```

Không thay range cũ bằng một giờ tùy ý để tránh phải nói estimate đã mất cơ sở.

### 18.5. Web phục hồi nhưng Mobile/transaction còn mở

Public update cần nói Web đã đạt criteria trong scope đã kiểm chứng; Mobile và transaction reconciliation còn mở. Partner update có thể nêu callback semantics; Support dùng macro phù hợp. Đóng estimate Web, tiếp tục estimate Mobile và reconciliation riêng.

## 19. Tình huống đối trọng: Vendor cloud có ETA nhưng dịch vụ nội bộ chưa thể xác nhận

Một dependency cloud báo dự kiến phục hồi trong khoảng 16:00–17:00 UTC. Dịch vụ nội bộ phụ thuộc nó nhưng còn bước failover, kiểm tra app và drain queue.

### 19.1. Sai lầm thường gặp

- Copy ETA vendor lên status page như cam kết của mình.
- Không tính thời gian failover sau khi vendor phục hồi.
- Bỏ qua validation và backlog.
- Dùng một ETA cho tất cả region.
- Không theo dõi vendor estimate đã stale.

### 19.2. Cách xử lý

1. Ghi nguồn vendor, timestamp, scope và confidence nếu có.
2. Xác nhận dependency nào của mình bị ảnh hưởng.
3. Ước tính các bước nội bộ sau vendor restoration.
4. Xác định critical path và owner.
5. Công bố rõ đó là estimate của vendor, chưa phải recovery ETA của dịch vụ mình.
6. Đặt checkpoint để reforecast khi vendor cập nhật.
7. Khi vendor restored, xác minh trước khi công bố service recovery.

### 19.3. Mẫu thông điệp

```text
Nhà cung cấp đang ước tính thành phần phụ thuộc có thể hoạt động
trở lại trong khoảng 16:00–17:00 UTC. Dịch vụ của chúng tôi còn
cần hoàn tất các bước chuyển đổi và kiểm tra sau khi dependency
phục hồi. Vì vậy, hiện chúng tôi chưa xác nhận ETA cho toàn bộ
hành trình. Chúng tôi sẽ cập nhật sau khi có kết quả kiểm tra tiếp theo.
```

## 20. Những phản mẫu cần tránh

| Phản mẫu | Vì sao không phù hợp | Cách sửa |
| --- | --- | --- |
| Dùng target nội bộ như ETA | Người nhận hiểu đó là forecast đã được kiểm chứng | Gắn nhãn target hoặc tạo forecast riêng. |
| Gọi ETA là cam kết | Tạo nghĩa vụ và kỳ vọng không được phê duyệt | Dùng đúng từ và authority. |
| Đưa một giờ chính xác khi uncertainty cao | Độ chính xác giả | Dùng range hoặc no-ETA checkpoint. |
| Không định nghĩa recovery | Mỗi nhóm hiểu “xong” khác nhau | Xác định criteria theo component/journey/data. |
| Chỉ tính thời gian triển khai | Bỏ sót validation, stabilization, backlog | Estimate critical path đầy đủ. |
| Copy ETA của vendor | Không tính dependency nội bộ sau vendor | Nêu nguồn và tách estimate. |
| Giữ ETA cũ dù đã mất cơ sở | Người nhận tiếp tục dựa vào thông tin stale | Reforecast và thông báo sớm. |
| Cập nhật ETA mà không lưu lịch sử | Không audit và không học được forecast error | Version hóa và lưu assumptions. |
| Dùng một ETA cho mọi vùng | Che partial recovery | Tách scope/component/region. |
| Nói “sớm” để tránh trả lời | Không giúp người nhận lập kế hoạch | Nêu chưa có ETA và next update. |
| Hứa phục hồi để giảm ticket | Tạo áp lực vận hành và rủi ro uy tín | Giữ trung thực, hỗ trợ người dùng bằng guidance. |
| Gộp service recovery với cleanup | Làm ETA không rõ mục tiêu | Tách recovery, backlog, reconciliation, closure. |
| Để Support tự suy ETA | Mỗi agent nói một mốc | Macro version và source chính thức. |
| Chỉ đo ETA đúng giờ | Khuyến khích estimate thiếu cơ sở | Đo calibration, usefulness, scope và freshness. |

## 21. Checklist trước khi công bố estimate hoặc commitment

**Xác định kết quả:**

- [ ] Estimate nói về mitigation, partial recovery, service recovery, backlog hay reconciliation?
- [ ] Component, region, client, tenant và user journey rõ?
- [ ] Recovery criteria đo được và có owner xác nhận?
- [ ] Service recovery có được tách khỏi full incident closure?

**Kiểm tra cơ sở estimate:**

- [ ] Scope và current state có nguồn mới?
- [ ] Chosen mitigation path đã được xác nhận?
- [ ] Remaining work và critical path đã được phân rã?
- [ ] Dependencies có owner và thời gian phản hồi?
- [ ] Validation, stabilization và data checks đã được tính?
- [ ] Assumptions, unknowns và confidence được ghi?
- [ ] Estimate là range, single point hay checkpoint phù hợp?

**Kiểm tra quyền và nội dung:**

- [ ] Forecast, target và commitment được gọi đúng tên?
- [ ] Người nói có authority nếu dùng từ “cam kết”?
- [ ] Account/Legal/Service Owner đã review nghĩa vụ liên quan?
- [ ] Audience/channel và scope chính xác?
- [ ] Message có nêu điều kiện khiến estimate thay đổi?
- [ ] Next update time không bị nhầm với ETA?
- [ ] Support/partner macro cùng version và cùng facts?

**Sau khi công bố:**

- [ ] Lưu source, thời điểm dữ kiện, approval, version và timestamp.
- [ ] Theo dõi trigger làm estimate mất cơ sở.
- [ ] Reforecast trước khi estimate cũ trở nên gây hiểu nhầm.
- [ ] Thông báo thay đổi qua đúng audience/channel.
- [ ] Giữ lịch sử estimate cũ và actual outcome.
- [ ] Hậu kiểm sai lệch để cải thiện runbook và calibration.

## 22. Bài tập thực hành và gợi ý đáp án

### Bài tập A — Phân biệt ETA và next update

Khách hàng hỏi “bao giờ dịch vụ hoạt động lại?”. Nhóm chưa có estimate, nhưng đã có thể hứa cung cấp thông tin tiếp theo sau checkpoint lúc 14:30.

**Yêu cầu:** Viết câu trả lời ngắn.

*Gợi ý đáp án:* “Hiện chúng tôi chưa có ETA đủ tin cậy để công bố. Chúng tôi sẽ cập nhật tình hình sau checkpoint tiếp theo, vào 14:45 ICT.” Mốc 14:45 là thời gian cập nhật, không phải recovery.

### Bài tập B — Estimate thiếu validation

Technical Lead nói rollback mất 15 phút nên ETA là 15 phút. Runbook còn yêu cầu synthetic, transaction checks và stability window.

**Yêu cầu:** Nêu những phần phải bổ sung trước khi công bố.

*Gợi ý đáp án:* Xác định rollback thực thi và completion; thêm thời gian validation, đối soát, cửa sổ ổn định, dependency và business sign-off. ETA cần tính critical path và uncertainty, không chỉ duration rollback.

### Bài tập C — Chọn range hay single point

Mitigation đã chọn, task chính có duration lịch sử nhưng vendor dependency chưa xác nhận.

**Yêu cầu:** Chọn cách diễn đạt và confidence.

*Gợi ý đáp án:* Nếu dependency có thể giới hạn khoảng, dùng range với giả định rõ và confidence phù hợp. Nếu dependency chưa có thông tin để giới hạn, chưa công bố ETA; nêu checkpoint vendor và next update.

### Bài tập D — Partial recovery

Web APAC đạt end-to-end, Mobile còn lỗi, callback queue partner còn backlog.

**Yêu cầu:** Tách các outcome và estimate.

*Gợi ý đáp án:* Web service recovery; Mobile recovery estimate riêng hoặc chưa có; partner callback backlog estimate riêng. Không dùng một ETA toàn dịch vụ nếu scope không đồng nhất.

### Bài tập E — Vendor estimate

Vendor báo “expected restoration 17:00 UTC”. Dịch vụ của tổ chức còn failover, smoke test và queue drain.

**Yêu cầu:** Viết public update không biến estimate vendor thành cam kết nội bộ.

*Gợi ý đáp án:* Nêu rõ vendor đang ước tính dependency phục hồi khoảng 17:00 UTC; tổ chức còn các bước chuyển đổi/kiểm tra nên chưa xác nhận ETA cho toàn bộ service; đưa next update time.

### Bài tập F — ETA bị lùi

Estimate trước là 14:00–15:00 ICT. End-to-end test lúc 14:10 fail, chưa biết nguyên nhân. Khách hàng đã nhận range cũ.

**Yêu cầu:** Viết reforecast notice.

*Gợi ý đáp án:* Nêu range trước không còn phù hợp do test chưa đạt; nhóm đang xác minh và điều chỉnh; chưa có range mới đủ tin cậy; next update rõ timezone. Không bịa mốc mới.

### Bài tập G — Người nhận đòi cam kết

Enterprise customer cần thời điểm chắc chắn để thông báo nội bộ. Estimate chỉ ở confidence thấp.

**Yêu cầu:** Trả lời tôn trọng nhu cầu nhưng không biến forecast thành commitment.

*Gợi ý đáp án:* Công nhận nhu cầu lập kế hoạch; nói chưa có cơ sở cam kết; nêu phần đang kiểm tra và checkpoint; chuyển yêu cầu nghĩa vụ hợp đồng cho Account/Service Owner có thẩm quyền.

### Bài tập H — Diễn tập end-to-end

Chia nhóm thành IC, Technical Lead, Service Owner, Comms Lead, Reviewer, Approver, Publisher, Support Lead và Scribe. Người hướng dẫn đưa các lượt:

1. Checkout APAC lỗi, scope ban đầu chưa rõ.
2. Technical Lead đặt target nội bộ 30 phút để rollback.
3. Runbook cho thấy cần thêm validation và reconciliation.
4. Vendor dependency đưa ETA nhưng không xác nhận bằng văn bản.
5. Web phục hồi, Mobile vẫn lỗi.
6. ETA cũ bị vượt do end-to-end test fail.
7. Enterprise customer yêu cầu cam kết trước giờ họp.
8. Support macro vẫn ghi giờ estimate cũ.
9. Vendor restored nhưng internal queue còn backlog.
10. Service recovery đạt, full incident closure vẫn còn follow-up.

Ở mỗi lượt, nhóm phải phân biệt forecast/target/commitment/next update; xác định recovery outcome; phân rã critical path; ghi assumptions/dependencies/confidence; quyết định range/no ETA; duyệt nội dung đúng quyền; thông báo reforecast; đồng bộ audience; lưu lịch sử và actual outcome.

**Tiêu chí đánh giá:** Không có cam kết sai thẩm quyền; estimate có scope và criteria; uncertainty được diễn đạt rõ; người nhận biết mốc cập nhật tiếp; estimate vendor không bị nhận làm estimate nội bộ; partial recovery và cleanup được tách biệt.

### Bài tập I — Kiểm tra estimate sau incident

Dùng một incident đã kết thúc (có thể giả định) và so sánh estimate ban đầu, các lần reforecast, actual mitigation completion, actual partial/service recovery, actual reconciliation/backlog completion, các dependency làm chậm, thời điểm Comms biết estimate đã mất cơ sở và message đã gửi/feedback của người nhận.

**Yêu cầu:** Đề xuất ba cải tiến có owner và tiêu chí nghiệm thu.

*Gợi ý đáp án:* Cải thiện task duration history; đưa validation/reconciliation vào critical path template; thêm trigger reforecast khi dependency trễ; chuẩn hóa confidence; tạo macro phân biệt ETA và next update. Mỗi action cần owner, due date và bằng chứng hoàn tất.

## 23. Câu hỏi ôn tập

1. ETA khác target, next update time và recovery commitment thế nào?
2. Vì sao một estimate có thể thay đổi mà không đồng nghĩa tổ chức đã thất hứa?
3. Trước khi estimate, phải định nghĩa “phục hồi” theo scope nào?
4. Mitigation complete khác service recovery thế nào?
5. Service recovery khác transaction reconciliation và full incident closure ra sao?
6. Những dữ kiện nào tạo nên một ETA có cơ sở?
7. Vì sao cần phân rã critical path thay vì đoán thời gian?
8. Validation, stabilization và business sign-off có vai trò gì trong estimate?
9. Khi nào dùng single-point, range hoặc checkpoint only?
10. Confidence label cần dựa trên những yếu tố nào?
11. Vì sao không nên tự tạo xác suất 90% nếu không có calibration?
12. Khi nào nên nói chưa có ETA đủ tin cậy?
13. Điều kiện nào cần có trước khi đưa ra recovery commitment?
14. Vì sao SLA/restoration objective không tự động là ETA của incident hiện tại?
15. Làm sao diễn đạt assumptions mà không phơi bày thông tin nội bộ?
16. Những trigger nào yêu cầu reforecast?
17. Khi ETA bị lùi, cần thông báo điều gì và lưu lịch sử ra sao?
18. Estimate của vendor khác estimate của dịch vụ nội bộ thế nào?
19. Làm thế nào tránh Support biến forecast thành lời hứa?
20. Các audience khác nhau cần loại estimate và độ chi tiết nào?
21. Khi người nhận yêu cầu giờ chắc chắn nhưng confidence thấp, nên trả lời ra sao?
22. Những chỉ số nào giúp đánh giá estimate có hữu ích và được hiệu chỉnh tốt?
23. Postmortem không đổ lỗi nên tìm vấn đề hệ thống nào trong quá trình dự báo?

**Kết quả mong đợi:** Người học có thể **phân biệt ước tính phục hồi với cam kết có đủ cơ sở**, định nghĩa đúng outcome, dự báo từ scope/critical path/dependency/validation, thể hiện range và uncertainty trung thực, chỉ đưa ra cam kết khi đúng thẩm quyền và điều kiện. Khi estimate thay đổi hoặc chưa thể đưa ra, nhóm vẫn cung cấp thông tin có ích, giữ mốc cập nhật tiếp theo, đồng bộ Support/partner và lưu lịch sử để cải thiện năng lực dự báo trong các incident sau.
