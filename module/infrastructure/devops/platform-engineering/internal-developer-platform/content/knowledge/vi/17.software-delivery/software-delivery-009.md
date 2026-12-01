# Cung cấp hành động quay lại phiên bản với thông tin rủi ro và giới hạn

## 1. Vì sao cần một hành động rollback có thông tin đầy đủ?

Sau khi một phiên bản dịch vụ được triển khai, lỗi có thể xuất hiện do thay đổi mã nguồn, dependency, cấu hình, image, hạ tầng hoặc tương tác giữa các thành phần. Khi lỗi ảnh hưởng người dùng hoặc làm SLO suy giảm, đội phát triển cần khôi phục dịch vụ nhanh chóng. Internal Developer Platform (IDP) có thể cung cấp hành động rollback trong portal hoặc self-service API để người có quyền quay lại một phiên bản đã triển khai trước đó.

Tuy nhiên, rollback không đơn giản là chọn một phiên bản cũ rồi nhấn nút. Phiên bản cũ có thể không còn tương thích với schema database hiện tại, config đã thay đổi, secret đã bị xoay vòng hoặc dependency đã được nâng cấp. Một lần rollback có thể khôi phục lỗi ứng dụng nhưng đồng thời làm mất dữ liệu mới, phá vỡ hợp đồng API hoặc gây gián đoạn cho consumer.

Vì vậy, IDP cần cung cấp hành động quay lại phiên bản cùng **thông tin rủi ro, điều kiện áp dụng và giới hạn rõ ràng**. Người dùng cần biết phiên bản đích, phạm vi thay đổi, tác động có thể xảy ra, điều kiện tiên quyết, những gì không được hoàn tác và bước xác minh sau khi thực hiện.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, rollback là một capability của quy trình phân phối phần mềm. Nền tảng nên liên kết release, artifact, cấu hình, môi trường, operation và telemetry để đưa ra quyết định có bằng chứng, đồng thời giữ quyền kiểm soát theo môi trường và mức độ rủi ro.

## 2. Rollback là gì và có những phạm vi nào?

Rollback là hành động đưa một phần hoặc toàn bộ hệ thống về trạng thái phiên bản trước đó đã được xác định. Phạm vi rollback phải được nêu rõ vì các lớp của một ứng dụng có vòng đời và khả năng đảo ngược khác nhau.

| Phạm vi | Ví dụ | Giới hạn cần xem xét |
|---|---|---|
| Application artifact | Triển khai lại container image hoặc binary trước đó | Artifact cũ còn trong registry và tương thích với runtime hiện tại không? |
| Configuration | Khôi phục config revision hoặc feature flag | Giá trị cũ có còn hợp lệ với secret, endpoint và policy hiện tại không? |
| Traffic routing | Chuyển traffic về deployment hoặc cell trước đó | Phiên bản đích còn healthy và có đủ capacity không? |
| Infrastructure | Khôi phục một thay đổi hạ tầng qua IaC hoặc snapshot | Thay đổi có ảnh hưởng dữ liệu, network, identity hoặc tài nguyên dùng chung không? |
| Database/schema | Khôi phục dữ liệu hoặc schema về trạng thái trước | Có mất dữ liệu đã ghi sau thời điểm backup không? Migration có thực sự đảo ngược được không? |
| Release nhiều service | Đồng bộ phiên bản tương thích giữa các service | Consumer/provider có đang dùng hợp đồng mới không? |

Một nút rollback cần mô tả nó tác động tới phạm vi nào. Ví dụ, “Rollback application release” có thể chỉ đổi image và cấu hình ứng dụng, không tự khôi phục database, message đã xử lý hoặc dữ liệu người dùng.

## 3. Phân biệt rollback, roll forward và traffic shift

Rollback không phải lúc nào cũng là lựa chọn tốt nhất. Khi lỗi đã được hiểu và có bản sửa an toàn, triển khai một phiên bản mới (roll forward) có thể ít rủi ro hơn quay lại phiên bản cũ. Khi lỗi chỉ ảnh hưởng một phần traffic, chuyển traffic sang một deployment healthy khác có thể khôi phục dịch vụ nhanh mà không thay đổi release đang chạy.

