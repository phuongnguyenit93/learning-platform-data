# Vulnerability monitoring: theo dõi và xử lý rủi ro lỗ hổng liên tục

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vulnerability monitoring và vai trò của nó trong quản trị bề mặt tấn công.
- Kết hợp inventory tài sản, kết quả quét và thông tin tình báo để xác định hệ thống có thể bị ảnh hưởng.
- Phân biệt mức độ nghiêm trọng của lỗ hổng với mức rủi ro thực tế trong môi trường đang vận hành.
- Thiết kế quy trình tiếp nhận, xác minh, ưu tiên, giao xử lý và xác nhận khắc phục.
- Theo dõi lỗ hổng trên endpoint, máy chủ, ứng dụng, container, cloud và thành phần phụ thuộc.
- Xây dựng SLA, ngoại lệ có thời hạn, cảnh báo và chỉ số để duy trì việc giảm rủi ro.

## 2. Vulnerability monitoring là gì?

**Vulnerability monitoring (giám sát lỗ hổng)** là hoạt động liên tục thu thập, đối chiếu và đánh giá thông tin về lỗ hổng có thể ảnh hưởng tới tài sản của tổ chức. Hoạt động này giúp xác định tài sản nào đang chạy thành phần bị ảnh hưởng, mức độ phơi bày ra sao, có biện pháp giảm thiểu nào và ai chịu trách nhiệm khắc phục.

Một lần quét lỗ hổng chỉ phản ánh trạng thái tại thời điểm quét và trong phạm vi công cụ có thể quan sát. Sau đó, phần mềm có thể được cập nhật, tài sản mới được tạo, cấu hình thay đổi hoặc advisory mới được công bố. Vì vậy, tổ chức cần kết hợp quét định kỳ với các tín hiệu thay đổi và nguồn thông tin mới.

Vulnerability monitoring không chỉ là thu thập danh sách CVE. Một quy trình đầy đủ cần trả lời:

- Tài sản nào đang tồn tại và ai sở hữu?
- Tài sản đang chạy hệ điều hành, ứng dụng, package, image hoặc dịch vụ nào?
- Lỗ hổng nào mới được công bố hoặc có thay đổi về mức độ khai thác?
- Tài sản nào thực sự nằm trong dải phiên bản bị ảnh hưởng?
- Dịch vụ có phơi bày ra Internet, mạng nội bộ hay chỉ nằm trong môi trường hạn chế?
- Lỗ hổng có đường khai thác khả thi và tác động tới dữ liệu hoặc quyền nào?
- Biện pháp giảm thiểu, bản vá hoặc bản nâng cấp nào phù hợp?
- Ai cần xử lý, thời hạn nào áp dụng và bằng chứng nào xác nhận đã khắc phục?

### 2.1. Phân biệt scanning, monitoring và remediation

| Hoạt động | Mục tiêu | Kết quả |
|---|---|---|
| Vulnerability scanning | Kiểm tra tài sản hoặc phần mềm để tìm điểm yếu đã biết | Kết quả quét và phát hiện |
| Vulnerability monitoring | Theo dõi thay đổi của tài sản, advisory, mức khai thác và trạng thái phát hiện | Danh sách rủi ro cập nhật và cảnh báo |
| Triage | Xác minh, phân loại và ưu tiên phát hiện | Mức ưu tiên, owner và SLA |
| Remediation | Vá, nâng cấp, cấu hình lại hoặc áp dụng biện pháp giảm thiểu | Thay đổi khắc phục |
| Verification | Quét hoặc kiểm tra lại để xác nhận hiệu quả | Bằng chứng đóng phát hiện |

Quét là một nguồn dữ liệu của monitoring. Monitoring kết nối dữ liệu đó với tài sản, chủ sở hữu, bối cảnh khai thác và tiến độ xử lý. Remediation chỉ hoàn tất khi có bằng chứng xác minh.

### 2.2. Vulnerability monitoring trong quản lý bề mặt tấn công

Bề mặt tấn công thay đổi khi tổ chức triển khai dịch vụ mới, mở endpoint, thay đổi cấu hình cloud, cập nhật thư viện hoặc kết nối nhà cung cấp. Một lỗ hổng chỉ trở thành rủi ro thực tế khi gắn với tài sản và đường tiếp cận cụ thể.

