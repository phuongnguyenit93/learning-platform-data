# Vai trò phụ trách truyền thông và cập nhật các bên liên quan

Khi một dịch vụ gặp sự cố, nhóm kỹ thuật phải điều tra và khôi phục hệ thống, nhưng khách hàng, hỗ trợ vận hành, quản lý, các đội phụ thuộc và đôi khi cả đối tác bên ngoài cũng cần biết chuyện gì đang xảy ra. Nếu ai cũng tự hỏi kỹ sư về tiến độ, người đang sửa lỗi sẽ mất tập trung; nếu không có ai cập nhật, người dùng dễ hiểu sai mức ảnh hưởng và tổ chức có thể ra quyết định dựa trên thông tin cũ. **Communications Lead (Comms Lead, người phụ trách truyền thông sự cố)** giải quyết bài toán đó: biến thông tin ứng cứu đã được xác minh thành các bản cập nhật **đúng người, đúng thời điểm, đúng mức chắc chắn**.

Bài thuộc chương **Tổ chức chỉ huy** của module **DEVOPS_INCIDENT_MANAGEMENT**. Trong chuỗi năng lực quản lý sự cố DevOps/SRE — từ phát hiện, phân cấp tác động, Incident Command, điều tra, giảm thiểu, xác nhận khôi phục đến postmortem không đổ lỗi, cải tiến runbook và diễn tập — Comms Lead là cầu nối giữa **nhịp chỉ huy** và **nhu cầu thông tin** của những bên bị ảnh hưởng. Vai trò này không mặc nhiên có quyền tự xác nhận nguyên nhân gốc, quyết định biện pháp kỹ thuật hay công bố thông tin nhạy cảm ngoài quy trình phê duyệt.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Xác định nhiệm vụ, ranh giới thẩm quyền và cách phối hợp của Comms Lead với Incident Commander (IC), Technical Lead (TL), người ghi timeline và các bộ phận liên quan.
2. Lập bản đồ stakeholder, chọn kênh, tần suất, chủ sở hữu thông tin và quy trình phê duyệt theo cấp độ ảnh hưởng.
3. Viết thông báo ban đầu, cập nhật giữa sự cố, thông báo theo dõi sau giảm thiểu và thông báo khôi phục bằng ngôn ngữ chính xác, dễ hiểu, không suy đoán.
4. Phân biệt dữ kiện đã xác minh, đánh giá tạm thời, điều chưa biết và cam kết; xử lý yêu cầu ETA, tình huống thông tin thay đổi hoặc cập nhật bị trễ.
5. Ghi vết truyền thông, bàn giao ca và đưa các vấn đề truyền thông vào postmortem cùng runbook, diễn tập.

## 1. Vì sao truyền thông là một phần của ứng cứu?

Sự cố kỹ thuật có hai dòng công việc song hành:

- **Khôi phục dịch vụ:** đánh giá tác động, phân công người, điều tra, triển khai biện pháp giảm thiểu và kiểm chứng.
- **Giảm bất định cho các bên liên quan:** nói rõ họ có bị ảnh hưởng hay không, hiện trạng đã biết, điều đội đang làm, người dùng cần làm gì nếu có, và khi nào nhận cập nhật tiếp theo.

Một thông báo tốt không nhất thiết giải thích mọi chi tiết kỹ thuật. Ví dụ, người dùng thanh toán cần biết giao dịch có hoàn tất hay không và có nên thử lại; bộ phận hỗ trợ cần câu trả lời nhất quán cho ticket; nhóm kỹ thuật phụ thuộc cần biết API nào bị gián đoạn; quản lý ứng cứu cần biết mức ảnh hưởng, rủi ro và quyết định đang chờ phê duyệt.

Comms Lead giúp giảm **nhiễu thông tin**, **thông báo mâu thuẫn** và **khoảng trống cập nhật**. Đồng thời, các thông báo có mốc thời gian rõ ràng tạo đầu vào quan trọng cho timeline và hậu kiểm sự cố.

> **Nguyên tắc cốt lõi:** Cập nhật đúng hẹn ngay cả khi chưa có tiến triển đáng kể; nói rõ điều đã biết và điều chưa biết; không biến dự đoán thành cam kết hoặc giả thuyết thành nguyên nhân đã xác nhận.

## 2. Vai trò và ranh giới thẩm quyền

### 2.1. Communications Lead chịu trách nhiệm gì?

Trong phạm vi được giao và quy trình tổ chức, Comms Lead thường:

1. **Lập kế hoạch truyền thông:** xác định đối tượng, kênh, ngôn ngữ, nhịp cập nhật, người duyệt và ngưỡng phải chuyển cấp.
2. **Thu thập thông tin nguồn:** hỏi IC về trạng thái điều phối, TL về tác động và bằng chứng kỹ thuật, hỗ trợ khách hàng về trải nghiệm thực tế; phân biệt thông tin đã xác minh với suy đoán.
3. **Biên tập bản cập nhật phù hợp người nhận:** nêu tác động trước, tiến độ sau, các giới hạn thông tin và thời điểm cập nhật kế tiếp.
4. **Điều phối phê duyệt và công bố:** đưa nội dung cho người có thẩm quyền duyệt khi chính sách yêu cầu, chọn đúng kênh và ghi thời điểm gửi.
5. **Giữ tính nhất quán:** một sự cố có một tập trạng thái, mốc thời gian và thông điệp chính dùng chung; diễn giải chi tiết theo từng nhóm nhận.
6. **Theo dõi câu hỏi và phản hồi:** chuyển phản ánh mới về IC/TL, điều chỉnh FAQ, làm rõ thông tin gây hiểu nhầm.
7. **Bàn giao và lưu vết:** lưu bản thông báo, người phê duyệt, kênh, mốc cập nhật và các thay đổi hoặc đính chính.

Comms Lead nên có quyền chủ động **nhắc đến hạn cập nhật, yêu cầu dữ liệu cần thiết và báo IC khi thiếu nguồn xác minh**. Quyền này không bao gồm tự đưa ra ETA, phạm vi sự cố hay lời khẳng định root cause khi chưa có bằng chứng và phê duyệt phù hợp.

### 2.2. Phối hợp với các vai trò khác

