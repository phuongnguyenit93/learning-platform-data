# Cập nhật, thay thế và thu hồi tài nguyên theo vòng đời

Internal Developer Platform (IDP) giúp lập trình viên yêu cầu và sử dụng hạ tầng theo những lộ trình chuẩn. Tuy nhiên, cấp phát tài nguyên chỉ là bước đầu. Trong suốt vòng đời dịch vụ, nhóm phát triển cần thay đổi cấu hình, tăng hoặc giảm năng lực, nâng cấp phiên bản, chuyển sang tài nguyên mới và cuối cùng thu hồi những thành phần không còn cần thiết.

Các thao tác này có thể ảnh hưởng tới dữ liệu, kết nối, workload đang chạy, chi phí và các dịch vụ phụ thuộc. Một thay đổi cấu hình nhỏ có thể áp dụng trực tiếp; một thay đổi không tương thích có thể buộc phải tạo tài nguyên mới và chuyển dữ liệu; một tài nguyên đã ngừng sử dụng cần được thu hồi sau khi xác minh không còn consumer và đáp ứng yêu cầu lưu giữ.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, quản lý vòng đời tài nguyên cần kết hợp mô hình khai báo, workflow provisioning, service catalog, policy, kiểm soát quyền và quy trình vận hành. Bài học này phân biệt cập nhật, thay thế và thu hồi; trình bày cách lập kế hoạch thay đổi an toàn và xác minh kết quả ở từng giai đoạn.

## 1. Ba loại thao tác trong vòng đời tài nguyên

Một tài nguyên hạ tầng thường đi qua nhiều trạng thái: được yêu cầu, cấp phát, đưa vào sử dụng, thay đổi, thay thế hoặc ngừng hoạt động. Ba loại thao tác cần được phân biệt vì chúng có rủi ro và cách xử lý khác nhau.

| Thao tác | Ý nghĩa | Ví dụ | Rủi ro chính |
|---|---|---|---|
| Cập nhật (update) | Thay đổi thuộc tính của tài nguyên hiện có | Tăng dung lượng volume, thay đổi cấu hình autoscaling, nâng phiên bản được hỗ trợ tại chỗ | Gián đoạn, cấu hình sai, thay đổi không tương thích |
| Thay thế (replace) | Tạo tài nguyên mới rồi chuyển workload hoặc phụ thuộc sang tài nguyên mới; sau đó xử lý tài nguyên cũ | Chuyển database sang instance mới, thay load balancer hoặc đổi loại storage | Mất dữ liệu, lỗi cutover, hai tài nguyên cùng tồn tại và phát sinh chi phí |
| Thu hồi (decommission / destroy) | Ngừng sử dụng và giải phóng tài nguyên khi không còn cần thiết | Xóa môi trường thử nghiệm, thu hồi database của dịch vụ đã retired | Xóa nhầm, bỏ sót consumer, vi phạm retention hoặc để sót quyền và chi phí |

Một thay đổi có thể bắt đầu như update nhưng hệ thống provisioning xác định cần replace. Ví dụ, một thuộc tính của resource provider không thể thay đổi sau khi tạo. Công cụ IaC có thể đề xuất hủy resource cũ và tạo resource mới. Vì vậy, đội nền tảng cần xem kế hoạch thay đổi (plan) và hiểu rõ tác động thực tế trước khi áp dụng.

## 2. Quản lý vòng đời bằng desired state và observed state

Trong mô hình hạ tầng khai báo (declarative infrastructure), nhóm mô tả trạng thái mong muốn (desired state): loại tài nguyên, kích thước, vùng, phiên bản, quyền và các thuộc tính cần duy trì. Công cụ provisioning hoặc controller so sánh trạng thái mong muốn với trạng thái quan sát được (observed state), sau đó xác định hành động cần thực hiện.

- **Desired state:** cấu hình mà chủ sở hữu yêu cầu hệ thống duy trì.
- **Observed state:** trạng thái thực tế mà provider, orchestrator hoặc inventory đang quan sát.
- **Drift:** khác biệt giữa trạng thái mong muốn và trạng thái thực tế.
- **Reconciliation:** quá trình phát hiện và xử lý khác biệt để đưa hệ thống về trạng thái được chấp nhận.

Ví dụ, cấu hình khai báo database có dung lượng 500 GiB nhưng tài nguyên thực tế đang là 300 GiB. Controller có thể đề xuất cập nhật dung lượng. Ngược lại, nếu một người sửa trực tiếp cấu hình trên cloud console, observed state có thể khác desired state. Đây là drift và cần được phát hiện trước khi một lần apply tiếp theo ghi đè thay đổi hoặc tạo ra tác động không mong muốn.

### 2.1. Nguồn có thẩm quyền của cấu hình

Với tài nguyên được quản lý bằng IaC hoặc GitOps, repository cấu hình có thể là nơi lưu desired state. Công cụ provisioning và provider phản ánh observed state. Service catalog lưu metadata, owner và quan hệ; nó không nhất thiết là nơi chỉnh sửa mọi thuộc tính hạ tầng.

Hãy xác định rõ nơi được phép thay đổi từng thuộc tính. Nếu nhóm sửa trực tiếp tài nguyên ngoài workflow, cần có quy trình import hoặc cập nhật cấu hình khai báo để tránh drift kéo dài. Với thay đổi khẩn cấp, ghi nhận người thực hiện, lý do và kế hoạch đưa cấu hình về nguồn có thẩm quyền.

