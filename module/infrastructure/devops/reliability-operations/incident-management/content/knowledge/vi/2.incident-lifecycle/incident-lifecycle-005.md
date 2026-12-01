# Tiêu chí mở lại sự cố sau khi đã xác nhận phục hồi

Một sự cố thanh toán được tuyên bố **đã phục hồi** lúc 09:38: giao dịch đầu-cuối thành công, tỷ lệ lỗi về mức bình thường và hàng đợi không còn tồn đọng nguy hiểm. Đến 09:50, đội trực phát hiện lỗi checkout xuất hiện trở lại ở cùng một nhóm giao dịch. Đội nên **mở lại incident cũ**, tạo một incident mới hay chỉ tạo ticket xử lý kỹ thuật? Câu trả lời phụ thuộc vào **ảnh hưởng thực tế, mối liên hệ với sự cố trước, tình trạng đóng, bằng chứng và quy định của tổ chức**, chứ không chỉ phụ thuộc vào số phút đã trôi qua.

Trong module **DEVOPS_INCIDENT_MANAGEMENT**, bài học thuộc chương **Vòng đời sự cố** và đi sâu vào quyết định sau mốc khôi phục. Quyết định này nối liền phát hiện, đánh giá severity, điều phối Incident Command, điều tra và giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp và postmortem không đổ lỗi. Nó cũng quyết định runbook và các buổi diễn tập có xử lý đúng tình huống **phục hồi thất bại hoặc lỗi tái phát** hay không.

**Mục tiêu học tập:** Sau bài này, bạn sẽ biết khi nào phải kích hoạt ứng phó trở lại, cách phân biệt **tái mở incident** với **incident mới có liên kết**, điều kiện và thẩm quyền chuyển từ trạng thái đã phục hồi về đang ứng phó, cách giữ bằng chứng và lịch sử thời gian, và cách thông báo cho khách hàng khi một tuyên bố phục hồi trước đó không còn đúng với hiện tại.

## 1. Đặt đúng các khái niệm trước khi quyết định mở lại

| Khái niệm | Ý nghĩa | Điều không được suy ra |
|---|---|---|
| **Mitigated – đã giảm thiểu** | Biện pháp ứng phó đã giúp giảm ảnh hưởng quan sát được. | Không có nghĩa mọi luồng nghiệp vụ và dữ liệu đã khôi phục. |
| **Monitoring – đang theo dõi** | Đang kiểm tra độ ổn định và các điều kiện phục hồi sau khi ảnh hưởng đã được kiểm soát. | Chưa có quyết định xác nhận phục hồi cuối cùng. |
| **Recovered/Resolved – đã xác nhận phục hồi** | Dịch vụ đạt tiêu chí phục hồi theo bằng chứng, người có thẩm quyền đã xác nhận. | Không chứng minh mọi lỗi gốc đã được sửa vĩnh viễn; vẫn có nguy cơ tái phát. |
| **Closed – đã đóng điều phối** | Đã hoàn thành thông báo, lưu hồ sơ và bàn giao việc tiếp theo; chế độ ứng phó khẩn cấp kết thúc. | Không có nghĩa postmortem hay mọi hành động cải tiến đã hoàn tất. |
| **Reopened – mở lại** | Cùng bản ghi incident được đưa trở lại trạng thái ứng phó vì có căn cứ xử lý tiếp. | Không đương nhiên là tạo thêm một incident ID. |
| **Recurrence/relapse – tái phát** | Ảnh hưởng giống hoặc liên quan xuất hiện trở lại sau giai đoạn có vẻ phục hồi. | Không đủ để kết luận nguyên nhân gốc giống hệt lần trước. |
| **New linked incident – sự cố mới có liên kết** | Đợt ảnh hưởng được quản lý bằng ID mới, có quan hệ với sự cố trước. | Không làm mất nhu cầu ghi bối cảnh và liên kết điều tra chung. |

**Resolved và Closed phải được phân biệt trong quy tắc vận hành.** Nhiều tổ chức cho phép quay từ **RESOLVED → RESPONDING** nếu tái phát trước khi đóng; sau khi **CLOSED**, chính sách có thể yêu cầu **incident mới có liên kết** để không sửa lại một hồ sơ đã chốt. Một số công cụ hỗ trợ mở lại CLOSED trong cửa sổ quy định. Không có một quy tắc tên trạng thái hay thời hạn áp dụng cho mọi hệ thống.

Tách tiếp ba trường hợp dễ lẫn:

1. **Tác động thực sự quay trở lại:** người dùng lại gặp lỗi, SLO/SLI suy giảm, hệ thống dữ liệu tiếp tục sai hoặc nguy cơ nghiêm trọng đã được xác minh. Cần triage như một tình huống ứng phó mới về thời điểm, dù cuối cùng dùng ID cũ hay mới.
2. **Bằng chứng mới cho thấy việc phục hồi trước đó chưa hoàn chỉnh:** phát hiện một nhóm khách hàng, vùng hoặc luồng bất đồng bộ vẫn bị ảnh hưởng xuyên suốt. Khi đó cần điều chỉnh lịch sử ảnh hưởng, quay lại ứng phó và ghi lý do vì sao bằng chứng trước chưa đủ.
3. **Một alert mới nhưng không có ảnh hưởng có ý nghĩa:** telemetry nhiễu, một request lỗi nằm trong mức nền, alert lặp hoặc thông báo cũ được gửi lại. Cần kiểm tra, **không tự động reopen** chỉ vì thấy alert.

## 2. Mở lại dựa trên ảnh hưởng và bằng chứng, không chỉ vì đã thấy lỗi

Sau khi đã tuyên bố phục hồi, câu hỏi đầu tiên không phải “ticket đã CLOSED chưa?” mà là **“Có ảnh hưởng hoặc nguy cơ cần phản ứng khẩn cấp đang xuất hiện trở lại không?”**.

### 2.1. Tín hiệu đủ mạnh để kích hoạt đánh giá lại

- **Luồng người dùng suy giảm:** checkout thất bại tăng bền vững, đăng nhập lỗi theo nhóm khách hàng, thanh toán chậm hơn ngưỡng chấp nhận hoặc API gây timeout trên diện rộng.
- **Nghiệp vụ không hoàn tất:** đơn hàng không cập nhật, hóa đơn chưa phát hành, sự kiện bị treo, yêu cầu trả về HTTP 200 nhưng trạng thái nghiệp vụ sai.
- **Dữ liệu và tính toàn vẹn:** đối soát lệch, phát hiện ghi trùng/mất bản ghi, đồng bộ vùng sai hoặc batch tiếp tục làm sai dữ liệu.
- **Dấu hiệu tái phát trên thành phần từng lỗi:** cùng service, vùng, dependency hoặc canary bắt đầu xuất hiện mẫu lỗi có tương quan; vẫn phải xác minh tác động chứ không suy từ thành phần đơn lẻ.
- **Nguy cơ đặc biệt cao đã được xác minh:** lỗi có khả năng gây mất dữ liệu hoặc lan rộng ngay, dù người dùng chưa kịp gửi phản ánh. Tổ chức có thể declare khẩn cấp theo ngưỡng rủi ro được quy định.
- **Phản ánh từ khách hàng/nhà cung cấp:** ticket mới có giao dịch thất bại hoặc vendor báo gián đoạn phù hợp với dấu hiệu đo lường.