| Vai trò | Cung cấp hoặc quyết định gì? | Quan hệ với Comms Lead |
| --- | --- | --- |
| **Incident Commander (IC)** | Mức độ ảnh hưởng hiện tại, trạng thái incident, ưu tiên, quyết định điều phối, escalations, nhịp ứng cứu. | Thống nhất mục tiêu truyền thông, người nhận quan trọng, những thay đổi bắt buộc thông báo và thời điểm cập nhật. |
| **Technical Lead (TL)** | Bằng chứng về lỗi, phạm vi kỹ thuật, biện pháp đã làm, hiệu quả, rủi ro, tiêu chí phục hồi. | Kiểm chứng các khẳng định kỹ thuật; giúp chuyển thuật ngữ kỹ thuật thành tác động người dùng. |
| **Change Executor / Operator** | Thay đổi đã thực thi, kết quả, tình trạng rollout, thời điểm và link chứng cứ. | Đầu vào để mô tả tiến độ, không phải nguồn duy nhất xác nhận dịch vụ đã phục hồi. |
| **Scribe / Timeline Owner** | Nhật ký sự cố: quan sát, quyết định, người phụ trách, timestamp và liên kết nguồn. | Đồng bộ thời điểm phát hiện, mốc thông báo và lịch sử đính chính. |
| **Support / Customer Success** | Phản ánh từ khách hàng, câu hỏi lặp lại, giao dịch lỗi, nhóm người dùng chịu ảnh hưởng. | Nhận FAQ/macro trả lời, phản hồi tín hiệu thực tế để điều chỉnh phạm vi ảnh hưởng. |
| **Security, Privacy, Legal** | Ràng buộc khi nghi ngờ xâm nhập, rò rỉ dữ liệu, nghĩa vụ thông báo và thông tin không được phát tán. | Phê duyệt thông điệp theo thẩm quyền; kích hoạt kênh xử lý chuyên biệt nếu cần. |
| **Business / Product owner / lãnh đạo được chỉ định** | Ưu tiên nghiệp vụ, khách hàng đặc biệt, quyết định rủi ro, điều khoản thông báo theo hợp đồng. | Giúp chọn đối tượng và mức chi tiết phù hợp, không làm sai lệch bằng chứng. |

Trong đội nhỏ, IC hoặc người làm hỗ trợ có thể tạm kiêm Comms Lead. Cần **công bố rõ người đang chịu trách nhiệm truyền thông** và tách vai sớm nếu số lượng cập nhật/khách hàng tăng. Khi xử lý sự cố lớn, người đang trực tiếp sửa production không nên đồng thời bị giao trả lời liên tục mọi stakeholder.

### 2.3. Phân biệt quyền soạn, duyệt và phát

**Soạn** là tổng hợp thông tin và đề xuất câu chữ; **duyệt** là chấp thuận theo quy trình; **phát** là đăng đúng nội dung lên đúng kênh. Một người có thể làm nhiều bước nếu được ủy quyền, nhưng một sự cố khẩn cấp không tự loại bỏ các bước duyệt bắt buộc, nhất là thông báo liên quan bảo mật, dữ liệu cá nhân, pháp lý, bồi thường hoặc nghĩa vụ hợp đồng.

| Loại thông báo | Người chuẩn bị thường gặp | Kiểm chứng/phê duyệt thường cần |
| --- | --- | --- |
| Cập nhật trong kênh ứng cứu | Comms Lead hoặc Scribe | IC xác nhận trạng thái; TL xác nhận dữ kiện kỹ thuật quan trọng. |
| Thông báo cho bộ phận hỗ trợ | Comms Lead | IC và Support Lead thống nhất câu trả lời, rủi ro nghiệp vụ. |
| Status page về gián đoạn dịch vụ | Comms Lead hoặc người vận hành status page | Theo quy trình công bố sự cố và người phát ngôn được ủy quyền. |
| Email tới khách hàng/đối tác quan trọng | Customer Success/Comms Lead | Chủ quan hệ khách hàng, nghiệp vụ và cấp duyệt được quy định. |
| Nghi vấn lộ dữ liệu, tấn công hoặc nghĩa vụ báo cáo | Đầu mối Security/Privacy/Legal phối hợp Comms | Quy trình ứng cứu bảo mật, pháp lý và người có thẩm quyền chuyên trách. |
| Thông cáo báo chí, cam kết bồi thường | Corporate Communications/Legal/Leadership | Quy trình phát ngôn và chấp thuận chính thức. |

Bảng là mô hình tham khảo. Danh tính người duyệt thực tế phải lấy từ chính sách tổ chức và sự ủy quyền đã được ghi nhận.

## 3. Xây dựng bản đồ các bên liên quan

Không phải ai cũng cần cùng một nội dung, cùng thời điểm hoặc cùng quyền truy cập. Comms Lead cần trả lời **ai cần biết gì để hành động đúng**.

| Nhóm người nhận | Câu hỏi họ quan tâm | Nội dung thích hợp | Kênh ví dụ |
| --- | --- | --- | --- |
| **Nhóm xử lý trực tiếp** | Triệu chứng mới nhất? Ai làm gì? Quyết định nào cần ngay? | Số liệu có nguồn, giả thuyết gắn nhãn, owner, blocker, deadline/checkpoint. | Kênh incident, bridge, incident record. |
| **On-call và các đội phụ thuộc** | Phụ thuộc nào bị ảnh hưởng? Có cần đổi thao tác hay đóng băng triển khai? | Thành phần, vùng, mức độ suy giảm, yêu cầu phối hợp, cảnh báo thay đổi. | Kênh vận hành hoặc paging/escalation. |
| **Hỗ trợ khách hàng / kinh doanh** | Khách hàng đang gặp gì? Trả lời như thế nào? | Tác động bằng ngôn ngữ nghiệp vụ, FAQ, workaround đã kiểm chứng, giờ cập nhật. | Kênh CS, ticket mẫu, helpdesk notice. |
| **Người dùng cuối** | Dịch vụ nào không dùng được? Có cần hành động gì? Bao giờ có cập nhật? | Tình trạng dịch vụ, chức năng bị ảnh hưởng, hướng dẫn an toàn và lần cập nhật kế tiếp. | Status page, in-app notice, email khi phù hợp. |
| **Khách hàng doanh nghiệp / đối tác** | Tích hợp có bị ảnh hưởng? Có nghĩa vụ thông báo riêng? | API/luồng liên quan, tác động đã xác nhận, hướng dẫn tạm thời, đầu mối hỗ trợ. | Email/ticket hợp đồng, cổng đối tác. |
| **Lãnh đạo / chủ sản phẩm** | Ảnh hưởng và rủi ro nghiệp vụ đến đâu? Có cần quyết định gì? | Phạm vi ước lượng có chú thích, diễn biến, rủi ro, hành động đang làm, yêu cầu escalations. | Kênh điều hành, báo cáo ngắn định kỳ. |
| **Security, Privacy, Legal** | Có dấu hiệu sự cố dữ liệu hay nghĩa vụ pháp lý không? | Bằng chứng hạn chế, trạng thái điều tra, dữ liệu đã kiểm chứng, những quyết định cần duyệt. | Kênh hạn chế truy cập theo chính sách. |

Phân nhóm phải xét cả **quyền truy cập thông tin**. Mẫu nội bộ có thể chứa mã ticket, tên thành phần và liên kết dashboard riêng. Bản công khai chỉ nên chứa dữ liệu được phép chia sẻ, không lộ thông tin nhận dạng cá nhân, khóa truy cập, sơ đồ tấn công hoặc chi tiết làm tăng rủi ro an ninh.

### Quy tắc xác định thông điệp theo đối tượng

