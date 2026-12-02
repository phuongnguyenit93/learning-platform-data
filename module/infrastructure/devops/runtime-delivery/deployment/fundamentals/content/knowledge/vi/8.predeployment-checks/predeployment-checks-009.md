# Đối chiếu hiện trạng với kế hoạch để phát hiện thay đổi xen vào

Trước khi triển khai, pipeline thường có một kế hoạch đã được review: artifact nào sẽ chạy, cấu hình nào sẽ áp dụng, tài nguyên nào sẽ thay đổi và môi trường nào là đích đến. Nhưng từ lúc lập kế hoạch đến lúc thực thi, môi trường vẫn có thể thay đổi. Một người vận hành có thể sửa cấu hình trực tiếp, một pipeline khác có thể triển khai cùng service, autoscaler có thể điều chỉnh số replica, hoặc một thay đổi hạ tầng khẩn cấp có thể được áp dụng ngoài quy trình dự kiến.

Nếu pipeline thực thi kế hoạch cũ mà không kiểm tra lại hiện trạng, nó có thể ghi đè thay đổi mới, áp dụng một bước không còn phù hợp hoặc triển khai lên một môi trường đã khác với môi trường được phê duyệt. Vì vậy, kiểm tra trước triển khai cần đối chiếu **hiện trạng thực tế** với **kế hoạch đã phê duyệt**, nhận diện mọi thay đổi xen vào và quyết định có thể tiếp tục hay phải lập kế hoạch lại.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bài học này tập trung vào việc xác minh trạng thái trước khi thực thi. Mục tiêu là bảo đảm các thao tác triển khai dựa trên thông tin còn mới, đúng target và có thể giải thích; đồng thời tránh xung đột giữa nhiều người hoặc nhiều automation cùng thay đổi một hệ thống.

## 1. Kế hoạch và hiện trạng có thể khác nhau

Một kế hoạch triển khai mô tả trạng thái hoặc hành động dự kiến. Nó có thể được tạo từ manifest, cấu hình, Infrastructure as Code (IaC), release record, migration plan hoặc kết quả tính toán của công cụ CD.

Hiện trạng là những gì hệ thống đang có tại thời điểm kiểm tra: tài nguyên đang chạy, cấu hình đã áp dụng, phiên bản ứng dụng, schema dữ liệu, trạng thái dependency, quyền truy cập và các thay đổi chưa được ghi nhận trong kế hoạch.

Ba khái niệm cần phân biệt:

- **Desired state:** trạng thái mà cấu hình hoặc kế hoạch khai báo hệ thống cần đạt.
- **Observed/actual state:** trạng thái mà nền tảng hoặc API báo cáo đang tồn tại.
- **Planned change:** phần chênh lệch mà công cụ dự kiến phải thực hiện để đưa actual state về desired state.

Một deployment plan chỉ đáng tin cậy trong phạm vi các đầu vào và trạng thái mà nó đã quan sát. Nếu hiện trạng thay đổi sau khi lập plan, phần chênh lệch có thể đã thay đổi theo.

### 1.1. Ví dụ thay đổi xen vào

Giả sử kế hoạch triển khai **catalog-api** dự kiến:

- Nâng image từ digest A lên digest B.
- Giữ ba replica.
- Dùng config revision **catalog-prod-42**.
- Không thay đổi database schema.

Sau khi kế hoạch được review nhưng trước lúc apply, người trực vận hành tăng replica lên năm để xử lý tải đột biến và sửa timeout trong production thành revision **catalog-prod-43**. Nếu pipeline áp dụng kế hoạch cũ một cách mù quáng, nó có thể đưa replica về ba hoặc ghi đè timeout vừa được điều chỉnh.

Thay đổi xen vào không nhất thiết là sai. Nó có thể là thay đổi hợp lệ, được phê duyệt để xử lý sự cố. Vấn đề là kế hoạch cũ chưa tính đến thay đổi đó. Pipeline cần phát hiện, xác minh nguồn gốc và quyết định lập kế hoạch mới hay giữ nguyên thay đổi đã được chấp thuận.

### 1.2. Các nguồn làm hiện trạng thay đổi