### 2.2. Phát hiện drift trước khi thay đổi

Trước khi update hoặc replace, hãy làm mới trạng thái từ provider, kiểm tra thay đổi ngoài luồng và so sánh với cấu hình đang được quản lý. Nếu có drift, cần hiểu ai đã thay đổi, tại sao và liệu thay đổi đó có hợp lệ hay không.

Không nên áp dụng một kế hoạch có hành động phá hủy khi chưa giải thích được drift. Có thể cần import tài nguyên, cập nhật khai báo hoặc khôi phục cấu hình được phê duyệt trước khi tiếp tục.

## 3. Phân loại tài nguyên trước khi lập kế hoạch

Mức độ an toàn của update, replace và decommission phụ thuộc vào đặc tính tài nguyên. Cần xác định ít nhất các thuộc tính sau:

| Thuộc tính | Câu hỏi cần trả lời | Vì sao quan trọng |
|---|---|---|
| Loại tài nguyên | Compute, database, storage, network, secret hay dịch vụ dùng chung? | Xác định cơ chế thay đổi và giới hạn của provider |
| Tính trạng thái | Stateless hay chứa dữ liệu/trạng thái cần giữ? | Quyết định có cần migration, backup hoặc drain |
| Mức quan trọng | Development, staging hay production? | Xác định mức kiểm soát và thời điểm thay đổi |
| Phân loại dữ liệu | Có dữ liệu nhạy cảm hoặc nghĩa vụ lưu giữ không? | Quyết định quyền, backup, retention và phê duyệt |
| Consumer và dependency | Dịch vụ nào đang sử dụng? | Tránh gây gián đoạn hoặc xóa nhầm |
| Khả năng thay đổi | Thuộc tính có thể cập nhật tại chỗ không? | Xác định update hay replace |
| Khả năng khôi phục | Có backup, snapshot hoặc cấu hình cũ không? | Xác định phương án rollback hoặc recovery |
| Chi phí | Tài nguyên mới và cũ có thể tồn tại đồng thời bao lâu? | Dự báo chi phí trong giai đoạn chuyển đổi |
| Owner và operator | Ai chịu trách nhiệm sử dụng và ai vận hành? | Định tuyến review, thông báo và xử lý sự cố |

Tài nguyên stateful như database, object storage hoặc queue thường cần kiểm soát dữ liệu và consumer kỹ hơn tài nguyên stateless như một nhóm worker có thể tái tạo. Tuy nhiên, một workload stateless vẫn có thể giữ trạng thái trong volume, session store hoặc queue bên ngoài. Phân loại phải dựa trên kiến trúc thực tế, không chỉ dựa vào tên resource.

## 4. Khi nào nên cập nhật tại chỗ?

Update tại chỗ phù hợp khi provider hỗ trợ thay đổi thuộc tính mà không cần thay thế định danh tài nguyên, và tác động có thể được kiểm soát. Ví dụ:

- Tăng kích thước một số loại volume hoặc database storage được hỗ trợ.
- Điều chỉnh CPU, memory hoặc autoscaling threshold.
- Thay đổi tag, metadata hoặc nhãn phân bổ chi phí.
- Cập nhật cấu hình backup, retention hoặc lịch bảo trì.
- Điều chỉnh số replica hoặc giới hạn tài nguyên trong workload.
- Thay đổi rule có phạm vi nhỏ mà không làm gián đoạn consumer.

Không phải mọi update đều không gián đoạn. Một thay đổi có thể yêu cầu restart, failover, reconfiguration hoặc thời gian bảo trì. Trước khi thực hiện, hãy kiểm tra tài liệu và hành vi của provider đối với đúng loại resource và thuộc tính đang thay đổi.

### 4.1. Lập plan và xem diff

Một workflow update nên tạo bản kế hoạch thể hiện:

- Thuộc tính hiện tại và giá trị mong muốn.
- Những resource sẽ được cập nhật.
- Những resource phụ thuộc bị ảnh hưởng.
- Hành động có thể gây restart, recreate hoặc downtime.
- Thay đổi về quyền, mạng, backup và chi phí.
- Điều kiện tiên quyết và bước xác minh sau khi áp dụng.

Nếu công cụ IaC báo `replace` hoặc `destroy/create` thay vì `update`, hãy xử lý như một kế hoạch thay thế. Không dựa vào tên lệnh hoặc ý định người dùng để kết luận thao tác là an toàn.

### 4.2. Thứ tự thay đổi

Thay đổi các thành phần theo dependency graph. Ví dụ, nếu ứng dụng cần một schema mới trước khi dùng cột mới, database migration phải được triển khai theo thứ tự tương thích với phiên bản ứng dụng. Nếu đổi endpoint database, cần bảo đảm secret hoặc cấu hình kết nối mới được cập nhật trước khi workload chuyển sang endpoint đó.

### 4.3. Cập nhật theo từng giai đoạn

Với thay đổi ảnh hưởng nhiều workload, có thể triển khai theo canary hoặc từng nhóm. Theo dõi health check, error rate, latency và tài nguyên sau mỗi giai đoạn. Chỉ mở rộng phạm vi khi các điều kiện xác minh đạt.

## 5. Khi nào cần thay thế tài nguyên?

Replace phù hợp khi tài nguyên hiện tại không thể cập nhật thuộc tính cần thiết, cần chuyển sang loại hoặc vùng khác, đã hết thời gian hỗ trợ, có vấn đề về bảo mật hoặc cần tách biệt lại ranh giới vận hành.

