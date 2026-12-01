# Rà soát báo cáo với người tham gia và các bên chịu trách nhiệm

> **Mô-đun:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chương:** Phân tích sau sự cố

Sau khi nhóm đã tái dựng diễn biến và phân tích các yếu tố góp phần, bản báo cáo sau sự cố cần được rà soát trước khi phát hành. Người tham gia trực tiếp có thể phát hiện mốc thời gian chưa chính xác, bối cảnh quyết định bị thiếu hoặc một giả thuyết bị trình bày như sự thật. Service owner, đội nền tảng, bộ phận hỗ trợ, bảo mật, quản lý vận hành và các bên chịu trách nhiệm khác có thể bổ sung góc nhìn về tác động, nghĩa vụ, hành động cải tiến và cách theo dõi.

Rà soát không phải là vòng xin phép để một cá nhân hoặc nhóm xóa bỏ kết luận bất lợi. Mục tiêu là bảo đảm báo cáo **chính xác, công bằng, có bằng chứng, bảo vệ thông tin phù hợp và chuyển được bài học thành hành động có chủ sở hữu**. Ý kiến khác nhau cần được ghi nhận và giải quyết bằng nguồn dữ liệu, phạm vi kết luận và quy trình quyết định rõ ràng.

Bài học này thuộc năng lực quản lý sự cố dịch vụ: từ phát hiện, phân cấp ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Rà soát báo cáo là bước nối phân tích kỹ thuật với trách nhiệm cải tiến và học tập của tổ chức.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Lập kế hoạch rà soát phù hợp với quy mô, mức độ nghiêm trọng và độ nhạy cảm của báo cáo.
2. Xác định đúng người tham gia rà soát và phân biệt vai trò cung cấp dữ kiện, chuyên môn, phê duyệt và sở hữu hành động.
3. Kiểm tra độ chính xác của timeline, facts, tác động, quyết định, nguyên nhân và yếu tố góp phần.
4. Xử lý góp ý theo loại: sửa lỗi dữ kiện, bổ sung bối cảnh, phản biện phân tích, vấn đề bảo mật hoặc đề xuất thay đổi hành động.
5. Giải quyết bất đồng mà không biến review thành tranh luận về cá nhân hoặc thương lượng để làm nhẹ kết luận.
6. Ghi nhận ý kiến chưa thống nhất, giới hạn bằng chứng và lý do giữ hoặc thay đổi nội dung.
7. Xác nhận owner, thời hạn, tiêu chí hoàn tất và cách đo hiệu quả của các action.
8. Quản lý phiên bản, phê duyệt, quyền truy cập và phát hành báo cáo theo chính sách tổ chức.

## 2. Mục đích và ranh giới của vòng rà soát

Vòng rà soát cần trả lời bốn câu hỏi:

- **Báo cáo có đúng không?** Sự kiện, số liệu, mốc thời gian, phạm vi và trích dẫn có khớp nguồn không?
- **Báo cáo có công bằng và đủ bối cảnh không?** Người đọc có hiểu người tham gia đã biết gì và có những lựa chọn nào tại thời điểm đó không?
- **Báo cáo có thể hành động không?** Các bài học có dẫn tới cải tiến cụ thể, owner và tiêu chí xác minh không?
- **Báo cáo có thể chia sẻ an toàn không?** Nội dung có tuân thủ quyền truy cập, bảo mật, riêng tư và nghĩa vụ truyền thông không?

Rà soát có thể làm rõ hoặc sửa báo cáo; nó không nhằm đạt đồng thuận tuyệt đối về mọi cách diễn giải. Nếu bằng chứng chưa đủ để kết luận, hãy ghi rõ mức độ chắc chắn hoặc câu hỏi còn mở. Nếu có bất đồng hợp lý, lưu ý kiến và căn cứ thay vì ép người tham gia ký vào một kết luận mà họ không đồng ý.

### Rà soát không thay thế các quy trình khác

- Không thay thế điều tra bảo mật, pháp lý, nhân sự hoặc tuân thủ khi có dấu hiệu cần quy trình chuyên trách.
- Không thay thế việc phê duyệt thay đổi production hoặc thực hiện action.
- Không phải buổi họp đánh giá hiệu suất cá nhân.
- Không phải hoạt động biên tập để che giấu tác động, giảm mức nghiêm trọng hoặc bảo vệ hình ảnh một nhóm.
- Không đồng nghĩa với việc mọi người phải đồng ý về nguyên nhân gốc rễ.

Một báo cáo kỹ thuật có thể cần nhiều loại phê duyệt khác nhau. Người chịu trách nhiệm nội dung cần xác định ai có quyền xác nhận dữ kiện, ai có quyền chấp thuận phát hành và ai chỉ được tham vấn.