| Nguồn thay đổi | Ví dụ | Rủi ro khi không đối chiếu |
|---|---|---|
| Người vận hành | Sửa biến môi trường, replica, firewall rule trên console | Pipeline ghi đè thay đổi khẩn cấp |
| Pipeline khác | Hai release cùng sửa một service hoặc tài nguyên dùng chung | Cập nhật chồng lấn, trạng thái không nhất quán |
| Controller tự động | Autoscaler, operator, GitOps controller | Công cụ khác liên tục điều chỉnh tài nguyên |
| Nền tảng/cloud | Thay đổi node, IP, trạng thái managed service | Kế hoạch dựa trên thông tin hạ tầng cũ |
| Migration/job | Schema hoặc dữ liệu được cập nhật trước release | Ứng dụng mới/cũ không còn tương thích |
| Dependency bên ngoài | API version, quota, certificate hoặc endpoint thay đổi | Kiểm tra trước đó không còn phản ánh điều kiện hiện tại |
| Security operation | Thu hồi credential, đổi policy hoặc đóng cổng mạng | Workload không thể xác thực hoặc kết nối sau deploy |

Không phải mọi thay đổi runtime đều cần chặn rollout. Ví dụ, autoscaler thay đổi replica theo metric là hành vi bình thường nếu nằm trong chính sách. Điều cần phát hiện là thay đổi ảnh hưởng đến giả định, quyền sở hữu hoặc điều kiện an toàn của kế hoạch.

## 2. Đối chiếu những gì trước khi triển khai?

Pre-deployment comparison cần bao phủ các thành phần mà release sẽ đọc, thay đổi hoặc phụ thuộc vào. Phạm vi phải phù hợp với loại hệ thống; một ứng dụng web đơn giản có thể cần ít mục hơn một nền tảng phân tán có database, queue và hạ tầng riêng.

| Nhóm | Thông tin cần so sánh | Câu hỏi kiểm tra |
|---|---|---|
| Target | Account, project, cluster, region, namespace, subscription | Có đang nhắm đúng môi trường đã phê duyệt không? |
| Artifact | Version, digest, signature, provenance | Artifact thực tế có khớp release record không? |
| Workload | Image đang chạy, replica, rollout state, labels | Có release hoặc rollout khác đang diễn ra không? |
| Configuration | Config revision, feature flag, secret reference | Có thay đổi nào chưa được đưa vào kế hoạch không? |
| Infrastructure | Resource version, IaC state, network, storage, quota | Có drift hoặc tài nguyên bị thay đổi ngoài kế hoạch không? |
| Data | Schema version, migration history, backup state | Migration có còn tương thích và điều kiện dữ liệu có thay đổi không? |
| Dependency | API version, endpoint, certificate, quota, health | Các giả định tích hợp còn đúng không? |
| Security | IAM/RBAC, service identity, network policy | Quyền và chính sách hiện tại có cho phép thao tác không? |
| Change activity | Deployment đang chạy, maintenance, incident, lock | Có hoạt động khác đang xung đột không? |

Đối chiếu nên dựa vào nguồn sự thật của từng thành phần. Ví dụ, version ứng dụng đang chạy nên lấy từ metadata runtime hoặc deployment controller; config revision nên lấy từ hệ thống quản lý cấu hình; trạng thái migration nên lấy từ migration ledger hoặc database metadata có thẩm quyền.

### 2.1. Xác minh đúng target trước khi đọc hoặc ghi

Sai target là một trong những lỗi nghiêm trọng nhất. Tên **production** có thể xuất hiện trong nhiều cloud account, cluster hoặc region. Vì vậy, pipeline nên xác minh định danh đầy đủ:

- Account/project/subscription ID.
- Cluster hoặc endpoint API.
- Region/zone.
- Namespace hoặc resource group.
- Service và workload name.
- Environment label hoặc release target ID.

Không nên chỉ dựa vào tên hiển thị hoặc biến mặc định của shell. Trước khi apply, cần xác nhận target đang hoạt động đúng với thông tin trong release record và approval.

### 2.2. So sánh artifact và phiên bản đang chạy

