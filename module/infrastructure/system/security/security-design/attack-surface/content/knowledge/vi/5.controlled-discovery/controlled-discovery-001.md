# Passive discovery

Passive discovery (khám phá thụ động) là cách tìm hiểu tài sản, điểm truy cập và quan hệ giữa các thành phần bằng cách thu thập, phân tích dữ liệu đã tồn tại mà không chủ động gửi probe hoặc tạo kết nối kiểm tra tới mục tiêu. Nguồn dữ liệu có thể là log DNS, firewall, proxy, flow mạng, API gateway, nền tảng cloud, hệ thống quản lý cấu hình, kho mã, chứng chỉ số và các nguồn thông tin công khai.

Trong quản trị attack surface, passive discovery giúp xây dựng bức tranh ban đầu về những gì đang hiện diện và cách các thành phần giao tiếp. Phương pháp này hữu ích khi cần hạn chế tác động tới production, thiết bị nhạy cảm hoặc hệ thống của bên thứ ba. Nó cũng có thể phát hiện tài sản chỉ hoạt động theo thời điểm, tên miền phụ ít được biết đến hoặc kết nối không xuất hiện trong tài liệu kiến trúc.

Dữ liệu thụ động phản ánh những gì một nguồn đã quan sát hoặc ghi nhận trong một khoảng thời gian. Nó không tự chứng minh rằng tài sản còn hoạt động, thuộc quyền quản lý của tổ chức hay có thể truy cập từ một vị trí cụ thể ở hiện tại. Vì vậy, kết quả cần có nguồn gốc, thời điểm, mức độ tin cậy và bước xác minh tiếp theo.

## 1. Passive discovery trong quy trình discovery có kiểm soát

Discovery có kiểm soát là quá trình tìm hiểu tài sản và điểm vào trong phạm vi được xác định, có người chịu trách nhiệm và có giới hạn tác động. Passive discovery là một phần của quy trình đó. Nó thu thập bằng chứng từ hoạt động và dữ liệu sẵn có trước khi quyết định có cần xác minh sâu hơn hay không.

Passive discovery thường phù hợp để:

- Lập danh sách ban đầu về domain, subdomain, hostname, địa chỉ IP và dịch vụ đã được quan sát.
- Tìm tài sản chưa có trong CMDB hoặc service catalog.
- Nhận biết các kết nối giữa workload, ứng dụng, API, cơ sở dữ liệu và dịch vụ bên ngoài.
- Theo dõi thay đổi theo thời gian mà không tạo thêm lưu lượng kiểm tra.
- Tìm dấu hiệu tài sản cũ, endpoint tồn dư hoặc cấu hình có thể làm lộ thông tin.
- Chuẩn bị phạm vi và ưu tiên cho hoạt động xác minh tiếp theo.

Passive discovery không thay thế việc xác minh cấu hình hoặc kiểm thử bảo mật. Ví dụ, một bản ghi DNS cho biết tên miền đã từng trỏ tới địa chỉ nào, nhưng không chứng minh máy chủ hiện tại đang phục vụ ứng dụng nào. Một flow log cho thấy hai workload đã giao tiếp, nhưng không giải thích đầy đủ mục đích nghiệp vụ hoặc quyền được sử dụng.

Có thể hình dung quy trình theo chuỗi:

1. Xác định phạm vi tài sản và nguồn dữ liệu được phép sử dụng.
2. Thu thập dữ liệu thụ động từ các nguồn có sẵn.
3. Chuẩn hóa và liên kết các quan sát thành hồ sơ tài sản.
4. Đánh giá độ tin cậy, độ mới và mức độ quan trọng.
5. Đối chiếu với inventory và kiến trúc đã khai báo.
6. Giao phát hiện cho owner để xác minh hoặc xử lý.
7. Chỉ chuyển sang hoạt động chủ động khi có phạm vi và phê duyệt phù hợp.

## 2. Nguồn dữ liệu cho khám phá thụ động

Mỗi nguồn có góc nhìn và giới hạn riêng. Kết hợp nhiều nguồn sẽ giảm điểm mù, nhưng không nên mặc định rằng nhiều bản ghi giống nhau luôn là nhiều bằng chứng độc lập. Chúng có thể cùng lấy dữ liệu từ một nguồn gốc.

