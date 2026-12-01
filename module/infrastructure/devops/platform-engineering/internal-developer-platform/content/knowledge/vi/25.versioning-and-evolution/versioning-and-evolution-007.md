# Thử phiên bản mới với một nhóm người dùng trước khi mở rộng

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi một phiên bản mới của ứng dụng, template, adapter hoặc capability nền tảng sẵn sàng, việc đưa nó đến tất cả người dùng cùng lúc có thể tạo ra rủi ro lớn. Một lỗi nhỏ trong cấu hình, dependency hoặc hành vi mới có thể ảnh hưởng hàng trăm service, nhiều team và nhiều môi trường.

Progressive rollout là cách phát hành theo từng nhóm nhỏ rồi mở rộng khi có đủ bằng chứng rằng phiên bản mới hoạt động tốt. Thay vì chuyển toàn bộ traffic hoặc toàn bộ người dùng ngay lập tức, đội phát hành bắt đầu với một cohort có phạm vi rõ, quan sát các chỉ số kỹ thuật và nghiệp vụ, dừng khi có dấu hiệu bất thường, rồi mới tăng phạm vi. Cách làm này giới hạn blast radius và tạo cơ hội phát hiện lỗi trong điều kiện sử dụng thực tế.

Thử phiên bản mới với một nhóm người dùng không chỉ là đặt tỷ lệ rollout ở mức 5%. Cần xác định ai nằm trong nhóm thử nghiệm, phiên bản nào được thử, họ được tiếp xúc với tính năng nào, dữ liệu nào được ghi nhận, tiêu chí nào cho phép mở rộng và ai có quyền dừng. Một rollout tốt có cohort đại diện, assignment ổn định, guardrail đo được, thời gian quan sát phù hợp và kế hoạch rollback đã kiểm chứng.

## Progressive rollout là gì?

Progressive rollout là quá trình tăng dần phạm vi tiếp xúc với phiên bản mới qua các giai đoạn. Mỗi giai đoạn có mục tiêu, cohort, thời gian quan sát và tiêu chí tiếp tục riêng. Phiên bản chỉ được mở rộng khi đạt các điều kiện đã định trước.

Một luồng phổ biến:

1. Kiểm tra artifact, cấu hình, migration và dependency trước khi phát hành.
2. Triển khai cho nhóm nội bộ hoặc môi trường thử nghiệm.
3. Mở cho một cohort pilot nhỏ, có owner và khả năng phản hồi.
4. Mở rộng theo tỷ lệ hoặc theo ring khi guardrail vẫn đạt.
5. Mở rộng đến toàn bộ population mục tiêu.
6. Theo dõi sau phát hành và thu hồi các cơ chế rollout tạm thời.

Progressive rollout có thể áp dụng ở nhiều lớp:

- **Application version:** chạy binary hoặc container image mới cho một phần instance.
- **Traffic routing:** chuyển một phần request đến phiên bản mới.
- **Feature flag:** bật hành vi mới cho một nhóm user, team hoặc tenant.
- **Platform capability:** mở một tính năng IDP cho một số team trước.
- **Template/version:** cho phép nhóm pilot sử dụng template mới trước khi đặt làm mặc định.
- **Adapter/provider:** thử integration mới với một số service hoặc project.

Các lớp này có thể được kết hợp. Ví dụ, deploy phiên bản mới của order-api vào một nhóm pod canary, nhưng chỉ bật tính năng checkout mới cho một cohort nhỏ. Điều đó cho phép tách rủi ro của code deployment khỏi rủi ro của hành vi sản phẩm.

## Phân biệt rollout, canary và experiment

Các thuật ngữ thường được dùng gần nhau nhưng trả lời những câu hỏi khác nhau.

| Cách làm | Câu hỏi chính | Cách chọn nhóm | Kết quả mong đợi |
| --- | --- | --- | --- |
| Progressive rollout | Phiên bản có an toàn để mở rộng không? | Tăng dần theo ring, tỷ lệ hoặc tenant | Mở rộng hoặc dừng/rollback |
| Canary release | Phiên bản mới có ổn định dưới traffic thật không? | Một phần instance hoặc traffic | So sánh health giữa canary và baseline |
| Feature rollout | Có thể bật hành vi mới cho nhóm nhỏ không? | User, team, tenant hoặc allowlist | Mở rộng mức độ tiếp xúc tính năng |
| A/B experiment | Biến thể nào tạo kết quả tốt hơn? | Nhóm treatment/control được phân bổ có thiết kế | Ước lượng tác động theo metric và phương pháp thống kê |
| Ring deployment | Có thể triển khai qua các vòng có độ tin cậy tăng dần không? | Internal, pilot, early adopters, broad | Mỗi ring xác nhận trước khi sang ring kế tiếp |

Canary thường tập trung vào sức khỏe kỹ thuật của phiên bản mới. A/B experiment tập trung vào tác động nhân quả của biến thể lên hành vi hoặc kết quả nghiệp vụ. Một rollout có thể dùng canary mà không phải experiment; một experiment có thể chạy trên cùng binary với hai feature flag khác nhau.

Không nên kết luận một tính năng tốt hơn chỉ vì canary không làm tăng error rate. Error rate ổn định cho thấy chưa thấy dấu hiệu suy giảm kỹ thuật; nó không chứng minh tính năng cải thiện conversion hoặc trải nghiệm người dùng.

## Xác định mục tiêu và đơn vị rollout

Trước khi chọn cohort, cần xác định chính xác điều gì đang được mở rộng:

- Phiên bản ứng dụng hoặc image digest.
- Một feature flag hoặc nhóm flags.
- Một template hoặc phiên bản API.
- Một adapter hoặc provider integration.
- Một tenant, team, service hoặc environment.
- Một phần traffic, pod, node hoặc region.

Đơn vị rollout phải phù hợp với cách hệ thống cô lập rủi ro. Nếu một phiên bản thay đổi schema dùng chung, chia traffic theo pod có thể không đủ vì tất cả pod cùng truy cập database. Nếu thay đổi một capability IDP, chia theo tenant/team có thể tạo ranh giới tốt hơn. Nếu tính năng chỉ ảnh hưởng một route, routing theo request hoặc user có thể phù hợp.

Một kế hoạch rollout cần ghi:

| Thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| Release ID | Đang phát hành phiên bản hoặc thay đổi nào? |
| Artifact | Digest/build immutable nào sẽ chạy? |
| Target population | Ai hoặc tài nguyên nào được tiếp xúc? |
| Excluded population | Ai cần được loại trừ và vì sao? |
| Assignment key | Dựa trên user, tenant, service, instance hay request? |
| Exposure point | Ở bước nào người dùng thực sự nhận hành vi mới? |
| Guardrails | Chỉ số nào buộc rollout phải dừng? |
| Observation window | Cần quan sát bao lâu và bao nhiêu traffic? |
| Decision owner | Ai được quyền mở rộng, pause hoặc rollback? |
| Recovery | Tắt flag, chuyển traffic, rollback image hay roll-forward? |

Mỗi rollout cần một release identifier và correlation context để liên kết deployment, flag evaluation, telemetry và incident.

## Chọn cohort thử nghiệm

Cohort là nhóm user, tenant, team, service hoặc instance được chọn để nhận phiên bản mới. Chọn cohort tốt giúp giới hạn tác động mà vẫn tạo ra dữ liệu đủ đại diện.

### Các cách chọn cohort

**Nhóm nội bộ (internal ring):** nhân viên hoặc đội platform sử dụng trước. Nhóm này dễ liên hệ và có thể cung cấp phản hồi nhanh, nhưng không nhất thiết đại diện cho hành vi khách hàng hoặc developer trong các team khác.

**Allowlist:** chỉ định rõ một số user, team, tenant hoặc service. Phù hợp với pilot có owner, cần hỗ trợ sát và có thể rollback nhanh.

**Theo tỷ lệ:** chọn một tỷ lệ population, ví dụ 1%, 5% hoặc 10%. Phù hợp khi population lớn và có thể phân bổ ổn định. Tỷ lệ nhỏ không bảo đảm cohort có đủ số lượng hoặc đủ đa dạng.

**Theo ring:** mở rộng qua các vòng đã định nghĩa, chẳng hạn platform team, một vài team early adopter, một nhóm service đại diện rồi toàn bộ tenant đủ điều kiện.

**Theo region hoặc environment:** thử ở một region, cluster hoặc environment trước. Phù hợp với thay đổi phụ thuộc hạ tầng địa lý hoặc runtime.

**Theo thuộc tính nghiệp vụ:** chọn nhóm service có traffic, runtime, mức độ quan trọng hoặc dependency tương tự. Cách này giúp thử các trường hợp kỹ thuật quan trọng.

### Cohort cần có tính đại diện

Không nên chỉ chọn nhóm dễ hỗ trợ nhất nếu nhóm đó có kiến trúc khác hẳn phần còn lại. Một cohort pilot có thể bao gồm:

- Một service có traffic thấp và một service có traffic cao.
- Một service stateless và một workload stateful nếu thay đổi ảnh hưởng cả hai.
- Một vài runtime hoặc ngôn ngữ được hỗ trợ.
- Team đã quen với Golden Path và team mới onboard.
- Environment có cấu hình khác nhau nhưng vẫn nằm trong phạm vi release.
- Một tenant có dependency phổ biến và một tenant có tích hợp đặc thù.

Đối với thay đổi rủi ro cao, ưu tiên nhóm có owner sẵn sàng theo dõi và có phương án phục hồi. Mức đại diện phải cân bằng với blast radius; không cần đưa mọi biến thể vào giai đoạn đầu.

### Assignment ổn định

Nếu cohort được chọn ngẫu nhiên lại ở mỗi request, cùng một user có thể lúc thấy phiên bản mới, lúc thấy phiên bản cũ. Điều này gây lỗi trải nghiệm và làm dữ liệu khó phân tích.

Có thể dùng deterministic assignment:

\[
\text{bucket} = H(\text{stable key}, \text{flag key}, \text{salt}) \bmod 100
\]

Ví dụ, nếu bucket nằm trong khoảng 0 đến 4 thì user thuộc cohort 5%. Stable key có thể là tenant ID hoặc user ID tùy cách cô lập tính năng. Salt giúp tách assignment giữa các rollout hoặc flag.

Assignment cần:

- Ổn định trong thời gian rollout.
- Không dùng email hoặc dữ liệu cá nhân thô làm key nếu không cần.
- Có thể tái tạo để điều tra.
- Không làm cohort thay đổi bất ngờ khi tăng tỷ lệ.
- Giữ một user/tenant trong cùng nhánh khi tính năng cần consistency.
- Có cơ chế override cho allowlist và emergency exclusion.

Khi tăng từ 5% lên 10%, bucket 0-4 có thể tiếp tục ở treatment và bucket 5-9 được thêm vào. Cách này giữ nhóm cũ ổn định. Nếu thay đổi salt giữa chừng, người dùng có thể bị phân lại và kết quả đo bị nhiễu.

## Dùng feature flag để kiểm soát exposure

