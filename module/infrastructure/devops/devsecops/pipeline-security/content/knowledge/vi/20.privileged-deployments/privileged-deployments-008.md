# Tuần tự hóa thay đổi và tránh một bản triển khai cũ ghi đè bản mới

Nhiều pipeline có thể cùng yêu cầu triển khai một service trong thời gian ngắn. Một run bắt đầu trước nhưng build lâu hơn; run mới bắt đầu sau, hoàn tất nhanh và đưa phiên bản mới lên production; sau đó run cũ tiếp tục và ghi đè phiên bản mới bằng artifact lỗi thời. Tình huống tương tự xảy ra khi hai người cùng bấm deploy, một job retry sau timeout, một region xử lý chậm hoặc một rollback chạy đồng thời với release mới. Mỗi job riêng lẻ có thể báo thành công, nhưng trạng thái cuối cùng của môi trường lại không đúng với release mà tổ chức muốn giữ.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, triển khai đặc quyền cần có thứ tự và quyền cập nhật trạng thái được kiểm soát ở cấp service/environment. Không dựa vào thời điểm job bắt đầu, thứ tự message đến hoặc việc hủy workflow để đảm bảo thứ tự. Cần định nghĩa chính sách xử lý release cạnh tranh, cấp revision tăng dần hoặc fencing token, khóa/queue theo target, kiểm tra trạng thái mong đợi trước khi ghi và xác minh digest thực tế sau triển khai. Rollback cũng phải được biểu diễn như một thay đổi mới có chủ đích, để một run cũ không thể ghi đè quyết định mới hơn.

## 1. Vì sao triển khai có thể chạy đua?

Pipeline bất đồng bộ có nhiều điểm mà thứ tự thực thi khác với thứ tự yêu cầu:

- Run A được tạo trước nhưng build, scan hoặc chờ approval lâu hơn run B.
- Hai workflow khác nhau cùng deploy một service: release pipeline và hotfix pipeline.
- Người vận hành retry job sau timeout trong khi job cũ vẫn đang chạy.
- CI control plane báo cancel nhưng tiến trình trên runner hoặc API deploy chưa dừng.
- Một region hoàn tất rollout chậm và nhận lại lệnh cập nhật cũ.
- Deployment controller retry một request đã hết hiệu lực.
- Rollback được khởi động khi release mới đang rollout.
- Hai nhóm cùng cập nhật manifest hoặc desired state mà không có cơ chế compare-and-swap.
- Một automation khác sửa tag hoặc configuration sau khi pipeline đã kiểm tra.

Ví dụ: run A tạo artifact digest A từ commit cũ. Run B tạo digest B từ commit mới và deploy thành công. Nếu A vẫn có credential và gọi API deploy sau B, production có thể quay về digest A dù run B đã báo thành công. Đây là lỗi ordering và concurrency, không nhất thiết là lỗi build.

## 2. Phân biệt thứ tự yêu cầu, thứ tự build và thứ tự triển khai

Ba thứ tự này không giống nhau:

| Thứ tự | Ý nghĩa | Không thể suy ra |
|---|---|---|
| Request order | Thứ tự release/deploy được yêu cầu hoặc chấp thuận | Run nào sẽ hoàn tất trước |
| Build completion order | Thứ tự các artifact hoàn tất build/scan | Artifact nào mới hơn về mặt nghiệp vụ |
| Deployment commit order | Thứ tự thay đổi được ghi vào môi trường đích | Chỉ dựa trên thời điểm job bắt đầu |

Pipeline phải chọn thứ tự có thẩm quyền cho từng target. Thường dùng release sequence hoặc deployment generation do control plane cấp khi request được chấp nhận. Không dùng timestamp từ runner làm thứ tự duy nhất vì clock có thể lệch và job cũ có thể tiếp tục sau khi job mới hoàn tất.

Một commit SHA cũng không tự tạo ra thứ tự. Commit mới hơn theo lịch sử Git có thể không phải release được phép triển khai; hotfix hoặc rollback có thể chọn một commit cũ hơn nhưng là quyết định có chủ đích. Vì vậy, cần tách thứ tự release khỏi thứ tự commit.

