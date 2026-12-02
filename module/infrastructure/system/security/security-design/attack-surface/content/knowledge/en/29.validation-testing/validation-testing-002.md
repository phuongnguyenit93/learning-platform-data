# Asset discovery verification (xác minh kết quả khám phá tài sản)

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao kết quả asset discovery cần được xác minh trước khi dùng cho đánh giá bề mặt tấn công.
- Kết hợp nhiều nguồn dữ liệu để kiểm tra độ đầy đủ, chính xác, tính mới và quyền sở hữu của inventory.
- Phân biệt tài sản đang hoạt động, tài sản đã ngừng, tài sản tạm thời, tài sản trùng và tài sản chưa rõ owner.
- Thiết kế quy trình đối soát giữa cloud API, DNS, network scan, endpoint telemetry, CMDB và service catalog.
- Đo coverage, precision, recall, freshness và mức độ không chắc chắn của dữ liệu khám phá.
- Kiểm thử có phạm vi, xử lý phát hiện sai và duy trì inventory theo chu kỳ.

## 1. Asset discovery verification là gì?

Asset discovery là quá trình tìm ra các tài sản công nghệ thuộc phạm vi tổ chức, chẳng hạn domain, IP, máy chủ, VM, container, workload, API, database, cloud resource, thiết bị mạng, tài khoản dịch vụ và ứng dụng SaaS. Công cụ discovery có thể thu thập từ cloud API, DNS, IPAM, network scan, EDR, agent, CMDB, service catalog hoặc dữ liệu vận hành.

**Asset discovery verification** là quá trình xác minh rằng kết quả khám phá phản ánh đúng tài sản thực tế, có đủ phạm vi, có nguồn bằng chứng rõ ràng và đủ mới để hỗ trợ quyết định bảo mật. Nó kiểm tra các câu hỏi:

- Tài sản có thật và đang tồn tại không?
- Tài sản có thuộc phạm vi quản lý hoặc đánh giá không?
- Inventory có bỏ sót tài sản nào không?
- Một tài sản có bị ghi thành nhiều bản ghi hay nhiều tài sản bị gộp nhầm không?
- Chủ sở hữu, môi trường, mức quan trọng và trạng thái có chính xác không?
- Dữ liệu được thu thập lúc nào, từ nguồn nào và có còn hiệu lực không?
- Có thể truy vết kết luận về một tài sản tới bằng chứng gốc không?

Trong module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, inventory là nền tảng để xác định điểm vào, luồng dữ liệu, ranh giới tin cậy và attack path. Nếu asset discovery sai, tổ chức có thể bỏ sót endpoint công khai, đánh giá nhầm môi trường production, không biết ai chịu trách nhiệm hoặc ưu tiên khắc phục sai tài sản.

Discovery không đồng nghĩa verification. Một scanner phát hiện IP đang phản hồi chỉ cho biết có một endpoint phản hồi tại thời điểm kiểm tra; nó chưa chứng minh hostname, owner, vai trò nghiệp vụ, môi trường hay phạm vi dữ liệu của tài sản đó.

## 2. Vì sao phải xác minh kết quả discovery?

Các nguồn discovery thường có điểm mù và sai lệch riêng:

- Cloud API chỉ nhìn thấy account, subscription, project hoặc region mà identity thu thập được phép đọc.
- Network scan chỉ thấy tài sản có thể tiếp cận từ vị trí scan, trong cửa sổ thời gian và với giao thức được kiểm tra.
- DNS cho thấy tên và record đã được công bố hoặc lưu trong zone; record cũ có thể trỏ tới IP đã thay đổi.
- EDR hoặc agent chỉ báo cáo endpoint đã cài agent và còn gửi telemetry.
- CMDB có thể chậm cập nhật, chứa tài sản đã ngừng hoặc thiếu tài sản tạo tự động.
- Service catalog có thể ghi dịch vụ logic nhưng không mô tả đầy đủ instance, replica hoặc endpoint phụ.
- Cloud workload, container và IP tạm thời có thể được tạo rồi xóa giữa hai lần thu thập.
- SaaS và tài khoản shadow IT có thể không xuất hiện trong inventory hạ tầng truyền thống.

Không có một nguồn duy nhất luôn đầy đủ. Verification kết hợp nhiều nguồn độc lập, hiểu giới hạn từng nguồn và ghi rõ những phần chưa thể xác minh.

