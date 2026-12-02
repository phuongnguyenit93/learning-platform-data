# Tích hợp CI/CD

## Điểm phê duyệt và điều kiện tự động chuyển giai đoạn

Một pipeline CI/CD có thể build artifact, chạy kiểm thử và triển khai lên nhiều môi trường. Tuy nhiên, việc một bước chạy thành công không có nghĩa hệ thống đã đủ điều kiện chuyển sang bước tiếp theo. Artifact có thể build được nhưng chưa qua kiểm tra bảo mật; staging có thể hoạt động nhưng chưa xác minh tương thích dữ liệu; canary có thể sẵn sàng nhưng chưa có đủ traffic để đánh giá; production có thể đã nhận phiên bản mới nhưng các chỉ số nghiệp vụ vẫn suy giảm.

**Approval gate** (điểm phê duyệt) và **promotion gate** (điều kiện chuyển giai đoạn) là cơ chế quyết định pipeline có được tiếp tục hay không. Một gate có thể tự động đánh giá bằng chứng kỹ thuật, yêu cầu người có thẩm quyền phê duyệt hoặc kết hợp cả hai. Mục tiêu là chỉ chuyển artifact và release sang giai đoạn tiếp theo khi các điều kiện đã định được đáp ứng.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, các gate kết nối quy trình CI/CD với kiểm soát phát hành. Chúng giúp pipeline tự động hóa các quyết định có thể đo lường, giữ lại phê duyệt của con người cho những tình huống cần đánh giá rủi ro và lưu bằng chứng giải thích vì sao một release được tiếp tục, tạm dừng hoặc từ chối.

### 1. Gate nằm ở đâu trong vòng đời CI/CD?

CI (Continuous Integration) tập trung tích hợp thay đổi mã thường xuyên, build artifact và xác minh chất lượng. CD (Continuous Delivery/Deployment) đưa artifact đã được xác minh qua các môi trường và quy trình phát hành. Gate có thể xuất hiện ở cả hai phần:

- Sau khi build: kiểm tra artifact, test, scan, provenance và chữ ký.
- Trước khi deploy vào môi trường: kiểm tra quyền, cấu hình, dependency và điều kiện môi trường.
- Sau khi deploy: chờ startup/readiness, chạy smoke test và đánh giá health.
- Trước khi promote: so sánh metric với guardrail và xác minh đủ mẫu quan sát.
- Trước production hoặc thao tác rủi ro cao: yêu cầu phê duyệt theo chính sách.
- Sau release: xác minh kết quả, lưu bằng chứng và đóng trạng thái phát hành.

Một gate không nhất thiết là một màn hình bấm Approve. Nó là một điều kiện có đầu vào, quy tắc đánh giá và kết quả rõ ràng. Ví dụ, gate kiểm tra chữ ký artifact có thể tự động trả PASS/FAIL; gate production có thể yêu cầu cả các kiểm tra tự động đạt và một người có vai trò phù hợp xác nhận cửa sổ phát hành.

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Build artifact"]
    B --> C["Tests, scans, provenance"]
    C --> D{"Quality gate"}
    D -->|Fail| X["Reject / fix"]
    D -->|Pass| E["Deploy to test environment"]
    E --> F["Integration and environment checks"]
    F --> G{"Test gate"}
    G -->|Fail| X
    G -->|Pass| H["Deploy canary / staging"]
    H --> I["Observe health and business metrics"]
    I --> J{"Promotion gate"}
    J -->|Hold / abort| K["Pause, investigate or rollback"]
    J -->|Pass| L{"Manual approval required?"}
    L -->|Yes| M["Authorized approval"]
    L -->|No| N["Promote automatically"]
    M --> O["Revalidate evidence"]
    O --> P["Deploy / promote production"]
    N --> P
    P --> Q["Post-release verification"]
    Q --> R["Record release evidence"]
~~~

### 2. Phân biệt quality gate, approval gate và promotion gate

Các loại gate thường được kết hợp nhưng có mục đích khác nhau:

| Loại gate | Câu hỏi | Ví dụ |
|---|---|---|
| Quality gate | Artifact hoặc thay đổi có đạt tiêu chuẩn chất lượng không? | Unit test, coverage, static analysis, vulnerability scan |
| Environment gate | Môi trường đích đã sẵn sàng nhận thay đổi chưa? | Capacity, dependency, secret reference, schema compatibility |
| Deployment gate | Có thể triển khai workload vào môi trường này không? | Quyền deploy, maintenance window, health policy |
| Promotion gate | Có đủ bằng chứng để tăng phạm vi hoặc chuyển sang môi trường tiếp theo không? | Canary error rate, latency, business success và sample size |
| Approval gate | Người có thẩm quyền đã chấp nhận rủi ro và phạm vi thay đổi chưa? | Release manager phê duyệt production theo change policy |
| Post-release gate | Release có hoạt động đúng sau khi chuyển traffic không? | Smoke test, SLO, error budget và nghiệp vụ |

Một approval gate không thay thế quality gate. Người phê duyệt không nên phải tự xác minh thủ công hàng trăm test result hoặc scan report mà pipeline có thể kiểm tra tự động. Ngược lại, một pipeline pass hết các phép thử cũng không tự quyết định được mọi yếu tố như xung đột lịch phát hành, thay đổi nghiệp vụ nhạy cảm hoặc rủi ro vận hành đặc biệt.

### 3. Điều kiện của một gate tốt

Mỗi gate cần được mô tả sao cho người vận hành và automation đều hiểu được:

- **Mục tiêu:** gate bảo vệ điều gì và quyết định nào sẽ dựa vào kết quả.
- **Phạm vi:** service, artifact, môi trường, region, tenant hoặc nhóm traffic nào được kiểm tra.
- **Đầu vào:** artifact digest, source revision, test report, scan result, metric window, change record hoặc approval.
- **Quy tắc:** ngưỡng, policy, vai trò phê duyệt và điều kiện ngoại lệ.
- **Kết quả:** PASS, FAIL, HOLD/UNKNOWN hoặc WAIVED theo chính sách.
- **Hành động:** tiếp tục, dừng, chờ, yêu cầu bổ sung bằng chứng, rollback hoặc chuyển sang xử lý thủ công.
- **Thời hạn:** timeout của gate, thời hạn hiệu lực của phê duyệt và cửa sổ quan sát.
- **Bằng chứng:** dữ liệu và danh tính đủ để truy vết quyết định.

Gate càng mơ hồ thì càng dễ bị biến thành thủ tục hình thức. Ví dụ, điều kiện “test ổn” không thể tự động đánh giá. Điều kiện “tất cả test bắt buộc trong bộ integration suite phải pass trên artifact digest X trong môi trường Y” có thể kiểm tra và truy vết.

### 4. Điều kiện tự động chuyển giai đoạn

Tự động promotion phù hợp khi điều kiện có thể đo lường, dữ liệu đáng tin và rủi ro đã được kiểm soát. Một bộ điều kiện có thể gồm:

**Artifact identity và integrity**

- Artifact digest trùng với bản đã build và kiểm thử.
- Nguồn build, source revision và provenance đáp ứng policy.
- Chữ ký hoặc attestations hợp lệ nếu tổ chức yêu cầu.
- Artifact đến từ registry và pipeline được tin cậy.

**Kiểm thử và chất lượng**

- Các test bắt buộc đã pass.
- Không có lỗi kiểm thử nghiêm trọng chưa được xử lý.
- Static analysis và policy checks đạt ngưỡng.
- Vulnerability scan không phát hiện vấn đề vượt policy.
- Contract test xác nhận tương thích với API và consumer liên quan.

**Môi trường và dữ liệu**

- Cấu hình và secret reference đúng môi trường.
- Workload identity có quyền cần thiết.
- Dependency bắt buộc truy cập được.
- Schema tương thích với phiên bản đang chạy và kế hoạch rollback.
- Capacity và quota đủ cho giai đoạn tiếp theo.

**Sức khỏe sau triển khai**

- Startup và readiness đạt.
- Replica/instance tối thiểu đã sẵn sàng.
- Smoke test và synthetic check thành công.
- Không có restart loop hoặc lỗi khởi tạo bất thường.

**Quan sát canary và nghiệp vụ**