## 3. Định nghĩa target và phạm vi tuần tự hóa

Khóa tuần tự hóa phải đại diện đúng tài nguyên có thể bị hai thay đổi cạnh tranh. Tùy hệ thống, target có thể là:

- Service + environment.
- Application + cluster + namespace.
- Infrastructure workspace/account/region.
- Database/schema.
- Package channel hoặc release alias.
- Một nhóm resource cần được cập nhật nguyên tử.

Nếu khóa quá rộng, các service độc lập phải chờ nhau và giảm throughput. Nếu khóa quá hẹp, hai pipeline vẫn có thể xung đột trên tài nguyên dùng chung. Ví dụ, hai deployment của các service khác nhau có thể cùng sửa một shared ingress hoặc database schema; chỉ khóa theo service là chưa đủ.

Ghi rõ phạm vi trong deployment policy. Một deployment request cần chứa target ID ổn định, environment, resource group và operation type. Không lấy tên hiển thị tùy ý từ input để tạo lock key; resolve về resource ID đã được allowlist.

## 4. Chọn chính sách khi có nhiều release cùng chờ

Không có một chính sách ordering phù hợp cho mọi hệ thống. Chọn rõ một trong các kiểu sau hoặc kết hợp theo service:

| Chính sách | Cách hoạt động | Khi phù hợp | Rủi ro cần xử lý |
|---|---|---|---|
| FIFO | Xử lý theo thứ tự request được chấp nhận | Migration hoặc thay đổi cần áp dụng tuần tự | Release cũ có thể deploy dù đã lỗi thời |
| Latest-wins | Chỉ request mới nhất còn hiệu lực được tiếp tục | Service stateless, release thường xuyên | Phải hủy/đánh dấu stale các request trước |
| Explicit promotion | Chỉ release được approver chọn mới được deploy | Production có approval chặt | Approval phải gắn digest và generation |
| Priority queue | Incident/hotfix có ưu tiên được xử lý trước | Vận hành có mức khẩn cấp khác nhau | Cần kiểm soát quyền đặt priority và tránh starvation |
| Serialized stages | Mỗi target chỉ có một operation active | Database, infrastructure hoặc rollout phức tạp | Cần lease recovery và xử lý job treo |

Không để hành vi ngầm quyết định chính sách. Ví dụ, queue FIFO vẫn có thể triển khai artifact cũ sau khi release mới được phê duyệt. Nếu tổ chức chọn FIFO, cần cho phép hủy hoặc supersede request cũ trước khi bắt đầu side effect. Nếu chọn latest-wins, cần định nghĩa “mới nhất” theo release generation hoặc approval sequence, không phải timestamp runner.

## 5. Cấp generation hoặc sequence tăng dần

Khi một request hợp lệ được chấp nhận cho target, control plane có thể cấp một generation tăng dần:

- Generation 41: release A.
- Generation 42: release B.
- Generation 43: hotfix C.

Mọi bước triển khai phải mang generation cùng artifact digest và request ID. Resource controller chỉ chấp nhận thay đổi có generation lớn hơn generation hiện tại, hoặc đúng generation đang được tiếp tục theo operation đã đăng ký.

Generation nên được cấp từ storage/control plane có atomic increment hoặc sequence đáng tin cậy. Không để runner tự chọn số hoặc tự tăng biến local. Cần lưu quan hệ giữa generation, release, digest, target và approval để kiểm toán.

Generation là thứ tự của ý định triển khai. Nó không có nghĩa version sản phẩm phải tăng theo cùng số. Một rollback có thể đưa artifact cũ trở lại nhưng vẫn nhận generation mới hơn vì đó là quyết định mới.

## 6. Từ chối run cũ bằng stale-run check

Trước khi bắt đầu side effect, deployment worker phải xác minh request vẫn là request được phép thực hiện:

1. Đọc generation hiện tại hoặc generation được cấp cho request.
2. Đọc desired release/digest của target.
3. Kiểm tra request chưa bị cancel, supersede, expire hoặc revoke.
4. Xác minh approval còn hiệu lực và gắn đúng digest/target.
5. Kiểm tra generation của request vẫn được phép theo policy.
6. Chỉ sau đó mới thực hiện thao tác cập nhật.