1. **Nêu tác động theo nhu cầu của người đọc.** “Không thể hoàn tất checkout” hữu ích hơn “HTTP 502 tại ingress” đối với khách hàng.
2. **Chỉ nêu mức chi tiết giúp họ quyết định.** Hỗ trợ cần biết có nên khuyên người dùng thử lại hay không; lãnh đạo cần biết quyết định rủi ro đang bị chặn.
3. **Không tạo nhiều sự thật khác nhau.** Thông tin cốt lõi về tình trạng và timestamp phải đồng bộ; khác biệt chủ yếu là mức diễn giải, quyền truy cập và hướng dẫn hành động.
4. **Lưu ý hợp đồng và khu vực.** Khách hàng khác nhau có thể có kênh, ngôn ngữ, ngưỡng hoặc thời hạn thông báo được thỏa thuận; dùng quy trình của tổ chức để xác định.

## 4. Kế hoạch truyền thông ngay khi tuyên bố sự cố

Khi IC kích hoạt Incident Command, Comms Lead nên lập một kế hoạch ngắn gọn trước khi phát nhiều bản cập nhật. Kế hoạch gồm:

- **Định danh:** incident ID, cấp độ tác động tạm thời, trạng thái và giờ bắt đầu biết được (ghi múi giờ).
- **Nguồn sự thật:** kênh incident/timeline, dashboard liên quan, ai xác nhận phạm vi kỹ thuật và ai xác nhận tác động người dùng.
- **Người nhận:** nhóm nội bộ, Support, khách hàng, đối tác, người cần escalations, kênh giới hạn truy cập nếu có.
- **Người chịu trách nhiệm:** ai soạn, ai duyệt, ai phát, người dự phòng, ai có thể thay ca.
- **Nhịp cập nhật:** thông báo ban đầu, các kỳ cập nhật, cập nhật ngay khi có thay đổi quan trọng, thời điểm dự kiến lần tiếp theo.
- **Tiêu chí đổi thông điệp:** phạm vi mở rộng, thay đổi SEV, có workaround, biện pháp giảm thiểu bắt đầu/hoàn tất, chuyển monitoring/resolved, có yếu tố bảo mật.
- **Cách xử lý thiếu dữ kiện:** ghi “đang xác minh”, gắn hạn hỏi lại, không tự lấp khoảng trống bằng ước đoán.

### Sơ đồ luồng thông tin

~~~mermaid
flowchart TD
    A["Giám sát, kỹ thuật, hỗ trợ: tín hiệu sự cố"] --> B["IC xác nhận trạng thái và mức ưu tiên"]
    A --> C["TL xác minh dữ kiện kỹ thuật"]
    B --> D["Comms Lead tổng hợp sự thật đã biết"]
    C --> D
    E["Support/Product/Security: tác động và ràng buộc"] --> D
    D --> F{"Có thông tin nhạy cảm hoặc cần phê duyệt?"}
    F -- "Có" --> G["Chuyển cấp tới người duyệt có thẩm quyền"]
    G --> H["Biên tập phiên bản theo nhóm người nhận"]
    F -- "Không" --> H
    H --> I["Phát đúng kênh, lưu bản gốc và timestamp"]
    I --> J["Thu câu hỏi, phản hồi, dữ kiện mới"]
    J --> B
    J --> C
~~~

Lưu ý: sơ đồ minh họa dòng thông tin và kiểm soát, không khẳng định mọi bản cập nhật đều cần cùng một cấp duyệt. Quy trình thực tế phải đáp ứng SLA truyền thông, thỏa thuận khách hàng và chính sách phát ngôn.

## 5. Nhịp cập nhật và các thời điểm bắt buộc truyền thông

**Nhịp điều tra của đội kỹ thuật** và **nhịp cập nhật stakeholder** có thể khác nhau. Ví dụ, nhóm điều tra có checkpoint mỗi 5–10 phút, còn các nhóm nhận thông báo sau mỗi 15–30 phút. Đây chỉ là ví dụ; tần suất thực phải theo cấp SEV, chính sách, thỏa thuận với khách hàng và năng lực cập nhật chính xác.

| Giai đoạn sự cố | Khi nào nên cập nhật? | Nội dung trọng tâm |
| --- | --- | --- |
| **Đã phát hiện / đang đánh giá** | Sớm sau khi xác minh tác động và xác định cần thông báo. | Có sự gián đoạn gì, ai có thể bị ảnh hưởng, đang điều tra, lần cập nhật tới. |
| **Đang điều tra** | Theo lịch hẹn, kể cả khi chưa có kết quả mới. | Phạm vi đã xác minh, đang kiểm tra những gì, thay đổi đáng kể, điều chưa xác định. |
| **Đang giảm thiểu** | Khi bắt đầu hành động lớn và khi có kết quả có ý nghĩa. | Biện pháp đã triển khai (mức đủ cho người đọc), tác động thay đổi, rủi ro còn lại. |
| **Đang theo dõi sau giảm thiểu** | Khi dịch vụ cải thiện nhưng chưa đủ chứng cứ kết thúc. | Chỉ số và luồng nghiệp vụ đang được kiểm chứng, phần còn ảnh hưởng, thời gian cập nhật tiếp. |
| **Đã xác nhận khôi phục** | Sau khi IC nhận xác nhận phù hợp từ TL và các đầu mối liên quan. | Trạng thái phục hồi, khoảng thời gian ảnh hưởng đã biết, người dùng cần lưu ý, kênh hỗ trợ. |
| **Sau sự cố** | Theo thời hạn/cam kết công bố báo cáo được tổ chức duyệt. | Tóm tắt đã kiểm chứng, hậu kiểm và các việc cải tiến ở mức được phép chia sẻ. |

Không nhất thiết chờ đến lịch nếu xảy ra một trong những thay đổi quan trọng: **phạm vi ảnh hưởng mở rộng**, xuất hiện yếu tố an toàn/bảo mật, **workaround** được xác minh, thay đổi quan trọng về dịch vụ, điều chỉnh SEV, người dùng cần hành động hoặc thông tin cũ đã sai. Đây là các **trigger cập nhật sớm**.

**Nếu lỡ hẹn cập nhật:** công bố ngay khi có thể, nêu hiện trạng xác minh được, đưa ra giờ cập nhật mới và ghi nhận nguyên nhân trễ nội bộ để cải tiến. Không lùi timestamp hoặc đăng một bản không có dữ liệu để giả vờ đã cập nhật đúng giờ.

### Lập lịch dễ quản lý

~~~text
Incident: INC-042
SEV: 2 (tạm thời; theo ngưỡng nội bộ)
Kênh nguồn: #inc-042 / incident record
IC: ...
TL xác minh kỹ thuật: ...
Comms Lead: ...
Người duyệt thông báo đối ngoại: ...
Nhóm nhận: Support, status page, các khách hàng doanh nghiệp liên quan
Lần phát đầu: 09:10 ICT
Lịch tiếp: 09:25, 09:40 ICT; thay đổi lớn thì cập nhật sớm
Người dự phòng: ...
~~~