Ví dụ:

- Chuyển database sang engine hoặc major version mới không hỗ trợ nâng cấp tại chỗ.
- Chuyển volume sang loại storage mới với đặc tính hiệu năng khác.
- Thay load balancer hoặc gateway do thay đổi kiến trúc mạng.
- Chuyển workload sang node pool mới để đáp ứng yêu cầu cách ly.
- Thay một dịch vụ dùng chung đã hết hỗ trợ bằng dịch vụ mới.
- Tạo lại credential hoặc certificate khi cần thay đổi cơ chế tin cậy.

Thay thế thường bao gồm tạo mới, cấu hình, đồng bộ dữ liệu hoặc trạng thái, chuyển traffic/consumer, xác minh và thu hồi tài nguyên cũ. Với tài nguyên stateful, bước migration và cutover là phần trọng yếu.

## 6. Chiến lược thay thế: create-before-destroy và destroy-before-create

### 6.1. Create-before-destroy

Tạo tài nguyên mới trước, xác minh nó sẵn sàng, chuyển consumer sang tài nguyên mới rồi mới thu hồi tài nguyên cũ. Đây thường là cách phù hợp khi cần giảm downtime và có thể chạy song song hai tài nguyên trong một khoảng thời gian.

Ưu điểm:

- Có thể kiểm tra tài nguyên mới trước khi chuyển traffic.
- Giảm thời gian gián đoạn khi cutover được chuẩn bị tốt.
- Có cơ hội quay lại tài nguyên cũ nếu điều kiện rollback còn đáp ứng.

Hạn chế:

- Tốn thêm chi phí trong thời gian hai tài nguyên cùng tồn tại.
- Có thể cần đồng bộ dữ liệu hoặc trạng thái giữa hai bên.
- Không phải mọi tài nguyên đều cho phép chạy song song hoặc dùng cùng một định danh.

### 6.2. Destroy-before-create

Thu hồi tài nguyên cũ trước rồi mới tạo tài nguyên mới. Cách này có thể cần thiết khi provider không cho phép hai tài nguyên cùng tồn tại do tên duy nhất, giới hạn quota hoặc ràng buộc kỹ thuật.

Rủi ro là downtime dài hơn và không còn đường quay lại nhanh nếu tạo mới thất bại. Chỉ dùng khi đã có backup/restore được kiểm chứng, cửa sổ thay đổi phù hợp, phương án phục hồi và sự chấp thuận cần thiết.

### 6.3. Chọn chiến lược

| Yếu tố | Create-before-destroy | Destroy-before-create |
|---|---|---|
| Downtime | Có thể thấp hơn nếu cutover chuẩn bị tốt | Thường cao hơn |
| Chi phí tạm thời | Cao hơn do chạy song song | Có thể thấp hơn |
| Khả năng kiểm thử trước | Có thể kiểm thử resource mới trước cutover | Hạn chế hơn |
| Khả năng rollback | Có thể giữ resource cũ trong thời gian chuyển đổi | Phụ thuộc backup/restore hoặc khả năng tạo lại |
| Ràng buộc tên/quota | Cần đủ capacity và tên/định danh mới | Có thể phù hợp khi phải giải phóng định danh hoặc quota trước |

Không có chiến lược đúng cho mọi tài nguyên. Quyết định cần dựa trên downtime cho phép, dữ liệu, khả năng chạy song song, chi phí và giới hạn provider.

## 7. Migration dữ liệu và trạng thái

Với database, storage hoặc queue, thay thế tài nguyên không chỉ là tạo một resource mới. Cần chuyển dữ liệu và đảm bảo ứng dụng có thể tiếp tục hoạt động đúng.

### 7.1. Backup và restore

Trước thay đổi có nguy cơ mất dữ liệu, xác nhận backup gần nhất, phạm vi dữ liệu, thời gian khôi phục (RTO) và điểm khôi phục (RPO). Một backup chỉ có giá trị khi quá trình restore đã được kiểm thử và người vận hành biết cách thực hiện.

Không nên coi việc tạo snapshot là bằng chứng đã có khả năng khôi phục. Cần kiểm tra snapshot hoàn tất, có thể truy cập, đúng encryption key, đúng vùng và phù hợp với yêu cầu retention.

### 7.2. Snapshot hoặc copy một lần

Đối với dữ liệu ít thay đổi hoặc chấp nhận cửa sổ dừng ghi, có thể tạo snapshot hoặc copy dữ liệu sang tài nguyên mới. Sau khi copy, cần xác minh số lượng bản ghi, checksum hoặc các kiểm tra toàn vẹn phù hợp trước cutover.

### 7.3. Replication và đồng bộ liên tục

Với hệ thống cần downtime thấp, có thể dùng replication hoặc đồng bộ thay đổi liên tục. Quy trình thường gồm tải dữ liệu ban đầu, đồng bộ phần thay đổi tiếp theo, kiểm tra replication lag, tạm dừng ghi trong thời gian cutover và xác nhận hai bên đã nhất quán theo điều kiện được định nghĩa.

### 7.4. Schema migration tương thích

Nếu thay đổi database schema cùng lúc với thay đổi ứng dụng, nên ưu tiên chiến lược tương thích ngược và xuôi theo từng giai đoạn. Một mẫu phổ biến:

1. Thêm schema mới theo cách phiên bản ứng dụng cũ vẫn hoạt động.
2. Triển khai ứng dụng có thể đọc/ghi theo cấu trúc mới nhưng vẫn tương thích trong giai đoạn chuyển tiếp.
3. Chuyển dữ liệu hoặc backfill.
4. Xác minh dữ liệu và hành vi ứng dụng.
5. Chuyển toàn bộ traffic sang phiên bản mới.
6. Chỉ xóa trường hoặc cấu trúc cũ sau khi không còn consumer và thời gian rollback đã kết thúc.

Không nên xóa cột hoặc đổi kiểu dữ liệu không tương thích trong cùng một bước với việc triển khai ứng dụng nếu các phiên bản cũ vẫn đang chạy.

### 7.5. Queue và message stream

Khi thay broker hoặc queue, cần xác định cách chuyển consumer offset, message đang chờ, retry queue, dead-letter queue và thứ tự xử lý. Nếu publish sang cả hai hệ thống trong thời gian chuyển đổi, cần tránh xử lý trùng hoặc mất message. Cutover chỉ hoàn tất khi producer và consumer đã chuyển đúng, backlog được xử lý và dữ liệu cần thiết đã được xác minh.

## 8. Cutover và xác minh sau thay thế

Cutover là thời điểm chuyển consumer hoặc traffic từ tài nguyên cũ sang tài nguyên mới. Một kế hoạch cutover nên xác định:

- Điều kiện sẵn sàng của resource mới.
- Cách chuyển endpoint, DNS, secret, connection string hoặc route.
- Thời gian đồng bộ cuối và thời điểm dừng ghi nếu cần.
- Người có quyền quyết định tiếp tục hoặc dừng cutover.
- Health check, smoke test và chỉ số cần quan sát.
- Cửa sổ giữ tài nguyên cũ trước khi thu hồi.
- Điều kiện rollback và giới hạn dữ liệu có thể mất.

Sau khi chuyển, xác minh ít nhất:

1. Consumer kết nối tới đúng tài nguyên mới.
2. Health check và các kiểm thử nghiệp vụ quan trọng đạt.
3. Dữ liệu, message hoặc trạng thái cần thiết đã được chuyển đầy đủ.
4. Latency, error rate, throughput và saturation nằm trong ngưỡng chấp nhận.
5. Backup, monitoring, alert và runbook đã được cập nhật.
6. Service catalog và resource inventory phản ánh đúng quan hệ mới.
7. Không còn traffic hoặc consumer ngoài dự kiến trên tài nguyên cũ.

Không nên thu hồi resource cũ ngay khi DNS hoặc cấu hình đã đổi. Hãy giữ một khoảng quan sát phù hợp với rủi ro và xác minh không còn consumer. Thời gian giữ cần được giới hạn để tránh chi phí tồn dư và không được vi phạm yêu cầu bảo mật hoặc retention.

## 9. Thu hồi tài nguyên theo vòng đời

Thu hồi (decommission) là quy trình kết thúc việc sử dụng tài nguyên, bảo đảm dữ liệu, quyền, quan hệ và chi phí được xử lý đúng. Nó khác với việc xóa một resource bằng một lệnh đơn lẻ.

### 9.1. Điều kiện bắt đầu thu hồi

Yêu cầu thu hồi cần xác định:

- Resource ID và owner.
- Dịch vụ, môi trường và consumer liên quan.
- Lý do và thời điểm ngừng.
- Dữ liệu cần backup, archive hoặc xóa.
- Yêu cầu retention, legal hold hoặc audit.
- Credential, certificate, network rule và integration cần thu hồi.
- Chi phí đang phát sinh và bên chịu trách nhiệm.
- Phê duyệt cần thiết theo loại tài nguyên và mức rủi ro.

Không nên bắt đầu xóa chỉ dựa trên việc tài nguyên không có traffic trong một khoảng thời gian. Tài nguyên có thể phục vụ batch job định kỳ, backup hoặc kịch bản khôi phục.

### 9.2. Xác minh dependency và consumer

Kiểm tra service catalog, resource inventory, cấu hình khai báo, network flow, log truy cập, lịch tác vụ và xác nhận của owner. Các nguồn quan sát có thể không đầy đủ, do đó dependency quan trọng cần được xác minh với nhóm sở hữu.

Với tài nguyên dùng chung, phải xác định tất cả consumer và chuyển họ sang tài nguyên khác trước khi thu hồi. Không để workflow của một dịch vụ xóa resource đang được dịch vụ khác sử dụng.

### 9.3. Ngừng nhận công việc mới và drain

Trước khi xóa, dừng producer hoặc traffic mới, chờ request đang chạy hoàn tất, xử lý backlog và chuyển consumer. Với workload, có thể drain node hoặc giảm replica theo quy trình. Với queue, cần xác minh message còn tồn tại và quyết định xử lý, chuyển hoặc lưu trữ.

### 9.4. Xử lý dữ liệu

Tùy chính sách, dữ liệu có thể được backup, archive, chuyển sang owner mới hoặc xóa. Cần xác định thời hạn lưu giữ, vùng lưu trữ, encryption key, quyền truy cập archive và thời điểm xóa cuối cùng. Nếu có legal hold hoặc yêu cầu điều tra, không được xóa dữ liệu liên quan trước khi được giải phóng khỏi nghĩa vụ đó.

### 9.5. Thu hồi quyền và tích hợp

