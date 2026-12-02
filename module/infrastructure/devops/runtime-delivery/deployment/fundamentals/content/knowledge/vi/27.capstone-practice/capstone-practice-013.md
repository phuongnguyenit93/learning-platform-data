# Lập báo cáo triển khai có bằng chứng, quyết định và phần việc bàn giao

Một lần triển khai chỉ thực sự khép lại khi nhóm có thể trả lời rõ: đã thay đổi điều gì, thực tế đã thực hiện những bước nào, hệ thống hiện ở trạng thái nào, dựa vào bằng chứng gì để quyết định tiếp tục hoặc dừng, và ai chịu trách nhiệm cho phần việc còn lại. Log của pipeline, dashboard và ticket thường nằm ở nhiều nơi. Nếu không tổng hợp chúng thành một báo cáo có cấu trúc, người trực ca sau hoặc nhóm hỗ trợ có thể phải tự dựng lại sự kiện, hiểu nhầm trạng thái release hoặc bỏ sót một việc cần theo dõi.

Bài thực hành này hướng dẫn lập báo cáo sau triển khai (deployment report) có thể truy vết từ yêu cầu thay đổi đến artifact, môi trường, thao tác, kết quả kiểm tra và quyết định vận hành. Báo cáo phải phân biệt kế hoạch với kết quả thực tế, số liệu với nhận định, việc đã hoàn tất với việc còn mở. Nó cũng phải tạo ra một bản bàn giao đủ rõ để người tiếp nhận biết việc gì cần làm, mức độ ưu tiên, thời hạn, điều kiện hoàn thành và nơi tìm bằng chứng.

## 1. Mục tiêu thực hành

Sau khi hoàn thành, người học có thể:

- Tổng hợp thông tin của một release từ change ticket, source, pipeline, registry và nền tảng đích.
- Ghi chính xác release identity gồm commit, artifact digest, config revision và môi trường.
- Dựng timeline theo thứ tự thực tế, bao gồm thao tác, trạng thái và quyết định.
- Đính kèm bằng chứng có nguồn, thời điểm, phạm vi và liên kết truy xuất.
- So sánh kế hoạch với thực tế và giải thích sai khác.
- Báo cáo kết quả rollout, health check, smoke test, metric và xác minh nghiệp vụ.
- Ghi lại quyết định promote, hold, rollback, forward-fix hoặc chấp nhận rủi ro cùng căn cứ.
- Phân loại lỗi, incident, tác động còn lại và giới hạn chưa xác minh.
- Tạo danh sách việc bàn giao có owner, priority, due date và acceptance criteria.
- Đóng báo cáo khi đủ điều kiện, không đánh dấu thành công chỉ vì pipeline kết thúc.

## 2. Tình huống capstone

Nhóm vận hành phát hành dịch vụ `inventory-api` phiên bản `3.6.0` lên production. Release thay đổi cách xử lý reservation và bổ sung một trường optional vào response. Quy trình dự kiến gồm kiểm tra artifact, xác minh migration additive, triển khai canary 10%, quan sát guardrail, mở rộng traffic và chạy smoke test.

Trong lần thực hành, người học nhận một tập dữ liệu mô phỏng gồm:

- Change ticket và phạm vi đã phê duyệt.
- Source commit, pipeline run và artifact digest.
- Config revision của staging và production.
- Timeline các bước thực hiện.
- Kết quả rollout và trạng thái replica.
- Snapshot metric trước/sau và sample count.
- Smoke test, business verification và migration check.
- Một sai khác so với kế hoạch: bước mở rộng traffic bị trì hoãn vì queue lag tăng.
- Một việc còn mở: theo dõi đối soát reservation trong chu kỳ tiếp theo.

Nhiệm vụ là lập báo cáo phản ánh đúng các dữ kiện được cung cấp. Các giá trị trong ví dụ minh họa dưới đây không phải dữ liệu thật của một hệ thống. Khi làm bài, thay bằng evidence thực tế của môi trường lab. Không tự tạo digest, approval, kết quả test hoặc metric để lấp chỗ trống.

## 3. Báo cáo triển khai khác gì kế hoạch và log?

Ba loại tài liệu có vai trò khác nhau:

| Tài liệu | Trả lời câu hỏi | Nội dung chính |
|---|---|---|
| Deployment plan/change ticket | Dự định thay đổi gì và được phép làm gì? | Phạm vi, rủi ro, owner, lịch, bước, tiêu chí, phục hồi |
| Pipeline log/telemetry | Công cụ đã ghi nhận điều gì? | Output lệnh, trạng thái operation, event, metric, trace |
| Deployment report | Thực tế đã xảy ra và hiện cần quyết định gì? | Kết quả, bằng chứng, sai khác, quyết định, tác động còn lại, bàn giao |