**Ghi rõ múi giờ** như ICT (UTC+7) hoặc ISO 8601 có offset khi tổ chức hoạt động ở nhiều khu vực. Tránh dùng “hôm nay”, “sắp tới” hoặc “trong 15 phút nữa” nếu người nhận không có mốc thời gian đủ rõ.

## 6. Cấu trúc của một bản cập nhật đáng tin cậy

Mẫu tốt cần ngắn để đọc nhanh nhưng đủ dữ kiện cho người nhận:

1. **Định danh và thời điểm:** mã sự cố hoặc tên dịch vụ, trạng thái, timestamp có múi giờ.
2. **Tác động hiện tại:** nhóm chức năng và người dùng đã xác minh bị ảnh hưởng; nêu giới hạn phạm vi nếu có.
3. **Diễn biến từ bản trước:** kết quả đã quan sát được, thao tác giảm thiểu có thể công bố, hoặc “chưa có thay đổi đáng kể”.
4. **Điều chưa biết:** phạm vi đang xác minh, ETA chưa có cơ sở, nguyên nhân chưa xác nhận.
5. **Hành động cho người nhận:** có workaround được kiểm chứng hay không; nếu chưa có, không tự gợi ý thử lại một thao tác có thể gây giao dịch trùng.
6. **Cập nhật tiếp theo:** giờ và kênh, hoặc một trigger sớm hơn nếu có thay đổi quan trọng.

### Ba tầng chắc chắn khi viết

| Mức thông tin | Ví dụ đúng | Tránh viết |
| --- | --- | --- |
| **Quan sát đã xác minh** | “Từ 09:02 ICT, một phần yêu cầu thanh toán không hoàn tất; chúng tôi đã ghi nhận lỗi ở checkout.” | “Toàn bộ thanh toán đã ngừng” nếu chỉ một phần bị ảnh hưởng. |
| **Đánh giá/giả thuyết còn kiểm chứng** | “Đội kỹ thuật đang kiểm tra một thay đổi gần đây và các dịch vụ phụ thuộc.” | “Sự cố do bản triển khai sáng nay” khi chưa có kết luận. |
| **Chưa rõ** | “Chúng tôi chưa có thời gian khôi phục đáng tin cậy; bản cập nhật tiếp theo lúc 09:30 ICT.” | “Chắc chắn sẽ xong trong 10 phút” nếu không có căn cứ. |

Câu chữ nên **trung thực, cụ thể, bình tĩnh và không đổ lỗi**. Tránh khoe hoạt động nội bộ không hữu ích (“đội chúng tôi đang nỗ lực hết sức”) thay cho điều người dùng cần biết; thay bằng “chúng tôi đang áp dụng biện pháp để khôi phục chức năng X và kiểm chứng kết quả”.

## 7. Bộ mẫu thông báo theo vòng đời sự cố

Các ví dụ sau giả định dịch vụ checkout lỗi trong một số phiên giao dịch. Cấp độ SEV, thời điểm và nội dung chỉ minh họa; thay bằng dữ kiện được xác minh của sự cố thực.

### 7.1. Thông báo nội bộ ban đầu

~~~text
[INC-042] SEV-2 (tạm thời) | 09:10 ICT | ĐANG ĐIỀU TRA
Tác động đã biết: từ khoảng 09:02 ICT, một phần yêu cầu checkout không hoàn tất.
Phạm vi: bước đầu thấy ở dịch vụ checkout; các luồng khác đang được kiểm tra.
Điều chưa rõ: tỷ lệ giao dịch bị ảnh hưởng chính xác, nguyên nhân và ETA.
IC: [vai trò/người nhận trách nhiệm] | TL: [...] | Comms: [...]
Nguồn timeline/dashboard: [link nội bộ có quyền phù hợp].
Yêu cầu: Support tổng hợp phản ánh có timestamp; đội phụ thuộc báo dấu hiệu mới
vào kênh incident, hạn chế thay đổi liên quan theo chỉ thị IC.
Cập nhật nội bộ tiếp: 09:20 ICT.
~~~

Mẫu nội bộ có thể chi tiết về trách nhiệm, mã ticket và tín hiệu kỹ thuật hơn bản đối ngoại nhưng vẫn phải bảo vệ dữ liệu nhạy cảm.

### 7.2. Thông báo công khai ban đầu

~~~text
09:12 ICT — Đang điều tra
Chúng tôi đang ghi nhận tình trạng một số khách hàng không thể hoàn tất
thanh toán. Đội kỹ thuật đang xác định phạm vi ảnh hưởng và triển khai
các bước khôi phục dịch vụ. Hiện chưa có thời gian khôi phục dự kiến
đáng tin cậy. Chúng tôi sẽ cập nhật tại trang trạng thái này
trước hoặc vào 09:30 ICT.
~~~

Không công bố giả thuyết hay dữ liệu nội bộ khi người nhận chưa cần và chưa có phê duyệt. Nếu dịch vụ xử lý tiền, không tự hướng dẫn “nhấn thanh toán nhiều lần”; cần có chỉ dẫn đã được TL và nghiệp vụ xác minh để tránh giao dịch trùng.

### 7.3. Cập nhật đúng hẹn khi chưa có tiến triển

~~~text
09:30 ICT — Đang điều tra
Tình trạng một số giao dịch thanh toán chưa hoàn tất vẫn đang tiếp diễn.
Chúng tôi chưa có thay đổi đáng kể nào trong phạm vi ảnh hưởng đã xác minh.
Đội kỹ thuật tiếp tục kiểm tra và đánh giá biện pháp giảm thiểu.
Chúng tôi chưa thể xác nhận nguyên nhân hoặc thời gian khôi phục.
Cập nhật tiếp theo: 09:45 ICT.
~~~

Thông báo “chưa có diễn biến mới” là hợp lệ nếu phản ánh đúng hiện trạng, có giờ cập nhật kế tiếp và không che giấu tác động mới đã xác minh.

### 7.4. Cập nhật khi đang triển khai biện pháp giảm thiểu

~~~text
09:46 ICT — Đang khôi phục
Chúng tôi đã áp dụng một biện pháp khôi phục đối với dịch vụ checkout.
Tỷ lệ giao dịch bị lỗi đang giảm theo số liệu theo dõi ban đầu.
Chúng tôi tiếp tục kiểm tra khả năng hoàn tất thanh toán và các ảnh hưởng
còn tồn dư. Dịch vụ chưa được xác nhận phục hồi hoàn toàn.
Cập nhật tiếp theo: 10:00 ICT hoặc sớm hơn nếu trạng thái thay đổi.
~~~

Tránh viết “đã xử lý xong” chỉ vì thao tác rollback thành công; cần chờ kết quả trải nghiệm người dùng và kiểm tra hậu quả như đơn hàng treo, xử lý trùng hoặc hàng đợi.

### 7.5. Thông báo đang theo dõi