Điều cần ghi rõ là **phạm vi, mức độ và độ chắc chắn**. Ví dụ “một giao dịch thử lỗi lúc 10:05” chưa đủ để nói toàn bộ checkout lại gián đoạn; nhưng một lỗi giao dịch quan trọng có nguy cơ ghi tiền hai lần có thể đủ để kích hoạt điều tra khẩn cấp theo tiêu chí an toàn dữ liệu.

### 2.2. Bằng chứng tối thiểu khi yêu cầu reopen

| Câu hỏi | Dữ liệu cần thu thập | Lý do |
|---|---|---|
| **Tác động nào đã quay lại?** | SLI, tỷ lệ thành công, log/trace, giao dịch đầu-cuối, ticket hoặc bằng chứng dữ liệu. | Phân biệt sự cố thực với cảnh báo nhiễu. |
| **Bắt đầu từ khi nào?** | Event time của lỗi đầu tiên có ý nghĩa, bucket metric, báo cáo khách hàng; ghi độ chính xác. | Không gộp mốc tái phát vào mốc phát hiện. |
| **Có liên hệ với incident trước không?** | Cùng dịch vụ, chức năng, nhóm người dùng, dependency, điều kiện kích hoạt, biện pháp tạm thời. | Quyết định dùng bản ghi cũ hay incident mới liên kết. |
| **Phục hồi trước đó dựa trên gì?** | Cửa sổ theo dõi, chỉ số, kết quả kiểm tra dữ liệu và quyết định của IC. | Xác định lỗi mới hay chưa từng phục hồi đầy đủ. |
| **Hiện nghiêm trọng đến đâu?** | Phạm vi, số người dùng, thời gian, rủi ro dữ liệu, khả năng workaround. | Phân cấp lại severity và nguồn lực, tránh giữ nguyên mức cũ theo thói quen. |
| **Ai cần điều phối?** | Lịch trực, IC, technical owner, communications owner, kênh chính. | Khởi động ứng phó ngay khi đạt ngưỡng. |

**Không cần chứng minh root cause trùng nhau mới được phản ứng.** Trong sự cố đang diễn ra, nguyên nhân có thể chỉ là giả thuyết. Triage dựa trên tác động và bằng chứng hiện có; quyết định liên kết hồ sơ có thể được chỉnh sau khi điều tra.

## 3. Ba quyết định riêng: có incident, có liên quan, dùng hồ sơ nào

Phân biệt ba lớp quyết định tránh trộn lẫn đánh giá kỹ thuật với thủ tục công cụ:

| Lớp | Câu hỏi | Kết quả |
|---|---|---|
| **1. Đánh giá lại mức khẩn cấp** | Có tác động/nguy cơ đủ để cần ứng phó khẩn cấp không? | Kích hoạt IC/escalation hoặc theo dõi có owner; không chờ phân loại hồ sơ mới hành động. |
| **2. Đánh giá quan hệ** | Đây là cùng một đợt chưa ổn định, hậu quả bỏ sót, hay một đợt riêng biệt? | Ghi liên hệ và mức chắc chắn, có thể cập nhật sau. |
| **3. Chọn bản ghi** | Incident trước đang RESOLVED hay CLOSED, chính sách cho reopen hay buộc tạo mới? | Reopen cùng ID hoặc tạo ID mới liên kết; lưu lý do và lịch sử. |

Một lỗi có **cùng nguyên nhân gốc** nhưng xuất hiện trong đợt triển khai khác ba ngày sau thường vẫn là **đợt ảnh hưởng mới**. Ngược lại, hai triệu chứng kỹ thuật hơi khác nhau trong vài phút có thể thuộc **một đợt incident đang diễn ra**. Không dùng điều kiện “cùng thông báo lỗi” làm tiêu chí duy nhất.

## 4. Tiêu chí đề xuất để mở lại cùng incident

Đây là bộ tiêu chí tham khảo; đội vận hành cần chuẩn hóa theo SLO, hành vi nghiệp vụ và công cụ đang dùng.

**Thường phù hợp để reopen cùng incident** khi:

1. **Tác động đáng kể tái xuất hiện hoặc phát hiện còn tồn tại**, đủ theo quy định để duy trì ứng phó.
2. **Bằng chứng chỉ ra cùng đợt ảnh hưởng hoặc giai đoạn phục hồi chưa ổn định**: cùng phạm vi, cùng đường xử lý, cùng biện pháp tạm thời vừa hết tác dụng, cùng hậu quả tồn đọng hoặc cùng nhóm người dùng chưa được xác minh.
3. **Incident chưa đóng hoặc chính sách cho phép mở lại**: ví dụ đang RESOLVED chờ hoàn tất thông báo/đóng, hoặc nằm trong cửa sổ reopen nội bộ.
4. **IC/người có thẩm quyền xác nhận** sau khi xem bằng chứng, đánh giá severity lại và chỉ định owner.
5. **Lịch sử trước và sau được giữ nguyên**: mốc recovered cũ vẫn tồn tại như một quyết định đã từng được đưa ra; thêm event reopen, mốc tái phát, tác động hiện tại và lần xác nhận phục hồi mới.

Nếu không thỏa một điều kiện, **không nhất thiết bỏ qua sự cố**; có thể tạo **incident mới có liên kết** để xử lý khẩn cấp. Ví dụ CLOSED đã được chốt theo chính sách thì một đợt lỗi sau đó vẫn phải có người chịu trách nhiệm, nhưng thường nên có ID mới.

### Bảng quyết định nhanh