Báo cáo sử dụng plan làm mốc đối chiếu và log/telemetry làm nguồn bằng chứng. Nó không sao chép toàn bộ log. Thay vào đó, báo cáo chọn những dữ kiện cần thiết, tóm tắt ý nghĩa và trỏ đến nguồn gốc để người đọc có thể kiểm tra lại.

Kế hoạch có thể nói “mở rộng lên 50% sau 10 phút”. Báo cáo cần nói “đã giữ canary ở 10% thêm 18 phút vì queue lag vượt ngưỡng cảnh báo; sau khi consumer throughput phục hồi và verifier xác nhận backlog giảm, release owner cho phép mở rộng lên 50%”. Phần sau ghi nhận điều đã xảy ra và lý do của quyết định.

## 4. Nguyên tắc của một báo cáo có thể kiểm chứng

Một báo cáo tốt tuân theo các nguyên tắc:

1. **Có định danh:** mọi kết quả gắn với change ID, release ID, service, environment và artifact.
2. **Có nguồn:** mỗi kết luận quan trọng có evidence reference.
3. **Có thời điểm:** ghi timestamp và timezone, phân biệt thời gian xảy ra với thời gian ghi nhận nếu cần.
4. **Có phạm vi:** nêu rõ cohort, region, namespace, replica hoặc nhóm giao dịch được kiểm tra.
5. **Có trạng thái:** phân biệt passed, failed, skipped, blocked, unknown và not applicable.
6. **Có người chịu trách nhiệm:** quyết định và việc còn mở có owner cụ thể.
7. **Có giới hạn:** nêu rõ dữ liệu thiếu, thời gian quan sát chưa đủ hoặc phạm vi chưa kiểm tra.
8. **Có thể bàn giao:** người tiếp nhận biết bước tiếp theo và tiêu chí hoàn thành.

Không biến nhận định thành sự thật đã xác minh. Ví dụ “không có lỗi” khác với “không thấy lỗi trong 15 phút quan sát với 2.400 request; queue reconciliation của ca đêm chưa chạy”. Cách ghi thứ hai phản ánh cả bằng chứng lẫn giới hạn.

## 5. Định danh release và môi trường

Phần đầu báo cáo phải nhận diện chính xác lần triển khai. Các trường nên có:

- Change ID/ticket và release ID.
- Service, owner và phiên bản.
- Environment, cluster/region, namespace hoặc account.
- Source repository và commit SHA.
- Pipeline/workflow run ID.
- Artifact name, tag và digest.
- Config/manifest revision.
- Migration version nếu có.
- Người thực hiện, verifier và release decision owner.
- Thời gian bắt đầu/kết thúc thực tế.

Tag không thay thế digest. Nếu dùng container image, ghi image reference theo digest và đối chiếu với runtime imageID. Nếu dùng package hoặc VM image, ghi checksum hoặc định danh bất biến tương đương.

Cấu hình staging và production có thể khác nhau. Báo cáo phải ghi config revision ở từng môi trường và nêu các khác biệt có ý nghĩa. Không ghi secret value, token, private key hoặc connection string; chỉ ghi tên tham chiếu và phiên bản secret theo quy tắc của tổ chức.

## 6. Tóm tắt điều hành và trạng thái cuối

Người quản lý, service owner hoặc người trực tiếp nhận bàn giao cần hiểu tình trạng trong vài dòng. Tóm tắt nên gồm:

- Thay đổi nào đã triển khai và ở đâu.
- Artifact/digest nào đang chạy.
- Kết quả chính: rollout, health, test và metric.
- Quyết định cuối: completed, completed with follow-up, rolled back, partially applied, failed hoặc needs reconciliation.
- Tác động người dùng hoặc nghiệp vụ đã biết.
- Việc còn mở quan trọng nhất và owner.

Không dùng một nhãn “success” cho mọi trường hợp. Ví dụ, rollout có thể thành công nhưng business reconciliation chưa hoàn tất. Khi đó, trạng thái có thể là “deployed; observation pending” hoặc “completed with follow-up” theo state model của tổ chức.

Tóm tắt không thay thế chi tiết. Mọi tuyên bố quan trọng trong phần này phải được giải thích ở phần kết quả và liên kết đến bằng chứng.

## 7. Phạm vi và nội dung thay đổi thực tế

Ghi rõ:

- Thành phần dự kiến thay đổi.
- Thành phần thực tế đã thay đổi.
- Phần nằm ngoài phạm vi.
- Nhóm người dùng/tenant/region chịu tác động.
- Hành vi hoặc contract đã thay đổi.
- Migration, config, routing, permission hoặc dependency liên quan.
- Thành phần nào không được triển khai dù có trong kế hoạch.

Nếu phạm vi thực tế khác ticket, giải thích lý do và chỉ rõ quyết định phê duyệt hoặc incident record liên quan. Không âm thầm mở rộng phạm vi trong báo cáo. Nếu một bước dự kiến đã bỏ qua, ghi skipped và lý do; không để nó trông như đã hoàn thành.

## 8. Timeline thực tế

