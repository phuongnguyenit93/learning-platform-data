# Quản lý sự cố liên quan, sự cố trùng và sự cố phát sinh thứ cấp

Một đợt gián đoạn production không nhất thiết tương ứng với đúng một ticket, một alert hoặc một dịch vụ. Sự cố cổng thanh toán có thể làm API checkout thất bại, hàng đợi đơn hàng tăng và tác vụ gửi biên nhận chậm. Trong lúc hỗn loạn, đội checkout và đội thanh toán có thể **cùng tạo hai incident cho một đợt ảnh hưởng**. Ngược lại, một thao tác khắc phục checkout có thể vô tình gây **một lỗi dữ liệu mới**, cần xử lý như một sự cố riêng dù có quan hệ nhân quả với sự cố đầu tiên.

Ba tình huống đó đòi ba cách quản lý khác nhau:

- **Sự cố trùng (duplicate incident):** hai hoặc nhiều bản ghi đang mô tả cùng một đợt incident cần quản lý chung. Cần chọn bản ghi chuẩn, hợp nhất thông tin và giữ lịch sử.
- **Sự cố liên quan (related incident):** hai incident có mối liên hệ đáng lưu, nhưng chưa chắc là cùng đợt hay cần cùng một cơ chế điều phối. Cần thể hiện loại liên hệ, bằng chứng và người phụ trách.
- **Sự cố phát sinh thứ cấp (secondary incident):** một incident mới phát sinh do tác động dây chuyền của incident đầu, hoặc do biện pháp ứng phó với nó, và có đủ tác động/phạm vi/điều phối riêng để cần quản lý như một sự cố. Cần liên kết có hướng và xác minh mức chắc chắn về nhân quả.

Trong chương **Vòng đời sự cố** của module **DEVOPS_INCIDENT_MANAGEMENT**, những phân biệt này giúp tránh đếm trùng, không bỏ sót tác động lan truyền và giữ rõ vai trò Incident Commander (IC). Đây là kỹ năng liên quan trực tiếp đến phát hiện, phân cấp ảnh hưởng, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể** phân loại bản ghi incident thành trùng, liên quan hoặc thứ cấp; quyết định nên **merge, link, giữ độc lập hay tạo incident mới**; thiết kế quan hệ parent–child mà không làm mất quyền điều phối; ghi bằng chứng và mốc thời gian; và xây dựng runbook xử lý tình huống nhiều nhóm cùng ứng phó hoặc lỗi lan sang hệ thống phụ thuộc.

## 1. Vì sao không thể dùng số lượng ticket để hiểu số lượng sự cố?

Hãy xét bốn bản ghi được tạo trong 15 phút:

| Bản ghi | Ai tạo? | Nội dung ban đầu | Kết luận sau triage |
|---|---|---|---|
| **INC-101** | On-call checkout | Nhiều người dùng không thanh toán được tại vùng A. | Incident checkout chính. |
| **INC-102** | On-call payment | Checkout thất bại, payment-gateway trả timeout tại vùng A cùng thời điểm. | Có thể là **duplicate** của INC-101 nếu cùng đợt và cùng mục tiêu phục hồi. |
| **INC-103** | On-call fulfillment | Đơn đã thanh toán không được gửi biên nhận; hàng đợi tăng do đợt lỗi payment. | Có thể là **secondary incident** nếu phát sinh tác động riêng cần khôi phục độc lập. |
| **INC-104** | On-call search | Search index bị lag sau một deploy riêng. | Incident **độc lập** dù cùng ngày và cùng cluster. |

Bốn ticket không nhất thiết là bốn sự cố. Tuy nhiên, gộp cả bốn thành một ticket sẽ khiến mất đường theo dõi riêng cho tình trạng biên nhận và có nguy cơ che sự cố search độc lập.

**Mục đích của quản lý quan hệ không phải giảm số incident bằng mọi giá.** Mục tiêu đúng là mỗi đợt tác động có **phạm vi, trách nhiệm và tiêu chí phục hồi rõ**, đồng thời các mối liên hệ giúp điều phối và học từ sự cố.

### Những đối tượng phải giữ tách biệt

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| **Alert** | Tín hiệu điều kiện giám sát vi phạm, có rule và thời gian riêng. | Tỷ lệ 5xx cao hoặc queue lag tăng. |
| **Incident record** | Hồ sơ điều phối có ID, severity, trạng thái và IC. | INC-101. |
| **Workstream/task** | Nhánh công việc trong cùng incident, chưa chắc có tác động độc lập. | Một người kiểm tra database, một người rollback. |
| **Related incident link** | Quan hệ giữa hai hồ sơ incident khác nhau. | INC-101 liên quan INC-103. |
| **Duplicate reference** | Bản ghi trùng trỏ về bản ghi chuẩn, vẫn giữ audit. | INC-102 → canonical INC-101. |
| **Impact episode** | Khoảng ảnh hưởng cụ thể, hữu ích khi tái phát. | Checkout lỗi 10:02–10:45 rồi tái phát 11:00. |

**Alert trùng** và **incident trùng** cũng không giống nhau: một alert gửi lại 20 lần thường cần dedup ở lớp cảnh báo; hai bản ghi INC khác nhau cho cùng đợt tác động cần xử lý ở lớp hồ sơ incident. Hai alert khác rule nhưng cùng mô tả một incident không phải “hai incident trùng”.

## 2. Phân loại quan hệ: trùng, liên quan, thứ cấp và độc lập

### 2.1. Sự cố trùng (duplicate)

Hai bản ghi có thể xem là trùng khi chúng **mô tả cùng một sự kiện vận hành cần điều phối**, dù một bên gọi đó là “checkout 5xx” và bên kia gọi “payment timeout”. Dấu hiệu:

- Cùng khoảng tác động và cùng nhóm người dùng hoặc luồng nghiệp vụ chính.
- Các alert và triệu chứng cùng góp phần mô tả một đợt gián đoạn.
- Cùng hướng giải quyết hoặc một IC có thể điều phối toàn bộ theo một tiêu chí phục hồi chung.
- Việc giữ hai ticket không tạo thêm giá trị điều phối, mà làm phát sinh hai đầu mối và thông báo trùng.

Không cần biết **root cause cuối cùng** mới có thể nhận ra duplicate. Nhưng phải ghi rõ kết luận dựa trên bằng chứng nào và mức chắc chắn ra sao.

### 2.2. Sự cố liên quan (related)

Hai incident có liên hệ đáng theo dõi nhưng không nên tự động merge. Ví dụ:

- Hai dịch vụ cùng dùng một nhà cung cấp đang gián đoạn, song mỗi dịch vụ có phạm vi khách hàng, severity và biện pháp khôi phục khác nhau.
- Hai sự cố liên quan cùng một bản triển khai, nhưng có hành vi lỗi khác nhau, phát sinh tại thời điểm khác nhau.
- Một incident tái phát sau khi incident đầu đã CLOSED, được tạo ID mới theo chính sách.
- Hai vấn đề điều tra song song mới chỉ **nghi ngờ** cùng một dependency.

**Related** là nhãn quan hệ chung; nên làm rõ *liên quan theo cách nào*, không để mỗi người tự hiểu “related = same root cause”.

### 2.3. Sự cố phát sinh thứ cấp (secondary)

Secondary là **một sự cố có tác động riêng phát sinh từ sự cố hoặc biện pháp ứng phó khác**. Hai nguồn thường gặp:

1. **Lan truyền qua dependency:** lỗi thanh toán khiến người dùng retry; retry làm quá tải hàng đợi order-worker; dịch vụ cấp biên nhận ngừng hoàn thành các tác vụ đã chấp nhận.
2. **Hậu quả của thao tác giảm thiểu:** đội rollback checkout nhưng phiên bản cũ không tương thích schema dữ liệu mới; một nhóm giao dịch bị ghi thiếu trường bắt buộc.

Cần phân biệt **triệu chứng/hậu quả nằm trong phạm vi incident gốc** với **secondary incident thật sự**. Ví dụ queue tăng là một chỉ số quan trọng của cùng checkout incident, nhưng **không mặc nhiên** tạo incident mới. Chỉ tách khi tác động và nhu cầu điều phối riêng đủ đáng kể theo quy định.

### 2.4. Sự cố độc lập (independent)

Hai incident có thể xảy ra cùng phút và cùng cluster mà **không có liên hệ đáng tin cậy**. Tạo mối quan hệ giả có thể khiến kỹ sư đuổi theo sai giả thuyết, dùng sai biện pháp giảm thiểu hoặc đóng cả hai cùng lúc. Khi đã xác minh độc lập, giữ hai ID riêng; có thể ghi chú rằng đã xét và loại trừ quan hệ.

