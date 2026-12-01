# Xử lý bất đồng về rủi ro hoặc trách nhiệm vận hành

Khi chuẩn bị đưa một dịch vụ vào production, các đội có thể không đồng ý về việc một rủi ro có thể chấp nhận được hay chưa, ai phải xử lý một phụ thuộc, hoặc đội nào chịu trách nhiệm khi có sự cố ngoài giờ. Ví dụ, đội phát triển cho rằng database thuộc trách nhiệm của đội nền tảng; đội nền tảng cho rằng ứng dụng phải tự xử lý retry và khôi phục dữ liệu. Nếu hai bên không thống nhất, một khoảng trống vận hành có thể tồn tại ngay cả khi từng đội đều cho rằng phần việc của mình đã hoàn thành.

**Bất đồng về rủi ro hoặc trách nhiệm vận hành** là tình huống các bên liên quan có nhận định, kỳ vọng hoặc cách hiểu khác nhau về mức độ rủi ro, quyền sở hữu, nghĩa vụ xử lý hay quyết định cần đưa ra. Mục tiêu xử lý bất đồng là làm rõ sự kiện và giả định, xác định người có thẩm quyền quyết định, thống nhất biện pháp kiểm soát và ghi lại trách nhiệm cùng thời hạn. Việc bất đồng được xử lý tốt giúp dịch vụ có thể được đánh giá và bàn giao an toàn, thay vì để các vấn đề chưa rõ ràng chuyển sang production.

Trong module DevOps Reliability Operations, quy trình xử lý bất đồng hỗ trợ việc đánh giá mức sẵn sàng vận hành. Nó kết nối service ownership, phân tích tác động, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố với cơ chế ra quyết định của tổ chức. Operational Readiness Review (ORR) cần có cách xử lý rõ khi bằng chứng hoặc ý kiến giữa các đội chưa thống nhất.

## 1. Nhận diện đúng loại bất đồng

Không phải mọi bất đồng đều giống nhau. Trước khi chọn người giải quyết hoặc tổ chức cuộc họp, cần xác định các bên đang không thống nhất về điều gì.

| Loại bất đồng | Biểu hiện | Ví dụ |
|---|---|---|
| Mức độ rủi ro | Các bên đánh giá khác nhau về khả năng xảy ra hoặc hậu quả | Đội sản phẩm cho rằng downtime 30 phút có thể chấp nhận; vận hành cho rằng sẽ làm gián đoạn quy trình quan trọng |
| Quyền sở hữu | Không rõ đội nào chịu trách nhiệm cho dịch vụ hoặc một thành phần | Đội ứng dụng và đội nền tảng đều cho rằng đội kia phải trực database |
| Phạm vi trách nhiệm | Các bên hiểu khác nhau về việc ai phải thực hiện một công việc | Đội phát triển viết runbook nhưng cho rằng vận hành phải kiểm thử; vận hành cho rằng owner dịch vụ phải xác nhận |
| Tiêu chí sẵn sàng | Các bên không thống nhất điều kiện cần đạt trước production | Một bên xem cảnh báo là đủ; bên khác yêu cầu chứng minh alert routing đến người trực |
| Quyền quyết định | Không rõ ai có quyền chấp nhận rủi ro, hoãn phát hành hoặc rollback | Product owner muốn tiếp tục triển khai nhưng chưa xác định người có quyền chấp nhận rủi ro độ tin cậy |
| Bằng chứng và giả định | Kết luận dựa trên dữ liệu khác nhau hoặc giả định chưa kiểm chứng | Một đội dựa vào kết quả load test cũ, đội kia có số liệu lưu lượng mới |
| Mức ưu tiên và nguồn lực | Các bên đồng ý về vấn đề nhưng bất đồng về thời hạn hoặc nguồn lực xử lý | Đội dịch vụ muốn sửa alert trước phát hành, đội nền tảng chỉ có thể hỗ trợ ở đợt sau |

Một cuộc trao đổi dễ đi vào vòng lặp nếu các bên tranh luận về kết luận nhưng chưa thống nhất câu hỏi đang cần trả lời. Chẳng hạn, “hệ thống có đủ an toàn không?” quá rộng. Có thể chuyển thành câu hỏi cụ thể: “Khi database chính mất kết nối, dịch vụ có phục hồi trong RTO đã được phê duyệt không, và kết quả kiểm thử nào chứng minh điều đó?”