| Cách xử lý | Khi phù hợp | Rủi ro hoặc giới hạn |
|---|---|---|
| Rollback | Phiên bản trước đã được kiểm chứng, còn tương thích và có thể khôi phục nhanh | Có thể không tương thích dữ liệu/config hiện tại hoặc làm mất thay đổi cần thiết |
| Roll forward | Đã có bản sửa, hoặc phiên bản cũ không tương thích | Cần build, kiểm tra và triển khai phiên bản mới; có thể mất thêm thời gian |
| Traffic shift | Có deployment/cell khác healthy và có thể chuyển traffic | Chỉ hiệu quả nếu deployment thay thế có capacity và dữ liệu nhất quán |
| Disable feature | Lỗi nằm ở một chức năng có feature flag | Không giải quyết được lỗi nền tảng hoặc thay đổi không được kiểm soát bởi flag |
| Scale/mitigate | Lỗi do quá tải hoặc thiếu capacity | Có thể tăng chi phí và không xử lý lỗi logic |

IDP nên hiển thị lựa chọn phù hợp với nguyên nhân đã biết, nhưng không tự kết luận chắc chắn khi chưa có bằng chứng. Nếu lỗi gây mất an toàn dữ liệu hoặc có dấu hiệu bảo mật, cần áp dụng quy trình incident và containment tương ứng trước khi chọn rollback thông thường.

## 4. Xác định release và phiên bản đích có thể quay lại

Một hành động rollback an toàn cần dựa trên lịch sử release đáng tin cậy. Chỉ lưu tag như `latest` hoặc `previous` là không đủ vì tag có thể bị di chuyển hoặc ghi đè.

Mỗi release nên lưu tối thiểu:

- Service ID và môi trường đã triển khai.
- Release ID, version và commit SHA.
- Artifact digest hoặc định danh bất biến.
- Phiên bản template, runtime và deployment manifest.
- Config revision hoặc tham chiếu tới cấu hình đã áp dụng.
- Thời điểm triển khai, người/identity khởi tạo và operation ID.
- Kết quả rollout, health check và trạng thái sau triển khai.
- Dependency và migration liên quan nếu có.

Phiên bản đích cần là một release đã từng được triển khai thành công trong môi trường tương ứng hoặc đã được phê duyệt cho môi trường đó. Không nên cho phép rollback tùy ý tới một image không rõ nguồn gốc hoặc chưa qua quy trình kiểm tra.

### 4.1. Artifact bất biến

Build một artifact rồi promotion qua development, staging và production giúp đảm bảo phiên bản được chạy là cùng một artifact đã kiểm thử. IDP nên lưu digest thay vì chỉ lưu tag. Khi rollback, hệ thống triển khai lại đúng digest đã biết, không build lại mã nguồn cũ vì dependency hoặc build environment có thể đã thay đổi.

### 4.2. Lịch sử và retention

Artifact, config revision và manifest cần được giữ đủ lâu theo chính sách rollback. Nếu release cũ đã bị xóa khỏi registry, nút rollback không thể thực hiện đúng mục tiêu. Portal nên hiển thị phiên bản nào còn sẵn sàng, phiên bản nào đã hết retention và lý do không thể chọn.

### 4.3. Không nhầm phiên bản ứng dụng với phiên bản dữ liệu

Release application và database schema có thể tiến triển độc lập. IDP cần lưu thông tin migration đã áp dụng hoặc schema compatibility level để đánh giá liệu ứng dụng cũ còn chạy được với database hiện tại.

## 5. Đánh giá rủi ro trước khi cho phép rollback

Trước khi thực hiện, workflow nên tạo một rollback assessment gồm phạm vi, phiên bản đích, bằng chứng và giới hạn. Không nên chỉ hỏi “Bạn có chắc chắn?” mà không cho người dùng biết họ đang xác nhận điều gì.

### 5.1. Các yếu tố cần đánh giá