Ví dụ, cùng một lỗ hổng trong thư viện có thể xuất hiện trong:

- API Internet-facing xử lý dữ liệu khách hàng.
- Worker nội bộ chỉ xử lý dữ liệu đã được kiểm tra.
- Image build dùng tạm trong pipeline.
- Artifact cũ không còn được triển khai.
- Hệ thống thử nghiệm có dữ liệu giả lập.

Mức ưu tiên có thể khác nhau giữa các trường hợp. Inventory chính xác và bản đồ luồng giúp phân biệt chúng.

## 3. Xây dựng nền tảng inventory để giám sát

### 3.1. Các nhóm tài sản cần theo dõi

- Máy trạm, laptop, máy chủ vật lý và máy ảo.
- Hệ điều hành, runtime, middleware và dịch vụ nền.
- Ứng dụng, API, web server và database.
- Container image, Kubernetes cluster, pod và serverless function.
- Cloud account, subscription, project, storage và network resource.
- Thiết bị mạng, firewall, VPN, gateway và thiết bị bảo mật.
- Dependency, package, binary, artifact và build runner.
- Thiết bị hoặc dịch vụ do nhà cung cấp quản lý nhưng có kết nối tới tổ chức.

Inventory cần bao phủ cả tài sản tạm thời và tài sản ít hoạt động. Một máy chủ cũ, image chưa xóa hoặc tài khoản cloud bị bỏ quên vẫn có thể tạo ra bề mặt tấn công.

### 3.2. Thuộc tính inventory quan trọng

| Thuộc tính | Mục đích |
|---|---|
| Asset ID | Định danh duy nhất và liên kết dữ liệu giữa các hệ thống |
| Hostname / resource ID | Tìm tài sản trong môi trường thực tế |
| Asset type | Endpoint, server, container, application, cloud resource |
| Owner | Nhóm hoặc người chịu trách nhiệm |
| Business criticality | Mức quan trọng đối với nghiệp vụ |
| Environment | Production, staging, development hoặc test |
| Exposure | Internet-facing, internal, restricted hoặc isolated |
| Platform and version | Hệ điều hành, runtime, package hoặc image |
| Network zone | Vùng mạng và ranh giới tin cậy |
| Data classification | Mức nhạy cảm của dữ liệu được xử lý |
| Last seen | Thời điểm gần nhất tài sản được quan sát |
| Scan coverage | Trạng thái, nguồn và thời điểm quét gần nhất |

Mỗi phát hiện cần liên kết tới asset ID ổn định. Hostname hoặc IP có thể thay đổi, tái sử dụng hoặc trùng lặp; không nên dùng chúng làm định danh duy nhất.

### 3.3. Kết hợp nhiều nguồn dữ liệu

Inventory có thể được tổng hợp từ:

- CMDB hoặc hệ thống quản lý tài sản.
- Cloud asset inventory và API quản lý tài nguyên.
- Endpoint management và EDR.
- Network discovery, DNS và flow log.
- Scanner agent và quét từ xa.
- Container registry, orchestration và runtime inventory.
- SBOM, package manager và pipeline build.
- Hệ thống quản lý cấu hình và IaC.
- Danh sách dịch vụ, ứng dụng và owner do các nhóm cung cấp.

Mỗi nguồn có độ trễ và mức độ chính xác khác nhau. Cần ghi nguồn, thời điểm cập nhật và quy tắc hợp nhất. Nếu một tài sản xuất hiện trong cloud inventory nhưng không có owner, đó là khoảng trống quản trị cần xử lý.

## 4. Nguồn tín hiệu vulnerability monitoring

### 4.1. Kết quả quét lỗ hổng

Quét có thể thực hiện theo nhiều cách:

- Agent trên endpoint hoặc máy chủ để thu thập package và cấu hình.
- Quét từ xa để kiểm tra dịch vụ, cổng và phiên bản có thể quan sát.
- Quét image và artifact trước khi phát hành.
- Quét dependency từ manifest, lockfile và SBOM.
- Quét cấu hình cloud, IaC và policy.
- Kiểm tra firmware hoặc phần mềm của thiết bị mạng khi có hỗ trợ.