Tag như **2.8.0** giúp con người đọc, nhưng có thể bị di chuyển nếu registry cho phép ghi đè. Khi kiểm tra phiên bản đang chạy, nên so sánh digest thực tế với digest trong kế hoạch.

Ví dụ:

| Thuộc tính | Kế hoạch | Hiện trạng | Kết luận |
|---|---|---|---|
| Artifact tag | catalog-api:2.8.0 | catalog-api:2.7.4 | Có bản cũ đang chạy |
| Digest đích | sha256:ab12... | sha256:cd34... | Chưa được triển khai |
| Config revision | catalog-prod-42 | catalog-prod-42 | Khớp |
| Rollout đang chạy | Không | Có deployment khác | Có nguy cơ xung đột |

Nếu digest trong registry thay đổi so với digest đã kiểm tra, phải dừng và xác minh nguồn gốc. Nếu hiện trạng chỉ đơn giản đang chạy bản cũ đúng như dự kiến, pipeline có thể tiếp tục sau khi các điều kiện khác đạt.

## 3. Phân biệt drift, thay đổi hợp lệ và trạng thái động

Không phải mọi khác biệt đều là configuration drift cần sửa. Cần phân loại trước khi hành động.

### 3.1. Configuration drift

Drift là khác biệt giữa trạng thái thực tế và trạng thái được quản lý hoặc mong muốn, không được giải thích bởi một thay đổi đã được chấp thuận. Ví dụ:

- Một cổng mạng được mở trực tiếp trên cloud console.
- Một biến môi trường bị sửa ngoài repository.
- Replica bị thay đổi thủ công và không có thay đổi tương ứng trong manifest.
- Một node pool hoặc storage policy khác với IaC.
- Một service account được cấp thêm quyền ngoài quy trình.

Drift có thể là lỗi cấu hình, thay đổi khẩn cấp hoặc dấu hiệu truy cập trái phép. Không nên tự động revert mọi drift trước khi xác định nguồn gốc và tác động.

### 3.2. Thay đổi hợp lệ nhưng chưa cập nhật kế hoạch

Một thay đổi có thể đã được phê duyệt trong một incident hoặc change request khác nhưng chưa được phản ánh vào release plan hiện tại. Trong trường hợp đó, cần kiểm tra approval, owner, thời điểm và phạm vi. Nếu thay đổi hợp lệ, cập nhật desired state hoặc tạo plan mới để bao gồm nó.

### 3.3. Trạng thái động do controller quản lý

Một số thuộc tính được hệ thống tự động điều chỉnh:

- Số replica do autoscaler thay đổi.
- Endpoint hoặc địa chỉ IP do nền tảng cấp.
- Pod được scheduler đặt lên node khác.
- Certificate được tự động gia hạn.
- Queue depth, cache state hoặc connection count thay đổi liên tục.

Các thuộc tính này không nên bị xem là drift chỉ vì giá trị hiện tại khác một snapshot cũ. Cần phân biệt trường được quản lý tĩnh với trường động, đồng thời xác định controller nào là owner. Nếu pipeline cố ghi đè một trường do controller quản lý, hai hệ thống có thể liên tục tranh quyền cập nhật.

### 3.4. Ma trận phân loại khác biệt

| Loại khác biệt | Dấu hiệu | Cách xử lý |
|---|---|---|
| Expected change | Nằm trong kế hoạch hoặc do controller được phép quản lý | Tiếp tục nếu các gate khác đạt |
| Approved change | Có approval/change record hợp lệ nhưng chưa có trong plan hiện tại | Cập nhật plan và review lại |
| Unapproved drift | Không có nguồn thay đổi hoặc approval rõ ràng | Pause, điều tra và xác định owner |
| Concurrent operation | Một pipeline/job khác đang thay đổi cùng tài nguyên | Chờ lock hoặc hoàn tất, sau đó refresh và lập plan mới |
| Dynamic state | Giá trị thay đổi tự động theo runtime | So sánh theo invariant/chính sách, không so sánh snapshot tuyệt đối |
| Unknown state | API không truy cập được hoặc dữ liệu quan sát thiếu | Không giả định là đạt; xử lý lỗi quan sát trước khi apply |