| Yếu tố | Câu hỏi kiểm tra | Tín hiệu rủi ro |
|---|---|---|
| Artifact | Artifact đích còn tồn tại, đúng digest và đã được xác minh? | Artifact bị xóa, tag mutable hoặc nguồn không rõ |
| Health | Phiên bản đích từng chạy healthy trong môi trường này? | Release cũ cũng từng có lỗi hoặc không đủ bằng chứng |
| Database/schema | Schema hiện tại có tương thích với application cũ? | Migration phá vỡ tương thích hoặc đã xóa trường cũ |
| Data semantics | Phiên bản cũ có hiểu được dữ liệu đã ghi bởi phiên bản mới? | Dữ liệu mới dùng enum, encoding hoặc format cũ không hiểu |
| Configuration | Config đích có còn hợp lệ với runtime và policy hiện tại? | Config cũ tham chiếu endpoint hoặc secret đã hết hiệu lực |
| Dependency | Provider/consumer khác có tương thích với phiên bản đích? | Hợp đồng API/event đã thay đổi không tương thích |
| Capacity | Deployment đích có đủ tài nguyên để nhận traffic? | Replica thiếu, node pool hoặc quota không đủ |
| Security | Phiên bản đích có lỗ hổng hoặc bị thu hồi? | CVE nghiêm trọng, credential lộ hoặc policy deny |
| Scope | Chỉ service nào, môi trường nào và region nào bị thay đổi? | Phạm vi rộng hơn dự kiến hoặc có shared dependency |
| Change window | Có incident, migration hoặc release khác đang chạy? | Các thay đổi đồng thời có thể xung đột |

### 5.2. Phân loại mức rủi ro

IDP có thể dùng mức rủi ro để quyết định hành động và approval. Mức cụ thể phải được tổ chức định nghĩa và hiệu chỉnh theo criticality của service.

| Mức | Ví dụ điều kiện | Cách xử lý gợi ý |
|---|---|---|
| Thấp | Rollback application stateless, artifact cũ còn, config tương thích, không có migration | Service owner có quyền có thể thực hiện và theo dõi |
| Trung bình | Có config hoặc traffic routing thay đổi, dependency cần xác minh | Yêu cầu xác nhận owner và pre-check bổ sung |
| Cao | Production critical, nhiều consumer, database migration hoặc thay đổi network/identity | Cần incident commander/change approver và kế hoạch phục hồi rõ |
| Không được phép tự động | Artifact đích bị thu hồi, schema không tương thích, dữ liệu có nguy cơ mất hoặc policy cấm | Chặn rollback tự động; yêu cầu roll forward hoặc quy trình phục hồi chuyên biệt |

Không nên chỉ cộng điểm từ nhiều yếu tố rồi bỏ qua một điều kiện cấm. Một artifact có lỗ hổng đã bị thu hồi vẫn không được triển khai chỉ vì các yếu tố khác có điểm rủi ro thấp.

## 6. Những giới hạn rollback phải hiển thị rõ

Rollback thường chỉ đảo ngược một số thay đổi có thể kiểm soát. IDP cần công bố những giới hạn quan trọng trước khi người dùng xác nhận.

### 6.1. Không tự hoàn tác dữ liệu đã ghi

Quay lại application image không tự xóa hoặc đảo ngược dữ liệu đã được phiên bản mới ghi vào database. Nếu phiên bản mới tạo record theo schema hoặc semantics mới, phiên bản cũ có thể đọc sai hoặc bỏ qua dữ liệu đó.

### 6.2. Không tự đảo ngược database migration

Migration có thể phá vỡ tương thích, ví dụ xóa cột, đổi kiểu dữ liệu hoặc thay đổi ý nghĩa giá trị. Down migration không phải lúc nào cũng có thể phục hồi thông tin đã mất. Trước khi rollback application, cần biết migration nào đã chạy và chiến lược tương thích đang áp dụng.

### 6.3. Không tự khôi phục side effects bên ngoài

Email đã gửi, thanh toán đã xử lý, webhook đã gọi, message đã phát hoặc tác vụ đã kích hoạt ở hệ thống khác không biến mất khi application được rollback. Nếu cần sửa side effect, phải có workflow bù trừ hoặc quy trình nghiệp vụ riêng.

### 6.4. Không khôi phục credential đã bị thu hồi