Thu hồi service account, secret, token, certificate, IAM binding, network rule, DNS record, webhook, scheduled job và quyền truy cập không còn cần thiết. Cần kiểm tra credential dùng chung để không thu hồi nhầm quyền của dịch vụ khác.

### 9.6. Xóa resource và đóng hồ sơ

Sau khi các điều kiện đạt, thực hiện destroy qua workflow có kiểm soát. Xác minh resource không còn tồn tại hoặc đã chuyển sang trạng thái archived theo policy. Cập nhật catalog, inventory, chi phí, trạng thái dịch vụ và audit record. Kiểm tra sau một chu kỳ billing để phát hiện tài nguyên phụ còn sót.

## 10. Workflow cập nhật, thay thế và thu hồi

Mỗi loại thao tác nên có workflow và trạng thái phù hợp. Một luồng tổng quát có thể như sau:

```mermaid
flowchart TD
    A[Nhận yêu cầu thay đổi] --> B[Xác thực owner và quyền]
    B --> C[Đọc desired/observed state và drift]
    C --> D[Phân tích dependency, policy và chi phí]
    D --> E[Lập plan và đánh giá tác động]
    E --> F{Update, replace hay decommission?}
    F -->|Update| G[Áp dụng thay đổi tại chỗ]
    F -->|Replace| H[Tạo resource mới và migration]
    H --> I[Cutover và xác minh]
    F -->|Decommission| J[Drain, xử lý dữ liệu và thu hồi quyền]
    I --> K[Thu hồi resource cũ khi đủ điều kiện]
    G --> L[Kiểm tra trạng thái thực tế]
    K --> L
    J --> L
    L --> M[Cập nhật catalog và inventory]
    M --> N[Đóng yêu cầu và audit]
```

### 10.1. Trạng thái workflow gợi ý

| Trạng thái | Ý nghĩa |
|---|---|
| `requested` | Yêu cầu được gửi |
| `validating` | Kiểm tra owner, quyền, policy và dữ liệu |
| `planning` | Tạo plan và xác định tác động |
| `pending_approval` | Chờ phê duyệt nếu policy yêu cầu |
| `ready` | Điều kiện tiên quyết đã đạt |
| `applying` | Đang update hoặc tạo resource mới |
| `migrating` | Đang chuyển dữ liệu hoặc trạng thái |
| `cutover_pending` | Chờ xác nhận chuyển consumer/traffic |
| `verifying` | Kiểm tra kết quả sau thay đổi |
| `decommissioning` | Đang drain và thu hồi resource cũ |
| `completed` | Kết quả đã được xác minh và catalog cập nhật |
| `failed` | Thao tác thất bại; có thể cần rollback, compensation hoặc xử lý thủ công |
| `partially_completed` | Một số bước đã thành công, còn bước cần tiếp tục xử lý |
| `cancelled` | Dừng trước khi có side effect cần xử lý |

Đừng đánh dấu workflow hoàn tất chỉ vì lệnh IaC trả về thành công. Cần xác minh trạng thái thực tế, quan hệ phụ thuộc và kết quả vận hành. Với replace, trạng thái `completed` chỉ nên đạt khi consumer đã chuyển và resource cũ được xử lý theo kế hoạch.

## 11. Rollback, recovery và forward fix

Rollback đưa hệ thống về một cấu hình hoặc phiên bản trước đó. Recovery khôi phục khả năng hoạt động hoặc dữ liệu sau sự cố. Forward fix áp dụng một thay đổi mới để sửa trạng thái hiện tại mà không quay lại hoàn toàn.

| Cách xử lý | Phù hợp khi | Giới hạn |
|---|---|---|
| Rollback cấu hình | Thay đổi có thể đảo ngược và trạng thái cũ vẫn tương thích | Có thể không đảo ngược dữ liệu đã ghi hoặc thay đổi bên ngoài |
| Restore từ backup | Dữ liệu bị mất/hỏng và backup đáp ứng RPO/RTO | Có thể mất các thay đổi sau điểm backup; cần kiểm thử restore |
| Failover | Có bản sao hoặc vùng dự phòng sẵn sàng | Cần đồng bộ và kiểm tra tính nhất quán |
| Forward fix | Trạng thái mới không thể quay lại an toàn hoặc schema đã tiến triển | Cần thiết kế và triển khai một thay đổi sửa lỗi khác |
| Compensation | Một bước trong workflow phân tán đã tạo side effect | Không phải lúc nào cũng khôi phục hoàn toàn trạng thái ban đầu |

Trước khi thay đổi, hãy xác định rollback có khả thi không, ai quyết định kích hoạt và giới hạn dữ liệu có thể mất. Với migration database, rollback ứng dụng không đồng nghĩa có thể rollback schema hoặc dữ liệu. Một số thay đổi cần forward-compatible migration và kế hoạch phục hồi riêng.

## 12. Bảo vệ an toàn khi thực thi IaC

Infrastructure as Code giúp thay đổi lặp lại và có thể review, nhưng một lệnh apply hoặc destroy vẫn có thể gây tác động lớn. Nền tảng nên thiết kế guardrail ở cả bước lập plan và bước thực thi.