### Bảng so sánh nhanh

| Đặc điểm | Duplicate | Related | Secondary | Independent |
|---|---|---|---|---|
| Cùng một đợt cần điều phối? | **Có**, theo bằng chứng. | Không nhất thiết. | Thường là tác động thứ hai có quan hệ với đợt đầu. | Không. |
| Quan hệ nhân quả? | Không phải yêu cầu phân loại. | Có thể chỉ liên quan thời gian/phụ thuộc. | Có cơ sở cho chiều **nguồn → hậu quả**. | Không có cơ sở liên hệ. |
| Hành động ưu tiên | **Merge/đánh dấu trùng** vào bản ghi chuẩn. | **Link** có loại quan hệ. | **Link có hướng**, điều phối tác động riêng khi đủ ngưỡng. | Giữ tách; không gộp giả. |
| Một hay nhiều ID hoạt động? | Một ID canonical. | Thường nhiều ID. | Có thể nhiều ID nếu đủ tiêu chí secondary incident. | Nhiều ID. |
| Recovery và severity | Một tập tiêu chí sau khi gộp. | Mỗi incident tự đánh giá. | Mỗi incident độc lập khi tách; theo dõi phụ thuộc. | Độc lập. |

## 3. Quyết định ở cấp incident chứ không ở cấp alert

Một nhóm cảnh báo chưa đủ căn cứ cho việc tạo incident thứ cấp hoặc đánh dấu trùng. Triage nên trả lời các câu hỏi theo thứ tự:

1. **Có tác động hoặc rủi ro đủ tiêu chí incident không?** Nếu không, giữ alert/event và tiếp tục theo dõi thay vì tạo thêm INC không cần thiết.
2. **Có bản ghi đang quản lý đúng đợt tác động này chưa?** Nếu có, thêm alert/workstream hoặc xử lý duplicate record.
3. **Có tác động khác đòi mục tiêu phục hồi, nhóm trực hoặc trách nhiệm riêng?** Nếu có, cân nhắc incident thứ hai.
4. **Hai đợt có quan hệ gì?** Cùng dependency, cùng change, cùng tác động, hậu quả do hành động giảm thiểu hay quan hệ chưa rõ?
5. **Mức bằng chứng và độ chắc chắn đến đâu?** Có thể đặt related-suspected rồi nâng thành confirmed; không cần chờ điều tra xong mới ứng phó.
6. **Quyết định có an toàn cho việc phục hồi và truyền thông không?** Một khi merge, thông báo và trạng thái có thể ảnh hưởng đến các nhóm đang nhận page.

**Không chờ kết quả phân loại để giảm tác động nghiêm trọng.** Khi có nguy cơ dữ liệu hoặc gián đoạn diện rộng, IC phải kích hoạt điều phối phù hợp ngay; phân loại quan hệ và chọn ID có thể được điều chỉnh có lưu vết.

### Sơ đồ quyết định tổng quát

~~~mermaid
flowchart TD
    A["Alert / báo cáo / hồ sơ mới"] --> B{"Có tác động hoặc rủi ro đủ tiêu chí incident?"}
    B -->|"Chưa"| C["Triage và giữ alert/event; không tạo INC giả"]
    B -->|"Có"| D{"Đã có incident quản lý cùng đợt?"}
    D -->|"Có, là cùng hồ sơ"| E["Thêm evidence hoặc workstream"]
    D -->|"Có, nhưng tạo ticket thứ hai"| F["Đánh giá duplicate và chọn canonical"]
    D -->|"Không chắc / phạm vi khác"| G{"Có tác động độc lập cần điều phối riêng?"}
    G -->|"Có"| H["Tạo/giữ incident riêng, đánh giá relation"]
    G -->|"Chưa"| I["Kiểm tra thêm, link tạm suspected"]
    F --> J["Merge hoặc đánh dấu duplicate có audit"]
    H --> K{"Có bằng chứng nguồn gây tác động thứ cấp?"}
    K -->|"Có"| L["Link hướng source → secondary"]
    K -->|"Chưa rõ"| M["Link related/suspected hoặc giữ độc lập"]
    J --> N["Cập nhật IC, severity, timeline, truyền thông"]
    L --> N
    M --> N
    E --> N
~~~

Sơ đồ là **mô hình ra quyết định**, không thay thế quy tắc severity và thẩm quyền trong tổ chức. Các đường hồi quy cần được cho phép: một liên kết suspected có thể được xác nhận, sửa loại hoặc bỏ liên kết nếu bằng chứng mới xuất hiện.

## 4. Tiêu chí chọn merge, link, workstream hay incident mới

### 4.1. Khi nào nên merge hai incident?

Merge phù hợp khi các điều kiện sau được xác minh ở mức chấp nhận:

- Hai record biểu diễn **cùng một đợt tác động** và mục tiêu khôi phục.
- Không tồn tại nhu cầu pháp lý, bảo mật hoặc quyền truy cập bắt buộc phải quản lý riêng.
- Đội vận hành thống nhất **IC và kênh điều phối chính**, có cách giữ đủ workstream kỹ thuật.
- Có **bản ghi canonical** và quy tắc giữ ID cũ làm alias/redirect để người nhận page tìm được nguồn chuẩn.
- Severity, phạm vi, timeline, hồ sơ thay đổi, alert, task và thông báo từ cả hai bản ghi được đối chiếu trước khi merge.

**Không merge chỉ vì hai ticket cùng nhắc tên dịch vụ.** Checkout có thể gặp lỗi thanh toán và lỗi tính phí vận chuyển độc lập. Nếu hai luồng cần khôi phục khác nhau, merge có thể che mất tiến độ của một luồng.

### 4.2. Khi nào nên dùng một incident với nhiều workstream?

Dùng một incident nếu tác động thuộc **cùng một đợt** và IC có thể quản lý dưới một mục tiêu phục hồi, dù nhiều nhóm cùng tham gia. Ví dụ:

- Workstream A: checkout kiểm tra API 5xx.
- Workstream B: payment kiểm tra timeout và config retry.
- Workstream C: order-worker đối soát các đơn cần xử lý lại.

Mỗi workstream có owner, tác vụ, trạng thái và bằng chứng. **Workstream không cần có incident ID riêng** nếu không có lý do vận hành để tách.

### 4.3. Khi nào nên giữ hai incident có liên kết?

Các tiêu chí thường ủng hộ liên kết thay vì merge:

| Tiêu chí | Ví dụ | Hướng xử lý |
|---|---|---|
| **Nhóm khách hàng và phạm vi khác** | Checkout vùng A thất bại; invoice ở vùng B chậm do dependency chung. | Hai ID có quan hệ chung dependency. |
| **Mức độ nghiêm trọng khác** | Cổng thanh toán chậm nhẹ nhưng xử lý đơn ghi sai tiền. | Đánh severity và khôi phục riêng; có cơ chế escalation cho dữ liệu. |
| **Phương án giảm thiểu độc lập** | Checkout rollback ngay; order-worker cần replay queue an toàn trong vài giờ. | Theo dõi hai tiến độ và trạng thái phục hồi riêng. |
| **IC/kênh truyền thông khác** | Hai đơn vị kinh doanh có quy định thông báo khách hàng khác nhau. | Liên kết kỹ thuật nhưng giữ quyền điều phối phù hợp. |
| **Thời điểm ảnh hưởng tách biệt** | Lỗi tái phát sau khi incident trước CLOSED. | Tạo incident liên kết mới theo chính sách. |
| **Quan hệ mới chỉ là giả thuyết** | Hai dịch vụ cùng tăng 5xx nhưng chưa xác nhận dependency chung. | Giữ riêng, ghi link suspected và mốc điều tra lại. |

Đừng tạo một “parent incident” chỉ để đạt được một con số duy nhất nếu parent không có mục đích điều phối rõ. Parent–child là một **cách biểu diễn quan hệ**, không phải giải pháp cho mọi tình huống.

## 5. Xử lý sự cố trùng: chọn bản ghi chuẩn và bảo toàn lịch sử

### 5.1. Vì sao duplicate nguy hiểm?

Hai incident trùng có thể tạo **hai IC ra quyết định khác nhau**, hai status page với giờ phục hồi mâu thuẫn, phân tán log và gây page lặp. Nếu cùng một đợt được ghi hai lần, số liệu tần suất/MTTR và báo cáo vận hành cũng có thể sai.