## 3. Xác định người rà soát và trách nhiệm của từng vai trò

Không phải mọi người tham gia incident đều cần chỉnh sửa mọi phần của báo cáo. Chọn người rà soát dựa trên kiến thức và trách nhiệm liên quan.

| Vai trò | Đóng góp trong review | Điều cần xác nhận |
|---|---|---|
| **Incident Commander** | Bối cảnh điều phối, severity, quyết định và escalation | Timeline điều phối, lý do quyết định, thay đổi mức độ |
| **Technical Lead / Service Owner** | Phân tích kỹ thuật, dependency, mitigation và recovery | Tính đúng của cơ chế, phạm vi kết luận và giới hạn kỹ thuật |
| **On-call / người trực tiếp ứng phó** | Quan sát thực tế, thông tin sẵn có và thao tác đã thực hiện | Facts, bối cảnh quyết định, runbook và ràng buộc lúc đó |
| **Scribe / Postmortem author** | Tổng hợp báo cáo, evidence, comment và phiên bản | Tính nhất quán, nguồn trích dẫn và lịch sử thay đổi |
| **Action owner** | Khả năng thực hiện cải tiến và cách xác minh | Phạm vi action, dependency, deadline và tiêu chí hoàn tất |
| **Communications / Support** | Tác động khách hàng, thông điệp và cam kết | Thời điểm, nội dung và phạm vi truyền thông |
| **Security / Privacy / Legal / Compliance** | Nghĩa vụ và thông tin nhạy cảm thuộc phạm vi chuyên môn | Xử lý dữ liệu, lưu giữ bằng chứng, nghĩa vụ thông báo |
| **Management / service accountable owner** | Ưu tiên, nguồn lực, rủi ro và trách nhiệm theo dõi | Chủ sở hữu cải tiến, nguồn lực và cơ chế giám sát |

Một người có thể đảm nhiệm nhiều vai trò trong incident nhỏ, nhưng báo cáo vẫn cần xác định rõ ai là tác giả, ai xác nhận facts, ai sở hữu action và ai có thẩm quyền phát hành.

### Phân biệt bốn loại trách nhiệm

1. **Author:** chịu trách nhiệm tổng hợp nội dung và xử lý comment.
2. **Fact reviewer:** xác minh dữ kiện trong lĩnh vực mình hiểu.
3. **Accountable owner:** chịu trách nhiệm về quyết định hoặc cải tiến thuộc phạm vi dịch vụ/quy trình.
4. **Approver / publisher:** xác nhận điều kiện phát hành theo chính sách.

Người có quyền phê duyệt phát hành không nên tùy tiện thay đổi dữ kiện kỹ thuật mà không có căn cứ. Người rà soát kỹ thuật cũng không mặc nhiên có quyền phê duyệt việc công bố thông tin nhạy cảm.

## 4. Chuẩn bị bản báo cáo để review

Trước khi gửi, tác giả cần tạo một bản nháp đủ cấu trúc và đánh dấu rõ các nội dung chưa hoàn tất. Không gửi các ghi chú rời rạc như thể đó là kết luận cuối cùng.

Một bản báo cáo thường có:

- Tóm tắt điều hành và tác động tới người dùng.
- Phạm vi, thời gian và các dịch vụ liên quan.
- Timeline có nguồn và múi giờ.
- Facts đã xác nhận.
- Nguyên nhân trực tiếp và các yếu tố góp phần, với mức độ chắc chắn.
- Các quyết định quan trọng và bối cảnh tại thời điểm đó.
- Điều đã làm tốt, điều cần cải thiện và các bài học.
- Danh sách action, owner, deadline và cách xác minh.
- Phụ lục evidence hoặc liên kết tới nguồn được kiểm soát quyền truy cập.

### Gắn nhãn mức độ chắc chắn

Dùng cách phân biệt nhất quán:

| Nhãn | Ý nghĩa | Cách viết |
|---|---|---|
| **Confirmed fact** | Được nguồn đáng tin cậy hỗ trợ trong phạm vi nêu rõ | “Metric tại region A ghi nhận...” |
| **Supported finding** | Nhiều bằng chứng ủng hộ, nhưng còn giới hạn | “Các trace được lấy mẫu cho thấy...” |
| **Hypothesis** | Giải thích cần tiếp tục kiểm tra | “Một khả năng là...” |
| **Unknown / open question** | Chưa có đủ dữ liệu để kết luận | “Chưa xác định được...” |
| **Decision** | Lựa chọn đã được người có trách nhiệm đưa ra | “IC quyết định...” |
| **Action** | Việc cải tiến cần thực hiện | “Owner sẽ bổ sung...” |