### Phân biệt bất đồng kỹ thuật và bất đồng về quyền hạn

Bất đồng kỹ thuật thường cần dữ liệu, thử nghiệm hoặc đánh giá chuyên môn để làm rõ. Bất đồng về quyền hạn cần xác định người chịu trách nhiệm và người có quyền quyết định theo chính sách của tổ chức. Một cuộc kiểm thử có thể chứng minh phương án failover không hoạt động, nhưng không tự xác định ai có quyền hoãn phát hành. Ngược lại, chỉ định một người phê duyệt không thể thay thế bằng chứng kỹ thuật còn thiếu.

Có thể một tình huống chứa cả hai loại. Ví dụ, các đội tranh luận ai phải xử lý cảnh báo database vì chưa thống nhất ranh giới dịch vụ và mô hình hỗ trợ. Khi đó cần làm rõ cả thiết kế kỹ thuật, hợp đồng vận hành nội bộ và trách nhiệm on-call.

## 2. Nguyên tắc giải quyết bất đồng

Quy trình xử lý cần bảo đảm quyết định dựa trên rủi ro thực tế, có người chịu trách nhiệm và có thể truy vết sau này.

**Tập trung vào dịch vụ và người dùng.** Tranh luận cần hướng đến tác động của sự cố đối với khách hàng, dữ liệu và hoạt động kinh doanh. Không nên biến bất đồng thành việc bảo vệ phạm vi công việc hoặc đánh giá cá nhân.

**Dùng bằng chứng có thể kiểm tra.** Ưu tiên telemetry, kết quả kiểm thử, sơ đồ phụ thuộc, hợp đồng, runbook đã diễn tập và dữ liệu sự cố. Phân biệt rõ sự kiện đã xác nhận với giả định, dự báo hoặc ý kiến chuyên môn.

**Làm rõ thẩm quyền trước khi quyết định.** Người đưa ra khuyến nghị, người chịu trách nhiệm thực hiện và người chấp nhận rủi ro có thể là các vai trò khác nhau. Quyết định cần đúng cấp có thẩm quyền và tuân thủ chính sách hiện hành.

**Đánh giá rủi ro còn lại.** Nếu không thể loại bỏ rủi ro ngay, cần xác định tác động, khả năng xảy ra, biện pháp giảm thiểu, thời hạn và người chịu trách nhiệm. Không được coi việc ghi nhận rủi ro là đã giải quyết rủi ro.

**Giữ an toàn trong thời gian chờ quyết định.** Khi bất đồng liên quan đến một nguy cơ có thể gây tác động lớn, cần có biện pháp tạm thời phù hợp như giới hạn lưu lượng, tắt tính năng, hoãn phát hành hoặc tăng cường giám sát theo thẩm quyền.

**Ghi nhận và xem xét lại.** Quyết định cần có lý do, bằng chứng, người phê duyệt, owner hành động và thời điểm rà soát. Khi điều kiện thay đổi, quyết định cũ phải được xem xét lại.

## 3. Phân định vai trò và quyền quyết định

Một nguyên nhân phổ biến của bất đồng là tổ chức chỉ ghi tên đội liên quan nhưng chưa làm rõ ai thực hiện, ai chịu trách nhiệm cuối cùng và ai có quyền phê duyệt. Ma trận RACI có thể giúp phân công, nhưng cần kết hợp với quy tắc ra quyết định và escalation.

### Các vai trò thường tham gia