Không chỉ kiểm tra một lần khi job bắt đầu. Job có thể chờ approval, tải artifact, chạy migration hoặc chờ capacity trong thời gian dài. Kiểm tra lại ngay trước side effect và ở các bước commit quan trọng.

Stale-run check cần được enforce tại deployment controller hoặc resource API có thẩm quyền. Một câu lệnh shell kiểm tra generation rồi gọi API sau đó vẫn có race: request mới có thể được chấp nhận giữa hai bước. Dùng conditional update/compare-and-swap để kiểm tra và ghi trong cùng một thao tác nguyên tử.

## 7. Compare-and-swap và optimistic concurrency

Compare-and-swap (CAS) cho phép cập nhật chỉ khi trạng thái hiện tại vẫn khớp với giá trị mà worker đã đọc. Ví dụ:

~~~text
read target:
  current_generation = 42
  current_digest = sha256:OLD

request:
  expected_generation = 42
  new_generation = 43
  new_digest = sha256:NEW

atomic update:
  set generation = 43, digest = sha256:NEW
  only if current_generation == 42

if update count == 0:
  reject as conflict and reconcile
~~~

Nếu một request khác đã cập nhật generation lên 44, CAS của request 43 thất bại và không ghi đè trạng thái mới. Worker cần đọc lại desired/actual state, xác định request đã stale hay cần rebase theo policy. Không retry CAS vô hạn với cùng dữ liệu cũ.

Với API hỗ trợ ETag/resourceVersion, dùng điều kiện If-Match hoặc resource version tương ứng. Với database, dùng transaction và điều kiện update theo version. CAS chỉ bảo vệ được trạng thái mà hệ thống đích thực sự kiểm tra; nếu deploy tool bỏ qua generation và gọi API khác trực tiếp, ranh giới vẫn bị phá vỡ.

## 8. Lock, lease và fencing token

Một lựa chọn khác là chỉ cho một operation active trên target. Lock cần được quản lý tập trung, có owner, expiry và cơ chế phục hồi:

- Acquire lock theo target ID.
- Ghi request ID, worker identity và lease expiry.
- Heartbeat khi operation còn hoạt động.
- Gia hạn lease có điều kiện theo owner/token.
- Release lock khi hoàn tất hoặc hủy.
- Nếu lease hết hạn, worker mới có thể tiếp quản sau khi kiểm tra trạng thái đích.

Lock đơn thuần không đủ. Worker cũ có thể bị pause, mất kết nối, lease hết hạn, rồi tiếp tục chạy sau khi worker mới đã acquire lock. Dùng fencing token tăng dần: mỗi lần cấp lease mới, hệ thống tạo token lớn hơn; resource API từ chối lệnh mang token cũ.

Ví dụ:

- Worker A nhận fencing token 120.
- Lease A hết hạn; worker B nhận token 121.
- B cập nhật target với token 121.
- A thức dậy và gửi lệnh với token 120; target từ chối.

Nếu hệ thống đích không hỗ trợ fencing, dùng deployment controller duy nhất làm điểm ghi hoặc cơ chế CAS tại lớp có thẩm quyền. Không dựa vào lock file trong runner hoặc biến pipeline vì chúng không điều phối đáng tin cậy giữa host khác nhau.

## 9. Queue và deployment controller làm điểm ghi duy nhất

Với nhiều producer, mô hình an toàn thường là các pipeline gửi request tới một deployment controller có quyền quyết định thứ tự. Controller:

- Xác thực producer, request và artifact evidence.
- Xác định target và policy.
- Cấp generation hoặc queue position.
- Deduplicate theo request/idempotency key.
- Chọn request tiếp theo theo chính sách.
- Kiểm tra approval và freshness trước khi thực thi.
- Gọi deploy adapter bằng identity giới hạn.
- Đối chiếu actual state và ghi kết quả.

