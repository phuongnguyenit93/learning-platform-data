# Tạo môi trường xem trước cho đề xuất thay đổi khi có nhu cầu

## Môi trường xem trước giúp đánh giá thay đổi trong bối cảnh gần thực tế

Khi lập trình viên đề xuất một thay đổi, việc chỉ xem diff mã nguồn hoặc chạy unit test đôi khi chưa đủ để hiểu tác động. Một thay đổi có thể ảnh hưởng giao diện, cấu hình, tích hợp giữa các service, migration database hoặc hành vi khi triển khai. Môi trường xem trước (*preview environment*) cho phép nhóm chạy một phiên bản ứng dụng gắn với đề xuất thay đổi trong một môi trường tạm thời, để người phát triển, reviewer hoặc người dùng nghiệp vụ kiểm tra trước khi hợp nhất.

Trong Internal Developer Platform (IDP), preview environment là một khả năng tự phục vụ có vòng đời ngắn. Người dùng có thể yêu cầu tạo môi trường khi cần, thường gắn với pull request (PR), merge request hoặc một change request. Nền tảng chuẩn bị tài nguyên, triển khai đúng phiên bản mã nguồn, cung cấp URL truy cập và thông tin kiểm tra. Khi đề xuất được hợp nhất, đóng hoặc hết thời hạn, môi trường có thể được thu hồi theo chính sách.

Khả năng này giúp:

- Reviewer kiểm tra hành vi của thay đổi trên một phiên bản có thể truy cập.
- Nhóm sản phẩm xem giao diện hoặc luồng nghiệp vụ trước khi phát hành.
- Nhiều đề xuất được kiểm tra song song mà không phải chia sẻ một môi trường staging duy nhất.
- Phát hiện sớm lỗi cấu hình, tích hợp và migration trước khi thay đổi đi vào môi trường dùng chung.
- Giảm thao tác thủ công để tạo và thu hồi môi trường thử nghiệm.

Preview environment không thay thế unit test, integration test, staging hay production. Nó bổ sung một điểm kiểm tra có phạm vi và vòng đời rõ ràng cho từng đề xuất thay đổi. Mục tiêu là tạo đủ bối cảnh để đánh giá thay đổi, đồng thời giới hạn chi phí, dữ liệu và rủi ro vận hành.

## Khi nào nên tạo môi trường xem trước?

Không phải mọi commit đều cần một môi trường riêng. Việc tạo môi trường có thể tốn thời gian, tài nguyên và chi phí, đặc biệt khi ứng dụng cần database, queue hoặc nhiều service phụ thuộc.

Các tình huống phù hợp gồm:

- Thay đổi giao diện hoặc trải nghiệm cần reviewer kiểm tra trực tiếp.
- Thay đổi API hoặc luồng tích hợp cần kiểm tra với một phiên bản cụ thể.
- Thay đổi cấu hình triển khai hoặc dependency cần xác minh trong môi trường gần thực tế.
- Thay đổi nghiệp vụ có nhiều bước mà unit test khó thể hiện đầy đủ.
- Đề xuất cần người dùng sản phẩm hoặc nhóm khác xem xét trước khi hợp nhất.

Với thay đổi tài liệu, comment hoặc sửa lỗi nhỏ đã được kiểm tra đầy đủ bằng test tự động, một preview environment có thể không mang lại giá trị tương xứng. Nền tảng nên cho phép tạo theo yêu cầu, theo nhãn hoặc theo quy tắc của repository thay vì mặc định cấp phát cho mọi thay đổi.

### Phân biệt preview, development và staging

| Môi trường | Mục đích | Vòng đời | Người sử dụng chính |
|---|---|---|---|
| Development | Phát triển và thử nghiệm thường xuyên của một cá nhân hoặc nhóm | Có thể tồn tại lâu hơn, được cập nhật liên tục | Lập trình viên |
| Preview | Đánh giá một đề xuất thay đổi hoặc một phiên bản cụ thể | Tạm thời, gắn với change/PR và có TTL | Lập trình viên, reviewer, product owner |
| Staging | Kiểm tra bản phát hành tích hợp trước production | Thường dùng chung hoặc theo release, được quản lý ổn định hơn | Nhóm phát triển, QA, vận hành |
| Production | Cung cấp chức năng thật cho người dùng | Dài hạn, có kiểm soát thay đổi nghiêm ngặt | Người dùng và hệ thống nghiệp vụ |

Preview thường có phạm vi nhỏ hơn staging. Nó có thể dùng database riêng với dữ liệu tổng hợp, một số dependency giả lập hoặc dịch vụ dùng chung đã được kiểm soát. Không nên mặc định preview có độ sẵn sàng, quy mô hay dữ liệu giống production. Những giới hạn này cần được công bố để reviewer hiểu kết quả kiểm tra phản ánh điều gì.