Không chuyển một giả thuyết thành fact chỉ vì nhiều người đồng ý. Không dùng ngôn ngữ tuyệt đối nếu evidence chỉ bao phủ một phần traffic, một region hoặc một mẫu trace.

### Chuẩn bị evidence index

Mỗi kết luận quan trọng nên tham chiếu tới nguồn có thể truy xuất:

| Evidence ID | Nội dung | Nguồn | Phạm vi / giới hạn |
|---|---|---|---|
| E-01 | Alert 5xx chuyển firing | Alert event | Production, region A |
| E-02 | Trace timeout ở downstream | Trace store | Các trace lỗi được lấy mẫu |
| E-03 | Thay đổi cấu hình hoàn tất | Change record | Service và thời điểm cụ thể |
| E-04 | Synthetic checkout thất bại | Probe result | Tài khoản kiểm thử, location A |

Đường dẫn evidence cần có quyền truy cập phù hợp và tránh chứa token hoặc dữ liệu cá nhân. Nếu retention ngắn, ghi ID, thời điểm và nơi lưu theo quy định.

## 5. Thiết kế quy trình review và thời hạn

Một vòng review rõ ràng cần có phạm vi, người nhận, hạn phản hồi và cách giải quyết comment. Thời hạn phụ thuộc mức độ nghiêm trọng, nghĩa vụ tổ chức và khả năng tham gia của các nhóm; không áp dụng một số ngày cố định cho mọi incident.

### Quy trình đề xuất

~~~mermaid
flowchart TD
    A["Tác giả hoàn thiện bản nháp và evidence index"] --> B["Xác định reviewer theo lĩnh vực và trách nhiệm"]
    B --> C["Gửi bản có version, scope và deadline"]
    C --> D["Reviewer kiểm tra facts, bối cảnh, phân tích và actions"]
    D --> E["Tác giả phân loại và xử lý comment"]
    E --> F{"Còn bất đồng hoặc vấn đề nhạy cảm?"}
    F -- "Có" --> G["Trao đổi với owner/chuyên gia có thẩm quyền; ghi rationale"]
    G --> E
    F -- "Không" --> H["Kiểm tra action owner, approval và quyền chia sẻ"]
    H --> I{"Đủ điều kiện phát hành?"}
    I -- "Chưa" --> E
    I -- "Đủ" --> J["Phát hành version cuối và theo dõi actions"]
~~~

### Khi gửi review, nêu rõ

- Tên incident và mã báo cáo.
- Phiên bản bản nháp và ngày cập nhật.
- Phạm vi nội dung cần reviewer xem.
- Loại phản hồi mong đợi: fact check, technical review, action feasibility, privacy/security hoặc approval.
- Hạn phản hồi và cách báo không thể hoàn thành đúng hạn.
- Nơi ghi comment và người điều phối xử lý.
- Cách xử lý khi không có phản hồi.

Không coi im lặng là xác nhận dữ kiện hoặc đồng ý với nội dung trừ khi chính sách tổ chức quy định rõ cho một loại phê duyệt cụ thể. Nếu reviewer không phản hồi, ghi trạng thái chưa nhận được phản hồi và escalates tới accountable owner khi cần.

## 6. Rà soát theo từng lớp nội dung

Một checklist theo lớp giúp reviewer không chỉ đọc văn phong mà bỏ sót sai lệch quan trọng.

### 6.1. Tác động và phạm vi

Kiểm tra:

- Dịch vụ, hành trình, region, tenant và nhóm khách hàng có được mô tả đúng không?
- Số liệu lỗi, latency, thời lượng và số lượng giao dịch có nguồn không?
- Tác động đã được xác nhận có tách khỏi ước tính không?
- Có nhóm người dùng hoặc hệ thống nào chưa được đo không?
- Tuyên bố khôi phục có dựa trên tiêu chí đã thống nhất không?

Nếu số liệu thay đổi sau khi tổng hợp, ghi lại cửa sổ thời gian và lý do điều chỉnh. Không làm tròn theo cách khiến mức tác động bị hiểu sai.

### 6.2. Timeline và quyết định

Kiểm tra:

- Timestamp có múi giờ và loại thời gian rõ ràng không?
- Event time có bị nhầm với thời điểm alert được gửi hoặc người trực nhìn thấy không?
- Quyết định có người ra quyết định, lý do và thông tin sẵn có tại thời điểm đó không?
- Các hành động mitigation có phạm vi, kết quả và rủi ro được ghi không?
- Timeline có phản ánh thông tin đến muộn hoặc điều chỉnh sau đó không?

### 6.3. Phân tích kỹ thuật và yếu tố góp phần

Kiểm tra:

- Kết luận có liên kết evidence và giải thích cơ chế không?
- Root cause có được phân biệt với trigger, symptom và contributing factors không?
- Các giả thuyết chưa xác minh có được đánh dấu không?
- Bằng chứng trái chiều và giới hạn telemetry có được đề cập không?
- Các dependency hoặc điều kiện hệ thống quan trọng có bị bỏ qua không?

Không chấp nhận một kết luận chỉ vì nó hợp với trực giác của reviewer. Yêu cầu nguồn hoặc sửa mức độ chắc chắn.

### 6.4. Cách mô tả con người và quyết định

Kiểm tra:

- Báo cáo mô tả hành động và bối cảnh thay vì gắn nhãn tính cách?
- Có sử dụng hindsight bias để phán xét lựa chọn không?
- Có ghi thông tin, công cụ, quyền hạn và ràng buộc người thực hiện có lúc đó không?
- Có câu chữ hàm ý quy lỗi mà không có bằng chứng không?
- Có bỏ qua đóng góp tích cực của người tham gia không?

Nếu câu văn có thể khiến người đọc hiểu là một cá nhân là nguyên nhân duy nhất, hãy xem lại cơ chế và điều kiện hệ thống.

### 6.5. Action và ownership

Kiểm tra:

- Mỗi action có kết quả mong muốn, owner và mốc thời gian không?
- Owner có xác nhận khả năng và quyền thực hiện không?
- Có dependency hoặc nguồn lực cần được accountable owner giải quyết không?
- Tiêu chí hoàn tất và cách kiểm chứng hiệu quả có rõ không?
- Action có giải quyết điều kiện góp phần hay chỉ yêu cầu cá nhân “cẩn thận hơn”?

### 6.6. Bảo mật, riêng tư và khả năng chia sẻ

Kiểm tra:

- Có credential, token, thông tin cá nhân, payload hoặc dữ liệu khách hàng không cần thiết không?
- Có chi tiết lỗ hổng hoặc cấu hình nhạy cảm cần giới hạn quyền truy cập không?
- Có nghĩa vụ thông báo hoặc lưu giữ bằng chứng cần tham vấn chuyên gia không?
- Phiên bản chia sẻ rộng có cần loại bỏ chi tiết nhạy cảm nhưng vẫn giữ nguyên kết luận kỹ thuật không?
- Nơi lưu và quyền truy cập có phù hợp với chính sách không?

Nếu cần biên tập nội dung nhạy cảm, giữ bản gốc trong vùng truy cập hạn chế theo policy và ghi rõ phiên bản đã được xử lý. Không xóa bằng chứng gốc hoặc thay đổi kết luận để che giấu vấn đề.

## 7. Phân loại và xử lý comment

Tác giả nên phân loại comment trước khi chỉnh sửa. Mỗi comment cần có người phản hồi và trạng thái.

| Loại comment | Ví dụ | Cách xử lý |
|---|---|---|
| **Factual correction** | Timestamp sai, số liệu sai, nhầm service | Kiểm tra nguồn, sửa và ghi evidence |
| **Missing context** | Chưa nêu thông tin người trực có lúc quyết định | Bổ sung bối cảnh nếu xác minh được |
| **Technical challenge** | Cơ chế root cause chưa được chứng minh | Yêu cầu evidence, thử giả thuyết và điều chỉnh mức chắc chắn |
| **Interpretation disagreement** | Hai nhóm diễn giải cùng dữ kiện khác nhau | Ghi cả hai cách nhìn, căn cứ và phần chưa giải quyết |
| **Action feasibility** | Owner không có quyền hoặc thời hạn không thực tế | Điều chỉnh owner, dependency, nguồn lực hoặc deadline |
| **Privacy/security concern** | Có token hoặc dữ liệu nhạy cảm | Chuyển reviewer chuyên môn và xử lý theo policy |
| **Style / clarity** | Câu dài, thuật ngữ chưa rõ | Biên tập mà không đổi ý nghĩa |
| **Approval request** | Cần xác nhận phát hành hoặc nguồn lực | Chuyển đúng accountable approver |

### Comment phải có trạng thái

Một quy ước đơn giản:

- **Open:** chưa được xem xét.
- **Under review:** đang xác minh hoặc trao đổi.
- **Accepted:** đồng ý sửa.
- **Declined with rationale:** không sửa, có giải thích và căn cứ.
- **Resolved:** thay đổi đã được áp dụng và kiểm tra.
- **Deferred:** chuyển sang việc tiếp theo hoặc phiên bản khác, có owner và lý do.

Không đóng comment chỉ bằng câu “đã xem”. Cần chỉ ra thay đổi ở đâu hoặc vì sao không thay đổi.

### Ví dụ comment log

