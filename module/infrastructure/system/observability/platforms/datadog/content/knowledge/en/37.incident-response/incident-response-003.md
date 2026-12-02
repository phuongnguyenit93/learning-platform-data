# Phân công Incident Commander và người xử lý

Trong một sự cố, thêm nhiều người vào cùng cuộc gọi chưa bảo đảm công việc được phối hợp. Hai kỹ sư có thể cùng kiểm tra một giả thuyết, người khác đổi cấu hình mà không ai biết, còn người nhận trách nhiệm cập nhật lại đang bận sửa lỗi. Việc phân công cần làm rõ ai giữ bức tranh tổng thể, ai thực hiện từng việc và khi nào kết quả được đưa trở lại ngữ cảnh chung.

**Incident Commander (IC)** điều phối quá trình ứng phó. **Người xử lý** thực hiện công việc điều tra hoặc giảm ảnh hưởng đã được giao. Một người có thể kiêm vai trò khi sự cố nhỏ, nhưng trách nhiệm của hai vai trò vẫn cần được phân biệt.

Trong Datadog, Incident Management có responder role mặc định `Incident Commander` và `Responder`, đồng thời hỗ trợ các role tùy chỉnh. Role này diễn đạt trách nhiệm trong incident, không phải quyền RBAC của người dùng. [Responder Roles](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/responder_roles/)

Bài dùng tình huống minh họa: `checkout-api` ở `env:prod` có độ trễ và tỷ lệ thất bại tăng. Tên người, nhiệm vụ và thời gian trong ví dụ dùng để giải thích cách phân công, không phải một sự cố đang diễn ra.

## 1. IC giữ hướng ứng phó, người xử lý tạo bằng chứng và kết quả

| Trách nhiệm | Incident Commander | Người xử lý kỹ thuật |
|---|---|---|
| Phạm vi chú ý | Ảnh hưởng, ưu tiên, nhân lực, tiến độ và phối hợp chung | Một nhiệm vụ hoặc một nhánh điều tra cụ thể |
| Câu hỏi chính | Việc nào cần làm tiếp, ai làm và có đang giảm ảnh hưởng không? | Dữ liệu nói gì, giả thuyết nào được kiểm tra và hành động cho kết quả gì? |
| Đầu ra | Phân công rõ, quyết định có căn cứ, cập nhật trạng thái và bàn giao | Phát hiện, hành động đã thực hiện, kết quả kiểm chứng và phần còn chưa biết |
| Cách làm việc với người khác | Kết nối các nhánh, giải quyết xung đột và yêu cầu hỗ trợ | Báo tiến độ, rào cản và thay đổi dự kiến trong phạm vi được giao |
| Điều không tự được suy ra | Có chức danh IC không nghĩa là giỏi nhất mọi công nghệ | Có quyền truy cập không nghĩa là tự thực hiện mọi thay đổi ngoài phối hợp |

