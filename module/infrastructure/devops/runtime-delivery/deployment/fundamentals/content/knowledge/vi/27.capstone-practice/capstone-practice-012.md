# Mô phỏng quá trình bị ngắt rồi xác minh trạng thái trước khi chạy lại

Một pipeline triển khai có thể dừng đột ngột sau khi đã tạo tài nguyên, commit migration hoặc thay đổi traffic, nhưng trước khi ghi nhận kết quả của bước đó. Khi worker khởi động lại, trạng thái trong bộ điều phối có thể nói rằng bước chưa hoàn tất, trong khi hệ thống đích đã áp dụng thay đổi. Nếu chạy lại toàn bộ pipeline theo cách mù quáng, nhóm có thể tạo tài nguyên trùng, chạy migration hai lần, tăng traffic sai tỷ lệ hoặc xóa nhầm thành phần đang được sử dụng.

Capstone này mô phỏng một deployment workflow bị ngắt ở những thời điểm khác nhau. Người học sẽ kiểm tra operation ledger, đối chiếu trạng thái thực tế của hệ thống đích, phân loại từng bước và quyết định bước nào có thể chạy lại, bước nào cần reconciliation và bước nào cần compensation riêng. Mục tiêu là chứng minh có thể tiếp tục triển khai từ trạng thái đã xác minh mà không nhân đôi side effect hoặc làm mất dấu thay đổi đã commit.

Bài thực hành sử dụng một hệ thống giả lập tên orders-api. Các lệnh và dữ liệu đều là ví dụ trong môi trường lab; không chạy chúng trên production. Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, đây là bài tổng hợp các kỹ năng về artifact, cấu hình, migration, rollout, traffic, cancellation, observability và rollback readiness.

## 1. Mục tiêu học tập

Sau bài thực hành, người học có thể:

1. Giải thích vì sao worker crash hoặc timeout không chứng minh thao tác bên ngoài đã thất bại.
2. Phân biệt trạng thái workflow được ghi nhận với trạng thái thật của resource, database và traffic.
3. Thiết kế operation ID, idempotency key và durable journal cho từng side effect.
4. Đối soát một thao tác có kết quả chưa xác định trước khi retry.
5. Phân loại bước thành Not started, In progress, Completed, Unknown hoặc Partially applied.
6. Xác minh invariant của hệ thống trước khi tiếp tục rollout.
7. Tiếp tục từ checkpoint an toàn và bỏ qua bước đã hoàn tất.
8. Nhận diện trường hợp cần compensation, rollback hoặc rollforward riêng.
9. Ngăn hai worker cùng tiếp tục một workflow bằng lease và fencing token.
10. Lưu bằng chứng để người khác có thể review quyết định resume.

## 2. Tình huống capstone

Nhóm đang triển khai orders-api từ phiên bản 5.1.0 lên 5.2.0 tại production giả lập. Release 5.2.0 cần thêm một cột dữ liệu, tạo deployment revision mới và chuyển một phần traffic sang phiên bản mới.

Workflow dự kiến gồm các bước:

| Step | Thao tác | Hệ thống đích | Side effect |
|---|---|---|---|
| S1 | Xác minh artifact và config | Registry, release store | Không đổi production state |
| S2 | Mở rộng schema bằng migration | Database | Thay đổi schema |
| S3 | Backfill dữ liệu theo batch | Database | Ghi dữ liệu |
| S4 | Tạo workload revision 5.2.0 | Cluster | Tạo/update resource |
| S5 | Chờ readiness và smoke test | Cluster, application | Gửi request kiểm tra |
| S6 | Chuyển 10% traffic sang 5.2.0 | Gateway | Thay đổi routing |
| S7 | Xác minh SLI và business outcome | Observability | Ghi kết quả xác minh |
| S8 | Đánh dấu release hoàn tất | Workflow store | Cập nhật trạng thái |

Trong lúc thực hiện, worker bị terminate. Bộ điều phối khởi động lại một worker mới và thấy workflow dừng ở S4. Tuy nhiên, worker cũ có thể đã gửi yêu cầu tạo workload revision tới cluster trước khi bị terminate. Cluster có thể đã áp dụng thay đổi dù worker chưa kịp ghi kết quả vào ledger.

Người trực không biết S4 đã được áp dụng hay chưa. Nhiệm vụ của bạn là xác định trạng thái thực tế, sau đó tiếp tục an toàn.

### Dữ liệu giả lập ban đầu

- Workflow ID: wf-orders-052
- Release ID: orders-api-5.2.0
- Previous release: orders-api-5.1.0
- Artifact digest: sha256:52ab...
- Config revision: cfg-prod-208
- Database migration: mig-orders-052
- Target traffic: 10%
- Rollback target: orders-api-5.1.0
- Worker lease generation: 17

Các giá trị này chỉ là định danh ví dụ. Trong một hệ thống thực tế, ID cần duy nhất và được lưu bền vững.

## 3. Nguyên tắc của bài thực hành

Trong toàn bộ bài, tuân thủ bốn nguyên tắc:

**Không suy ra kết quả side effect từ trạng thái của worker.** Worker có thể chết sau khi hệ thống đích đã commit thao tác. Process exit code, timeout hoặc mất heartbeat không đủ để kết luận resource chưa được tạo.

**Không chạy lại một bước có kết quả chưa xác định.** Trước tiên phải truy vấn hệ thống đích bằng operation ID, idempotency key hoặc resource identity ổn định.

**Không chạy lại bước đã hoàn tất chỉ để đưa workflow về màu xanh.** Bước đã hoàn tất cần được xác minh và đánh dấu Completed trong execution ledger.

**Không tự động đảo ngược side effect khi chỉ cần tiếp tục.** Compensation hoặc rollback là một hành động riêng. Chỉ thực hiện khi mục tiêu phục hồi yêu cầu và trạng thái thực tế đã được xác định.

Một lần resume an toàn phải bắt đầu bằng đọc trạng thái bền vững và đối soát live state, không phải chạy lại từ S1.

## 4. Mô hình trạng thái cần theo dõi