### Hậu quả khi inventory không chính xác

| Sai lệch | Hậu quả bảo mật hoặc vận hành |
|---|---|
| Bỏ sót tài sản | Endpoint hoặc dịch vụ không được vá, giám sát hoặc kiểm thử. |
| Gán sai owner | Cảnh báo và finding không có người xử lý; thay đổi không được phê duyệt. |
| Sai môi trường | Tài sản production bị xếp như test hoặc ngược lại. |
| Gộp nhầm tài sản | Bằng chứng, lỗ hổng và quyền của hai tài sản bị trộn lẫn. |
| Giữ tài sản đã ngừng | Báo cáo phình to, làm sai ưu tiên và che khuất tài sản đang hoạt động. |
| Dữ liệu quá cũ | Quyết định dựa trên hostname, IP, exposure hoặc phiên bản không còn đúng. |
| Thiếu quan hệ phụ thuộc | Không thấy service, workload, storage hoặc identity liên quan tới attack path. |

## 3. Xác định phạm vi và đơn vị tài sản

Trước khi đối soát, thống nhất thế nào là một asset và cách định danh ổn định. Một dịch vụ logic có thể chạy trên nhiều VM, pod, container hoặc region. Một IP có thể được tái sử dụng cho nhiều workload theo thời gian. Một hostname có thể có nhiều địa chỉ do load balancing hoặc DNS rotation.

Nên phân biệt:

- **Business/service asset:** ứng dụng hoặc dịch vụ mà người dùng và hệ thống phụ thuộc.
- **Infrastructure asset:** VM, host, cluster, network device, storage, database và cloud resource.
- **Workload asset:** container, pod, function, job hoặc process chạy theo vòng đời ngắn.
- **Exposure asset:** domain, subdomain, IP public, API endpoint, listener hoặc giao diện quản trị.
- **Identity asset:** user, service account, workload identity, key, certificate và role.
- **Data asset:** database, bucket, file share, queue, dataset và bản sao dữ liệu.
- **External/vendor asset:** SaaS, domain đối tác, API bên ngoài hoặc hạ tầng được bên thứ ba vận hành nhưng có kết nối tới tổ chức.

### Khóa định danh và quan hệ

Ưu tiên ID do nền tảng cấp, chẳng hạn cloud resource ID, VM instance ID, cluster UID, account ID hoặc service identifier. Khi không có ID ổn định, dùng tổ hợp thuộc tính có thời gian hiệu lực như hostname, cloud account, region, resource type và thời điểm quan sát. Không dùng IP đơn lẻ làm định danh lâu dài nếu IP có thể thay đổi hoặc tái sử dụng.

Lưu quan hệ giữa tài sản: service chạy trên workload nào, workload thuộc cluster nào, domain trỏ tới load balancer nào, API gọi database nào và identity nào có quyền truy cập. Các quan hệ này giúp phân biệt một tài sản duy nhất với nhiều thành phần của cùng một dịch vụ.

## 4. Nguồn dữ liệu để xác minh

### 4.1 Cloud control plane

Thu thập danh sách resource từ API của cloud provider trên tất cả account, subscription, project và region trong phạm vi. Xác minh quyền đọc của collector, thời điểm đồng bộ, trạng thái resource, tag, owner và quan hệ mạng. Kiểm tra cả resource tạm thời, serverless, managed service, snapshot và resource không có tag.

### 4.2 DNS, certificate và domain data

Đối soát zone nội bộ, DNS provider, registrar, certificate inventory và nguồn quan sát domain được phê duyệt. Một record có thể đã hết hiệu lực hoặc trỏ tới hạ tầng nhà cung cấp. Xác minh quyền sở hữu domain, owner nghiệp vụ, mục đích và trạng thái endpoint trước khi gán nó cho một hệ thống.

### 4.3 Network discovery

Scan chủ động trong phạm vi được phê duyệt có thể xác nhận host phản hồi, port mở và một số dịch vụ. Kết quả cần ghi vị trí scan, thời gian, phương pháp, protocol, timeout và giới hạn. Scan từ một subnet không chứng minh endpoint không thể truy cập từ vùng khác. Kết hợp flow log, firewall rule, routing và scan từ các vùng đại diện.