~~~text
10:03 ICT — Đang theo dõi
Khả năng hoàn tất thanh toán đã cải thiện sau biện pháp khôi phục.
Các kiểm tra giao dịch mới đang cho kết quả bình thường; chúng tôi tiếp tục
theo dõi độ ổn định và rà soát những giao dịch đã bị ảnh hưởng trước đó.
Nếu giao dịch của bạn chưa có trạng thái rõ ràng, vui lòng kiểm tra lịch sử
giao dịch hoặc liên hệ kênh hỗ trợ; chưa cần thực hiện lại cho đến khi có
hướng dẫn xác nhận từ bộ phận hỗ trợ.
Cập nhật tiếp theo: 10:20 ICT.
~~~

Lưu ý: hướng dẫn cho khách hàng trong ví dụ chỉ phù hợp nếu đội nghiệp vụ đã xác nhận có kênh đối soát và chỉ dẫn như vậy là an toàn. Với dịch vụ khác, thay bằng hành động được kiểm chứng tương ứng.

### 7.6. Thông báo xác nhận khôi phục

~~~text
10:25 ICT — Đã khôi phục
Chúng tôi đã xác nhận chức năng checkout hoạt động trở lại sau khi theo dõi
các chỉ số dịch vụ và kiểm tra giao dịch mới. Gián đoạn được ghi nhận từ
khoảng 09:02 đến 10:15 ICT đối với một phần khách hàng.
Chúng tôi tiếp tục xử lý các trường hợp giao dịch bị ảnh hưởng còn tồn đọng
qua kênh hỗ trợ. Xin lỗi vì sự gián đoạn.
~~~

Khoảng thời gian trong mẫu phải do IC/TL và dữ kiện nghiệp vụ xác nhận. Không khẳng định mọi trường hợp đã xử lý nếu còn công việc đối soát hoặc sự cố phụ.

### 7.7. Mẫu trả lời ngắn cho bộ phận hỗ trợ

~~~text
Tình trạng: [đang điều tra / đang giảm thiểu / theo dõi / đã khôi phục]
Khách hàng nào ảnh hưởng: [phạm vi đã xác minh; chưa rõ thì nêu rõ]
Biểu hiện: [...]
Chỉ dẫn an toàn cho khách hàng: [workaround/hành động đã được phê duyệt]
Điều KHÔNG nên khuyên: [ví dụ thử thanh toán lặp lại khi trạng thái chưa rõ]
Cách ghi ticket: [mã sự cố, thời điểm, mã giao dịch được lưu ở hệ thống phù hợp]
Khi nào chuyển cấp: [tín hiệu nhạy cảm, mất tiền, mất dữ liệu, VIP, phạm vi mới]
Trang trạng thái và lần cập nhật tiếp: [...]
Người giữ FAQ: [...]
~~~

Không đưa dữ liệu cá nhân hoặc dữ liệu thẻ thanh toán vào kênh incident công khai/không có kiểm soát truy cập. Support phải dùng các công cụ và quy trình được phép.

## 8. Cách trả lời câu hỏi khó mà không tạo cam kết sai

| Câu hỏi thường gặp | Cách trả lời có trách nhiệm | Vì sao |
| --- | --- | --- |
| **“Khi nào xong?”** | “Chúng tôi chưa có ETA đáng tin cậy. Đội đang kiểm chứng biện pháp khôi phục và sẽ cập nhật lúc 10:00 ICT.” | Phân biệt **thời gian cập nhật** với **thời gian khôi phục**. |
| **“Do bản release mới gây ra phải không?”** | “Chúng tôi đang kiểm tra các thay đổi gần đây cùng những phụ thuộc liên quan; chưa có kết luận nguyên nhân.” | Tương quan thời gian không chứng minh root cause. |
| **“Tất cả khách hàng đều bị ảnh hưởng?”** | “Đến thời điểm này chúng tôi xác minh ảnh hưởng ở [phạm vi]. Các nhóm khác đang được kiểm tra.” | Không suy rộng từ tập mẫu. |
| **“Có mất dữ liệu không?”** | “Chúng tôi đang xác minh tính toàn vẹn dữ liệu với đội phụ trách; chưa đủ bằng chứng để kết luận.” | Đây là tuyên bố rủi ro cao, cần kiểm chứng và chuyển cấp. |
| **“Tôi có nên thử lại ngay?”** | “Vui lòng làm theo hướng dẫn đã xác minh trên kênh hỗ trợ/trang trạng thái.” | Tránh thao tác lặp gây tác động phụ. |
| **“Vì sao cập nhật chậm?”** | “Bản cập nhật đã trễ so với giờ hẹn. Trạng thái xác minh hiện tại là [...]; chúng tôi sẽ cập nhật tiếp lúc [...].” | Thừa nhận khoảng trống, không dựng dữ liệu. |
| **“Ai chịu trách nhiệm?”** | “Chúng tôi đang tập trung khôi phục dịch vụ và sau đó sẽ đánh giá các điều kiện dẫn đến sự cố cùng biện pháp phòng ngừa.” | Không kết luận hoặc quy lỗi cá nhân khi chưa điều tra. |

Nếu một số liệu ban đầu sai, **đính chính chủ động**: nêu thông tin trước đó, điều đã xác minh lại, thời điểm đính chính và phạm vi thay đổi. Không xóa âm thầm bản sai khi kênh có yêu cầu ghi vết. Nếu thông tin nhạy cảm lỡ đăng, tuân thủ quy trình xử lý lộ thông tin và lưu audit phù hợp; không khuếch tán lại chi tiết nhạy cảm trong bản đính chính.

## 9. Truyền thông trong tình huống bảo mật, dữ liệu và thông tin nhạy cảm

Không phải mọi vấn đề an ninh đều nên đưa ra thông báo rộng rãi ngay lập tức, nhưng cũng không được tự ý che giấu nghĩa vụ báo cáo. Khi có **nghi vấn rò rỉ dữ liệu, chiếm quyền truy cập, dữ liệu bị sửa hoặc gian lận**, Comms Lead cần lập tức:

1. Báo IC và kích hoạt đầu mối **Security Incident Response**, Privacy/Legal theo quy trình hiện hành.
2. Phân loại thông tin nào đã được xác nhận, còn điều tra, và thông tin nào chỉ chia sẻ trong nhóm hạn chế quyền.
3. Xác định nghĩa vụ thông báo theo **hợp đồng, phạm vi pháp lý và chính sách tổ chức**, do người có thẩm quyền phê duyệt.
4. Giữ thông điệp nhất quán giữa Support, Status Page, đối tác và đội điều hành mà không phát tán dữ liệu nhạy cảm.
5. Lưu vết nội dung, thời điểm, người duyệt, nhóm nhận và đính chính phục vụ kiểm tra sau sự cố.