Config hoặc release cũ có thể tham chiếu secret đã rotate hoặc revoke. IDP không nên phục hồi secret cũ chỉ để làm rollback thành công. Cần xác minh credential hiện hành tương thích và cấp lại qua secret manager nếu policy cho phép.

### 6.5. Không đảm bảo phiên bản cũ vẫn được hỗ trợ

Runtime, base image, API dependency hoặc certificate policy có thể đã thay đổi. Một phiên bản từng chạy trước đây không có nghĩa vẫn an toàn và được hỗ trợ ở thời điểm hiện tại.

### 6.6. Không phải mọi deployment đều có thể rollback ngay

Blue-green hoặc canary có thể giữ deployment cũ trong một khoảng thời gian, nhưng rolling deployment có thể đã thay thế dần các instance cũ. Nếu artifact cũ không còn hoặc capacity đã được thu hồi, hệ thống cần redeploy từ artifact đã lưu, việc này có thể mất thêm thời gian.

## 7. Thiết kế trải nghiệm rollback trong IDP

Một giao diện tốt cần giúp người dùng hiểu mục tiêu, phạm vi và tác động trước khi xác nhận.

Trang release/service có thể hiển thị:

- Phiên bản hiện tại và trạng thái health.
- Danh sách release trước đó cùng thời điểm và kết quả rollout.
- Artifact digest và config revision của phiên bản được chọn.
- Môi trường và phạm vi rollback.
- Kết quả pre-check về database, dependency, config và security.
- Mức rủi ro cùng lý do.
- Những giới hạn không thể tự động hoàn tác.
- Yêu cầu approval hoặc điều kiện cần đáp ứng.
- Kế hoạch verify sau rollback và liên kết operation.

Trước khi thực hiện, giao diện nên tóm tắt rõ:

| Nội dung | Ví dụ hiển thị |
|---|---|
| Current release | `order-status-api 2.5.0` |
| Target release | `order-status-api 2.4.3` |
| Artifact | Digest `sha256:...` đã lưu trong registry |
| Environment | Production, region được chọn |
| Scope | Application deployment và traffic routing |
| Database | Không rollback; schema hiện tại được xác nhận tương thích |
| Config | Dùng config revision đã kiểm tra với release đích |
| Risk | Trung bình — cần xác minh dependency contract |
| Approval | Service owner và change approver theo policy |
| Verification | Rollout health, error rate, latency và smoke test |

Các giá trị trên chỉ là ví dụ minh họa. Giao diện phải lấy dữ liệu thực từ release history và assessment, không hiển thị thông tin giả định như thể đã được kiểm tra.

Nút hành động nên thể hiện rõ “Quay lại release 2.4.3 trong production” thay vì nhãn chung “Rollback”. Nếu điều kiện không đạt, hãy vô hiệu hóa hành động và nêu nguyên nhân cùng cách xử lý.

## 8. Quy trình thực thi rollback

Rollback cần được thực hiện qua workflow có theo dõi, không phải một lệnh tùy ý chạy trực tiếp từ giao diện.

1. **Request:** người dùng chọn service, môi trường và release đích; nhập lý do hoặc incident reference.
2. **Authorize:** IDP xác thực người dùng, vai trò, quyền môi trường và quyền rollback.
3. **Assess:** kiểm tra artifact, config, schema compatibility, dependency, security, capacity và các change đang chạy.
4. **Approval:** yêu cầu phê duyệt theo criticality và risk policy.
5. **Prepare:** xác nhận artifact/config còn tồn tại, capacity và health của target; chuẩn bị traffic strategy.
6. **Execute:** triển khai target artifact hoặc chuyển traffic theo chiến lược được hỗ trợ.
7. **Verify:** kiểm tra rollout, health, SLI, smoke test và lỗi nghiệp vụ.
8. **Decide:** nếu đạt, đánh dấu rollback thành công; nếu không, dừng hoặc chuyển sang kế hoạch phục hồi tiếp theo.
9. **Record:** lưu operation, người yêu cầu, approver, release trước/sau, assessment và kết quả.