### 4.4 EDR, MDM và endpoint agent

Telemetry từ agent có thể cung cấp hostname, OS, process, user, phần mềm và thời điểm liên lạc cuối. Xác minh agent coverage, trạng thái health, duplicate agent ID, máy đã reinstall và endpoint offline dài ngày. Không xem “không có telemetry” là bằng chứng tài sản không tồn tại.

### 4.5 CMDB, service catalog và owner records

CMDB và service catalog cung cấp ngữ cảnh nghiệp vụ, owner, criticality, môi trường và phụ thuộc. Đối chiếu với nguồn kỹ thuật để phát hiện bản ghi cũ, owner đã rời tổ chức, service chưa có owner hoặc resource thực tế chưa được đăng ký.

### 4.6 SaaS, identity và nguồn bên thứ ba

Đối soát danh sách ứng dụng SaaS, enterprise app, OAuth integration, API token, SSO application, vendor connection và domain do tổ chức sở hữu. Xác minh phạm vi quyền của connector và tài khoản thu thập; ghi rõ nguồn dữ liệu có giới hạn hoặc không có quyền truy cập.

## 5. Quy trình xác minh discovery

1. **Định nghĩa scope:** ghi account, domain, subnet, region, môi trường, loại tài sản và ngoại lệ.
2. **Kiểm tra quyền thu thập:** xác minh collector có quyền đọc đủ phạm vi; lưu thời điểm và danh tính collector.
3. **Thu thập từ nhiều nguồn:** lấy cloud inventory, DNS, network, EDR, CMDB, service catalog và dữ liệu được phép khác.
4. **Chuẩn hóa:** chuyển tên, trạng thái, timestamp, loại tài sản, ID và môi trường về schema thống nhất.
5. **Ghép bản ghi:** đối chiếu theo ID ổn định và quan hệ; đánh dấu khả năng trùng thay vì tự động gộp khi bằng chứng chưa đủ.
6. **Xác nhận tồn tại:** kiểm tra trạng thái resource, telemetry gần nhất, listener, DNS, API hoặc bằng chứng từ owner.
7. **Xác nhận owner và ngữ cảnh:** đối chiếu tag, service catalog, deployment manifest và nhóm vận hành.
8. **Xử lý bất đồng:** ghi nguồn nào mâu thuẫn, mức tin cậy, người cần xác nhận và hạn xử lý.
9. **Đo coverage và freshness:** tính tỷ lệ tài sản có bằng chứng, owner, trạng thái và thời điểm cập nhật đạt yêu cầu.
10. **Xuất kết quả có thể truy vết:** lưu nguồn, thời điểm, phương pháp, quyết định và lý do thay đổi inventory.

```mermaid
flowchart TD
    A[Định nghĩa scope và tiêu chí] --> B[Thu thập nhiều nguồn]
    B --> C[Chuẩn hóa và ghép bản ghi]
    C --> D{Có bằng chứng xác nhận?}
    D -- Có --> E[Xác nhận tồn tại, owner và trạng thái]
    D -- Chưa --> F[Đưa vào hàng đợi xác minh]
    E --> G[Đo coverage, freshness và sai lệch]
    F --> G
    G --> H[Cập nhật inventory có provenance]
    H --> I[Theo dõi thay đổi và discovery định kỳ]
```

## 6. Đối soát và hợp nhất dữ liệu

Hai nguồn có thể mô tả cùng một tài sản bằng tên hoặc ID khác nhau. Cần xác định quy tắc ghép và thứ tự ưu tiên theo từng trường, không chọn một nguồn làm chuẩn cho mọi thuộc tính.

Ví dụ:

- Cloud API có thể là nguồn tốt cho resource ID, account, region và trạng thái cloud.
- EDR có thể là nguồn tốt cho OS, agent health và last seen của endpoint.
- DNS provider có thể là nguồn tốt cho record hiện hành trong zone.
- Service catalog hoặc owner record có thể là nguồn tốt cho business owner và criticality.
- Network scan có thể là bằng chứng cho khả năng tiếp cận và listener tại thời điểm scan.

### Quy tắc ghép bản ghi