Ngược lại, xóa thẳng bản ghi trùng để “dọn sạch” có thể làm mất alert đầu tiên, ticket khách hàng, quyết định rollback và bằng chứng về thời điểm người dùng chịu ảnh hưởng.

### 5.2. Chọn canonical record

Thông thường ưu tiên bản ghi:

1. Có IC rõ ràng và đang là kênh điều phối được nhiều nhóm dùng.
2. Có thông tin phạm vi và sự kiện timeline đầy đủ, truy cập được.
3. Đã được trích dẫn trong thông báo nội bộ/khách hàng hoặc kết nối với hệ thống paging.
4. Có khả năng nhận thêm evidence, workstream và liên kết mà không phá lịch sử.

**ID được tạo sớm nhất không bắt buộc là canonical.** Tuy nhiên, nếu ID cũ đã phổ biến trong trao đổi, việc chọn ID khác cần có alias/redirect và thông báo để tránh nhầm lẫn.

### 5.3. Quy trình merge có kiểm toán

| Bước | Hành động | Kiểm tra kết quả |
|---|---|---|
| **1. Xác minh trùng** | So tác động, thời gian, phạm vi, mục tiêu phục hồi và người chịu trách nhiệm. | Có lý do cụ thể, không chỉ giống tiêu đề. |
| **2. Thống nhất IC** | Hai đội đồng thuận một IC và technical owner; chuyển thông tin từ kênh còn lại. | Không có hai lệnh thay đổi production mâu thuẫn. |
| **3. Chọn canonical** | Giữ bản ghi chính, xác định record còn lại là duplicate. | Có quan hệ duplicate-of hoặc merged-into rõ ràng. |
| **4. Hợp nhất chứng cứ** | Liên kết alert, log/trace, ticket, timestamp, nhận định và action item. | Không mất mốc phát hiện sớm, không xóa bằng chứng khác biệt. |
| **5. Đối chiếu severity/state** | Dựa trên tác động tổng thể và tiêu chí phục hồi hiện tại. | Không tự lấy severity cao nhất hoặc state “Resolved” của một record mà bỏ qua phạm vi. |
| **6. Cập nhật paging và thông báo** | Chỉ một đầu mối điều phối; thông báo nơi theo dõi chính. | Những người nhận thông báo cũ biết canonical ID. |
| **7. Đánh dấu record trùng** | Đóng kiểu duplicate/merged, giữ timestamp và redirect. | Có actor, reason, effective_at và lịch sử truy cập. |
| **8. Xem lại sau merge** | Kiểm tra dashboard, incident timeline, truyền thông và chủ sở hữu. | Không còn ticket trùng đang nhận quyết định song song. |

**Đóng bản ghi duplicate không phải xác nhận dịch vụ đã phục hồi.** Trạng thái cho bản ghi trùng nên được phân loại riêng (ví dụ **DUPLICATE/MERGED**); không đánh **RESOLVED** như thể nó là một đợt tác động đã được khắc phục. Nếu công cụ chỉ cho đóng ticket, cần ghi rõ **resolution_reason=duplicate**, canonical ID và lý do.

### 5.4. Nếu đã gửi hai thông báo khác nhau?

Communications Lead nên phát thông báo hợp nhất nêu **mã sự cố chính, phạm vi ảnh hưởng và nhịp cập nhật**, đồng thời liên kết/cải chính thông báo trước nếu cần. Không âm thầm xóa một thông báo khách hàng đã nhận. Giải thích rằng hai bản ghi kỹ thuật được hợp nhất không có nghĩa hai đợt ảnh hưởng đã được sửa.

## 6. Quản lý các sự cố liên quan không nên merge

**Related** nên có loại quan hệ cụ thể và không tự suy ra nhân quả:

| Quan hệ | Ý nghĩa | Hướng liên kết |
|---|---|---|
| **shares_dependency_with** | Cùng dựa vào một hệ thống/phía nhà cung cấp. | Thường đối xứng. |
| **same_change_as** | Có cùng thay đổi liên quan, chưa chắc thay đổi gây lỗi. | Thường đối xứng. |
| **suspected_common_cause** | Có giả thuyết cùng nguyên nhân nhưng chưa xác minh. | Thường đối xứng, mức chắc chắn thấp. |
| **duplicate_of** | Bản ghi trùng chỉ về incident chuẩn. | **Có hướng**, duplicate → canonical. |
| **caused_by / caused** | Bằng chứng cho thấy một incident là nguyên nhân gây incident khác. | **Có hướng**, nguồn → hệ quả. |
| **recurrence_of** | Đợt ảnh hưởng mới liên hệ incident trước. | **Có hướng**, mới → cũ. |
| **parent_of / child_of** | Cấu trúc điều phối nhóm hoặc chuỗi ảnh hưởng theo chính sách. | Có hướng và quy tắc trách nhiệm. |

Các tên quan hệ là **schema minh họa**; hệ thống thật có thể đặt tên khác. Một liên kết **shares_dependency_with** không được tự đổi thành **caused_by** chỉ vì hai incident cùng hết khi nhà cung cấp phục hồi. Cần thêm bằng chứng về cơ chế liên hệ nếu muốn khẳng định nhân quả.

### Tránh lạm dụng quan hệ parent–child

Parent–child hữu ích khi cần một incident điều phối cấp tổng và nhiều incident thành phần. Nhưng phải xác định:

- **Parent IC** chịu trách nhiệm điều phối chung và tổng hợp truyền thông ở mức nào?
- **Child IC** còn quyền quyết định gì trong phạm vi riêng?
- Severity ở parent phản ánh tác động tổng hợp ra sao, có được tự kế thừa severity của child không?
- **Khi parent phục hồi**, child có tự đóng không? Câu trả lời mặc định nên là **không**, trừ khi guard của chính child đã đạt và policy nêu rõ.
- Có quy tắc kiểm soát **liên kết vòng** và trùng parent không? Ví dụ không cho A là parent của B rồi B là parent của A.
- Nếu liên kết bị chứng minh sai, có thể **unlink/reparent** có lịch sử không?

Một quan hệ để **nhìn toàn cảnh** không được xóa quyền sở hữu của incident đang cần khôi phục riêng.

## 7. Khi nào một hậu quả trở thành sự cố thứ cấp?

Một alert hậu quả không tự động cần tạo incident thứ cấp. Tiêu chí quyết định nên xét:

1. **Có tác động đáng kể riêng?** Chẳng hạn người dùng thanh toán được nhưng đơn đã thanh toán không được phát hành biên nhận, hoặc sai trạng thái nghiệp vụ cần xử lý khẩn cấp.
2. **Tác động có thể tiếp diễn sau khi nguồn chính phục hồi?** Ví dụ checkout trở lại bình thường nhưng queue replay vẫn cần nhiều giờ.
3. **Có biện pháp khôi phục và owner riêng?** Nhóm fulfillment cần replay an toàn và đối soát, khác rollback cổng thanh toán.
4. **Có mức độ nghiêm trọng hoặc nghĩa vụ thông báo riêng?** Dữ liệu bị sai có thể buộc khởi động quy trình khác, ngay cả khi số request lỗi thấp.
5. **Tách incident giúp ra quyết định tốt hơn không?** Nếu chỉ thêm một ID mà vẫn cùng IC, cùng mục tiêu và cùng tiêu chí đóng, dùng workstream có thể phù hợp hơn.

### So sánh triệu chứng và secondary incident

| Tình huống | Gợi ý xử lý | Vì sao |
|---|---|---|
| Checkout 5xx tăng và latency tăng cùng lúc. | **Một incident**, hai alert. | Cùng trải nghiệm chịu ảnh hưởng, chưa có tác động độc lập. |
| Queue order-worker tăng trong khi checkout lỗi, được xử lý hoàn toàn cùng rollback. | **Workstream trong incident chính**. | Đã nằm trong phạm vi và tiêu chí phục hồi chung. |
| Checkout đã khỏe nhưng tác vụ phát hành đơn đã thanh toán vẫn bị treo, cần replay/đối soát riêng và ảnh hưởng người dùng. | **Cân nhắc secondary incident**, liên kết nguyên nhân. | Có tiến độ khôi phục, owner và phạm vi tác động riêng. |
| Rollback checkout tạo lỗi schema khiến đơn hàng bị ghi thiếu dữ liệu. | **Thường nên declare incident dữ liệu riêng** nếu đủ ngưỡng; gắn liên kết tới hành động ứng phó. | Rủi ro dữ liệu có thể có severity và quy trình phục hồi khác. |
| Sau sự cố, có việc viết thêm unit test và cập nhật runbook. | **Follow-up task**, không phải secondary incident. | Không phải tác động production mới đang cần điều phối khẩn cấp. |