| Vai trò | Trách nhiệm trong xử lý bất đồng |
|---|---|
| Service owner | Chịu trách nhiệm tổng thể về dịch vụ, điều phối các đội liên quan, bảo đảm các khoảng trống có owner |
| Technical lead / engineering owner | Cung cấp đánh giá kỹ thuật, kiến trúc, giới hạn và phương án xử lý |
| Operations / SRE | Đánh giá khả năng giám sát, trực, ứng phó, phục hồi và tính khả thi của runbook |
| Business owner / process owner | Xác nhận tác động kinh doanh, mức gián đoạn có thể chấp nhận và ưu tiên nghiệp vụ |
| Security / privacy / compliance | Đánh giá rủi ro thuộc chuyên môn, chính sách và yêu cầu bắt buộc trong phạm vi phụ trách |
| Incident commander | Điều phối phản ứng trong sự cố đang diễn ra, ưu tiên giảm tác động và phân công hành động |
| Risk owner | Chịu trách nhiệm theo dõi rủi ro trong hoạt động; bảo đảm biện pháp xử lý được thực hiện |
| Risk approver / accountable executive | Chấp nhận hoặc từ chối rủi ro theo giới hạn thẩm quyền được giao |
| ORR facilitator | Điều phối cuộc rà soát, bảo đảm ý kiến, bằng chứng, quyết định và hành động được ghi lại |

Một người có thể kiêm nhiều vai trò ở tổ chức nhỏ, nhưng cần nói rõ vai trò nào đang được thực hiện trong từng quyết định. Người đề xuất chấp nhận rủi ro không mặc nhiên có quyền phê duyệt rủi ro đó.

### Ví dụ ma trận RACI

RACI mô tả ai thực hiện (Responsible), ai chịu trách nhiệm cuối cùng (Accountable), ai được tham vấn (Consulted) và ai cần được thông báo (Informed). Bảng sau là ví dụ tham khảo, tổ chức cần điều chỉnh theo mô hình quản trị của mình.

| Hoạt động | Service owner | Operations / SRE | Business owner | Security | Risk approver |
|---|---|---|---|---|---|
| Mô tả rủi ro dịch vụ | A/R | C | C | C | I |
| Đánh giá khả năng vận hành | A | R | C | C | I |
| Xác nhận tác động kinh doanh | C | C | A/R | C | I |
| Đánh giá rủi ro bảo mật | C | C | I | A/R | I |
| Đề xuất biện pháp giảm thiểu | A | R | C | C | I |
| Chấp nhận rủi ro còn lại | R (đề xuất) | C | C | C | A |
| Theo dõi hành động sau ORR | A | R | C | C | I |

Ma trận không tự tạo ra thẩm quyền pháp lý hoặc quyền phê duyệt. Tổ chức cần tham chiếu chính sách risk management, security, change management và incident management hiện hành để xác định ai có quyền cuối cùng.

### Phân biệt quyền vận hành và quyền chấp nhận rủi ro

Người trực có thể cần quyền thực hiện hành động khẩn cấp như cô lập một thành phần hoặc rollback theo runbook. Quyền này khác với quyền chấp nhận rủi ro kinh doanh còn lại khi quyết định tiếp tục phát hành. Một kỹ sư có thể phát hiện rủi ro và đề xuất hoãn triển khai, nhưng việc chấp nhận rủi ro có thể thuộc business owner hoặc cấp điều hành theo chính sách.

Tương tự, incident commander điều phối ứng phó trong sự cố, nhưng không nhất thiết là người có quyền chấp nhận mọi hệ quả pháp lý, tài chính hoặc bảo mật. Cần ghi rõ quyền hành động khẩn cấp, quyền phê duyệt thay đổi và quyền chấp nhận rủi ro trong quy trình liên quan.

## 4. Quy trình xử lý bất đồng theo từng bước

Một quy trình rõ ràng giúp tránh kéo dài tranh luận và bảo đảm mỗi bất đồng kết thúc bằng quyết định hoặc một bước escalation cụ thể.