Agent thường có thể nhìn thấy inventory package sâu hơn nhưng cần quản lý cài đặt, cập nhật và quyền của agent. Quét từ xa không cần agent trên mọi tài sản nhưng có thể không xác định được chính xác package hoặc cấu hình bên trong.

### 4.2. Advisory và threat intelligence

Nguồn thông tin có thể gồm:

- CVE và cơ sở dữ liệu lỗ hổng.
- Advisory của nhà cung cấp phần mềm và hệ điều hành.
- Cảnh báo từ CERT hoặc cơ quan an ninh mạng.
- Danh sách lỗ hổng đang bị khai thác trong thực tế.
- EPSS và dữ liệu về xu hướng khai thác.
- Thông tin về mã khai thác công khai hoặc chiến dịch tấn công.
- Cảnh báo package, image hoặc firmware bị thu hồi.

Ghi nhận nguồn và thời điểm cập nhật. Một advisory có thể được sửa sau khi công bố ban đầu; mức độ khai thác và phiên bản bị ảnh hưởng cũng có thể thay đổi.

### 4.3. Tín hiệu thay đổi từ môi trường

Monitoring cần tiếp nhận sự kiện như:

- Tài sản mới được tạo hoặc đăng ký.
- Một service được mở ra Internet hoặc đổi network route.
- Package, image hoặc runtime được cập nhật.
- Một endpoint hoặc cổng mới xuất hiện.
- Cấu hình bảo mật bị thay đổi.
- Một image cũ được triển khai lại.
- Tài sản ngừng gửi telemetry hoặc mất scan coverage.
- Một ứng dụng chuyển sang xử lý loại dữ liệu nhạy cảm hơn.

Sự kiện thay đổi giúp xác định thời điểm cần quét lại. Ví dụ, khi một service chuyển từ internal sang Internet-facing, các lỗ hổng tồn tại từ trước có thể cần được ưu tiên lại.

### 4.4. Chu kỳ thu thập phù hợp

Không phải mọi tài sản đều cần cùng tần suất quét. Cần xét:

- Mức độ quan trọng của tài sản.
- Mức phơi bày và khả năng tiếp cận.
- Tốc độ thay đổi của workload.
- Yêu cầu pháp lý hoặc hợp đồng.
- Khả năng của scanner và ảnh hưởng tới hiệu năng.
- Thời gian từ khi advisory mới được công bố tới khi cần đánh giá.

Có thể kết hợp quét định kỳ với quét theo sự kiện, ví dụ khi tạo tài sản, phát hành image hoặc thay đổi cấu hình mạng. Các tài sản trọng yếu và Internet-facing thường cần chu kỳ ngắn hơn.

## 5. Đối chiếu và xác minh phát hiện

### 5.1. Chuẩn hóa phát hiện

Các scanner có thể dùng tên package, CVE, hostname và mức độ khác nhau. Trước khi hợp nhất, chuẩn hóa:

- Asset ID và môi trường.
- Component identity, package URL và phiên bản.
- CVE hoặc advisory ID.
- Dải phiên bản bị ảnh hưởng.
- Scanner source và thời điểm phát hiện.
- Severity và dữ liệu exploitability.
- Trạng thái remediation và exception.
- Bằng chứng hoặc đường dẫn tham chiếu.

Không gộp hai phát hiện chỉ vì chúng có cùng CVE. Một tài sản có thể chứa nhiều phiên bản package hoặc nhiều thành phần độc lập bị ảnh hưởng.

### 5.2. Xác minh phiên bản và điều kiện

Trước khi mở ticket remediation, kiểm tra:

- Package có thực sự được cài đặt hoặc đóng gói không?
- Phiên bản có nằm trong dải bị ảnh hưởng không?
- Nhà phân phối có backport bản vá không?
- Advisory có yêu cầu cấu hình hoặc tính năng cụ thể không?
- Thành phần nằm trong runtime, build image hay chỉ trong source?
- Tài sản có đang hoạt động hoặc được triển khai không?
- Có bằng chứng nào cho thấy scanner nhận diện sai không?

Không kết luận một phát hiện là false positive chỉ vì chưa quan sát thấy khai thác. Lỗ hổng có thể tồn tại dù chưa có dấu hiệu bị lợi dụng.