### Quan hệ nhân quả cần mức chắc chắn

Ví dụ “queue lỗi sau khi checkout gặp timeout” mới là **tương quan và thứ tự thời gian**. Để kết luận nguồn chính **gây ra** lỗi thứ cấp, nên có bằng chứng từ trace, luồng message, retry, dependency hoặc kiểm thử đối chiếu. Trong lúc ứng phó, có thể ghi:

> “INC-103 **nghi là hậu quả** của retry tăng trong INC-101; đang xác minh luồng message. Hai incident có owner và mục tiêu phục hồi riêng.”

Sau điều tra, nếu xác minh do một cron job độc lập, đổi quan hệ thành **independent** hoặc bỏ link có kiểm toán. Đây là điều chỉnh theo bằng chứng, không phải lý do quy trách nhiệm cá nhân.

## 8. Phân biệt sự cố thứ cấp do lan truyền và do biện pháp khắc phục

### 8.1. Lan truyền qua hệ thống phụ thuộc

Ví dụ checkout timeout làm người dùng gửi lại giao dịch; retry ở application và worker không có giới hạn phù hợp; queue downstream tăng, các tác vụ cấp biên nhận bị chậm. Khi thiết kế runbook cần xác định:

- **Cơ chế lan truyền:** yêu cầu nào retry, queue nào nhận, dữ liệu bị ghi mấy lần?
- **Cách cô lập:** giới hạn retry/circuit breaker, chặn luồng lỗi, ưu tiên traffic thiết yếu.
- **Hành động giải cứu hậu quả:** replay message an toàn, kiểm tra idempotency, đối soát nghiệp vụ.
- **Bằng chứng phục hồi:** không chỉ checkout API khỏe mà người dùng đã nhận kết quả đúng và dữ liệu không sai.

Nếu sự cố thứ cấp vẫn đang ảnh hưởng, không được coi việc phục hồi dependency gốc là **hoàn thành mọi tác động**.

### 8.2. Sự cố do hoạt động ứng phó gây ra

Ví dụ rollback được áp dụng để giải quyết timeout nhưng phiên bản cũ không đọc được schema mới, dẫn tới lỗi đồng bộ đơn. Khi đó:

1. Dừng hoặc đảo ngược thao tác nếu an toàn và cần thiết; ưu tiên ngăn dữ liệu sai lan rộng.
2. Đánh giá mức ảnh hưởng của lỗi mới và declare incident riêng khi đạt tiêu chí.
3. Ghi **change/action ID, thời điểm, người phê duyệt, người thực hiện, dữ liệu hậu quả**, nhưng không biến liên kết “caused_by_mitigation” thành cáo buộc cá nhân.
4. Phân quyền IC rõ: một IC điều phối tổng thể có thể hữu ích, nhưng sự cố dữ liệu có thể cần chủ trách nhiệm riêng.
5. Thiết lập biện pháp phục hồi và thông báo phù hợp cho tác động mới.
6. Trong postmortem, xem xét guard rollback, kiểm thử tương thích schema, môi trường canary và quyết định dưới áp lực.

**Secondary incident do mitigation** không có nghĩa ban đầu đội “lẽ ra phải biết chắc”; cần phân tích điều kiện hệ thống, công cụ và thông tin sẵn có tại thời điểm quyết định.

## 9. Tình huống xuyên suốt: một duplicate, một secondary và một incident độc lập

Giả định môi trường checkout tại vùng A có payment-gateway, order-worker và dịch vụ phát hành biên nhận. Thời gian được ghi theo UTC+07:00; các số liệu chỉ nhằm minh họa phương pháp.

| Thời điểm | Sự kiện/bằng chứng | Quyết định quản lý |
|---|---|---|
| **10:02** | Checkout bắt đầu timeout, tỷ lệ giao dịch lỗi tăng lên 18%. | Ảnh hưởng chính bắt đầu, có thể ước lượng từ telemetry. |
| **10:05** | Alert checkout success rate và payment timeout cùng phát. | On-call triage các tín hiệu của một đợt ảnh hưởng. |
| **10:07** | Đội checkout declare **INC-101**, SEV2; IC được chỉ định. | Incident checkout chính. |
| **10:09** | Đội payment chưa biết INC-101, tạo **INC-102** về timeout cùng giao dịch. | **Ứng viên duplicate**, chưa xóa khi chưa đối chiếu. |
| **10:11** | IC hai đội đối chiếu vùng, user journey, thời gian và giao dịch mẫu; xác nhận cùng đợt. | Chọn **INC-101 canonical**; INC-102 → duplicate-of INC-101. |
| **10:13** | Alert, log và ticket từ INC-102 được chuyển liên kết; cập nhật các nhóm về kênh chính. | Giữ alias, history, loại bỏ điều phối trùng. |
| **10:16** | Queue tạo biên nhận cho **đơn đã thanh toán** bắt đầu tồn đọng và việc xác nhận đơn bị chậm. | Ghi mốc ảnh hưởng downstream; bắt đầu điều tra quan hệ. |
| **10:20** | Đội fulfillment xác nhận nhiều đơn đã thu tiền nhưng chưa phát hành biên nhận, cần replay an toàn riêng. | Tác động đáng kể và mục tiêu khôi phục khác checkout API. |
| **10:23** | Fulfillment declare **INC-103**, severity theo phạm vi riêng; gắn link **suspected_secondary_of INC-101**. | Hai incident liên kết, mỗi đội giữ owner và checklist phục hồi. |
| **10:28** | Trace message cho thấy retry từ lỗi payment làm hàng đợi xử lý biên nhận bị nghẽn. | Nâng quan hệ thành **confirmed secondary**, ghi evidence. |
| **10:30** | Rollback cấu hình payment; checkout bắt đầu phục hồi. | INC-101 chuyển Monitoring sau kiểm tra. |
| **10:35** | Một alert search-index lag xuất hiện sau deploy search riêng. | **Không gộp** vào INC-101/103; triage độc lập, có thể declare INC-104 nếu đạt ngưỡng. |
| **10:45** | Checkout success rate, E2E checkout và các phân đoạn từng lỗi ổn định đủ tiêu chí. | **INC-101 RESOLVED** trong phạm vi checkout; INC-103 vẫn đang ứng phó. |
| **11:05** | INC-103 đang replay queue, đối soát đơn và xác nhận không có phát hành trùng. | **INC-103 vẫn RESPONDING/MONITORING**, không tự đóng cùng INC-101. |
| **11:20** | Hết tồn đọng ảnh hưởng, đối soát và luồng nhận biên nhận đạt tiêu chí. | **INC-103 RESOLVED**; thông báo rõ phần tác động thứ cấp đã phục hồi. |

### Cách tổ chức điều phối trong tình huống

- **IC checkout (INC-101):** chịu trách nhiệm tác động checkout, rollback tuyến payment và kiểm chứng giao dịch mới; phối hợp với payment.
- **IC fulfillment (INC-103):** chịu trách nhiệm giải quyết biên nhận cho đơn đã thanh toán, replay an toàn và đối soát; không chờ checkout IC đóng hộ.
- **Communications Lead:** có thể dùng một đầu mối truyền thông tổng hợp để khách hàng không nhận thông báo mâu thuẫn, nhưng phải phản ánh **trạng thái riêng của hai chức năng**.
- **Scribe hoặc incident analyst:** ghi mọi quyết định duplicate/secondary, thời điểm và bằng chứng; giữ alert gốc.
- **Search on-call:** triage search lag độc lập; tránh bị bỏ quên vì tất cả đang tập trung vào checkout.

### Vì sao INC-102 là duplicate nhưng INC-103 không phải?

INC-102 ban đầu diễn đạt **cùng một đợt checkout timeout** với mục tiêu phục hồi trùng. Đội có thể thống nhất một IC, một severity và một kênh chính.

INC-103 mô tả **tác động khác đã xuất hiện ở kết quả nghiệp vụ của đơn đã thu tiền**, với đường khôi phục riêng cần replay và đối soát. Mặc dù ban đầu bị kích hoạt bởi lỗi payment, nó không tự biến mất khi checkout API khỏe. Vì vậy tách incident có liên kết sẽ làm tiến độ và trách nhiệm rõ hơn.

**Lưu ý:** Nếu tổ chức định nghĩa phạm vi INC-101 bao gồm toàn bộ checkout *và phát hành đơn*, đồng thời một IC đủ khả năng điều phối trọn vẹn, cũng có thể giữ backlog là workstream trong incident chính và không tạo INC-103. Quyết định phải dựa trên tiêu chí phạm vi và khả năng điều phối, **không phải một cách phân loại cứng nhắc**.