## 4. Quy trình đối chiếu trước khi apply

Một quy trình thực tế nên có các bước liên tiếp từ xác định target đến xác minh ngay trước khi thay đổi.

### Bước 1: Đọc kế hoạch đã phê duyệt

Nạp release ID, artifact digest, config revision, target, tài nguyên dự kiến thay đổi, migration plan, rollout strategy và approval. Kiểm tra thời hạn hiệu lực của phê duyệt và phiên bản kế hoạch.

### Bước 2: Đọc hiện trạng từ nguồn có thẩm quyền

Lấy trạng thái workload, cấu hình, hạ tầng, dữ liệu, dependency và hoạt động triển khai đang chạy. Ghi timestamp, API/resource version hoặc revision tương ứng để biết dữ liệu được đọc tại thời điểm nào.

### Bước 3: Chuẩn hóa và so sánh

Loại bỏ những trường động không liên quan hoặc chuẩn hóa thứ tự/format trước khi so sánh. So sánh các thuộc tính có ý nghĩa với kế hoạch, phân loại chênh lệch và xác định mức ảnh hưởng.

### Bước 4: Kiểm tra hoạt động đồng thời

Kiểm tra deployment lock, IaC state lock, maintenance window, migration job và các change request đang mở. Xác định có tiến trình khác đang sở hữu hoặc thay đổi cùng tài nguyên hay không.

### Bước 5: Quyết định

- Không có khác biệt đáng kể: tiếp tục các preflight gate còn lại.
- Có thay đổi được phê duyệt: cập nhật plan, chạy diff và review lại.
- Có drift chưa rõ nguồn gốc: pause và điều tra.
- Có hoạt động đồng thời: chờ hoặc phối hợp theo thứ tự; sau đó đọc lại trạng thái.
- Không thể đọc trạng thái: dừng apply cho đến khi có dữ liệu đáng tin cậy.

### Bước 6: Đọc lại ngay trước khi thực thi

Một lần đối chiếu ở đầu pipeline có thể đã lỗi thời khi đến thời điểm apply. Vì vậy, cần một kiểm tra cuối sát thời điểm ghi, dùng version/precondition hoặc lock phù hợp để giảm khoảng thời gian giữa kiểm tra và hành động.

### Bước 7: Ghi bằng chứng

Lưu plan ID, target ID, snapshot/revision hiện trạng, diff, nguồn thay đổi, quyết định, actor và thời điểm. Nếu tiếp tục sau khi chấp nhận khác biệt, ghi rõ lý do và approval.

~~~mermaid
flowchart TD
    A["Nạp plan và approval"] --> B["Xác minh target"]
    B --> C["Đọc actual state"]
    C --> D["Chuẩn hóa và so sánh với plan"]
    D --> E["Kiểm tra lock và hoạt động đồng thời"]
    E --> F{"Có khác biệt đáng kể?"}
    F -->|Không| G["Kiểm tra cuối sát thời điểm apply"]
    F -->|Có, đã được duyệt| H["Cập nhật plan và review lại"]
    F -->|Có, chưa rõ nguồn| I["Pause và điều tra"]
    F -->|Có thao tác đồng thời| J["Chờ/điều phối rồi đọc lại"]
    H --> G
    J --> C
    I --> K["Ghi nhận và xử lý drift"]
    G --> L{"Precondition còn đúng?"}
    L -->|Có| M["Apply theo kế hoạch"]
    L -->|Không| C
    M --> N["Xác minh kết quả và lưu evidence"]
~~~

## 5. Kiểm soát thay đổi đồng thời

Khi nhiều pipeline hoặc người vận hành cùng thay đổi một tài nguyên, chỉ so sánh snapshot là chưa đủ. Cần cơ chế điều phối để tránh hai thao tác ghi đè hoặc dựa trên cùng một trạng thái cũ.

### 5.1. Lock theo tài nguyên hoặc phạm vi

Lock ngăn nhiều tiến trình cùng lúc thay đổi một tài nguyên được bảo vệ. Có thể khóa theo:

- Service và môi trường, ví dụ **catalog-api/production**.
- Terraform state hoặc workspace.
- Database schema hoặc migration domain.
- Cluster/namespace hoặc nhóm tài nguyên dùng chung.
- Release train hoặc maintenance window.

Lock nên có owner, thời điểm bắt đầu, thời hạn/lease và thông tin tiến trình. Nếu lock bị giữ quá lâu do worker chết hoặc pipeline mất kết nối, cần cơ chế phát hiện stale lock và giải phóng có kiểm soát.

Lock quá rộng làm giảm khả năng triển khai song song; lock quá hẹp có thể bỏ sót tài nguyên dùng chung. Cần chọn phạm vi dựa trên dependency và ranh giới thay đổi thực tế.

### 5.2. Optimistic concurrency và version check

Không phải hệ thống nào cũng cần khóa độc quyền dài hạn. Một cách khác là đọc version hiện tại, chuẩn bị thay đổi và chỉ ghi nếu version vẫn chưa đổi. Đây là optimistic concurrency control.

Ví dụ khái niệm:

1. Đọc tài nguyên và nhận revision **r17**.
2. Tạo thay đổi dựa trên nội dung ở revision đó.
3. Gửi update với điều kiện revision vẫn là **r17**.
4. Nếu tài nguyên đã chuyển thành **r18**, server từ chối update.
5. Đọc trạng thái mới, tạo diff và plan lại.

Một số API hỗ trợ ETag/If-Match, resource version hoặc precondition tương tự. Với Kubernetes, cập nhật đối tượng có thể sử dụng metadata.resourceVersion để phát hiện đối tượng đã đổi kể từ lần đọc. Chi tiết phụ thuộc API và công cụ sử dụng.

Optimistic concurrency giúp phát hiện ghi dựa trên dữ liệu cũ, nhưng không thay thế kiểm tra tính đúng đắn của thay đổi. Sau conflict, pipeline phải đọc lại và đánh giá lại, không chỉ retry cùng payload cũ.

### 5.3. State lock trong IaC

Các công cụ IaC có thể dùng state lock để ngăn nhiều lần apply đồng thời trên cùng state. Lock giúp tránh hai tiến trình cùng ghi state hoặc cùng điều chỉnh một nhóm tài nguyên. Tuy nhiên, state lock không ngăn người khác thay đổi tài nguyên trực tiếp trên cloud console hoặc qua một công cụ không dùng chung state.

Vì vậy, vẫn cần refresh/plan lại và kiểm tra drift ở provider. Khi lock không được hỗ trợ bởi backend hoặc bị vô hiệu hóa, rủi ro concurrent apply tăng lên.

### 5.4. Tuần tự hóa migration

Database migration thường cần một lock hoặc cơ chế leader/lease để bảo đảm chỉ một tiến trình chạy migration tại một thời điểm. Migration ledger nên ghi version, trạng thái, thời điểm và kết quả. Nếu một migration đang chạy hoặc thất bại giữa chừng, release tiếp theo phải xác định trạng thái thực tế trước khi chạy lại.

Không nên cho phép nhiều service độc lập cùng sửa schema dùng chung mà không có ownership và thứ tự migration rõ ràng.

## 6. Refresh, diff và lập kế hoạch lại

Refresh là quá trình lấy trạng thái thực tế mới từ hệ thống đích để cập nhật dữ liệu mà công cụ dùng khi lập kế hoạch. Diff cho biết những điểm khác nhau giữa desired state, state đã lưu và actual state. Re-plan tạo kế hoạch mới từ đầu vào và hiện trạng đã cập nhật.

Một vòng lặp thông thường:

1. Refresh trạng thái từ provider/API.
2. Tính diff giữa actual state và desired state.
3. Phân loại thay đổi dự kiến và drift.
4. Chỉnh manifest hoặc cấu hình nếu có thay đổi hợp lệ.
5. Tạo plan mới.
6. Review và phê duyệt lại nếu phạm vi thay đổi khác plan cũ.
7. Apply plan mới với lock hoặc precondition phù hợp.

### 6.1. Ví dụ diff