- **Review plan:** hiển thị rõ resource sẽ được tạo, cập nhật, thay thế hoặc xóa.
- **Phân quyền:** giới hạn ai được thay đổi production, network, identity, dữ liệu hoặc tài nguyên dùng chung.
- **Approval theo rủi ro:** yêu cầu phê duyệt cho hành động phá hủy, vượt quota hoặc ảnh hưởng nhiều consumer theo policy.
- **State locking:** tránh hai workflow cùng sửa một state hoặc resource set đồng thời.
- **Version control:** lưu cấu hình, module và provider version; review thay đổi trước khi merge.
- **Secret handling:** không ghi credential vào state hoặc log ở dạng không được bảo vệ; dùng secret backend phù hợp.
- **Policy as code:** kiểm tra vùng, tag, encryption, network exposure, backup và quota trước apply.
- **Drift detection:** phát hiện thay đổi ngoài workflow và yêu cầu xử lý trước khi áp dụng kế hoạch nguy hiểm.
- **Blast-radius limit:** chia thay đổi lớn thành nhiều đợt và giới hạn số resource bị tác động trong một lần.
- **Audit:** lưu người yêu cầu, người duyệt, plan, phiên bản cấu hình, thời điểm và kết quả.

### 12.1. Bảo vệ thao tác destroy

Destroy cần được kiểm soát chặt hơn update thông thường. Có thể yêu cầu xác nhận resource ID, owner, môi trường, dependency và retention; sử dụng deletion protection hoặc policy deny cho resource quan trọng; yêu cầu phê duyệt độc lập; và đặt khoảng chờ trước khi xóa cuối cùng khi phù hợp.

Không nên dựa vào một hộp thoại “Are you sure?” như kiểm soát duy nhất. Giao diện xác nhận chỉ giúp tránh thao tác nhầm; policy và quyền ở phía server mới thực thi ranh giới bảo vệ.

### 12.2. State file và locking

Với công cụ IaC lưu state, cần bảo vệ tính toàn vẹn, quyền đọc/ghi và cơ chế lock. Hai workflow cùng sửa một state có thể tạo ra plan dựa trên trạng thái cũ hoặc ghi đè kết quả của nhau. Lock cần được giải phóng an toàn khi worker chết, đồng thời có quy trình xử lý lock bị bỏ quên.

## 13. Ví dụ: thay database của `invoice-api`

Giả sử `invoice-api` đang dùng database staging cũ và cần chuyển sang loại instance mới có hiệu năng tốt hơn. Dữ liệu staging có thể được tái tạo nhưng vẫn cần giữ trong thời gian kiểm thử tích hợp.

**Khảo sát và lập plan.** Nhóm xác nhận owner, consumer, kích thước dữ liệu, connection string, backup và giới hạn downtime. Công cụ IaC cho biết thay đổi loại instance yêu cầu replace thay vì update tại chỗ. Catalog được kiểm tra để tìm các dịch vụ và pipeline đang dùng database.

**Tạo database mới.** Workflow cấp database mới, áp dụng encryption, network policy, backup và quyền truy cập. Tài nguyên được đăng ký với trạng thái chuẩn bị, chưa chuyển consumer.

**Đồng bộ dữ liệu.** Nếu chấp nhận downtime, nhóm có thể dừng ghi, snapshot/restore rồi xác minh. Nếu cần giảm downtime, dùng replication hoặc công cụ migration phù hợp, theo dõi lag và kiểm tra toàn vẹn dữ liệu.

**Chuẩn bị cutover.** Tạo secret hoặc cấu hình kết nối mới, kiểm thử từ workload staging, xác nhận database mới có dữ liệu và policy đúng. Chuẩn bị phương án quay lại database cũ trong giới hạn dữ liệu cho phép.

**Chuyển consumer.** Cập nhật cấu hình ứng dụng hoặc secret, triển khai lại workload và chạy smoke test. Theo dõi error rate, latency, connection count và kết quả nghiệp vụ.

**Giữ và thu hồi database cũ.** Sau thời gian quan sát, xác minh không còn consumer, backup hoặc retention cần giữ. Thu hồi database cũ, secret cũ và rule mạng không còn cần. Cập nhật catalog và resource inventory để chỉ ra database mới là dependency hiện hành.

Nếu kiểm thử sau cutover thất bại, nhóm có thể chuyển lại database cũ khi dữ liệu và thay đổi ghi vẫn tương thích. Nếu dữ liệu mới đã nhận các giao dịch không có ở database cũ, rollback đơn giản có thể gây mất dữ liệu. Khi đó cần dừng ghi, đồng bộ ngược hoặc thực hiện recovery theo kế hoạch đã được đánh giá trước.

## 14. Ví dụ: thu hồi môi trường tạm thời

Một nhóm tạo môi trường kiểm thử tải dùng trong ba ngày. Khi kết thúc, workflow thu hồi cần:

1. Xác minh owner và ngày hết hạn.
2. Kiểm tra namespace, database, bucket, queue, load balancer và secret thuộc môi trường.
3. Xác nhận không còn job hoặc consumer đang chạy.
4. Lưu kết quả kiểm thử hoặc dữ liệu cần giữ theo yêu cầu của nhóm.
5. Dừng workload và drain queue nếu có.
6. Thu hồi credential, certificate và network rule.
7. Xóa tài nguyên theo dependency order.
8. Xác minh không còn resource và chi phí định kỳ.
9. Cập nhật service catalog, inventory và trạng thái request.

Với môi trường tạm thời, có thể gắn TTL khi tạo và tự động mở yêu cầu decommission khi hết hạn. Tuy nhiên, không nên tự xóa ngay nếu owner chưa xác nhận dữ liệu, consumer hoặc retention. Cơ chế nhắc việc và gia hạn cần có giới hạn để tránh môi trường thử nghiệm tồn tại vô thời hạn.