| Tình huống sau khi Resolved | Quyết định hợp lý | Lưu ý |
|---|---|---|
| Lỗi người dùng quay lại trong lúc chưa CLOSED; cùng đường lỗi và biện pháp vừa triển khai mất hiệu quả. | **Reopen cùng incident** và chuyển về ứng phó. | Ghi mốc tái phát, cập nhật severity, thông báo đang điều tra lại. |
| Hệ thống đã Resolved nhưng một vùng ít traffic chưa hề phục hồi, giờ mới có bằng chứng. | **Reopen/correct recovery** của incident hiện hữu. | Cần đánh giá lại tính hợp lệ của mốc phục hồi trước và diễn giải trong postmortem. |
| Sự cố đã CLOSED ba ngày; cùng bug gây ảnh hưởng lại sau deploy mới. | **Incident mới có liên kết**, theo chính sách thường gặp. | Cùng root cause không có nghĩa cùng một đợt tác động. |
| Sự cố CLOSED cách vài phút do đóng nhầm, chưa phát thông báo hoàn tất; công cụ cho phép sửa. | Có thể **reopen CLOSED theo ngoại lệ** hoặc lập mới; theo chính sách. | Ghi lý do, người phê duyệt và tác động đến báo cáo. |
| Alert đỏ trở lại nhưng synthetic checks và nghiệp vụ ổn, lỗi nằm trong mức nền. | **Xác minh rồi giữ trạng thái**, không tự động reopen. | Tạo ticket tối ưu alert nếu có nhiễu. |
| Postmortem phát hiện nguyên nhân sâu hơn, không có ảnh hưởng hiện tại. | **Cập nhật postmortem/action item**, không reopen chỉ vì RCA đổi. | Giữ lịch sử hiểu biết tại thời điểm ứng phó. |
| Sửa dài hạn chưa hoàn thành nhưng dịch vụ vẫn ổn định. | **Theo dõi follow-up** có owner/deadline. | Việc còn mở không tự tạo một incident mới. |
| Một dependency khác gây lỗi độc lập trên cùng dịch vụ khi incident cũ mới Resolved. | Thường **incident mới**, có thể liên kết sự phụ thuộc nếu thực sự liên quan. | Xác định phạm vi và người điều phối của đợt mới. |

Không nên mặc định “trong vòng 24 giờ là reopen, sau 24 giờ là incident mới”. Cửa sổ thời gian chỉ là **một tiêu chí hỗ trợ**, không thay thế tác động, quan hệ và chính sách quản lý hồ sơ.

## 5. Trạng thái nào được chuyển về đâu?

Một state machine minh họa:

~~~mermaid
flowchart TD
    M["MONITORING: xác minh phục hồi"] -->|"Đạt tiêu chí phục hồi"| R["RESOLVED"]
    M -->|"Lỗi tái phát"| A["RESPONDING / INVESTIGATING"]
    R -->|"Tái phát cùng đợt, chưa đóng"| A
    R -->|"Thông báo, timeline và follow-up hoàn tất"| C["CLOSED"]
    C -->|"Đợt ảnh hưởng mới"| N["Incident mới có liên kết"]
    C -->|"Ngoại lệ reopen CLOSED theo chính sách"| E["Ghi quyết định và mở lại có kiểm toán"]
    E --> A
    A -->|"Giảm thiểu có tác dụng"| M
    N --> A2["Điều phối incident mới"]
~~~

**RESPONDING** là nhãn điều phối nội bộ; trong công cụ khác có thể dùng **INVESTIGATING** hoặc **MITIGATING**. Khi tái phát, đội có thể **quay thẳng về Mitigating** nếu biết cách giảm tác động, hoặc về Investigating nếu bằng chứng cũ bị bác bỏ. Không nên ép mọi lần reopen phải lặp lại đầy đủ từng trạng thái hình thức.

### Guard cho chuyển RESOLVED → RESPONDING

| Nhóm guard | Yêu cầu |
|---|---|
| **Bằng chứng ảnh hưởng** | Có SLI/luồng nghiệp vụ/dữ liệu hoặc tín hiệu rủi ro trọng yếu đủ để cần ứng phó theo chính sách. |
| **Liên hệ incident** | Có mô tả vì sao xem là cùng đợt hoặc chưa phục hồi đủ; mức tin cậy có thể là “suspected” lúc đầu. |
| **Trạng thái và quyền** | Incident đang RESOLVED hoặc thuộc trường hợp reopen được cho phép; IC/người trực được ủy quyền thực hiện. |
| **Chủ sở hữu** | Có IC mới hoặc IC tiếp tục, người kỹ thuật và người truyền thông; khi chuyển ca phải có xác nhận bàn giao. |
| **Lịch sử** | Không xóa mốc recovered cũ, lưu event reopen, nguồn bằng chứng và lần cập nhật tiếp. |
| **Thông báo** | Nếu đã thông báo phục hồi, phải phát thông báo điều chỉnh/tái phát đến đối tượng liên quan theo chính sách. |

**Guard không được chặn việc bảo vệ người dùng khi dữ liệu còn thiếu.** Khi có ảnh hưởng lớn nhưng chưa biết có phải cùng nguyên nhân, IC vẫn phải kích hoạt ứng phó, ghi quan hệ “chưa xác minh”, rồi quyết định ID theo policy. Một state machine kỹ thuật nên hỗ trợ **quyết định khẩn cấp có lưu vết**, không yêu cầu RCA hoàn chỉnh trong lúc khủng hoảng.

## 6. Lặp lại triage và Incident Command khi mở lại

Mở lại không chỉ là kéo ticket từ cột RESOLVED về OPEN. Sau khi xác nhận ngưỡng phản ứng, cần thực hiện lại những bước có ý nghĩa vận hành:

1. **Công nhận tác động mới.** Ghi mốc bắt đầu tái phát (ước lượng nếu cần), mốc phát hiện, nguồn cảnh báo/ticket và dịch vụ/nhóm khách hàng bị ảnh hưởng.
2. **Đánh giá lại severity theo hiện tại.** SEV2 trước đó có thể thành SEV1 nếu lỗi lan rộng, hoặc thấp hơn nếu chỉ còn một nhánh bị ảnh hưởng. Không sao chép máy móc severity cũ.
3. **Chỉ định IC và kiểm tra đường liên lạc.** IC ca cũ có thể đã bàn giao. Mở cầu họp/kênh chính hoặc khôi phục kênh cũ theo chính sách; bảo đảm các SME liên quan đã được gọi.
4. **Cập nhật sự thật và giả thuyết.** Biện pháp nào trước đó đã có tác dụng? Tại sao tác dụng mất đi? Có thay đổi mới sau recovered? Chưa biết thì ghi chưa biết.
5. **Chọn biện pháp giảm thiểu phù hợp.** Kiểm tra rủi ro, tính đảo ngược, dữ liệu và phụ thuộc; không lặp lại một thao tác thất bại chỉ vì nó từng dùng.
6. **Thiết lập tiêu chí phục hồi lần tiếp theo.** Kiểm tra thêm các phân đoạn, queue, đối soát hoặc điều kiện mà lần trước đã bỏ sót; xác định cửa sổ ổn định từ lần giảm thiểu mới.
7. **Khởi động lại truyền thông.** Thông báo ảnh hưởng tái phát, phạm vi đã biết, hành động đang làm và thời điểm cập nhật tiếp; sau đó mới thông báo recovered khi đủ bằng chứng.
8. **Ghi rõ lý do reopen hoặc new linked incident.** Lưu event ID, người quyết định, timestamp, bằng chứng, incident liên quan và nơi chịu trách nhiệm follow-up.