| Nguồn | Dữ liệu có thể thu thập | Giá trị đối với attack surface |
|---|---|---|
| DNS resolver và DNS query log | Tên miền được truy vấn, thời gian, client, câu trả lời | Nhận diện hostname, phụ thuộc và dịch vụ được sử dụng |
| Passive DNS | Lịch sử ánh xạ domain với IP và thời gian quan sát | Tìm thay đổi hạ tầng, domain cũ và quan hệ lịch sử |
| Certificate Transparency | Tên miền xuất hiện trong chứng chỉ công khai, issuer, thời điểm | Phát hiện subdomain và hostname có thể chưa được catalog |
| DNS zone và DNS management | A/AAAA, CNAME, MX, NS, TXT và thời hạn | Hiểu tên miền do tổ chức quản lý và dịch vụ liên quan |
| Firewall, NetFlow, VPC Flow Logs | Nguồn, đích, port, protocol, byte, thời gian | Xác định luồng giao tiếp và tài sản có hoạt động |
| Proxy, CDN, WAF và load balancer log | Host, path, method, client, response, rule | Nhận diện ứng dụng, API và điểm truy cập đã được gọi |
| API gateway và service mesh telemetry | Route, service, identity, request, dependency | Liên kết API với backend và workload |
| Cloud inventory và audit log | Resource ID, account, region, tag, sự kiện tạo/sửa/xóa | Nhận diện tài nguyên cloud và lịch sử thay đổi |
| EDR, endpoint và hệ thống quản lý thiết bị | Hostname, agent, OS, process metadata, trạng thái | Bổ sung tài sản endpoint và máy chủ |
| CMDB và service catalog | Owner, môi trường, mục đích, quan hệ dịch vụ | Cung cấp ngữ cảnh nghiệp vụ và trách nhiệm |
| Kho mã và pipeline | Domain, endpoint, cấu hình, dependency, artifact | Phát hiện giao diện được khai báo và thành phần triển khai |
| Nguồn công khai | Website, tài liệu, hồ sơ chứng chỉ, repository công khai | Tìm dấu vết công khai liên quan tới tổ chức và tài sản |

### 2.1. DNS và passive DNS

DNS là nguồn quan trọng để nhận diện tên miền và quan hệ giữa hostname với hạ tầng. DNS query log nội bộ có thể cho biết workload nào truy vấn một tên miền, tần suất và thời điểm. Dữ liệu zone cho biết bản ghi được cấu hình trong vùng DNS mà tổ chức quản lý. Passive DNS cung cấp lịch sử quan sát từ các điểm thu thập bên ngoài.

Cần phân biệt các loại bản ghi:

- **A và AAAA:** ánh xạ hostname tới địa chỉ IPv4 hoặc IPv6.
- **CNAME:** bí danh trỏ tới hostname khác, có thể tiết lộ nhà cung cấp hoặc dịch vụ trung gian.
- **MX:** máy chủ nhận thư cho domain.
- **NS:** máy chủ có thẩm quyền cho vùng DNS.
- **TXT:** có thể chứa thông tin xác minh domain hoặc chính sách email.
- **SRV:** mô tả vị trí dịch vụ theo tên, giao thức và cổng.

Bản ghi DNS không chứng minh rằng dịch vụ đích còn hoạt động. Một IP có thể được dùng chung bởi nhiều tenant; một CNAME có thể trỏ tới dịch vụ cloud đã thay đổi; một bản ghi cũ có thể còn tồn tại dù ứng dụng đã bị xóa. Cần ghi thời điểm quan sát và xác minh quan hệ sở hữu trước khi kết luận.

### 2.2. Certificate Transparency

Certificate Transparency (CT) là cơ chế ghi nhận công khai các chứng chỉ TLS được phát hành bởi các certificate authority tham gia hệ sinh thái. Việc tìm hostname trong CT log có thể giúp phát hiện subdomain mà tổ chức chưa đưa vào catalog.

Tuy nhiên, một hostname trong chứng chỉ không đồng nghĩa với endpoint hiện có thể truy cập. Chứng chỉ có thể đã hết hạn, được cấp trước khi dịch vụ bị ngừng hoặc chứa nhiều tên SAN không còn được sử dụng. CT là tín hiệu để điều tra, không phải bằng chứng độc lập về exposure hiện tại.

### 2.3. Network flow và log ứng dụng

Flow log thường ghi nhận metadata của kết nối như source, destination, port, protocol, thời gian và lượng dữ liệu. Proxy, WAF, API gateway hoặc service mesh có thể cung cấp thêm hostname, route, client identity, response code hoặc backend.