## Mô hình kiến trúc cho preview environment

Một luồng phổ biến bắt đầu từ PR hoặc yêu cầu thủ công. Platform xác thực nguồn yêu cầu, kiểm tra policy và quota, sau đó điều phối cấp phát tài nguyên, triển khai artifact và xác minh môi trường. Khi sẵn sàng, nền tảng công bố URL và liên kết tới trạng thái. Khi PR đóng, được hợp nhất hoặc TTL hết hạn, workflow thu hồi tài nguyên.

```mermaid
flowchart TD
    A[PR hoặc yêu cầu tạo preview] --> B[Webhook / Portal / CLI]
    B --> C[Platform API]
    C --> D[Xác thực requester và repository]
    D --> E[Kiểm tra policy, quota và trigger]
    E --> F[Tạo preview request và operation]
    F --> G[Provision workflow]
    G --> H[Tạo namespace / database / dependency]
    H --> I[Deploy artifact theo commit SHA]
    I --> J[Smoke test và kiểm tra sẵn sàng]
    J --> K[Công bố URL và trạng thái]
    K --> L[Reviewer kiểm tra thay đổi]
    L --> M{PR đóng, merge hoặc TTL hết?}
    M -->|Chưa| L
    M -->|Rồi| N[Teardown và xác minh thu hồi]
    N --> O[Cập nhật catalog, audit và chi phí]
```

Các thành phần có thể gồm:

| Thành phần | Trách nhiệm |
|---|---|
| Trigger adapter | Nhận sự kiện PR, webhook hoặc yêu cầu từ Portal/CLI |
| Platform API | Chuẩn hóa request, xác thực, phân quyền và tạo operation |
| Policy engine | Kiểm tra repository, branch, loại thay đổi, quota, dữ liệu và exposure |
| Workflow engine | Điều phối provision, deploy, verify, update và teardown |
| Environment controller | Quản lý trạng thái mong muốn và đối soát tài nguyên thực tế |
| Infrastructure adapter | Tạo namespace, database, queue, DNS hoặc tài nguyên cloud |
| Deployment system | Triển khai artifact đúng commit hoặc image digest |
| Identity/secrets | Cấp danh tính workload và secret reference có phạm vi giới hạn |
| Catalog/notification | Ghi nhận preview, owner, URL, TTL và trạng thái |
| Observability | Thu thập log, metric, trace và chi phí theo preview ID |

Không nhất thiết phải triển khai mỗi vai trò thành một dịch vụ riêng. Điều quan trọng là hợp đồng và trách nhiệm của từng bước được xác định rõ, để có thể theo dõi một preview từ lúc yêu cầu tới lúc thu hồi.

## Thiết kế request và định danh môi trường

### Gắn preview với một thay đổi cụ thể

Preview cần gắn với repository, PR hoặc change request và phiên bản mã nguồn bất biến. Nên dùng commit SHA hoặc artifact digest làm định danh nội dung triển khai. Không nên chỉ lưu branch name vì branch có thể được cập nhật sau khi môi trường đã được tạo.

Một request có thể chứa:

- Repository hoặc service ID đã đăng ký trong catalog.
- PR/change ID và URL tham chiếu.
- Commit SHA hoặc artifact digest.
- Người hoặc workload yêu cầu và nhóm sở hữu.
- Profile môi trường và các dependency cần thiết.
- Chế độ dữ liệu: synthetic, seeded hoặc sanitized theo policy.
- Exposure: internal-only hoặc lựa chọn khác được cho phép.
- TTL và lý do gia hạn nếu có.

Ví dụ request minh họa:

```json
{
  "serviceId": "orders-api",
  "change": {
    "provider": "git.example.com",
    "repository": "commerce/orders-api",
    "pullRequest": 184,
    "commitSha": "a1b2c3d4e5f6"
  },
  "profile": "web-service-preview",
  "dependencies": ["orders-db-preview", "orders-events-mock"],
  "dataMode": "synthetic",
  "exposure": "internal",
  "ttlHours": 48
}
```

Các trường cụ thể tùy hợp đồng của Platform. Backend cần xác minh repository thuộc tổ chức được phép, service ID tồn tại, commit thuộc repository đó và requester có quyền tạo preview. Không nên tin URL hoặc tên repository do client gửi nếu chúng chưa được đối chiếu với danh mục nguồn được phép.

### Tạo tên và ID không xung đột

Tên preview có thể được tạo từ service, PR và một phần định danh duy nhất, ví dụ `orders-api-pr-184`. Tuy nhiên, không nên chỉ dựa vào tên để xác định quyền sở hữu hoặc vòng đời. Nên có `previewId` ổn định do Platform tạo và lưu liên kết tới request, service, repository, commit, owner cùng tài nguyên thực tế.