### Tính thời gian ảnh hưởng để tránh đếm trùng

Giả định hai khoảng tác động đã được xác minh:

| Incident | Khoảng ảnh hưởng | Thời lượng |
|---|---|---|
| INC-101 — checkout | 10:02–10:45 | **43 phút** |
| INC-103 — cấp biên nhận | 10:16–11:20 | **64 phút** |
| Thời gian hai tác động chồng nhau | 10:16–10:45 | **29 phút** |
| Khoảng thời gian có ít nhất một tác động | 10:02–11:20 | **78 phút** |

Tổng riêng từng incident là **43 + 64 = 107 phút ảnh hưởng theo dịch vụ**. Nhưng không được gọi đây là **107 phút downtime liên tục của toàn nền tảng**, vì 29 phút bị đếm hai lần khi xét trục thời gian chung. Nếu mục tiêu là “thời gian nền tảng có ít nhất một tác động”, hợp các khoảng cho ra **43 + 64 − 29 = 78 phút**.

Không cộng INC-102 thêm một lần vì đó là duplicate. Cũng không đánh đồng 78 phút với tổng **user-minutes**: cách tính ảnh hưởng theo số lượng người dùng và thời gian cần dữ liệu chi tiết về từng nhóm người dùng, tránh đếm trùng cùng một khách hàng.

## 10. Hình dung mạng quan hệ (incident graph)

Thay vì lưu một ghi chú tự do “có liên quan”, có thể biểu diễn quan hệ dưới dạng đồ thị có hướng:

~~~mermaid
flowchart LR
    A["INC-101<br/>Checkout timeout"] -->|"duplicate canonical cho"| B["INC-102<br/>Bản ghi trùng"]
    A -->|"gây tác động thứ cấp (đã xác minh)"| C["INC-103<br/>Biên nhận chậm"]
    D["INC-104<br/>Search lag"] -. "không có bằng chứng liên quan" .-> A
~~~

Trong dữ liệu nên nhất quán chiều liên kết: ví dụ **INC-102 duplicate_of INC-101**; **INC-103 secondary_of INC-101**. Đồ thị hiển thị có thể vẽ mũi tên theo chiều ngược để dễ đọc, nhưng schema và báo cáo cần một quy ước duy nhất.

### Chống nhầm lẫn về quan hệ

- **Cùng dependency** không tự động có nghĩa **một incident gây ra incident kia**.
- **Cùng change** không chắc là **duplicate**; hai lỗi khác nhau có thể cùng do một deploy.
- **Có parent** không có nghĩa parent được phép đóng mọi child.
- **Một child bị duplicate** cần được hợp nhất trước hoặc cập nhật parent link nhất quán.
- **Quan hệ causal nên tránh vòng khép kín không có giải thích**. Nếu hệ thống có feedback loop (A làm B chậm, B lại làm A suy giảm), mô hình nên ghi từng **sự kiện và cơ chế phản hồi** thay vì giả lập quan hệ một chiều đơn giản.

## 11. Severity, vòng đời và điều kiện phục hồi độc lập

### 11.1. Không kế thừa severity máy móc

INC-101 có thể SEV2 vì 18% checkout thất bại, còn INC-103 có thể có mức severity khác tùy tỷ lệ biên nhận trễ, rủi ro ghi trùng và yêu cầu tuân thủ. **Severity của secondary không tự bằng severity của primary**, cũng không được tự hạ vì sự cố ban đầu đã giảm.

Nếu hai incident có tác động gộp lên người dùng lớn hơn từng incident riêng, IC điều phối cấp tổng cần đánh giá ảnh hưởng **toàn cảnh**, nhưng không biến việc cộng số alert thành một công thức severity.

### 11.2. Không đóng theo quan hệ, đóng theo tiêu chí

| Sự kiện | INC-101 | INC-103 |
|---|---|---|
| Checkout rollback thành công | Đang đánh giá hiệu quả; chưa chắc Resolved. | Vẫn xử lý queue/đối soát. |
| Checkout xác nhận phục hồi | Có thể **RESOLVED** theo scope checkout. | Vẫn **RESPONDING/MONITORING** nếu tác động biên nhận còn. |
| Biên nhận và dữ liệu đạt tiêu chí | Không cần mở lại nếu checkout vẫn khỏe. | **RESOLVED** theo bằng chứng riêng. |
| Đóng điều phối và giao follow-up | Đóng theo checklist INC-101. | Đóng theo checklist INC-103, không tự theo parent. |

Một nút “resolve parent” trong công cụ chỉ nên tự cập nhật child nếu policy và guard của từng child đều được kiểm tra. Mặc định an toàn: **cập nhật quan hệ và nhắc owner kiểm tra, không auto-close hàng loạt**.

### 11.3. Tái phát sau khi đã phục hồi

Nếu INC-103 tái phát trong khi INC-101 đã CLOSED, việc mở lại/declare một incident mới phụ thuộc **đợt tác động và chính sách**. Giữ quan hệ với incident nguồn cũ, nhưng không làm giả rằng checkout lại lỗi nếu checkout vẫn bình thường. Hệ thống KPI cần phân biệt **episode mới của secondary** với **phục hồi chưa hoàn chỉnh**.

## 12. Quyền điều phối và truyền thông khi có nhiều incident liên kết

### Các vai trò nên được ghi rõ

| Vai trò | Trách nhiệm |
|---|---|
| **Primary IC** | Điều phối mục tiêu phục hồi của incident chính; giữ nhịp cập nhật và phạm vi hiện tại. |
| **Secondary/child IC** | Đánh giá severity, đưa quyết định kỹ thuật và xác nhận phục hồi cho tác động thứ cấp được giao. |
| **Coordination lead / umbrella IC (nếu có)** | Xử lý xung đột nguồn lực, thứ tự thao tác, phụ thuộc chéo và một bản cập nhật toàn cảnh. |
| **Technical Leads** | Xác minh giả thuyết, triển khai biện pháp có kiểm soát, cung cấp bằng chứng cho từng guard phục hồi. |
| **Communications Lead** | Duy trì thông điệp thống nhất nhưng không làm mất trạng thái riêng của từng chức năng. |
| **Scribe** | Giữ timeline, quyết định merge/link/split, lý do và thời điểm có hiệu lực. |

Không nhất thiết cần thêm một umbrella IC nếu chỉ có hai nhóm phối hợp đơn giản. Nhưng nếu một thao tác rollback của primary có thể khiến secondary mất dữ liệu, phải có **quy trình trao đổi trước thay đổi và người được quyền dừng** theo chính sách.

### Tránh thông báo mâu thuẫn

**Không nên:** “Sự cố đã giải quyết hoàn toàn” khi checkout khỏe nhưng biên nhận vẫn tồn.

**Nên:** “Chức năng thanh toán mới đã phục hồi lúc 10:45. Một số giao dịch trước đó vẫn đang chờ phát hành biên nhận; đội fulfillment đang xử lý và xác minh dữ liệu. Chúng tôi sẽ cập nhật phần tồn đọng lúc 11:10.”

Như vậy khách hàng hiểu rõ **phần nào đã khỏe, phần nào còn ảnh hưởng**. Nếu status page chỉ hỗ trợ một trạng thái tổng, Communications Lead phải chọn thông điệp không làm nhẹ tình trạng đang ảnh hưởng, hoặc dùng incident thành phần để hiển thị đúng. Tên trạng thái nội bộ và trạng thái công khai có thể khác nhau theo công cụ, nhưng thông điệp không được che ảnh hưởng còn lại.

## 13. Thiết kế schema quản lý quan hệ và lịch sử quyết định

Đừng chỉ lưu danh sách **related IDs** không giải thích. Một liên kết nên có:

- Hai incident ID và **loại quan hệ**.
- **Chiều quan hệ** nếu có (duplicate → canonical, secondary → source).
- **Nguồn xác minh**, link log/trace/change/ticket phù hợp và mức tin cậy.
- **Người hoặc rule tạo liên kết**, thời điểm có hiệu lực và thời điểm ghi vào công cụ.
- Trạng thái liên kết: suspected, confirmed, retracted/corrected.
- Quyết định liên quan đến ownership, severity, communication và quyền truy cập.

### 13.1. Hồ sơ incident mẫu