Mỗi step nên có trạng thái riêng. Không dùng một cờ success/failure duy nhất cho toàn workflow.

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Not started | Chưa ghi nhận ý định thực hiện | Có thể bắt đầu sau khi kiểm tra dependency |
| Intent recorded | Đã ghi ý định và operation ID | Kiểm tra trước khi gửi request |
| In progress | Đã gửi request hoặc đang xử lý | Theo dõi operation tại hệ thống đích |
| Completed | Kết quả đã xác minh và ghi bền vững | Bỏ qua khi resume |
| Unknown | Không rõ side effect đã xảy ra hay chưa | Reconcile trước khi retry |
| Partially applied | Một phần thay đổi đã có hiệu lực | Xác định phần còn lại và invariant |
| Failed | Có kết quả lỗi đã xác minh | Sửa nguyên nhân hoặc chọn recovery action |
| Compensating | Đang thực hiện hành động bù | Theo dõi compensation riêng |
| Compensated | Hành động bù đã xác minh hoàn tất | Không chạy lại side effect gốc |
| Skipped by policy | Bước được bỏ qua có chủ đích | Lưu lý do và người/quy tắc quyết định |

Trạng thái Unknown không phải Failed. Unknown biểu thị thiếu bằng chứng về kết quả. Retry một thao tác Unknown có thể tạo side effect trùng nếu thao tác đầu đã thành công.

~~~mermaid
stateDiagram-v2
    [*] --> NotStarted
    NotStarted --> IntentRecorded: Ghi operation intent
    IntentRecorded --> InProgress: Gửi request
    InProgress --> Completed: Xác minh kết quả và ghi nhận
    InProgress --> Unknown: Worker mất kết nối hoặc crash
    IntentRecorded --> Unknown: Không biết request đã được gửi chưa
    Unknown --> Completed: Reconcile xác nhận đã áp dụng
    Unknown --> NotStarted: Reconcile xác nhận chưa áp dụng
    Unknown --> PartiallyApplied: Phát hiện một phần thay đổi
    PartiallyApplied --> Completed: Hoàn tất phần còn lại
    PartiallyApplied --> Compensating: Cần hành động bù
    Failed --> NotStarted: Sửa nguyên nhân, tạo attempt mới
    Compensating --> Compensated: Xác minh hành động bù
    Completed --> [*]
    Compensated --> [*]
~~~

State machine thực tế có thể có thêm trạng thái, nhưng phải giữ được sự khác biệt giữa chưa bắt đầu, đang chạy, đã hoàn tất và chưa xác định.

## 5. Durable operation ledger

Operation ledger là nơi lưu ý định, trạng thái và kết quả của từng side effect. Ledger phải tồn tại qua worker restart và không phụ thuộc bộ nhớ của process.

Một record nên chứa:

- Workflow ID và release ID.
- Step ID và attempt number.
- Operation ID hoặc idempotency key.
- Resource identity dự kiến.
- Hệ thống đích.
- Intent timestamp.
- Request timestamp nếu đã gửi.
- External operation ID nếu provider trả về.
- State hiện tại.
- Kết quả xác minh.
- Worker ID và lease generation.
- Error hoặc lý do Unknown.
- Checkpoint và evidence reference.

Ví dụ record:

~~~yaml
workflow_id: wf-orders-052
release_id: orders-api-5.2.0
step_id: create-workload
attempt: 1
operation_id: wf-orders-052-create-workload
idempotency_key: orders-api-5.2.0-prod
target:
  kind: deployment
  namespace: commerce
  name: orders-api
state: UNKNOWN
worker_id: worker-a
lease_generation: 17
intent_at: "2026-12-02T10:03:00Z"
request_sent_at: "2026-12-02T10:03:02Z"
external_operation_id: null
last_error: "connection lost before response"
evidence:
  - "cluster-readback-pending"
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc. Không ghi secret, token hoặc credential vào ledger. Evidence nên trỏ tới log, trace, resource version hoặc bản ghi đã được kiểm soát quyền truy cập.

## 6. Vì sao cần ghi intent trước khi gọi hệ thống đích?

Nếu worker gửi request trước rồi mới ghi ledger, một crash giữa hai hành động có thể khiến lần chạy sau không biết thao tác đã được thực hiện hay chưa.

Trình tự an toàn hơn:

1. Tạo operation ID ổn định.
2. Ghi intent vào ledger và commit.
3. Kiểm tra lease/fencing token.
4. Gửi request tới hệ thống đích với idempotency key nếu hỗ trợ.
5. Ghi external operation ID hoặc response.
6. Đọc lại trạng thái thực tế của resource.
7. Ghi Completed sau khi kết quả được xác minh.

Ngay cả trình tự này vẫn có một cửa sổ lỗi: hệ thống đích có thể commit nhưng worker crash trước bước 5 hoặc 7. Vì vậy, cần có cách truy vấn operation hoặc resource bằng ID ổn định.

Không có transaction phân tán giữa ledger và mọi cloud API, cluster hoặc database. Thiết kế cần chấp nhận khả năng kết quả không xác định và cung cấp reconciliation.

## 7. Phân biệt retry, resume và reconciliation

Ba thao tác này có ý nghĩa khác nhau:

- **Retry:** thực hiện lại một thao tác đã được xác định là chưa hoàn tất hoặc có thể lặp an toàn.
- **Resume:** tiếp tục workflow từ checkpoint sau khi xác minh các bước trước.
- **Reconciliation:** so sánh ý định đã lưu với trạng thái thực tế của hệ thống đích để xác định điều gì đã xảy ra.

Ví dụ:

- Ledger cho biết S1 Completed, S2 Completed, S3 Completed, S4 Unknown.
- Cluster cho thấy Deployment orders-api đã có revision 52 với image digest mong muốn và trạng thái rollout đã hoàn tất.
- Reconciliation xác nhận S4 đã được áp dụng.
- Worker cập nhật ledger S4 thành Completed.
- Workflow tiếp tục S5, không tạo thêm một deployment revision khác.

Nếu cluster xác nhận Deployment chưa có revision 52 và không có operation đang chạy, S4 có thể được retry bằng cùng operation identity sau khi kiểm tra lease và precondition.

## 8. Chuẩn bị lab và dữ liệu kiểm thử

Tạo một môi trường giả lập hoặc namespace riêng. Bài thực hành không yêu cầu truy cập production.

Chuẩn bị các thành phần:

- Một workflow store có thể giữ record qua process restart.
- Một operation ledger cho từng step.
- Một hệ thống đích giả lập hoặc cluster test.
- Một database test có migration ledger.
- Một gateway test có thể đọc/ghi traffic weight.
- Một cách inject failure tại điểm được chọn.
- Một dashboard hoặc file log có workflow ID, step ID và operation ID.

Nếu dùng Kubernetes test, namespace ví dụ là lab-deploy-recovery. Nếu dùng hệ thống giả lập, có thể biểu diễn resource và trạng thái bằng file JSON/YAML hoặc bảng dữ liệu. Điều quan trọng là trạng thái đích và ledger phải tách biệt để có thể mô phỏng tình huống chúng không đồng bộ.

### Quy tắc an toàn

- Dùng dữ liệu giả lập.
- Không sử dụng credential production.
- Không gửi traffic tới dịch vụ khách hàng thật.
- Không chạy migration phá hủy dữ liệu.
- Không xóa resource nếu chưa xác minh ownership.
- Ghi lại trạng thái trước và sau mỗi lần fault injection.

## 9. Bài tập A: ngắt trước khi gửi request

Ở S4, worker ghi intent vào ledger nhưng bị terminate trước khi gửi request tạo Deployment.

Ledger:

| Field | Giá trị |
|---|---|
| Step | create-workload |
| State | Intent recorded |
| Operation ID | wf-orders-052-create-workload |
| Request sent | Không có bằng chứng |
| External resource | Chưa thấy revision 52 |

Nhiệm vụ:

1. Đọc record của S4.
2. Truy vấn cluster theo namespace và tên Deployment.
3. Xác nhận chưa có revision hoặc operation tương ứng.
4. Kiểm tra không có worker khác đang giữ lease hợp lệ.
5. Gửi request bằng operation ID đã ghi.
6. Chờ controller hội tụ.
7. Đọc lại Deployment và xác minh image digest.
8. Ghi Completed cùng evidence.

Kết quả mong đợi: S4 được thực hiện đúng một lần về mặt hiệu ứng. Operation ID không thay đổi chỉ vì worker process mới được tạo.

Câu hỏi: Nếu resource cùng tên đã tồn tại nhưng image digest vẫn là 5.1.0, điều đó chứng minh S4 chưa chạy hay không? Không nhất thiết. Cần xem resource version, rollout history và operation metadata để biết request trước có tạo revision nhưng chưa cập nhật Pod template hay không.

## 10. Bài tập B: provider đã nhận request nhưng response bị mất

Worker gửi yêu cầu tạo workload revision. Cluster đã nhận và áp dụng spec, nhưng kết nối bị ngắt trước khi worker nhận response. Ledger vẫn ở In progress hoặc chuyển Unknown.

Nhiệm vụ:

1. Đánh dấu step Unknown nếu không xác định được kết quả.
2. Không gửi lại request ngay.
3. Truy vấn resource bằng namespace/name và operation label.
4. Đọc generation, observedGeneration, image digest và rollout status.
5. Kiểm tra có operation tương ứng đang chạy không.
6. Nếu desired revision đã tồn tại và đạt điều kiện, ghi Completed.
7. Nếu request đã được nhận nhưng controller còn xử lý, tiếp tục quan sát cùng operation.
8. Nếu xác minh request chưa được áp dụng, retry bằng cùng operation ID.
9. Ghi evidence và thời điểm đối soát.

Bảng quyết định:

| Kết quả kiểm tra | Phân loại | Hành động |
|---|---|---|
| Desired revision tồn tại, rollout hoàn tất | Completed | Cập nhật ledger, bỏ qua thao tác tạo |
| Desired revision tồn tại, rollout đang chạy | In progress | Theo dõi operation hiện tại |
| Không có revision, không có operation pending | Not applied | Retry có kiểm soát |
| Có resource nhưng digest hoặc config sai | Partially applied/Conflict | Dừng, điều tra và sửa có chủ đích |
| API không truy vấn được | Unknown | Chờ hoặc chuyển sang reconciliation thủ công |

Kết quả mong đợi: không tạo revision trùng và không nhầm mất response với thất bại của provider.

## 11. Bài tập C: migration đã commit nhưng checkpoint chưa ghi

S3 backfill chạy theo batch. Worker đã commit batch 12 vào database nhưng bị terminate trước khi cập nhật checkpoint. Ledger ghi batch 12 là In progress.

Database có migration ledger và bảng dữ liệu test.

Nhiệm vụ:

1. Kiểm tra migration ID và schema version.
2. Truy vấn số bản ghi đã backfill.
3. Kiểm tra batch marker hoặc khóa idempotency.
4. Xác minh batch 12 đã commit hay chưa.
5. Nếu batch đã commit, cập nhật checkpoint thay vì chạy lại logic tạo dữ liệu.
6. Nếu chưa commit, retry batch trong transaction phù hợp.
7. Nếu chỉ một phần batch đã áp dụng, xác định ranh giới commit và cách tiếp tục.
8. Kiểm tra invariant dữ liệu trước khi đánh dấu Completed.

Backfill nên được thiết kế idempotent. Ví dụ, cập nhật một cột từ nguồn chuẩn theo khóa chính có thể chạy lại nếu câu lệnh chỉ đặt giá trị đích đã xác định. Một thao tác cộng dồn như balance = balance + delta không tự động idempotent; cần transaction ledger, unique operation key hoặc logic chống áp dụng delta hai lần.

Ví dụ checkpoint:

~~~yaml
migration_id: mig-orders-052
batch_id: 12
range:
  from_id: 5501
  to_id: 6000
state: UNKNOWN
expected_rows: 500
committed_rows_observed: 500
idempotency_key: mig-orders-052-batch-12
~~~

Nếu database xác nhận 500 bản ghi đã cập nhật đúng theo operation key, worker có thể ghi nhận batch 12 Completed và tiếp tục batch 13. Không chạy lại migration DDL hoặc down migration chỉ để đồng bộ trạng thái của worker.

## 12. Bài tập D: traffic đã chuyển nhưng ledger chưa cập nhật

S6 bắt đầu chuyển 10% traffic sang 5.2.0. Gateway đã áp dụng weight 90/10, nhưng worker bị terminate trước khi ghi checkpoint.