Timeline là xương sống của báo cáo. Ghi các mốc quan trọng theo thời gian, không chỉ liệt kê các bước theo thứ tự trong kế hoạch.

Các mốc thường gồm:
- Change approved và release window opened.
- Pre-deployment checks completed.
- Artifact pulled/verified.
- Migration started/completed.
- Deployment request submitted/accepted.
- Rollout started và từng nấc traffic.
- Alert hoặc deviation phát sinh.
- Hold/continue/promote/rollback decision.
- Smoke test và business verification.
- Observation window completed.
- Release closed và handoff accepted.

Mỗi dòng nên có timestamp, actor, hành động, target, kết quả và evidence reference. Dùng timezone thống nhất, tốt nhất là UTC hoặc timezone chuẩn của tổ chức; nếu dùng giờ địa phương, ghi rõ offset.

| Thời điểm | Actor | Hành động | Kết quả | Evidence |
|---|---|---|---|---|
| 09:00 +07:00 | Release owner | Mở cửa sổ triển khai | Bắt đầu theo ticket | E-01 |
| 09:04 +07:00 | Pipeline run | Xác minh artifact | Digest khớp release record | E-02 |
| 09:10 +07:00 | Platform on-call | Triển khai canary 10% | Replica Ready | E-03 |
| 09:16 +07:00 | Observer | Phát hiện queue lag tăng | Giữ traffic ở 10% | E-04 |
| 09:38 +07:00 | Release owner | Xem lại guardrail | Cho phép mở rộng | E-05 |

Bảng trên chỉ minh họa. Timeline thực tế cần phản ánh cả bước thất bại, retry, thời gian chờ, thao tác thủ công và operation bất đồng bộ. Không suy ra thời gian từ thứ tự log nếu timestamp không đáng tin.

## 9. Evidence register: danh mục bằng chứng

Không nên chèn hàng chục trang log vào báo cáo. Hãy tạo evidence register để liên kết từng kết luận với nguồn.

Mỗi evidence item nên có:
- Evidence ID duy nhất.
- Tên/mô tả ngắn.
- Nguồn hệ thống và link/đường dẫn.
- Thời điểm thu thập và khoảng thời gian dữ liệu bao phủ.
- Environment, service, release/cohort liên quan.
- Người hoặc automation tạo bằng chứng.
- Phạm vi và giới hạn.
- Quyền truy cập/retention nếu cần.

Ví dụ:

| ID | Bằng chứng | Nguồn | Phạm vi | Hỗ trợ kết luận |
|---|---|---|---|---|
| E-01 | Change approval | Change system | CHG-042 | Phạm vi và thời gian được duyệt |
| E-02 | Artifact digest | Registry/build record | Release 3.6.0 | Danh tính artifact |
| E-03 | Rollout status | Deployment platform | Production canary | Replica và revision |
| E-04 | Queue lag dashboard | Monitoring | 09:10–09:30 | Lý do giữ rollout |
| E-05 | Smoke/business test | Test report | Candidate cohort | Kết quả xác minh |

Link phải trỏ đến nguồn có thể truy cập bởi người nhận báo cáo. Nếu evidence có retention ngắn, lưu bản export hoặc snapshot theo chính sách. Không sửa nội dung log gốc; nếu cần chú giải, làm trên bản sao và giữ đường dẫn đến nguồn.

## 10. Chất lượng và tính toàn vẹn của evidence

Bằng chứng chỉ hỗ trợ kết luận nếu đúng nguồn, đúng thời điểm và đúng phạm vi.

Kiểm tra:
- Artifact digest có lấy từ registry đáng tin không?
- Runtime imageID có được đọc từ Pod/host thực tế không?
- Dashboard có filter đúng service, version, environment và cohort không?
- Metric có sample count và khoảng thời gian đầy đủ không?
- Test report có đúng build và target environment không?
- Audit log có actor và timestamp không?
- Log có bị thiếu do retention, sampling hoặc collector outage không?
- Snapshot có bị chỉnh sửa sau khi thu thập không?

Nếu nguồn không thể xác minh, đánh dấu evidence là unverified hoặc partial. Không dùng ảnh chụp dashboard thiếu filter làm bằng chứng cho toàn bộ production.

Với bằng chứng quan trọng, lưu reference đến artifact gốc và checksum nếu quy trình yêu cầu. Báo cáo không cần tự tạo cơ chế ký evidence mới; hãy sử dụng hệ thống audit và retention đã được tổ chức phê duyệt.

## 11. Báo cáo pre-deployment checks

Ghi từng kiểm tra trước khi triển khai với kết quả thực tế:

| Kiểm tra | Kết quả | Bằng chứng | Ghi chú |
|---|---|---|---|
| Change approval | Passed | E-01 | Đúng release và target |
| Artifact signature/provenance | Passed/Not available | E-02 | Ghi rõ policy được áp dụng |
| Vulnerability policy | Passed | E-06 | Không có finding chặn release |
| Config validation | Passed | E-07 | Secret chỉ được tham chiếu |
| Dependency health | Passed | E-08 | Database và broker sẵn sàng |
| Capacity/quota | Passed | E-09 | Đủ capacity cho rollout |
| Migration compatibility | Passed | E-10 | Expand step tương thích |
| Rollback/forward-fix review | Passed | E-11 | Có điều kiện giới hạn |

Nếu một kiểm tra bị bỏ qua, ghi skipped cùng lý do, người chấp nhận và biện pháp thay thế. “Không có kết quả” không tương đương “passed”.

## 12. Kết quả triển khai và trạng thái runtime

Ghi điều đã được control plane chấp nhận và trạng thái quan sát được sau đó. Các trường có thể gồm:

- Deployment/resource ID và revision/generation.
- Operation ID nếu là tác vụ bất đồng bộ.
- Desired replicas, updated replicas và available replicas.
- Image reference và runtime imageID.
- Pod/container restart, event và condition.
- Service endpoint/backend pool.
- Rollout duration và timeout nếu có.
- Thành phần chưa cập nhật hoặc đã bị supersede.

Phân biệt request accepted với rollout completed. Nếu lệnh apply trả mã 0 nhưng rollout chưa hoàn tất, báo cáo không được ghi “deployment succeeded” chỉ từ exit code.

Nếu có nhiều pipeline hoặc thao tác thủ công, ghi actor và revision để tránh nhận nhầm trạng thái của release khác. Nếu resource đã bị release mới hơn supersede, đánh dấu đúng trạng thái thay vì nhận kết quả của release mới làm kết quả cho lần chạy cũ.

## 13. Kết quả kiểm thử và xác minh nghiệp vụ

Báo cáo nên bao gồm kiểm tra theo nhiều lớp:

- Startup/readiness/health.
- Smoke test qua đường truy cập thực tế.
- Integration/contract check với dependency.
- Synthetic journey hoặc workflow đại diện.
- Data validation và reconciliation.
- Queue/consumer/job verification.
- Security check nếu thay đổi liên quan identity, permission hoặc network.

Với mỗi test, ghi tên, target, thời điểm, version/digest, kết quả, sample hoặc số trường hợp, evidence ID và giới hạn. Ví dụ “smoke test passed” cần chỉ ra endpoint hoặc hành trình đã kiểm tra, không chỉ ghi chung chung.

Nếu chỉ kiểm tra một cohort hoặc một region, nêu rõ. Không khẳng định toàn bộ service đã được xác minh khi chỉ một Pod hoặc một endpoint được kiểm tra.

## 14. Báo cáo metric và observation window

Metric cần có định nghĩa và mẫu số. Tối thiểu, nếu liên quan:
- Request rate và traffic distribution.
- Error count/error rate.
- Latency percentile cùng sample count.
- CPU, memory, throttling và saturation.
- Restart và availability.
- Queue depth, backlog age, retry và dead-letter.
- Database connection, lock wait và replication lag.
- Metric nghiệp vụ như checkout completion, reservation correctness hoặc settlement mismatch.

Ghi rõ baseline, candidate cohort, khoảng quan sát, threshold và nguồn dữ liệu. Nếu traffic thấp, metric đến trễ hoặc chưa qua chu kỳ nghiệp vụ, giữ trạng thái observing/hold.

Không ghi “metric ổn định” nếu không có khoảng thời gian, ngưỡng và evidence. Một dashboard không hiển thị lỗi có thể do telemetry bị mất. Nếu dữ liệu không đầy đủ, ghi limitation.

## 15. Quyết định và decision log

Mọi quyết định có ảnh hưởng đến release phải được ghi lại. Một decision record gồm:

- Decision ID và timestamp.
- Người có thẩm quyền quyết định.
- Lựa chọn: continue, promote, hold, extend, stop, rollback, forward-fix hoặc accept risk.
- Tín hiệu và evidence đã xem xét.
- Ngưỡng/criteria được áp dụng.
- Các phương án đã cân nhắc nếu có.
- Lý do chọn phương án.
- Tác động và rủi ro còn lại.
- Điều kiện để xem xét lại.

Ví dụ: “D-02, 09:16 +07:00: Hold ở canary 10% vì queue backlog age vượt warning threshold trong hai cửa sổ liên tiếp; không có hard-stop error. Owner: release owner. Tiếp tục khi consumer throughput phục hồi và backlog giảm dưới ngưỡng trong hai cửa sổ.”

Decision log cần ghi cả quyết định không làm gì khi nó ảnh hưởng đến trạng thái. Nếu người có thẩm quyền chấp nhận rủi ro hoặc cho phép bỏ qua gate, lưu phạm vi, lý do và thời hạn chấp nhận. Không ghi “team agreed” nếu không xác định người có quyền quyết định.

## 16. Sai khác so với kế hoạch và ngoại lệ

So sánh planned với actual:

| Hạng mục | Kế hoạch | Thực tế | Lý do/đánh giá |
|---|---|---|---|
| Start time | 09:00 | 09:03 | Chờ approval cuối |
| Canary | 10% | 10% | Đúng kế hoạch |
| Expand | Sau 10 phút | Sau 28 phút | Queue lag tăng, có decision D-02 |
| Verification | Smoke + business test | Đã chạy cả hai | Evidence E-12/E-13 |
| End time | 09:30 | 09:52 | Observation kéo dài |

Ghi rõ thay đổi có được phê duyệt hay không. Một sai khác nhỏ về thời gian có thể chỉ cần giải thích; thay đổi artifact, target, migration hoặc blast radius có thể cần approval mới theo change policy.

Không sửa lại kế hoạch cũ để làm cho nó trông khớp với thực tế. Giữ cả planned và actual để audit có thể thấy điều gì đã thay đổi.

## 17. Incident, lỗi và tác động

Nếu có lỗi, báo cáo cần phân biệt:

- **Observed symptom:** điều được quan sát trực tiếp.
- **Impact:** người dùng, dữ liệu, traffic hoặc hệ thống bị ảnh hưởng.
- **Scope:** thời gian, cohort, region, tenant và resource.
- **Suspected cause:** giả thuyết chưa xác minh.
- **Confirmed cause:** nguyên nhân đã có bằng chứng.
- **Mitigation:** hành động giới hạn tác động.
- **Recovery:** cách đưa dịch vụ về trạng thái chấp nhận được.
- **Residual risk:** phần còn chưa giải quyết.
- **Incident reference:** ID và owner của incident nếu có.

Không viết nguyên nhân gốc khi mới có tương quan. Ví dụ “queue lag tăng sau deploy” là quan sát; “release gây queue lag” là kết luận cần kiểm tra thêm throughput, dependency và traffic.

Nếu không có incident, ghi “không phát hiện incident trong phạm vi và cửa sổ quan sát đã nêu”, thay vì khẳng định tuyệt đối không có tác động.

## 18. Rollback, forward-fix và phục hồi dữ liệu

Nếu rollback hoặc forward-fix đã được thực hiện, ghi:
- Trigger và decision ID.
- Artifact/config revision trước và sau.
- Thời điểm bắt đầu/kết thúc.
- Cơ chế thực hiện và operation ID.
- Kiểm tra tương thích schema, message, dependency và credential.
- Trạng thái dữ liệu và side effect.
- Kết quả health, smoke test và business verification.
- Tác động còn lại.

Nếu rollback không được thực hiện, ghi lý do khi điều đó quan trọng: ví dụ schema đã chuyển sang trạng thái không tương thích với binary cũ, hoặc release chứa bản vá bảo mật cần giữ. Ghi phương án thay thế như tắt feature, giảm traffic, giữ canary hoặc forward-fix.

Không ghi “rollback available” nếu chưa xác minh artifact cũ, dữ liệu và quy trình. Với migration, backup/PITR hoặc compensation, liên kết đến bằng chứng và owner.

## 19. Bàn giao: biến phần việc còn lại thành hành động cụ thể

Bàn giao không phải một dòng “theo dõi thêm”. Mỗi việc cần có:

- Action ID.
- Mô tả hành động và lý do.
- Priority/severity.
- Owner cụ thể hoặc nhóm có trách nhiệm.
- Due date/time và timezone.
- Trạng thái: open, in progress, blocked, done.
- Điều kiện bắt đầu và dependency.
- Acceptance criteria đo được.
- Evidence cần đính kèm khi hoàn thành.
- Escalation path nếu quá hạn hoặc guardrail bị vi phạm.

Ví dụ:

| ID | Việc cần làm | Priority | Owner | Hạn | Điều kiện hoàn tất |
|---|---|---|---|---|---|
| A-01 | Đối soát reservation sau batch kế tiếp | High | Inventory data owner | 10:00 +07:00 ngày kế tiếp | Không có mismatch ngoài ngưỡng; report E-20 |
| A-02 | Theo dõi queue backlog | Medium | Platform on-call | 30 phút sau bàn giao | Backlog age dưới warning trong 2 cửa sổ |
| A-03 | Cập nhật runbook về hold khi queue lag tăng | Low | Service owner | Theo sprint hiện tại | PR được review và merge |

Các giá trị trong bảng là ví dụ. Owner phải xác nhận đã nhận việc. Nếu chưa có người nhận, ghi unassigned và escalation owner; không coi việc đã bàn giao chỉ vì tên nhóm được ghi vào bảng.

## 20. Handoff note cho ca trực hoặc nhóm tiếp theo

Handoff note nên ngắn hơn báo cáo nhưng đủ để người tiếp nhận hành động ngay. Cấu trúc đề xuất:

1. **Current state:** release đang chạy ở đâu, digest/config revision nào.
2. **User impact:** tác động đã biết hoặc “chưa ghi nhận trong phạm vi đã quan sát”.
3. **Recent decisions:** quyết định mới nhất và lý do.
4. **Active watch items:** metric, dashboard, threshold và thời hạn theo dõi.
5. **Open actions:** Action ID, owner, due time và acceptance criteria.
6. **Escalation:** khi nào gọi incident lead/service owner.
7. **Evidence links:** ticket, release record, dashboard, logs và test report.

Người bàn giao cần nêu điều kiện chuyển escalation. Ví dụ: “Nếu backlog age vượt critical threshold hoặc reservation mismatch xuất hiện, gọi Inventory on-call và giữ traffic ở cohort hiện tại”. Điều kiện phải dựa trên runbook/guardrail đã được duyệt, không tự tạo ngưỡng tùy ý trong handoff.

Người nhận nên xác nhận đã hiểu trạng thái và nhận ownership. Ghi timestamp, người bàn giao và người tiếp nhận theo quy trình ca trực.

## 21. Trạng thái kết thúc báo cáo

Dùng state có ý nghĩa rõ ràng:

| Trạng thái | Khi dùng |
|---|---|
| Succeeded | Các gate bắt buộc đạt, không còn action chặn release |
| Succeeded with follow-up | Release đạt điều kiện vận hành, còn việc theo dõi có owner và giới hạn rõ |
| Rolled back | Đã đưa target về revision được xác minh và kiểm tra sau phục hồi đạt |
| Forward-fixed | Đã triển khai bản sửa tiến về phía trước và xác minh đạt |
| Partially applied | Một phần thay đổi đã áp dụng, trạng thái còn lại cần xử lý |
| Failed | Thay đổi không đạt và chưa phục hồi về trạng thái chấp nhận được |
| Cancelled | Đã hủy theo quy trình, ghi rõ tác động/operation đã dừng hay chưa |
| Needs reconciliation | Chưa xác minh được trạng thái resource, dữ liệu hoặc side effect |
| Observing | Rollout đạt nhưng cửa sổ quan sát hoặc business cycle chưa hoàn tất |

Trạng thái cuối phải phù hợp bằng chứng. Pipeline run thành công không đủ để chọn Succeeded nếu rollout hoặc business verification chưa đạt. Nếu còn action không chặn release, ghi rõ tại sao release vẫn được chấp nhận và ai chấp nhận.

## 22. Mẫu deployment report

Mẫu dưới đây có thể dùng làm cấu trúc báo cáo. Điều chỉnh trường theo quy trình tổ chức, nhưng không bỏ các thông tin cần thiết để truy vết và bàn giao.

~~~yaml
report:
  id: DEPLOY-REPORT-EXAMPLE-042
  change_id: CHG-EXAMPLE-042
  release_id: inventory-api-3.6.0
  status: observing
  created_at: "2026-12-02T09:52:00+07:00"

service:
  name: inventory-api
  owner: inventory-team
  environment: production
  target:
    cluster: prod-region-a
    namespace: inventory

release_identity:
  source_commit: "<COMMIT_SHA>"
  pipeline_run: "<PIPELINE_RUN_ID>"
  artifact:
    image: "registry.example.com/inventory-api"
    tag: "3.6.0"
    digest: "sha256:<ARTIFACT_DIGEST>"
  config_revision: "<CONFIG_REVISION>"
  migration_version: "<MIGRATION_VERSION_OR_NONE>"

execution:
  planned_start: "2026-12-02T09:00:00+07:00"
  actual_start: "2026-12-02T09:03:00+07:00"
  actual_end: "2026-12-02T09:52:00+07:00"
  timeline:
    - at: "2026-12-02T09:10:00+07:00"
      actor: "platform-oncall"
      action: "deploy canary 10%"
      result: "ready"
      evidence: "E-03"

verification:
  rollout: passed
  artifact_identity: passed
  smoke_test: passed
  business_check: pending
  observation_window: "continues until next reservation reconciliation"

decisions:
  - id: D-02
    at: "2026-12-02T09:16:00+07:00"
    owner: "release-owner"
    choice: hold
    reason: "queue backlog age exceeded warning threshold"
    evidence:
      - "E-04"

deviations:
  - planned: "expand after initial 10-minute observation"
    actual: "expanded after 28 minutes"
    reason: "waited for consumer throughput and backlog recovery"
    decision: "D-02"

evidence:
  - id: E-01
    type: change-approval
    reference: "<APPROVAL_LINK>"
  - id: E-02
    type: artifact-digest
    reference: "<REGISTRY_OR_BUILD_LINK>"
  - id: E-03
    type: rollout-status
    reference: "<PLATFORM_LINK>"
  - id: E-04
    type: queue-metrics
    reference: "<DASHBOARD_LINK>"

impact:
  user_impact: "no confirmed customer impact in observed scope"
  known_issues: []
  limitations:
    - "reservation reconciliation cycle not yet completed"