Tránh công bố tên tài khoản bị ảnh hưởng, chi tiết khai thác, credential, địa chỉ hệ thống nội bộ, dữ liệu khách hàng hoặc kết luận “không có rò rỉ” khi đội bảo mật chưa xác nhận. Những quyết định liên quan việc thông báo cho cơ quan quản lý, khách hàng hoặc công chúng phải đi qua đầu mối được chỉ định; Comms Lead điều phối thông điệp, không thay thế chuyên môn pháp lý và bảo mật.

## 10. Tình huống tổng hợp: một sự cố, nhiều nhóm cần cập nhật

*Tình huống giả định. Mốc thời gian và số liệu dùng để luyện kỹ năng, không phải ngưỡng SEV chuẩn.*

**09:02 ICT:** Cảnh báo checkout cho thấy tỷ lệ 5xx tăng từ 0,2% lên 22%. Bộ phận Support nhận nhiều phản ánh giao dịch chưa rõ trạng thái. **09:06:** IC xác nhận cần lập incident, đặt SEV-2 tạm thời theo chính sách đội và chỉ định TL, Operator, Comms Lead, Scribe. Một khách hàng doanh nghiệp phụ thuộc API checkout đang chuẩn bị chiến dịch bán hàng.

### Kịch bản phối hợp

| Giờ | Điều đã xác minh và quyết định | Việc Comms Lead làm |
| --- | --- | --- |
| **09:07** | TL xác nhận checkout có lỗi tại vùng A, vùng B chưa có tín hiệu cùng mức; nguyên nhân chưa rõ. | Hỏi IC phạm vi cần thông báo, xác định nguồn metric, lập danh sách Support, status page và đầu mối đối tác liên quan. |
| **09:10** | Sự cố đã được tuyên bố, chưa có ETA đáng tin cậy. | Gửi thông báo ban đầu: tác động, trạng thái đang điều tra, thời gian cập nhật tới; phát FAQ ban đầu cho Support. |
| **09:18** | Nghi ngờ một thay đổi cấu hình, chưa kiểm chứng; rollback được TL đánh giá. | Không nêu bản cấu hình là nguyên nhân; đưa “đang đánh giá biện pháp khôi phục” vào bản nội bộ, yêu cầu TL xác nhận trước công bố. |
| **09:25** | Tỷ lệ lỗi chưa giảm đáng kể, IC chưa có ETA. | Gửi cập nhật đúng hẹn dù chưa có tiến triển, chuyển câu hỏi của Support về trạng thái giao dịch cho TL/Product. |
| **09:31** | Người có thẩm quyền duyệt rollback; Operator bắt đầu theo runbook. | Đồng bộ thông điệp với IC: đang áp dụng biện pháp khôi phục, chưa công bố kỹ thuật chi tiết chưa được duyệt. |
| **09:40** | 5xx giảm còn 0,5%, nhưng hàng đợi đối soát vẫn tăng; giao dịch mới đang được kiểm chứng. | Nêu rõ **đã cải thiện, chưa xác nhận khôi phục hoàn toàn**, hướng dẫn Support không bảo khách hàng thử lại khi trạng thái chưa rõ. |
| **10:05** | TL xác minh checkout mới hoạt động; nhóm nghiệp vụ tiếp tục xử lý giao dịch tồn đọng. | Cập nhật trạng thái monitoring, phân biệt khả năng tạo giao dịch mới và việc xử lý giao dịch cũ. |
| **10:25** | IC xác nhận tiêu chí khôi phục; còn ticket đối soát có owner riêng. | Phát thông báo resolved đã được duyệt, ghi mốc ảnh hưởng, chỉ dẫn hỗ trợ và kế hoạch tiếp theo; lưu toàn bộ bản cập nhật vào timeline. |

### Ba thông điệp khác nhau ở cùng thời điểm 09:40

**Gửi nhóm kỹ thuật nội bộ:**

> Checkout 5xx vùng A giảm từ 22% còn 0,5% sau thay đổi lúc 09:31 ICT. Chưa xác nhận resolved: TL đang kiểm tra transaction success, backlog đối soát và lỗi lặp. IC giữ trạng thái monitoring/mitigating theo tiêu chí nội bộ; checkpoint tiếp theo 10:00 ICT.

**Gửi Support:**

> Thanh toán mới đang có dấu hiệu phục hồi, nhưng một số giao dịch trước đó có thể chưa rõ kết quả. Chỉ hướng dẫn khách hàng theo quy trình tra cứu giao dịch đã duyệt; không khuyến nghị thử thanh toán lại khi chưa xác định trạng thái. Chuyển các trường hợp nghi mất tiền hoặc ghi nhận trùng qua luồng escalation.

**Gửi status page:**

> Dịch vụ checkout đã cải thiện sau biện pháp khôi phục. Chúng tôi tiếp tục xác minh khả năng hoàn tất giao dịch và xử lý các ảnh hưởng còn lại. Chúng tôi sẽ cập nhật tiếp lúc 10:00 ICT.

Ba thông điệp có **cùng sự thật nền** nhưng khác mức chi tiết và hành động. Không có thông điệp nào hứa “đã khôi phục hoàn toàn” chỉ vì một metric giảm.

### Nếu có dữ kiện mới trái với thông báo cũ

Giả sử 09:50 phát hiện **vùng B cũng có lỗi** dù thông báo 09:10 nói “chưa thấy ảnh hưởng ở vùng B”. Không coi đây là mâu thuẫn cần che giấu: hai quan sát thuộc **hai thời điểm** khác nhau. Comms Lead yêu cầu TL xác minh, báo IC vì phạm vi tăng, phát cập nhật sớm khi được phép và giải thích rõ “Dữ liệu mới nhất cho thấy ảnh hưởng đã mở rộng sang vùng B; phạm vi đang được đánh giá lại”. Ghi thời điểm phát hiện, phê duyệt và công bố trong timeline.

## 11. Xử lý sự cố truyền thông trong lúc ứng cứu

| Vấn đề | Dấu hiệu | Cách xử lý của Comms Lead |
| --- | --- | --- |
| **Thông tin đến từ nhiều nguồn mâu thuẫn** | Dashboard nói lỗi giảm, Support vẫn có nhiều ticket. | Giữ cả hai quan sát với timestamp; yêu cầu TL/Support phân tích độ trễ, phân khúc khách hàng, số liệu backlog trước khi kết luận. |
| **Không có dữ liệu mới tới giờ hẹn** | TL đang điều tra và chưa thể rời thao tác. | Gửi cập nhật hiện trạng đã biết, nêu chưa có thay đổi đáng kể, hẹn mốc mới; chỉ hỏi TL tối thiểu dữ kiện cần. |
| **Không có người duyệt kịp** | Bản đối ngoại chờ trong khi SLA cập nhật sắp đến. | Escalate theo đường phê duyệt khẩn cấp và dùng mẫu đã được ủy quyền nếu chính sách cho phép; không tự vượt quyền. |
| **Stakeholder trực tiếp hỏi từng kỹ sư** | Kỹ sư bị gián đoạn liên tục, nhiều câu trả lời khác nhau. | Đưa đầu mối trao đổi về Comms Lead/Support, công bố nguồn trạng thái chính thức và FAQ. |
| **Rò rỉ thông tin nội bộ trong bản nháp** | Bản gửi có token, tên khách hàng hoặc liên kết hạn chế. | Ngừng phát, báo Security/Privacy theo quy trình, kiểm soát phạm vi truy cập, sửa và ghi vết. |
| **Thay đổi cấp SEV** | Tác động mở rộng hoặc thu hẹp đáng kể. | Xác nhận với IC, cập nhật ma trận stakeholder/nhịp thông báo và lịch sử trạng thái. |
| **Thông báo trước mâu thuẫn thông báo mới** | Phạm vi, thời gian hoặc số liệu đã được chỉnh. | Đính chính với timestamp, chỉ ra điều thay đổi và cập nhật bản FAQ/status page theo chính sách. |
| **Khác múi giờ/ngôn ngữ** | Khách hàng quốc tế không hiểu “10:00 sáng”. | Dùng ISO 8601/UTC offset, dịch đúng nghĩa và nhờ review thuật ngữ rủi ro cao. |