- Error rate và latency nằm trong guardrail.
- Saturation và dependency health không vượt ngưỡng.
- Các chỉ số nghiệp vụ cốt lõi không suy giảm.
- Đã đủ số mẫu và thời gian quan sát.
- Telemetry có nhãn release chính xác và không thiếu dữ liệu trọng yếu.

Chỉ nên tự động promote khi tất cả điều kiện bắt buộc đạt. Một điều kiện không có dữ liệu không được diễn giải thành đạt. Ví dụ, dashboard không có metric do collector bị lỗi phải dẫn đến HOLD/UNKNOWN, không phải PASS vì không nhìn thấy lỗi.

### 5. Chọn điều kiện theo giai đoạn

Không phải mọi giai đoạn đều cần cùng một bộ kiểm tra. Gate nên tăng mức độ nghiêm ngặt theo phạm vi ảnh hưởng.

| Giai đoạn | Điều kiện thường dùng | Quyết định |
|---|---|---|
| Build | Compile, unit test, lint, artifact creation | Chỉ tạo artifact khi các bước bắt buộc đạt |
| Artifact validation | Digest, signature, provenance, dependency/security scan | Cho phép artifact đi vào release pipeline |
| Test environment | Integration/contract test, migration compatibility, config validation | Cho phép thử trên môi trường tiếp theo |
| Staging | End-to-end test, smoke test, readiness, capacity và policy | Xác nhận release candidate |
| Canary nhỏ | Health, error rate, latency, correctness và dependency | Giữ, tăng traffic hoặc abort |
| Canary mở rộng | Guardrail trên nhiều cohort/route/region và đủ sample | Cho phép promote thêm |
| Production | Approval theo rủi ro, maintenance window, capacity và change policy | Cho phép thực hiện production release |
| Sau production | SLO, business metric, incident signal và release verification | Đóng release hoặc kích hoạt xử lý |

Ví dụ, một thay đổi tài liệu hoặc một service nội bộ có thể đi qua auto-promotion khi test và policy đạt. Một thay đổi IAM, database contract, payment flow hoặc network boundary có thể yêu cầu người có thẩm quyền xem xét trước khi thực hiện ở production.

### 6. Phê duyệt thủ công: khi nào cần?

Phê duyệt thủ công có giá trị khi quyết định cần bối cảnh mà pipeline khó đánh giá hoàn toàn:

- Thay đổi có phạm vi ảnh hưởng lớn hoặc tác động đến dữ liệu quan trọng.
- Thay đổi quyền IAM, network exposure, secret handling hoặc security boundary.
- Migration phá vỡ tương thích hoặc có khả năng downtime.
- Release trong maintenance window hoặc giai đoạn tải cao.
- Có incident đang mở hoặc hệ thống chưa ổn định.
- Thay đổi liên quan yêu cầu pháp lý, kiểm toán hoặc chính sách tổ chức.
- Kết quả tự động có ngoại lệ cần người chịu trách nhiệm chấp nhận.

Không nên yêu cầu phê duyệt thủ công cho mọi thao tác nhỏ nếu các điều kiện có thể kiểm tra tự động và rủi ro thấp. Quá nhiều approval làm chậm feedback, tạo mệt mỏi và khiến người phê duyệt bấm đồng ý mà không xem xét bằng chứng.

Một cách tiếp cận thực tế là phân loại rủi ro:

| Mức rủi ro | Ví dụ | Cơ chế gate gợi ý |
|---|---|---|
| Thấp | Thay đổi nội bộ, không đổi dữ liệu/API, blast radius nhỏ | Auto-promotion sau quality và health checks |
| Trung bình | Thay đổi hành vi API, rollout nhiều replica, dependency có thay đổi | Auto checks cộng review của owner hoặc approver theo policy |
| Cao | Database contract, quyền production, payment, dữ liệu nhạy cảm hoặc network boundary | Bằng chứng tự động đầy đủ và phê duyệt độc lập trước thao tác |
| Khẩn cấp | Hotfix để xử lý incident đang ảnh hưởng người dùng | Quy trình emergency/break-glass có giới hạn, audit và review sau sự kiện |

Mức rủi ro cần được xác định theo policy của tổ chức và đặc điểm service. Bảng chỉ là khung tham khảo, không phải phân loại bắt buộc.