- Ưu tiên ID bất biến hoặc ID nền tảng khi cùng phạm vi.
- Kết hợp hostname, cloud ID, MAC, certificate identity, cluster UID và thời gian khi cần.
- Ghi khoảng thời gian hiệu lực cho IP, hostname, owner và trạng thái.
- Không gộp chỉ vì hai bản ghi có cùng IP hoặc tên gần giống.
- Giữ lịch sử và nguồn của mỗi thuộc tính; tránh ghi đè bằng dữ liệu cũ.
- Khi không đủ bằng chứng, giữ bản ghi riêng và gắn trạng thái “cần xác minh”.

### Phát hiện trùng và tài sản bị gộp nhầm

Trùng lặp có thể xảy ra khi agent được cài lại, VM clone giữ hostname, container được tái tạo hoặc collector gửi cùng resource từ nhiều account. Ngược lại, một load balancer có thể đại diện cho nhiều backend và không nên bị gộp với từng backend. Xác minh loại quan hệ: cùng một tài sản, bản sao, thành phần con, alias, frontend/backend hay resource được thay thế.

## 7. Xác minh tài sản chưa biết và shadow IT

Một tài sản không có trong CMDB không nhất thiết là tài sản trái phép. Nó có thể vừa được tạo, do vendor quản lý, do team tự phục vụ hoặc do nguồn inventory chưa đồng bộ. Xử lý theo trạng thái và bằng chứng:

1. Ghi nhận nguồn phát hiện và thời điểm quan sát.
2. Xác định domain, IP, cloud account, certificate, network path hoặc identity liên quan.
3. Kiểm tra xem tài sản có thuộc phạm vi tổ chức, vendor hay tenant được ủy quyền không.
4. Tìm owner qua tag, repo, deployment metadata, DNS, service catalog hoặc nhóm vận hành.
5. Xác định có public exposure, dữ liệu nhạy cảm hoặc quyền cao không.
6. Gán trạng thái: xác nhận hợp lệ, chưa rõ owner, ngoài phạm vi, tài sản tạm thời, nghi ngờ trái phép hoặc đã ngừng.
7. Chuyển cho owner xử lý theo quy trình; không tự động xóa tài sản chỉ vì thiếu bản ghi CMDB.

Tài sản không rõ owner nhưng có exposure công khai hoặc quyền cao cần được ưu tiên xác minh. Nếu cần containment, thực hiện theo quy trình và phạm vi được phê duyệt, giữ bằng chứng và thông báo owner hoặc người có thẩm quyền.

## 8. Xác minh trạng thái và freshness

Trạng thái tài sản nên phân biệt rõ:

- **Active:** có bằng chứng tài sản đang hoạt động hoặc được quản lý.
- **Inactive:** chưa thấy hoạt động trong cửa sổ quan sát nhưng chưa xác nhận đã ngừng.
- **Decommissioned:** có bằng chứng chính thức về việc ngừng hoặc xóa.
- **Ephemeral:** tồn tại ngắn hạn theo vòng đời workload, job hoặc autoscaling.
- **Unknown:** chưa đủ bằng chứng để xác định.
- **Out of scope:** được xác nhận không thuộc phạm vi quản lý hoặc đánh giá.

Không tự động chuyển một tài sản sang decommissioned chỉ vì không có heartbeat. Agent có thể offline, máy có thể ngủ hoặc tài sản chỉ hoạt động theo lịch. Dùng nguồn bổ sung như cloud state, deployment controller, owner confirmation và lịch tác vụ.

### Freshness và thời hạn dữ liệu

Mỗi nguồn cần có mục tiêu freshness phù hợp. Resource cloud có thể cần đồng bộ thường xuyên hơn tài sản vật lý; chứng thư, DNS và domain có thể cần theo dõi theo sự kiện; CMDB cần cập nhật khi owner hoặc service thay đổi. Ghi rõ `observed_at`, `source_updated_at`, `last_seen` và thời hạn dữ liệu được xem là mới.

Một inventory nên đánh dấu bản ghi stale khi quá thời hạn, nhưng không xóa lịch sử. Bản ghi stale vẫn hữu ích để phát hiện tài sản biến mất bất thường, thay đổi owner hoặc khoảng trống telemetry.

## 9. Đo chất lượng discovery