Feature flag là cấu hình quyết định một hành vi hoặc capability có được bật cho một context hay không. Flag cho phép tách thời điểm deploy code khỏi thời điểm bật tính năng.

Một số loại flag:

| Loại flag | Mục đích | Vòng đời |
| --- | --- | --- |
| Release flag | Bật/tắt tính năng mới theo cohort | Tạm thời, xóa sau khi rollout xong |
| Experiment flag | Chia treatment/control để đo tác động | Có thời gian chạy và phân tích |
| Operational flag | Tắt một hành vi khi hệ thống gặp sự cố | Có thể tồn tại lâu hơn nhưng cần owner |
| Permission flag | Kiểm soát entitlement hoặc quyền sử dụng | Phải gắn với authorization model |
| Migration flag | Chuyển dần traffic hoặc dữ liệu sang implementation mới | Tạm thời, cần kế hoạch kết thúc |

Không dùng feature flag thay thế authorization. Một flag bật cho user không chứng minh user có quyền truy cập resource. Backend vẫn phải xác minh quyền trên mỗi request.

### Đánh giá flag ở phía phù hợp

Flag có thể được đánh giá ở frontend hoặc backend. Nếu hành vi ảnh hưởng bảo mật, dữ liệu hoặc resource, quyết định cuối cùng phải được thực thi ở backend. Frontend flag chỉ điều khiển giao diện và không thể là security boundary.

Với multi-tenant IDP, cần xác định context gồm tenant, team, service, environment và user. Nếu flag được đánh giá theo user nhưng resource dùng chung theo tenant, có thể tạo trạng thái không nhất quán giữa các thành viên. Chọn assignment key theo đơn vị chịu tác động.

### Cấu hình flag minh họa

~~~yaml
apiVersion: platform.example/v1
kind: FeatureFlag
metadata:
  key: order-api.new-checkout-flow
  owner: team-commerce
  expiresAt: "2027-01-31"
spec:
  enabled: true
  targeting:
    allowTenants:
      - tenant-pilot-01
      - tenant-pilot-02
    percentage: 5
    assignmentKey: tenantId
  fallback: false
  prerequisites:
    minimumAppVersion: "4.8.0"
  rollout:
    releaseId: rel-2026-1201
    stage: pilot
~~~

Đây là cấu hình minh họa, không phải schema của một feature flag product cụ thể. Flag cần owner, mục đích, ngày hết hạn, fallback behavior, context và release reference. Không lưu secret hoặc dữ liệu cá nhân trong targeting rule.

### Fallback phải an toàn

Nếu flag service không truy cập được, ứng dụng cần có hành vi mặc định đã định nghĩa. Với tính năng mới chưa được rollout rộng, fallback thường là hành vi cũ hoặc disabled. Với operational kill switch, cache flag và TTL cần được thiết kế để khi có incident, trạng thái tắt có thể lan truyền đủ nhanh.

Không dùng cùng một fallback cho mọi flag. Một flag ảnh hưởng giao diện có thể fail closed về disabled; một flag điều khiển routing dữ liệu cần có quy tắc an toàn và nhất quán rõ ràng.

## Chiến lược triển khai theo traffic và instance

Feature flag điều khiển hành vi; deployment strategy điều khiển phiên bản code hoặc instance nhận traffic. Hai cơ chế có thể kết hợp.

### Rolling deployment

Thay instance cũ bằng instance mới theo từng batch. Ưu điểm là không cần nhân đôi toàn bộ capacity. Rủi ro là hai phiên bản cùng chạy trong một thời gian, nên API, schema, message và cache phải tương thích chéo phiên bản.

### Blue-green deployment

Chạy hai nhóm môi trường song song. Traffic được chuyển từ blue sang green sau khi kiểm tra. Rollback có thể chuyển traffic về blue nếu blue vẫn còn khả dụng và dữ liệu tương thích. Chi phí tài nguyên có thể cao hơn vì cần capacity song song.

### Canary deployment

Chạy phiên bản mới trên một phần instance hoặc traffic. So sánh chỉ số canary với baseline. Nếu đạt guardrail, tăng traffic; nếu không, dừng hoặc chuyển traffic về phiên bản cũ.

### Ring deployment

Triển khai theo nhóm môi trường hoặc tổ chức có mức độ tin cậy tăng dần. Ring đầu có phạm vi nhỏ và dễ hỗ trợ; ring sau lớn hơn. Mỗi ring chỉ bắt đầu khi gate trước đạt.

### Traffic split

Load balancer, service mesh hoặc ingress phân chia request giữa phiên bản cũ và mới. Cần cân nhắc sticky session, connection pooling, websocket, long-lived request và stateful workflow. Tỷ lệ traffic không nhất thiết bằng tỷ lệ instance.

~~~mermaid
flowchart LR
    U[Incoming traffic] --> G[Traffic router]
    G -->|95%| O[Stable version]
    G -->|5%| C[Canary version]
    O --> M[Metrics and traces]
    C --> M
    M --> D{Guardrails pass?}
    D -->|Yes| P[Increase canary share]
    D -->|No| R[Pause or route back]
    P --> G
~~~

Ví dụ 5% traffic đến canary không có nghĩa 5% pod là canary. Nếu pod canary nhận traffic không cân bằng, hoặc request có kích thước khác nhau, cần đo exposure thực tế và tải tài nguyên.

## Định nghĩa giai đoạn rollout và gate

Mỗi giai đoạn cần có điều kiện vào, thời gian quan sát, điều kiện thoát và người quyết định.