Google SRE mô tả mô hình phân vai với IC điều phối, Operations Lead tập trung hoạt động kỹ thuật và Communications Lead phụ trách thông tin. Các vai trò có thể được điều chỉnh theo quy mô sự cố. Đây là mô hình tham khảo; trong Datadog, tên role bổ sung cần được tổ chức định nghĩa nếu muốn dùng. [Incident Response](https://sre.google/workbook/incident-response/)

### Vì sao người hiểu hệ thống nhất không luôn nên làm IC?

Một chuyên gia đang phân tích trace phức tạp cần tập trung vào dữ liệu, code và dependency. Nếu người đó đồng thời phải điều phối mọi nhánh, trả lời câu hỏi của stakeholder và theo dõi việc ai đang đổi cấu hình, họ dễ bỏ lỡ một trong các trách nhiệm.

Có thể để chuyên gia làm người xử lý hoặc dẫn dắt nhánh kỹ thuật, còn IC giữ trạng thái chung và gỡ rào cản. IC vẫn cần hiểu đủ tình hình để hỏi đúng câu, nhận ra thiếu bằng chứng và ưu tiên nguồn lực; họ không cần tự thực hiện mọi bước debug.

Trong team nhỏ, IC có thể tạm kiêm xử lý. Khi độ phức tạp tăng, cần chủ động tách vai trò thay vì để người kiêm nhiệm âm thầm quá tải. Các dấu hiệu gồm nhiều nhánh điều tra song song, thông tin cập nhật bị bỏ trống, hành động không được ghi lại hoặc quyết định chờ một người đang bận thao tác.

## 2. Chọn và xác nhận IC ngay khi tổ chức ứng phó

Khi khai báo incident, xác định người đang điều phối theo quy trình trực của tổ chức. Người tạo bản ghi có thể đảm nhiệm ban đầu, nhưng cần kiểm tra field Incident Commander và thông báo rõ ai đang giữ vai trò; không để mọi người tự suy ra từ người nói nhiều nhất trong cuộc gọi.

Một IC phù hợp trong tình huống cụ thể nên:

- Có mặt và đủ khả năng theo dõi diễn biến hiện tại.
- Biết cách dùng quy trình incident, tìm owner và gọi hỗ trợ phù hợp.
- Có thể giao việc, yêu cầu kết quả và ghi quyết định rõ ràng.
- Hiểu tác động tới người dùng để giữ ưu tiên giảm ảnh hưởng.
- Biết khi nào cần chuyển vai trò hoặc bổ sung người điều phối.

Không cần đợi một quản lý cấp cao hoặc chuyên gia duy nhất trước khi bắt đầu phối hợp. Một IC ban đầu có thể tổ chức các bước đầu rồi bàn giao cho người phù hợp hơn khi người đó đã sẵn sàng.

### Xác nhận vai trò là một trao đổi có kết thúc

Một lời phân công hoàn chỉnh có ba phần:

```text
Đề nghị: Hạnh giữ vai trò IC cho incident checkout production.
Tiếp nhận: Hạnh xác nhận đang điều phối từ 09:05.
Công bố: Bản ghi incident và kênh làm việc chung ghi Hạnh là IC hiện tại.
```

Tên xuất hiện trong field không chứng minh người đó đang sẵn sàng. Nếu người được chọn không phản hồi hoặc không thể nhận, tiếp tục theo escalation path của tổ chức và giữ rõ ai điều phối tạm thời. Đừng để mọi người ngừng phối hợp trong khi chờ một tên được gán trên UI.

Datadog có thể cập nhật Incident Commander khi quá trình điều tra tiến triển; hướng dẫn bắt đầu của sản phẩm cũng phân biệt người tạo incident ban đầu với người dẫn dắt điều tra thực tế. [Getting Started with Incident Management](https://docs.datadoghq.com/getting_started/incident_management/)

## 3. Phân vai theo nhu cầu, không theo số người tham dự

Với tình huống checkout đang ảnh hưởng người dùng, có thể phân chia như sau:

| Vai trò trong phương án minh họa | Người phụ trách | Phạm vi chính |
|---|---|---|
| Incident Commander | Hạnh | Giữ phạm vi tác động, ưu tiên, phân công và quyết định chung |
| Dẫn dắt xử lý kỹ thuật | Minh | Phối hợp các nhánh kỹ thuật và trình bày phương án giảm ảnh hưởng |
| Điều tra APM và trace | Linh | Đối chiếu latency/error theo resource, version và dependency |
| Điều tra hạ tầng và database | Phúc | Kiểm tra tài nguyên, connection pool và dữ liệu liên quan |
| Cập nhật thông tin | Trang | Soạn cập nhật theo dữ kiện đã xác nhận và giữ mốc cập nhật tiếp |

Chỉ `Incident Commander` và `Responder` là các role mặc định nêu ở đầu bài. Các nhãn dẫn dắt kỹ thuật, cập nhật thông tin hoặc người ghi chép là lựa chọn quy trình; cần tạo custom responder role tương ứng nếu muốn biểu diễn chúng trực tiếp trong Datadog.

Không cần đủ mọi vai trò ngay từ phút đầu. Một người có thể làm cả điều tra APM và hạ tầng nếu phạm vi nhỏ. Điều cần tránh là một trách nhiệm quan trọng không có ai nhận hoặc hai người đều nghĩ người kia đang làm.

### Tách owner của service khỏi owner của nhiệm vụ

Catalog có thể chỉ ra team sở hữu `checkout-api`, nhưng một task cụ thể vẫn cần người tiếp nhận. Giao “team checkout kiểm tra” chưa cho biết ai đang mở trace và khi nào có kết quả.

Tương tự, chuyên gia database hỗ trợ một incident không tự trở thành IC hoặc chủ sở hữu mọi việc liên quan. Ghi rõ phạm vi họ nhận, đầu ra cần cung cấp và điểm nối với nhánh xử lý chung.

## 4. Biểu diễn phân công trong Datadog

Trong incident thực tế, dùng bản ghi Incident Details làm nơi kiểm tra người điều phối và đội ứng phó. Mở **Response Team** để xem responder, thêm người cần tham gia và cập nhật role theo phương án đã thống nhất. Datadog cho phép chỉnh responder role từ tab này. [Incident Response Team](https://docs.datadoghq.com/incident_response/incident_management/investigate/response_team/)

Một trình tự thực hành:

1. Xác nhận đúng incident, service và environment đang được xử lý.
2. Kiểm tra IC hiện tại và xác nhận người đó đã nhận trách nhiệm.
3. Thêm các responder cần thiết theo chức năng, không chỉ theo danh sách người đang theo dõi.
4. Gán role phù hợp cho người dẫn dắt từng phần; ghi nhiệm vụ cụ thể trong ngữ cảnh làm việc chung.
5. Đọc lại Response Team và thông báo phân công để mọi người biết điểm liên hệ của từng nhánh.

Thêm responder là thao tác sản phẩm có tác động thông báo: tài liệu hiện nêu Datadog gửi email, cho responder xem incident riêng tư và có thể thêm họ vào Slack channel đã gắn với incident. Việc gán role và việc người đó xác nhận tiếp nhận vẫn cần được phân biệt. [Incident Response Team](https://docs.datadoghq.com/incident_response/incident_management/investigate/response_team/)

### Custom role cần có mô tả trách nhiệm

Ở **Incident Settings → Responder Roles**, có thể định nghĩa role bổ sung và chọn kiểu một người hoặc nhiều người cho mỗi incident. IC là role một người; tên và kiểu này không được đổi, dù mô tả có thể tùy chỉnh. [Responder Roles](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/responder_roles/)

Ví dụ mô tả custom role của tổ chức:

| Tên role minh họa | Kiểu dự kiến | Mô tả trách nhiệm |
|---|---|---|
| Operations Lead | Một người | Kết nối các nhánh kỹ thuật, nêu phương án, điều phối can thiệp và báo kết quả cho IC |
| Communications Lead | Một người | Duy trì cập nhật theo dữ kiện, theo dõi câu hỏi và mốc cập nhật tiếp |
| Technical Responder | Nhiều người | Thực hiện nhiệm vụ được tiếp nhận, báo phát hiện và ghi lại hành động |

Tên đẹp nhưng mô tả mơ hồ như “hỗ trợ incident” không giúp người mới biết phải làm gì. Mô tả nên nói đầu ra, phạm vi và điểm báo cáo. Với role một người, khi chuyển người cần bàn giao rõ để không có hai đầu mối cùng điều hành phần việc đó.

Các role trong Incident Management không thay quyền truy cập Datadog hoặc quyền thao tác production. Người mang role Operations Lead có thể vẫn cần quyền xem telemetry hoặc quyền thực thi theo cơ chế vận hành của tổ chức. Kiểm tra quyền riêng theo RBAC và hệ thống đích thay vì suy từ tên role. [Responder Roles](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/responder_roles/)

### Danh sách responder không phải bảng xác nhận đang làm việc

Datadog có thể thêm người vào response team khi họ cập nhật incident hoặc nhận thông báo qua cơ chế liên quan. Response Team ghi thời điểm tham gia và hoạt động gần nhất trên incident. Những mốc đó giúp đọc lịch sử nhưng không chứng minh người đó đang giữ một nhiệm vụ cụ thể lúc này. [Incident Response Team](https://docs.datadoghq.com/incident_response/incident_management/investigate/response_team/)

Vì vậy, IC cần nhìn cả role, nhiệm vụ đã nhận và cập nhật thực tế. Một người có thể đang theo dõi, vừa tư vấn hoặc đã kết thúc phần hỗ trợ, dù vẫn còn trong danh sách responder.

## 5. Giao nhiệm vụ bằng mục tiêu, phạm vi và đầu ra

Một câu “kiểm tra database” quá rộng. Người nhận có thể đi tìm query chậm trong khi IC cần biết liệu connection pool có đang làm request chờ hay không.

Một nhiệm vụ đủ rõ nên gồm:

```text
Người chính: <ai đã nhận>
Mục tiêu: <câu hỏi cần trả lời hoặc kết quả cần đạt>
Phạm vi: <service, env, vùng, version, khoảng thời gian>
Dữ liệu bắt đầu: <monitor, graph, log, trace hoặc runbook>
Giới hạn hành động: <điều tra hoặc can thiệp nào trong thẩm quyền>
Đầu ra: <bằng chứng hoặc kết quả sẽ báo>
Mốc cập nhật: <thời điểm hoặc điều kiện cần báo sớm>
```

Mẫu giao việc cho Linh:

```text
Linh kiểm tra nhánh APM của checkout-api, env:prod, vùng A.
So sánh thời gian 08:50–09:10 với khoảng trước khi suy giảm.
Mục tiêu: xác định endpoint/version nào tăng thời gian chờ và dependency liên quan.
Bắt đầu từ graph latency và các trace đại diện được gắn trong incident.
Đầu ra: resource bị ảnh hưởng, dữ kiện hỗ trợ, phần chưa đủ bằng chứng.
Cập nhật lúc 09:15 hoặc báo sớm nếu phát hiện tác động mở rộng.
Linh xác nhận đã nhận; việc thay cấu hình nằm ngoài nhiệm vụ điều tra này.
```

Mốc 09:15 chỉ minh họa nhịp trao đổi. Khi chọn mốc thực tế, dựa vào mức khẩn cấp, loại công việc và độ trễ dữ liệu; không áp một thời hạn duy nhất cho mọi phép kiểm tra.

### Một người chính giúp khép vòng trách nhiệm

Một nhiệm vụ có thể cần nhiều người hỗ trợ, nhưng nên rõ ai trả kết quả về IC hoặc lead kỹ thuật. Nếu chỉ gán một nhóm, IC khó biết cần hỏi ai khi hết mốc cập nhật.

Người nhận cũng cần nêu trở ngại ngay: thiếu quyền, query không có tag cần thiết, dữ liệu đến chậm hoặc phạm vi không đúng chuyên môn. Việc báo “chưa làm được vì thiếu dữ liệu X” có ích hơn im lặng đến lúc cả đội cho rằng đã có người kiểm tra.

Phân công không có nghĩa đóng khung mọi giả thuyết. Nếu phát hiện mới làm nhiệm vụ không còn phù hợp, người xử lý đề xuất thay phạm vi và ghi lại quyết định, thay vì âm thầm chuyển sang một việc khác rồi để phần ban đầu không ai làm.

## 6. Tổ chức điều tra song song mà không làm mất trạng thái chung

Có thể tách các câu hỏi độc lập cho nhiều người:

| Nhánh | Câu hỏi minh họa | Bằng chứng mong đợi |
|---|---|---|
| APM | Endpoint hoặc version nào góp phần lớn vào lỗi và độ trễ? | Graph có scope, resource, trace đại diện và mẫu số |
| Logs | Có mẫu lỗi tương ứng trong thời điểm suy giảm không? | Query, time range, loại lỗi và sự liên kết với trace |
| Hạ tầng | Tài nguyên hoặc giới hạn nào đang gây áp lực? | Metric đúng workload và diễn biến trước/sau |
| Dependency | Lỗi đến từ phía gọi, phía được gọi hay kết nối giữa hai bên? | So sánh dữ liệu của hai phía và giới hạn quan sát |
| Thay đổi | Deployment hoặc cấu hình nào trùng thời điểm? | Mốc thay đổi và version thực sự nhận traffic |

Bằng chứng cần cùng nói về đúng `service`, `env`, vùng và thời gian. Nếu nhánh APM xem prod còn nhánh logs xem staging, các kết luận có thể trông mâu thuẫn chỉ vì phạm vi khác nhau.

Người xử lý nên báo theo mẫu ngắn:

```text
Đã quan sát: <dữ kiện, scope và thời gian>.
Giả thuyết: <điều đang được kiểm tra>.
Đã loại trừ trong phạm vi này: <nếu đủ bằng chứng>.
Bước tiếp theo: <việc sẽ làm>.
Cần hỗ trợ: <quyền, người hoặc dữ liệu>.
```

Tách dữ kiện khỏi giả thuyết giúp IC tránh ghép nhiều suy đoán thành một nguyên nhân đã xác nhận. Không thấy một lỗi trong tập trace được giữ lại cũng không chứng minh nó chưa từng xảy ra; ghi giới hạn sampling hoặc phạm vi thu thập khi có liên quan.

### Điều phối các can thiệp có thể ảnh hưởng lẫn nhau

Các nhánh đọc dữ liệu có thể chạy song song. Các can thiệp vào cùng tài nguyên cần được phối hợp để kết quả còn có thể giải thích. Nếu vừa đổi connection pool, vừa rollback và vừa tăng replica mà không ghi thời điểm, đội khó biết biện pháp nào giúp giảm ảnh hưởng hoặc gây tác dụng phụ.

Một cách làm là người xử lý nêu mục tiêu, phạm vi, điều kiện quay lui và tín hiệu kiểm chứng trước can thiệp; lead kỹ thuật điều phối các hành động liên quan, còn IC cân đối ưu tiên và ảnh hưởng chung. Phạm vi tự chủ và các bước chấp thuận cụ thể vẫn theo quy trình vận hành của tổ chức, không được suy ra chỉ từ tên role.

## 7. Giữ nhịp điều phối và gọi thêm hỗ trợ khi cần

IC cần có một chỗ nhìn được trạng thái hiện tại mà không phải nhớ toàn bộ cuộc trò chuyện. Có thể dùng incident record và một bảng phân công ngắn trong ngữ cảnh chung:

| Việc | Người chính | Trạng thái | Mốc cập nhật | Kết quả hoặc trở ngại |
|---|---|---|---|---|
| Xác định endpoint/version bị ảnh hưởng | Linh | Đang làm | 09:15 | Đã có trace đại diện, đang đối chiếu mẫu số |
| Kiểm tra pool và database | Phúc | Đang làm | 09:15 | Cần thêm quyền xem metric database |
| Chuẩn bị phương án giảm ảnh hưởng | Minh | Chờ dữ kiện | Sau cập nhật hai nhánh | Chưa can thiệp |
| Soạn cập nhật phạm vi người dùng | Trang | Đang làm | 09:12 | Chờ xác nhận vùng ngoài A có ảnh hưởng không |

Bảng này là mẫu điều phối, không phải schema dữ liệu của Datadog. Nên liên kết nó với incident, để người mới tham gia biết đâu là trạng thái làm việc có hiệu lực.

Ở mỗi mốc, IC tập trung vào những câu hỏi quyết định:

- Ảnh hưởng đã thay đổi thế nào và có cần đổi ưu tiên không?
- Nhiệm vụ nào đã có kết quả đủ để chọn hành động?
- Việc nào bị chặn và ai có thể gỡ chặn?
- Có nhánh trùng lặp hoặc giả thuyết không còn đáng theo không?
- Mốc kiểm chứng hoặc cập nhật tiếp là khi nào?

Không cần yêu cầu mọi người đọc toàn bộ log trong cuộc gọi chung. Người xử lý có thể ghi dữ liệu chi tiết vào chỗ liên quan, rồi báo kết luận đúng mức và liên kết bằng chứng. Người cập nhật thông tin dùng những dữ kiện đã xác nhận để giảm việc nhiều người hỏi cùng một câu trong các kênh khác nhau.

### Nhận ra khi cần thêm người

Gọi thêm hỗ trợ dựa trên nhiệm vụ đang thiếu, chẳng hạn cần chuyên gia database để đọc contention hoặc người có quyền triển khai biện pháp đã chọn. Nêu rõ incident ID, phạm vi ảnh hưởng, phần đã kiểm tra và công việc muốn họ tiếp nhận.

Một lời mời “vào xem giúp” không nói rõ kỳ vọng. Người mới có thể bắt đầu debug lại từ đầu, trong khi đội chỉ cần họ xác minh một giả thuyết. Cung cấp một bản cập nhật ngắn và phân công trước khi họ mở thêm nhánh điều tra.

Nếu người được gọi chưa có mặt, IC cần ghi người thay thế hoặc bước escalation tiếp. Một tên có trong danh sách thông báo không thể được dùng làm bằng chứng công việc đã có owner.

### Giữ thông tin kỹ thuật và thông tin tác động có cùng căn cứ

Trong ví dụ, nhánh trace thấy latency ở dependency tăng nhưng chưa xác nhận nguyên nhân. Cập nhật chung nên nói “đang điều tra thời gian chờ dependency” thay vì “database đã gây sự cố”. Nếu người cập nhật phát biểu chắc hơn bằng chứng, các quyết định và thông tin cho người dùng có thể đi lệch.

IC có thể giao phần soạn cập nhật, nhưng vẫn cần thống nhất phạm vi tác động và các điều đã xác nhận. Mốc cập nhật không phải lời hứa thời gian phục hồi nếu chưa có cơ sở. Khi chưa có kết luận mới, vẫn có thể báo việc đang làm, điều chưa biết và thời điểm xem lại.

## 8. Bàn giao IC bằng xác nhận và bản trạng thái đủ dùng

Đổi ca, mệt mỏi, chuyển sang xử lý chuyên sâu hoặc cần người điều phối khác đều có thể là lý do bàn giao IC. Việc bàn giao cần có người nhận rõ ràng và được công bố cho đội.

Google SRE nhấn mạnh bàn giao trực tiếp, có xác nhận của người nhận và thông báo cho những người đang tham gia để luôn rõ ai đang điều phối. [Managing Incidents](https://sre.google/sre-book/managing-incidents/)

Một trình tự bàn giao có thể áp dụng:

1. IC hiện tại xác định người nhận đang sẵn sàng và trao đổi trạng thái.
2. Hai người đi qua phạm vi tác động, quyết định đã có và nhiệm vụ còn mở.
3. Người nhận xác nhận hiểu và tiếp nhận trách nhiệm từ một mốc cụ thể.
4. Cập nhật Incident Commander trong Datadog để phản ánh người hiện tại.
5. Ghi mốc bàn giao và thông báo phân công mới trong ngữ cảnh chung.

Trong quá trình chuyển giao, ghi rõ ai vẫn đang điều phối. Không để một khoảng trống mà người cũ nghĩ đã giao xong còn người mới cho rằng chỉ đang nghe để chuẩn bị.

### Nội dung bàn giao tối thiểu

```text
Incident: <ID và URL>
IC hiện tại: <người đang điều phối>
IC tiếp nhận: <người đã xác nhận>
Hiệu lực từ: <mốc thời gian và múi giờ>

Ảnh hưởng hiện tại:
- Service/env/vùng/hành trình đã xác nhận
- Điều chưa biết về phạm vi

Dữ kiện và giả thuyết:
- Bằng chứng quan trọng và giới hạn quan sát
- Giả thuyết đã kiểm tra, kết quả và hướng còn mở

Hành động:
- Can thiệp đã thực hiện và thời điểm
- Kết quả kiểm chứng
- Điều kiện quay lui hoặc thay đổi tạm thời cần theo dõi

Phân công:
- Mỗi việc còn mở, người chính và mốc cập nhật
- Người hỗ trợ đang chờ hoặc trở ngại quyền truy cập

Thông tin:
- Cập nhật gần nhất, người phụ trách và mốc tiếp theo
- Quyết định tiếp theo cần đưa ra
```

Mẫu trên là tài liệu nội dung, không phải payload Incident API. Mốc hiệu lực giúp người đọc hiểu diễn biến sau này, đặc biệt khi IC cũ vẫn ở lại làm responder hoặc hỗ trợ kỹ thuật.

Người nhận nên nhắc lại ưu tiên và việc cần quyết định tiếp để phát hiện thiếu ngữ cảnh. Một xác nhận “đã xem” chưa đủ nếu bản bàn giao không nói rõ backlog đang ảnh hưởng người dùng hoặc một can thiệp tạm thời chưa được kiểm chứng.

### Bàn giao nhiệm vụ kỹ thuật cũng cần khép vòng

Nếu Linh chuyển việc điều tra APM cho Nam, cần giao cả query, resource/version đang xem, các trace liên quan, kết quả đã có và giả thuyết còn mở. Nam xác nhận nhận việc, rồi bảng phân công được cập nhật. IC không nên tiếp tục chờ báo cáo từ Linh theo bản phân công cũ.

Nếu một người đổi từ IC sang dẫn dắt kỹ thuật, cập nhật cả hai trách nhiệm. Kinh nghiệm của họ vẫn hữu ích, nhưng đội phải biết quyết định điều phối hiện đi qua ai để tránh hai luồng chỉ đạo song song.

## 9. Ví dụ vận hành với phân công và kết quả rõ ràng

Giả sử lúc 09:00, checkout production vùng A có số lần gửi đơn lỗi và độ trễ tăng. Hạnh đang trực và tổ chức ứng phó ban đầu.

**09:03 — Xác nhận IC và phạm vi.** Hạnh nhận vai IC, ghi phạm vi đã biết là `checkout-api`, `env:prod`, vùng A. Ảnh hưởng ở vùng khác chưa xác nhận. Bản ghi incident có signal ban đầu và đường tới dashboard cần dùng.

**09:05 — Chia công việc.** Linh nhận điều tra APM theo endpoint/version; Phúc nhận kiểm tra database và pool; Minh tổng hợp phương án kỹ thuật; Trang giữ cập nhật thông tin. Mỗi người xác nhận nhiệm vụ và mốc báo lại. Chưa có quyết định thay cấu hình.

**09:12 — Gỡ rào cản.** Phúc không đọc được một bộ metric database. Hạnh gọi người có dữ liệu cần thiết để hỗ trợ phần này, thay vì để Phúc tiếp tục chờ mà không ai biết. Linh báo bản mới có tỷ lệ lỗi cao hơn trên một endpoint, nhưng mẫu traffic chưa đủ để kết luận nguyên nhân.

**09:15 — Chọn bước giảm ảnh hưởng.** Minh trình bày phương án cùng phạm vi, rủi ro và tín hiệu kiểm chứng. Đội thực hiện theo runbook và quyền vận hành của tổ chức; người thao tác ghi thời điểm và kết quả. Trang cập nhật điều đã biết, không biến giả thuyết version mới thành kết luận đã chứng minh.

**09:20 — Kiểm tra độc lập kết quả.** Linh đọc lại dữ liệu endpoint và người phụ trách ảnh hưởng kiểm tra kết quả người dùng. Monitor giảm không phải bằng chứng duy nhất: đội còn xem phần công việc đang chờ và phạm vi ngoài vùng A.

**09:30 — Chuyển IC.** Hạnh cần tập trung xử lý một phần chuyên sâu. Nam nhận bản trạng thái, xác nhận làm IC từ 09:30; field IC và bảng phân công được cập nhật. Hạnh tiếp tục làm responder với một nhiệm vụ cụ thể, không duy trì một luồng điều phối thứ hai.

**Sau khi hết ảnh hưởng — Giữ owner cho việc còn lại.** Phần điều tra và cải tiến chưa hoàn tất có người nhận riêng. Người điều phối có thể giảm số responder đang cần tham gia, nhưng vẫn giữ rõ ai xác nhận hoàn tất điều tra và ai theo dõi các hành động dài hạn.

Điểm quan trọng trong ví dụ là mỗi lần giao hoặc đổi việc đều có tiếp nhận và trạng thái được cập nhật. Datadog cung cấp nơi biểu diễn vai trò và bằng chứng; sự rõ ràng còn đến từ cách đội xác nhận trách nhiệm thực tế.

## 10. Chuyển việc còn lại sang chủ sở hữu cụ thể

Sau khi giảm ảnh hưởng, đội thường phát hiện thêm việc cần làm: bổ sung metric, sửa log thiếu tag, cải thiện runbook hoặc khắc phục nguyên nhân sâu hơn. Không để mọi việc mặc nhiên thuộc IC chỉ vì người đó đã điều phối incident.

Với mỗi việc còn lại, ghi một người chính, đầu ra kiểm chứng được, mức ưu tiên và mốc xem lại hoặc hạn hoàn thành phù hợp. “Cải thiện observability” quá rộng; “thêm dữ liệu thời gian chờ pool cho checkout và chứng minh có thể đối chiếu với trace trong tình huống đã biết” giúp người nhận hiểu kết quả cần đạt hơn.

Datadog hỗ trợ follow-up gắn với incident và có thể ghi nhận chúng ngay trong quá trình ứng phó, trước khi incident kết thúc. Chúng phù hợp để giữ những công việc cần xử lý sau khi đã phục hồi thay vì làm phân tán ưu tiên khẩn cấp. [Incident Follow-ups](https://docs.datadoghq.com/incident_response/incident_management/post_incident/follow-ups/)

Một phần bàn giao cuối có thể là:

| Việc còn lại | Người chính | Kết quả cần đạt | Điểm theo dõi |
|---|---|---|---|
| Hoàn thiện dữ kiện nguyên nhân | Linh | Tài liệu nối dữ liệu lỗi, thời gian và hành vi liên quan, ghi phần chưa chắc chắn | Hồ sơ điều tra hoặc postmortem được liên kết |
| Sửa giới hạn kỹ thuật | Phúc | Thay đổi và cách kiểm chứng theo kế hoạch được thống nhất | Follow-up của incident |
| Cập nhật runbook | Minh | Bước phát hiện, giảm ảnh hưởng và điều kiện dừng có thể dùng lại | Follow-up có tài liệu đích |
| Rà soát phân công | Nam | Làm rõ khoảng chờ do thiếu owner hoặc quyền để cải thiện quy trình | Hành động cải tiến có người nhận |

Không gán trách nhiệm sửa mọi nguyên nhân cho người thực hiện thay đổi gần nhất. Phân công theo năng lực, thẩm quyền và phạm vi công việc đã được xác định. Việc tìm nguyên nhân cần dựa vào bằng chứng hệ thống, không dựa vào tên người đang giữ role.

## 11. Nhận biết những khoảng trống trách nhiệm thường gặp

| Hiện tượng | Khoảng trống | Cách làm rõ |
|---|---|---|
| Nhiều người cùng hỏi “ai đang điều phối?” | IC chưa được công bố hoặc chuyển giao không rõ | Xác nhận người hiện tại, cập nhật bản ghi và mốc hiệu lực |
| IC không trả lời được tình trạng chung | Đang bị cuốn vào một nhánh kỹ thuật | Tách vai xử lý hoặc chuyển IC với bàn giao đầy đủ |
| Nhiệm vụ được gán cho một team nhưng không có kết quả | Chưa có người chính tiếp nhận | Chỉ định người nhận và mốc báo lại |
| Hai người cùng đổi một cấu hình | Can thiệp thiếu điểm phối hợp | Dừng các thay đổi xung đột, ghi trạng thái hiện tại và thống nhất đường thực hiện |
| Người được gán role thiếu quyền cần thiết | Nhầm trách nhiệm với quyền thực thi | Gỡ chặn theo cơ chế quyền của tổ chức hoặc phân công người đủ khả năng |
| Thấy nhiều responder nên nghĩ đã có đủ người làm | Danh sách tham gia bị hiểu như danh sách nhiệm vụ | Đối chiếu từng việc mở với người chính và cập nhật thực tế |
| Người mới điều tra lại từ đầu | Thiếu bản trạng thái hoặc phạm vi nhiệm vụ | Cung cấp bằng chứng đã có, hướng còn mở và kết quả mong đợi |
| Kết thúc ca nhưng việc vẫn ghi tên người cũ | Bàn giao chưa khép vòng | Người nhận xác nhận, cập nhật role/nhiệm vụ và thông báo thay đổi |

Các vấn đề này không được giải quyết chỉ bằng cách thêm nhiều custom role. Role giúp nhóm trách nhiệm; từng nhiệm vụ vẫn cần phạm vi và kết quả. Một bộ role nhỏ nhưng được sử dụng rõ ràng có thể hữu ích hơn một danh sách dài mà người tham gia không hiểu.

Khi rà soát cách làm của đội, lấy một nhiệm vụ từ đầu đến cuối: ai giao, ai nhận, dữ liệu nào được dùng, hành động nào được thực hiện, ai đọc kết quả và trách nhiệm được chuyển ra sao. Nếu chuỗi đó bị đứt, sửa điểm tiếp nhận hoặc bàn giao cụ thể.

Trước khi rời một đợt ứng phó, người điều phối cần để lại trạng thái mà người tiếp theo dùng được: IC hiện tại, phạm vi tác động, việc đang làm, người chính, mốc cập nhật và các can thiệp chưa hoàn tất. Phân công tốt giúp metrics, logs và traces được chuyển thành quyết định có người chịu trách nhiệm, thay vì chỉ thành nhiều nhánh điều tra cùng lúc.