Không có một con số duy nhất mô tả chất lượng. Dùng nhiều chỉ số với mẫu số và phạm vi rõ ràng:

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Coverage | Tỷ lệ tài sản trong scope có mặt trong inventory. | Coverage thấp có thể cho thấy nguồn thiếu, quyền collector hạn chế hoặc tài sản chưa biết. |
| Precision | Tỷ lệ bản ghi được xác nhận là tài sản hợp lệ trong các bản ghi đã phát hiện. | Precision thấp thường do false positive, dữ liệu cũ hoặc ghép sai. |
| Recall | Tỷ lệ tài sản thực tế trong tập kiểm chứng được discovery phát hiện. | Recall thấp cho thấy còn tài sản bị bỏ sót. |
| Freshness | Tỷ lệ bản ghi được cập nhật trong thời hạn mục tiêu. | Dữ liệu cũ làm giảm giá trị của exposure và owner. |
| Owner coverage | Tỷ lệ tài sản có owner được xác nhận. | Tỷ lệ thấp làm chậm xử lý finding. |
| Attribute completeness | Tỷ lệ tài sản có đủ trường bắt buộc như môi trường, loại, exposure và criticality. | Thiếu thuộc tính làm sai ưu tiên. |
| Duplicate rate | Tỷ lệ bản ghi trùng chưa được hợp nhất hoặc phân loại. | Tỷ lệ cao làm sai số lượng và báo cáo. |
| Unknown asset rate | Tỷ lệ tài sản chưa rõ owner hoặc mục đích. | Cần phân tích theo exposure và mức quan trọng. |

### Ví dụ tính coverage

Giả sử một phạm vi có 500 cloud resource theo API control plane. Inventory tổng hợp có 470 resource khớp ID và trạng thái. Coverage theo nguồn cloud này là:

\[
\text{Coverage} = \frac{470}{500} \times 100\% = 94\%
\]

Phần 6% còn lại cần được phân loại: thiếu quyền đọc, lỗi đồng bộ, resource tạm thời, sai scope hay lỗi pipeline. Con số 94% chỉ phản ánh phạm vi cloud API đã chọn; nó không chứng minh coverage của domain, SaaS, network hoặc tài sản không được quản lý qua cloud đó.

### Dùng tập tham chiếu để đo recall

Muốn đo recall, cần một tập tham chiếu độc lập có độ tin cậy đủ cao, ví dụ danh sách resource từ control plane đầy đủ quyền hoặc kiểm kê vật lý được xác nhận. Nếu chính tập tham chiếu cũng thiếu tài sản, recall tính ra sẽ bị đánh giá cao hơn thực tế. Ghi rõ nguồn, thời điểm, scope và giới hạn của tập tham chiếu.

## 10. Bằng chứng và provenance

Mỗi kết luận trong inventory cần truy vết được tới bằng chứng:

- Source system và collector identity.
- Timestamp thu thập, timestamp nguồn cập nhật và khoảng hiệu lực.
- Query, API scope, region, subnet hoặc vị trí scan.
- ID tài sản gốc và thuộc tính được dùng để ghép.
- Trạng thái, kết quả kiểm tra và lý do thay đổi.
- Người hoặc quy trình xác nhận owner, môi trường và criticality.
- Confidence level hoặc trạng thái cần xác minh.

Không lưu credential, token hoặc dữ liệu payload nhạy cảm trong bằng chứng. Khi cần giữ scan result hoặc API response, loại bỏ bí mật và giới hạn quyền truy cập. Lưu dấu vết thay đổi để có thể giải thích vì sao tài sản được thêm, gộp, đổi owner, đánh dấu inactive hoặc loại khỏi scope.

## 11. Kiểm thử quy trình discovery

Kiểm thử discovery cần xác minh cả khả năng thu thập lẫn cách hệ thống xử lý dữ liệu:

| Ca kiểm thử | Mục tiêu | Kết quả mong đợi |
|---|---|---|
| Cloud scope | Bỏ một region hoặc account khỏi quyền collector. | Hệ thống phát hiện coverage gap và báo rõ scope chưa được đọc. |
| Permission failure | Thu hồi quyền đọc một loại resource. | Lỗi được ghi nhận; không coi dữ liệu thiếu là tài sản đã xóa. |
| Ephemeral workload | Tạo và xóa workload giữa hai chu kỳ scan. | Có thể phát hiện qua event/API/telemetry phù hợp hoặc ghi rõ giới hạn polling. |
| Duplicate identity | Cài lại agent hoặc clone hostname. | Không gộp nhầm hai tài sản; lịch sử identity được giữ. |
| IP reuse | Gán cùng IP cho resource khác ở thời điểm khác. | Inventory giữ thời gian hiệu lực và không nhầm owner. |
| DNS stale record | Giữ record trỏ tới endpoint đã thay đổi. | Record được đánh dấu stale hoặc cần xác minh; không kết luận endpoint vẫn thuộc tổ chức. |
| Unknown asset | Thêm endpoint ngoài CMDB nhưng trong scope scan. | Tạo finding cần xác minh, có source và thời điểm. |
| Decommission | Xóa resource theo quy trình. | Trạng thái decommissioned có bằng chứng, không chỉ do thiếu heartbeat. |
| Stale data | Ngừng collector hoặc làm chậm đồng bộ. | Freshness cảnh báo và dữ liệu không được xem là current. |
| Owner mismatch | Thay owner hoặc team trong service catalog. | Thay đổi được phản ánh có provenance và không ghi đè lịch sử. |

Chỉ thực hiện scan chủ động hoặc truy vấn có tác động trong phạm vi được phê duyệt. Kiểm thử cần giới hạn tốc độ, thời gian và hệ thống đích; tránh tạo tải hoặc thay đổi trạng thái tài sản production ngoài kế hoạch.

## 12. Xử lý sai lệch và finding

Khi phát hiện bất đồng giữa các nguồn, phân loại trước khi sửa inventory:

- **Missing asset:** tài sản có bằng chứng tồn tại nhưng không có trong inventory.
- **False positive:** bản ghi không thuộc scope hoặc không phải tài sản thực.
- **Duplicate:** nhiều bản ghi đại diện cùng một tài sản.
- **Identity conflict:** cùng ID hoặc hostname được dùng bởi tài sản khác nhau.
- **Stale record:** thuộc tính hoặc trạng thái đã quá hạn.
- **Owner gap:** tài sản hợp lệ nhưng chưa có owner xác nhận.
- **Scope gap:** collector không có quyền hoặc không được cấu hình để thu thập vùng cần thiết.
- **Relationship gap:** tài sản có thật nhưng quan hệ tới service, data hoặc identity chưa rõ.

Mỗi finding nên có tài sản, nguồn phát hiện, bằng chứng, mức tin cậy, tác động, owner xử lý, hạn xác minh và trạng thái. Nếu chưa chắc tài sản có thuộc tổ chức, không gán nhãn trái phép chỉ dựa vào tên hoặc IP; tiếp tục đối chiếu quyền sở hữu và hợp đồng.

## 13. Tích hợp verification vào quy trình vận hành

Đưa kiểm tra discovery vào các sự kiện vòng đời:

- Khi tạo account, subscription, project, cluster hoặc subnet mới.
- Khi thêm domain, certificate, public IP, load balancer hoặc API endpoint.
- Khi deploy service, container, serverless function hoặc database.
- Khi cấp quyền vendor, SaaS integration hoặc service identity.
- Khi thay đổi network, DNS, owner, tag hoặc môi trường.
- Khi decommission tài sản hoặc kết thúc hợp đồng nhà cung cấp.
- Theo chu kỳ để phát hiện tài sản không rõ owner, dữ liệu stale và collector mất quyền.

Tự động hóa nên phát sự kiện thay đổi sớm và dùng reconciliation định kỳ để phát hiện trường hợp event bị bỏ lỡ. Không phụ thuộc hoàn toàn vào polling hoặc event stream riêng lẻ.

## 14. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Tin một nguồn discovery là đầy đủ | Mỗi nguồn có giới hạn quyền và phạm vi. | Đối soát nhiều nguồn và ghi rõ coverage theo nguồn. |
| Dùng IP làm ID duy nhất | IP có thể đổi hoặc được tái sử dụng. | Dùng ID ổn định và thời gian hiệu lực. |
| Xem không có heartbeat là đã xóa | Agent offline hoặc workload chỉ hoạt động theo lịch. | Xác minh bằng control plane, owner và trạng thái triển khai. |
| Tự động gộp bản ghi trùng | Hai tài sản có thể dùng chung hostname/IP hoặc alias. | Dùng quy tắc ghép có bằng chứng và giữ lịch sử. |
| Đánh dấu mọi tài sản không rõ owner là rogue | Có thể là tài sản mới hoặc vendor hợp lệ. | Phân loại unknown, xác minh scope và owner trước quyết định. |
| Không ghi thời điểm thu thập | Không biết dữ liệu còn mới hay không. | Lưu observed_at, source_updated_at và freshness SLA. |
| Dùng coverage tổng hợp không có mẫu số | Không biết phạm vi hoặc phần bị bỏ sót. | Báo cáo scope, nguồn, mẫu số và giới hạn đo. |
| Xóa bản ghi stale | Mất lịch sử và không thấy tài sản biến mất bất thường. | Giữ lifecycle history và trạng thái inactive/stale. |