## 15. Xử lý lỗi và trạng thái một phần

Một workflow nhiều bước có thể hoàn thành một phần. Ví dụ, resource mới đã được tạo nhưng migration thất bại; traffic đã chuyển nhưng catalog chưa cập nhật; resource cũ đã ngừng nhưng xóa thất bại.

Workflow cần lưu trạng thái từng bước, resource ID, kết quả provider và hành động đã thực hiện. Khi lỗi xảy ra:

- Dừng các bước tiếp theo nếu chúng phụ thuộc vào kết quả chưa đạt.
- Xác định side effect đã xảy ra từ trạng thái thực tế, không chỉ từ response của worker.
- Quyết định rollback, compensation, retry hoặc forward fix.
- Giữ tài nguyên cần thiết để bảo toàn dữ liệu hoặc hỗ trợ điều tra.
- Chuyển xử lý thủ công nếu hành động tiếp theo có rủi ro cao hoặc không thể xác minh.
- Cập nhật trạng thái một phần và người chịu trách nhiệm cho bước còn lại.

Retry cần idempotent. Nếu provider đã tạo resource nhưng worker timeout, lần chạy lại phải tra cứu resource theo request ID hoặc idempotency key trước khi tạo thêm. Không retry destroy một cách mù quáng nếu tài nguyên có thể đã được tái tạo hoặc đổi owner.

## 16. Quyền, phê duyệt và trách nhiệm

Không phải mọi thay đổi đều cần người duyệt. Update chuẩn trong quota có thể tự động sau khi xác thực quyền và policy. Replace production, migration dữ liệu nhạy cảm, thay đổi network dùng chung hoặc destroy resource quan trọng có thể cần approval theo chính sách.

Một yêu cầu thay đổi nên ghi rõ:

- Người yêu cầu và nhóm sở hữu.
- Resource ID, service ID, môi trường và hành động.
- Giá trị hiện tại và giá trị mong muốn.
- Plan/diff và dependency bị ảnh hưởng.
- Rủi ro, downtime, chi phí và khả năng rollback.
- Backup hoặc phương án phục hồi.
- Người duyệt có thẩm quyền và thời hạn hiệu lực.

Sau khi được duyệt, workflow cần kiểm tra lại quyền, policy, resource state và nội dung plan trước khi thực thi. Nếu nội dung thay đổi đáng kể, cần đánh giá hoặc phê duyệt lại. Audit cần lưu quyết định và kết quả nhưng không chứa secret.

Ranh giới trách nhiệm thường gồm:

- **Đội nền tảng:** duy trì module IaC, workflow provisioning, policy, control plane và dịch vụ dùng chung.
- **Nhóm sở hữu dịch vụ:** xác nhận mục đích, dependency, dữ liệu, cửa sổ thay đổi và kiểm thử nghiệp vụ.
- **Đội vận hành/SRE:** phối hợp cutover, giám sát, xử lý sự cố và xác minh SLO.
- **Đội bảo mật hoặc quản trị dữ liệu:** xem xét thay đổi liên quan quyền, dữ liệu nhạy cảm và retention theo chính sách.

## 17. Đo lường chất lượng quản lý vòng đời

Nên đo cả tốc độ thay đổi, độ tin cậy và mức độ sạch của inventory sau khi hoàn tất.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Change lead time | Thời gian từ yêu cầu hợp lệ đến khi thay đổi được xác minh | Đánh giá tốc độ provisioning và change workflow |
| Change success rate | Tỷ lệ thay đổi hoàn tất mà không cần recovery ngoài kế hoạch | Đánh giá chất lượng plan và thực thi |
| Replacement downtime | Thời gian consumer bị gián đoạn khi thay resource | Đánh giá chiến lược migration và cutover |
| Migration validation failure | Tỷ lệ migration không đạt kiểm tra dữ liệu hoặc nghiệp vụ | Phát hiện vấn đề ở quy trình chuyển đổi |
| Rollback / recovery rate | Tần suất phải quay lại hoặc khôi phục | Theo dõi rủi ro thay đổi |
| Decommission lead time | Thời gian từ yêu cầu thu hồi hợp lệ đến khi resource được xác minh đã thu hồi | Đo hiệu quả vòng đời và kiểm soát chi phí |
| Orphaned resource count | Số tài nguyên không có owner hoặc liên kết hợp lệ | Phát hiện tài nguyên tồn dư |
| Residual cost | Chi phí còn phát sinh sau khi dịch vụ/resource được đánh dấu ngừng | Tìm tài nguyên phụ chưa được thu hồi |
| Drift detection and resolution time | Thời gian phát hiện và xử lý drift | Đánh giá kỷ luật quản lý cấu hình |
| Backup restore test success | Tỷ lệ bài kiểm thử restore thành công | Kiểm tra khả năng phục hồi thực tế |

Chỉ số cần có định nghĩa và phạm vi đo rõ ràng. Ví dụ, decommission chỉ hoàn tất khi resource được xác minh đã thu hồi hoặc lưu trữ đúng policy, không phải khi lệnh destroy kết thúc. Change success rate cũng cần phân biệt lỗi do provider, do cấu hình và do yêu cầu thay đổi giữa chừng.

## 18. Những sai lầm thường gặp