### 5.3. Liên kết phát hiện với đường tấn công

Đánh giá khả năng khai thác theo bối cảnh:

- Dịch vụ có thể truy cập từ Internet hay chỉ từ vùng tin cậy?
- Có yêu cầu xác thực hoặc điều kiện đặc biệt trước khi khai thác không?
- Lỗ hổng có thể dẫn tới thực thi mã, đọc dữ liệu, từ chối dịch vụ hoặc leo thang quyền không?
- Thành phần có quyền truy cập secret, dữ liệu hoặc control plane nào?
- Có thể đi từ tài sản này tới tài sản quan trọng khác không?
- Có biện pháp giảm thiểu đang hoạt động không?

Kết hợp dữ liệu vulnerability với attack path giúp nhận diện một lỗ hổng trên tài sản trung gian có thể tạo đường tới hệ thống trọng yếu.

## 6. Ưu tiên theo rủi ro thực tế

### 6.1. Không chỉ dựa vào severity

CVSS mô tả đặc tính và mức độ nghiêm trọng của lỗ hổng. EPSS ước lượng khả năng khai thác trong thực tế. Danh sách lỗ hổng đang bị khai thác và thông tin threat intelligence cung cấp tín hiệu về mức độ cấp bách.

Ngoài ra, cần xét:

- Tài sản có quan trọng đối với nghiệp vụ không?
- Dịch vụ có phơi bày ra Internet hoặc mạng đối tác không?
- Dữ liệu được xử lý có nhạy cảm không?
- Có đường khai thác phù hợp với cấu hình thực tế không?
- Tài sản có quyền truy cập hệ thống khác không?
- Bản vá hoặc workaround đã có chưa?
- Việc cập nhật có nguy cơ gây gián đoạn nào?

Một lỗ hổng có severity cao trên tài sản không được triển khai có thể cần xác minh trạng thái trước. Một lỗ hổng có severity thấp hơn nhưng đang bị khai thác trên gateway Internet-facing có thể cần hành động khẩn cấp hơn.

### 6.2. Mô hình ưu tiên vận hành

| Mức | Tín hiệu | Hành động đề xuất |
|---|---|---|
| Khẩn cấp | Đang bị khai thác, tài sản trọng yếu phơi bày hoặc có đường khai thác trực tiếp | Cô lập hoặc giảm thiểu ngay, xử lý khẩn cấp |
| Cao | Severity cao, exposure rõ, ảnh hưởng tới dữ liệu hoặc quyền quan trọng | Giao owner và ưu tiên vá theo SLA ngắn |
| Trung bình | Có lỗ hổng đã xác minh nhưng khả năng tiếp cận hoặc tác động hạn chế | Lập kế hoạch cập nhật, theo dõi và xác minh |
| Thấp | Tác động thấp hoặc có biện pháp giảm thiểu đã kiểm chứng | Ghi nhận, giám sát và đánh giá lại khi thay đổi |

Mô hình này cần được tổ chức điều chỉnh theo appetite rủi ro và yêu cầu tuân thủ. Không dùng một ngưỡng điểm duy nhất cho mọi loại tài sản.

### 6.3. Xác định SLA

SLA nên quy định rõ:

- Thời gian xác minh phát hiện.
- Thời gian giao owner và lập kế hoạch.
- Thời hạn áp dụng biện pháp giảm thiểu.
- Thời hạn vá theo mức ưu tiên.
- Thời gian xác minh sau khắc phục.
- Quy trình xin ngoại lệ và cấp phê duyệt.

SLA bắt đầu từ thời điểm tổ chức tiếp nhận hoặc xác minh phát hiện theo quy định. Cần lưu timestamp để đo được thời gian xử lý thực tế.

## 7. Quy trình triage và remediation

### 7.1. Tiếp nhận và tạo finding

Mỗi finding nên có:

- Finding ID và asset ID.
- CVE/advisory hoặc mô tả vấn đề.
- Component và phiên bản.
- Severity, exploitability và exposure.
- Bằng chứng từ scanner hoặc advisory.
- Owner, environment và business criticality.
- Ngày phát hiện, lần xác minh gần nhất và SLA.
- Trạng thái xử lý.