## 15. Checklist asset discovery verification

- [ ] Scope gồm account, region, domain, subnet, môi trường và loại tài sản đã được xác định.
- [ ] Quyền và health của từng collector được kiểm tra.
- [ ] Nhiều nguồn độc lập được đối soát theo vai trò và giới hạn của từng nguồn.
- [ ] Schema, asset ID, timestamp, owner và trạng thái được chuẩn hóa.
- [ ] Quy tắc ghép, duplicate, alias, IP reuse và quan hệ tài sản được kiểm soát.
- [ ] Tài sản unknown, shadow IT và tài sản vendor có quy trình xác minh.
- [ ] Coverage, precision, recall, freshness, owner coverage và duplicate rate có định nghĩa rõ.
- [ ] Bản ghi có provenance, bằng chứng và confidence/status phù hợp.
- [ ] Decommissioned, inactive, ephemeral và unknown được phân biệt.
- [ ] Scan chủ động chỉ chạy trong phạm vi và cửa sổ được phê duyệt.
- [ ] Có kiểm thử permission gap, stale data, IP reuse, duplicate và tài sản mới.
- [ ] Quy trình cập nhật inventory được tích hợp với provisioning, change và decommission.

## 16. Tự kiểm tra

**Tình huống 1:** Một IP không phản hồi trong lần scan gần nhất. Có thể xóa tài sản khỏi inventory không?

**Gợi ý trả lời:** Không chỉ dựa vào một lần scan. Cần kiểm tra cloud state, DNS, agent telemetry, lịch hoạt động, owner và trạng thái decommission. Có thể đánh dấu inactive hoặc cần xác minh trong khi giữ lịch sử.

**Tình huống 2:** Cloud API báo có 1.000 resource nhưng inventory chỉ có 920. Có thể kết luận coverage là 92% không?

**Gợi ý trả lời:** Có thể tính 92% cho đúng scope, thời điểm và loại resource của nguồn cloud đó nếu 920 bản ghi đã được ghép chính xác. Cần phân loại 80 resource thiếu, xác minh quyền collector và không suy rộng tỷ lệ này cho toàn bộ tài sản của tổ chức.

**Tình huống 3:** Hai bản ghi có cùng hostname và IP nhưng cloud resource ID khác nhau. Có nên gộp chúng không?

**Gợi ý trả lời:** Chưa. Có thể là tài sản thay thế theo thời gian, clone, autoscaling instance hoặc dữ liệu sai. Cần xem thời điểm, account, region, instance ID, certificate/agent identity và quan hệ triển khai trước khi hợp nhất.

**Bài tập áp dụng:** Chọn một phạm vi cloud, subnet hoặc nhóm endpoint. Thu thập inventory từ ít nhất ba nguồn có vai trò khác nhau. Chuẩn hóa ID và timestamp, xác định bản ghi trùng, tài sản thiếu, owner gap và dữ liệu stale. Tính coverage theo scope rõ ràng, chọn mẫu để xác minh recall, lập danh sách sai lệch có provenance và đề xuất chu kỳ discovery phù hợp với vòng đời tài sản.

## Kết luận

Asset discovery verification bảo đảm inventory đủ tin cậy để dùng trong quản lý bề mặt tấn công. Cần đối soát nhiều nguồn, định danh tài sản ổn định, xác minh owner và trạng thái, đo coverage cùng freshness, giữ provenance và xử lý bất đồng có kiểm soát. Inventory chỉ có giá trị khi phản ánh được cả tài sản tồn tại, tài sản tạm thời, điểm vào và quan hệ giữa các thành phần; vì vậy verification phải diễn ra liên tục theo vòng đời thay đổi của hệ thống.