| Giai đoạn | Phạm vi ví dụ | Mục tiêu | Điều kiện mở rộng |
| --- | --- | --- | --- |
| Preflight | CI, staging, test environment | Kiểm tra artifact, migration, config và policy | Tất cả kiểm tra bắt buộc đạt |
| Internal | Platform team hoặc nhân viên | Phát hiện lỗi cơ bản và vấn đề tích hợp | Không có lỗi nghiêm trọng, feedback được xử lý |
| Pilot | 1-2 team hoặc tenant | Kiểm tra hành vi với người dùng thật có hỗ trợ | Guardrail kỹ thuật và nghiệp vụ đạt |
| Canary | 1-5% traffic hoặc instance | Đo health dưới tải thực tế | So sánh canary/baseline đạt qua observation window |
| Early expansion | 10-25% | Xác nhận không xuất hiện vấn đề khi tải tăng | Error, latency, saturation và support signal đạt |
| Broad rollout | 50-100% | Mở rộng population còn lại | Các gate trước đạt, capacity đủ |
| Post-rollout | Toàn population mục tiêu | Theo dõi regression và cleanup flag | Ổn định qua thời gian quy định |

Các tỷ lệ trên chỉ là ví dụ. Với một thay đổi rất nhỏ và rủi ro thấp, có thể dùng ít giai đoạn hơn. Với thay đổi ảnh hưởng identity, secret, database hoặc control plane, cần ring chặt hơn và approval bổ sung.

### Gate cần đo được

Một gate tốt có:

- Metric hoặc điều kiện kiểm tra cụ thể.
- Baseline hoặc ngưỡng chấp nhận.
- Cửa sổ thời gian.
- Mức sample tối thiểu.
- Phạm vi cohort và segmentation.
- Hành động khi vượt ngưỡng.
- Owner chịu trách nhiệm quyết định.

Không nên dùng tiêu chí mơ hồ như “không thấy vấn đề”. Hãy định nghĩa cụ thể error rate không tăng quá mức nào, p95 latency không vượt baseline bao nhiêu, tỷ lệ job thất bại tối đa là bao nhiêu và trong bao lâu.

## Chọn metric và guardrail

Đánh giá rollout cần kết hợp chỉ số kỹ thuật, trải nghiệm developer và kết quả nghiệp vụ. Chỉ số phù hợp phụ thuộc vào loại thay đổi.

### Chỉ số kỹ thuật

- Request success/error rate.
- Latency P50/P95/P99.
- CPU, memory, network và connection saturation.
- Pod restart, crash loop và startup duration.
- Queue depth, consumer lag và retry rate.
- Database connection, lock, query latency và replication lag.
- Dependency timeout và provider error.
- Deployment failure, rollback frequency và time to recover.

### Chỉ số trải nghiệm developer

- Tỷ lệ self-service operation hoàn tất.
- Thời gian từ request đến resource ready.
- Tỷ lệ template generation thành công.
- Tỷ lệ pipeline pass sau khi tạo service.
- Số lần developer cần nhờ platform team hỗ trợ.
- Tỷ lệ người dùng bỏ dở workflow.
- Support ticket và feedback liên quan đến release.

### Chỉ số nghiệp vụ

- Conversion hoặc completion rate.
- Tỷ lệ checkout/payment thành công.
- Tỷ lệ transaction bị duplicate hoặc abandoned.
- Tỷ lệ workflow hoàn tất.
- Doanh thu hoặc chi phí nếu đó là metric được phê duyệt.

Không phải thay đổi nào cũng cần tất cả metric. Chọn một số guardrail có khả năng phát hiện tác động chính và một số metric xác nhận giá trị mong đợi.

### So sánh với baseline

Baseline nên được tính trên cùng loại traffic, cùng khoảng thời gian và cùng cách đo. Nếu traffic thay đổi theo giờ, so sánh canary lúc cao điểm với baseline lúc thấp điểm có thể gây kết luận sai.

Có thể theo dõi chênh lệch:

\[
\Delta_{\text{error}} =
\text{ErrorRate}_{canary} - \text{ErrorRate}_{baseline}
\]

\[
\text{RelativeLatencyChange} =
\frac{P95_{canary} - P95_{baseline}}{P95_{baseline}}
\times 100\%
\]

Chênh lệch cần được diễn giải cùng volume và composition của traffic. Nếu canary chỉ có 10 request, không nên xem error rate 0% là bằng chứng mạnh. Nếu canary nhận loại request khó hơn baseline, cần phân đoạn theo route hoặc workload.

### Guardrail minh họa

| Chỉ số | Gate minh họa | Hành động |
| --- | --- | --- |
| HTTP 5xx | Tăng hơn 1 điểm phần trăm so với baseline trong 10 phút | Pause rollout |
| P95 latency | Tăng hơn 20% trong hai cửa sổ liên tiếp | Pause và điều tra |
| Pod restart | Vượt ngưỡng đã định nghĩa hoặc tăng đột biến | Dừng tăng traffic |
| Provision failure | Tỷ lệ lỗi vượt ngưỡng theo operation type | Pause adapter rollout |
| Database saturation | Vượt capacity guardrail | Không mở rộng thêm |
| Business completion | Giảm rõ rệt so với control trong sample đủ lớn | Dừng experiment/rollout và điều tra |
| Support signal | Xuất hiện incident severity cao liên quan release | Dừng rollout ngay |

Các con số chỉ là ví dụ để minh họa cách viết gate. Mỗi service cần chọn ngưỡng dựa trên SLO, baseline, volume và mức độ rủi ro. Không dùng một threshold chung cho mọi API và batch job.

## Tự động pause và quyết định mở rộng