### 7. Thiết kế approval request có đủ thông tin

Một yêu cầu phê duyệt cần cho người duyệt biết chính xác họ đang cho phép điều gì. Nội dung tối thiểu nên có:

- Service, môi trường và phạm vi rollout.
- Release ID, artifact digest và source revision.
- Phiên bản hiện tại và phiên bản đích.
- Tóm tắt thay đổi và các hệ thống phụ thuộc bị ảnh hưởng.
- Kết quả test, scan, provenance và policy checks.
- Trạng thái migration/schema và khả năng tương thích rollback.
- Kế hoạch rollout, traffic steps và thời gian dự kiến.
- Guardrail, điều kiện abort và phương án phục hồi.
- Incident/change record liên quan nếu có.
- Danh tính người yêu cầu và vai trò của người có quyền duyệt.
- Thời điểm hết hạn của approval.

Approval phải gắn với đúng artifact và đúng môi trường. Nếu digest, config version, migration bundle hoặc phạm vi traffic thay đổi sau khi được duyệt, phê duyệt cũ có thể không còn hợp lệ. Pipeline cần tạo request mới hoặc đánh giá lại theo policy.

Không nên chỉ hiển thị một nút Approve mà không có release identity, diff và bằng chứng. Người duyệt phải có thể hiểu tác động và biết họ đang xác nhận điều kiện nào.

### 8. Tách người yêu cầu và người phê duyệt

Với môi trường production hoặc thay đổi rủi ro cao, có thể áp dụng nguyên tắc separation of duties (phân tách nhiệm vụ):

- Người tạo thay đổi hoặc khởi chạy release không tự phê duyệt chính thay đổi đó khi policy yêu cầu kiểm soát độc lập.
- Approver phải có vai trò phù hợp với service, môi trường và loại thay đổi.
- Thay đổi bảo mật hoặc dữ liệu có thể cần review từ owner chuyên trách.
- Một approval không tự cấp thêm quyền triển khai; pipeline vẫn dùng service identity đã được phân quyền.
- Quyết định phê duyệt và hành động deploy được ghi nhận riêng.

Không phải mọi nhóm đều cần mô hình hai người cho mọi release. Quy tắc cần tương xứng với rủi ro, quy mô tổ chức và yêu cầu kiểm soát. Với nhóm nhỏ, có thể dùng review trước merge, protected environment hoặc approval của người trực có trách nhiệm thay cho nhiều tầng ký duyệt.

### 9. Approval có thời hạn và gắn với bằng chứng bất biến

Một approval không nên tồn tại vô thời hạn. Môi trường, trạng thái incident, artifact hoặc lịch phát hành có thể thay đổi sau khi được duyệt.

Nên xác định:

- Thời gian hiệu lực của approval.
- Artifact digest và config version được duyệt.
- Environment, region và rollout scope.
- Các gate tự động đã đạt tại thời điểm duyệt.
- Các thay đổi nào làm approval mất hiệu lực.
- Cách yêu cầu duyệt lại khi release bị trì hoãn hoặc đầu vào thay đổi.

Ví dụ, một release được duyệt cho staging-to-production trong một cửa sổ cụ thể. Nếu release bị hoãn sang ngày khác và trong thời gian đó có incident hoặc migration mới, pipeline cần chạy lại preflight và policy checks. Approval cũ không thay thế việc xác minh trạng thái mới.

Bằng chứng cần được lưu theo run ID và release ID. Nếu người duyệt chỉ phê duyệt một bản tóm tắt, pipeline vẫn cần lưu chính xác digest, diff và report mà bản tóm tắt đó tham chiếu.

### 10. Policy-as-code cho gate tự động

Policy-as-code là cách biểu diễn điều kiện kiểm soát dưới dạng quy tắc có thể version hóa, review và thực thi tự động. Thay vì để từng pipeline tự định nghĩa khác nhau về điều kiện production, nhóm có thể dùng policy chung hoặc policy theo loại service.

Ví dụ policy khái niệm:

~~~yaml
promotionPolicy:
  target: production
  required:
    artifact:
      immutableDigest: true
      signatureVerified: true
      provenanceVerified: true
    tests:
      unit: passed
      integration: passed
      contract: passed
    security:
      criticalFindings: 0
      exceptionsReviewed: true
    deployment:
      readiness: true
      smokeTests: passed
      schemaCompatible: true
    observation:
      minimumWindowMinutes: 20
      minimumRequests: 1000
      errorRateBelow: 0.01
      p95WithinSlo: true
  approval:
    requiredForRisk: [high, critical]
    independentApprover: true
    expiresAfterHours: 8
~~~

Đây là ví dụ minh họa, không phải schema của một công cụ cụ thể. Ngưỡng error rate, thời gian và số request phải dựa trên SLO, lưu lượng và rủi ro thực tế. Với service ít traffic, điều kiện 1.000 request có thể không phù hợp; cần kết hợp thời gian, synthetic test hoặc bằng chứng chuyên biệt.

Policy nên được kiểm thử bằng các trường hợp đạt, không đạt, thiếu dữ liệu và ngoại lệ. Thay đổi policy cần được review như mã nguồn vì một lỗi có thể cho phép release không an toàn hoặc chặn nhầm mọi release.

### 11. Tự động đánh giá metric và guardrail

Với canary hoặc progressive delivery, gate có thể truy vấn metric theo release/version và so sánh với guardrail.

Ví dụ các tín hiệu:

- Error rate của canary không vượt ngưỡng và không xấu đi đáng kể so với stable.
- p95/p99 latency nằm trong SLO.
- CPU, memory, queue depth và connection pool không bão hòa.
- Tỷ lệ giao dịch nghiệp vụ thành công không giảm.
- Dependency error và replication lag không tăng bất thường.
- Không có alert nghiêm trọng hoặc incident mới liên quan release.

Khi đánh giá, cần tránh các kết luận sai:

- Metric không có dữ liệu không đồng nghĩa không có lỗi.
- Average latency không đại diện cho tail latency.
- Tỷ lệ user không bằng tỷ lệ request hoặc workload.
- Metric cấp service có thể che khuất lỗi tập trung ở một replica, route hoặc tenant.
- So sánh canary và stable phải xét request mix và cùng cửa sổ thời gian.
- Một lỗi correctness nghiêm trọng có thể đủ để abort dù error rate tổng vẫn thấp.

Gate nên trả kết quả kèm lý do và số liệu đã dùng, ví dụ: HOLD vì chưa đủ 500 request của route thanh toán, hoặc FAIL vì tỷ lệ lỗi canary vượt guardrail trong ba cửa sổ liên tiếp. Điều này hữu ích hơn một trạng thái đỏ/xanh không giải thích.

### 12. Đủ mẫu, cửa sổ quan sát và độ trễ telemetry

Không nên tự động promote chỉ vì một khoảng thời gian đã trôi qua. Cần đủ bằng chứng để đánh giá luồng quan trọng.

Điều kiện có thể kết hợp:

- Thời gian quan sát tối thiểu.
- Số request/giao dịch tối thiểu theo route quan trọng.
- Ít nhất một chu kỳ của tác vụ định kỳ hoặc batch có liên quan.
- Dữ liệu telemetry đã đến đủ và có nhãn release.
- Cache và connection pool đã qua giai đoạn warm-up.
- Không có sự kiện đang chờ xử lý có thể làm thay đổi kết luận.

Nếu metric collector bị gián đoạn, pipeline nên chuyển sang HOLD/UNKNOWN. Khi telemetry phục hồi, có thể tiếp tục cửa sổ đánh giá nếu dữ liệu còn đủ; nếu không, cần bắt đầu một cửa sổ mới theo policy.

Với hệ thống ít lưu lượng, có thể dùng synthetic transaction hoặc kiểm thử có kiểm soát để xác minh các luồng hiếm. Tuy nhiên, synthetic test không hoàn toàn thay thế traffic thực và cần được đánh dấu riêng trong telemetry.

### 13. Xử lý PASS, FAIL, HOLD và WAIVED