## 12. Hệ thống nguồn sự thật và nhật ký truyền thông

Nên dùng **một incident record chính** để giữ tác động, mức SEV, trạng thái, timeline và link nguồn. Các kênh khác (chat, status page, helpdesk, email) là nơi phân phối; chúng không nên tự tạo những phiên bản trạng thái tách rời.

Một dòng nhật ký truyền thông nên gồm:

| Trường | Ý nghĩa |
| --- | --- |
| **Timestamp + múi giờ** | Lúc phê duyệt và lúc thực tế công bố, tránh nhầm thời điểm. |
| **Kênh và người nhận** | Kênh incident, Support, status page, email khách hàng hoặc kênh hạn chế. |
| **Bản thông báo / liên kết** | Giữ nội dung đã gửi hoặc version để truy vết. |
| **Nguồn kiểm chứng** | IC/TL, dashboard, ticket, người xác nhận tác động nghiệp vụ. |
| **Người soạn / duyệt / phát** | Tách trách nhiệm theo đúng quy trình. |
| **Mốc cập nhật tiếp theo** | Cam kết truyền thông, owner và điều kiện phát sớm. |
| **Đính chính / phản hồi** | Thông tin nào thay đổi và câu hỏi nào cần điều tra thêm. |

Ví dụ nhật ký ngắn:

~~~text
09:10 ICT | Internal #inc-042 | Initial update
Source: IC SEV-2, TL xác minh checkout lỗi vùng A
Draft: Comms Lead | Confirmed: IC/TL | Sent: Comms Lead
Next: 09:20 ICT

09:12 ICT | Public status page | Investigating
Source: tác động checkout đã xác nhận, chưa có ETA
Approved: người phát ngôn được ủy quyền | Sent: Comms Lead
Next: 09:30 ICT

09:40 ICT | Support FAQ v2 | Giao dịch mới cải thiện, backlog còn tồn
Source: TL metric + Product đối soát
Approved: IC / Support Lead theo quy trình
Next review: 10:00 ICT
~~~

Comms Lead có thể tự động hóa nhắc lịch và đăng trạng thái khi tổ chức có công cụ hỗ trợ, nhưng **không nên tự động công bố nội dung chưa được kiểm chứng** hoặc cho bot tự suy luận nguyên nhân từ một metric. Công cụ chỉ giúp thi hành quy trình đã xác lập.

## 13. Chuyển giao ca và đóng vòng truyền thông

Khi Comms Lead chuyển ca, cần bàn giao trạng thái hiện tại và cả **cam kết giao tiếp đã phát**. Nếu ca mới không biết đã hẹn cập nhật 10:00, tổ chức có thể bỏ lỡ một cam kết dù đội kỹ thuật vẫn xử lý đúng.

### Mẫu bàn giao

~~~text
INCIDENT: [ID] | SEV: [...] | TRẠNG THÁI: [...]
IC / TL hiện tại: [...]
TÁC ĐỘNG ĐÃ XÁC MINH: [...]
NHỮNG ĐIỀU CHƯA RÕ / KHÔNG ĐƯỢC KHẲNG ĐỊNH: [...]
THÔNG ĐIỆP CỐT LÕI ĐÃ DUYỆT: [...]
NGƯỜI NHẬN / KÊNH: [...]
BẢN ĐÃ GỬI GẦN NHẤT: [link + timestamp]
CAM KẾT CẬP NHẬT TIẾP: [timestamp + múi giờ, người phụ trách]
CHỜ DUYỆT / ESCALATIONS: [...]
FAQ / CÂU HỎI CHƯA TRẢ LỜI: [...]
RÀNG BUỘC SECURITY/PRIVACY/LEGAL: [chỉ mức được phép chia sẻ]
NGƯỜI NHẬN BÀN GIAO: [...] | XÁC NHẬN: [...]
~~~

Khi IC xác nhận resolved, Comms Lead không chỉ đăng một dòng “đã xong” rồi rời kênh. Cần:

1. Xác nhận **trạng thái khôi phục** bằng nguồn từ IC/TL và người phụ trách nghiệp vụ.
2. Nêu rõ **phần tồn đọng** (nếu có) và kênh xử lý các trường hợp riêng lẻ, tránh tuyên bố đã sửa mọi giao dịch.
3. Cập nhật các kênh đã công bố trước đó, để người đọc không thấy status page “resolved” nhưng FAQ vẫn “investigating”.
4. Lưu các bản cập nhật, timeline, phản hồi, phê duyệt và đính chính.
5. Nếu tổ chức có cam kết báo cáo sau sự cố, xác nhận **owner và hạn**; không tự phát kết luận nguyên nhân trước postmortem.

## 14. Postmortem không đổ lỗi và cải tiến runbook truyền thông

Hậu kiểm không chỉ xem nhóm kỹ thuật khôi phục mất bao lâu, mà còn xem người bị ảnh hưởng có nhận được thông tin đáng tin cậy để hành động hay không. Các câu hỏi hữu ích:

- Mất bao lâu từ khi xác minh tác động đến **thông báo đầu tiên**? Có vướng chuyện xác định người duyệt hay không?
- Các bên liên quan có biết **nơi lấy trạng thái chính thức** không, hay hỏi trực tiếp từng kỹ sư?
- Bản cập nhật nào thiếu tác động người dùng, nêu ETA thiếu căn cứ hoặc công bố giả thuyết như kết luận?
- Khi dữ kiện thay đổi, việc **đính chính** có đủ nhanh và ghi vết không?
- Hỗ trợ có hướng dẫn an toàn cho giao dịch treo, retry hoặc tác động dữ liệu không?
- Kênh nội bộ và công khai có **timestamp, ngôn ngữ và trạng thái** nhất quán không?
- Điều gì có thể chuẩn bị sẵn: message template, contact matrix, approver backup, FAQ, status page component mapping, nhắc lịch?