### 7.2. Triage

Đội phụ trách xác minh phiên bản, điều kiện ảnh hưởng, khả năng khai thác và phạm vi tài sản. Nếu dữ liệu chưa đủ, trạng thái cần thể hiện rõ là chờ xác minh và có người chịu trách nhiệm.

Triage cũng cần kiểm tra xem cùng component có xuất hiện trên nhiều tài sản hay release khác nhau. Một package dùng chung có thể tạo nhiều finding cần xử lý theo một kế hoạch nâng cấp tập trung.

### 7.3. Remediation

Các biện pháp thường gồm:

- Vá hoặc nâng cấp package, runtime, hệ điều hành hay firmware.
- Thay thế component không còn được hỗ trợ.
- Tắt chức năng hoặc cấu hình dễ bị ảnh hưởng.
- Giới hạn truy cập mạng hoặc quyền tới khi có bản vá.
- Cô lập tài sản khỏi vùng có rủi ro cao.
- Gỡ tài sản hoặc image cũ không còn cần thiết.
- Khôi phục từ artifact đã xác minh nếu có dấu hiệu bị xâm phạm.

Biện pháp giảm thiểu tạm thời cần có ngày hết hạn và kế hoạch xử lý triệt để. Không để trạng thái tạm thời trở thành ngoại lệ vĩnh viễn.

### 7.4. Xác minh sau khắc phục

Một finding chỉ được đóng khi có bằng chứng:

- Phiên bản mới đã được cài hoặc artifact mới đã được triển khai.
- Scanner hoặc kiểm tra độc lập không còn báo phiên bản bị ảnh hưởng.
- Tài sản đúng đã được xác minh, không phải một tài sản khác cùng hostname.
- Cấu hình giảm thiểu có hiệu lực và không bị ghi đè.
- Không còn image hoặc instance cũ tiếp tục phục vụ.
- SLA, ticket và bằng chứng được cập nhật.

Đóng ticket sau khi tạo pull request hoặc hoàn tất lệnh nâng cấp trên một máy thử nghiệm không chứng minh production đã được sửa.

## 8. Quản lý ngoại lệ và rủi ro chưa thể khắc phục

Một số lỗ hổng chưa có bản vá hoặc không thể cập nhật ngay vì phụ thuộc tương thích, yêu cầu nghiệp vụ hoặc thiết bị cũ.

Mỗi ngoại lệ cần ghi:

- Tài sản, component và advisory.
- Lý do chưa thể khắc phục.
- Tác động và khả năng khai thác.
- Mức phơi bày và đường tiếp cận.
- Biện pháp giảm thiểu tạm thời.
- Người chịu trách nhiệm và người phê duyệt.
- Ngày hết hạn, lịch đánh giá lại và điều kiện đóng.

Ngoại lệ phải được đánh giá lại khi có bản vá, exploit mới, thay đổi exposure hoặc khi tài sản được đưa vào môi trường quan trọng hơn.

Nếu tài sản không còn được sử dụng, xác minh rằng nó đã được gỡ khỏi DNS, route, load balancer, registry, inventory và hệ thống quản lý. Chỉ đánh dấu retired trong một hệ thống không bảo đảm tài sản đã biến mất khỏi bề mặt tấn công.

## 9. Tự động hóa và tích hợp dữ liệu

### 9.1. Luồng xử lý tham khảo

Một hệ thống monitoring có thể tổ chức luồng như sau:

~~~yaml
workflow:
  - collect_asset_inventory
  - ingest_scan_results
  - ingest_new_advisories
  - normalize_components_and_assets
  - correlate_findings
  - enrich_with_exposure_and_exploitability
  - assign_risk_priority
  - create_or_update_remediation_ticket
  - verify_fix
  - update_asset_and_finding_status
~~~

Đây là mô tả luồng xử lý ở mức khái niệm. Tên bước và cách triển khai cần phù hợp với công cụ, nguồn dữ liệu và quy trình của tổ chức.

### 9.2. Nguyên tắc tích hợp