```mermaid
flowchart TD
    A[Chọn release đích] --> B[Authorize request]
    B --> C[Pre-rollback assessment]
    C --> D{Có điều kiện cấm?}
    D -->|Có| E[Block và hướng dẫn phương án khác]
    D -->|Không| F{Cần approval?}
    F -->|Có| G[Chờ approver]
    G --> H{Được duyệt?}
    H -->|Không| E
    H -->|Có| I[Prepare target và capacity]
    F -->|Không| I
    I --> J[Deploy target hoặc shift traffic]
    J --> K[Verify health và SLI]
    K --> L{Kết quả đạt?}
    L -->|Có| M[Record successful rollback]
    L -->|Không| N[Stop, mitigate hoặc roll forward]
    M --> O[Thông báo kết quả]
    N --> O
    E --> O
```

Mỗi bước cần có operation ID và trạng thái. Người dùng có thể theo dõi tiến độ, lỗi và kết quả mà không phải gửi lại request.

## 9. Các chiến lược triển khai hỗ trợ rollback

Khả năng rollback phụ thuộc chiến lược deployment và cách duy trì phiên bản trước.

### 9.1. Rolling update

Các instance được thay dần theo từng đợt. Nếu health check thất bại, controller có thể dừng rollout hoặc khôi phục ReplicaSet/Revision trước đó tùy nền tảng. Tuy nhiên, việc khôi phục chỉ an toàn khi artifact cũ, config và capacity còn sẵn sàng.

### 9.2. Blue-green

Hai deployment tồn tại song song. Traffic chuyển từ blue sang green sau khi kiểm tra. Nếu green có lỗi, traffic có thể quay lại blue trong khi blue vẫn còn hoạt động. Cần duy trì capacity, dữ liệu và session compatibility cho cả hai phiên bản.

### 9.3. Canary

Phiên bản mới nhận một phần traffic. Nếu error rate hoặc latency vượt ngưỡng, hệ thống có thể dừng rollout và chuyển traffic về phiên bản ổn định. Canary giúp phát hiện lỗi sớm nhưng chỉ có ích khi metric, sample size và thời gian quan sát đủ đại diện.

### 9.4. Feature flag

Một tính năng có thể được tắt mà không cần triển khai lại toàn bộ application. Feature flag hữu ích cho thay đổi chức năng được thiết kế để kiểm soát bằng flag. Flag cần owner, trạng thái mặc định, phạm vi rollout và thời hạn dọn dẹp; không nên dùng flag để thay thế quản lý release.

| Chiến lược | Khả năng quay lại | Chi phí hoặc giới hạn |
|---|---|---|
| Rolling update | Khôi phục revision cũ hoặc redeploy artifact cũ | Phiên bản cũ có thể không còn đủ replica/capacity |
| Blue-green | Chuyển traffic về deployment trước | Cần chạy song song và giữ dữ liệu/session tương thích |
| Canary | Dừng rollout và chuyển traffic về stable | Cần metric đủ tốt và kiểm soát traffic chính xác |
| Feature flag | Tắt chức năng mới | Chỉ áp dụng cho chức năng được thiết kế điều khiển bằng flag |

## 10. Database migration và chiến lược tương thích

Database là một trong những giới hạn quan trọng nhất của rollback. Application rollback thường nhanh hơn database rollback, vì dữ liệu có thể đã được ghi theo schema mới.

### 10.1. Expand-and-contract

Một chiến lược phổ biến là chia thay đổi schema thành nhiều giai đoạn:

1. **Expand:** thêm cột, bảng hoặc API mới theo cách vẫn tương thích với phiên bản cũ.
2. **Dual compatibility:** application cũ và mới cùng có thể đọc/ghi trong giai đoạn chuyển tiếp, nếu thiết kế cho phép.
3. **Migrate data:** chuyển đổi dữ liệu theo batch và kiểm tra kết quả.
4. **Switch usage:** phiên bản mới bắt đầu sử dụng schema mới sau khi tương thích được xác minh.
5. **Contract:** chỉ xóa trường hoặc cấu trúc cũ sau khi không còn consumer nào sử dụng và rollback window đã kết thúc.

Nhờ trì hoãn bước contract, application có thể quay lại phiên bản cũ trong khoảng thời gian schema vẫn hỗ trợ nó. Sau khi đã xóa cột hoặc thay đổi không tương thích, rollback application có thể không còn an toàn.