Progressive delivery có thể tự động dừng rollout khi metric vượt ngưỡng. Tuy nhiên, automation cần hiểu chất lượng dữ liệu và tránh phản ứng với một mẫu nhỏ hoặc một outage không liên quan.

Một quyết định tự động nên kiểm tra:

- Canary có đủ request/sample trong cửa sổ không?
- Telemetry có fresh và đủ coverage không?
- Baseline có ổn định không?
- Metric có bị ảnh hưởng bởi deploy khác hoặc dependency chung không?
- Vượt ngưỡng trong một cửa sổ hay nhiều cửa sổ liên tiếp?
- Đây là lỗi kỹ thuật, lỗi dữ liệu hay thay đổi traffic?
- Có incident hoặc maintenance đang diễn ra không?

Nếu telemetry stale hoặc missing, không nên tự động kết luận canary khỏe. Trạng thái có thể là UNKNOWN và rollout phải pause cho đến khi có đủ bằng chứng. Nếu guardrail nghiêm trọng như crash loop hoặc authentication failure diện rộng, có thể dừng ngay mà không chờ đủ cửa sổ.

### Quyền quyết định

Có thể chia trách nhiệm:

- Pipeline tự động dừng khi guardrail kỹ thuật vượt ngưỡng.
- Service owner quyết định tiếp tục hoặc rollback trong phạm vi service.
- Platform owner phê duyệt mở rộng capability dùng chung.
- Security/operations phê duyệt thay đổi có ảnh hưởng identity, secret hoặc production boundary.

Không để một người có quyền tạo release cũng tự động bỏ qua mọi guardrail mà không có audit. Override cần lý do, thời hạn và người phê duyệt theo policy.

## Phân biệt rollout với A/B testing

Khi mục tiêu là đo tác động sản phẩm, cần thiết kế experiment riêng:

- Xác định giả thuyết và primary metric trước khi chạy.
- Chọn treatment và control.
- Phân bổ ngẫu nhiên hoặc theo quy tắc đã định.
- Giữ assignment ổn định trong suốt experiment.
- Tránh để cùng một user thuộc cả hai nhánh ở các bước liên quan.
- Định nghĩa guardrail như latency, error, refund hoặc complaint.
- Xác định sample size, duration và cách phân tích.
- Không dừng sớm chỉ vì một biến động ngẫu nhiên thuận lợi nếu chưa có sequential testing plan.
- Ghi rõ exposure thật, không chỉ flag evaluation.

Một canary kỹ thuật có thể chỉ so sánh lỗi và latency. A/B test cần kiểm soát confounder và phương pháp thống kê. Hai mục tiêu có thể chạy song song nhưng cần tách release safety decision khỏi product impact decision.

## Tương thích phiên bản trong thời gian rollout

Trong progressive rollout, phiên bản cũ và mới thường cùng tồn tại. Các thành phần có thể giao tiếp với nhau qua API, message, database, cache hoặc resource metadata. Vì vậy, thay đổi cần tương thích trong giai đoạn chuyển tiếp.

### API compatibility

- Thêm field optional thay vì đổi nghĩa field cũ.
- Consumer cũ bỏ qua field mới nếu contract cho phép.
- Producer mới tiếp tục cung cấp field cũ trong thời gian migration.
- Không đổi enum hoặc validation theo cách khiến client cũ lỗi.
- Dùng API versioning khi thay đổi breaking.
- Theo dõi client version và deprecation window.

### Database expand-contract

Khi đổi schema:

1. Expand: thêm column/table/index mới mà code cũ vẫn chạy được.
2. Deploy code đọc/ghi tương thích cả schema cũ và mới.
3. Backfill dữ liệu theo batch, có checkpoint.
4. Chuyển read path sang schema mới.
5. Xác minh không còn consumer cũ.
6. Contract: xóa field cũ ở một release sau khi an toàn.

Không xóa hoặc đổi kiểu column trong cùng một bước deploy khi phiên bản cũ còn chạy. Rollback binary có thể không cứu được database schema đã bị thay đổi theo hướng không tương thích.

### Event và message compatibility

- Giữ event type và semantics ổn định.
- Thêm field optional có default hợp lý.
- Consumer chịu được field không biết.
- Duy trì schema version và contract test.
- Không publish event mới trước khi consumer cần thiết đã sẵn sàng.
- Dùng event version hoặc upcaster khi cần hỗ trợ payload cũ.

### Template và adapter compatibility

IDP cần quan tâm cả phiên bản template, adapter và API control plane. Một template mới có thể tạo cấu hình mà adapter cũ không hiểu. Nên có compatibility matrix:

| Thành phần | Ví dụ version | Tương thích với |
| --- | --- | --- |
| IDP API | v2 | Portal v2, adapter hỗ trợ contract v2 |
| Service template | 3.4 | Runtime baseline và CI template đã kiểm thử |
| Kubernetes adapter | 1.8 | Cluster API versions được hỗ trợ |
| CI adapter | 2.1 | Provider API và workflow contract |
| Resource schema | 5 | Reconciler và catalog projection tương thích |

Không giả định mọi adapter được nâng cấp đồng thời. Release plan phải xác định thứ tự nâng cấp, compatibility window và cách xử lý consumer chưa sẵn sàng.

## Rollback, roll-forward và kill switch

Rollback là quay lại phiên bản hoặc cấu hình trước. Roll-forward là phát hành một thay đổi mới để sửa lỗi. Kill switch là cơ chế tắt nhanh một hành vi hoặc capability.