Producer không nên có credential trực tiếp để ghi production nếu mọi thay đổi cần qua controller. Nếu nhiều pipeline vẫn có quyền gọi resource API trực tiếp, queue không thể bảo đảm tuần tự hóa toàn cục.

Controller phải có availability và recovery plan. Nếu controller ngừng hoạt động, request nên chờ hoặc chuyển sang quy trình break-glass được kiểm soát; không để mọi team tự bỏ qua nó bằng credential riêng.

## 10. Không nhầm concurrency limit của CI với khóa tài nguyên

Một số CI platform hỗ trợ concurrency group hoặc resource group để chỉ cho một job cùng nhóm chạy tại một thời điểm. Đây là lớp hữu ích, nhưng cần hiểu đúng phạm vi:

- Group key có thể chỉ có hiệu lực trong một repository/project.
- Hủy job cũ không chứng minh tiến trình cũ hoặc side effect đã dừng.
- Job có thể tiếp tục ở hệ thống ngoài CI sau khi runner mất kết nối.
- Pipeline khác hoặc người vận hành có thể gọi deployment API ngoài group.
- Queue semantics có thể giữ job cũ và triển khai nó sau job mới nếu cấu hình không đúng.
- Concurrency group không tự xác minh digest, approval hoặc generation.

Dùng concurrency group để giảm cạnh tranh trong cùng pipeline, kết hợp với CAS/fencing hoặc controller tại resource đích để enforce ordering. Đừng coi tên group là security boundary.

## 11. Kiểm tra lại sau thời gian chờ approval

Một release có thể chờ approver nhiều giờ. Trong thời gian đó:

- Release mới hơn được tạo.
- Digest được quarantine hoặc thu hồi.
- Approval bị revoke/hết hạn.
- Policy thay đổi.
- Environment đang có incident hoặc freeze window.
- Target đã được cập nhật bởi hotfix.

Sau khi approval được cấp, kiểm tra lại request generation, digest, policy version, target state và trạng thái incident ngay trước khi deploy. Nếu request đã stale, không tự động dùng approval cũ cho request mới. Yêu cầu approver xem xét release/digest mới theo quy trình.

Approval nên gắn với release ID, digest, environment và operation. Không gắn chỉ với branch hoặc version string mutable.

## 12. Artifact phải bất biến trong suốt quá trình chờ

Tuần tự hóa không có ích nếu artifact thay đổi sau khi được xác minh. Request cần giữ:

- Artifact digest cuối cùng.
- Provenance subject digest và signer identity.
- Source commit và workflow revision.
- SBOM/scan evidence gắn với digest.
- Approval ID và policy version.
- Release generation và target.

Khi worker bắt đầu, tải artifact theo digest và xác minh lại. Nếu registry tag đã chuyển sang digest khác, không được tự động theo tag mới. Nếu artifact bị quarantine hoặc signature bị revoke, dừng request ngay cả khi generation vẫn là mới nhất.

Nếu promotion copy artifact sang registry khác, so sánh digest nguồn/đích. Nếu repack làm digest đổi, tạo evidence và approval phù hợp cho artifact mới.

## 13. Rollback là một request mới có generation mới

Rollback thường bị hiểu nhầm là “chạy lại deploy của release trước”. Cách đó có thể tạo race với release mới:

1. Release 50 đang chạy.
2. Incident operator yêu cầu rollback về artifact của release 47.
3. Pipeline release 51 đã được tạo và đang chờ.
4. Rollback hoàn tất.
5. Release 50 hoặc 51 tiếp tục và ghi đè rollback ngoài ý muốn.

Mô hình an toàn:

- Tạo rollback request có ID, actor, incident/change reference và lý do.
- Xác minh artifact đích vẫn được phép sử dụng: digest, provenance, signature, vulnerability policy và compatibility.
- Cấp generation mới cho rollback; không tái sử dụng generation của release cũ.
- Đưa rollback vào cùng queue/ordering policy với deploy thông thường.
- Định nghĩa request release đang chờ sẽ bị cancel, pause hay tiếp tục sau rollback.
- Gắn approval với digest rollback và target.
- Sau khi hoàn tất, kiểm tra actual digest và ghi trạng thái mong muốn mới.