### 10.2. Migration có thể đảo ngược và không thể đảo ngược

Migration thêm index hoặc thêm cột nullable thường dễ xử lý hơn migration xóa dữ liệu hoặc đổi semantics. Tuy nhiên, ngay cả một migration có down script cũng không bảo đảm khôi phục dữ liệu đã mất. IDP cần phân loại migration và yêu cầu owner khai báo:

- Migration có phá vỡ tương thích không?
- Có thể chạy đồng thời với phiên bản application cũ không?
- Down migration có mất dữ liệu không?
- Có backup/snapshot và restore point phù hợp không?
- Có cần maintenance window hoặc approval riêng không?

Không nên tự động chạy down migration chỉ vì người dùng chọn rollback application. Database recovery cần workflow riêng, đánh giá data loss và phê duyệt theo policy.

## 11. Khi nào rollback bị chặn hoặc cần quy trình riêng?

IDP nên có các điều kiện rõ ràng để chặn hành động hoặc chuyển sang quy trình phục hồi chuyên biệt.

- Artifact đích đã bị xóa, không xác minh được digest hoặc không rõ nguồn gốc.
- Release đích có lỗ hổng nghiêm trọng, đã bị thu hồi hoặc vi phạm policy hiện hành.
- Database schema hiện tại không tương thích với application đích.
- Phiên bản đích yêu cầu secret hoặc certificate đã bị thu hồi và không thể cấp lại hợp lệ.
- Dependency provider/consumer đã chuyển sang hợp đồng mới không tương thích.
- Traffic hoặc session đang xử lý không thể chuyển an toàn.
- Capacity của phiên bản đích không đủ để nhận tải.
- Có migration, deployment hoặc change khác đang chạy trên cùng phạm vi.
- Người yêu cầu không có quyền hoặc approval bắt buộc chưa hoàn tất.
- Rollback có thể làm mất dữ liệu, lặp side effect hoặc vi phạm retention.

Khi bị chặn, hệ thống cần chỉ ra điều kiện cụ thể, bằng chứng và lựa chọn thay thế: roll forward, disable feature, traffic shift, data repair hoặc incident recovery. Không nên chỉ trả “Rollback not allowed”.

## 12. Kiểm tra sau rollback và tiêu chí thành công

Một lần triển khai lại artifact cũ chưa đồng nghĩa dịch vụ đã được khôi phục. Cần xác minh hành vi thực tế sau khi rollback.

Các kiểm tra nên gồm:

- Deployment đạt trạng thái hoàn tất và số replica sẵn sàng đủ.
- Startup, readiness và liveness probe hoạt động đúng.
- Error rate, latency, saturation và traffic trở về phạm vi chấp nhận.
- Smoke test hoặc synthetic transaction quan trọng thành công.
- Dependency connection và authentication hoạt động.
- Message queue lag, retry và dead-letter rate không tăng bất thường.
- Không phát sinh lỗi dữ liệu hoặc side effect lặp.
- Service owner và incident commander xác nhận kết quả khi cần.

Ngưỡng thành công nên dựa trên SLI/SLO của service và thời gian quan sát đủ để phát hiện lỗi. Không nên kết thúc operation ngay khi deployment controller báo `available` nếu traffic thật hoặc dependency chưa được xác minh.

Nếu kiểm tra không đạt, workflow cần dừng rollout tiếp theo và chuyển sang phương án đã chuẩn bị. Không nên tự động rollback lặp lại qua nhiều release cũ vì mỗi bước có thể làm tăng rủi ro.

## 13. Bảo mật, quyền và audit

Rollback production là hành động thay đổi trạng thái hệ thống và có thể ảnh hưởng dữ liệu hoặc người dùng. Quyền thực hiện cần được kiểm soát theo service, môi trường và criticality.

- Xác thực người yêu cầu và kiểm tra vai trò service owner/operator.
- Yêu cầu approval cho production hoặc workload quan trọng theo policy.
- Tách quyền deploy thông thường khỏi quyền phục hồi dữ liệu hoặc thay đổi hạ tầng.
- Chỉ cho phép chọn artifact đã được xác minh và còn được phép sử dụng.
- Không đưa secret vào rollback request hoặc operation record; dùng secret reference.
- Ghi audit lý do, incident/change reference, release trước/sau, config revision, approver và kết quả.
- Ghi lại các giới hạn đã được người dùng xác nhận và những điều kiện bị bỏ qua theo quy trình break-glass.
- Dùng service identity có quyền tối thiểu cho workflow thực thi.