Khi resume, nếu worker chạy lại câu lệnh “tăng thêm 10%”, traffic có thể thành 80/20. Đây là lỗi do dùng thao tác tương đối thay vì đặt trạng thái mục tiêu tuyệt đối.

Nhiệm vụ:

1. Đọc traffic policy live từ gateway.
2. Xác minh backend version và release ID.
3. Kiểm tra weight hiện tại của 5.1.0 và 5.2.0.
4. Đối chiếu với target của workflow là 90/10.
5. Nếu live state đã là 90/10, đánh dấu S6 Completed.
6. Nếu gateway đang chuyển dở, theo dõi operation hoặc đọc lại tới khi ổn định.
7. Nếu live state là giá trị khác, dừng và phân tích ai/operation nào đã thay đổi.
8. Khi cần retry, đặt weight về target tuyệt đối bằng conditional update hoặc revision check.
9. Đọc lại traffic sau khi cập nhật.

Bảng ví dụ:

| Live state | Target | Hành động |
|---|---|---|
| 100/0 | 90/10 | Áp dụng target 90/10 |
| 90/10 | 90/10 | Đánh dấu Completed, không thay đổi |
| 95/5 | 90/10 | Kiểm tra operation đang chạy và revision trước khi điều chỉnh |
| 80/20 | 90/10 | Dừng, xác định thay đổi ngoài workflow hoặc lần chạy trùng |
| Không đọc được | 90/10 | Giữ Unknown, không gửi lệnh mù |

Kết quả mong đợi: traffic đạt đúng target mà không cộng dồn sai lệch qua các lần resume.

## 13. Bài tập E: worker cũ vẫn chạy khi worker mới được khởi động

Một worker mất kết nối với workflow store nhưng chưa dừng thực thi. Orchestrator cho worker mới nhận lease và tiếp tục. Cả hai worker có thể cùng cố cập nhật traffic hoặc resource.

Đây là split-brain execution. Chỉ kiểm tra workflow state trong bộ nhớ không đủ để ngăn worker cũ tiếp tục.

Dùng lease có thời hạn và fencing token/generation tăng dần:

- Worker A nhận generation 17.
- Lease của A hết hạn.
- Worker B nhận generation 18.
- Mọi mutation sau đó phải chứng minh generation hiện hành.
- Hệ thống đích hoặc một gateway operation service từ chối lệnh mang generation 17 nếu đã thấy generation 18.

Nếu hệ thống đích không hỗ trợ fencing, cần khóa/lease ở lớp điều phối, conditional update và kiểm tra owner ngay trước side effect. Tuy nhiên, một lease ở worker không thể bảo đảm tuyệt đối nếu hệ thống đích không biết generation nào mới nhất. Hãy nêu giới hạn này trong thiết kế.

Nhiệm vụ:

1. Xác định worker ID và lease generation trong ledger.
2. Kiểm tra lease hiện hành.
3. Thu hồi hoặc đánh dấu worker cũ không còn quyền thực hiện.
4. Kiểm tra side effect worker cũ có thể đã gửi.
5. Reconcile các operation đang Unknown.
6. Chỉ cho worker mới tiếp tục sau khi xác minh fencing/ownership.

## 14. Quy trình resume an toàn

Khi một workflow bị ngắt, thực hiện theo trình tự:

1. **Freeze:** ngừng tạo step mới và ngăn nhiều worker cùng resume.
2. **Acquire ownership:** nhận lease mới và generation/fencing token mới.
3. **Load ledger:** đọc workflow, release record, step state và checkpoint.
4. **Inspect live state:** truy vấn hệ thống đích cho mọi step có thể tạo side effect.
5. **Reconcile Unknown:** xác định thao tác đã áp dụng, đang chạy, chưa áp dụng hay một phần.
6. **Check invariants:** xác minh trạng thái dữ liệu, resource, traffic và identity phù hợp.
7. **Build resume plan:** bỏ qua Completed, tiếp tục In progress, retry Not started hoặc thao tác idempotent đã xác minh an toàn.
8. **Approval gate:** yêu cầu phê duyệt nếu có conflict, destructive action hoặc trạng thái không rõ.
9. **Execute:** chạy từng step theo dependency và fencing token.
10. **Read back:** kiểm tra lại trạng thái thực tế sau từng side effect.
11. **Verify outcome:** chạy health check, smoke test và business guardrail.
12. **Close:** ghi kết quả cuối, evidence và các side effect còn tồn tại.

~~~mermaid
flowchart TD
    A["Workflow bị ngắt"] --> B["Freeze và nhận lease mới"]
    B --> C["Đọc ledger và checkpoint"]
    C --> D["Đối soát live state cho side effect"]
    D --> E{"Kết quả đã xác định?"}
    E -->|Không| F["Giữ Unknown, điều tra hoặc chờ"]
    F --> D
    E -->|Có| G["Kiểm tra invariants"]
    G --> H{"Có conflict hoặc rủi ro?"}
    H -->|Có| I["Dừng, xin quyết định/compensation"]
    H -->|Không| J["Tạo resume plan"]
    J --> K["Bỏ qua Completed, chạy step còn thiếu"]
    K --> L["Readback sau từng side effect"]
    L --> M["Health và business verification"]
    M --> N["Ghi Completed và đóng workflow"]
~~~

Không nên bỏ qua bước freeze/ownership nếu workflow có thể chạy song song. Không nên chuyển Unknown thành Completed chỉ vì resource có vẻ giống mong đợi; cần đối chiếu operation identity và release metadata.

## 15. Phân loại từng step trước khi resume

Dùng bảng sau cho mỗi step:

| Step | Ledger state | Live state | Classification | Next action |
|---|---|---|---|---|
| S1 Artifact validation | Completed | Digest/signature hợp lệ | Completed | Skip |
| S2 Schema expand | Completed | Schema version đã tăng | Completed | Skip |
| S3 Backfill | Unknown | Batch 12 đã commit | Completed after reconcile | Ghi checkpoint |
| S4 Create workload | Unknown | Revision 52 đã sẵn sàng | Completed after reconcile | Ghi evidence |
| S5 Smoke test | Not started | Chưa chạy | Not started | Run |
| S6 Traffic shift | In progress | Gateway 90/10 | Completed after reconcile | Ghi checkpoint |
| S7 SLI verification | Not started | Chưa đủ cửa sổ quan sát | Not started | Run |
| S8 Mark release complete | Not started | Workflow chưa complete | Not started | Chạy sau S7 |