Các bước có thể diễn ra song song trong sự cố nghiêm trọng. Mục tiêu là **khôi phục trải nghiệm và giảm rủi ro**, đồng thời bảo toàn lịch sử và trách nhiệm điều phối.

## 7. Xác nhận tái phát theo nhiều tín hiệu

Một alert có thể cảnh báo đúng hoặc sai; quan sát một chỉ số riêng lẻ dễ gây đánh giá nhầm. Nên dựa trên **sự trùng khớp giữa tín hiệu hướng người dùng, dữ liệu nền và phạm vi ảnh hưởng**.

| Tín hiệu | Dấu hiệu nên xem xét reopen | Điều cần kiểm chứng trước quyết định |
|---|---|---|
| Tỷ lệ lỗi API | Checkout 5xx tăng từ mức nền khoảng 0,2% lên 7% và duy trì qua nhiều điểm đo. | Lượng request đại diện, vùng bị ảnh hưởng, lỗi thật hay do test. |
| Luồng thanh toán | Giao dịch không hoàn tất dù API vẫn phản hồi 200. | Xác minh kết quả nghiệp vụ, số giao dịch thất bại và loại thanh toán. |
| Queue và xử lý nền | Backlog tiếp tục lớn dần, độ tuổi message tăng, retry không thành công. | Đây là tác động mới hay hậu quả đã được đánh giá trước đó? |
| Tính toàn vẹn dữ liệu | Đối soát cho thấy ghi trùng hoặc lệch tiền sau mốc recovered. | Có ghi sai mới, tác động đang tiếp diễn hay chỉ dữ liệu lịch sử đang được xử lý? |
| Vùng/tenant | Một phân đoạn từng lỗi lại thất bại, dù tổng tỷ lệ thành công vẫn cao. | Mức độ ảnh hưởng riêng của phân đoạn và ngưỡng dịch vụ. |
| Vendor/dependency | Nhà cung cấp báo mất kết nối lần nữa. | Có làm suy giảm hành vi nghiệp vụ thật hoặc rủi ro trực tiếp không? |
| Synthetic và phản ánh khách hàng | Giao dịch mẫu thất bại và ticket khách hàng mới có mẫu tương đồng. | Tránh nhầm dữ liệu cũ hoặc cùng một request được báo trùng. |

### Ngưỡng minh họa, không phải mặc định

Một runbook giả định có thể quy định: “Nếu checkout success rate giảm dưới 99% liên tục ít nhất 5 phút **và** ảnh hưởng giao dịch đủ đại diện; hoặc có bằng chứng lỗi dữ liệu nghiêm trọng bất kể lưu lượng, lập tức yêu cầu IC đánh giá reopen/escalation.”

Đây là **ngưỡng minh họa cho bài học**. Dịch vụ ít lưu lượng cần synthetic check và bằng chứng khách hàng, chứ không thể chờ đủ 5 phút thống kê. Dịch vụ có rủi ro tiền hoặc dữ liệu cần điều kiện đặc biệt để không trì hoãn phản ứng.

**Tiêu chí để phản ứng nhanh có thể khác tiêu chí xác nhận đã phục hồi.** Kích hoạt ứng phó có thể dựa trên cảnh báo rủi ro lớn; xác nhận recovered lại đòi bằng chứng ổn định trên toàn bộ luồng chịu ảnh hưởng.

## 8. Khi nào phải tạo incident mới thay vì reopen?

### 8.1. Sau khi CLOSED và hồ sơ đã chốt

Khi một incident đã CLOSED, timeline và thông báo đã hoàn tất, một đợt tác động mới thường nên có **ID riêng** và liên kết tham chiếu:

- Bảo toàn quyết định phục hồi và đóng ở thời điểm trước đó.
- Phân biệt hai đợt tác động để đo thời lượng, số lần tái phát, mức độ ảnh hưởng.
- Giao IC và severity mới theo bối cảnh thực tế.
- Cho phép postmortem phân tích vấn đề lặp lại hoặc lớp bảo vệ không hiệu quả.

Ví dụ: ngày 01/12 lỗi thanh toán được đóng; ngày 04/12 một đợt triển khai khác kích hoạt lại cùng bug. Dù nguyên nhân sâu có thể giống nhau, đó vẫn là **hai lần ảnh hưởng tách biệt**. Tạo incident mới liên kết sẽ giúp đo tần suất tái phát và đánh giá hiệu quả của action item.

Nếu chính sách có **cửa sổ reopen CLOSED** (ví dụ trong vòng một giờ sau đóng do lỗi thủ tục), cần ghi rõ điều kiện, ai được phê duyệt, phương pháp tính thời gian và quy tắc sửa thông báo. Một con số như “một giờ” chỉ là ví dụ thiết kế policy, không phải khuyến nghị chung cho tất cả doanh nghiệp.

### 8.2. Lỗi độc lập, phạm vi và cơ chế khác

Checkout có thể gặp hai sự cố gần nhau: vùng A lỗi vì circuit breaker, rồi vùng B lỗi vì chứng chỉ TLS của dependency khác. Chỉ vì cùng dịch vụ và thời điểm gần nhau **không đủ** để gộp thành một incident. Nếu chúng đòi nhóm xử lý và biện pháp khôi phục khác nhau, dùng ID riêng có thể tốt hơn.

Tuy nhiên, một lỗi hạ tầng dùng chung có thể khiến nhiều dịch vụ gặp triệu chứng khác nhau. Khi đó có thể quản lý dưới **một incident điều phối chính** với các workstream, hoặc liên kết incident con theo chính sách. IC cần nhìn vào **cùng nguồn tác động và cách tổ chức phản ứng**, không chỉ tên dịch vụ.

### 8.3. Công việc còn mở sau phục hồi không phải incident mới

Thêm cảnh báo, sửa unit test, tối ưu timeout, viết postmortem hoặc cập nhật runbook là **follow-up**, dù bắt nguồn từ incident cũ. Nếu không có tác động mới cần ứng phó, giữ chúng trong hệ thống công việc có owner/deadline; không reopen để làm báo cáo “chưa hoàn thành” trông rõ hơn.

## 9. Tình huống thực hành: phục hồi rồi lỗi tái phát trước khi đóng

Giả định checkout vùng A gặp lỗi do nhánh định tuyến mới. Đội có telemetry theo user journey, backlog và hệ thống đối soát. Các mốc dưới đây **chỉ dùng để minh họa**:

| Thời gian (UTC+07:00) | Quan sát / quyết định | Trạng thái và ý nghĩa |
|---|---|---|
| **09:00** | Checkout thất bại tăng nhanh, người dùng bắt đầu bị ảnh hưởng. | Impact start của đợt 1. |
| **09:05** | Alert thanh toán phát, on-call nhận biết. | Detected. |
| **09:08** | Công bố SEV2, chỉ định IC, mở kênh incident. | DECLARED → RESPONDING. |
| **09:18** | Tắt nhánh định tuyến lỗi; tỷ lệ lỗi mới giảm dần. | Biện pháp giảm thiểu đã áp dụng. |
| **09:20** | API trở về ngưỡng bình thường, nhưng hàng đợi tồn dư còn tác động nghiệp vụ. | Chưa tuyên bố recovered. |
| **09:38** | Queue đã xử lý, giao dịch đầu-cuối và dữ liệu đối soát đạt chuẩn qua cửa sổ quan sát. | **RESOLVED** – phục hồi đã xác nhận. |
| **09:47** | Một phần giao dịch vùng A bắt đầu lỗi lại do cấu hình tuyến phụ chưa đồng nhất. | Impact start của đợt 2, được xác định sau. |
| **09:50** | Synthetic checkout và cảnh báo theo tenant phát hiện tái phát. | Đội nhận diện dấu hiệu mới. |
| **09:53** | IC xác minh tác động, cùng đợt chưa ổn định và incident chưa CLOSED. | **Reopen RESOLVED → RESPONDING**; đánh giá severity lại. |
| **10:03** | Đồng bộ cấu hình failover và giới hạn retry; lỗi giảm. | Mitigating có tác dụng, tiếp tục quan sát. |
| **10:27** | Kết quả người dùng, backlog, đối soát và độ ổn định đều đạt tiêu chí mới. | **RESOLVED lần 2**, có bằng chứng riêng. |
| **10:40** | Gửi thông báo phục hồi lần 2, ghi đủ timeline và giao follow-up. | **CLOSED**. |

### Vì sao dùng cùng incident?

Tại 09:53, sự cố chưa CLOSED; lỗi tái xuất hiện ở **cùng chức năng, cùng nhóm giao dịch và cơ chế cấu hình liên quan đến biện pháp vừa thực hiện**. Đây là ví dụ phù hợp với chính sách cho reopen sau RESOLVED. IC phải **kích hoạt ứng phó lại** và thông báo sự thay đổi, không được giữ trạng thái RESOLVED vì “đã từng ổn”.

### Khoảng thời gian cần tính đúng

Nếu theo tiêu chí ảnh hưởng của ví dụ, đợt 1 kéo dài từ **09:00 đến 09:38 = 38 phút** (bao gồm giao dịch tồn đọng đến khi được xác minh xử lý). Đợt 2 kéo dài từ **09:47 đến 10:27 = 40 phút**. Tổng thời gian ảnh hưởng theo hai khoảng là **78 phút**.

Khoảng từ lần bắt đầu đầu tiên đến lần phục hồi cuối là **09:00–10:27 = 87 phút**. Trong đó có **9 phút giữa 09:38 và 09:47** mà dịch vụ đã được xác minh bình thường. Vì thế **87 phút elapsed time** không đồng nghĩa **78 phút tác động cộng dồn**.

Nếu công cụ chỉ có một trường recovered_at, không thể biết đã từng phục hồi lúc 09:38. Cần lưu **nhiều sự kiện phục hồi/tái phát**. Nếu sau điều tra nhận ra người dùng vẫn chịu tác động âm thầm trong 9 phút đó, phải **hiệu chỉnh các khoảng ảnh hưởng có ghi lý do** thay vì cố giữ số liệu ban đầu.

### Ví dụ timeline sự kiện

~~~text
INC-2026-055 / checkout vùng A
09:08  DECLARED   SEV2; IC nhận điều phối
09:18  MITIGATION Tắt đường định tuyến checkout mới
09:38  RECOVERED  E2E, queue, đối soát và quan sát đạt tiêu chí
09:47  IMPACT     Đợt ảnh hưởng 2 bắt đầu (ước lượng từ telemetry)
09:50  DETECTED   Synthetic checkout và cảnh báo tenant phát hiện lỗi
09:53  REOPENED   RESOLVED -> RESPONDING; IC ghi lý do cùng đợt tái phát
10:03  MITIGATION Đồng bộ cấu hình failover, giới hạn retry
10:27  RECOVERED  Đạt cửa sổ ổn định và kiểm tra dữ liệu lần 2
10:40  CLOSED     Thông báo phục hồi, bàn giao postmortem và action item
~~~

**Mốc thời gian minh họa chỉ ghi giờ để dễ theo dõi**. Trong bản ghi thật, cần đầy đủ ngày, múi giờ ISO 8601, nguồn evidence và người thực hiện.

## 10. Những trường hợp đặc biệt cần xử lý rõ

### 10.1. Phát hiện sau Resolved rằng một vùng chưa hề phục hồi

Ví dụ IC tuyên bố recovered lúc 12:00 dựa trên tổng tỷ lệ 5xx rất thấp, nhưng đến 12:15 mới phát hiện một tenant nhỏ liên tục lỗi từ 11:30. Đây có thể là **phục hồi trước đó được xác nhận thiếu bằng chứng**, không phải một đợt lỗi hoàn toàn mới.

Cần kích hoạt lại ứng phó; ghi vùng/tenant chưa phục hồi và đánh giá lại mốc tác động. Trong postmortem, mô tả rõ **vì sao dashboard tổng che khuất phân đoạn đó**, bổ sung SLI theo tenant và kiểm tra đại diện trước khi Resolved. Không sửa lặng lẽ mốc 12:00 như chưa từng có quyết định.

### 10.2. Alert hết đỏ rồi đỏ trở lại nhưng người dùng vẫn ổn

Một alert CPU dao động hoặc một lỗi synthetic giả có thể xuất hiện ngay sau phục hồi. On-call vẫn phải kiểm tra, nhưng nếu không đủ bằng chứng incident theo chính sách, **không reopen**. Ghi một event đánh giá lại và mở issue cải thiện chất lượng alert nếu cần.

### 10.3. Tái phát ngay sau CLOSED

Nếu CLOSED lúc 16:00, lỗi quay lại lúc 16:07, quy tắc phải được định nghĩa **trước khi gặp tình huống**. Theo policy tạo mới, lập incident mới và liên kết ngay; nếu policy cho mở lại CLOSED trong cửa sổ ngắn, bảo toàn event đóng cũ và lý do reopen. Dù chọn cách nào, **không chờ hoàn tất thủ tục phân loại mới bắt đầu giảm ảnh hưởng**.

### 10.4. Cùng nguyên nhân gốc nhưng khác đợt ảnh hưởng