Một mô hình kết quả rõ ràng giúp pipeline không diễn giải sai trạng thái:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| PASS | Tất cả điều kiện bắt buộc có bằng chứng và đạt | Cho phép chuyển bước theo policy |
| FAIL | Có điều kiện bắt buộc không đạt | Dừng gate; sửa lỗi, abort hoặc rollback |
| HOLD/UNKNOWN | Chưa đủ dữ liệu, telemetry thiếu hoặc điều kiện chưa kết luận được | Chờ, thu thập thêm bằng chứng hoặc yêu cầu điều tra |
| WAIVED | Ngoại lệ đã được người có thẩm quyền chấp nhận | Chỉ tiếp tục trong phạm vi và thời hạn ngoại lệ |
| EXPIRED | Approval hoặc bằng chứng đã quá hạn | Chạy lại kiểm tra và xin duyệt lại nếu cần |

WAIVED không nên được xem như PASS thông thường. Ngoại lệ cần nêu rõ điều kiện nào được bỏ qua, lý do, rủi ro còn lại, biện pháp giảm thiểu, owner và thời điểm hết hạn. Một số điều kiện như xác minh chữ ký artifact hoặc kiểm tra quyền truy cập nhạy cảm có thể không được phép waiver theo policy.

### 14. Ngoại lệ và emergency release

Trong một số tình huống, release cần được thực hiện nhanh để khắc phục incident. Quy trình emergency không có nghĩa là bỏ mọi kiểm soát.

Một emergency path nên:

- Xác định rõ điều kiện kích hoạt và vai trò có quyền sử dụng.
- Giới hạn service, môi trường, artifact và phạm vi thay đổi.
- Giữ lại các kiểm tra tối thiểu không thể bỏ qua như artifact identity và nguồn tin cậy.
- Ghi nhận lý do, incident ID, người yêu cầu và người chấp nhận rủi ro.
- Đặt thời hạn cho ngoại lệ và theo dõi sau triển khai.
- Chạy các kiểm tra đã bỏ qua ngay khi hệ thống ổn định.
- Thực hiện review sau sự kiện và cập nhật policy nếu cần.

Không nên dùng emergency approval để hợp thức hóa release thông thường bị chậm vì thiếu chuẩn bị. Các lần sử dụng emergency path lặp lại là tín hiệu cho thấy quy trình hoặc automation cần được cải thiện.

### 15. Approval và auto-promotion trong một pipeline

Một pipeline có thể kết hợp tự động hóa và phê duyệt:

1. CI build artifact và gắn digest.
2. Test, scan, provenance và policy checks chạy tự động.
3. Artifact được triển khai lên môi trường kiểm thử.
4. Integration, contract và smoke test đánh giá môi trường.
5. Staging hoặc canary nhận traffic theo tỷ lệ nhỏ.
6. Promotion controller đánh giá health, business metric và sample size.
7. Nếu rủi ro thấp và policy cho phép, pipeline tự động tăng traffic.
8. Nếu release thuộc nhóm cần approval, pipeline dừng ở trạng thái chờ approver.
9. Sau approval, pipeline kiểm tra approval còn hiệu lực và các gate chưa thay đổi.
10. Production rollout diễn ra, sau đó post-release gate xác minh và ghi nhận kết quả.

Điểm quan trọng là approval không nên làm mất hiệu lực các kiểm tra tự động. Sau khi người duyệt chấp thuận, pipeline vẫn phải kiểm tra artifact digest, môi trường, policy và trạng thái hiện tại trước khi thực hiện.

### 16. Tránh phê duyệt cũ hoặc sai phạm vi

Một approval có thể trở nên không còn phù hợp nếu:

- Artifact digest thay đổi.
- Source revision hoặc manifest được thay đổi.
- Config/secret reference thay đổi theo cách ảnh hưởng hành vi.
- Migration bundle hoặc schema version thay đổi.
- Environment hoặc region đích thay đổi.
- Traffic scope hoặc rollout plan thay đổi.
- Approval hết hạn.
- Incident mới xuất hiện hoặc guardrail đổi trạng thái.

Pipeline nên gắn approval với một release snapshot có định danh. Nếu đầu vào quan trọng thay đổi, tạo snapshot mới và đánh giá lại. Không nên tái sử dụng approval chỉ vì tên branch hoặc version string vẫn giống nhau.

### 17. Ví dụ: gate production cho orders-api

Giả sử nhóm chuẩn bị promote `orders-api 5.4.0` từ canary lên production 100%. Release có thay đổi query database và thêm một luồng thanh toán mới.