~~~yaml
incident_id: INC-103
service: fulfillment
summary: 'Biên nhận đơn đã thanh toán phát hành chậm'
severity: SEV2   # Minh họa; phải đánh theo tác động thực tế
workflow_state: RESPONDING
incident_commander: 'IC-fulfillment'
impact_started_at: '2026-12-01T10:16:00+07:00'
detected_at: '2026-12-01T10:20:00+07:00'
declared_at: '2026-12-01T10:23:00+07:00'
recovery_criteria:
  - 'Các biên nhận tồn đã được phát hành hoặc xử lý ngoại lệ an toàn'
  - 'Không có đơn phát hành trùng hoặc sai dữ liệu'
  - 'Queue lag trở về ngưỡng và ổn định theo runbook'
related_incidents:
  - other_incident_id: INC-101
    relation: secondary_of
    confidence: confirmed
    evidence: 'Trace luồng message và biểu đồ retry'
    linked_at: '2026-12-01T10:23:00+07:00'
    confirmed_at: '2026-12-01T10:28:00+07:00'
~~~

### 13.2. Bản ghi đánh dấu duplicate

~~~yaml
incident_id: INC-102
workflow_state: DUPLICATE
canonical_incident_id: INC-101
duplicate_decision:
  decided_at: '2026-12-01T10:11:00+07:00'
  decided_by: 'IC-checkout / IC-payment'
  reason: 'Cùng đợt checkout timeout và cùng mục tiêu phục hồi'
  evidence:
    - 'Cùng vùng A, thời gian và user journey'
    - 'Trace timeout trùng những giao dịch đã báo ở INC-101'
  migrated:
    alerts: true
    timeline_references: true
    tasks: true
    communication_alias: true
~~~

**DUPLICATE** là trạng thái nghiệp vụ hoặc resolution reason minh họa, không phải từ khóa bắt buộc của mọi công cụ. Khi record trùng từng có incident severity/state riêng, cần ghi nguyên trạng trước khi merge để phục vụ kiểm toán; không tự sửa thời điểm ảnh hưởng bằng giá trị của record canonical.

### 13.3. Event quan hệ có thể kiểm toán

~~~yaml
event_id: relation-301
event_type: incident_relation_changed
source_incident_id: INC-103
target_incident_id: INC-101
old_relation: suspected_secondary_of
new_relation: secondary_of
confidence: confirmed
effective_at: '2026-12-01T10:28:00+07:00'
recorded_at: '2026-12-01T10:28:04+07:00'
actor: 'Technical Lead + IC fulfillment'
reason: 'Trace xác nhận retry payment làm nghẽn queue biên nhận'
evidence:
  - 'Request trace sang message broker'
  - 'Metric retry tăng tương ứng với queue lag'
~~~

Đây đều là **schema học tập**, không phải định dạng mặc định của PagerDuty, Jira hay ServiceNow. Trong hệ thống thật, mỗi evidence cần link có quyền truy cập hợp lệ, không nhúng dữ liệu khách hàng nhạy cảm vào kênh công khai. Nếu thay đổi loại quan hệ, lưu cả trước/sau; **không xóa lặng lẽ kết luận từng tồn tại**.

## 14. Cơ chế tự động hóa: đề xuất, xác nhận và có thể đảo ngược

Tự động hóa giúp tìm candidate duplicate và related incident, nhưng việc gộp sai có thể giấu ảnh hưởng. Vì vậy nên chia mức quyền theo **độ chắc chắn của điều kiện**.

| Trường hợp | Hành động tự động phù hợp | Khi nào cần con người? |
|---|---|---|
| Hai notification trùng cùng alert ID. | Dedup alert notification. | Khi alert có dấu hiệu mức độ ảnh hưởng mới hoặc logic dedup không rõ. |
| Hai incident cùng fingerprint tác động, cùng scope và gần thời gian. | **Gợi ý duplicate** với evidence; hạn chế page trùng có kiểm soát. | Trước merge record nếu đang có hai IC hoặc thông báo riêng. |
| Hai incident chia sẻ dependency. | Đề xuất link **shares_dependency_with**. | Trước khi gán nhân quả/secondary. |
| Queue tăng sau checkout timeout. | Đề xuất **suspected_secondary_of** nếu tiêu chí tác động riêng có thể đạt. | Để xác minh rủi ro nghiệp vụ, quyết định declare và relation causal. |
| Source incident RESOLVED. | Nhắc secondary owner đánh giá phục hồi. | **Không tự RESOLVE secondary** nếu guard chưa đạt. |
| Phát hiện link sai. | Cho phép đề xuất unlink/split. | IC xác nhận tác động tới ownership, severity và thông báo. |

### Pseudocode minh họa

~~~text
triage_incident_record(candidate):
    impact = verify_user_impact_and_risk(candidate)
    if not impact.meets_incident_threshold:
        retain_as_event_or_alert(candidate)
        return

    existing = find_incidents_by_scope_time_and_dependency(impact)
    duplicate = evaluate_same_operational_episode(candidate, existing)

    if duplicate.is_high_confidence:
        request_authorized_merge_review(candidate, duplicate.canonical)
        preserve_alerts_timeline_and_alias(candidate)
        return

    relation = evaluate_relationship(candidate, existing)
    if relation.has_evidence:
        propose_typed_relation_with_confidence(candidate, relation)

    if impact.needs_independent_recovery_and_command:
        declare_or_keep_separate_incident(candidate)
    else if existing.has_one_shared_recovery_goal:
        attach_as_workstream_with_owner(candidate, existing)

    always:
        record_decision_actor_reason_and_evidence()
        reevaluate_severity_and_communication_if_scope_changed()
~~~

Đây là **pseudocode trình bày tư duy**, không triển khai trực tiếp. Trong thực tế còn cần quyền hạn, idempotency key, optimistic concurrency/phiên bản và cơ chế xử lý hai IC cùng thao tác merge. Khi hệ thống ghi liên kết thành công nhưng gửi notification thất bại, phải retry thông báo mà không tạo relation event trùng.

### Invariant cần giữ

1. **Mọi incident hoạt động có owner/IC rõ**, hoặc người tạm nhận trách nhiệm trước khi bàn giao.
2. **Một duplicate có canonical ID duy nhất**; liên kết duplicate không tạo vòng A→B→A.
3. **Mỗi merge giữ lại history** của cả hai bản ghi, kể cả ID, nhận xét, timestamp, alert và thông báo.
4. **Related/secondary không tự kế thừa severity, state hoặc quyền truy cập**.
5. **Resolved/Closed của source không tự chuyển trạng thái secondary**.
6. **Không suy nhân quả chỉ từ độ gần thời gian**; relation có confidence và evidence.
7. **Unlink/split là một quyết định có audit**, không xóa vết thông tin trước.
8. **Không bỏ qua điều kiện ứng phó khẩn cấp** trong lúc chờ thuật toán xác định quan hệ.

## 15. Runbook thao tác dưới áp lực

### Khi xuất hiện hai incident có vẻ giống nhau

1. **Xác minh tác động:** ai bị ảnh hưởng, cùng user journey và cửa sổ nào?
2. **Liên lạc với IC còn lại:** tránh hai nhóm đồng thời thao tác production trái chiều.
3. **So dữ liệu:** alert IDs, trace, deploy, vùng/tenant, các yêu cầu đã thất bại.
4. **Quyết định:** duplicate để merge; cùng incident nhưng nhiều workstream; related cần link; hoặc independent.
5. **Nếu merge:** chọn canonical, chuyển liên kết/bằng chứng, giữ redirect ID cũ, cập nhật paging và thông báo.
6. **Nếu giữ riêng:** ghi loại relation, owner của mỗi incident và lịch trao đổi để tránh xung đột.
7. **Theo dõi:** review khi có dữ liệu mới, đổi hoặc rút relation có audit.

### Khi phát hiện tác động thứ cấp

1. **Đừng chờ primary fix xong** nếu ảnh hưởng thứ cấp đang gây rủi ro.
2. **Triage severity riêng** dựa trên tác động, tính toàn vẹn dữ liệu và người dùng.
3. **Chọn workstream hay incident thứ cấp:** xét phạm vi, đường khôi phục, IC và tiêu chí đóng.
4. **Nếu declare riêng:** lập ID, gắn link suspected/confirmed, chỉ định owner/IC.
5. **Điều phối biện pháp:** tránh xử lý primary làm secondary tệ hơn (ví dụ rollback xóa queue, replay tạo giao dịch trùng).
6. **Xác minh phục hồi riêng:** kiểm tra user journey, dữ liệu, queue và độ ổn định.
7. **Truyền thông theo từng chức năng:** không báo “đã hết sự cố” nếu một phần tác động vẫn đang diễn ra.
8. **Bàn giao postmortem và action item:** nêu cơ chế lan truyền, guard thiếu và thử nghiệm phòng ngừa.