Các log này giúp xác định luồng thực tế, ví dụ một workload production đang kết nối tới dịch vụ SaaS hoặc một máy chủ nhận kết nối quản trị từ subnet không dự kiến. Nhưng log có thể bị giới hạn bởi sampling, retention, vị trí thu thập hoặc cấu hình logging. Không thấy một luồng trong log không chứng minh rằng luồng đó không tồn tại.

## 3. Xác định phạm vi và quyền sử dụng dữ liệu

Trước khi thu thập, cần xác định phạm vi tổ chức được phép quan sát. Phạm vi có thể gồm domain, cloud account, tenant, mạng, endpoint do tổ chức quản lý, nguồn log nội bộ và các nguồn công khai có liên quan.

Một kế hoạch phạm vi nên ghi rõ:

- Tổ chức, domain, account, tenant hoặc môi trường được bao gồm.
- Các nguồn dữ liệu nội bộ được phép truy cập và mục đích sử dụng.
- Khoảng thời gian thu thập và thời gian lưu giữ.
- Nhóm owner có trách nhiệm tiếp nhận phát hiện.
- Loại dữ liệu nhạy cảm cần hạn chế hoặc loại bỏ khỏi bản ghi.
- Các hệ thống, đối tác hoặc tài sản bên thứ ba không thuộc phạm vi.
- Quy trình xử lý khi phát hiện tài sản có vẻ liên quan nhưng chưa xác minh quyền sở hữu.

Dữ liệu công khai không đồng nghĩa với việc mọi hình thức thu thập hoặc sử dụng đều phù hợp. Cần tuân thủ điều khoản nguồn dữ liệu, chính sách nội bộ, quyền riêng tư và nghĩa vụ hợp đồng. Với log nội bộ, chỉ truy cập theo quyền được cấp và mục đích công việc; tránh thu thập payload, token, nội dung cá nhân hoặc dữ liệu không cần thiết để nhận diện tài sản.

Nếu phát hiện một domain hoặc IP có vẻ liên quan nhưng chưa xác minh thuộc tổ chức, hãy ghi nhận là candidate asset. Không tự động mở rộng phạm vi kiểm tra hoặc gửi request tới tài sản đó. Owner hoặc người có thẩm quyền cần xác nhận quan hệ sở hữu trước khi có hoạt động tiếp theo.

## 4. Quy trình thu thập và chuẩn hóa dữ liệu

Một quy trình có thể lặp lại giúp tránh việc mỗi nhóm thu thập theo cách riêng và tạo ra inventory không thể so sánh.

### 4.1. Thu thập có nguồn gốc

Với mỗi tập dữ liệu, lưu metadata tối thiểu:

- Tên nguồn và hệ thống cung cấp.
- Thời gian bắt đầu, kết thúc hoặc thời điểm snapshot.
- Phạm vi tài sản và môi trường được phản ánh.
- Cách dữ liệu được tạo ra: log, cấu hình, API inventory, feed công khai hoặc quan sát khác.
- Giới hạn về sampling, retention, độ trễ hoặc độ bao phủ.
- Nhóm chịu trách nhiệm và quyền truy cập.
- Phiên bản bộ quy tắc chuẩn hóa nếu có.

Giữ nguồn gốc giúp người rà soát biết một phát hiện đến từ đâu và có thể tái kiểm tra khi cần. Nếu dữ liệu được tổng hợp từ nhiều nguồn, giữ liên kết tới các bản ghi gốc hoặc định danh sự kiện phù hợp.

### 4.2. Chuẩn hóa định danh

Một tài sản có thể xuất hiện dưới nhiều tên. Ví dụ, cùng một ứng dụng có hostname public, hostname nội bộ, CNAME, địa chỉ IP và tên workload. Ngược lại, một địa chỉ IP có thể được tái sử dụng hoặc dùng chung bởi nhiều dịch vụ.

Để liên kết quan sát, nên kết hợp:

- Định danh tài nguyên từ cloud hoặc nền tảng quản lý.
- Domain và hostname đã chuẩn hóa.
- Cloud account, tenant, region và project.
- Loại tài sản và môi trường.
- Owner, service name và tag.
- Thời gian quan sát và quan hệ phụ thuộc.