- Dùng asset ID ổn định để liên kết scanner, CMDB, cloud inventory và ticket.
- Giữ lại nguồn gốc và thời điểm của mỗi dữ liệu.
- Hợp nhất finding trùng lặp nhưng giữ quan hệ với từng tài sản và artifact.
- Đồng bộ trạng thái remediation hai chiều với hệ thống ticket.
- Không tự động đóng finding chỉ vì scanner không còn nhìn thấy tài sản.
- Có kiểm soát quyền cho tài khoản tích hợp và API token.
- Theo dõi lỗi ingestion, dữ liệu thiếu và pipeline bị gián đoạn.

### 9.3. Chất lượng dữ liệu và độ bao phủ

Các tình trạng cần cảnh báo:

- Tài sản không có owner.
- Tài sản quan trọng không được quét.
- Agent ngừng gửi dữ liệu.
- Scanner database quá cũ.
- Finding không có asset ID hoặc không xác định được phiên bản.
- Tài sản đã retired nhưng vẫn có kết nối hoặc dịch vụ đang hoạt động.
- Ticket quá hạn hoặc không có bằng chứng xác minh.
- Dữ liệu từ các scanner mâu thuẫn nhưng không được xử lý.

Một dashboard đẹp không chứng minh monitoring hiệu quả nếu nguồn dữ liệu không đầy đủ hoặc không được cập nhật.

## 10. Phát hiện lỗ hổng đang bị khai thác và xử lý khẩn cấp

Khi có thông tin về lỗ hổng đang bị khai thác, cần nhanh chóng xác định tổ chức có tài sản bị ảnh hưởng hay không.

Quy trình ưu tiên:

1. Xác minh advisory và nguồn thông tin.
2. Tìm component, phiên bản và tài sản liên quan trong inventory, SBOM và kết quả scan.
3. Xác định tài sản có phơi bày hoặc có đường khai thác phù hợp không.
4. Liên hệ owner và đội vận hành để xác nhận trạng thái thực tế.
5. Áp dụng bản vá hoặc biện pháp giảm thiểu theo hướng dẫn của nhà cung cấp.
6. Kiểm tra dấu hiệu khai thác trong log, endpoint, network và cloud audit.
7. Nếu có dấu hiệu bị xâm nhập, chuyển sang quy trình ứng phó sự cố.
8. Xác minh lại và cập nhật finding, ticket, asset inventory.

Không phải mọi tài sản có phiên bản bị ảnh hưởng đều đã bị khai thác. Cần tách trạng thái vulnerable, exposed, suspected exploitation và confirmed compromise để tránh kết luận sai.

## 11. Báo cáo và chỉ số hiệu quả

### 11.1. Chỉ số bao phủ

- Tỷ lệ tài sản có owner.
- Tỷ lệ tài sản quan trọng được quét.
- Tỷ lệ endpoint và workload gửi telemetry đúng hạn.
- Tỷ lệ artifact quan trọng có inventory hoặc SBOM.
- Tỷ lệ finding liên kết được với asset ID và owner.

### 11.2. Chỉ số xử lý

| Chỉ số | Ý nghĩa |
|---|---|
| Mean time to detect | Thời gian từ khi thông tin lỗ hổng xuất hiện tới khi tổ chức phát hiện tài sản bị ảnh hưởng |
| Mean time to triage | Thời gian từ khi finding được tiếp nhận tới khi xác minh và phân loại |
| Mean time to remediate | Thời gian từ khi finding được xác nhận tới khi khắc phục |
| SLA compliance | Tỷ lệ finding được xử lý trong thời hạn |
| Reopen rate | Tỷ lệ finding xuất hiện lại sau khi đóng |
| Exception age | Thời gian ngoại lệ còn hiệu lực |
| Exploited vulnerability backlog | Số finding liên quan tới lỗ hổng đang bị khai thác chưa xử lý |
| Verification coverage | Tỷ lệ remediation có bằng chứng xác minh |

Đo theo mức ưu tiên, loại tài sản và nhóm owner. Một con số trung bình toàn tổ chức có thể che khuất tồn đọng nghiêm trọng ở một nhóm hệ thống.

### 11.3. Báo cáo cho các nhóm liên quan