### Mẫu thông điệp điều phối nội bộ

> **10:23 — INC-103 (SEV2 tạm thời).** Các biên nhận cho đơn đã thanh toán tại vùng A đang phát hành chậm. Hiện nghi có quan hệ với retry tăng trong INC-101; chưa xác nhận đầy đủ nhân quả. INC-103 do đội fulfillment điều phối, tập trung replay an toàn và đối soát, phối hợp IC checkout trước các thay đổi có thể tác động queue. Cập nhật lúc 10:35.

### Mẫu thông điệp hợp nhất duplicate

> **10:13 — Hợp nhất bản ghi điều phối.** INC-102 được xác nhận mô tả cùng đợt thanh toán lỗi với INC-101. Mọi cập nhật kỹ thuật và thông báo tiếp theo sẽ tập trung tại **INC-101**. Việc hợp nhất hồ sơ **không phải xác nhận sự cố đã phục hồi**; các công việc và bằng chứng từ INC-102 vẫn được giữ.

### Mẫu thông báo khách hàng có secondary impact

> **10:50 — Cập nhật dịch vụ.** Chức năng thực hiện thanh toán mới tại vùng A đã được xác minh phục hồi lúc 10:45. Một số đơn đã thanh toán trước đó vẫn chậm phát hành biên nhận; đội kỹ thuật đang xử lý và đối soát để tránh cấp trùng. Chúng tôi sẽ cập nhật về biên nhận lúc 11:10.

## 16. Đo lường không đếm trùng

Việc gộp và liên kết thay đổi cách báo cáo incident. Cần minh bạch quy tắc:

| Chỉ số | Cách hiểu hợp lý | Cần tránh |
|---|---|---|
| **Số incident duy nhất** | Đếm canonical incidents, loại bản ghi duplicate đã xác nhận. | Đếm INC-101 và INC-102 như hai lần gián đoạn khác nhau. |
| **Số incident thứ cấp** | Đếm incident độc lập được xác minh là hậu quả, có quy tắc quan hệ. | Coi mọi alert downstream là một secondary incident. |
| **Số incident liên quan** | Đếm các cặp/hồ sơ có loại quan hệ; tách suspected và confirmed. | Coi related luôn là cùng root cause. |
| **Thời gian ảnh hưởng** | Tính theo các khoảng tác động và phạm vi từng incident; union khi muốn thời gian ít nhất một chức năng bị ảnh hưởng. | Cộng đơn giản các khoảng chồng lấn rồi gọi downtime toàn hệ thống. |
| **Số người dùng bị ảnh hưởng** | Dùng dữ liệu người dùng/luồng/phiên có thể khử trùng, theo tiêu chí rõ. | Cộng user count từ hai incident có chung người dùng. |
| **MTTD/MTTR** | Nêu rõ mốc và mẫu incident; phân biệt thời lượng từng incident và chỉ số trung bình. | Tính duplicate là hai mẫu, khiến trung bình bị méo. |
| **Tỷ lệ gộp sai / tách sai** | Điều tra hậu kiểm cho biết quyết định quan hệ sai hay thiếu. | Đặt mục tiêu “ít incident nhất” khiến các đội ngại tạo secondary cần thiết. |

**KPI tốt khuyến khích phát hiện tác động thật và điều phối chính xác**, không khuyến khích giấu lỗi để có ít ticket.

Nếu hai incident cùng tác động một nhóm người dùng, việc tính **user-minutes affected** phải dựa trên dữ liệu user/timestamp đủ chính xác, không chỉ nhân đôi số người dùng được ghi trong từng ticket. Khi dữ liệu không đủ, báo cáo riêng từng phạm vi và nêu giới hạn.

## 17. Postmortem không đổ lỗi và diễn tập tình huống chuỗi

### Những câu hỏi cần trả lời

- Vì sao hai đội tạo duplicate? Discovery về incident đang mở có khó dùng, alert routing có tách rời không, kênh điều phối có dễ tìm không?
- Điều gì khiến secondary xuất hiện? Retry, circuit breaker, queue backpressure, schema compatibility hoặc giới hạn phụ thuộc được thiết kế ra sao?
- Khi quyết định link, nhân viên có **bằng chứng gì và mức chắc chắn nào**? Có thể xác minh sớm hơn bằng công cụ nào?
- Hành động giảm thiểu primary có tạo hoặc làm tăng tác động secondary không? Guard an toàn nào còn thiếu?
- Quyết định merge có làm mất alert đầu tiên, customer report, timestamp hoặc workstream quan trọng không?
- Tại sao một luồng đã phục hồi nhưng luồng khác vẫn chậm? Checklist phục hồi đã phản ánh đủ kết quả nghiệp vụ chưa?
- Thông báo có phân biệt “checkout hoạt động” với “biên nhận tồn đọng” hay đã thông báo phục hồi quá rộng?
- Có incident độc lập nào bị che bởi alert suppression trong lúc hệ thống đang xử lý đợt lớn không?

Đầu ra postmortem nên có **owner, deadline và tiêu chí xác nhận**. Ví dụ:

| Phát hiện | Hành động cải tiến | Bài kiểm chứng |
|---|---|---|
| Đội payment không biết INC-101 đã được tạo. | Hiển thị incident đang mở theo service/user journey trong công cụ paging. | Diễn tập hai đội được page đồng thời; xác nhận cùng nhận ra canonical ID. |
| Queue retry tăng nhưng không có alert theo giao dịch đã thu tiền. | Bổ sung SLI nghiệp vụ, alert queue age và dead-letter theo loại giao dịch. | Giả lập retry storm; bảo đảm phát hiện tác động thứ cấp. |
| Rollback làm phát sinh lỗi schema. | Bổ sung kiểm tra compatibility và rollback guard vào runbook. | Diễn tập rollback qua hai phiên bản schema, xác minh không ghi sai dữ liệu. |
| Link causal được tạo chỉ do cùng thời gian. | Yêu cầu relation confidence, evidence và bước review. | Cho hai lỗi độc lập cùng lúc; hệ thống không tự gắn caused_by. |
| Secondary tự đóng khi primary resolved. | Tách state machine và recovery gate cho từng incident. | Diễn tập parent restored nhưng child còn backlog, child không được auto-close. |
| Thông báo nói toàn bộ nền tảng đã phục hồi. | Tạo mẫu thông báo theo từng chức năng bị ảnh hưởng. | Diễn tập soạn status page cho checkout khỏe nhưng biên nhận còn chậm. |

### Kịch bản game day đề xuất

Diễn tập trong môi trường được kiểm soát, không làm gián đoạn người dùng thật:

1. Phát alert 5xx checkout, timeout payment và queue lag gần nhau; có hai on-call cùng tạo ticket.
2. Yêu cầu các nhóm tìm canonical incident và merge duplicate có lịch sử.
3. Cài thêm một triệu chứng search độc lập vào cùng cửa sổ; kiểm tra nhóm **không over-merge**.
4. Tạo tác động cấp biên nhận kéo dài sau khi checkout khỏe; nhóm quyết định workstream hay secondary bằng tiêu chí được nêu.
5. Cho primary đạt Resolved nhưng secondary chưa; kiểm tra trạng thái, quyền điều phối và thông báo.
6. Đổi bằng chứng khiến relation causal chỉ còn suspected hoặc bị bác bỏ; kiểm tra cơ chế unlink/correct.
7. Đo thời gian điều phối, số page trùng, tác động bị bỏ sót và chất lượng handoff.

Trong diễn tập, một người quan sát nên ghi lại **thời điểm quyết định, bằng chứng tại thời điểm ấy và hậu quả của quyết định**, thay vì đánh giá cá nhân dựa trên việc họ có đoán trúng nguyên nhân ngay từ đầu không.