Thứ Hai một lỗi retry làm checkout suy giảm, đã phục hồi và CLOSED. Thứ Sáu cùng lỗi được kích hoạt lại bởi lưu lượng cao. Đó có thể là **incident mới có liên kết tới RCA cũ**. Tạo ID riêng giúp thấy việc cải tiến chưa đủ và tránh gộp hai đợt rời nhau thành một gián đoạn dài liên tục.

### 10.5. Sự cố dữ liệu phát hiện muộn

Service có thể trả HTTP 200 nhưng dữ liệu ghi sai liên tục sau khi đã Resolved. Nếu ảnh hưởng dữ liệu **đang tồn tại, lan rộng hoặc đòi điều phối khẩn cấp**, cần reopen hoặc khai báo incident mới theo ngữ cảnh. Nếu chỉ phát hiện một số bản ghi lịch sử đã có kế hoạch sửa, không làm phát sinh tác động mới vượt ngưỡng, có thể xử lý follow-up; quyết định phải ghi phạm vi, rủi ro và người chấp thuận.

### 10.6. Hệ thống theo dõi lỗi hoặc mất dữ liệu trong lúc hồi phục

Khi dashboard mất telemetry, **không thể kết luận không có tái phát chỉ vì không thấy lỗi**. Có thể kiểm tra nguồn độc lập như synthetic check, đối soát, ticket khách hàng và log phía dependency. Nếu mất khả năng quan sát khiến nguy cơ không thể kiểm soát, IC cần giữ cơ chế điều phối phù hợp, chỉ định người khôi phục quan sát và ghi rõ độ tin cậy của trạng thái.

## 11. Cấu trúc dữ liệu để hỗ trợ reopen an toàn

Một schema tối giản không nên chỉ có một timestamp **recovered_at** và một field **status**. Nếu một incident được reopen nhiều lần, cần ít nhất **event log** để tái dựng các mốc và quyết định.

### Ví dụ hồ sơ có các đợt ảnh hưởng

~~~yaml
incident_id: INC-2026-055
service: checkout
severity_current: SEV2
workflow_state: RESPONDING
incident_commander: 'IC ca truc'

episodes:
  - number: 1
    impact_start_at: '2026-12-01T09:00:00+07:00'
    detected_at: '2026-12-01T09:05:00+07:00'
    recovered_at: '2026-12-01T09:38:00+07:00'
    recovery_evidence:
      - 'Checkout E2E thanh cong'
      - 'Backlog va doi soat dat dieu kien'
  - number: 2
    impact_start_at: '2026-12-01T09:47:00+07:00'
    detected_at: '2026-12-01T09:50:00+07:00'
    reopened_at: '2026-12-01T09:53:00+07:00'
    recovered_at: null
    suspected_relation: 'Failover trong cung dot xu ly'

related_incident_ids: []
next_update_at: '2026-12-01T10:05:00+07:00'
~~~

Ví dụ trên mô tả **ảnh chụp hồ sơ ở thời điểm 09:53**, nên episode 2 vẫn có recovered_at bằng null. Sau khi hồi phục, hệ thống thêm sự kiện recovered mới, không ghi đè mốc của episode 1. Dữ liệu là mẫu học tập, không phải cấu hình mặc định của một công cụ.

### Ví dụ sự kiện reopen

~~~yaml
event_id: evt-203
event_type: incident_reopened
incident_id: INC-2026-055
from_state: RESOLVED
to_state: RESPONDING
effective_at: '2026-12-01T09:53:00+07:00'
recorded_at: '2026-12-01T09:53:05+07:00'
actor: 'IC ca truc'
impact_restarted_at: '2026-12-01T09:47:00+07:00'
reason: 'Loi checkout tai cung luong thanh toan xuat hien lai'
relation_confidence: suspected
evidence:
  - 'Dashboard success rate theo tenant'
  - 'Synthetic checkout failing'
severity_at_reopen: SEV2
communication_required: true
next_review_at: '2026-12-01T10:05:00+07:00'
~~~

**effective_at** là thời điểm quyết định mở lại có hiệu lực; **recorded_at** là lúc hệ thống lưu. **impact_restarted_at** có thể sớm hơn cả hai và có thể được hiệu chỉnh sau khi điều tra. Mọi timestamp nên lưu **ngày, giờ và múi giờ**. Sự kiện mới phải có actor, lý do và nguồn bằng chứng; không xóa event RESOLVED cũ để “sửa” lịch sử.

### Chống cập nhật đồng thời và sự kiện trùng

Trong hệ thống tự động hóa, hai IC hoặc hai bot có thể cùng yêu cầu reopen, hoặc một webhook bị gửi lại:

- Dùng **event ID/idempotency key** để một yêu cầu gửi lặp không tạo hai lần reopen hoặc gửi hai thông báo.
- Kiểm tra phiên bản và trạng thái hiện hành trước khi cập nhật, lưu transition nguyên tử để tránh người A ghi đè người B.
- Nếu từ RESOLVED đã chuyển RESPONDING, yêu cầu reopen giống hệt nên trả về trạng thái hiện tại kèm event gốc, không tạo một episode mới giả.
- Khi gửi thông báo thất bại, lưu và retry tác vụ thông báo riêng; **không làm biến mất quyết định reopen đã được ghi nhận**.
- Khi công cụ incident ngừng hoạt động, IC sử dụng kênh dự phòng, ghi mốc và đồng bộ sau theo runbook.

## 12. Pseudocode kiểm soát quyết định

Đoạn sau chỉ nhằm mô tả policy; không phải mã chạy trực tiếp trong PagerDuty, Jira hay ServiceNow:

~~~text
on_regression_signal(signal):
    evidence = validate_signal_and_customer_impact(signal)
    if evidence.is_noise:
        record_triage_result("No incident; monitor or improve alert")
        return

    if evidence.meets_emergency_threshold:
        page_on_call_and_activate_incident_command()

    previous = find_relevant_incident(evidence.scope)
    relation = assess_same_episode_or_new_event(evidence, previous)

    if previous.state == RESOLVED and relation == SAME_EPISODE:
        require authorized_incident_commander()
        atomically_append_reopen_event(
            previous, evidence, reopened_at, previous.version
        )
        transition_to_responding(previous)
        reevaluate_severity_and_recovery_criteria(previous)
        request_customer_communication_update(previous)
        return

    if previous.state == CLOSED:
        if organization_policy_allows_audited_reopen(previous, evidence):
            reopen_closed_with_full_audit_and_communication()
        else:
            create_new_incident_linked_to(previous)
        return

    create_new_incident_if_impact_requires_response(evidence)
~~~