Tên tài nguyên phải tuân thủ giới hạn DNS, Kubernetes hoặc cloud provider. Nếu nhiều repository có thể dùng cùng PR number, cần đưa repository ID hoặc một suffix duy nhất vào định danh. Tên hiển thị có thể ngắn và thân thiện, còn ID nội bộ cần duy nhất.

### Xử lý nhiều commit trên cùng PR

Khi người dùng push commit mới lên PR đang có preview, Platform cần có chính sách cập nhật:

- Cập nhật môi trường hiện có sang artifact của commit mới.
- Tạo deployment revision mới trong cùng preview resource.
- Hoặc giữ preview cũ và tạo preview riêng nếu cần so sánh.

Thông thường, một preview cho mỗi PR giúp giảm chi phí. Workflow cần tránh hai lần cập nhật đồng thời làm ghi đè trạng thái của nhau. Có thể dùng generation/version, lock theo preview ID hoặc cơ chế reconcile để chỉ triển khai revision mới nhất theo chính sách. Mỗi lần deploy cần ghi commit SHA để reviewer biết phiên bản đang xem.

## Chọn trigger và kiểm soát tạo theo nhu cầu

### Các cách khởi tạo

Preview có thể được tạo theo nhiều cách:

- **On-demand từ Portal**: người dùng chọn service, PR và profile rồi yêu cầu tạo.
- **Lệnh hoặc comment trong PR**: ví dụ `/preview create`, sau khi webhook được xác minh.
- **Nhãn PR**: thêm label như `preview:enabled` để bắt đầu workflow.
- **Tự động theo quy tắc**: chỉ tạo cho một số repository, branch hoặc loại thay đổi.
- **API từ pipeline**: CI gọi Platform khi build artifact đã sẵn sàng.

Với yêu cầu “khi có nhu cầu”, nên hỗ trợ trigger rõ ràng và có thể quan sát. Người dùng cần biết request đã được nhận, bị từ chối hay đang chờ quota. Không nên để một comment không hợp lệ hoặc webhook giả mạo có thể tạo tài nguyên.

### Xác minh webhook và nguồn sự kiện

Webhook cần được xác thực bằng chữ ký hoặc cơ chế tin cậy do nhà cung cấp Git hỗ trợ. Nền tảng nên kiểm tra repository ID, event type, PR state, commit SHA và timestamp/event ID nếu có. Sự kiện trùng cần được xử lý idempotent để một lần gửi lại không tạo nhiều preview.

Không nên chạy script từ fork hoặc nguồn không tin cậy với credential có quyền truy cập nội bộ. Với PR từ fork, cần policy riêng: có thể chỉ chạy test cô lập không secret, yêu cầu maintainer kích hoạt bước đặc quyền hoặc từ chối tạo môi trường có quyền truy cập tài nguyên nội bộ.

### Quy tắc tự động tạo và giới hạn

Tổ chức có thể đặt điều kiện như:

- Chỉ cho phép preview trên repository đã đăng ký.
- Chỉ tạo từ branch hoặc PR đáp ứng chính sách nguồn.
- Giới hạn số preview đồng thời theo user, team hoặc service.
- Chỉ cấp profile và dependency đã được phê duyệt.
- Yêu cầu approval khi preview cần endpoint public hoặc dữ liệu nhạy cảm.
- Từ chối hoặc xếp hàng khi quota hoặc capacity đã đạt ngưỡng.

Nên có thông báo khi request bị từ chối, kèm lý do và cách khắc phục. Việc giới hạn cần dựa trên danh tính đã xác thực và owner trong catalog, không dựa vào label hoặc trường metadata không đáng tin cậy.

## Provisioning và mức độ cô lập

### Chọn mô hình tài nguyên phù hợp

Có nhiều cách triển khai preview, từ dùng chung hạ tầng tới tạo một tập tài nguyên riêng cho từng thay đổi:

| Mô hình | Đặc điểm | Phù hợp khi |
|---|---|---|
| Namespace riêng trên cluster dùng chung | Mỗi preview có namespace, quota và policy riêng | Workload có thể cô lập tốt ở cấp namespace và cần tiết kiệm tài nguyên |
| Runtime hoặc cluster riêng | Mỗi preview dùng môi trường thực thi tách biệt hơn | Cần ranh giới bảo mật hoặc cấu hình cluster đặc thù |
| Tài nguyên cloud riêng | Tạo database, queue, bucket hoặc service riêng | Cần kiểm tra tích hợp thực tế hoặc dữ liệu độc lập |
| Dependency dùng chung có kiểm soát | Nhiều preview dùng chung service giả lập hoặc dependency read-only | Dependency tốn kém và có thể chia sẻ mà không làm nhiễu dữ liệu |
| Mô phỏng hoặc stub | Thay dependency thật bằng mock server hoặc contract stub | Cần kiểm tra luồng ứng dụng mà không cần tạo toàn bộ hệ thống phụ thuộc |