1. **Ghi nhận vấn đề trung lập.** Mô tả quyết định đang bị vướng, các bên liên quan, thời điểm cần quyết định và dịch vụ hoặc người dùng có thể bị ảnh hưởng. Tránh gán động cơ hoặc quy lỗi cho một đội.
2. **Làm rõ câu hỏi cần quyết định.** Chuyển nhận định chung thành câu hỏi có phạm vi, ví dụ “Ai chịu trách nhiệm nhận cảnh báo P1 ngoài giờ?” hoặc “Có thể phát hành khi chưa hoàn thành thử restore hay không?”
3. **Thu thập dữ kiện và giả định.** Ghi lại bằng chứng hiện có, nguồn, thời điểm, giới hạn và dữ liệu còn thiếu. Yêu cầu mỗi bên trình bày căn cứ cho nhận định của mình.
4. **Đánh giá tác động và mức rủi ro.** Xem xét người dùng, quy trình kinh doanh, dữ liệu, bảo mật, phụ thuộc, khả năng phát hiện và thời gian phục hồi. Đánh giá rủi ro trước và sau biện pháp kiểm soát.
5. **Xác định lựa chọn.** Có thể sửa trước phát hành, giới hạn phạm vi, dùng biện pháp giảm thiểu tạm thời, thử nghiệm bổ sung, hoãn phát hành hoặc chấp nhận rủi ro trong giới hạn được phép.
6. **Chọn người có thẩm quyền quyết định.** Đối chiếu ma trận trách nhiệm và chính sách liên quan. Nếu vượt giới hạn quyền hạn của nhóm, chuyển cấp có thẩm quyền thay vì tự thỏa thuận.
7. **Ghi quyết định và điều kiện.** Ghi rõ kết luận, lý do, bằng chứng, rủi ro còn lại, người phê duyệt, owner hành động, hạn hoàn thành và điều kiện phải xem xét lại.
8. **Theo dõi đến khi đóng.** Xác minh hành động đã hoàn thành bằng bằng chứng. Nếu không đạt hạn hoặc xuất hiện dữ kiện mới, kích hoạt escalation hoặc xem xét lại quyết định.

~~~mermaid
flowchart TD
    A["Phát hiện bất đồng"] --> B["Mô tả câu hỏi và phạm vi"]
    B --> C["Thu thập bằng chứng và giả định"]
    C --> D["Đánh giá tác động và rủi ro"]
    D --> E["Xác định lựa chọn và biện pháp kiểm soát"]
    E --> F{"Nhóm có đủ thẩm quyền quyết định?"}
    F -->|"Có"| G["Ra quyết định và ghi điều kiện"]
    F -->|"Không"| H["Escalate tới cấp có thẩm quyền"]
    H --> G
    G --> I["Giao owner và thời hạn"]
    I --> J["Xác minh hành động"]
    J --> K{"Rủi ro đã được xử lý?"}
    K -->|"Có"| L["Đóng bất đồng"]
    K -->|"Chưa"| D
~~~

### Giữ cuộc trao đổi có cấu trúc

Người điều phối nên yêu cầu mỗi bên trả lời cùng một bộ câu hỏi:

- Vấn đề cụ thể là gì và dịch vụ nào bị ảnh hưởng?
- Nhận định dựa trên dữ liệu hoặc chính sách nào?
- Điều gì đã được xác minh, điều gì vẫn là giả định?
- Kịch bản xấu nhất hợp lý là gì và ai chịu tác động?
- Biện pháp nào có thể giảm rủi ro trong thời gian ngắn?
- Ai có quyền đưa ra quyết định và quyết định cần có trước thời điểm nào?

Nếu bất đồng xuất phát từ thuật ngữ, cần thống nhất định nghĩa trước. Ví dụ, “đã có backup” có thể có nghĩa là job backup chạy thành công, nhưng bên vận hành có thể đang hỏi liệu restore đã được thử hay chưa. Làm rõ câu hỏi thường giúp thu hẹp bất đồng mà không cần escalation.

## 5. Escalation khi không thể thống nhất

Escalation là việc chuyển vấn đề đến cấp hoặc vai trò có thẩm quyền cao hơn khi nhóm hiện tại không thể giải quyết trong phạm vi được giao. Escalation không nên được dùng như lời đe dọa hoặc cách né tránh trao đổi chuyên môn. Nó là một phần bình thường của quản trị rủi ro.

### Khi nào cần escalation?

Nên chuyển cấp khi xảy ra một trong các tình huống:

- Bất đồng vượt quá thẩm quyền hoặc giới hạn chấp nhận rủi ro của các bên hiện tại.
- Có nguy cơ tác động nghiêm trọng đến an toàn, bảo mật, dữ liệu, khách hàng hoặc nghĩa vụ tuân thủ.
- Không xác định được owner hoặc không có đội nhận trách nhiệm cho một năng lực vận hành thiết yếu.
- Các bên không thể thống nhất mức độ tác động hoặc độ tin cậy của bằng chứng.
- Quyết định bị trì hoãn vượt thời hạn có thể ảnh hưởng đến lịch phát hành hoặc khả năng kiểm soát rủi ro.
- Biện pháp giảm thiểu tạm thời không đủ hoặc không thể duy trì an toàn.
- Có xung đột giữa mục tiêu kinh doanh và chính sách bắt buộc.