**Artifact gate:** xác minh image digest, provenance, chữ ký và source revision. Tất cả test bắt buộc, dependency scan và contract test phải đạt.

**Environment gate:** xác nhận schema đã được expand, phiên bản stable cũ vẫn tương thích, workload identity và secret reference đúng production, database pool còn capacity.

**Canary gate:** 10% traffic đã chạy trong cửa sổ tối thiểu. Error rate, p95 latency, payment success, database pool wait và dependency errors nằm trong guardrail. Route thanh toán phải có đủ giao dịch đại diện.

**Risk gate:** vì release thay đổi luồng thanh toán và dữ liệu, policy yêu cầu approval độc lập từ service owner hoặc release approver. Request hiển thị digest, diff, metric, migration status và rollback plan.

**Approval:** người có vai trò phù hợp xem bằng chứng và chấp nhận phạm vi production đã nêu. Approval được gắn với release snapshot và có thời hạn.

**Revalidation:** trước khi promote, pipeline kiểm tra digest/config không đổi, approval còn hiệu lực, không có incident mới và telemetry vẫn hoạt động.

**Promotion:** traffic được tăng theo các bước đã định. Mỗi bước chạy health và business gate. Nếu payment success giảm vượt ngưỡng, pipeline dừng tăng traffic và kích hoạt quy trình abort.

**Post-release:** sau khi đạt 100%, hệ thống tiếp tục theo dõi SLO và ghi release evidence. Chỉ đóng release khi các điều kiện hậu kiểm đạt.

### 18. Tích hợp gate với hệ thống CI/CD

Các nền tảng CI/CD khác nhau có cách triển khai gate riêng, nhưng mô hình chung thường gồm:

- **Job status:** bước kiểm thử hoặc scan trả trạng thái thành công/thất bại.
- **Protected environment:** yêu cầu quyền hoặc approval trước khi job được phép deploy.
- **Policy evaluation:** một engine đánh giá manifest, artifact metadata hoặc kết quả scan.
- **Deployment controller:** quản lý rollout và tự động pause/promote theo metric.
- **External check/status:** nhận kết quả từ hệ thống test, security, observability hoặc change management.
- **Manual approval task:** giữ pipeline ở trạng thái chờ một vai trò được ủy quyền.

Khi tích hợp, cần thống nhất định dạng kết quả, release identity, timeout và cách xử lý khi dịch vụ bên ngoài không phản hồi. Một hệ thống approval không truy cập được không nên tự động được coi là đã phê duyệt. Tùy mức rủi ro, pipeline có thể HOLD cho đến khi hệ thống phục hồi hoặc dùng một quy trình emergency được kiểm soát.

### 19. Quan sát và kiểm toán quyết định gate

Mỗi lần gate chạy nên lưu:

- Gate ID và phiên bản policy.
- Run ID, release ID, service và environment.
- Artifact digest, source revision và config version.
- Các điều kiện đã đánh giá và nguồn dữ liệu.
- Giá trị quan sát, ngưỡng và kết quả từng điều kiện.
- Thời điểm bắt đầu/kết thúc và cửa sổ dữ liệu.
- Trạng thái tổng thể: PASS, FAIL, HOLD, WAIVED hoặc EXPIRED.
- Người/identity phê duyệt hoặc automation ra quyết định.
- Lý do waiver, thời hạn và biện pháp giảm thiểu nếu có.
- Hành động tiếp theo: promote, pause, abort hoặc rollback.

Không ghi secret, token hoặc payload nhạy cảm vào evidence. Nên lưu reference đến report có kiểm soát quyền thay vì sao chép toàn bộ dữ liệu nhạy cảm vào log pipeline.

Dashboard nên cho biết release đang chờ gate nào, ai có quyền xử lý, bằng chứng nào còn thiếu và approval hết hạn khi nào. Điều này giúp giảm thời gian chờ mà vẫn giữ được kiểm soát.

### 20. Những sai lầm thường gặp

**Coi approval là một nút bấm hình thức.** Nếu người duyệt không thấy artifact, phạm vi, diff, metric và rollback plan, quyết định không có đủ cơ sở.