| ID | Comment | Reviewer | Quyết định | Trạng thái |
|---|---|---|---|---|
| C-01 | Mốc deploy đang dùng UTC nhưng caption ghi ICT | Release reviewer | Sửa nhãn múi giờ, đối chiếu deployment event | Resolved |
| C-02 | Kết luận provider là nguyên nhân chưa có bằng chứng độc lập | Payment reviewer | Hạ thành hypothesis, bổ sung unknown | Resolved |
| C-03 | Action yêu cầu team platform nhưng chưa có owner cụ thể | Accountable owner | Chỉ định service owner và deadline | Resolved |
| C-04 | Bản chia sẻ có trace chứa dữ liệu khách hàng | Privacy reviewer | Thay bằng trace reference được kiểm soát | Resolved |

## 8. Giải quyết bất đồng và ý kiến chưa thống nhất

Bất đồng không phải lúc nào cũng là lỗi của báo cáo. Có thể các nhóm có dữ liệu khác nhau, thuật ngữ khác nhau hoặc phạm vi trách nhiệm khác nhau. Cách xử lý cần dựa trên bản chất bất đồng.

### Bất đồng về facts

Quay lại nguồn, query, timestamp, đơn vị, sampling và phạm vi. Nếu hai nguồn đo những điều khác nhau, ghi cả hai thay vì chọn một nguồn tùy ý.

### Bất đồng về diễn giải kỹ thuật

Yêu cầu mỗi cách giải thích nêu facts hỗ trợ, bằng chứng trái chiều và phép kiểm chứng có thể phân biệt. Nếu chưa thể kết luận, báo cáo ghi rõ giới hạn và giữ nhiều giả thuyết.

### Bất đồng về bối cảnh quyết định

Cho người ra quyết định trình bày thông tin họ có tại thời điểm đó. Reviewer bổ sung dữ liệu mà họ biết nhưng người thực hiện có thể chưa biết. Phân biệt đánh giá hồi cứu với đánh giá hợp lý tại thời điểm hành động.

### Bất đồng về action hoặc nguồn lực

Accountable owner quyết định ưu tiên trong phạm vi quyền hạn và phải ghi rationale. Nếu action vượt quyền hoặc cần ngân sách, escalates tới người có thẩm quyền. Không biến bất đồng về nguồn lực thành tranh cãi xem ai có lỗi.

### Khi không đạt đồng thuận

Báo cáo có thể ghi:

- Nội dung đã được xác minh và các bên cùng thống nhất.
- Cách diễn giải của từng bên và evidence hỗ trợ.
- Điều chưa thể kết luận.
- Người có thẩm quyền đưa ra quyết định vận hành hoặc phát hành.
- Lý do lựa chọn và điều kiện xem xét lại.

Không yêu cầu người tham gia xác nhận rằng họ đồng ý với mọi câu trong báo cáo. Xác nhận đã đọc, xác nhận dữ kiện thuộc phạm vi chuyên môn và đồng ý với kết luận là ba việc khác nhau.

## 9. Bảo đảm review không trở thành quyền phủ quyết

Một người hoặc nhóm có thể chịu trách nhiệm về hệ thống được phân tích, nhưng điều đó không có nghĩa họ có quyền ngăn báo cáo ghi nhận dữ kiện bất lợi. Review cần cơ chế cân bằng:

- Reviewer có quyền yêu cầu bằng chứng và chỉ ra sai lệch.
- Tác giả có trách nhiệm xử lý góp ý và ghi lý do khi không chấp nhận.
- Accountable owner có trách nhiệm quyết định hành động và nguồn lực.
- Approver có quyền xác nhận phát hành theo chính sách, không tự ý xóa facts đã xác minh.
- Ý kiến bất đồng có thể được đính kèm hoặc ghi trong phần giới hạn nếu không giải quyết được.
- Nếu có xung đột lợi ích, chuyển review hoặc approval tới người độc lập hơn.

Nếu một reviewer yêu cầu xóa kết luận đã được evidence hỗ trợ mà không đưa ra căn cứ, tác giả cần ghi nhận yêu cầu, nêu nguồn và escalates tới accountable owner hoặc cơ chế governance. Không tự sửa báo cáo để làm vừa lòng người có chức vụ cao.

## 10. Xác nhận action với các bên chịu trách nhiệm

Báo cáo chỉ có giá trị cải tiến khi action có thể thực hiện và được theo dõi. Trước khi phát hành, tác giả cần xác nhận:

1. Action mô tả vấn đề hệ thống cần giải quyết, không chỉ mô tả mong muốn chung.
2. Owner là một vai trò hoặc người cụ thể đã chấp nhận trách nhiệm.
3. Owner có quyền, kỹ năng và nguồn lực hoặc biết cần escalates ở đâu.
4. Deadline hoặc mốc xem xét có cơ sở.
5. Dependency với nhóm khác được ghi rõ.
6. Tiêu chí hoàn tất có thể kiểm tra.
7. Hiệu quả sau khi hoàn tất có cách đo hoặc diễn tập xác minh.