Không có mô hình duy nhất phù hợp mọi service. Có thể kết hợp namespace riêng với database ephemeral, queue giả lập và một số API dùng chung. Quyết định cần cân bằng tính đại diện của môi trường, mức cô lập, thời gian cấp phát và chi phí.

### Cô lập namespace chưa chắc đã đủ

Namespace riêng giúp phân chia resource và áp dụng quota, nhưng không tự động bảo đảm cô lập bảo mật hoàn chỉnh. Cần xem xét thêm:

- Network policy ngăn preview truy cập tùy ý sang namespace hoặc dịch vụ khác.
- Service account riêng và RBAC theo nguyên tắc least privilege.
- Resource quota, limit range và giới hạn số lượng object.
- Node isolation hoặc runtime isolation khi workload có mức tin cậy thấp.
- Secret riêng cho preview, không dùng credential production.
- Ingress, DNS và certificate được cấp theo phạm vi có kiểm soát.
- Pod security, container capability và image policy.
- Giới hạn egress để tránh truy cập hệ thống nội bộ không cần thiết.

Nếu chạy mã từ PR không tin cậy, cần đánh giá khả năng mã đó truy cập metadata service, credential runner hoặc các workload khác. Trong trường hợp rủi ro cao, nên dùng cluster, account hoặc sandbox mạnh hơn thay vì chỉ dựa vào namespace.

### Quản lý tài nguyên theo profile

Profile preview nên có giới hạn rõ về CPU, memory, replica, storage, thời gian tồn tại và dependency. Ví dụ, profile `web-service-preview` có thể dùng một replica, database nhỏ và TTL 48 giờ. Profile này không nên được hiểu là cam kết hiệu năng production.

Các giá trị cần được áp dụng ở backend và xác minh sau provision. Nếu người dùng yêu cầu vượt giới hạn, API trả lỗi có thể hành động hoặc yêu cầu chọn profile khác. Không nên chỉ ẩn lựa chọn trong Portal rồi bỏ qua kiểm tra ở API.

## Chiến lược cho dependency và dữ liệu

### Chọn dependency thật, dùng chung hay mô phỏng

Một preview có thể cần database, queue, API nội bộ hoặc hệ thống thanh toán. Tạo bản riêng cho mọi dependency có thể rất tốn kém. Dùng chung tất cả dependency lại có nguy cơ dữ liệu bị lẫn hoặc một preview ảnh hưởng preview khác.

Có thể chọn theo từng loại dependency:

- **Ephemeral instance riêng**: dùng cho database hoặc queue khi cần dữ liệu độc lập và kiểm tra tích hợp thật.
- **Shared read-only service**: dùng cho catalog hoặc reference data nếu không có thao tác ghi và quyền truy cập được kiểm soát.
- **Mock/stub**: dùng khi chỉ cần kiểm tra hợp đồng hoặc hành vi caller.
- **Sandbox của nhà cung cấp**: dùng cho payment, email hoặc dịch vụ ngoài có môi trường thử nghiệm.
- **Synthetic fixture**: dùng dữ liệu được tạo mới để kiểm tra nghiệp vụ.

Quyết định nên dựa trên câu hỏi kiểm thử. Nếu thay đổi liên quan tới transaction hoặc migration database, mock có thể không đủ. Nếu chỉ kiểm tra UI hiển thị trạng thái thanh toán, sandbox hoặc stub có thể phù hợp hơn việc kết nối hệ thống thật.

### Dữ liệu preview không phải bản sao production tùy tiện

Không nên sao chép dữ liệu production nguyên trạng vào preview. Dữ liệu có thể chứa thông tin cá nhân, bí mật kinh doanh hoặc token. Preview thường có nhiều người truy cập hơn và vòng đời ngắn, nên rủi ro rò rỉ càng cần được kiểm soát.

Các lựa chọn an toàn hơn gồm:

- Dữ liệu tổng hợp được tạo từ schema và quy tắc nghiệp vụ.
- Fixture cố định, không chứa thông tin thật.
- Snapshot đã được làm sạch hoặc ẩn danh theo quy trình được phê duyệt.
- Dataset chỉ đọc với quyền tối thiểu khi có lý do rõ ràng.

Nếu dùng dữ liệu đã làm sạch, cần xác minh quy trình masking đủ loại bỏ khả năng tái nhận diện theo chính sách. Secret, credential và dữ liệu nhạy cảm không được đưa vào fixture hoặc log. Mỗi preview cần có data namespace hoặc database riêng khi có thao tác ghi để tránh nhiễm chéo.

### Migration và dữ liệu có vòng đời

Một PR có thể thay đổi schema database. Preview nên chạy migration trên database tạm hoặc bản sao đã làm sạch, sau đó kiểm tra ứng dụng với schema mới. Không chạy migration thử nghiệm trên database dùng chung hoặc production.

