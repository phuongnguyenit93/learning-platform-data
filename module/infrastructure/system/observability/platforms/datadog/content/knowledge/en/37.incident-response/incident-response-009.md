# Theo dõi hành động sau sự cố và đội chịu trách nhiệm

Hệ thống đã phục hồi không có nghĩa mọi điểm yếu làm sự cố kéo dài đã được xử lý. Một biện pháp tạm thời có thể giảm ảnh hưởng ngay, trong khi lỗi code, khoảng trống thu thập dữ liệu hoặc runbook thiếu bước kiểm chứng vẫn còn. Các việc này cần được chuyển thành hành động có người nhận và điều kiện hoàn tất rõ ràng.

Datadog Incident Management hỗ trợ **follow-up** gắn với incident để giữ công việc cần xử lý sau giai đoạn ứng phó. Có thể ghi nhận follow-up ngay khi phát hiện trong incident, rồi tiếp tục theo dõi sau khi incident đã resolved. [Incident Follow-ups](https://docs.datadoghq.com/incident_response/incident_management/post_incident/follow-ups/)

Bài dùng tình huống minh họa: `checkout-api` ở `env:prod` gặp thời gian chờ tăng và một số lần gửi đơn thất bại. Đội đã giảm ảnh hưởng, nhưng cần sửa hạn chế kỹ thuật, bổ sung quan sát và cải thiện thao tác ứng phó. Tên nhiệm vụ, người phụ trách và thời hạn trong ví dụ là dữ liệu học tập.

## 1. Tách phục hồi hiện tại khỏi thay đổi cần làm tiếp

| Loại việc | Mục đích | Ví dụ sau sự cố checkout |
|---|---|---|
| Biện pháp ứng phó | Giảm hoặc chấm dứt ảnh hưởng đang diễn ra | Áp dụng biện pháp theo runbook và xác minh request phục hồi |
| Sửa nguyên nhân hoặc điểm yếu kỹ thuật | Giảm khả năng cùng cơ chế lỗi xảy ra lại | Sửa đường xử lý làm giữ tài nguyên lâu hơn dự kiến |
| Giới hạn phạm vi ảnh hưởng | Giữ một lỗi cục bộ không lan rộng | Điều chỉnh cơ chế cô lập tài nguyên theo thiết kế đã kiểm chứng |
| Cải thiện phát hiện | Nhận biết sớm và đúng tác động hơn | Thêm phép đo thời gian chờ đúng workload và monitor phù hợp |
| Cải thiện điều tra | Tìm nguyên nhân nhanh hơn bằng dữ liệu | Nối trace với log bằng định danh và giữ timestamp đúng |
| Cải thiện ứng phó | Làm hành động và bàn giao rõ hơn | Bổ sung điều kiện dừng, quay lui và xác minh vào runbook |
| Dọn thay đổi tạm thời | Đưa hệ thống về trạng thái bền vững được chấp nhận | Xem lại giá trị đã tăng tạm và kế hoạch duy trì hoặc hoàn nguyên |

Đừng chuyển một việc vẫn cần thiết để chấm dứt ảnh hưởng hiện tại sang backlog rồi coi incident đã xong. Ngược lại, cũng không cần ghi người dùng còn bị ảnh hưởng chỉ vì một cải tiến dài hạn vẫn mở. Theo dõi trạng thái tác động, điều tra và công việc sau sự cố bằng đúng ý nghĩa của từng đối tượng.

Một follow-up nên trả lời: **điểm yếu nào được xử lý, ai chịu trách nhiệm và bằng chứng nào cho thấy thay đổi đã có hiệu lực?** “Sẽ chú ý hơn lần sau” chưa trả lời được các câu đó.

Google SRE nhấn mạnh các action item cần có owner, ưu tiên, nơi theo dõi và kết quả kiểm chứng được; cách viết mơ hồ như “cải thiện” khiến khó xác định hoàn tất. [Postmortem Culture](https://sre.google/workbook/postmortem-culture/)

## 2. Chuyển phát hiện thành hành động có thể hoàn thành

Bắt đầu từ dữ kiện của incident, rồi diễn đạt kết quả cần thay đổi. Tránh nhảy từ một giả thuyết chưa kiểm tra sang một giải pháp lớn đã được coi là bắt buộc.

| Phát hiện | Cách ghi còn mơ hồ | Hành động rõ hơn |
|---|---|---|
| Không thấy thời gian chờ pool ở đúng workload | Cải thiện monitoring | Phát metric chờ pool có service/env/workload phù hợp và kiểm chứng nó phản ánh tình huống đã biết |
| Log thiếu dữ liệu tương quan | Thêm log | Bổ sung các trường cần nối request với log, rồi xác minh từ một trace tìm được log liên quan |
| Một bước runbook chỉ nói “kiểm tra đã ổn” | Cập nhật tài liệu | Thêm tín hiệu, phạm vi và điều kiện xác nhận phục hồi; cho người khác thực hiện thử theo tài liệu |
| Có giả thuyết lỗi giữ tài nguyên nhưng chưa đủ bằng chứng | Sửa pool | Tạo việc điều tra giới hạn, có đầu ra là bằng chứng và đề xuất; tách triển khai giải pháp khi đã đủ căn cứ |
| Thay đổi tạm đang còn hiệu lực | Dọn sau | Ghi trạng thái tạm, rủi ro còn lại, người quyết định và mốc chọn duy trì hoặc hoàn nguyên |

Một nhiệm vụ có thể chia làm hai giai đoạn nếu còn chưa chắc chắn:

```text
Việc điều tra:
    Xác định đường xử lý nào giữ tài nguyên quá lâu trong tình huống đã quan sát.
    Đầu ra: bằng chứng, giới hạn kết luận và phương án xử lý.

Việc thay đổi:
    Triển khai phương án đã được chọn với phạm vi và tiêu chí kiểm chứng riêng.
```

Việc điều tra có thể hoàn tất mà kết quả là chưa đủ dữ liệu để khẳng định giả thuyết ban đầu. Ghi điều đó và quyết định tiếp theo; không đổi tên kết quả thành “đã sửa” chỉ để đóng mục.

### Mẫu nội dung follow-up

```text
Tiêu đề: <kết quả thay đổi cụ thể>
Incident liên quan: <ID và URL>
Phát hiện/bằng chứng: <mốc timeline hoặc nguồn dữ liệu>
Mục tiêu: <rủi ro hoặc khoảng trống cần giảm>
Phạm vi: <service, env, thành phần hoặc quy trình>
Đội chịu trách nhiệm: <team đã tiếp nhận>
Người chính: <người điều phối việc tới lúc hoàn tất>
Người hỗ trợ/kiểm chứng: <nếu cần>
Đầu ra: <thay đổi hoặc kết luận được yêu cầu>
Tiêu chí hoàn tất: <bằng chứng cụ thể cần có>
Ưu tiên và lý do: <tác động, khả năng lặp lại, mức phơi nhiễm>
Mốc xem lại hoặc hạn hoàn thành: <thời điểm đã thống nhất>
Phụ thuộc/trở ngại: <việc khác, dữ liệu hoặc quyền còn thiếu>
Nơi theo dõi chính: <follow-up, work item hoặc issue và ID>
```

Đây là mẫu thông tin, không phải schema API hay yêu cầu mọi field phải tồn tại sẵn trong Datadog. Dùng description, các thuộc tính được hỗ trợ và công cụ quản lý công việc của tổ chức để giữ nội dung cần thiết.

## 3. Đội chịu trách nhiệm và người nhận việc là hai lớp khác nhau

Đội chịu trách nhiệm cung cấp năng lực và duy trì kết quả lâu dài. Người chính giúp công việc có điểm liên hệ cụ thể, biết bước tiếp theo và đưa trạng thái trở lại chỗ theo dõi. Hai lớp này bổ sung cho nhau.

| Trách nhiệm | Cần rõ điều gì? |
|---|---|
| Đội chịu trách nhiệm | Có thẩm quyền với thành phần hoặc quy trình và đã đồng ý tiếp nhận công việc |
| Người chính | Giữ tiến độ, điều phối hỗ trợ và báo kết quả hoặc trở ngại |
| Người thực hiện phần việc | Thực hiện thay đổi hoặc điều tra được phân công |
| Người kiểm chứng | Đọc bằng chứng theo tiêu chí hoàn tất đã thống nhất |
| Người quyết định ưu tiên | Cân đối việc này với các rủi ro và công việc khác của đội |

Không bắt buộc năm người khác nhau. Một kỹ sư có thể kiêm thực hiện và điều phối, nhưng vẫn cần rõ ai xác nhận kết quả và ai quyết định khi phạm vi hoặc ưu tiên thay đổi.

### “Giao cho team” cần có tiếp nhận

Một dòng “team database xử lý” chưa chứng minh đội đó biết việc, có phạm vi phù hợp hoặc đã đưa vào kế hoạch. Khi bàn giao, nêu incident, bằng chứng, kết quả cần đạt và phần thuộc trách nhiệm của đội nhận. Có xác nhận hoặc một cơ chế triage rõ ràng để biết việc không bị bỏ giữa hai đội.

Người từng làm IC hoặc người viết postmortem không tự trở thành owner của mọi action item. Phân công theo hệ thống cần thay đổi và khả năng thực thi, không theo ai có mặt lúc sự cố xảy ra.

Với công việc liên quan nhiều đội, nên có một đầu mối chính và các việc con hoặc mốc phụ thuộc rõ. Ví dụ đội ứng dụng bổ sung dữ liệu runtime, đội nền tảng bảo đảm đường thu thập, còn đội vận hành kiểm tra runbook. Một mục chung “tất cả cùng cải thiện observability” khó có người chịu trách nhiệm đến kết quả cuối.

## 4. Tạo và nối follow-up với hồ sơ incident

Trong Datadog, mở incident rồi vào **Post-Incident** để tạo, xem và quản lý follow-up. Các follow-up có hai trạng thái `Open` và `Done`. [Incident Follow-ups](https://docs.datadoghq.com/incident_response/incident_management/post_incident/follow-ups/)

Một trình tự áp dụng cho từng phát hiện:

1. Chọn bằng chứng hoặc kết luận trong incident làm căn cứ.
2. Viết kết quả cần đạt trong phạm vi có thể tiếp nhận.
3. Xác định đội và người chính, bổ sung mốc cần xem lại.
4. Giữ liên kết tới incident, timeline và tài liệu liên quan trong nội dung công việc.
5. Chọn nơi đội thực sự theo dõi tiến độ hằng ngày.
6. Đọc lại bản ghi để kiểm tra owner, phạm vi và điều kiện hoàn tất.

Không chờ postmortem hoàn chỉnh mới ghi mọi việc cần làm. Có thể ghi một mục ban đầu khi phát hiện còn mới, rồi làm rõ nó sau khi đội có đủ bằng chứng. Tuy nhiên, một ý tưởng được ghi nhận chưa tự trở thành cam kết triển khai; cần triage và xác định phạm vi trước khi giao hạn hoàn thành.

### Giữ đường truy từ công việc về lý do tồn tại

Một người nhận việc sau hai tuần cần hiểu vì sao nó quan trọng mà không phải hỏi lại toàn bộ đội ứng phó. Liên kết nên đưa được về:

- Incident và service/env liên quan.
- Phát hiện hoặc mốc timeline làm căn cứ.
- Ảnh hưởng hoặc rủi ro mà thay đổi muốn giảm.
- Điều đã thử và giới hạn còn biết trong quá trình điều tra.

Nếu mục là bổ sung metric, ghi metric sẽ giúp trả lời câu hỏi nào. Nếu mục là sửa runbook, chỉ ra bước nào gây chậm hoặc gây hiểu nhầm. Nếu mục là sửa code, nối đến cơ chế lỗi đã được xác nhận hoặc phần điều tra cần hoàn tất.

Không cần sao chép toàn bộ log vào task. Một đoạn giải thích và các nguồn đã được chọn có thể đủ, miễn người nhận mở được và biết bằng chứng hỗ trợ nhận định nào.

## 5. Chọn nơi theo dõi chính và hiểu cách đồng bộ

Đội có thể giữ follow-up trong incident hoặc đưa sang hệ thống quản lý công việc đang dùng. Điều cần thống nhất là nơi cập nhật tiến độ, owner và bằng chứng hoàn tất, tránh ba bảng khác nhau đều được coi là bản hiện hành.

Datadog hỗ trợ export thủ công hoặc tự động bằng template sang Work Management hoặc Jira. Với Work Management, status/assignee được đồng bộ hai chiều theo cấu hình; work item chỉ nhận assignee đầu tiên nếu follow-up có nhiều người. Với Jira export trực tiếp, status đi từ follow-up sang Jira theo mapping, không phải hai chiều. [Incident Follow-ups](https://docs.datadoghq.com/incident_response/incident_management/post_incident/follow-ups/)

Các khác biệt này ảnh hưởng việc tiếp nhận và đóng công việc:

| Câu hỏi | Điều cần xác minh khi thiết lập |
|---|---|
| Owner cập nhật ở đâu? | Người chính có được biểu diễn đúng ở bản ghi đích không? |
| Status nào là hoàn tất? | Mapping có chỉ đóng follow-up khi đạt tiêu chí của quy trình không? |
| Có đủ field cần dùng? | Tiêu đề, mô tả, team và liên kết incident có đến đúng nơi không? |
| Retry hoặc lỗi tích hợp được xử lý ra sao? | Có phát hiện bản ghi chưa tạo, bị trùng hoặc chưa đồng bộ không? |
| Ai được sửa cấu hình? | Nguồn quản lý template và quy trình thay đổi có rõ không? |

Khi triển khai tích hợp, lấy một mục phù hợp để đối chiếu toàn bộ đường đi trong môi trường hoặc phạm vi được phép. Tạo thành công bản ghi đích chưa chứng minh mọi trường và chuyển trạng thái sẽ hoạt động đúng về sau. Thay đổi status ở mỗi đầu theo hướng hỗ trợ thực tế, đọc lại ở đầu còn lại và kiểm tra owner không bị mất.

### Team và assignee trong Work Management

Work Management là tên hiện tại của Case Management; một số API và thuật ngữ vẫn dùng `case`. Sản phẩm cung cấp status, priority, assignee và các thuộc tính như team, services, environments để tổ chức công việc. [Work Management](https://docs.datadoghq.com/incident_response/work_management/), [View and Manage Work Items](https://docs.datadoghq.com/incident_response/work_management/view_and_manage/)

Với một work item của checkout, có thể giữ ngữ cảnh tương ứng:

```text
Team: đội chịu trách nhiệm đã tiếp nhận
Assignee: người chính của công việc
Service: checkout-api
Environment: prod
Incident: liên kết tới hồ sơ gốc trong nội dung phù hợp
```

Khối trên mô tả thông tin cần có, không phải tên field chính xác của một API. Dùng các thuộc tính thực tế của project và đối chiếu cách template điền chúng.

Đừng dùng assignee cá nhân làm nơi duy nhất thể hiện trách nhiệm dài hạn. Khi người đó chuyển đội hoặc nghỉ, team vẫn cần biết mục tiêu và tiếp tục phân công. Ngược lại, chỉ có tag team mà mục vẫn unassigned cũng chưa đủ nếu quy trình không có người triage rõ ràng.

## 6. Ưu tiên theo rủi ro còn lại và giá trị thay đổi

Không phải mọi action item của một incident có cùng mức ưu tiên. Một thay đổi ngăn cơ chế lỗi lặp lại có thể cần làm sớm hơn một cải thiện cách trình bày dashboard, nhưng giá trị phụ thuộc dữ kiện của hệ thống cụ thể.

Có thể đánh giá các chiều sau:

| Chiều đánh giá | Câu hỏi |
|---|---|
| Tác động | Nếu chưa làm, người dùng hoặc hoạt động nào có thể tiếp tục bị ảnh hưởng? |
| Khả năng lặp lại | Cơ chế lỗi còn có thể xảy ra trong điều kiện hiện tại không? |
| Mức phơi nhiễm | Có đang dựa vào biện pháp tạm hoặc hạn chế vận hành để tránh lỗi không? |
| Hiệu quả kỳ vọng | Thay đổi giảm xác suất, phạm vi ảnh hưởng hay thời gian phát hiện/khắc phục như thế nào? |
| Mức chắc chắn | Đã có đủ bằng chứng chọn giải pháp hay cần điều tra trước? |
| Phụ thuộc và nguồn lực | Cần đội khác, dữ liệu, quyền hoặc nền tảng nào trước khi thực hiện? |

Ghi lý do ưu tiên bằng các chiều có ý nghĩa thay vì chỉ ghi một nhãn. Severity của incident phản ánh mức nghiêm trọng của sự kiện đã được đánh giá; nó không tự quyết định mọi follow-up cùng một priority.

Một task điều tra ngắn có thể cần đi trước task triển khai lớn để tránh sửa nhầm vấn đề. Nhưng đừng dùng nhãn “cần điều tra thêm” vô thời hạn cho rủi ro đã rõ và vẫn đang phơi nhiễm. Giao đầu ra, phạm vi và mốc quyết định cho chính công việc điều tra.

### Đặt hạn và mốc xem lại có ý nghĩa

Hạn hoàn thành cần được thống nhất với đội nhận dựa trên rủi ro, khả năng thực thi và phụ thuộc. Nếu chưa đủ dữ liệu để cam kết hoàn tất, đặt mốc xem lại hoặc mốc chốt phương án, ghi rõ đó không phải ngày triển khai xong.

Một chuỗi mốc minh họa có thể là:

```text
Mốc 1: hoàn tất kiểm tra giả thuyết và chọn phương án.
Mốc 2: triển khai trong phạm vi đã định, có kế hoạch kiểm chứng.
Mốc 3: xác nhận bằng chứng hoàn tất và đóng công việc.
```

Các mốc giúp thấy tiến độ thực chất. Dời hạn mà không ghi rào cản hoặc quyết định sẽ che mất việc công việc đang bị chặn. Nếu một thay đổi bị hoãn, cần người chịu trách nhiệm quyết định, lý do, rủi ro còn lại và thời điểm xem lại, thay vì chỉ giữ mục ở trạng thái mở mãi.

## 7. Đóng việc bằng bằng chứng phù hợp với mục tiêu

Tiêu chí hoàn tất nên được thống nhất trước khi thực hiện, để người làm và người kiểm chứng có cùng cách hiểu. Nếu chỉ đặt “đã có PR”, công việc có thể được đóng khi code chưa chạy ở phạm vi cần bảo vệ. Nếu chỉ đặt “đã sửa runbook”, tài liệu có thể vẫn không giúp người khác thực hiện đúng.

Có thể tách bốn mốc:

| Mốc | Điều được xác nhận |
|---|---|
| Đã thực hiện thay đổi | Code, cấu hình hoặc tài liệu đã được cập nhật tại nguồn quản lý |
| Đã đưa vào phạm vi cần dùng | Thay đổi đã đến môi trường, workload hoặc quy trình được yêu cầu |
| Đã kiểm chứng | Có dữ liệu hoặc phép kiểm tra cho thấy kết quả đáp ứng tiêu chí |
| Đã bàn giao | Owner vận hành biết cách dùng, theo dõi và duy trì kết quả |

Không phải mục nào cũng có đủ bốn mốc theo cùng cách. Một task điều tra có đầu ra là kết luận và quyết định; một thay đổi metric có đầu ra là telemetry hoạt động; một runbook có đầu ra là hướng dẫn sử dụng được. Chọn bằng chứng theo mục tiêu, thay vì dùng cùng một checklist cho mọi loại việc.

### Ví dụ tiêu chí cho cải thiện telemetry

Follow-up minh họa: “Bổ sung dữ liệu thời gian chờ pool của checkout production để phân biệt chờ trước query với thời gian thực thi query.”

Tiêu chí có thể gồm:

- Metric có định nghĩa và đơn vị rõ, phát từ đúng workload.
- Dữ liệu nhận diện đúng `service:checkout-api`, `env:prod` và các chiều cần cho quyết định.
- Có tình huống đã biết để đối chiếu rằng số đo phản ánh đúng phần chờ cần quan sát.
- Dashboard hiển thị cùng ngữ cảnh thời gian với request/trace liên quan.
- Có cách nhận biết metric không được phát, tránh hiểu phần trống thành giá trị tốt.
- Runbook chỉ ra cách đọc dữ liệu và giới hạn của phép đo.

Đây là tiêu chí minh họa, không phải metric tích hợp sẵn hoặc ràng buộc bắt buộc của Datadog. Khi triển khai thật, chọn loại metric và dimension phù hợp với dữ liệu. Không thêm mã request hoặc user ID làm tag chỉ để “đủ chi tiết”; giữ định danh tương quan ở nguồn chi tiết phù hợp.

Bằng chứng đóng việc có thể là thay đổi tại repository, cấu hình đã áp dụng, graph có khoảng thời gian và query xác định, cùng ghi chú đối chiếu với tình huống đã biết. Một ảnh chart có đường dữ liệu chưa tự chứng minh phép đo đúng ý nghĩa.

### Ví dụ tiêu chí cho monitor và runbook

Nếu mục tiêu là monitor phát hiện đúng tình huống, cần kiểm tra điều kiện, scope, nhóm, dữ liệu thiếu và hành vi phục hồi theo định nghĩa. Nếu mục tiêu còn bao gồm thông báo tới người trực, kiểm tra đường định tuyến tương ứng trong phạm vi thử nghiệm đã thống nhất. Chỉ thấy monitor xuất hiện trên service page chưa đáp ứng toàn bộ mục tiêu.

Nếu mục tiêu là runbook giúp người khác giảm ảnh hưởng, nhờ người chưa trực tiếp viết tài liệu đọc và thực hiện đối chiếu trong phạm vi phù hợp. Họ cần tìm được dữ liệu, hiểu điều kiện áp dụng, biết lúc nào dừng và biết cách xác minh kết quả. Ghi những điểm chưa rõ thành việc sửa cụ thể.

### PR merge là một bằng chứng, không phải mọi loại kết quả

Một PR merge chứng minh thay đổi đã được đưa vào nhánh đích theo quy trình repository. Nó không tự chứng minh ứng dụng đã phát hành, metric đã đến Datadog hoặc tác động mong muốn đã có. Trong mục đóng việc, nói rõ phần nào đã xác minh và phần nào cần công việc tiếp nối.

Nếu phạm vi được thu hẹp hoặc giải pháp bị thay thế, ghi quyết định và lý do. Không dùng trạng thái Done để che việc mục tiêu ban đầu chưa đạt; liên kết mục thay thế nếu rủi ro vẫn cần được theo dõi.

## 8. Ví dụ một bộ hành động sau sự cố checkout

Giả sử đội ứng phó xác nhận có thời gian chờ trước query và thiếu dữ liệu trực tiếp để điều tra nhanh. Biện pháp tạm đã giúp phục hồi, nhưng nguyên nhân kỹ thuật cuối cùng vẫn cần hoàn thiện bằng chứng. Có thể tổ chức bộ công việc như sau:

| Mã minh họa | Kết quả cần đạt | Đội chịu trách nhiệm | Người chính | Phụ thuộc hoặc bằng chứng đóng |
|---|---|---|---|---|
| F01 | Kết luận về đường giữ tài nguyên và giới hạn của kết luận | Đội checkout | Linh | Dựa trên trace/log và kiểm tra có thể lặp lại trong phạm vi phù hợp |
| F02 | Sửa cơ chế đã được F01 xác nhận | Đội checkout | Minh | Chờ kết luận F01; có bằng chứng thay đổi và kiểm chứng kết quả |
| F03 | Metric chờ pool có scope và đơn vị đúng | Đội checkout, phối hợp nền tảng | Phúc | Dữ liệu đến Datadog, đối chiếu được với tình huống đã biết |
| F04 | Runbook có bước đọc dữ liệu và kiểm tra phục hồi | Đội vận hành checkout | Trang | Cần thông tin F03; người khác đọc và dùng được các bước |
| F05 | Quyết định duy trì hoặc gỡ biện pháp tạm | Đội chịu trách nhiệm runtime | Nam | Có dữ liệu về khả năng vận hành bền vững và kết quả xác minh |

Các mã chỉ phục vụ ví dụ; dùng ID thực của công cụ quản lý công việc khi áp dụng. Không phải đội nào hỗ trợ cũng cần được ghi như đồng sở hữu của mọi mục. Mỗi mục cần một đầu mối chốt kết quả và những nhóm phối hợp theo đúng phần việc.

### Không để phụ thuộc biến thành chờ đợi không có người quản lý

F02 phụ thuộc F01, nhưng Minh vẫn có thể chuẩn bị phạm vi và cách kiểm chứng khi có đủ dữ liệu phù hợp. F04 có thể ghi khung tài liệu trước rồi bổ sung đường đọc metric sau F03. Trạng thái phụ thuộc nên chỉ ra việc nào đang chặn và ai sẽ báo khi nó được gỡ.

Nếu F01 không xác nhận giả thuyết ban đầu, không triển khai F02 theo quán tính. Đội xem lại bằng chứng, chọn phương án mới và cập nhật mục tiêu. Việc ghi rõ phụ thuộc giữ được mối nối giữa kết luận điều tra và thay đổi được làm.

### Bàn giao sau khi incident resolved

Trước khi kết thúc giai đoạn phối hợp khẩn cấp, xác nhận:

```text
Mỗi follow-up có người/đội đã tiếp nhận.
Các việc còn chưa rõ đã có đầu ra điều tra và mốc xem lại.
Biện pháp tạm còn hiệu lực đã có owner và điểm quyết định tiếp.
Đường từ incident sang nơi theo dõi chính đã được đọc lại.
Người nhận biết tiêu chí hoàn tất và bằng chứng phải giữ.
```

Không cần mọi mục xong mới có thể kết thúc ảnh hưởng người dùng nếu tác động đã hết theo bằng chứng. Nhưng những việc còn mở phải tiếp tục tồn tại trong quy trình công việc của đội, thay vì chỉ nằm trong trí nhớ của người từng làm IC.

## 9. Duy trì một nhịp rà soát có quyết định

Một danh sách action item chỉ hữu ích nếu có người xem lại những mục chưa hoàn tất. Tổ chức một nhịp phù hợp với rủi ro và lượng công việc, tập trung vào quyết định thay vì chỉ đọc lần lượt status.

Với mỗi mục mở, hỏi:

- Người chính và đội chịu trách nhiệm còn đúng và đã tiếp nhận không?
- Có thay đổi hoặc kết quả kiểm tra nào từ lần cập nhật trước?
- Mốc tiếp theo có còn khả thi, và việc nào đang chặn?
- Rủi ro còn lại có khiến cần đổi ưu tiên hoặc biện pháp tạm không?
- Tiêu chí hoàn tất có cần làm rõ khi có dữ kiện mới không?

Ghi kết quả rà soát ở nơi theo dõi chính: tiếp tục với mốc mới, gỡ trở ngại, chuyển đội đã đồng ý nhận, chia phạm vi hoặc thay bằng một mục khác. Không chỉ ghi “đang xử lý” lặp lại khi chưa có bước tiếp theo.

Nếu người chính vắng hoặc chuyển đội, bàn giao nội dung, bằng chứng và mốc còn mở cho người nhận mới. Đổi assignee trên UI cần đi kèm tiếp nhận thực tế; nếu không, danh sách vẫn có tên nhưng công việc không có người giữ.

## 10. Đọc tiến độ cùng chất lượng và rủi ro còn lại

Một bảng hoặc dashboard theo dõi có thể giúp nhìn các mục đang mở theo đội, người chính, ưu tiên và mốc cần xử lý. Work Management Analytics là một nguồn dữ liệu để tổng hợp thống kê công việc trong dashboard hoặc notebook nếu tổ chức dùng Work Management. [View and Manage Work Items](https://docs.datadoghq.com/incident_response/work_management/view_and_manage/)

Bắt đầu từ những câu hỏi phục vụ quyết định:

| Góc nhìn | Quyết định được hỗ trợ |
|---|---|
| Mục chưa có người nhận | Ai cần triage hoặc tiếp nhận ngay? |
| Mục quá mốc hoặc lâu không có tiến triển | Rào cản nào cần gỡ hoặc ưu tiên nào cần đổi? |
| Việc đang dựa vào biện pháp tạm | Ai chịu trách nhiệm với rủi ro còn phơi nhiễm? |
| Công việc bị chặn theo đội/phụ thuộc | Cần phối hợp ở đâu để không chỉ dời hạn? |
| Mục hoàn tất có bằng chứng | Tiêu chí được đáp ứng thế nào, có thể kiểm tra lại không? |
| Cơ chế lỗi lặp lại qua nhiều incident | Các hành động cũ đã làm đủ, đúng mục tiêu và có hiệu lực chưa? |

Đừng chỉ tối ưu số task đóng. Chín mục sửa câu chữ và một mục kỹ thuật lớn chưa xong không tương đương với việc đã giảm 90% rủi ro. Số lượng, tuổi công việc và completion rate là tín hiệu quản lý; cần đọc cùng nội dung và mức phơi nhiễm.

### Phân biệt hoàn tất, thay thế và quyết định không thực hiện

Không phải đề xuất nào cũng cần được triển khai. Có thể sau điều tra, nó không còn phù hợp; hoặc một thay đổi lớn hơn đã đáp ứng cùng mục tiêu. Ghi kết quả theo đúng bản chất:

- Hoàn tất: có bằng chứng đạt tiêu chí đã thống nhất.
- Được thay thế hoặc trùng: dẫn tới mục đang giữ trách nhiệm và chỉ ra phần mục tiêu được bao phủ.
- Quyết định không thực hiện hoặc hoãn: ghi lý do, người quyết định, rủi ro còn lại và mốc xem lại nếu cần.

Các nhãn trên mô tả kết quả quản lý công việc, không phải bộ status native mới của follow-up. Biểu diễn chúng bằng nội dung và trạng thái phù hợp với công cụ đang dùng. Tránh làm báo cáo khiến một việc không triển khai được hiểu thành một cải tiến đã có hiệu lực.

### Kiểm tra tác dụng sau khi đã đóng

Bằng chứng kỹ thuật lúc đóng việc cho biết thay đổi đã đạt tiêu chí trong phạm vi được kiểm tra. Dữ liệu vận hành về sau giúp biết điều đó có tiếp tục hữu ích hay không. Ví dụ metric mới có còn được phát đúng sau rollout, runbook có được tìm thấy khi cần và cơ chế lỗi có còn xuất hiện trong những tình huống tương tự.

Không có incident lặp lại trong một thời gian ngắn chưa tự chứng minh việc sửa thành công; có thể điều kiện gây lỗi chưa xuất hiện. Ngược lại, một sự cố tương tự xảy ra không có nghĩa mọi hành động trước đó vô ích: có thể phạm vi ảnh hưởng hoặc thời gian phát hiện đã giảm. So sánh bằng bằng chứng và cơ chế lỗi, thay vì chỉ đếm tên incident.

Khi phát hiện hành động chưa có hiệu quả như mong muốn, liên kết dữ kiện mới với việc cũ và mở công việc cần thiết theo quy trình. Mục tiêu là học và điều chỉnh hệ thống, không giữ trạng thái Done bằng cách bỏ qua bằng chứng mới.

## 11. Những điểm dễ làm công việc sau sự cố bị bỏ quên

| Cách làm | Vì sao không đủ | Cách giữ trách nhiệm rõ hơn |
|---|---|---|
| Chỉ ghi trong đoạn cuối postmortem | Không nằm trong hàng đợi mà đội dùng hằng ngày | Tạo mục theo dõi có ID và liên kết hai chiều |
| Gán cho “mọi người” | Không có đầu mối trả kết quả | Chọn đội chịu trách nhiệm và người chính đã nhận |
| Tất cả cùng ưu tiên cao nhất | Không có cơ sở chọn việc làm trước | Ghi lý do và thứ tự theo rủi ro, phụ thuộc |
| Tiêu đề chỉ nói “cải thiện”, “xem lại” | Không biết kết quả nào là đủ | Viết đầu ra và cách xác minh cụ thể |
| Đóng khi PR merge | Có thể chưa tới môi trường hoặc chưa có hiệu lực | Đối chiếu với mục tiêu và bằng chứng triển khai/kiểm chứng |
| Hai công cụ có trạng thái khác nhau | Không rõ đâu là tiến độ hiện hành | Chọn nguồn chính và kiểm tra mapping/hướng đồng bộ |
| Chỉ dời hạn mỗi lần rà soát | Che mất trở ngại hoặc thay đổi ưu tiên | Ghi quyết định, owner gỡ chặn và mốc tiếp theo |
| Sửa người thay vì sửa cơ chế | Khó bảo đảm lần sau hệ thống an toàn hơn | Nhắm vào thiết kế, khả năng phát hiện và quy trình có thể thực hiện |

Những hành động rõ và có bằng chứng giúp kết quả học từ incident đi vào hệ thống. Chủ sở hữu không chỉ là tên trên bản ghi: đội phải tiếp nhận phạm vi, người chính phải giữ bước tiếp theo và người kiểm chứng phải đọc được kết quả.

Khi bàn giao hồ sơ sau sự cố, người nhận cần tìm được mỗi mục tiêu ở đâu, ai đang giữ việc, điều gì còn chặn và bằng chứng nào sẽ đủ để đóng. Chuỗi từ incident tới hành động, từ hành động tới đội và từ thay đổi tới kết quả quan sát được là nền tảng để cải thiện độ tin cậy qua từng sự cố.