Không nên hợp nhất hai tài sản chỉ vì chúng dùng cùng IP. Cũng không nên tạo hai hồ sơ độc lập nếu hostname khác nhau chỉ là alias của cùng một dịch vụ. Quan hệ cần được lưu rõ ràng để có thể điều chỉnh khi bằng chứng mới xuất hiện.

### 4.3. Chuẩn hóa thời gian và trạng thái

Dùng định dạng thời gian thống nhất, lưu timezone và phân biệt các mốc như first seen, last seen, created, changed và deleted. Một tài sản được nhìn thấy lần đầu trong nguồn dữ liệu không nhất thiết là lúc nó được tạo.

Trạng thái có thể gồm:

- **Observed:** có ít nhất một nguồn ghi nhận tài sản.
- **Candidate:** có dấu hiệu liên quan nhưng chưa xác minh sở hữu.
- **Confirmed:** owner hoặc nguồn quản lý đáng tin cậy xác nhận.
- **Changed:** thuộc tính hoặc quan hệ đã thay đổi.
- **Stale:** chưa được quan sát trong khoảng thời gian quy định, cần xác minh.
- **Retired:** đã có bằng chứng thu hồi hoặc ngừng cung cấp.

Tránh tự động đánh dấu Retired chỉ vì tài sản không xuất hiện trong một lần thu thập. Nguồn có thể mất dữ liệu, logging bị tắt hoặc tài sản chỉ hoạt động theo lịch.

## 5. Liên kết quan sát thành hồ sơ tài sản

Một quan sát đơn lẻ thường chỉ cung cấp một phần thông tin. Kết hợp nhiều quan sát có thể tạo ra hồ sơ giàu ngữ cảnh hơn.

Ví dụ:

- CT log phát hiện hostname api-preview.example.test.
- DNS record cho thấy hostname từng trỏ tới một CNAME của nhà cung cấp cloud.
- Cloud inventory ghi nhận một load balancer có hostname tương ứng trong account của tổ chức.
- WAF log cho thấy request đã đi qua hostname đó trong tuần gần đây.
- Service catalog chưa có hồ sơ hoặc owner cho dịch vụ preview.

Các tín hiệu này làm tăng độ tin cậy rằng đây là tài sản có liên quan, nhưng vẫn cần owner xác nhận mục đích, môi trường và trạng thái. Khi đã xác nhận, hồ sơ có thể liên kết hostname, load balancer, backend, owner và nguồn bằng chứng.

Một hồ sơ tài sản thụ động nên có:

| Trường | Ý nghĩa |
|---|---|
| Asset ID | Định danh nội bộ hoặc ID nguồn |
| Asset type | Domain, hostname, IP, API, service, cloud resource, endpoint |
| Value | Giá trị quan sát được |
| Scope | Domain, account, tenant, region hoặc môi trường liên quan |
| First seen / last seen | Thời điểm quan sát đầu và gần nhất |
| Source | Nguồn dữ liệu và liên kết tới bằng chứng |
| Owner | Owner đã xác minh hoặc trạng thái chưa xác định |
| Relationships | Alias, CNAME, certificate, service, backend hoặc dependency |
| Exposure evidence | Dấu hiệu public, internal hoặc partner-facing và nguồn chứng minh |
| Confidence | Mức tin cậy và lý do |
| Status | Candidate, confirmed, changed, stale hoặc retired |
| Next action | Xác minh owner, đối chiếu catalog, rà soát cấu hình hoặc đóng hồ sơ |

### 5.1. Ví dụ bản ghi quan sát

~~~json
{
  "observation_id": "obs-2026-11-28-0042",
  "asset_type": "hostname",
  "value": "api-preview.example.test",
  "first_seen": "2026-11-20T09:00:00Z",
  "last_seen": "2026-11-28T08:30:00Z",
  "sources": [
    "certificate-transparency",
    "dns-zone-export",
    "waf-log"
  ],
  "relationships": [
    {
      "type": "cname",
      "value": "preview-edge.provider.example"
    }
  ],
  "owner_status": "unconfirmed",
  "confidence": "medium",
  "status": "candidate",
  "next_action": "confirm-owner-and-purpose"
}
~~~

Đây là ví dụ minh họa. Tên miền và dữ liệu không đại diện cho một tổ chức thực tế. Không đưa token, mật khẩu, private key, request body nhạy cảm hoặc dữ liệu cá nhân vào hồ sơ discovery.

## 6. Đánh giá độ tin cậy và chất lượng bằng chứng