Khi nhiều commit cập nhật cùng preview, migration cần có chiến lược reset, forward-only hoặc tạo database mới theo commit. Nếu migration không thể đảo ngược, việc cập nhật preview có thể cần tái tạo database. Quy tắc này nên được công bố trong khả năng và workflow.

## Triển khai artifact đúng phiên bản

### Build một lần và triển khai theo digest

Preview cần phản ánh chính xác commit mà reviewer muốn đánh giá. Tốt nhất, pipeline build artifact từ commit SHA, gắn provenance và cung cấp image digest cho Platform. Deployment sử dụng digest bất biến thay vì tag có thể bị ghi đè như `latest`.

Nếu Platform tự build lại từ branch sau khi request được tạo, nội dung có thể đã thay đổi. Khi đó URL preview không còn đại diện cho commit mà người yêu cầu nghĩ rằng họ đang kiểm tra. Nền tảng cần ghi rõ commit SHA và image digest trong operation/resource metadata.

### Cập nhật preview khi có commit mới

Khi PR nhận commit mới, hệ thống có thể cập nhật preview hiện có. Workflow cần:

1. Nhận event và xác minh commit mới thuộc PR.
2. Kiểm tra preview còn hoạt động và owner vẫn hợp lệ.
3. Tạo deployment revision cho digest mới.
4. Chạy health check và smoke test.
5. Chỉ đánh dấu revision mới sẵn sàng sau khi kiểm tra đạt.
6. Ghi lịch sử revision và commit đang phục vụ URL.

Nếu deployment mới thất bại, có thể giữ revision trước trong một khoảng thời gian hoặc chuyển trạng thái preview thành `DEGRADED` theo chính sách. Reviewer cần nhìn thấy commit đang chạy để không đánh giá nhầm phiên bản.

## URL truy cập, xác thực và chia sẻ preview

Một preview thường cần URL dễ nhận biết, ví dụ `orders-api-pr-184.preview.example.internal`. DNS và ingress cần được tạo theo định danh duy nhất, gắn với đúng preview và tự thu hồi khi teardown.

### Kiểm soát ai có thể truy cập

Preview không mặc nhiên là public. Có thể dùng:

- Internal ingress chỉ truy cập qua mạng công ty hoặc VPN.
- SSO hoặc identity-aware proxy trước ứng dụng.
- Access policy theo repository, team hoặc nhóm reviewer.
- URL có token ngắn hạn chỉ khi phù hợp và có thể thu hồi.
- Public preview có approval, TLS, rate limit và giới hạn dữ liệu.

Không nên xem URL khó đoán là cơ chế xác thực. Một URL bị chia sẻ trong PR hoặc chat có thể bị truy cập bởi người không được phép nếu endpoint public không có lớp bảo vệ. Nếu preview có dữ liệu nhạy cảm hoặc thao tác ghi, cần xác thực và phân quyền ở ứng dụng hoặc proxy.

### Tách quyền tạo với quyền truy cập

Người có quyền tạo preview không nhất thiết được quyền xem mọi preview. Người reviewer có thể được cấp quyền truy cập một preview cụ thể trong thời gian cần thiết. Khi PR đóng hoặc người dùng mất quyền, access grant cần được thu hồi theo chính sách.

Portal nên hiển thị URL, commit SHA, trạng thái, TTL và nhóm có quyền truy cập. Không hiển thị secret hoặc credential trong trang preview. Link cần có thể thu hồi khi môi trường bị xóa hoặc policy thay đổi.

## Vòng đời preview và tự động thu hồi

Preview là tài nguyên tạm thời. Nếu chỉ tập trung tạo mà không thiết kế thu hồi, hệ thống sẽ tích lũy namespace, database, IP, DNS record và chi phí.

### Các trạng thái vòng đời

Một mô hình trạng thái tham khảo:

| Trạng thái | Ý nghĩa |
|---|---|
| `REQUESTED` | Yêu cầu đã được ghi nhận |
| `VALIDATING` | Đang xác minh requester, repository và policy |
| `PROVISIONING` | Đang tạo tài nguyên |
| `DEPLOYING` | Đang triển khai artifact |
| `VERIFYING` | Đang chạy health check và smoke test |
| `READY` | Preview sẵn sàng để truy cập |
| `UPDATING` | Đang chuyển sang commit mới |
| `DEGRADED` | Có tài nguyên nhưng một phần chức năng không đạt |
| `EXPIRED` | TTL đã hết và môi trường chờ thu hồi hoặc đang thu hồi |
| `DELETING` | Đang thực hiện teardown |
| `DELETED` | Tài nguyên đã được thu hồi và xác minh |
| `FAILED` | Workflow không thể hoàn tất theo chính sách |