Rollback về artifact cũ hơn vẫn là ý định mới hơn về thứ tự điều khiển. Nếu không biểu diễn như vậy, hệ thống có thể coi rollback là request cũ và từ chối sai, hoặc để một run cũ ghi đè quyết định rollback.

## 14. Xử lý hotfix và ưu tiên khẩn cấp

Hotfix có thể cần vượt qua release đang chờ. Cần có quy tắc priority rõ:

- Ai có quyền đánh dấu request khẩn cấp?
- Cần incident/change ID nào?
- Request đang chạy có thể dừng an toàn ở checkpoint nào?
- Migration hoặc side effect không thể hủy được xử lý ra sao?
- Request cũ nào bị supersede và request nào cần rebase?
- Ai phê duyệt artifact/digest và target?
- Sau hotfix, release queue được tiếp tục hay phải đánh giá lại?

Không chỉ đặt priority cao hơn trong CI rồi hy vọng runner dừng job cũ. Controller cần cập nhật desired generation và fencing để mọi worker cũ không thể ghi sau hotfix. Hotfix vẫn phải qua kiểm tra provenance, security gate và credential policy phù hợp; quy trình khẩn cấp cần audit hậu kiểm.

## 15. Nhiều bước rollout và nhiều region

Một release có thể triển khai theo canary, staging, production hoặc nhiều region. Cần quyết định generation áp dụng cho toàn bộ rollout hay từng target riêng.

- Nếu mỗi region là target độc lập, dùng generation/lock theo region và theo dõi trạng thái riêng.
- Nếu rollout phải nhất quán toàn cầu, có controller điều phối phase và chỉ mở phase sau khi điều kiện trước đạt.
- Không để region chậm nhận request cũ sau khi region khác đã nhận generation mới.
- Khi dừng rollout, đánh dấu generation bị pause/supersede để worker còn lại không tiếp tục.
- Khi rollback một phần, ghi rõ region nào đang ở digest nào và desired state tiếp theo.
- Kiểm tra actual digest trên từng instance, không chỉ trạng thái của pipeline tổng.

Với hệ thống có eventual consistency, controller cần reconciliation loop và thời hạn hội tụ. Một lần API trả success không chứng minh tất cả replica đã cập nhật.

## 16. Database migration và hạ tầng cần ordering riêng

Migration database, Terraform apply hoặc thay đổi IAM/network có thể không an toàn khi chạy đồng thời:

- Hai migration có thể cùng sửa schema hoặc khóa bảng.
- Một plan được tạo trên state cũ có thể apply sau plan mới.
- Hai Terraform pipeline có thể cùng cập nhật một backend state.
- Thay đổi IAM có thể làm mất quyền của pipeline đang thực thi.
- Một migration cũ có thể phá tương thích với ứng dụng mới.

Sử dụng backend state lock, transaction hoặc migration lock theo database/schema. Gắn plan/migration với source revision, state version, target và approval. Trước apply, kiểm tra state version/drift và từ chối plan đã stale. Với thay đổi nhiều bước, dùng expand-and-contract và checkpoint; không giả định rollback ứng dụng sẽ đảo ngược migration dữ liệu.

Lock của Terraform bảo vệ state operation trong phạm vi backend, nhưng không thay thế kiểm tra release ordering hoặc approval của ứng dụng. Tương tự, database migration lock không khóa deployment workload nếu chúng được điều khiển bởi pipeline khác.

## 17. Ví dụ policy chống stale deployment

Pseudocode sau mô tả quyết định ở controller. Tên field và API cần ánh xạ theo hệ thống thực tế.

~~~text
accept_deployment(request):
  verify_producer_and_artifact(request)
  verify_approval_and_security_evidence(request)
  target = resolve_approved_target(request.target)
  generation = allocate_next_generation_atomically(target)
  persist_request(request.id, target, generation, request.digest)
  enqueue(target, request.id, generation)