Không phải mọi quan sát đều có giá trị như nhau. Độ tin cậy nên dựa trên nguồn, độ mới, tính trực tiếp và khả năng đối chiếu.

Có thể dùng các mức đơn giản:

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| High | Nguồn quản lý trực tiếp xác nhận và có định danh rõ | Cloud control plane ghi nhận resource ID, account và trạng thái hiện tại |
| Medium | Có nhiều tín hiệu phù hợp nhưng chưa có xác nhận trực tiếp từ owner | DNS, CT và WAF log cùng nhắc tới một hostname |
| Low | Chỉ có một tín hiệu gián tiếp hoặc dữ liệu cũ | Kết quả tìm kiếm cũ hoặc passive DNS không có quan sát gần đây |

Đây là thang tham khảo, không phải xác suất thống kê. Nên lưu lý do gán mức tin cậy để người khác có thể đánh giá lại.

Các yếu tố cần xem xét:

- **Tính trực tiếp:** nguồn có quản lý tài sản hay chỉ quan sát nó từ bên ngoài?
- **Độ mới:** dữ liệu được ghi nhận gần đây hay đã cũ?
- **Độ bao phủ:** nguồn có sampling hoặc chỉ quan sát một vùng mạng?
- **Tính độc lập:** các nguồn có thực sự độc lập hay cùng lấy dữ liệu từ một feed?
- **Tính nhất quán:** hostname, account, ID, thời gian và quan hệ có khớp nhau không?
- **Khả năng xác minh:** có owner, cấu hình hoặc nguồn kiểm soát nào xác nhận được không?

Một phát hiện có thể có độ tin cậy cao về việc hostname từng tồn tại, nhưng độ tin cậy thấp về việc nó còn public hiện tại. Cần đánh giá từng kết luận riêng thay vì gán một nhãn chung cho toàn bộ hồ sơ.

## 7. Tìm tài sản chưa được quản lý và dấu vết tồn dư

Passive discovery thường hữu ích khi tìm những tài sản không xuất hiện trong danh mục chính thức. Các tín hiệu đáng chú ý gồm:

- Domain hoặc subdomain xuất hiện trong CT log nhưng chưa có owner.
- Hostname có DNS record nhưng không còn service catalog tương ứng.
- IP hoặc workload xuất hiện trong flow log nhưng không khớp tài sản đã khai báo.
- API route xuất hiện trong gateway hoặc WAF log nhưng không có specification.
- Tên cloud resource không có tag owner hoặc service.
- Chứng chỉ còn hiệu lực cho domain của dịch vụ đã ngừng.
- Kết nối outbound tới dịch vụ SaaS chưa được ghi nhận.
- Hostname cũ còn được truy vấn sau khi ứng dụng được thay thế.

Cần phân biệt tài sản chưa được quản lý với tài sản chỉ chưa được liên kết đúng. Một hostname có thể là alias hợp lệ, một IP có thể thuộc shared hosting hoặc CDN, và một domain có thể do đối tác quản lý. Đừng kết luận tài sản thuộc tổ chức chỉ từ sự tương đồng tên gọi.

Khi phát hiện tài sản tồn dư, ghi nhận bằng chứng và chuyển cho owner hoặc nhóm quản lý domain, cloud, network hay ứng dụng. Nếu có dấu hiệu rủi ro cao, ưu tiên xác minh qua nguồn quản lý nội bộ và quy trình ứng phó phù hợp.

## 8. Theo dõi thay đổi theo thời gian

Passive discovery có giá trị lớn khi so sánh các snapshot hoặc sự kiện theo thời gian. So sánh giúp phát hiện tài sản mới, hostname biến mất, địa chỉ thay đổi, quan hệ DNS mới hoặc một workload bắt đầu giao tiếp với dịch vụ lạ.

Có thể phân loại thay đổi:

- **New:** quan sát mới chưa có trong inventory.
- **Changed:** thuộc tính hoặc quan hệ của tài sản thay đổi.
- **Disappeared:** không còn được nhìn thấy trong nguồn hiện tại.
- **Unchanged:** chưa phát hiện thay đổi đáng kể.
- **Unknown:** nguồn bị gián đoạn hoặc dữ liệu không đủ để kết luận.

“Disappeared” không đồng nghĩa với “Removed”. Một dịch vụ có thể không phát sinh traffic trong kỳ, log có thể hết retention hoặc cảm biến có thể mất kết nối. Trước khi đánh dấu đã thu hồi, cần kiểm tra nguồn quản lý trực tiếp hoặc xác nhận từ owner.