Đây là trạng thái tham khảo; Platform cần xác định chuyển đổi hợp lệ và phân biệt trạng thái operation với trạng thái resource. Một preview có thể có deployment revision mới đang lỗi trong khi revision trước vẫn hoạt động. Mô hình cần thể hiện điều đó nếu reviewer vẫn có thể truy cập phiên bản trước.

### Các sự kiện kết thúc vòng đời

Preview có thể được thu hồi khi:

- PR được merge.
- PR bị đóng mà không merge.
- Người tạo hoặc owner yêu cầu xóa.
- TTL hết hạn.
- Quota hoặc policy yêu cầu thu hồi.
- Repository hoặc service bị ngừng hỗ trợ.
- Có sự cố bảo mật cần cô lập ngay.

Khi PR đóng hoặc merge, webhook có thể kích hoạt teardown. Tuy nhiên, webhook có thể bị mất hoặc đến trễ. Vì vậy, cần có TTL và một bộ reconciler định kỳ đối chiếu trạng thái PR với tài nguyên đang tồn tại. Không nên chỉ dựa vào một sự kiện duy nhất để thu hồi.

### TTL và gia hạn

Mỗi preview nên có TTL mặc định và giới hạn gia hạn tối đa. Ví dụ, môi trường có thể hết hạn sau 48 giờ và cho phép owner gia hạn nếu PR vẫn mở, có hoạt động gần đây và quota còn đủ.

Gia hạn cần ghi actor, lý do, thời điểm hết hạn mới và policy được áp dụng. Không nên cho phép gia hạn vô hạn vì preview có thể biến thành môi trường staging không được quản lý theo quy trình tương ứng.

### Teardown phải có thể thử lại

Thu hồi tài nguyên thường gồm nhiều bước: dừng workload, xóa ingress/DNS, thu hồi secret, xóa database hoặc queue, giải phóng IP và cập nhật catalog. Một bước có thể thất bại hoặc timeout. Teardown cần idempotent để có thể chạy lại mà không gây lỗi thêm.

Sau khi xóa, hệ thống nên xác minh tài nguyên thực tế đã biến mất hoặc được chuyển sang trạng thái lưu giữ có chủ đích. Nếu một database không thể xóa do chính sách lưu giữ, cần ghi rõ trạng thái và owner chịu trách nhiệm. Không đánh dấu `DELETED` chỉ vì API xóa đã nhận request.

### Phát hiện tài nguyên bị bỏ quên

Một job định kỳ có thể tìm tài nguyên mang nhãn preview nhưng không còn request hoặc owner hợp lệ, TTL đã quá hạn hoặc PR đã đóng. Job cần đối chiếu catalog với inventory hạ tầng, sau đó cảnh báo hoặc thu hồi theo policy.

Không nên xóa mọi tài nguyên không có tag ngay lập tức. Có thể có tài nguyên được tạo bởi quy trình khác hoặc đang chờ đồng bộ. Cần có chế độ quarantine, thông báo owner và khoảng chờ nếu rủi ro cho phép.

## Quản lý chi phí và capacity

Preview tạo thêm tải cho cluster, database, network, registry và hệ thống quan sát. Nếu nhiều PR chạy đồng thời, tổng tài nguyên có thể vượt năng lực dù từng môi trường riêng lẻ rất nhỏ.

Các biện pháp kiểm soát gồm:

- Quota theo user, team, service hoặc repository.
- Giới hạn số preview hoạt động đồng thời.
- Giới hạn CPU, memory, storage, replica và số dependency.
- TTL mặc định, gia hạn có kiểm soát và cleanup tự động.
- Chia sẻ dependency chỉ khi có thể bảo đảm cô lập dữ liệu và tải.
- Tự động scale xuống hoặc sleep môi trường không có hoạt động nếu phù hợp.
- Ưu tiên hoặc xếp hàng request theo policy khi capacity thiếu.
- Gắn cost allocation tag với preview ID, owner và service.
- Theo dõi chi phí trung bình mỗi preview và chi phí của môi trường hết hạn chưa được xóa.

Không nên giảm chi phí bằng cách bỏ kiểm tra bảo mật hoặc dùng chung database có ghi giữa nhiều PR. Hãy chọn profile nhỏ, dùng stub khi phù hợp và thu hồi đúng hạn. Nếu preview cần nhiều tài nguyên để phản ánh hành vi thật, có thể yêu cầu người dùng nêu lý do hoặc dùng một tier có giới hạn riêng.

## Bảo mật cho mã nguồn và môi trường không tin cậy

PR có thể đến từ fork hoặc contributor chưa có quyền nội bộ. Mã được chạy trong preview có thể thực hiện lệnh tùy ý trong phạm vi workload. Vì vậy, không nên cấp cho preview quyền giống môi trường production.

Các nguyên tắc bảo vệ:

- Xác minh webhook, repository và commit nguồn.
- Dùng runner và workload identity riêng cho preview.
- Không cấp secret production hoặc quyền truy cập production data.
- Dùng secret sandbox có phạm vi và thời hạn ngắn nếu cần tích hợp.
- Giới hạn network egress và quyền truy cập service nội bộ.
- Áp dụng resource quota, pod security và image policy.
- Dùng dữ liệu tổng hợp hoặc đã làm sạch.
- Bảo vệ URL bằng SSO/proxy và giới hạn đối tượng truy cập.
- Quét image, dependency và cấu hình trước khi deploy theo mức rủi ro.
- Thu hồi credential và access grant khi preview kết thúc.
- Ghi audit requester, commit, executor, policy và các hành động quan trọng.

Nếu preview chạy mã từ fork, có thể dùng hai giai đoạn: bước đầu chạy test không có secret và quyền nội bộ; bước sau chỉ được kích hoạt bởi maintainer đã xác thực sau khi kiểm tra nguồn và policy. Cách làm này giảm nguy cơ mã không tin cậy đánh cắp credential trong pipeline.

## Quan sát và hỗ trợ preview

Một preview hữu ích cần cho biết nó đang ở đâu trong vòng đời và vì sao chưa sẵn sàng. Portal hoặc PR status nên hiển thị:

- Preview ID, service và PR/change ID.
- Commit SHA hoặc image digest đang chạy.
- Trạng thái operation và bước hiện tại.
- URL và điều kiện truy cập.
- Thời điểm tạo, TTL và thời hạn hết hiệu lực.
- Dependency được cấp hoặc dùng chung.
- Kết quả health check và smoke test.
- Owner, liên kết log, dashboard và runbook phù hợp.
- Lý do thất bại cùng hành động có thể thực hiện.

Log và metric nên gắn nhãn `previewId`, `serviceId`, `repositoryId`, `changeId` và `commitSha` để lọc. Không nên dùng branch name làm định danh duy nhất vì branch có thể đổi. Trace có thể giúp theo dõi request qua các service phụ thuộc trong preview.

Các chỉ số vận hành hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Time to preview ready | Thời gian từ yêu cầu tới lúc URL có thể sử dụng |
| Provision success rate | Tỷ lệ workflow cấp phát thành công |
| Deployment success rate | Tỷ lệ artifact triển khai thành công |
| Preview utilization | Tỷ lệ thời gian môi trường được sử dụng hoặc có hoạt động |
| Average lifetime | Thời gian tồn tại trung bình của preview |
| Expired resource count | Số tài nguyên quá hạn chưa được thu hồi |
| Cost per preview | Chi phí trung bình theo preview hoặc theo giờ |
| Cleanup success rate | Tỷ lệ teardown hoàn tất và được xác minh |
| Policy denial rate | Tỷ lệ request bị từ chối theo từng policy |

Nếu thời gian tạo preview cao, cần phân tích từng bước: chờ quota, tạo database, kéo image hay chạy smoke test. Nếu cleanup thất bại, cần xác định adapter hoặc resource type nào thường bị bỏ sót. Các chỉ số này giúp đội nền tảng cải thiện khả năng tự phục vụ và kiểm soát chi phí.

## Ví dụ xuyên suốt: preview cho PR của `orders-api`

Một lập trình viên mở PR số 184 để thay đổi quy trình tạo đơn hàng. Nhóm muốn reviewer kiểm tra API và giao diện quản trị trước khi merge.

**1. Yêu cầu tạo:** Người dùng chọn tạo preview từ Portal hoặc thêm label được hỗ trợ vào PR. Webhook được xác minh, Platform kiểm tra repository, requester, commit SHA và quota. Request gắn với `orders-api`, PR 184 và commit `a1b2c3d4e5f6`.

**2. Provision:** Workflow tạo preview ID `pv-184`, namespace riêng, quota và service account. Database preview được tạo riêng với dữ liệu synthetic; `orders-events` được thay bằng broker sandbox. Network policy chỉ cho phép những kết nối cần thiết.

**3. Deploy:** CI cung cấp image digest được build từ commit đã xác minh. Platform triển khai digest đó, cấu hình ingress nội bộ và gắn SSO proxy. Không có secret production được đưa vào môi trường.

**4. Verify:** Workflow kiểm tra deployment Ready, database migration hoàn tất, health endpoint phản hồi và một smoke test tạo đơn hàng thành công. Khi đạt, Portal và PR status hiển thị URL, commit SHA và TTL 48 giờ.

**5. Cập nhật:** Lập trình viên push commit mới. Platform nhận event, tạo revision mới và cập nhật preview. Reviewer nhìn thấy commit SHA mới sau khi smoke test đạt. Nếu deploy thất bại, trạng thái chuyển `DEGRADED` và hiển thị log phù hợp.