Đây là trạng thái giả lập của một lần thực hành. Trong bài của bạn, hãy ghi lại dữ liệu thực tế đã quan sát được. Nếu live state khác bảng, không ép kết quả theo ví dụ; hãy cập nhật classification và giải thích bằng chứng.

## 16. Xác minh invariant trước khi tiếp tục

Invariant là điều kiện phải luôn đúng để workflow tiếp tục an toàn. Ví dụ:

**Artifact invariant**
- Digest của workload đúng với release record.
- Signature/provenance hợp lệ.
- Config revision đúng môi trường.

**Database invariant**
- Migration ID đã được áp dụng đúng một lần về mặt logic.
- Schema tương thích với cả phiên bản đang chạy và rollback target.
- Backfill không tạo duplicate hoặc bỏ sót bản ghi.
- Checkpoint khớp dữ liệu đã commit.

**Workload invariant**
- Deployment selector và image đúng.
- Replica readiness đáp ứng yêu cầu.
- Không có worker cũ còn quyền thực hiện side effect.
- Resource thuộc đúng workflow/release.

**Traffic invariant**
- Tổng weight hợp lệ và bằng 100%.
- Backend target tồn tại và healthy.
- Traffic target không bị áp dụng lặp.
- Routing revision không bị một operator khác thay đổi.

**Security invariant**
- Identity đúng principal.
- Network policy và authorization policy có hiệu lực.
- Không khôi phục credential đã bị thu hồi do compromise.

Nếu invariant quan trọng không thể xác minh, giữ workflow ở trạng thái paused/unknown. Không tiếp tục chỉ để hoàn tất pipeline.

## 17. Idempotency: làm cho retry an toàn

Idempotency nghĩa là lặp lại cùng một thao tác với cùng một identity không tạo thêm hiệu ứng ngoài kết quả dự kiến. Đây là thuộc tính cần thiết cho workflow có retry.

Một thao tác tạo resource có thể dùng tên deterministic hoặc idempotency key. Một thao tác cập nhật cấu hình nên đặt giá trị mục tiêu thay vì cộng thêm delta. Một backfill nên dùng operation marker hoặc phép gán lặp lại an toàn.

Ví dụ:

~~~text
Unsafe:
  replicas = replicas + 2
  traffic_weight = traffic_weight + 10
  balance = balance + adjustment

Safer:
  set replicas = desired_replica_count
  set traffic_weight = desired_weight_for_release
  apply adjustment only if transaction_id is not already recorded
~~~

Idempotency key phải gắn với một operation logic, không tạo key mới mỗi lần process restart. Nếu mỗi retry sinh một key mới, hệ thống đích có thể coi đó là thao tác mới và tạo duplicate.

Cần xác định thời hạn lưu key, phạm vi unique và cách xử lý cùng key nhưng payload khác nhau. Nếu payload thay đổi, không nên âm thầm tái sử dụng key cũ.

## 18. Reconciliation khi hệ thống đích không hỗ trợ idempotency key

Một số API không hỗ trợ idempotency key. Khi đó, dùng resource identity ổn định và query-before-retry.

Ví dụ với Deployment:

- Namespace: commerce
- Name: orders-api
- Label: release-id=orders-api-5.2.0
- Annotation: workflow-id=wf-orders-052
- Image digest: sha256:52ab...

Trước khi tạo hoặc cập nhật, worker truy vấn resource và so sánh metadata. Nếu đúng resource/release đã tồn tại, tiếp tục theo trạng thái đó. Nếu resource có cùng tên nhưng release ID khác, dừng để điều tra conflict.

Không nên chỉ dựa vào tên resource. Resource có thể đã được người vận hành hoặc workflow khác thay đổi sau lần chạy trước.

Với API cloud, có thể dùng deterministic resource name, client token nếu hỗ trợ, operation status endpoint hoặc audit log. Nếu không có cách xác định kết quả, cần escalation thay vì retry mù.

## 19. Kiểm tra database trước khi chạy lại migration

Database cần quy trình đối soát riêng vì thao tác đã commit thường không tự mất khi worker crash.

Kiểm tra:

- Schema version hoặc migration history.
- Migration ID và checksum.
- Transaction status nếu database cung cấp.
- Batch marker và checkpoint.
- Số hàng dự kiến/đã xử lý.
- Unique constraint và duplicate key.
- Lock hoặc transaction còn tồn tại.
- Replication lag và read consistency.
- Phiên bản ứng dụng đang đọc/ghi dữ liệu.

Không dùng một câu lệnh đếm hàng duy nhất để suy ra migration hoàn tất nếu dữ liệu có thể đã tồn tại từ trước. Cần marker hoặc điều kiện xác định đúng tập bản ghi thuộc migration.

Nếu migration state không nhất quán, dừng pipeline và tạo kế hoạch repair riêng. Không tự động xóa cột, chạy down migration hoặc lặp lại thao tác ghi dữ liệu khi chưa biết ranh giới commit.

## 20. Kiểm tra Kubernetes workload trước khi chạy lại deploy step

Nếu lab dùng Kubernetes, các lệnh đọc sau có thể giúp đối chiếu trạng thái:

~~~bash
kubectl get deployment orders-api -n commerce -o yaml
kubectl rollout status deployment/orders-api -n commerce
kubectl get rs -n commerce -l app=orders-api
kubectl get pods -n commerce -l app=orders-api -o wide
kubectl get events -n commerce --sort-by=.lastTimestamp
~~~

Kiểm tra:

- Image digest hoặc image reference đúng.
- Generation và observedGeneration.
- Replica desired, updated, ready và available.
- ReplicaSet mới có đúng release metadata không.
- Pod có Ready và không restart bất thường không.
- Event có cho thấy rollout còn tiến hành hoặc thất bại không.
- Config/Secret reference và ServiceAccount đúng không.

Các lệnh trên chỉ đọc trạng thái. Không chạy lệnh delete, scale hoặc apply trong lúc chưa phân loại step và chưa có resume plan. Trong lab giả lập, có thể thay chúng bằng thao tác query tương ứng trên hệ thống đích.

## 21. Kiểm tra traffic policy trước khi chạy lại traffic shift