### Action tốt và action yếu

| Action yếu | Action có thể kiểm chứng |
|---|---|
| “Cải thiện monitoring” | “Observability owner bổ sung alert cho timeout checkout theo region; xác minh bằng test alert và diễn tập routing tới on-call” |
| “Đào tạo on-call” | “Service owner tổ chức diễn tập rollback với migration đang chạy; đánh giá bằng checklist và thời gian hoàn thành” |
| “Tăng cường phối hợp” | “Incident management owner cập nhật roster và escalation path; xác minh bằng tabletop exercise có đủ vai trò” |
| “Theo dõi provider tốt hơn” | “Payment owner thêm dashboard outbound latency và error classification; kiểm tra bằng dữ liệu production và synthetic test” |

Nếu action owner không đồng ý hoặc không thể nhận việc, không tự gán trách nhiệm rồi coi như hoàn tất. Ghi rõ blocker, người cần quyết định nguồn lực và ngày escalates.

## 11. Phiên bản, lịch sử thay đổi và phê duyệt

Dùng một nguồn tài liệu chuẩn để tránh nhiều bản khác nhau được chỉnh sửa song song. Mỗi vòng review nên có version hoặc revision ID, ngày cập nhật và người chỉnh sửa.

### Quy tắc quản lý phiên bản

- Bản đầu tiên gửi review được đánh dấu Draft.
- Sau khi xử lý comment, tăng revision và ghi tóm tắt thay đổi.
- Không ghi đè lịch sử comment hoặc evidence.
- Mọi thay đổi về facts, kết luận, severity hoặc action cần chỉ rõ lý do và nguồn.
- Nếu bản phát hành được cập nhật sau đó, phát hành revision mới và nêu phần thay đổi.
- Giữ quyền truy cập theo mức nhạy cảm của nội dung.

### Phân biệt các loại xác nhận

| Xác nhận | Có nghĩa là | Không có nghĩa là |
|---|---|---|
| **Fact checked** | Reviewer xác nhận dữ kiện thuộc phạm vi của họ | Đồng ý với toàn bộ phân tích |
| **Technical reviewed** | Phân tích kỹ thuật đã được xem xét | Root cause chắc chắn tuyệt đối |
| **Action accepted** | Owner nhận action và hiểu tiêu chí hoàn tất | Action đã hoàn thành |
| **Privacy/security cleared** | Nội dung chia sẻ đáp ứng review chuyên môn trong phạm vi | Có thể chia sẻ ra ngoài mọi đối tượng |
| **Approved for release** | Người có thẩm quyền cho phép phát hành theo policy | Mọi người đồng ý với mọi cách diễn giải |

Nếu quy trình không yêu cầu chữ ký chính thức, vẫn nên lưu người xác nhận, phạm vi xác nhận và thời điểm. Không dùng một dấu “Approved” chung chung cho mọi loại review.

## 12. Phát hành báo cáo và truyền thông kết quả

Trước khi phát hành, kiểm tra:

- Tên incident, version, ngày, trạng thái và người chịu trách nhiệm.
- Tóm tắt tác động phù hợp với facts đã xác minh.
- Kết luận và giới hạn bằng chứng được trình bày rõ.
- Action có owner, thời hạn và tiêu chí xác minh.
- Comment quan trọng đã được xử lý hoặc ghi lại.
- Nội dung nhạy cảm được xử lý theo policy.
- Đối tượng nhận và kênh phát hành đã được phê duyệt.

### Các phiên bản theo đối tượng

Một tổ chức có thể cần nhiều cách trình bày từ cùng một nguồn sự thật:

- **Bản kỹ thuật nội bộ:** chi tiết evidence, dependency, timeline và action.
- **Bản cho lãnh đạo:** tác động, rủi ro, bài học, ưu tiên và nguồn lực.
- **Bản cho support/customer success:** ảnh hưởng người dùng, cách trả lời và trạng thái action có thể chia sẻ.
- **Bản công khai/khách hàng:** chỉ những thông tin được phép công bố, không lộ dữ liệu cá nhân, credential hoặc chi tiết bảo mật.

Các phiên bản phải nhất quán về facts và kết luận. Có thể lược bỏ chi tiết nhạy cảm hoặc không cần thiết cho người nhận, nhưng không được thay đổi bản chất sự kiện hoặc mô tả sai mức độ ảnh hưởng. Nếu có thông tin chưa thể công bố, ghi rõ phạm vi hạn chế và người phê duyệt.

## 13. Ví dụ thực hành: rà soát báo cáo checkout