Lưu lịch sử giúp trả lời các câu hỏi:

- Tài sản được quan sát lần đầu khi nào?
- Khi nào hostname hoặc IP thay đổi?
- Dịch vụ mới xuất hiện sau lần triển khai nào?
- Một endpoint có còn được sử dụng sau ngày ngừng dự kiến không?
- Một workload có bắt đầu kết nối tới vùng hoặc dịch vụ mới không?
- Một phát hiện đã được owner xác nhận và đóng khi nào?

## 9. Tích hợp passive discovery với quy trình vận hành

Để tránh tạo thêm một danh sách độc lập, kết quả discovery nên được liên kết với CMDB, service catalog, hệ thống quản lý lỗ hổng, cloud inventory và quy trình quản lý thay đổi.

Một quy trình xử lý phát hiện có thể gồm:

1. **Ingest:** thu thập bản ghi từ nguồn đã được cho phép.
2. **Normalize:** chuẩn hóa tên, định danh, thời gian, loại tài sản và quan hệ.
3. **Correlate:** liên kết quan sát trùng lặp hoặc thuộc cùng dịch vụ.
4. **Enrich:** bổ sung account, environment, owner, data classification và exposure từ nguồn nội bộ.
5. **Score confidence:** đánh giá nguồn, độ mới và mức độ xác nhận.
6. **Compare:** đối chiếu với catalog và snapshot trước.
7. **Triage:** xác định phát hiện cần owner xác nhận, cần điều tra hay có thể đóng.
8. **Track:** ghi người xử lý, hạn phản hồi, quyết định và bằng chứng.
9. **Update:** cập nhật inventory sau khi phát hiện được xác minh.

Nên tự động hóa các bước thu thập và đối chiếu lặp lại, nhưng quyết định về quyền sở hữu, mục đích nghiệp vụ hoặc việc đóng tài sản có thể cần owner xác nhận. Một phát hiện không nên bị đóng chỉ vì đã tạo ticket; cần có kết quả xác minh hoặc lý do chấp nhận rủi ro.

## 10. Quyền riêng tư, lưu giữ và bảo vệ dữ liệu discovery

Log và nguồn công khai có thể chứa thông tin nhạy cảm. DNS query log có thể tiết lộ hoạt động của người dùng hoặc ứng dụng; proxy log có thể chứa URL và thông tin nhận dạng; repository công khai có thể chứa dữ liệu vô tình bị công bố.

Áp dụng các nguyên tắc:

- Thu thập đúng mục đích và phạm vi đã được phê duyệt.
- Ưu tiên metadata cần thiết để nhận diện tài sản; tránh thu thập payload không cần thiết.
- Hạn chế truy cập theo vai trò và ghi log hoạt động truy cập inventory.
- Làm sạch token, cookie, email cá nhân, query string nhạy cảm và thông tin xác thực trước khi lưu.
- Xác định thời hạn lưu giữ phù hợp với mục đích, chính sách và nghĩa vụ liên quan.
- Bảo vệ dữ liệu discovery bằng mã hóa, backup và kiểm soát xuất dữ liệu.
- Không công bố rộng rãi danh sách hostname, địa chỉ, endpoint quản trị hoặc sơ đồ kết nối.
- Khi chia sẻ với nhà cung cấp hoặc đối tác, chỉ cung cấp phần dữ liệu cần thiết.

Inventory attack surface tự nó cũng là dữ liệu nhạy cảm vì có thể tiết lộ cấu trúc mạng, công nghệ, dịch vụ và quan hệ tin cậy. Cần bảo vệ inventory tương xứng với mức độ chi tiết của thông tin chứa trong đó.

## 11. Sai lầm thường gặp