**Coi mọi thay đổi là update tại chỗ.** Provider có thể buộc replace một resource khi đổi thuộc tính. Hãy đọc plan và xử lý đúng theo hành động thực tế.

**Apply mà không review destroy/create.** Một thay đổi tưởng nhỏ có thể xóa resource hoặc làm gián đoạn dịch vụ. Hãy hiển thị diff và yêu cầu kiểm soát phù hợp.

**Thay database mà không có kế hoạch dữ liệu.** Tạo instance mới không bảo đảm dữ liệu và consumer đã chuyển. Cần backup, migration, validation và cutover.

**Xóa tài nguyên trước khi kiểm tra dependency.** Resource có thể được dùng bởi nhiều dịch vụ hoặc job định kỳ. Hãy đối soát catalog, inventory, telemetry và xác nhận owner.

**Thu hồi ngay sau cutover.** Consumer cũ có thể vẫn hoạt động hoặc cần thời gian quan sát. Giữ resource cũ theo cửa sổ được xác định và có giới hạn.

**Coi backup là đã kiểm chứng khôi phục.** Snapshot có thể lỗi, thiếu key hoặc không đáp ứng RTO/RPO. Cần thử restore.

**Không xử lý drift.** Apply có thể ghi đè thay đổi hợp lệ ngoài luồng hoặc gây hành động phá hủy. Hãy phát hiện và giải quyết drift trước.

**Không lưu trạng thái từng bước.** Khi workflow restart, nền tảng không biết resource nào đã tạo hoặc đã thu hồi. Hãy lưu request ID, resource ID và kết quả sau mỗi side effect.

**Đánh dấu hoàn tất khi chưa xác minh.** Lệnh provisioning thành công không chứng minh workload khỏe hoặc consumer đã chuyển. Cần post-change verification.

**Không kiểm tra chi phí tồn dư.** Resource phụ như snapshot, IP, load balancer, log retention hoặc backup có thể tiếp tục tính phí. Cần đối soát sau decommission.

## 19. Danh sách kiểm tra thiết kế

### Trước khi cập nhật hoặc thay thế

- [ ] Owner, operator, service và môi trường được xác định.
- [ ] Desired state, observed state và drift đã được kiểm tra.
- [ ] Plan nêu rõ update, replace, destroy và dependency bị ảnh hưởng.
- [ ] Đã đánh giá downtime, chi phí, quota và phạm vi ảnh hưởng.
- [ ] Backup/restore và RTO/RPO được xác minh nếu có dữ liệu.
- [ ] Migration, cutover, health check và rollback/recovery được chuẩn bị.
- [ ] Quyền và phê duyệt phù hợp với rủi ro.

### Khi thực hiện

- [ ] State lock và idempotency được áp dụng.
- [ ] Thay đổi được triển khai theo thứ tự dependency.
- [ ] Theo dõi health, latency, error rate và trạng thái provider.
- [ ] Có checkpoint và khả năng dừng an toàn.
- [ ] Kết quả từng bước và resource ID được lưu lại.

### Trước khi thu hồi

- [ ] Tất cả consumer và dependency đã được xác minh.
- [ ] Traffic, job và message đã được drain hoặc chuyển.
- [ ] Dữ liệu đã được backup, archive, chuyển hoặc xử lý theo retention.
- [ ] Secret, credential, certificate và network rule không còn cần đã được thu hồi.
- [ ] Owner hoặc người có thẩm quyền xác nhận khi policy yêu cầu.
- [ ] Có kế hoạch xử lý trạng thái một phần hoặc thất bại.

### Sau khi hoàn tất

- [ ] Resource mới hoặc trạng thái thu hồi đã được xác minh ở hệ thống có thẩm quyền.
- [ ] Workload và consumer hoạt động đúng.
- [ ] Catalog, inventory, dependency graph và tài liệu được cập nhật.
- [ ] Audit record có đủ request, plan, approval và kết quả.
- [ ] Không còn tài nguyên, quyền hoặc chi phí ngoài dự kiến.

## 20. Bài tập áp dụng

Chọn một tài nguyên đang được một dịch vụ sử dụng, chẳng hạn database, queue hoặc load balancer. Mô tả desired state, observed state, owner, consumer và dependency. Đề xuất một thay đổi cần update tại chỗ, một tình huống cần replace và một tình huống cần decommission.

Với tình huống replace, lập kế hoạch create-before-destroy hoặc destroy-before-create, mô tả cách backup/migration, cutover, validation và điều kiện rollback. Với tình huống decommission, liệt kê các consumer cần kiểm tra, dữ liệu cần lưu giữ, quyền cần thu hồi và cách xác minh chi phí đã dừng. Cuối cùng, xác định những bước cần approval và những bước có thể tự động sau policy checks.

## Kết luận

Cập nhật, thay thế và thu hồi là ba thao tác khác nhau trong vòng đời tài nguyên. Update thay đổi thuộc tính của resource hiện có; replace tạo resource mới và chuyển consumer hoặc dữ liệu; decommission kết thúc sử dụng, xử lý dữ liệu, thu hồi quyền và giải phóng chi phí. IDP cần dựa trên desired/observed state, dependency, policy và khả năng phục hồi để chọn đúng chiến lược. Khi plan được review, migration và cutover được xác minh, thao tác destroy được bảo vệ và catalog được cập nhật sau mỗi thay đổi, nền tảng có thể duy trì tài nguyên an toàn và có trách nhiệm từ lúc cấp phát đến khi kết thúc vòng đời.