### Chuyển cấp theo loại vấn đề

| Vấn đề | Tuyến xử lý phù hợp |
|---|---|
| Chi tiết kỹ thuật hoặc ranh giới thành phần | Technical lead, service owner và owner của nền tảng liên quan |
| Mô hình trực, cảnh báo và khả năng phục hồi | Operations lead / SRE lead và service owner |
| Tác động đến quy trình kinh doanh | Business owner hoặc process owner |
| Bảo mật, quyền riêng tư hoặc tuân thủ | Security, privacy hoặc compliance owner theo quy trình |
| Rủi ro vượt ngưỡng chấp nhận của nhóm | Risk owner và cấp phê duyệt được ủy quyền |
| Xung đột nguồn lực giữa nhiều đội | Engineering manager, platform lead hoặc lãnh đạo chịu trách nhiệm |
| Sự cố production đang diễn ra | Incident commander và incident escalation chain |

Không phải mọi bất đồng đều cần chuyển lên cấp điều hành. Hãy chuyển đến đúng vai trò có chuyên môn và thẩm quyền. Một vấn đề kỹ thuật chưa rõ có thể cần thử nghiệm; một vấn đề về giới hạn chấp nhận rủi ro cần người có quyền phê duyệt; một sự cố đang diễn ra cần incident command để phối hợp tức thời.

### Thông tin cần có khi escalation

Yêu cầu escalation nên ngắn gọn nhưng đủ để người nhận quyết định:

- Dịch vụ và quy trình kinh doanh liên quan.
- Quyết định đang bị vướng và thời hạn cần quyết định.
- Các bên liên quan cùng quan điểm của từng bên.
- Bằng chứng, giả định và dữ liệu còn thiếu.
- Kịch bản tác động, mức độ nghiêm trọng và rủi ro còn lại.
- Các lựa chọn, chi phí hoặc hệ quả của từng lựa chọn.
- Biện pháp tạm thời đang áp dụng.
- Quyết định hoặc nguồn lực cụ thể cần từ cấp nhận escalation.

Nếu cần phản hồi khẩn cấp, hãy sử dụng kênh escalation đã được tổ chức quy định. Ticket hoặc tài liệu ORR là nơi lưu dấu vết, không thay thế kênh liên lạc khẩn cấp trong một sự cố đang ảnh hưởng đến người dùng.

## 6. Quản lý rủi ro trong thời gian chưa có quyết định cuối cùng

Không phải bất đồng nào cũng được giải quyết ngay. Trong thời gian chờ, tổ chức cần đánh giá liệu dịch vụ có thể tiếp tục hoạt động hoặc triển khai trong phạm vi kiểm soát hay không.

Các biện pháp tạm thời có thể gồm:

- Hoãn phát hành hoặc giới hạn nhóm người dùng được tiếp cận.
- Dùng feature flag để tắt chức năng có rủi ro.
- Giới hạn lưu lượng, request rate hoặc kích thước tác vụ.
- Tăng cường dashboard, cảnh báo và giám sát thủ công có người trực cụ thể.
- Chuẩn bị rollback, failover hoặc phương án chuyển về chế độ suy giảm.
- Bổ sung kiểm tra dữ liệu, đối soát hoặc backup trước khi thực hiện thay đổi.
- Xác định người trực, người có quyền quyết định và thời điểm đánh giá lại.

Biện pháp tạm thời phải có owner, thời hạn và điều kiện kết thúc. Một cảnh báo cần người theo dõi phải ghi rõ người nhận và cách phản hồi. Một feature flag chỉ có ý nghĩa nếu đã xác nhận ai có quyền bật hoặc tắt, cách kiểm tra trạng thái và hành vi khi hệ thống phụ thuộc bị lỗi.