## 18. Những sai lầm dễ mắc

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Coi hai alert khác rule là hai incident. | Alert storm thành nhiều ticket, chậm điều phối. | Triage theo đợt ảnh hưởng và user journey. |
| Merge hai incident chỉ vì cùng service hoặc thời gian. | Che giấu sự cố độc lập, sai severity và tiêu chí phục hồi. | Cần bằng chứng phạm vi và mục tiêu điều phối chung. |
| Dùng “related” như đồng nghĩa “caused_by”. | Đưa ra kết luận nhân quả chưa có bằng chứng. | Relation có loại, hướng, confidence và evidence. |
| Tạo secondary incident cho mọi queue/CPU alert. | Tăng overhead mà không có mục tiêu phục hồi mới. | Đánh giá tác động độc lập và năng lực điều phối. |
| Đóng duplicate bằng Resolved như thể đã phục hồi. | KPI sai và nhầm thông báo. | Đánh dấu DUPLICATE/MERGED với canonical ID và lý do. |
| Xóa hẳn ticket duplicate. | Mất alert, timeline và nguồn quyết định. | Giữ alias, redirect và audit. |
| Parent Resolved thì mọi child tự Resolved. | Tác động secondary còn nhưng bị che. | Mỗi incident xác nhận phục hồi bằng guard riêng. |
| Một IC tự điều phối tất cả dù thiếu chuyên môn/người trực. | Tắc nghẽn quyết định và xử lý không an toàn. | Cân nhắc secondary IC/technical owner và coordination lead. |
| Gộp cả alert search độc lập vì “đang có incident lớn”. | Sự cố thứ hai không được xử lý. | Giữ đường triage/escalation cho tín hiệu mới. |
| Không cập nhật link khi bằng chứng đổi. | Postmortem hiểu sai chuỗi nguyên nhân. | Retraction/correction event có nguồn và lý do. |

## 19. Checklist quyết định cho Incident Commander

- [ ] Mỗi hồ sơ có **tác động, phạm vi, mốc thời gian, severity và owner** rõ?
- [ ] Những record nghi trùng có thật sự thuộc **cùng đợt ảnh hưởng và mục tiêu phục hồi**?
- [ ] Nếu merge, đã chọn canonical ID và bảo toàn **alert, timeline, task, notification, alias**?
- [ ] Bản ghi trùng được đánh dấu theo **lý do duplicate**, không giả lập đã recovery?
- [ ] Nếu related, đã nêu **loại quan hệ, chiều liên kết, bằng chứng và mức chắc chắn**?
- [ ] Có hậu quả downstream nhưng **chưa đủ tác động độc lập** thì dùng workstream thay vì incident mới?
- [ ] Nếu secondary thực sự cần incident riêng, đã phân cấp severity, IC, biện pháp giảm thiểu và checklist recovery độc lập?
- [ ] Đã kiểm tra rủi ro biện pháp primary làm secondary xấu hơn, nhất là dữ liệu và replay/rollback?
- [ ] Parent/source resolved có còn secondary đang ảnh hưởng không? Có thông báo đúng phạm vi không?
- [ ] Có incident độc lập bị alert suppression hoặc correlation quá rộng che khuất không?
- [ ] Mọi quyết định merge/link/unlink/split đều có actor, timestamp, reason và audit?
- [ ] Chỉ số tần suất và thời lượng đã loại duplicate và xử lý **khoảng tác động chồng lấn**?
- [ ] Follow-up về runbook, SLI và diễn tập có **owner, thời hạn và cách kiểm chứng**?

## 20. Bài tập tự luyện có đáp án

### Bài 1 — Hai ticket, một đợt lỗi

Đội API tạo INC-201 vì checkout thất bại từ 08:10; đội payment tạo INC-202 vì timeout ở cùng đường thanh toán, vùng và nhóm giao dịch. Hai đội cùng rollback một feature flag và không có tác động riêng. Chọn quan hệ và thao tác gì?

**Đáp án:** Đây là **ứng viên duplicate incident** mạnh. IC hai đội đối chiếu evidence và scope; nếu xác nhận cùng đợt, chọn canonical, chuyển alert/timeline/task vào hồ sơ chính, đánh INC còn lại **DUPLICATE/MERGED** với redirect. Đánh severity và xác minh phục hồi cho toàn bộ phạm vi trong incident canonical. Không xóa record trùng.

### Bài 2 — Hai incident cùng nhà cung cấp

Dịch vụ checkout tại vùng A và ứng dụng đặt vé tại vùng B cùng phụ thuộc một cloud vendor. Cả hai suy giảm do dịch vụ vendor, nhưng đội trực, khách hàng và biện pháp fallback khác nhau. Nên merge không?

**Đáp án:** Thường **không merge**; giữ hai incident có scope, severity, IC và recovery riêng, gắn relation **shares_dependency_with** hoặc link tới incident vendor chung. Nếu đã xác minh vendor là nguyên nhân của cả hai, có thể cập nhật quan hệ nhân quả tới dependency chung, nhưng điều đó không tự làm hai incident thành duplicate.

### Bài 3 — Queue tăng sau checkout timeout

Checkout lỗi 20 phút khiến queue cấp biên nhận tăng. Checkout rollback xong, queue tự tiêu hết trong 2 phút, không có đơn thiếu biên nhận và cùng IC theo dõi toàn bộ. Có cần secondary incident?

**Đáp án:** Chưa chắc, và trong mô tả này thường **không cần**. Queue là một **workstream/hậu quả** của incident checkout, đã được xử lý trong cùng mục tiêu phục hồi. Ghi alert và kết quả kiểm tra vào timeline, không tạo ID mới chỉ vì có một metric khác.

### Bài 4 — Hậu quả độc lập kéo dài

Checkout đã phục hồi lúc 12:00 nhưng những đơn đã thanh toán trước đó vẫn không được phát hành biên nhận và yêu cầu replay có kiểm soát đến 15:00. Nhóm fulfillment cần người phụ trách riêng. Nên làm gì?

**Đáp án:** Đây là ứng viên **secondary incident** nếu ảnh hưởng nghiệp vụ đủ ngưỡng và cần điều phối riêng. Tạo/giữ incident fulfillment, link tới checkout với relation suspected/confirmed dựa trên bằng chứng; severity và recovered_at độc lập. Không tự đóng fulfillment khi checkout đã khỏe. Truyền thông khách hàng phải nêu phần biên nhận còn tồn đọng.

### Bài 5 — Hành động ứng phó tạo lỗi mới

Trong khi giảm thiểu lỗi timeout, đội rollback phiên bản checkout. Bản cũ không tương thích trường dữ liệu mới, khiến một số giao dịch bị ghi sai. Có nên gọi lỗi dữ liệu là duplicate của lỗi timeout?

**Đáp án:** **Không.** Đây có thể là **secondary incident do mitigation**, có tác động dữ liệu và biện pháp phục hồi riêng. Phải đánh severity theo rủi ro, cô lập lỗi, điều phối rollback/schema/reconciliation và link quan hệ với hành động ứng phó. Postmortem nên cải tiến compatibility guard, test và quy trình phê duyệt thay vì quy lỗi cho cá nhân.

### Bài 6 — Quan hệ nghi ngờ bị bác bỏ

Hai incident được gắn **suspected_common_cause** vì cùng thời điểm. Sau đó trace chứng minh một lỗi do chứng chỉ TLS hết hạn và lỗi kia do cron job sai cấu hình. Có nên xóa tất cả dấu vết liên kết?

**Đáp án:** Không. Ghi **relation corrected/retracted** có thời điểm, actor, bằng chứng và kết luận độc lập. Điều này giúp postmortem tái dựng quá trình ra quyết định và kiểm tra chất lượng quy tắc correlation.

### Bài 7 — Không đếm trùng thời gian ảnh hưởng

Incident A ảnh hưởng từ 10:00 đến 10:30 (**30 phút**); secondary B ảnh hưởng từ 10:20 đến 11:00 (**40 phút**). Record C là duplicate của A. Tổng thời gian có ít nhất một tác động là bao nhiêu?

**Đáp án:** Hợp hai khoảng A và B là **10:00–11:00 = 60 phút**. Cùng một trục thời gian, cộng 30 + 40 = 70 phút sẽ đếm trùng 10 phút chồng lấn; record C duplicate **không được cộng**. Nếu báo cáo thời lượng theo dịch vụ riêng, A = 30 và B = 40 phút vẫn có ý nghĩa, nhưng phải gắn nhãn chỉ số rõ ràng.

**Điểm cần nhớ:** Một incident có thể có nhiều alert và workstream; nhiều bản ghi incident có thể là **duplicate**; hai incident có thể **related** mà không cần merge; và một incident có thể tạo **secondary incident** với tác động và tiến độ phục hồi riêng. Quản lý tốt là **giữ rõ phạm vi ảnh hưởng, quan hệ có bằng chứng, một chủ trách nhiệm cho mỗi quyết định và lịch sử không bị mất**. Khi từng phần dịch vụ phục hồi, vẫn phải nói đúng phần còn ảnh hưởng, xác nhận kết quả nghiệp vụ và biến bài học thành cải tiến runbook, monitoring và diễn tập.