Traffic policy có thể bị thay đổi bởi controller, người vận hành hoặc workflow khác. Trước khi đặt lại target:

- Đọc traffic weight hiện tại.
- Đọc revision/ETag/generation của policy.
- Kiểm tra operation đang pending.
- Xác định release ID gắn với từng backend.
- Kiểm tra tổng weight và backend health.
- Xác định ai sở hữu policy trong thời điểm này.

Nếu gateway hỗ trợ conditional update, chỉ ghi khi revision vẫn bằng revision đã đọc. Nếu revision thay đổi, đọc lại và reconcile. Cách này giảm nguy cơ ghi đè thay đổi hợp lệ của operator hoặc workflow khác.

Dùng target tuyệt đối, ví dụ 90/10, thay vì thao tác tương đối như “tăng canary thêm 10%”. Khi resume, target tuyệt đối giúp thao tác lặp có thể idempotent hơn.

## 22. Xử lý step song song

Một workflow có thể chạy nhiều step song song, ví dụ kiểm tra nhiều region hoặc nhiều service. Khi worker crash, một số nhánh có thể hoàn tất trong khi nhánh khác còn chạy.

Mỗi child operation cần có:

- Parent workflow ID.
- Child step ID.
- Operation ID riêng.
- Region/service target.
- State và lease riêng.
- Dependency và completion condition.
- Evidence độc lập.

Không đánh dấu parent step Completed chỉ vì một child đã xong. Cần xác minh tất cả child theo điều kiện của step.

Nếu một child Unknown, giữ parent ở trạng thái Partially applied hoặc Reconciliation required. Không khởi chạy lại toàn bộ fan-out nếu có child đã hoàn tất và thao tác không idempotent.

## 23. Retry policy sau khi đã xác minh

Retry chỉ nên diễn ra khi biết thao tác có thể được lặp an toàn hoặc đã xác minh lần trước chưa được áp dụng.

Một policy có thể phân loại:

| Loại lỗi | Ví dụ | Hành động |
|---|---|---|
| Transient trước side effect | DNS tạm lỗi trước khi request được gửi | Retry có backoff |
| Rejected definitively | API trả validation error | Không retry cho tới khi sửa input |
| Rate limited | HTTP 429 | Tuân thủ Retry-After và giới hạn attempt |
| Timeout, outcome unknown | Response mất sau khi provider nhận request | Reconcile trước |
| Conflict | Resource đã thay đổi bởi actor khác | Dừng, đọc lại và giải quyết ownership |
| Permanent dependency failure | API không còn hỗ trợ version | Rollforward hoặc sửa dependency |
| Partial commit | Một phần batch đã commit | Xác minh checkpoint, tiếp tục từ ranh giới an toàn |

Dùng exponential backoff với jitter cho lỗi transient phù hợp. Đặt giới hạn attempt và deadline để retry không kéo dài vô hạn. Backoff không giải quyết được tính không rõ ràng của side effect; reconciliation mới là bước quyết định.

## 24. Khi nào cần compensation thay vì resume?

Nếu workflow đã tạo side effect không còn phù hợp với mục tiêu release, có thể cần compensation.

Ví dụ:

- Workload revision mới được tạo nhưng release bị hủy và resource chưa được dùng: có thể cleanup nếu xác minh ownership.
- Một phần traffic đã chuyển sang phiên bản lỗi: chuyển traffic về target an toàn là hành động phục hồi riêng.
- Backfill đã cập nhật dữ liệu: có thể giữ lại nếu schema additive và dữ liệu hợp lệ; không tự động xóa.
- Message đã phát: cần xử lý consumer hoặc phát corrective event; không thể thu hồi message đã nhận.
- Secret đã rotate: cần kiểm tra credential cũ còn an toàn trước khi phục hồi.

Compensation phải có operation ID, audit, retry semantics và xác minh riêng. Không gọi compensation chỉ vì worker mới thấy ledger chưa ghi Completed.

## 25. Kết thúc workflow sau khi resume

Khi tất cả step đã được đối soát và thực hiện, chạy xác minh cuối:

- Artifact digest và config revision khớp release record.
- Migration và backfill đạt invariant.
- Workload version và replica readiness đúng.
- Traffic đạt target.
- SLI và business metric trong guardrail.
- Không có operation Unknown còn mở.
- Không có worker cũ còn quyền thực thi.
- Tất cả child task đã hoàn tất hoặc có trạng thái terminal rõ.
- Ledger và hệ thống đích không còn mâu thuẫn chưa giải thích.

Sau đó ghi workflow Completed với:

- Completion timestamp.
- Release ID và deployment ID.
- Danh sách step được resume.
- Step được skip sau reconciliation.
- Step đã retry và idempotency key.
- Các conflict hoặc side effect đã xử lý.
- Evidence reference.
- Người hoặc automation identity quyết định.

Nếu có side effect chưa thể xác minh, không đánh dấu Completed. Chuyển workflow sang trạng thái Reconciliation required hoặc Paused và ghi rõ blocker.

## 26. Bộ test fault injection

Một thiết kế resume cần được thử ở nhiều điểm ngắt. Dùng fault injection trong lab để mô phỏng:

| Điểm ngắt | Trạng thái có thể thấy | Điều cần chứng minh |
|---|---|---|
| Trước khi ghi intent | Không có operation record | Step có thể bắt đầu bình thường |
| Sau intent, trước request | Intent recorded | Có thể xác minh chưa áp dụng rồi gửi |
| Sau request, trước response | Unknown | Reconcile, không gửi lặp mù |
| Sau external commit, trước ledger update | Unknown | Phát hiện side effect đã hoàn tất |
| Sau checkpoint, trước step kế | Completed | Skip step đã xong |
| Giữa các batch | Partially applied | Resume từ batch chưa commit |
| Sau traffic shift, trước checkpoint | Unknown | Đọc live weight và đặt target đúng |
| Lease hết hạn khi worker cũ còn chạy | Concurrent execution risk | Fencing ngăn worker cũ ghi tiếp |
| Trong fan-out nhiều region | Partial completion | Chỉ resume child chưa hoàn tất |
| Trong cleanup | Unknown/Partial | Kiểm tra ownership trước khi xóa |

Với mỗi test, lưu:

1. Fault injection point.
2. Ledger trước khi ngắt.
3. Live state sau khi ngắt.
4. Classification.
5. Resume decision.
6. Operation ID và attempt.
7. Live state sau resume.
8. Invariant đã xác minh.
9. Side effect trùng nếu có.
10. Kết quả cuối và bằng chứng.

## 27. Quan sát và cảnh báo cho workflow bị ngắt

Một hệ thống production cần phát hiện workflow bị treo hoặc bị ngắt trước khi nó gây ra thay đổi không được kiểm soát.

Metric và event nên gồm:

- Workflow đang Running lâu hơn timeout.
- Lease hết hạn nhưng worker vẫn có heartbeat.
- Số step ở trạng thái Unknown.
- Tuổi của operation chưa được reconcile.
- Số workflow Partially applied.
- Retry count theo step và target.
- Conflict do fencing token cũ.
- Số resource không khớp ledger.
- Thời gian từ restart tới resume.
- Tỷ lệ resume thành công.
- Side effect trùng hoặc duplicate resource được phát hiện.
- Workflow đóng khi còn operation pending.

Log và trace cần có workflow ID, release ID, step ID, operation ID, attempt, worker ID và fencing generation. Không đưa secret hoặc token vào log. Dashboard nên cho người trực xem ledger và live state cạnh nhau.

## 28. Runbook khi worker bị ngắt giữa triển khai

Người trực hoặc automation mới có thể làm theo quy trình:

1. Xác định workflow ID, release ID và môi trường.
2. Kiểm tra worker heartbeat, lease và fencing generation.
3. Ngăn worker mới và worker cũ thực hiện đồng thời.
4. Đọc durable ledger và checkpoint cuối.
5. Liệt kê step có side effect và trạng thái Unknown/In progress.
6. Truy vấn hệ thống đích theo operation ID/resource identity.
7. Đối soát database migration, workload revision, traffic và policy.
8. Ghi classification cho từng step cùng evidence.
9. Xác minh invariant và compatibility.
10. Tạo resume plan: skip, wait, retry, reconcile hoặc compensate.
11. Yêu cầu phê duyệt cho conflict hoặc thao tác có nguy cơ phá hủy.
12. Thực thi từng step bằng operation identity ổn định.
13. Readback sau mỗi side effect.
14. Chạy health check và business verification.
15. Đóng workflow chỉ khi không còn trạng thái Unknown.

Nếu không thể truy vấn hệ thống đích, giữ trạng thái paused và chuyển điều tra cho người có quyền phù hợp. Không chạy lại toàn bộ workflow để “thử xem”.

## 29. Bài nộp của người học

Hoàn thành capstone bằng một bộ bằng chứng có thể review. Không chỉ nộp câu trả lời lý thuyết.

Bài nộp cần có:

**A. Workflow map**
- Sơ đồ các step và dependency.
- Chỉ rõ step nào có side effect.
- Xác định commit point hoặc checkpoint cho từng nhóm thao tác.

**B. Operation ledger**
- Một record cho mỗi step.
- Operation ID/idempotency key ổn định.
- State trước và sau fault injection.
- Worker/lease generation.
- Evidence reference.

**C. Reconciliation report**
- Live state quan sát được ở database, cluster và gateway.
- Classification cho từng step.
- Giải thích tại sao step đã hoàn tất, chưa áp dụng hay Unknown.
- Những dữ kiện chưa thể xác minh.

**D. Resume plan**
- Step được skip.
- Step được tiếp tục theo operation đang chạy.
- Step được retry và lý do retry an toàn.
- Step cần approval hoặc compensation.
- Invariant cần đạt trước khi mở traffic.

**E. Verification report**
- Artifact/config revision.
- Migration/checkpoint.
- Workload readiness.
- Traffic weights.
- SLI và business outcome.
- Operation Unknown còn lại.
- Thời điểm workflow được đóng.

**F. Reflection**
- Điểm ngắt nào khó đối soát nhất?
- Side effect nào không hỗ trợ idempotency?
- Cần cải thiện ledger hoặc API nào?
- Nếu worker cũ tiếp tục chạy, cơ chế nào ngăn nó ghi đè?
- Trường hợp nào phải chọn rollforward thay vì resume hoặc rollback?

## 30. Rubric đánh giá

| Tiêu chí | Điểm | Bằng chứng đạt |
|---|---:|---|
| Phân loại trạng thái | 15 | Phân biệt rõ Completed, Unknown, Partial và Not started |
| Operation ledger | 15 | Có operation ID, attempt, state, lease và evidence |
| Reconciliation | 20 | Đối chiếu live state trước retry, không suy luận từ worker status |
| Idempotency | 15 | Retry dùng identity ổn định và không tạo side effect trùng |
| Invariant | 10 | Kiểm tra database, workload, traffic và security trước resume |
| Concurrency/fencing | 10 | Xử lý worker cũ và worker mới không ghi đồng thời |
| Verification | 10 | Đọc lại trạng thái sau thao tác và kiểm tra business outcome |
| Báo cáo | 5 | Quyết định, giới hạn và bằng chứng rõ ràng |
| **Tổng** | **100** | |

Một bài không đạt nếu chạy lại step Unknown mà không đối soát, hoặc đánh dấu workflow Completed khi còn side effect chưa xác định. Tốc độ hoàn thành không thay thế tính đúng đắn và khả năng giải thích.

## 31. Những lỗi thường gặp trong capstone

**Thấy worker chết nên cho rằng request chưa tới provider.** Request có thể đã được nhận hoặc commit. Cần truy vấn trạng thái đích.

**Chạy lại toàn bộ pipeline từ đầu.** Có thể tạo resource trùng, chạy migration lặp hoặc thay đổi traffic sai. Resume theo step và checkpoint.

**Tạo idempotency key mới cho mỗi lần retry.** Provider có thể xem mỗi key là một thao tác mới. Key phải đại diện cho operation logic.

**Dùng tên resource làm bằng chứng duy nhất.** Resource có thể thuộc release hoặc workflow khác. Kiểm tra operation ID, label, digest và revision.

**Đánh dấu Completed chỉ dựa vào response thành công.** Response có thể chưa phản ánh controller đã hội tụ hoặc traffic đã thực sự chuyển. Readback live state.

**Cộng thêm traffic weight mỗi lần chạy.** Resume lặp làm traffic vượt target. Đặt target tuyệt đối và dùng conditional update.