Không được dùng biện pháp tạm thời để vượt qua yêu cầu bắt buộc về an toàn, bảo mật hoặc tuân thủ. Nếu rủi ro vượt giới hạn chính sách, cần dừng hoặc giới hạn hoạt động theo quy trình và chuyển đến người có thẩm quyền.

### Chấp nhận rủi ro có điều kiện

Chấp nhận rủi ro (risk acceptance) là quyết định có chủ đích của người có thẩm quyền rằng một rủi ro còn lại có thể được giữ trong giới hạn cho phép. Đây không phải là cách đổi tên một vấn đề chưa xử lý để được triển khai.

Một quyết định chấp nhận rủi ro cần có:

1. Mô tả rủi ro và kịch bản gây tác động.
2. Khả năng xảy ra, mức độ hậu quả và phạm vi người dùng bị ảnh hưởng.
3. Các biện pháp kiểm soát đã có và rủi ro còn lại sau kiểm soát.
4. Lý do chấp nhận, lựa chọn khác đã xem xét và hệ quả nếu rủi ro xảy ra.
5. Người sở hữu rủi ro, người phê duyệt và căn cứ thẩm quyền.
6. Thời hạn chấp nhận, hành động giảm thiểu và ngày xem xét lại.
7. Điều kiện làm quyết định hết hiệu lực, ví dụ lưu lượng tăng hoặc xảy ra sự cố liên quan.

Nếu rủi ro không thể được chấp nhận theo chính sách, quyết định phải là khắc phục, giảm phạm vi hoặc không triển khai. Một người quản lý dự án không thể tự chấp nhận rủi ro thuộc quyền phê duyệt của security hoặc compliance nếu chính sách không cho phép.

## 7. Xử lý bất đồng trước phát hành trong ORR

ORR là thời điểm quan trọng để phát hiện các bất đồng về tiêu chí readiness, trách nhiệm và mức rủi ro còn lại. Người điều phối cần bảo đảm các điểm bất đồng được ghi thành mục có thể theo dõi, thay vì chỉ ghi nhận “các đội chưa thống nhất”.

Ví dụ, ORR của một dịch vụ thanh toán có các ý kiến:

- Đội phát triển cho rằng cơ chế retry và idempotency đã đủ để xử lý timeout của nhà cung cấp.
- Đội vận hành yêu cầu có runbook đối soát giao dịch ở trạng thái không xác định và cảnh báo cho người trực.
- Business owner muốn phát hành đúng lịch vì đang gần thời điểm chiến dịch bán hàng.

Để giải quyết, nhóm cần xác định câu hỏi: khi nhà cung cấp đã trừ tiền nhưng phản hồi bị timeout, hệ thống có thể biết trạng thái giao dịch và tránh ghi nhận trùng hay không? Bằng chứng có thể gồm kiểm thử timeout, truy vấn trạng thái, kiểm tra idempotency key, dashboard và kết quả diễn tập runbook.

Nếu kiểm thử chứng minh giao dịch có thể rơi vào trạng thái không xác định và chưa có quy trình đối soát, đây là khoảng trống cần được đánh giá theo tác động tài chính và khách hàng. Các lựa chọn gồm hoàn thiện cơ chế truy vấn trạng thái, xây dựng runbook, giới hạn phát hành hoặc hoãn triển khai. Nếu vẫn đề xuất chấp nhận rủi ro, business owner và risk approver phải xem xét theo thẩm quyền, với biện pháp kiểm soát và thời hạn cụ thể.

ORR nên kết luận bằng trạng thái phù hợp:

| Kết quả | Cách xử lý bất đồng |
|---|---|
| Ready | Các điều kiện quan trọng đã được chứng minh; không còn bất đồng chưa giải quyết có thể ảnh hưởng đến quyết định |
| Ready with actions | Rủi ro còn lại nằm trong giới hạn cho phép, có người phê duyệt, biện pháp kiểm soát, owner và thời hạn |
| Not ready | Có blocker, thiếu thẩm quyền chấp nhận rủi ro hoặc chưa có bằng chứng cần thiết; cần khắc phục và rà soát lại |

Không nên để lịch phát hành hoặc áp lực tiến độ tự động quyết định mức rủi ro có thể chấp nhận. Nếu chưa có người có thẩm quyền đưa ra quyết định, cần ghi nhận là quyết định đang chờ và áp dụng trạng thái vận hành phù hợp với quy trình.