**Yêu cầu manual approval cho mọi bước.** Quá nhiều approval tạo bottleneck và mệt mỏi. Tự động hóa các điều kiện đo lường được và giữ approval cho quyết định có rủi ro phù hợp.

**Cho phép promote khi metric không có dữ liệu.** Thiếu dữ liệu không phải bằng chứng hệ thống khỏe. Dùng HOLD/UNKNOWN và khôi phục telemetry trước khi quyết định.

**Dùng ngưỡng chung cho mọi service.** Traffic, SLO và rủi ro khác nhau. Guardrail phải dựa trên baseline và hợp đồng của từng service.

**Không gắn approval với artifact digest.** Artifact có thể thay đổi sau khi được duyệt. Approval cần gắn với snapshot cụ thể và hết hiệu lực khi đầu vào quan trọng đổi.

**Không kiểm tra lại sau approval.** Môi trường hoặc incident có thể thay đổi trong thời gian chờ. Revalidate trước khi thực thi.

**Cho phép người tạo release tự duyệt thay đổi rủi ro cao.** Điều này làm mất tính độc lập của kiểm soát. Áp dụng separation of duties theo policy.

**Coi WAIVED là PASS.** Ngoại lệ có rủi ro còn lại và thời hạn. Phải ghi owner, lý do và biện pháp giảm thiểu.

**Tự động rollback chỉ dựa trên một metric.** Một tín hiệu đơn lẻ có thể nhiễu hoặc không phản ánh correctness. Kết hợp guardrail, severity và runbook; một lỗi nghiêm trọng đã xác nhận vẫn có thể kích hoạt abort ngay.

**Không có post-release gate.** Deploy thành công chưa chứng minh người dùng nhận được kết quả đúng. Cần hậu kiểm health, SLO và nghiệp vụ.

### 21. Danh sách kiểm tra thiết kế approval và promotion gate

Trước khi đưa gate vào CI/CD, nhóm nên xác nhận:

- [ ] Mỗi gate có mục tiêu, phạm vi, đầu vào, quy tắc, kết quả và hành động rõ ràng.
- [ ] Quality, environment, deployment, promotion và approval gate được phân biệt.
- [ ] Điều kiện tự động có thể đo lường và có nguồn dữ liệu đáng tin.
- [ ] PASS, FAIL, HOLD/UNKNOWN, WAIVED và EXPIRED có ngữ nghĩa nhất quán.
- [ ] Thiếu telemetry hoặc thiếu bằng chứng không được coi là PASS.
- [ ] Guardrail theo service, route, release và SLO phù hợp.
- [ ] Cửa sổ quan sát và sample size đủ cho các luồng quan trọng.
- [ ] Approval request hiển thị artifact digest, phạm vi, diff, kết quả test và rollback plan.
- [ ] Approval gắn với release snapshot và có thời hạn.
- [ ] Đầu vào quan trọng thay đổi sẽ làm approval mất hiệu lực hoặc buộc revalidation.
- [ ] Vai trò approver và separation of duties phù hợp với mức rủi ro.
- [ ] Ngoại lệ có lý do, owner, thời hạn và biện pháp giảm thiểu.
- [ ] Emergency path có giới hạn và audit.
- [ ] Pipeline tiếp tục kiểm tra policy sau khi approval được cấp.
- [ ] Có post-release gate để xác minh sức khỏe và kết quả nghiệp vụ.
- [ ] Evidence được lưu theo run/release ID và không chứa secret.
- [ ] Policy được version hóa, review và kiểm thử với các tình huống PASS/FAIL/UNKNOWN.

### Kết luận

Approval gate và promotion gate quyết định khi nào một artifact hoặc release đủ điều kiện đi tiếp trong CI/CD. Các điều kiện có thể đo lường như test, scan, readiness, metric và sample size nên được tự động đánh giá; người có thẩm quyền tham gia khi thay đổi có rủi ro hoặc cần bối cảnh vận hành. Mỗi quyết định phải gắn với đúng artifact, môi trường, bằng chứng và thời hạn. Khi pipeline phân biệt PASS, FAIL, HOLD và WAIVED, kiểm tra lại sau approval và lưu audit đầy đủ, quá trình phát hành có thể tự động hóa mà vẫn giữ được khả năng kiểm soát và giải trình.