Nếu cần break-glass trong incident nghiêm trọng, phải ghi lý do, người phê duyệt, phạm vi và thời hạn quyền. Break-glass không làm cho một artifact bị thu hồi vì lý do bảo mật trở nên an toàn để triển khai.

## 14. Ví dụ xuyên suốt: rollback một API production

Nhóm Commerce triển khai `order-status-api` phiên bản `2.5.0` lên production. Sau rollout, error rate tăng và một số request trả lỗi do thay đổi trong xử lý trạng thái đơn hàng.

**Bước 1 — Phát hiện:** deployment telemetry cho thấy error rate vượt SLO và alert tạo incident. IDP liên kết incident với release `2.5.0`, artifact digest, commit SHA và config revision.

**Bước 2 — Đề xuất target:** release history hiển thị `2.4.3` là bản gần nhất từng chạy healthy. Portal kiểm tra artifact digest còn trong registry, config revision có thể dùng và dependency contract vẫn tương thích.

**Bước 3 — Đánh giá database:** release `2.5.0` đã chạy migration thêm một cột nullable nhưng chưa xóa trường cũ. Assessment xác nhận `2.4.3` vẫn có thể chạy với schema hiện tại. IDP nêu rõ rollback không đảo ngược migration và không xóa dữ liệu được ghi bởi `2.5.0`.

**Bước 4 — Quyền và approval:** service owner yêu cầu rollback production, incident commander xác nhận phạm vi và approver theo policy chấp thuận. Operation ghi lại lý do và release đích.

**Bước 5 — Thực thi:** workflow triển khai đúng artifact digest `2.4.3`, sử dụng config revision đã kiểm tra và chuyển traffic theo chiến lược rollout. Database không bị rollback.

**Bước 6 — Xác minh:** IDP kiểm tra rollout, readiness, smoke test, error rate, latency và queue lag. Khi các chỉ số trở về ngưỡng chấp nhận trong thời gian quan sát, operation được đánh dấu thành công và liên kết tới dashboard cùng incident.

| Nội dung | Kết quả trong ví dụ |
|---|---|
| Phiên bản hiện tại | `2.5.0` |
| Phiên bản đích | `2.4.3` |
| Artifact | Digest bất biến còn trong registry |
| Database | Giữ schema hiện tại; migration thêm cột tương thích |
| Config | Dùng revision đã xác minh với `2.4.3` |
| Rủi ro | Trung bình; dữ liệu mới không bị đảo ngược |
| Approval | Incident commander và approver theo policy |
| Xác minh | Rollout, smoke test, error rate, latency và queue lag |
| Giới hạn | Không hoàn tác side effect hoặc dữ liệu đã ghi |

Ví dụ cho thấy thông tin giới hạn là một phần của quyết định, không phải chú thích sau khi rollback.

## 15. Mô hình dữ liệu cho rollback assessment

Một assessment record có thể lưu các dữ liệu cần thiết để xem lại quyết định và nối với operation.

```yaml
rollbackAssessment:
  assessmentId: rb-assess-41a2
  serviceRef: service:order-status-api
  environment: production
  currentRelease: 2.5.0
  targetRelease: 2.4.3
  artifactDigest: sha256:example-digest
  configRevision: config-rev-184
  databaseCompatibility:
    status: compatible
    migrationRollbackIncluded: false
  dependencyCheck: passed
  securityCheck: passed
  capacityCheck: passed
  riskLevel: medium
  limitations:
    - Application rollback does not revert database writes
    - External side effects are not reversed
  approvalRequired: true
  decision: eligible_pending_approval
```

Đây là schema khái niệm. Assessment cần có thời điểm tạo, thời hạn, nguồn bằng chứng, người thực hiện và version của release/dependency state. Nếu dữ liệu thay đổi trong lúc chờ approval, workflow phải đánh giá lại trước khi thực thi.