Ví dụ chuyển hóa phát hiện thành hành động cải tiến:

| Phát hiện trong diễn tập hoặc sự cố | Hành động runbook | Cách kiểm chứng |
| --- | --- | --- |
| Thông báo ban đầu trễ do không biết ai duyệt | Bổ sung approver chính/dự phòng và mẫu nội dung được ủy quyền. | Diễn tập có giả lập người duyệt chính không phản hồi. |
| Support khuyên khách thử giao dịch lại gây trùng | Thêm FAQ về xác minh trạng thái giao dịch và đường escalation an toàn. | Test bàn giao Support với tình huống giao dịch treo. |
| Status page và nội bộ khác giờ | Chuẩn hóa định dạng timestamp kèm offset và link tới incident record. | Kiểm tra hai kênh trong game day. |
| TL bị gián đoạn liên tục bởi câu hỏi ETA | Chỉ định Comms Lead, tạo lịch checkpoint và mẫu “chưa có ETA”. | Đo số lần hỏi trực tiếp TL khi diễn tập. |
| Không ai biết câu nào đã được đính chính | Lưu version thông báo, người duyệt, giờ phát và lý do sửa. | Tái dựng timeline từ log sau diễn tập. |

Mọi hành động cải tiến nên có owner, thời hạn và cách kiểm chứng. Viết “cần truyền thông tốt hơn” không đủ cụ thể để vận hành vào lần sau.

## 15. Checklist nhanh cho Communications Lead

**Khi nhận vai**

- [ ] Tôi đã xác nhận với IC rằng mình phụ trách truyền thông, có người thay thế khi hết ca.
- [ ] Có incident ID, trạng thái, SEV tạm thời, timestamp/múi giờ và nguồn thông tin chính.
- [ ] Biết ai xác nhận kỹ thuật (TL), ai xác nhận ảnh hưởng khách hàng (Support/Product).
- [ ] Có danh sách stakeholder, kênh, quy trình duyệt và nhóm hạn chế truy cập.
- [ ] Đã đặt lịch cập nhật và người chịu trách nhiệm gửi đúng giờ.

**Trước mỗi bản cập nhật**

- [ ] Tôi đã hỏi “điều gì **đã xác minh**?” và “điều gì **chưa rõ**?”.
- [ ] Tác động được mô tả bằng ngôn ngữ phù hợp người nhận, không phóng đại phạm vi.
- [ ] Không khẳng định root cause hoặc ETA khi chưa có căn cứ và phê duyệt.
- [ ] Mọi workaround/hướng dẫn người dùng đều được xác minh an toàn.
- [ ] Thông điệp không chứa bí mật, dữ liệu cá nhân, thông tin hạn chế quyền.
- [ ] Bản cập nhật có trạng thái, thời điểm, thay đổi từ kỳ trước và lần cập nhật tiếp.
- [ ] Người phê duyệt/đăng bài đúng quy trình; bản cuối được lưu vào timeline.

**Khi kết thúc hoặc bàn giao**

- [ ] Trạng thái resolved đã được IC xác nhận dựa trên bằng chứng của TL và nghiệp vụ.
- [ ] Các kênh nhận đều được cập nhật nhất quán; phần ảnh hưởng còn lại có owner và hướng dẫn hỗ trợ.
- [ ] Người nhận bàn giao biết lịch cập nhật, bản nháp chờ duyệt và các giới hạn chia sẻ.
- [ ] Đã lưu thông báo, giờ gửi, đính chính, phản hồi và thông tin để hậu kiểm.
- [ ] Các lỗ hổng về template, duyệt, FAQ và nhịp cập nhật đã được ghi thành follow-up.

## 16. Bài tập ứng dụng

**Bài tập A — Viết thông báo đầu tiên.** Lúc 13:05 ICT, nhóm thấy 12% yêu cầu đăng nhập lỗi trên thiết bị di động. Chưa biết nguyên nhân, chưa có workaround, chưa có ETA. Hãy viết thông báo công khai dưới 80 từ. Bắt buộc có: tác động đã biết, trạng thái đang điều tra và giờ cập nhật kế tiếp; không nêu giả thuyết.

*Gợi ý:* “13:10 ICT — Chúng tôi đang điều tra tình trạng một số người dùng không thể đăng nhập trên ứng dụng di động. Đội kỹ thuật đang xác minh phạm vi ảnh hưởng. Hiện chưa có thời gian khôi phục đáng tin cậy. Chúng tôi sẽ cập nhật tiếp lúc 13:30 ICT.”

**Bài tập B — Xử lý ETA.** Giám đốc kinh doanh hỏi “Có thể cam kết sửa xong trước 14:00 không?” trong khi TL mới chỉ đang thử rollback, chưa biết kết quả. Comms Lead nên làm gì?

*Gợi ý:* Xác nhận với IC/TL xem có ETA đáng tin cậy hay không. Nếu chưa, không cam kết 14:00; nêu trạng thái đang kiểm chứng biện pháp, rủi ro và giờ cập nhật tiếp. Nếu quyết định kinh doanh cần gấp, chuyển cấp để được ưu tiên đánh giá chứ không tự tạo con số.

**Bài tập C — Phân tách thông điệp.** Cùng một sự cố, Support cần biết cách xử lý yêu cầu khách hàng, còn nhóm database cần biết có cần hạn chế thay đổi hay không. Hãy soạn hai bản cập nhật khác nhau dựa trên cùng trạng thái đã xác minh; đánh dấu dữ liệu nào chỉ được đưa vào kênh nội bộ.

**Bài tập D — Đính chính.** Bản công khai 10:00 nói chỉ có vùng A bị ảnh hưởng. Lúc 10:07, TL xác minh vùng B cũng lỗi. Hãy xác định các hành động: thông báo IC, xét ngưỡng SEV, phê duyệt, phát cập nhật sớm, lưu đính chính và sửa FAQ.

**Bài tập E — Diễn tập bàn giao.** Người phụ trách truyền thông rời ca ngay trước hạn cập nhật status page 16:00. Người nhận phải đọc lại các trường nào và xác nhận trách nhiệm ra sao để tránh bỏ lỡ thông báo?

## Ghi nhớ

**Comms Lead chịu trách nhiệm làm cho quá trình ứng cứu trở nên rõ ràng và đáng tin cậy đối với những người cần thông tin.** IC điều phối quyết định và mức ưu tiên; TL kiểm chứng kỹ thuật; Support/Product xác minh tác động và nhu cầu nghiệp vụ; Comms Lead tổng hợp, biên tập, xin duyệt, công bố và ghi vết theo nhịp thống nhất. Một bản cập nhật tốt trả lời được **“đang ảnh hưởng gì, chúng ta biết gì, đang làm gì, còn chưa biết gì, người nhận cần làm gì và khi nào có tin tiếp theo?”** — kể cả khi sự cố chưa có nguyên nhân hay thời gian khôi phục đáng tin cậy.