## 8. Xử lý bất đồng trong sự cố production

Trong sự cố đang diễn ra, thời gian quyết định có thể ảnh hưởng trực tiếp đến mức độ thiệt hại. Cách xử lý cần ưu tiên khôi phục dịch vụ và giảm tác động, đồng thời duy trì quyền hạn rõ ràng.

Ví dụ, một lần phát hành làm tăng tỷ lệ lỗi. Đội phát triển muốn tiếp tục quan sát thêm để xác định nguyên nhân; đội vận hành muốn rollback ngay vì SLO đang bị ảnh hưởng. Incident commander cần:

1. Xác định mức độ nghiêm trọng, phạm vi người dùng và xu hướng tác động.
2. Thu thập telemetry, thời điểm phát hành và các thay đổi liên quan.
3. Kiểm tra tiêu chí rollback đã được định nghĩa trong runbook hoặc change plan.
4. Phân công một người đánh giá kỹ thuật, một người điều phối và một người cập nhật thông tin.
5. Ra quyết định theo quyền hạn trong incident procedure; nếu vượt thẩm quyền, escalation ngay.
6. Ghi lại thời điểm, bằng chứng, lý do và kết quả của hành động.

Khi runbook đã quy định điều kiện rollback rõ ràng và incident commander có thẩm quyền thực hiện, nhóm nên theo quy trình thay vì tranh luận lại từ đầu. Nếu chưa có tiêu chí hoặc dữ kiện mâu thuẫn, incident commander cần chọn biện pháp giảm tác động có thể đảo ngược trong phạm vi quyền hạn và chuyển cấp khi cần.

Sau khi dịch vụ ổn định, các bên có thể phân tích sâu hơn về nguyên nhân, quyền sở hữu và quyết định đã đưa ra. Không nên kéo dài tranh luận trách nhiệm trong lúc người dùng vẫn đang chịu ảnh hưởng.

## 9. Ghi nhận quyết định và theo dõi hành động

Một bất đồng chỉ thực sự được xử lý khi kết quả có thể được hiểu và thực hiện bởi người không tham dự cuộc họp. Hồ sơ quyết định nên lưu ở hệ thống quản lý rủi ro, ticket, change record hoặc nơi được tổ chức quy định; service profile và ORR cần liên kết đến hồ sơ đó.

### Mẫu decision record

~~~yaml
decision:
  id: ORR-DEC-001
  service: payment-api
  topic: "Trách nhiệm xử lý giao dịch timeout"
  status: accepted_with_actions
  question: "Ai điều phối đối soát khi trạng thái thanh toán không xác định?"
  positions:
    - party: engineering
      position: "Ứng dụng có thể truy vấn lại trạng thái giao dịch"
      evidence: "Kết quả kiểm thử truy vấn trạng thái"
    - party: operations
      position: "Cần runbook và alert routing cho giao dịch chưa xác định"
      evidence: "Quy trình trực và kịch bản diễn tập còn thiếu"
  risk:
    impact: "Giao dịch có thể bị chậm xác nhận hoặc cần đối soát thủ công"
    residual_risk: "medium"
  controls:
    - "Cảnh báo giao dịch ở trạng thái pending quá ngưỡng"
    - "Runbook đối soát và escalation"
  owner: commerce-payments
  approver: business-risk-approver
  due_date: "YYYY-MM-DD"
  review_date: "YYYY-MM-DD"
  conditions:
    - "Kiểm thử truy vấn trạng thái trước khi mở rộng lưu lượng"
~~~

Đây là mẫu minh họa, không phải schema bắt buộc. Các giá trị về mức rủi ro, người phê duyệt và trạng thái cần tuân theo taxonomy và công cụ quản trị của tổ chức. Không dùng tên người, trạng thái hoặc ngày giả định như một quyết định đã được phê duyệt.

### Mẫu action log