Quy trình thực tế cần chấp nhận kết quả **relation = UNKNOWN**. Khi tác động lớn, điều phối phải được kích hoạt trước; việc chọn ID có thể tạm thời và được chỉnh lại theo chính sách, nhưng không tự khẳng định cùng root cause chỉ để phù hợp một nhánh pseudocode. Hệ thống cũng nên ghi lý do khi **không reopen** để kiểm tra chất lượng alert và phân tích near miss.

## 13. Truyền thông khi phục hồi rồi tái phát

Một thông báo RESOLVED trước đó được phát dựa trên bằng chứng tại thời điểm đó. Khi thông tin mới cho thấy dịch vụ lại suy giảm, cần **thông báo cập nhật tình trạng**, không giấu việc tái phát và không tự quy kết rằng đội đã sai khi xác nhận lần đầu.

### Mẫu thông báo nội bộ

> **09:53 — REOPENED — INC-2026-055 (SEV2 tạm thời).** Checkout vùng A xuất hiện lại lỗi giao dịch từ khoảng 09:47 sau khi được xác nhận phục hồi lúc 09:38. Synthetic check và biểu đồ theo tenant cho thấy tác động thực. IC đã kích hoạt lại ứng phó, đang kiểm tra cấu hình failover; nguyên nhân chính xác chưa được xác nhận. Cập nhật tiếp lúc 10:05.

### Mẫu thông báo khách hàng

> **09:55 — Đang điều tra trở lại.** Sau khi chúng tôi thông báo phục hồi dịch vụ thanh toán tại vùng A, một phần giao dịch đã gặp lỗi trở lại. Đội kỹ thuật đang thực hiện biện pháp giảm ảnh hưởng và xác minh phạm vi tác động. Chúng tôi xin cập nhật tình trạng tiếp lúc 10:10.

### Mẫu thông báo phục hồi lần hai

> **10:30 — Đã xác nhận phục hồi.** Thanh toán tại vùng A được xác minh ổn định trở lại lúc 10:27 sau khi điều chỉnh cấu hình và kiểm tra giao dịch đầu-cuối, xử lý nền và đối soát. Chúng tôi tiếp tục phân tích nguyên nhân tái phát và bổ sung biện pháp phòng ngừa.

**Phân biệt thời điểm quyết định và thời điểm truyền thông:** reopened_at có thể là 09:53, còn thông báo khách hàng phát lúc 09:55. Không dùng thời điểm status page được cập nhật thay cho mốc ảnh hưởng mới bắt đầu.

Nếu mức ảnh hưởng lan rộng hoặc severity đổi, Communications Lead cần điều chỉnh nhịp cập nhật và bên nhận theo chính sách. Khi chưa có ETA chắc chắn, hãy công bố **mốc cập nhật tiếp theo**, không hứa thời điểm sửa xong.

## 14. Báo cáo thời gian và KPI khi có nhiều lần phục hồi

Reopen dễ làm méo số liệu nếu hệ thống chỉ giữ một cặp timestamp. Cần quy định rõ báo cáo ở **cấp incident** và **cấp episode/đợt ảnh hưởng**:

| Chỉ số | Quy ước cần ghi | Sai lầm thường gặp |
|---|---|---|
| **Detection delay** | Tính riêng cho mỗi đợt từ mốc impact đến phát hiện theo quy ước. | Dùng detected_at lần 1 cho cả lần tái phát. |
| **Declaration/reopen delay** | Từ phát hiện đợt mới đến khi quyết định điều phối/reopen có hiệu lực. | Gộp với thời gian mở incident đầu tiên. |
| **Thời gian tác động cộng dồn** | Tổng các khoảng thực sự có ảnh hưởng, không tính thời gian ổn định nằm giữa nếu có bằng chứng. | Lấy mốc đầu tiên tới lần phục hồi cuối làm thời gian mất dịch vụ liên tục. |
| **Elapsed response duration** | Khoảng từ thời điểm quy ước bắt đầu incident đến cuối đợt phản ứng, gồm cả thời gian chờ/ổn định. | Gọi mọi thời gian elapsed là downtime. |
| **Số lần tái phát** | Đếm theo episode có bằng chứng và quy tắc liên kết nhất quán. | Coi mỗi alert trùng là một lần tái phát. |
| **MTTR/MTTD** | Nêu rõ lấy trung bình trên tập nào và mốc nào. | Dùng một sự cố đơn lẻ và gọi đó là “mean”; so sánh hai đội có định nghĩa khác. |

Với ví dụ 09:00–09:38 và 09:47–10:27: **cộng dồn ảnh hưởng là 78 phút**, còn **elapsed từ lần bắt đầu đầu đến phục hồi cuối là 87 phút**, theo bằng chứng đã giả định. Nếu thiếu telemetry, mốc bắt đầu mỗi episode nên ghi là **ước lượng hoặc một khoảng**, không tự tạo độ chính xác đến từng giây.

Sau khi reopen, báo cáo hậu sự cố phải cho thấy **lần phục hồi đầu từng được xác minh bằng dữ liệu nào** và **vì sao dữ liệu đó không ngăn hoặc không phát hiện lần tái phát**. Đây là thông tin cải tiến giám sát và runbook, không phải chỉ số dùng để đổ lỗi cá nhân.

## 15. Postmortem không đổ lỗi và cải tiến runbook

Tái phát sau RESOLVED là tình huống có giá trị học tập cao. Câu hỏi tốt trong postmortem:

1. **Khi tuyên bố phục hồi**, đội có dữ liệu gì, những phân đoạn nào được kiểm tra, cửa sổ quan sát dài bao nhiêu?
2. **Tác động tái phát** là một lỗi mới, cùng cơ chế chưa được xử lý hoàn toàn, hay ảnh hưởng chưa từng chấm dứt?
3. **Biện pháp tạm thời** có giả định gì về cấu hình, lưu lượng, dependency, retry và dữ liệu?
4. **Điều kiện guard** nào cho phép RESOLVED trước đó? Có thiếu kiểm tra vùng ít traffic, queue, dữ liệu hoặc chu kỳ batch không?
5. **Tín hiệu cảnh báo** nào phát hiện lần tái phát, mất bao lâu và có bị suppress khi incident đã RESOLVED không?
6. **Thông báo và bàn giao** có rõ ai trực sau khi tuyên bố recovered, ai sẽ nhận page nếu lỗi quay lại?
7. **Runbook và diễn tập** cần sửa gì để đội tiếp theo có thể xác minh lại hiệu quả và xử lý nhanh hơn?

Đầu ra nên là hành động có người sở hữu, thời hạn và cách kiểm chứng, ví dụ:

| Phát hiện | Hành động cải tiến | Cách kiểm chứng |
|---|---|---|
| Chỉ kiểm tra tổng success rate, bỏ sót tenant ít traffic. | Thêm dashboard/alert theo tenant quan trọng và synthetic test đại diện. | Diễn tập giả lập lỗi một tenant, xác nhận alert và guard phục hồi phát hiện được. |
| Monitoring dừng khi API xanh, queue vẫn có nguy cơ. | Thêm kiểm tra queue lag, đối soát và dead-letter vào checklist phục hồi. | Chạy kịch bản API xanh nhưng backlog tăng; không cho Resolved. |
| Khi Resolved, paging bị tắt quá sớm. | Quy định người trực và nhịp giám sát sau phục hồi, kênh escalation nếu tái phát. | Diễn tập alert phát sau Resolved, đo thời gian nhận/trả lời. |
| Hai IC chưa rõ quyền reopen. | Bổ sung quyền, owner dự phòng, mẫu quyết định và nguyên tắc linked incident. | Diễn tập bàn giao giữa hai ca và xác nhận lịch sử không bị ghi đè. |
| Thông báo đã phục hồi nhưng tái phát không được cập nhật. | Tạo mẫu thông báo tái phát và nhắc Communications Lead khi state đổi. | Diễn tập cập nhật status page và kiểm tra nội dung đúng mức chắc chắn. |

Không cần để incident **mãi mở** cho đến khi mọi hành động cải tiến hoàn thành; việc đóng điều phối và tiến độ follow-up phải được quản lý riêng. Nhưng **không được dùng CLOSED để che giấu tác động đang tiếp diễn**.

## 16. Checklist ra quyết định trong ca trực

- [ ] Có **ảnh hưởng hoặc nguy cơ đủ ngưỡng ứng phó** sau khi đã xác nhận recovered không?
- [ ] Đã tách **impact restarted**, **detected**, **reopened/declared** và **public update** thành các mốc khác nhau chưa?
- [ ] Có bằng chứng kỹ thuật/nghiệp vụ từ nguồn phù hợp, đặc biệt ở những vùng/tenant từng chịu ảnh hưởng không?
- [ ] Đây là **tác động mới**, **hậu quả chưa xử lý**, **phục hồi trước chưa đầy đủ** hay **alert nhiễu**?
- [ ] Sự cố trước đang RESOLVED hay CLOSED; quy tắc nội bộ cho reopen hay yêu cầu ID mới có liên kết?
- [ ] IC/người trực đã nhận trách nhiệm và **phân cấp severity theo tác động hiện tại** chưa?
- [ ] Đã lưu **reopen event** (actor, lý do, bằng chứng, timestamp, liên kết) mà không xóa lịch sử lần phục hồi đầu chưa?
- [ ] Đã thông báo điều chỉnh tình hình tới những người đã nhận thông báo recovered chưa?
- [ ] Có phương án giảm thiểu, tiêu chí kiểm chứng và cửa sổ ổn định mới phù hợp nguyên nhân tái phát không?
- [ ] Có follow-up để cải tiến quan sát, runbook, thông báo và diễn tập kịch bản tái phát không?

## 17. Bài tập tự kiểm tra và đáp án

**Tình huống 1.** Incident checkout đã RESOLVED lúc 14:00, chưa CLOSED. Lúc 14:12, 10% giao dịch cùng vùng lại thất bại; trace cho thấy nhánh failover vừa sử dụng mất kết nối. IC xác minh ảnh hưởng và đủ thẩm quyền. Nên làm gì?

**Đáp án:** Kích hoạt ứng phó lại và **reopen cùng incident** theo policy cho phép RESOLVED → RESPONDING, ghi mốc tái phát và evidence. Đánh giá severity lại, phân công Technical Lead, thực hiện giảm thiểu có kiểm soát và thông báo tình hình mới. Không giữ RESOLVED chỉ vì đã từng xác nhận hồi phục.

**Tình huống 2.** Incident thanh toán CLOSED ba ngày trước. Hôm nay cùng lỗi retry được kích hoạt bởi đợt deploy khác, người dùng lại không thể thanh toán. Có phải cùng một episode vì root cause giống?

**Đáp án:** Không nhất thiết. Đây là **đợt ảnh hưởng mới**; cách thông thường là **tạo incident mới liên kết** với RCA cũ theo quy định của tổ chức, sau đó điều phối và đo các mốc riêng. Cùng root cause không bắt buộc dùng một incident ID.

**Tình huống 3.** Monitoring đã hoàn tất và IC ghi RESOLVED. Hai phút sau CPU tăng, alert phát lại nhưng checkout success rate vẫn ổn, synthetic tests pass, không thấy dấu hiệu dữ liệu sai. Có nên tự động reopen?

**Đáp án:** **Không.** Cần triage alert, kiểm tra rủi ro và nguồn tín hiệu khác; nếu không có ảnh hưởng/nguy cơ đáp ứng tiêu chí, ghi kết quả theo dõi và xử lý chất lượng alert. Không dùng một chỉ số hạ tầng để tự kết luận có incident mới.

**Tình huống 4.** Incident RESOLVED lúc 11:00; 11:20 đối soát cho thấy một tenant đã sai số dư liên tục từ 10:30, dù dashboard tổng báo bình thường. Đây chắc chắn là hai đợt khác nhau?

**Đáp án:** **Chưa thể kết luận.** Bằng chứng cho thấy **có thể chưa từng phục hồi hoàn chỉnh** đối với tenant đó. Phải kích hoạt ứng phó dữ liệu theo mức khẩn cấp, kiểm tra phạm vi, ghi lý do điều chỉnh mốc recovered/impact có lịch sử, và đánh giá reopen incident hiện hữu hoặc linked incident theo policy. Postmortem cần xem lại độ phủ của guard phục hồi.

**Tình huống 5.** Một incident có hai episode ảnh hưởng 20 phút và 15 phút, giữa chúng 30 phút phục hồi được xác minh. Báo cáo downtime cộng dồn bằng bao nhiêu? Có thể gọi toàn bộ 65 phút là downtime liên tục?

**Đáp án:** Tổng thời gian ảnh hưởng theo giả định là **35 phút**. Khoảng từ đầu episode 1 đến hết episode 2 là **65 phút elapsed**; không được gọi là downtime liên tục vì có **30 phút dịch vụ được xác nhận ổn định** ở giữa.

**Nguyên tắc cuối:** Sau khi đã xác nhận phục hồi, **một tác động mới cần được nhận diện và ứng phó theo mức rủi ro hiện tại**. Chọn **reopen** khi cùng đợt hoặc phục hồi chưa ổn định và policy cho phép; chọn **incident mới có liên kết** khi đó là đợt độc lập hoặc hồ sơ cũ đã chốt theo policy. Trong cả hai trường hợp, hãy giữ lịch sử quyết định, tái xác minh phục hồi và cập nhật truyền thông đầy đủ để biến lần tái phát thành cơ hội cải tiến hệ thống.