- **Coi dữ liệu thụ động là trạng thái hiện tại:** một bản ghi lịch sử không chứng minh endpoint còn hoạt động.
- **Suy đoán từ tên hoặc port:** hostname hoặc port phổ biến không xác nhận được owner hay protocol thực tế.
- **Hợp nhất tài sản quá sớm:** nhiều dịch vụ có thể dùng chung IP, CDN hoặc chứng chỉ.
- **Bỏ qua độ trễ và sampling:** log không đầy đủ có thể khiến tài sản hoặc luồng bị bỏ sót.
- **Không lưu nguồn gốc:** không thể giải thích vì sao một tài sản được đưa vào inventory.
- **Không có owner tiếp nhận:** phát hiện tồn tại lâu nhưng không ai xác minh hoặc xử lý.
- **Lưu quá nhiều dữ liệu:** payload và thông tin cá nhân làm tăng rủi ro cho chính hệ thống inventory.
- **Đánh dấu Removed khi không còn quan sát:** có thể bỏ sót tài sản chỉ hoạt động theo lịch hoặc nguồn dữ liệu bị gián đoạn.
- **Tự động mở rộng phạm vi:** một hostname liên quan chưa xác minh không phải căn cứ để kiểm tra các hệ thống khác.

## 12. Chỉ số theo dõi hiệu quả passive discovery

Có thể dùng các chỉ số sau:

- **Độ bao phủ nguồn:** tỷ lệ nguồn dữ liệu quan trọng đã được tích hợp và có dữ liệu mới.
- **Tỷ lệ phát hiện được liên kết:** số quan sát được liên kết với asset ID hoặc owner trên tổng số quan sát đủ điều kiện.
- **Tỷ lệ candidate được xác minh:** số tài sản ứng viên đã được owner hoặc nguồn quản lý xác nhận.
- **Thời gian từ first seen đến triage:** khoảng thời gian từ quan sát đầu tiên tới khi phát hiện được phân loại.
- **Tỷ lệ phát hiện trùng lặp:** giúp đánh giá chất lượng chuẩn hóa và correlation.
- **Tỷ lệ hồ sơ có nguồn gốc và confidence:** phản ánh khả năng truy vết bằng chứng.
- **Số tài sản không rõ owner:** tài sản có dấu hiệu liên quan nhưng chưa có nhóm chịu trách nhiệm.
- **Tỷ lệ phát hiện stale được xử lý:** số phát hiện cũ đã được xác minh, cập nhật hoặc đóng có căn cứ.
- **Tỷ lệ nguồn bị gián đoạn:** giúp nhận biết điểm mù do thiếu telemetry.

Không nên tối ưu chỉ theo số lượng hostname hoặc tài sản phát hiện được. Một nguồn tạo ra nhiều bản ghi trùng lặp hoặc lỗi thời có thể làm tăng số lượng mà không cải thiện khả năng quan sát. Cần theo dõi chất lượng, độ mới và kết quả xử lý.

## 13. Checklist thực hành

Khi triển khai hoặc rà soát passive discovery, hãy kiểm tra:

- [ ] Phạm vi domain, account, tenant, mạng và nguồn dữ liệu đã được xác định chưa?
- [ ] Việc sử dụng từng nguồn dữ liệu có được cho phép và đúng mục đích không?
- [ ] Đã kết hợp nguồn DNS, cloud, flow log, gateway, endpoint và catalog phù hợp chưa?
- [ ] Mỗi quan sát có nguồn gốc và thời điểm rõ ràng không?
- [ ] Định danh tài sản, hostname, IP và quan hệ đã được chuẩn hóa chưa?
- [ ] Đã phân biệt tài sản candidate với tài sản được owner xác nhận chưa?
- [ ] Độ tin cậy có xét tới tính trực tiếp, độ mới và độ bao phủ của nguồn không?
- [ ] Dữ liệu nhạy cảm, token và payload không cần thiết đã được loại bỏ chưa?
- [ ] Các phát hiện mới hoặc thay đổi đã được đối chiếu với inventory hiện tại chưa?
- [ ] Tài sản không rõ owner đã có người tiếp nhận và thời hạn xác minh chưa?
- [ ] Việc không còn quan sát được có được phân biệt với bằng chứng thu hồi không?
- [ ] Kết quả đã được chuyển tới quy trình xác minh hoặc xử lý phù hợp chưa?

Passive discovery tạo nền tảng quan sát attack surface bằng cách tận dụng dữ liệu đã có, giảm tác động tới hệ thống và giúp tìm ra tài sản chưa được ghi nhận. Giá trị của nó phụ thuộc vào phạm vi rõ ràng, nguồn gốc có thể truy vết, chuẩn hóa định danh và đánh giá độ tin cậy. Khi kết quả được liên kết với owner và quy trình xác minh, tổ chức có thể duy trì inventory sát thực tế hơn và lựa chọn bước kiểm tra tiếp theo dựa trên bằng chứng.