## 16. Đo lường chất lượng rollback

Đội nền tảng cần đo cả tốc độ phục hồi và mức độ an toàn của quyết định.

| Nhóm | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Tốc độ | Thời gian từ phát hiện tới rollback decision và tới service recovery | Quy trình có giảm thời gian ảnh hưởng không? |
| Hiệu quả | Tỷ lệ rollback khôi phục SLI/SLO; tỷ lệ phải roll forward | Rollback có thực sự giải quyết nguyên nhân không? |
| An toàn | Rollback bị chặn do incompatibility, data loss hoặc artifact revoked | Pre-check có phát hiện đúng giới hạn không? |
| Chất lượng release history | Tỷ lệ release có artifact/config metadata đầy đủ và retention hợp lệ | Có thể chọn đúng target không? |
| Database | Migration tương thích, restore test, data repair incident | Rollback có bảo vệ dữ liệu không? |
| Quy trình | Thời gian approval, tỷ lệ rollback có incident/change reference | Kiểm soát có hiệu quả và đủ nhanh không? |
| Tác động phụ | Side effect lặp, queue lag, consumer error sau rollback | Hệ thống phụ thuộc có ổn định không? |

Không nên tối ưu chỉ số “thời gian nhấn nút rollback”. Mục tiêu là thời gian tới khi dịch vụ thực sự phục hồi và dữ liệu vẫn đúng. Nếu rollback thường xuyên thất bại do thiếu artifact hoặc config, cần cải thiện retention và release metadata. Nếu rollback bị chặn vì schema incompatibility, cần cải thiện chiến lược migration trước khi phát hành.

## 17. Những sai lầm thường gặp

- **Chỉ lưu tag phiên bản:** tag có thể bị ghi đè hoặc trỏ tới artifact khác. Hãy lưu digest bất biến.
- **Coi rollback application là rollback toàn hệ thống:** database và side effect có vòng đời riêng. Hãy nêu rõ phạm vi.
- **Chạy down migration tự động:** có thể mất dữ liệu. Hãy đánh giá tương thích và dùng quy trình phục hồi dữ liệu riêng.
- **Không kiểm tra dependency:** phiên bản cũ có thể không tương thích với provider mới. Hãy kiểm tra contract trước khi triển khai.
- **Rollback về artifact có lỗ hổng:** phiên bản cũ có thể đã bị thu hồi. Hãy áp dụng security policy hiện hành.
- **Không giữ artifact/config cũ:** release history tồn tại nhưng không thể thực thi. Hãy quản lý retention và kiểm tra availability.
- **Chỉ xác nhận deployment available:** traffic hoặc nghiệp vụ vẫn có thể lỗi. Hãy verify SLI và smoke test.
- **Cho mọi người rollback production:** dễ gây thay đổi không kiểm soát. Hãy phân quyền và approval theo rủi ro.
- **Không ghi lý do và kết quả:** khó kiểm toán và học từ incident. Hãy lưu operation, release, approver và evidence.
- **Tự động rollback liên tục:** có thể tạo vòng lặp giữa nhiều phiên bản. Hãy giới hạn hành động và chuyển sang incident decision khi verify thất bại.

## 18. Kết luận

IDP nên cung cấp rollback như một hành động có kiểm soát, gắn với release history, artifact bất biến, config revision, dependency và trạng thái runtime. Trước khi thực hiện, người dùng cần thấy phiên bản đích, phạm vi, rủi ro, điều kiện tương thích, approval và những giới hạn không thể tự động hoàn tác.

Rollback application không tự đảo ngược dữ liệu, database migration hoặc side effect bên ngoài. Với thay đổi không tương thích, artifact bị thu hồi hoặc nguy cơ mất dữ liệu, workflow cần chặn rollback thông thường và hướng tới roll forward hoặc quy trình phục hồi chuyên biệt. Sau khi triển khai, phải xác minh health và SLI trước khi kết luận dịch vụ đã phục hồi. Khi các quyết định và giới hạn được hiển thị minh bạch, đội phát triển có thể phản ứng nhanh với sự cố mà vẫn giữ an toàn cho dữ liệu và các dịch vụ phụ thuộc.