| Cơ chế | Dùng khi | Điều kiện |
| --- | --- | --- |
| Disable feature flag | Hành vi mới gây lỗi nhưng code cũ vẫn còn | Flag có thể đổi nhanh, fallback an toàn |
| Route traffic back | Canary version lỗi | Phiên bản cũ còn chạy và dữ liệu tương thích |
| Rollback artifact | Binary/image mới lỗi | Schema/config không làm phiên bản cũ mất khả năng chạy |
| Roll-forward fix | Migration hoặc state đã tiến đến mức không thể rollback an toàn | Có fix đã kiểm thử và kế hoạch triển khai nhanh |
| Disable integration | Adapter/provider gây sự cố | Có quy trình vận hành thay thế và không làm mất dữ liệu |
| Pause rollout | Bằng chứng chưa đủ hoặc telemetry không đáng tin | Giữ trạng thái hiện tại và điều tra |

### Rollback phải được chuẩn bị trước

Trước khi rollout, cần biết:

- Artifact cũ nào còn khả dụng?
- Có thể chạy song song hai phiên bản không?
- Traffic router chuyển ngược trong bao lâu?
- Feature flag có cache và propagation delay bao lâu?
- Database migration có tương thích ngược không?
- Message đã phát theo schema mới có consumer cũ đọc được không?
- Resource đã tạo có thể giữ nguyên hay cần cleanup?
- Ai có quyền rollback và ai nhận thông báo?

Không nên giả định rollback luôn là lựa chọn an toàn. Với migration destructive, dữ liệu mới hoặc side effect bên ngoài, roll-forward có thể phù hợp hơn. Cần thử rollback trong staging hoặc rehearsal trước khi release rủi ro cao.

## Rollout cho các thành phần IDP

Progressive rollout không chỉ dành cho ứng dụng cuối.

### Portal và control plane

Mở UI capability cho nhóm pilot, nhưng backend vẫn cần kiểm tra authorization. Khi API contract thay đổi, giữ compatibility với portal cũ trong thời gian rollout.

### Golden Path và template

Tạo template version mới, cho một vài team opt-in trước. Theo dõi generation success, build pass, deployment success và số lần cần hỗ trợ. Không thay default template cho tất cả service khi chưa xác minh migration và upgrade path.

### Adapter và integration

Bật adapter mới cho một số provider project hoặc service. Theo dõi API error, rate limit, timeout, duplicate operation và reconciliation drift. Giữ adapter cũ hoạt động trong thời gian chuyển đổi nếu có thể.

### Policy và identity

Policy thay đổi có thể ảnh hưởng nhiều workflow. Thử ở audit/shadow mode hoặc một nhóm tenant trước; so sánh quyết định allow/deny với policy cũ. Với policy security-critical, cần kiểm thử deny behavior và rollback rõ ràng.

### Runtime platform

Canary node pool hoặc cluster trước khi mở rộng. Kiểm tra scheduling, networking, storage, autoscaling và workload disruption. Không chỉ theo dõi node health; phải quan sát service-level SLI.

## Rủi ro khi rollout theo phần trăm

Phần trăm không tự động tạo ra cohort an toàn:

- 1% của một tenant lớn có thể là nhiều người dùng và nhiều traffic.
- 5% traffic có thể chứa phần lớn request nặng hoặc một route quan trọng.
- User assignment có thể không phản ánh tenant-level shared state.
- Một dependency dùng chung có thể bị ảnh hưởng bởi canary dù chỉ một pod nhận traffic.
- Sticky session có thể làm tỷ lệ thực tế lệch khỏi tỷ lệ cấu hình.
- Một cohort nhỏ có thể không đủ sample để phát hiện lỗi hiếm.
- Một số user có quyền cao hoặc workflow đặc biệt có thể không xuất hiện trong random sample.

Với hệ thống đa tenant, cân nhắc giới hạn theo tenant và theo traffic đồng thời. Ví dụ chỉ cho tối đa hai tenant pilot và không vượt quá 5% request trong giai đoạn đầu. Giới hạn kép giảm rủi ro khi một tenant có traffic vượt dự kiến.

## Quy trình vận hành một rollout

Một quy trình thực tế có thể gồm:

1. **Đề xuất release:** ghi mục tiêu, phạm vi, owner, artifact digest và thay đổi chính.
2. **Đánh giá rủi ro:** xác định blast radius, dependency, data migration, security và rollback.
3. **Kiểm tra preflight:** test, scan, policy, compatibility và capacity.
4. **Chọn cohort:** xác định allowlist/ring/percentage, stable assignment và excluded group.
5. **Ghi baseline:** lưu metric trước release theo đúng cửa sổ so sánh.
6. **Triển khai bước đầu:** deploy artifact hoặc bật flag cho cohort pilot.
7. **Quan sát:** kiểm tra health, telemetry freshness, volume và feedback.
8. **Đánh giá gate:** tiếp tục, pause, rollback hoặc roll-forward.
9. **Mở rộng:** tăng phạm vi theo từng bước và giữ lại cohort cũ.
10. **Hoàn tất:** đánh dấu release stable, cập nhật default và thông báo owner.
11. **Dọn dẹp:** xóa release flag tạm thời, code path cũ và rollout override sau khi hết thời hạn.
12. **Review:** ghi kết quả, incident, thời gian phục hồi và bài học.

### Trạng thái rollout

Một mô hình trạng thái đơn giản:

| Trạng thái | Ý nghĩa |
| --- | --- |
| DRAFT | Đang chuẩn bị release plan |
| PRECHECK | Đang chạy kiểm tra trước phát hành |
| INTERNAL | Đã mở cho nhóm nội bộ |
| PILOT | Đang thử với cohort giới hạn |
| CANARY | Đang so sánh phiên bản mới với baseline |
| EXPANDING | Đang tăng tỷ lệ hoặc ring |
| PAUSED | Tạm dừng để điều tra hoặc chờ quyết định |
| ROLLED_BACK | Đã quay về phiên bản/cấu hình trước |
| ROLL_FORWARD | Đang triển khai bản sửa tiếp theo |
| STABLE | Đã mở rộng xong và đạt tiêu chí |
| ABORTED | Release bị hủy |

Mọi chuyển trạng thái nên ghi actor, timestamp, lý do, metric snapshot và release reference. Không cho phép chuyển từ PAUSED sang EXPANDING nếu guardrail chưa được đánh giá lại.

## Ví dụ cấu hình rollout

~~~yaml
apiVersion: platform.example/v1
kind: ProgressiveRelease
metadata:
  releaseId: rel-2026-1201
  serviceId: svc-7f31
  owner: team-commerce
spec:
  artifact:
    image: registry.example/order-api
    digest: sha256:8f1c-example
  strategy: canary
  target:
    environment: production
    assignmentKey: tenantId
    allowTenants:
      - tenant-pilot-01
  stages:
    - name: pilot
      trafficPercent: 1
      minObservation: 15m
    - name: canary
      trafficPercent: 5
      minObservation: 30m
    - name: expand
      trafficPercent: 25
      minObservation: 30m
    - name: broad
      trafficPercent: 100
      minObservation: 60m
  guardrails:
    max5xxIncreasePercentagePoints: 1
    maxP95LatencyIncreasePercent: 20
    requireFreshTelemetry: true
    minRequestsPerStage: 1000
  actions:
    onGuardrailBreach: pause
    onCriticalIncident: route-to-stable
~~~

Đây là cấu hình minh họa. Digest phải trỏ đến artifact bất biến thực tế; tỷ lệ, thời gian và ngưỡng phải được chọn theo SLO và traffic của service. Với pilot allowlist, trafficPercent có thể chỉ là một giới hạn bổ sung; cần định nghĩa chính xác cách kết hợp allowlist và percentage.

## Ví dụ end-to-end: thử phiên bản mới của order-api

Team-commerce phát hành order-api phiên bản 4.8 với thay đổi trong luồng checkout. Họ muốn kiểm tra lỗi và latency trước khi mở rộng.

1. Pipeline build image và gắn digest bất biến.
2. Preflight kiểm tra unit/integration test, vulnerability scan, schema compatibility và deployment policy.
3. IDP tạo release record với owner, artifact, target environment và rollback reference.
4. Feature flag bật cho hai tenant pilot; assignment theo tenant ID để các user trong cùng tenant có trải nghiệm nhất quán.
5. Deployment controller chạy một canary instance và router gửi tối đa 1% traffic đến phiên bản mới.
6. Dashboard hiển thị canary và stable metrics riêng, đồng thời kiểm tra telemetry freshness.
7. Sau 15 phút và đủ sample, error rate và p95 latency vẫn trong guardrail; owner cho phép tăng lên 5%.
8. Khi traffic đạt 5%, database connection saturation tăng. Automation pause rollout và thông báo owner.
9. Team kiểm tra connection pool, áp dụng cấu hình đã kiểm thử rồi triển khai lại canary.
10. Nếu guardrail đạt trong các cửa sổ tiếp theo, rollout tăng lên 25% rồi 100%.
11. Sau thời gian ổn định, release được đánh dấu STABLE và flag tạm thời được lên lịch xóa.

~~~mermaid
sequenceDiagram
    participant T as Team
    participant I as IDP Release Control
    participant P as CI/CD Pipeline
    participant R as Traffic Router
    participant C as Canary
    participant S as Stable
    participant M as Metrics Evaluator
    T->>I: Create release plan
    I->>P: Build and verify artifact
    P-->>I: Immutable image digest
    I->>R: Route 1% to canary
    R->>C: Pilot traffic
    R->>S: Remaining traffic
    C-->>M: Canary metrics
    S-->>M: Baseline metrics
    M-->>I: Guardrails pass
    I->>R: Increase to 5%
    M-->>I: Connection saturation breach
    I->>R: Pause rollout
    I-->>T: Notify owner with evidence
    T->>I: Approve resumed rollout after fix
~~~

Ví dụ cho thấy rollout có thể dừng dù error rate chưa tăng nếu một guardrail khác như database saturation đã xấu đi. Đội phát hành cần xem toàn bộ dependency và capacity, không chỉ một metric.

## Đo hiệu quả của progressive delivery

Các chỉ số giúp đánh giá cả an toàn release và tốc độ phát hành:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Rollout success rate | Tỷ lệ release đạt STABLE mà không rollback |
| Change failure rate | Tỷ lệ release gây incident hoặc cần remediation |
| Time to detect regression | Thời gian từ lúc lỗi xuất hiện đến khi rollout bị pause/alert |
| Time to rollback/mitigate | Thời gian từ quyết định đến khi tác động được giảm |
| Rollout duration | Thời gian từ giai đoạn đầu đến stable |
| Canary-to-baseline delta | Chênh lệch SLI giữa phiên bản mới và stable |
| Guardrail breach count | Số lần vượt ngưỡng theo release/stage |
| Pause frequency | Tần suất rollout bị pause và nguyên nhân |
| Cohort coverage | Tỷ lệ population mục tiêu thực sự được exposure |
| Assignment stability | Tỷ lệ user/tenant giữ nguyên cohort trong rollout |
| Feature flag age | Tuổi của flag chưa được cleanup |
| Rollback rehearsal success | Tỷ lệ diễn tập rollback đạt |
| Developer adoption | Tỷ lệ team sử dụng capability/template mới |
| Support burden | Ticket hoặc can thiệp thủ công phát sinh do release |