| ID | Hành động | Owner | Hạn | Bằng chứng hoàn thành | Trạng thái |
|---|---|---|---|---|---|
| A-01 | Bổ sung runbook đối soát | Service team | Ngày được thống nhất | Runbook được review và diễn tập | Open |
| A-02 | Cấu hình cảnh báo pending transaction | Operations | Ngày được thống nhất | Alert test đến đúng người trực | Open |
| A-03 | Xác nhận ngưỡng chấp nhận rủi ro | Business owner | Ngày được thống nhất | Decision record được phê duyệt | Open |

Mỗi hành động cần có một owner chịu trách nhiệm cuối cùng, dù có nhiều người cùng thực hiện. Khi hoàn thành, đính kèm bằng chứng như kết quả test, link runbook, xác nhận quyền trực hoặc biên bản phê duyệt. Không đóng hành động chỉ vì đã tổ chức cuộc họp hoặc gửi thông báo.

### Khi nào đóng bất đồng?

Có thể đóng khi:

- Câu hỏi cần quyết định đã được trả lời hoặc được chuyển thành một quyết định có điều kiện rõ ràng.
- Người có thẩm quyền đã phê duyệt trong phạm vi chính sách.
- Rủi ro còn lại và biện pháp kiểm soát đã được ghi nhận.
- Các hành động có owner, thời hạn và tiêu chí xác minh.
- Những người chịu trách nhiệm đã nhận và hiểu quyết định.
- Ngày hoặc điều kiện xem xét lại đã được xác định.

Nếu quyết định chỉ cho phép tiếp tục trong một giai đoạn giới hạn, hồ sơ phải giữ trạng thái theo dõi và tự kích hoạt việc xem xét lại theo ngày hoặc điều kiện đã đặt. “Đóng bất đồng” không có nghĩa là rủi ro vĩnh viễn biến mất.

## 10. Ngăn bất đồng lặp lại

Nhiều bất đồng tái diễn vì nguyên nhân gốc chưa được xử lý. Ví dụ, các đội liên tục tranh luận về alert ownership vì service catalog không có trường owner trực; hoặc tranh luận về mức độ rủi ro vì chưa có taxonomy chung.

Tổ chức có thể giảm tình trạng này bằng cách:

- Duy trì service catalog với owner, phụ thuộc, mô hình hỗ trợ và kênh liên hệ rõ ràng.
- Chuẩn hóa định nghĩa criticality, mức độ sự cố, risk rating và trạng thái ORR.
- Công bố ma trận quyền quyết định, giới hạn chấp nhận rủi ro và tuyến escalation.
- Đưa trách nhiệm trực, alert routing, runbook và rollback vào tiêu chí hoàn thành dịch vụ.
- Lưu decision record và action log ở nơi các đội có thể tìm kiếm.
- Rà soát các bất đồng lặp lại trong post-incident review và ORR retrospective.
- Cập nhật quy trình khi có thay đổi về đội, nền tảng, nhà cung cấp hoặc yêu cầu kinh doanh.

Có thể theo dõi một số chỉ số quy trình như thời gian từ lúc ghi nhận đến khi có quyết định, số hành động quá hạn, số rủi ro được chấp nhận nhưng chưa xem xét lại, hoặc số lần một vấn đề ownership tái diễn. Các chỉ số này dùng để phát hiện điểm nghẽn trong quản trị, không nên dùng để khuyến khích đóng bất đồng thật nhanh bằng một quyết định thiếu bằng chứng.

## Kết luận

Bất đồng về rủi ro hoặc trách nhiệm vận hành cần được xử lý bằng một quy trình minh bạch: làm rõ câu hỏi, phân biệt bằng chứng với giả định, đánh giá tác động, xác định đúng thẩm quyền, lựa chọn biện pháp kiểm soát và ghi lại quyết định. Khi nhóm không có đủ quyền hoặc chuyên môn để kết luận, escalation phải đưa vấn đề đến đúng vai trò chịu trách nhiệm.

Trong Operational Readiness Review, các bất đồng chưa giải quyết cần được thể hiện như rủi ro hoặc blocker có thể theo dõi. Quyết định chấp nhận rủi ro phải có người phê duyệt, điều kiện, owner và thời hạn xem xét. Cách làm này giúp các đội phối hợp rõ ràng, bảo vệ người dùng và duy trì trách nhiệm vận hành trong suốt vòng đời dịch vụ.