handoff:
  - id: A-01
    action: "reconcile reservations after next batch"
    owner: "inventory-data-owner"
    priority: high
    due_at: "2026-12-03T10:00:00+07:00"
    status: open
    acceptance_criteria: "mismatch count within approved threshold"
    evidence_required: "reconciliation report"

ownership:
  prepared_by: "<REPORT_AUTHOR>"
  verified_by: "<VERIFIER>"
  accepted_by: "<NEXT_SHIFT_OWNER>"
~~~

Các placeholder phải được thay bằng dữ liệu thật. Không ghi `passed` nếu chưa có bằng chứng. Nếu một trường không áp dụng, dùng trạng thái not_applicable và lý do theo schema của tổ chức; không dùng giá trị giả.

## 23. Ví dụ báo cáo rút gọn đã điền

Ví dụ sau minh họa cách diễn đạt dựa trên dữ kiện mô phỏng:

**Release:** inventory-api 3.6.0  
**Environment:** production, region A  
**Artifact:** digest D-EXAMPLE-36 (giá trị minh họa, không dùng cho triển khai thật)  
**Trạng thái:** deployed; observation pending

**Kết quả:** Canary 10% được triển khai và các replica mục tiêu đạt Ready. Artifact digest trên Deployment khớp release descriptor. Smoke test cho endpoint health và reservation read đạt. Error rate và latency không vượt hard-stop threshold trong cửa sổ đã quan sát.

**Sai khác:** Bước mở rộng traffic bị trì hoãn 18 phút so với kế hoạch vì queue backlog age vượt warning threshold. Release owner giữ canary ở 10%, platform on-call kiểm tra consumer throughput. Sau khi backlog giảm dưới ngưỡng trong các cửa sổ liên tiếp, release owner ghi quyết định D-02 và cho phép mở rộng.

**Giới hạn:** Chu kỳ reservation reconciliation tiếp theo chưa chạy tại thời điểm lập báo cáo. Vì vậy, chưa kết luận đầy đủ về tính đúng đắn của reservation sau batch.

**Bàn giao:** Inventory data owner nhận A-01 để đối soát sau batch kế tiếp; platform on-call tiếp tục theo dõi queue dashboard đến checkpoint đã ghi. Nếu mismatch vượt ngưỡng được phê duyệt, giữ traffic ở mức hiện tại và escalates theo runbook.

Cách viết này không khẳng định toàn bộ nghiệp vụ đã được xác minh khi batch chưa chạy. Nó nêu rõ điều đã đạt, điều chưa biết, quyết định đã đưa ra và ai nhận việc tiếp theo.

## 24. Bài tập thực hành

Dùng tập dữ liệu của tình huống capstone hoặc một release lab được phê duyệt.

**Bài A — Thu thập và nối evidence**

- Xác định change ID, release ID, source commit, pipeline run, artifact digest và config revision.
- Thu thập link đến approval, build, registry, deployment status, test report và dashboard.
- Tạo evidence register với ID duy nhất.
- Kiểm tra từng evidence có đúng environment, version và khoảng thời gian không.
- Ghi các nguồn không có hoặc không thể xác minh.

**Bài B — Dựng timeline và decision log**

- Sắp xếp sự kiện theo timestamp thực tế.
- Thêm actor, target, kết quả và evidence reference.
- Ghi ít nhất một decision có căn cứ, gồm lựa chọn, owner và điều kiện xem xét lại.
- So sánh planned với actual và ghi sai khác.

**Bài C — Đánh giá outcome và giới hạn**

- Xác minh artifact/runtime identity.
- Tóm tắt rollout, readiness, smoke test và metric.
- Nêu sample count, observation window và cohort.
- Ghi business check đã hoàn tất hay còn pending.
- Xác định trạng thái báo cáo phù hợp.

**Bài D — Bàn giao**

- Tạo tối thiểu hai action item có owner, priority, due time và acceptance criteria.
- Viết handoff note cho ca tiếp theo.
- Ghi escalation trigger theo guardrail đã được phê duyệt.
- Nhờ người nhận xác nhận ownership trong môi trường thực hành nếu có.

## 25. Rubric tự đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Release identity | Commit, pipeline run, digest, config revision và target có thể truy xuất |
| Timeline | Sự kiện theo thời gian thực, có actor và outcome |
| Evidence register | Mỗi kết luận quan trọng nối được nguồn phù hợp |
| Evidence quality | Đúng version, environment, scope, timestamp và sample |
| Execution result | Phân biệt request accepted, rollout completed và runtime verified |
| Verification | Có health, smoke, metric và business checks theo phạm vi |
| Decision log | Quyết định có owner, căn cứ, thời điểm và điều kiện |
| Deviation | Planned/actual được so sánh, sai khác được giải thích |
| Incident/impact | Quan sát, giả thuyết, nguyên nhân đã xác nhận và tác động được phân biệt |
| Handoff | Action có owner, priority, due date và acceptance criteria |
| Closure | Trạng thái cuối phản ánh đúng bằng chứng và việc còn mở |
| Information safety | Không có secret hoặc dữ liệu nhạy cảm không cần thiết |