execute_next(target):
  item = claim_next_queue_item_atomically(target)
  acquire_lease_and_fencing_token(target)
  current = read_target_state(target)

  if item.cancelled or item.superseded:
      mark_not_deployed(item)
      return

  if item.generation < current.desired_generation:
      mark_stale(item)
      return

  revalidate_digest_approval_policy(item)
  conditional_apply(
      target,
      expected_generation=current.generation,
      new_generation=item.generation,
      digest=item.digest,
      fencing_token=item.fencing_token
  )
  verify_actual_digest(target, item.digest)
  record_result(item, target)
~~~

Controller phải bảo đảm cấp generation, claim queue và cập nhật trạng thái có tính atomic. Nếu conditional apply thất bại, đọc lại trạng thái và phân loại conflict/stale; không lặp lại lệnh cũ vô hạn.

## 18. Ví dụ CI concurrency và giới hạn của nó

Ví dụ YAML minh họa dùng concurrency group theo service/environment để giảm hai workflow trong cùng repository chạy song song:

~~~yaml
concurrency:
  group: deploy-service-api-production
  cancel-in-progress: false

jobs:
  deploy:
    environment: production
    steps:
      - name: Verify release generation and digest
        run: /opt/trusted-deploy/bin/verify-release
      - name: Apply only if generation is current
        run: /opt/trusted-deploy/bin/deploy-with-fencing
~~~

Đây chỉ là ví dụ cấu trúc. Semantics của queue/cancel phụ thuộc CI provider. Group phải được chuẩn hóa theo target và không được nhận giá trị tùy ý. Script deploy vẫn phải kiểm tra generation/fencing tại hệ thống đích. Nếu pipeline khác hoặc operator có thể gọi API trực tiếp, concurrency group của repository không thể ngăn họ.

## 19. Khi job bị hủy hoặc timeout

Hủy workflow là tín hiệu điều khiển, không phải bằng chứng side effect đã dừng. Khi cancel:

1. Đánh dấu request không còn được phép bắt đầu side effect mới.
2. Thu hồi hoặc chặn credential/session nếu phù hợp.
3. Kiểm tra deployment operation đã gửi tới hệ thống đích có hoàn tất không.
4. Đối soát desired/actual digest và resource version.
5. Nếu operation một phần, tiếp tục reconcile hoặc tạo compensation theo policy.
6. Giải phóng lease chỉ sau khi worker cũ không còn quyền ghi; dùng fencing token để chặn lệnh đến muộn.
7. Ghi trạng thái cuối: cancelled-before-apply, cancelled-after-apply, partial hoặc unknown.

Không đánh dấu cancel thành công chỉ vì CI UI hiển thị cancelled. Một API deploy có thể tiếp tục chạy sau khi runner đã thoát.

## 20. Quan sát và audit thứ tự triển khai

Mỗi deployment event nên ghi:

- Target ID và environment.
- Request/release ID, operation type và priority.
- Generation/sequence và queue position.
- Source commit, workflow revision, run/attempt.
- Artifact digest, provenance, signer và security gate decision.
- Approval/change/incident ID và thời điểm.
- Lock/lease owner và fencing token reference.
- Expected previous generation/digest.
- Actual generation/digest sau thao tác.
- Conflict, stale rejection, retry, cancel hoặc supersede reason.
- Deployment controller/worker identity và resource operation ID.
- Rollout/rollback status trên từng region hoặc instance.

Dùng correlation ID để nối log giữa CI, controller, registry và runtime, nhưng giữ request ID và run ID riêng. Audit store nên độc lập với runner và không chứa credential thô. Có thể tạo alert khi actual generation lùi, digest không khớp desired state hoặc một stale request cố ghi target.

## 21. Kiểm thử race condition và stale run

Kiểm thử bằng môi trường sandbox với hai hoặc nhiều release cạnh tranh:

- Run A bắt đầu trước nhưng hoàn tất build sau run B.
- A chờ approval trong khi B được approve và deploy.
- A timeout sau khi gửi API nhưng trước khi ghi kết quả.
- A bị cancel nhưng worker cũ tiếp tục chạy.
- Lease A hết hạn, B nhận fencing token mới, sau đó A thức dậy.
- Rollback được yêu cầu khi release mới đang rollout.
- Hotfix có priority cao hơn release đang chờ.
- Hai pipeline cùng cập nhật một shared resource.
- Terraform plan hoặc migration được tạo từ state cũ rồi apply sau thay đổi mới.
- Region chậm nhận request sau khi generation mới đã được áp dụng.