Không tối ưu chỉ theo rollout duration. Mở rộng nhanh nhưng tăng change failure rate có thể làm giảm độ tin cậy. Cần theo dõi đồng thời tốc độ, chất lượng, thời gian phát hiện và khả năng phục hồi.

## Các lỗi thiết kế thường gặp

- **Mở rộng theo phần trăm mà không xác định cohort:** không biết ai đang chịu tác động.
- **Chỉ thử với nhóm nội bộ:** cohort không đại diện cho runtime hoặc workload bên ngoài.
- **Assignment không ổn định:** user đổi treatment giữa các request.
- **Dùng feature flag làm authorization:** người được bật flag có thể truy cập resource không được phép.
- **Không đo exposure thực tế:** flag evaluation được tính như người dùng đã sử dụng tính năng.
- **Chỉ theo dõi error rate:** bỏ qua latency, saturation, queue, dependency và business guardrail.
- **Không có baseline:** không thể phân biệt regression với biến động tự nhiên.
- **Sample quá nhỏ:** coi không có lỗi trong vài request là bằng chứng an toàn.
- **Telemetry stale nhưng vẫn mở rộng:** thiếu dữ liệu bị diễn giải thành health tốt.
- **Phiên bản cũ và mới không tương thích:** rollout dừng giữa chừng gây lỗi giao tiếp.
- **Migration destructive:** rollback binary không thể phục hồi schema hoặc dữ liệu.
- **Không kiểm thử kill switch:** flag tắt nhưng cache hoặc propagation delay giữ hành vi mới.
- **Giữ feature flag vô thời hạn:** logic cũ/mới tăng độ phức tạp và khó kiểm thử.
- **Tự động rollback mọi lỗi:** có thể làm gián đoạn hệ thống khi lỗi đến từ dependency chung hoặc metric sai.
- **Không ghi quyết định rollout:** khó giải thích ai đã mở rộng hoặc bỏ qua guardrail.

## Lộ trình triển khai

1. **Chuẩn hóa release metadata:** release ID, artifact digest, owner, target, dependency và rollback reference.
2. **Xác định đơn vị rollout:** service, tenant, user, traffic, pod, region hoặc capability.
3. **Xây cohort assignment:** allowlist, ring và deterministic percentage assignment.
4. **Triển khai feature flag service:** owner, expiry, fallback, audit và targeting context.
5. **Bổ sung traffic strategy:** rolling, blue-green, canary hoặc ring theo runtime.
6. **Định nghĩa guardrail:** SLI, baseline, sample size, observation window và action.
7. **Tích hợp progressive delivery vào CI/CD:** preflight, approval, pause/resume và rollback.
8. **Kiểm tra compatibility:** API, database, event, template, adapter và config.
9. **Diễn tập recovery:** disable flag, route back, rollback artifact và roll-forward.
10. **Pilot một vài service:** theo dõi cohort, telemetry và feedback.
11. **Mở rộng qua Golden Path:** template mặc định có rollout policy phù hợp.
12. **Cleanup và review:** xóa flag tạm, đóng release record và cập nhật bài học.

Nên bắt đầu với một service có owner chủ động, telemetry đầy đủ và đường rollback rõ. Sau khi quy trình hoạt động ổn định, mở rộng sang adapter, template và capability dùng chung của IDP.

## Checklist trước khi mở rộng phiên bản mới

1. Release ID và artifact digest đã được xác định chưa?
2. Đơn vị rollout và population mục tiêu có rõ không?
3. Cohort có owner, đại diện cho workload cần thử và giới hạn blast radius không?
4. Assignment có ổn định theo user, tenant hoặc service không?
5. Có allowlist, excluded group và emergency override không?
6. Feature flag có owner, expiry, fallback và audit không?
7. Feature flag có bị dùng nhầm như cơ chế authorization không?
8. Phiên bản cũ và mới có tương thích API, database, event và config không?
9. Có baseline và metric guardrail phù hợp không?
10. Sample size và observation window có đủ không?
11. Telemetry có fresh, đủ coverage và được phân đoạn theo cohort không?
12. Có tự động pause khi guardrail breach hoặc dữ liệu quan sát không đủ không?
13. Ai có quyền tiếp tục, pause, rollback hoặc roll-forward?
14. Kill switch và rollback đã được kiểm thử chưa?
15. Migration có hỗ trợ rollback hoặc có kế hoạch roll-forward rõ không?
16. Có theo dõi business metric riêng nếu đây là experiment không?
17. Có audit release decision, override và metric snapshot không?
18. Có kế hoạch cleanup feature flag và code path cũ sau rollout không?

## Kết luận

Thử phiên bản mới với một nhóm người dùng trước khi mở rộng là cách giảm blast radius và thu thập bằng chứng trong điều kiện thực tế. IDP cần xác định đơn vị rollout, chọn cohort có owner và đủ đại diện, dùng assignment ổn định, tách feature exposure khỏi authorization, đồng thời định nghĩa gate dựa trên baseline, metric, sample size và observation window.

Progressive rollout chỉ an toàn khi phiên bản cũ và mới tương thích trong thời gian chuyển tiếp, telemetry đủ mới để đánh giá, automation có thể pause khi guardrail vượt ngưỡng và đội vận hành đã chuẩn bị rollback hoặc roll-forward. Khi quy trình được tích hợp vào CI/CD, feature flag, service catalog và Golden Path, các team có thể phát hành thường xuyên hơn trong khi kiểm soát được tác động và phục hồi có chủ đích.