**Chạy lại backfill bằng phép cộng dồn.** Có thể cập nhật dữ liệu hai lần. Dùng transaction marker, unique key hoặc phép gán idempotent.

**Không ngăn worker cũ.** Hai worker có thể cùng thực hiện side effect. Dùng lease và fencing, đồng thời xác minh giới hạn của hệ thống đích.

**Cleanup resource ngay khi thấy workflow chưa hoàn tất.** Resource có thể đã được release khác sử dụng. Kiểm tra ownership và dependency trước khi xóa.

**Đánh dấu workflow Completed khi còn Unknown.** Trạng thái không rõ cần reconciliation hoặc escalation, không được che giấu.

## 32. Mở rộng: resume khi release đã bị thay thế

Trong lúc workflow bị ngắt, một release mới hơn có thể được tạo hoặc một operator có thể áp dụng hotfix. Resume workflow cũ lúc này có thể ghi đè trạng thái mới.

Trước khi tiếp tục, kiểm tra:

- Release ID hiện tại còn là mục tiêu hợp lệ không.
- Có deployment mới hơn đang sở hữu service không.
- Desired state trong Git có đổi revision không.
- Traffic policy có bị người khác thay đổi không.
- Database schema có tiến thêm version không.
- Incident commander có yêu cầu freeze hoặc cancel workflow cũ không.

Nếu release cũ đã bị supersede, không tiếp tục theo kế hoạch ban đầu một cách tự động. Có thể đánh dấu workflow Superseded, reconcile side effect đã xảy ra và xây dựng workflow mới dựa trên trạng thái hiện tại.

Không xóa ledger của workflow cũ. Nó là bằng chứng để biết những gì đã được áp dụng và giúp workflow mới tránh lặp side effect.

## 33. Mở rộng: resume khi một phần region đã hoàn tất

Với deployment multi-region, worker có thể bị ngắt sau khi region A hoàn tất nhưng trước khi region B bắt đầu.

Mỗi region cần có operation record và checkpoint riêng. Khi resume:

- Đọc release revision của từng region.
- Xác minh artifact/config và health tại từng region.
- Bỏ qua region đã hoàn tất.
- Reconcile region đang Unknown.
- Chỉ bắt đầu region chưa triển khai sau khi kiểm tra dependency và capacity.
- Kiểm tra traffic toàn cục và data replication trước khi mở rộng.
- Không chạy lại fan-out cho tất cả region nếu chỉ một region chưa hoàn tất.

Một release tổng thể chỉ được đánh dấu Completed khi mọi region bắt buộc đạt tiêu chí hoặc có exception được phê duyệt và ghi nhận.

## 34. Kết nối resume với rollback và rollforward

Resume tiếp tục cùng một workflow từ trạng thái đã xác minh. Rollback chuyển dịch vụ về release trước. Rollforward áp dụng một release mới để sửa trạng thái hiện tại. Reconciliation xác định side effect nào đã xảy ra. Compensation thực hiện hành động bù cho một side effect đã được xác nhận.

Các thao tác này có thể kết hợp nhưng không nên gộp thành một lệnh “rerun” duy nhất.

- Nếu step chưa áp dụng và vẫn phù hợp, retry.
- Nếu side effect đã hoàn tất, ghi nhận Completed và resume step tiếp theo.
- Nếu side effect đang chạy, theo dõi operation đó.
- Nếu một phần đã áp dụng, xác định ranh giới và tiếp tục có kiểm soát.
- Nếu trạng thái không rõ, giữ Unknown và đối soát.
- Nếu mục tiêu release không còn hợp lệ, dừng workflow cũ và lập kế hoạch mới.
- Nếu thay đổi đã gây lỗi, đánh giá rollback hoặc rollforward theo tương thích dữ liệu và dependency.
- Nếu cần đảo ngược side effect, thực hiện compensation riêng có audit.

## 35. Checklist hoàn tất capstone

Trước khi kết luận workflow đã resume an toàn, xác nhận:

- Workflow ID và release ID được xác định rõ.
- Worker cũ không còn quyền ghi hoặc đã bị fencing.
- Lease/generation hiện hành được kiểm tra trước side effect.
- Mọi step có side effect đều có operation ID.
- Ledger được lưu bền vững trước khi gọi hệ thống đích.
- Mọi step Unknown đã được đối soát.
- Không có retry mù cho thao tác có kết quả chưa xác định.
- Step Completed được skip khi resume.
- Retry chỉ dùng cho thao tác chưa áp dụng hoặc có idempotency.
- Database migration và batch checkpoint khớp dữ liệu thực tế.
- Workload revision và artifact digest đúng release.
- Traffic weight được đọc lại và đạt target tuyệt đối.
- Identity, network policy và config tương thích.
- Invariant được kiểm tra trước và sau resume.
- Compensation được quản lý như operation riêng.
- Health check và business verification đạt.
- Không còn operation Unknown chưa được giải thích.
- Evidence và quyết định được lưu trong báo cáo.

## 36. Kết nối mô phỏng với vận hành thực tế

Một workflow bị ngắt không nhất thiết thất bại hoàn toàn. Nó có thể đã thực hiện một số thay đổi, đang chờ hệ thống đích xử lý hoặc đã hoàn tất side effect nhưng chưa ghi checkpoint. Điều quan trọng là không nhầm trạng thái của worker với trạng thái của hệ thống.

Thiết kế đáng tin cậy lưu intent và kết quả bền vững, gán operation ID ổn định, kiểm tra lease/fencing, đối soát trạng thái thực tế và xác minh invariant trước khi tiếp tục. Các bước đã hoàn tất được bỏ qua; thao tác chưa áp dụng mới được retry; thao tác Unknown phải được reconcile; side effect cần đảo ngược được xử lý bằng compensation riêng.

Khi người trực có thể chỉ ra từng bước đã xảy ra điều gì, bằng chứng nằm ở đâu và vì sao quyết định resume an toàn, pipeline mới có khả năng phục hồi sau crash mà không tạo thêm rủi ro. Đó là tiêu chí hoàn thành capstone: không chỉ làm workflow chạy tiếp, mà chứng minh trạng thái production sau khi chạy lại là đúng và có thể kiểm chứng.