### Bản nháp ban đầu

Bản nháp ghi: “Deploy checkout-api gây outage toàn hệ thống. On-call rollback chậm. Payment provider là nguyên nhân. Cần đào tạo lại đội trực.”

Trong vòng review, các bên đưa ra góp ý:

- Release reviewer xác nhận deploy xảy ra trước khi lỗi tăng, nhưng chưa có bằng chứng deploy trực tiếp gây lỗi.
- On-call cho biết dashboard lúc đó chỉ hiển thị số liệu tổng, chưa có phân đoạn region.
- Payment reviewer chỉ ra trace timeout tại adapter, nhưng provider status chưa được xác minh độc lập.
- Support cho biết một số khách hàng vẫn tạo được đơn, nên cụm “toàn hệ thống” không chính xác.
- Action owner không chấp nhận action “đào tạo lại” vì không có mục tiêu và tiêu chí đo.

### Cách xử lý

| Nội dung | Kết quả review |
|---|---|
| “Deploy gây outage” | Sửa thành “Lỗi tăng sau deploy; quan hệ nhân quả đang được kiểm tra” |
| “On-call rollback chậm” | Bổ sung thông tin dashboard, phạm vi và lựa chọn có tại thời điểm quyết định |
| “Provider là nguyên nhân” | Hạ thành hypothesis; yêu cầu bằng chứng outbound và nguồn provider |
| “Toàn hệ thống” | Sửa phạm vi theo region, tenant và số liệu đã xác minh |
| “Đào tạo lại đội trực” | Thay bằng action bổ sung phân đoạn dashboard, runbook rollback và diễn tập |

### Kết quả

Báo cáo cuối mô tả đúng phạm vi checkout bị suy giảm, phân biệt facts với hypotheses, ghi bối cảnh quyết định của on-call và có action cụ thể. Những điều chưa xác minh vẫn được giữ trong phần open questions thay vì bị xóa để tạo cảm giác đã có kết luận hoàn chỉnh.

## 14. Mẫu review record và comment log

Mẫu dưới đây minh họa cách lưu trạng thái review. Thay giá trị ví dụ bằng dữ liệu thực tế và dùng nơi lưu được tổ chức phê duyệt.

~~~yaml
report_id: PIR-EXAMPLE-001
incident_id: INC-EXAMPLE-001
revision: 2
status: in_review
author: "Postmortem author"
review_window:
  opened_at: "2026-12-02T09:00:00Z"
  due_at: "Theo lịch review được thống nhất"
reviewers:
  - role: "Incident Commander"
    scope: "Timeline, severity, decisions"
    status: completed
  - role: "Service owner"
    scope: "Technical findings and service impact"
    status: completed
  - role: "Privacy reviewer"
    scope: "Sensitive data and sharing scope"
    status: pending
comments:
  - id: C-01
    category: factual_correction
    reviewer: "Release reviewer"
    status: resolved
    resolution: "Sửa timestamp theo deployment event"
  - id: C-02
    category: technical_challenge
    reviewer: "Payment owner"
    status: resolved
    resolution: "Hạ kết luận provider thành hypothesis"
  - id: C-03
    category: action_feasibility
    reviewer: "Platform owner"
    status: open
    resolution: null
actions:
  - id: PIR-A01
    owner: "Observability owner"
    accepted: true
    due: "Theo kế hoạch cải tiến"
    verification: "Test alert theo region"
approvals:
  fact_review: completed
  technical_review: completed
  privacy_security_review: pending
  release_approval: pending
unresolved_disagreements:
  - "Chưa đủ evidence để xác định provider hay adapter là điểm bắt đầu timeout"
release:
  version: null
  published_at: null
~~~

Comment log nên giữ nội dung góp ý, người gửi, ngày, quyết định và rationale. Không lưu thông tin nhạy cảm trong trường comment nếu có thể dùng evidence reference được kiểm soát.

## 15. Những lỗi thường gặp khi review

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Gửi bản nháp không có version hoặc deadline | Reviewer không biết đang xem bản nào và khi nào phản hồi | Gắn revision, scope và hạn phản hồi |
| Chỉ mời quản lý, không mời người trực tiếp tham gia | Thiếu bối cảnh vận hành | Mời on-call và người thực hiện theo phạm vi |
| Reviewer sửa trực tiếp nhưng không ghi lý do | Mất lịch sử và không truy nguyên được | Dùng comment log và change summary |
| Coi im lặng là đồng ý | Facts hoặc action chưa được xác nhận | Ghi trạng thái chưa phản hồi và escalates |
| Để một nhóm có quyền xóa kết luận bất lợi | Báo cáo mất tính toàn vẹn | Dùng evidence, rationale và governance độc lập |
| Ép mọi người đồng thuận | Ý kiến khác biệt bị che giấu | Ghi unresolved disagreement và giới hạn kết luận |
| Chỉ rà soát văn phong | Sai số liệu hoặc suy luận vẫn tồn tại | Review theo từng lớp nội dung |
| Action không có owner hoặc tiêu chí đo | Bài học không được thực hiện | Xác nhận owner, deadline và verification |
| Chia sẻ bản kỹ thuật rộng rãi | Rò rỉ dữ liệu hoặc chi tiết bảo mật | Tạo bản phù hợp đối tượng và kiểm soát quyền |
| Phát hành rồi không theo dõi action | Báo cáo chỉ mang tính hình thức | Gắn action vào hệ thống theo dõi công việc |