Bài làm không đạt đầy đủ nếu có một báo cáo trông hoàn chỉnh nhưng digest, thời gian, kết quả hoặc người chịu trách nhiệm được tự suy đoán. Có thể đánh dấu một mục là unknown hoặc pending nếu dữ liệu không có; việc công khai giới hạn chính xác tốt hơn tạo một kết luận không có căn cứ.

## 26. Các lỗi thường gặp khi viết deployment report

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Chỉ ghi “deploy success” | Không biết artifact và trạng thái runtime | Ghi digest, revision, rollout và verification |
| Sao chép log dài | Người đọc không thấy kết luận | Tóm tắt và liên kết evidence gốc |
| Không có timestamp/timezone | Không dựng được timeline | Ghi thời điểm có offset thống nhất |
| Dashboard không có filter | Metric có thể thuộc service/version khác | Lưu query/filter và khoảng thời gian |
| Chỉ ghi phần trăm | Thiếu mẫu số và quy mô tác động | Ghi count, denominator và sample |
| Gọi giả thuyết là root cause | Hướng điều tra bị sai | Tách observed, suspected và confirmed |
| Không ghi sai khác với plan | Audit không thấy quyết định thực tế | Có planned/actual/deviation |
| Bỏ qua bước chưa chạy | Người nhận tưởng đã xác minh | Ghi skipped/pending/blocked và lý do |
| Ghi rollback chung chung | Không biết revision và data state | Ghi artifact, config, operation và hậu kiểm |
| Bàn giao “theo dõi thêm” | Không có owner hoặc điều kiện kết thúc | Tạo action có hạn và acceptance criteria |
| Đóng report khi action còn chặn | Sự cố có thể bị bỏ quên | Dùng trạng thái observing/needs reconciliation |
| Đưa secret vào báo cáo | Tăng nguy cơ lộ credential | Dùng secret reference và phân quyền |

## 27. Checklist trước khi phát hành báo cáo

- [ ] Change ID, release ID, service và target environment chính xác.
- [ ] Source commit, pipeline run, artifact digest và config revision được ghi.
- [ ] Artifact identity được đối chiếu với runtime.
- [ ] Timeline dùng timestamp có timezone và actor.
- [ ] Planned và actual được so sánh.
- [ ] Precheck, rollout, readiness và operation state có kết quả.
- [ ] Smoke test và business verification có phạm vi, thời gian và evidence.
- [ ] Metric có baseline, cohort, sample count, threshold và observation window.
- [ ] Evidence register trỏ đến nguồn có thể truy xuất.
- [ ] Decision log có người quyết định và căn cứ.
- [ ] Deviation, retry, manual action và incident được ghi.
- [ ] Rollback/forward-fix và data/side-effect status được nêu khi liên quan.
- [ ] Tác động đã biết và giới hạn chưa xác minh được nói rõ.
- [ ] Mỗi việc còn mở có owner, priority, due time và acceptance criteria.
- [ ] Handoff note có current state, watch items và escalation trigger.
- [ ] Người nhận bàn giao được xác định và xác nhận theo quy trình.
- [ ] Trạng thái cuối phản ánh đúng kết quả thực tế.
- [ ] Báo cáo không chứa secret hoặc dữ liệu nhạy cảm không cần thiết.

## 28. Checklist tiếp nhận bàn giao

Người nhận báo cáo nên xác nhận:

- [ ] Tôi biết release nào đang chạy và digest/config revision tương ứng.
- [ ] Tôi biết rollout đang ở trạng thái nào và traffic đang ở phạm vi nào.
- [ ] Tôi có thể mở dashboard, log, test report và release ticket.
- [ ] Tôi hiểu quyết định gần nhất và lý do.
- [ ] Tôi biết metric nào cần theo dõi, ngưỡng nào cần escalation.
- [ ] Tôi nhận rõ các action item được giao cho mình hoặc nhóm mình.
- [ ] Tôi biết due time và tiêu chí hoàn tất.
- [ ] Tôi biết ai là release owner, service owner và incident contact.
- [ ] Tôi biết giới hạn chưa xác minh và rủi ro còn lại.
- [ ] Tôi đã xác nhận nhận bàn giao theo kênh/quy trình được quy định.

Báo cáo triển khai hoàn chỉnh nối được ý định đã phê duyệt với artifact thực tế, thao tác đã thực hiện, trạng thái runtime và kết quả nghiệp vụ. Evidence register giúp kiểm chứng; timeline cho biết thứ tự; decision log giải thích tại sao nhóm tiếp tục, giữ, dừng hoặc phục hồi; handoff biến các việc còn mở thành trách nhiệm cụ thể. Chỉ kết thúc báo cáo khi trạng thái phản ánh đúng bằng chứng, giới hạn được công khai và người tiếp nhận biết rõ việc tiếp theo.