Giả sử kế hoạch cũ mong muốn hai replica và timeout 2 giây:

~~~diff
 replicas: 2
-timeout_ms: 2000
+timeout_ms: 1500
~~~

Nhưng actual state hiện tại là năm replica và timeout 1.000 ms do một thay đổi khẩn cấp. Nếu pipeline chỉ nhìn diff cũ, nó có thể đưa replica về hai và timeout về 1.500 ms. Trước khi apply, cần xác định vì sao trạng thái thực tế đã thay đổi, thay đổi đó có được phê duyệt không và mục tiêu mới nên là gì.

Một plan mới có thể giữ năm replica trong thời gian cao điểm, điều chỉnh timeout theo quyết định của service owner và chỉ cập nhật image. Plan mới phải được review theo phạm vi thay đổi thực tế.

### 6.2. Kế hoạch có thời hạn hiệu lực

Một plan được tạo từ snapshot tại thời điểm T. Khi khoảng cách giữa T và thời điểm apply tăng, khả năng hiện trạng đã thay đổi cũng tăng. Có thể đặt TTL cho plan hoặc yêu cầu tạo lại plan khi:

- Quá thời hạn đã quy định.
- Resource version hoặc state revision đã đổi.
- Có deployment hoặc migration mới trên cùng tài nguyên.
- Approval hết hiệu lực hoặc change window đã đóng.
- Artifact digest, config revision hoặc target thay đổi.
- Dependency quan trọng đổi version, endpoint hoặc trạng thái.

TTL không thay thế version check. Một plan mới tạo vài giây trước vẫn có thể lỗi thời nếu có thao tác khác xảy ra ngay sau đó.

### 6.3. Saved plan và approval

Với công cụ có khả năng lưu plan, cần bảo đảm approval áp dụng cho đúng plan artifact hoặc plan hash. Nếu plan thay đổi sau review, approval cũ không nên tự động được dùng lại cho phạm vi thay đổi mới.

Nên lưu:

- Plan ID/hash và thời điểm tạo.
- Source revision, artifact digest và config revision.
- Target environment ID.
- State revision hoặc snapshot reference.
- Các thao tác create/update/delete dự kiến.
- Người review và approval scope.
- Thời hạn hiệu lực.

Nếu công cụ không thể bảo đảm plan đã lưu còn hợp lệ tại thời điểm apply, cần chạy precondition/version check hoặc refresh/re-plan theo hướng dẫn của công cụ.

## 7. Giảm khoảng cách giữa kiểm tra và thực thi

Một vấn đề quan trọng là TOCTOU (time-of-check to time-of-use): trạng thái được kiểm tra tại một thời điểm nhưng thay đổi trước khi thao tác sử dụng nó. Ví dụ, pipeline đọc thấy config revision **r17**, sau đó người khác cập nhật thành **r18**, rồi pipeline ghi nội dung dựa trên **r17**.

Có thể giảm rủi ro bằng cách:

- Giữ lock từ lúc kiểm tra cuối đến khi hoàn tất phần thay đổi xung đột.
- Dùng conditional write hoặc resource version precondition.
- Giảm thời gian giữa preflight và apply.
- Chia thao tác lớn thành các bước nhỏ, có kiểm tra lại giữa các bước.
- Kiểm tra trạng thái trước mỗi thay đổi không idempotent.
- Dừng nếu API trả conflict hoặc version mismatch; không retry payload cũ.
- Xác minh actual state sau khi apply.

Không thể loại bỏ hoàn toàn mọi thay đổi bên ngoài trong một hệ thống phân tán. Mục tiêu là xác định các ranh giới đồng bộ quan trọng, phát hiện xung đột và làm cho hành động thất bại an toàn khi giả định không còn đúng.

## 8. Dry-run và giới hạn của nó

Dry-run hoặc plan mode cho phép xem trước thay đổi dự kiến mà không thực hiện thay đổi thật. Đây là công cụ hữu ích để review và phát hiện thao tác ngoài dự kiến.

Tuy nhiên, dry-run chỉ phản ánh những gì công cụ biết tại thời điểm chạy và trong phạm vi API/provider hỗ trợ. Nó có thể không phát hiện:

- Thay đổi xảy ra sau khi dry-run kết thúc.
- Side effect của hệ thống bên ngoài không được mô hình hóa.
- Hành vi runtime phụ thuộc traffic hoặc dữ liệu mới.
- API có semantics khác giữa validate và apply.
- Một thay đổi thủ công trên tài nguyên mà state/provider chưa refresh.
- Tác động của nhiều thao tác đồng thời không được mô phỏng.

Vì vậy, dry-run là một lớp kiểm tra trong preflight, không phải cam kết rằng apply chắc chắn an toàn. Cần kết hợp refresh, diff, lock/version check và xác minh sau thực thi.

## 9. Ví dụ thực tế: thay đổi production xen vào giữa plan và apply

Giả sử release **catalog-api 2.8.0** được chuẩn bị vào lúc 09:00. Plan ghi nhận:

- Ba replica.
- Config revision **catalog-prod-42**.
- Database schema **v31**.
- Không có rollout khác đang chạy.

Plan được review và dự kiến apply lúc 09:20. Đến 09:12, on-call tăng replica lên năm để ứng phó traffic; lúc 09:15, một pipeline cấu hình cập nhật timeout và tạo revision **catalog-prod-43**. Khi preflight cuối chạy, hệ thống phát hiện actual state khác plan.

Quy trình xử lý:

1. Pipeline không apply plan cũ.
2. Ghi nhận deployment ID, config revision và thời điểm thay đổi.
3. Xác minh thay đổi replica thuộc incident đã được phê duyệt.
4. Xác minh revision **catalog-prod-43** là cấu hình đang được service owner chấp nhận.
5. Refresh state và tạo plan mới chỉ cập nhật image digest, giữ nguyên replica và config revision hiện tại.
6. Review lại diff và lấy approval cho plan mới.
7. Kiểm tra lock/version precondition rồi apply.
8. Sau rollout, xác minh image digest, replica, config revision và các health/metric gate.

Nhờ vậy, pipeline vẫn phát hành được bản mới mà không xóa mất thay đổi khẩn cấp có giá trị. Nếu không xác định được nguồn gốc của revision mới, quy trình cần pause để điều tra trước khi ghi.

## 10. Các lỗi thường gặp khi đối chiếu hiện trạng

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ tạo plan một lần rồi apply muộn | Plan có thể dựa trên state cũ | Refresh và kiểm tra plan validity sát thời điểm apply |
| Chỉ so sánh tên/version, không so digest | Có thể dùng nhầm artifact đã bị thay nội dung | So digest và release record |
| Bỏ qua thay đổi thủ công | Ghi đè hotfix hoặc thay đổi khẩn cấp | Phát hiện drift, xác minh owner và approval |
| Tự động revert mọi drift | Xóa thay đổi hợp lệ hoặc làm sự cố nặng hơn | Phân loại nguồn và tác động trước khi reconcile |
| Không khóa tài nguyên dùng chung | Hai pipeline ghi đè lẫn nhau | Lock theo service/state/migration domain |
| Retry sau version conflict với payload cũ | Tiếp tục ghi dựa trên trạng thái lỗi thời | Đọc lại, diff và re-plan |
| Xem dry-run là bảo đảm an toàn | Bỏ qua thay đổi sau thời điểm kiểm tra | Kết hợp precondition và final check |
| So sánh snapshot cả trường động | Tạo drift giả và sửa trạng thái controller quản lý | Xác định owner và invariant cho trường động |
| Không ghi revision/snapshot | Không thể giải thích plan dựa trên state nào | Lưu timestamp, resource version và plan ID |
| Approval không gắn với plan cụ thể | Thay đổi phạm vi nhưng vẫn dùng phê duyệt cũ | Gắn approval với plan hash và target |
| Không kiểm tra trạng thái sau apply | Không phát hiện thao tác chỉ thành công một phần | Đọc lại actual state và xác minh post-deploy |

## 11. Checklist đối chiếu trước triển khai

### Kế hoạch và target