**6. Teardown:** PR được merge. Webhook kích hoạt cleanup, thu hồi ingress, secret, database, namespace và catalog reference. Reconciler kiểm tra inventory để xác nhận không còn tài nguyên preview bị bỏ quên. Audit ghi requester, commit, executor và kết quả thu hồi.

Nếu webhook đóng PR bị mất, TTL hoặc reconciler vẫn phát hiện preview đã hết hạn hoặc PR không còn mở và đưa môi trường vào teardown. Nhờ vậy, chi phí và tài nguyên không phụ thuộc hoàn toàn vào một sự kiện bên ngoài.

## Những sai lầm thường gặp

- **Tạo preview cho mọi thay đổi**: tăng chi phí và làm cạn capacity dù nhiều thay đổi không cần môi trường. Hãy dùng trigger theo nhu cầu và policy.
- **Dùng branch name làm phiên bản triển khai**: branch có thể thay đổi sau khi preview được tạo. Hãy ghi commit SHA và image digest.
- **Dùng chung database có ghi cho nhiều PR**: dữ liệu và migration có thể ảnh hưởng lẫn nhau. Hãy tạo database riêng hoặc dùng fixture/stub phù hợp.
- **Sao chép dữ liệu production nguyên trạng**: tăng rủi ro rò rỉ. Hãy dùng dữ liệu synthetic hoặc đã làm sạch theo policy.
- **Coi namespace là ranh giới bảo mật đầy đủ**: workload có thể truy cập network hoặc credential ngoài dự kiến. Hãy kết hợp RBAC, network policy, secret isolation và sandbox phù hợp.
- **Cấp secret production cho preview**: mã từ PR có thể làm lộ credential. Hãy dùng secret sandbox có scope hẹp.
- **Để URL preview public không có xác thực**: người ngoài có thể truy cập dữ liệu hoặc chức năng thử nghiệm. Hãy dùng SSO/proxy và policy truy cập.
- **Chỉ cleanup khi nhận webhook đóng PR**: webhook có thể mất hoặc đến trễ. Hãy dùng TTL và reconciler định kỳ.
- **Đánh dấu xóa ngay khi API nhận lệnh delete**: tài nguyên có thể còn tồn tại. Hãy xác minh inventory sau teardown.
- **Cho phép gia hạn không giới hạn**: preview có thể trở thành môi trường dài hạn không có owner rõ. Hãy đặt TTL và giới hạn gia hạn.
- **Không hiển thị commit đang chạy**: reviewer có thể đánh giá nhầm phiên bản. Hãy công bố commit SHA và deployment revision.
- **Không gắn chi phí với owner**: khó tìm nguồn tiêu thụ và xử lý tài nguyên bỏ quên. Hãy gắn preview ID, service và team vào cost metadata.

## Checklist thiết kế khả năng preview environment

- [ ] Preview gắn với service, repository, change ID và commit SHA bất biến.
- [ ] Có trigger on-demand hoặc quy tắc tự động rõ ràng.
- [ ] Webhook được xác minh và xử lý idempotent.
- [ ] Requester, owner, quota và policy được kiểm tra ở backend.
- [ ] Mô hình tài nguyên và ranh giới cô lập phù hợp với mức tin cậy của mã.
- [ ] Workload identity, RBAC, network và secret có phạm vi tối thiểu.
- [ ] Dependency thật, dùng chung hoặc stub được chọn theo mục tiêu kiểm thử.
- [ ] Dữ liệu là synthetic hoặc đã được làm sạch theo policy.
- [ ] Artifact được triển khai theo commit SHA hoặc digest bất biến.
- [ ] URL có xác thực, exposure và quyền chia sẻ rõ ràng.
- [ ] Có health check, smoke test và trạng thái sẵn sàng có thể quan sát.
- [ ] TTL, gia hạn, teardown và reconciler được định nghĩa.
- [ ] Cleanup có thể retry và được xác minh bằng trạng thái tài nguyên thực tế.
- [ ] Chi phí, quota, capacity và tài nguyên bỏ quên được theo dõi.
- [ ] Audit liên kết requester, operation, executor, resource và kết quả.
- [ ] Portal hoặc PR status hiển thị commit, URL, trạng thái và thời hạn.

Preview environment tạo ra một điểm kiểm tra thực tế cho từng đề xuất thay đổi khi nhóm cần. Khi request được gắn với commit cụ thể, tài nguyên được cô lập, dữ liệu và quyền được kiểm soát, còn TTL cùng cleanup được tự động hóa, Platform có thể cung cấp môi trường nhanh mà vẫn giữ được an toàn và chi phí trong giới hạn. Đây là một khả năng tự phục vụ giúp nhóm phát triển đánh giá thay đổi trước khi hợp nhất và đưa chúng vào lộ trình phát hành chung.