## 16. Bài tập tự kiểm tra

**Câu 1.** Service owner yêu cầu xóa một fact về thời gian gián đoạn vì cho rằng nó làm nhóm bị đánh giá xấu, nhưng metric và incident log đều hỗ trợ con số đó. Tác giả nên làm gì?

**Gợi ý:** Yêu cầu căn cứ nếu số liệu bị cho là sai; kiểm tra lại cửa sổ và nguồn. Nếu fact chính xác, giữ lại với phạm vi và ngữ cảnh phù hợp. Ghi yêu cầu không được chấp nhận cùng rationale và escalates theo governance nếu có áp lực sửa sai lệch.

**Câu 2.** Một reviewer không đồng ý rằng provider là nguyên nhân. Báo cáo nên xử lý thế nào?

**Gợi ý:** Kiểm tra evidence outbound, trace, provider status và các giả thuyết cạnh tranh. Nếu chưa đủ, hạ kết luận thành hypothesis hoặc ghi open question; không cần ép đồng thuận.

**Câu 3.** Action owner nói deadline không khả thi vì phụ thuộc đội khác. Có thể bỏ action không?

**Gợi ý:** Không tự bỏ. Ghi dependency, yêu cầu owner phối hợp hoặc accountable manager quyết định ưu tiên và nguồn lực. Điều chỉnh deadline có rationale và mốc xem xét.

**Câu 4.** Privacy reviewer yêu cầu loại bỏ payload khách hàng khỏi bản chia sẻ. Việc này có làm mất tính toàn vẹn báo cáo không?

**Gợi ý:** Không, nếu bản gốc/evidence được lưu đúng policy và bản chia sẻ chỉ loại bỏ dữ liệu không cần thiết, vẫn giữ nguyên facts, phạm vi và kết luận. Ghi rõ xử lý phiên bản và quyền truy cập.

**Câu 5.** Reviewer đã xác nhận facts nhưng không đồng ý với phần diễn giải. Có thể ghi họ đã approve toàn bộ báo cáo không?

**Gợi ý:** Không. Ghi đúng phạm vi: fact checked, technical review hoặc approval. Nếu còn bất đồng, lưu rationale và người có thẩm quyền quyết định phát hành.

## 17. Checklist hoàn tất review và phát hành

- [ ] Bản nháp có revision, tác giả, phạm vi và ngày cập nhật.
- [ ] Đã xác định reviewer theo chuyên môn và trách nhiệm.
- [ ] Người trực tiếp tham gia có cơ hội kiểm tra bối cảnh và quyết định.
- [ ] Facts, timeline, impact và evidence links đã được xác minh.
- [ ] Root cause, trigger, contributing factors và hypotheses được phân biệt.
- [ ] Ngôn ngữ không quy kết cá nhân và không dùng hindsight bias.
- [ ] Comment được phân loại, có trạng thái và rationale.
- [ ] Bất đồng chưa giải quyết được ghi rõ, không ép đồng thuận.
- [ ] Action có owner xác nhận, deadline, dependency và tiêu chí hoàn tất.
- [ ] Review bảo mật/riêng tư/pháp lý được thực hiện khi cần.
- [ ] Approvals được ghi đúng phạm vi và người có thẩm quyền.
- [ ] Phiên bản phát hành nhất quán với facts và kết luận.
- [ ] Quyền truy cập và đối tượng nhận phù hợp.
- [ ] Có nơi theo dõi action và lịch xem lại hiệu quả sau phát hành.

**Đầu ra của vòng rà soát** là một báo cáo đáng tin cậy, có lịch sử chỉnh sửa và xác nhận đúng phạm vi; những bất đồng còn lại được thể hiện trung thực; các hành động cải tiến có người chịu trách nhiệm và cách kiểm chứng. Nhờ vậy, báo cáo sau sự cố trở thành tài liệu học tập và cải thiện độ tin cậy của dịch vụ, thay vì chỉ là thủ tục kết thúc một incident.