Kết quả mong đợi:

- Request stale bị từ chối ở lớp có thẩm quyền.
- Worker cũ không thể ghi bằng fencing token cũ.
- CAS conflict không làm mất thay đổi mới.
- Rollback/hotfix có generation và approval riêng.
- Desired và actual state có thể reconcile sau timeout/cancel.
- Mọi conflict, stale rejection và partial operation đều có audit record.

## 22. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho mọi run deploy ngay khi build xong | Run cũ có thể hoàn tất sau và ghi đè | Queue/ordering policy và stale-run check |
| Dùng timestamp runner làm thứ tự | Clock drift và job dài làm sai ordering | Generation do control plane cấp |
| Chỉ dùng CI concurrency group | Pipeline khác vẫn có thể ghi target | Enforce CAS/fencing tại controller/resource |
| Hủy job cũ nhưng không revoke quyền | Worker/API cũ có thể tiếp tục side effect | Credential ngắn hạn, fencing và reconciliation |
| Lock không có lease | Worker chết làm target bị khóa vô hạn | Lease, heartbeat và recovery |
| Lock không có fencing | Worker cũ ghi sau khi lock mới được cấp | Fencing token được target kiểm tra |
| Retry lệnh deploy không đối soát | Tạo operation trùng hoặc ghi đè | Idempotency key và đọc actual state |
| Rollback chạy ngoài queue | Release mới có thể ghi đè rollback | Rollback là request mới có generation |
| Approval chỉ gắn branch/version | Artifact hoặc target có thể đổi | Approval gắn digest, target và generation |
| Apply plan/migration cũ | State/schema bị ghi đè hoặc hỏng | Lock và kiểm tra state version/drift |

## 23. Checklist tuần tự hóa triển khai

- [ ] Xác định target và phạm vi resource cần tuần tự hóa.
- [ ] Chọn chính sách FIFO, latest-wins, explicit promotion hoặc priority queue.
- [ ] Cấp generation/sequence tăng dần từ control plane có tính atomic.
- [ ] Request chứa release ID, target, digest, approval và generation.
- [ ] Consumer deduplicate request và lưu trạng thái bền vững.
- [ ] Có queue/controller hoặc cơ chế single-writer cho target.
- [ ] Lock có lease/heartbeat và fencing token được hệ thống đích kiểm tra.
- [ ] CAS/conditional update bảo vệ trạng thái hiện tại khỏi request stale.
- [ ] Revalidate generation, digest, approval và policy ngay trước side effect.
- [ ] Cancel/timeout được đối soát với operation thực tế; không giả định process đã dừng.
- [ ] Rollback/hotfix là request mới với ordering và approval riêng.
- [ ] Artifact và provenance được ràng buộc bằng digest bất biến.
- [ ] Migration/IaC có lock/state version và kế hoạch xử lý stale plan.
- [ ] Multi-region rollout theo dõi generation và actual digest từng target.
- [ ] Audit ghi expected/actual generation, digest, actor, request và conflict.
- [ ] Đã kiểm thử run cũ hoàn tất muộn, worker cũ thức dậy và rollback cạnh tranh.

## Kết luận

Tuần tự hóa triển khai cần được enforce ở cấp target, nơi có thể ngăn một worker cũ ghi sau một thay đổi mới. Hãy chọn chính sách ordering rõ ràng, cấp generation tăng dần, dùng queue/controller hoặc single-writer, kết hợp CAS và fencing token. Kiểm tra lại request, digest, approval và policy ngay trước side effect; đối soát actual state sau timeout hoặc cancel. Rollback và hotfix phải là request mới có generation riêng để chúng không bị nhầm với release cũ. Khi CI concurrency, deployment controller và resource API cùng thực thi quy tắc ordering, một run hoàn tất muộn không thể âm thầm ghi đè release mới hơn.