- [ ] Release ID, plan ID và approval còn hiệu lực.
- [ ] Artifact digest và config revision khớp release record.
- [ ] Account/project, cluster, region, namespace và workload đúng target.
- [ ] Plan hash hoặc revision được ghi nhận.
- [ ] Approval gắn với đúng plan và phạm vi triển khai.

### Hiện trạng

- [ ] Workload version, digest, replica và rollout state đã được đọc lại.
- [ ] Config revision và secret reference đã được xác minh.
- [ ] IaC/provider state và tài nguyên thực tế đã được refresh phù hợp.
- [ ] Schema/migration state và backup readiness đã được kiểm tra.
- [ ] Dependency version, endpoint, quota và certificate còn phù hợp.
- [ ] Các thay đổi thủ công hoặc thay đổi khẩn cấp có owner và approval rõ ràng.

### Xung đột và tính mới

- [ ] Không có pipeline, migration hoặc change job xung đột.
- [ ] Lock hoặc cơ chế concurrency control đã được xác minh.
- [ ] Resource version/ETag/precondition còn đúng nếu hệ thống hỗ trợ.
- [ ] Plan chưa hết TTL và chưa bị thay đổi sau approval.
- [ ] Diff chỉ chứa các thao tác đã được review.
- [ ] Nếu có conflict, pipeline đọc lại và tạo plan mới thay vì retry payload cũ.

### Thực thi và bằng chứng

- [ ] Final preflight được chạy sát thời điểm apply.
- [ ] Kết quả so sánh và các khác biệt được ghi nhận.
- [ ] Có thể dừng an toàn khi trạng thái không rõ hoặc dữ liệu quan sát không đầy đủ.
- [ ] Sau apply, actual state được đọc lại và đối chiếu với desired state.
- [ ] Deployment record lưu plan, target, revision, actor và kết quả.

## 12. Đo lường hiệu quả kiểm tra thay đổi xen vào

Có thể theo dõi một số chỉ số:

- **Drift detection rate:** tỷ lệ thay đổi ngoài kế hoạch được phát hiện trước khi apply.
- **Stale plan rejection rate:** tỷ lệ plan bị từ chối vì state/revision đã thay đổi.
- **Concurrent deployment conflict rate:** số lần phát hiện hai hoạt động cùng sửa một tài nguyên.
- **Unexplained drift count:** số khác biệt chưa xác định được nguồn hoặc owner.
- **Preflight duration:** thời gian từ lúc bắt đầu đối chiếu đến khi đủ điều kiện apply.
- **Plan re-approval rate:** tỷ lệ plan phải review lại sau khi hiện trạng thay đổi.
- **Post-apply convergence rate:** tỷ lệ tài nguyên đạt desired state sau khi thực thi.

Không nên tối ưu bằng cách giảm số lần phát hiện drift hoặc giảm số plan phải tạo lại. Một hệ thống phát hiện tốt có thể từ chối nhiều plan cũ hơn, nhưng đổi lại giảm nguy cơ ghi đè thay đổi và triển khai dựa trên giả định lỗi thời. Chỉ số cần được xem cùng số sự cố do concurrent change, thời gian triển khai và chất lượng audit.

## 13. Kết luận

Đối chiếu hiện trạng với kế hoạch là bước bảo vệ quan trọng trước khi triển khai. Pipeline cần xác minh đúng target, artifact, cấu hình, hạ tầng, dữ liệu, dependency và hoạt động đang chạy; phân biệt drift chưa được duyệt với thay đổi hợp lệ hoặc trạng thái động; đồng thời dùng lock, version check hoặc conditional write để phát hiện xung đột.

Khi hiện trạng khác plan, hành động an toàn là xác minh nguồn thay đổi, refresh dữ liệu, tạo diff và lập kế hoạch lại nếu cần. Plan và approval cần gắn với revision cụ thể, còn kiểm tra cuối phải diễn ra sát thời điểm apply. Sau khi thực thi, đọc lại actual state để xác nhận hệ thống đã hội tụ. Cách làm này giúp tránh ghi đè thay đổi xen vào và giữ cho mỗi lần triển khai có thể giải thích, kiểm soát và truy vết.