- **Đội kỹ thuật:** package, phiên bản, bằng chứng, hướng nâng cấp và test cần chạy.
- **Chủ sở hữu dịch vụ:** exposure, tác động nghiệp vụ, SLA và quyết định cần thực hiện.
- **Đội bảo mật:** xu hướng khai thác, đường tấn công, ngoại lệ và khoảng trống coverage.
- **Lãnh đạo:** mức rủi ro, tồn đọng trọng yếu, xu hướng khắc phục và các quyết định cần hỗ trợ.

Báo cáo cần phân biệt số finding với số tài sản và số lỗ hổng duy nhất. Một CVE xuất hiện trên nhiều máy chủ không nên bị đếm như một finding duy nhất nếu mỗi tài sản cần owner và hành động riêng.

## 12. Checklist vulnerability monitoring

- [ ] Inventory có asset ID, owner, environment, exposure và criticality.
- [ ] Tài sản vật lý, ảo, cloud, container, endpoint và dependency được bao phủ.
- [ ] Có nguồn scanner, advisory và threat intelligence được ghi nhận.
- [ ] Kết quả scan gắn với thời điểm, phiên bản công cụ và dữ liệu advisory.
- [ ] Finding được chuẩn hóa và liên kết tới đúng asset, component và version.
- [ ] Rủi ro được ưu tiên theo severity, exploitability, exposure và tác động.
- [ ] Có quy trình triage, owner, SLA và ticket remediation.
- [ ] Có cơ chế xử lý lỗ hổng đang bị khai thác.
- [ ] Ngoại lệ có bằng chứng, biện pháp giảm thiểu, người phê duyệt và ngày hết hạn.
- [ ] Remediation được xác minh trên tài sản hoặc artifact thực tế.
- [ ] Có giám sát finding tái xuất hiện và tài sản mất scan coverage.
- [ ] Dashboard thể hiện cả coverage, backlog, SLA và chất lượng dữ liệu.
- [ ] Quy trình được rà soát khi có thay đổi về tài sản, exposure hoặc nhà cung cấp.

## 13. Bài tập tự kiểm tra

**Bài tập 1 — Tài sản mới và lỗ hổng cũ**

Một máy chủ mới được triển khai từ image cũ. Advisory về một lỗ hổng nghiêm trọng đã được công bố trước đó. Hãy mô tả cách monitoring phát hiện máy chủ, liên kết với advisory, xác định owner và ưu tiên xử lý.

**Gợi ý:** kết hợp cloud inventory, image digest, package inventory, advisory, exposure, criticality và scan result. Không dựa vào việc image từng được quét trong quá khứ.

**Bài tập 2 — Lỗ hổng đang bị khai thác**

Một advisory mới cho biết một lỗ hổng đang bị khai thác. Hãy lập các bước tìm tài sản bị ảnh hưởng, đánh giá exposure, áp dụng giảm thiểu và xác minh sau khắc phục.

**Gợi ý:** lưu nguồn và thời điểm advisory, tìm component/version trong inventory và SBOM, xác minh tài sản, liên hệ owner, áp dụng bản vá hoặc workaround, tìm dấu hiệu khai thác và kiểm tra lại.

**Bài tập 3 — Đánh giá dashboard**

Một dashboard báo số lỗ hổng nghiêm trọng đã giảm mạnh, nhưng nhiều endpoint ngừng gửi dữ liệu và nhiều finding bị đóng do không còn quan sát thấy tài sản. Hãy phân tích vì sao chỉ số có thể gây hiểu nhầm và đề xuất chỉ số bổ sung.

**Gợi ý:** theo dõi scan coverage, last seen, asset reconciliation, closure reason, verification coverage và tỷ lệ finding bị reopen.

## 14. Kết luận

Vulnerability monitoring kết nối inventory tài sản, kết quả quét, advisory và thông tin khai thác để xác định rủi ro đang tồn tại trong môi trường thực tế. Một quy trình hiệu quả phải duy trì độ bao phủ, liên kết finding với đúng tài sản và owner, ưu tiên theo exposure và tác động, giao SLA rõ ràng, xác minh remediation và theo dõi ngoại lệ. Giám sát theo sự kiện cùng quét định kỳ giúp tổ chức phát hiện thay đổi nhanh hơn và giảm thời gian tồn tại của lỗ hổng trên bề mặt tấn công.
