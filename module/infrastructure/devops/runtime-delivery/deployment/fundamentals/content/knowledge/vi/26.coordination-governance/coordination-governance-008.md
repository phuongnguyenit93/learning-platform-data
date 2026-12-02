# Đo thời gian triển khai, tỷ lệ lỗi và thời gian phục hồi

Muốn cải thiện quy trình phát hành, nhóm cần biết ba điều: mất bao lâu để đưa một thay đổi vào môi trường đích, bao nhiêu lần triển khai gây ra lỗi cần xử lý và mất bao lâu để khôi phục dịch vụ khi phát hành thất bại. Ba phép đo này phản ánh tốc độ thực thi, độ ổn định của thay đổi và khả năng phục hồi của tổ chức.

Các con số chỉ có ý nghĩa khi mọi nhóm đo cùng một khái niệm. Nếu một nhóm tính thời gian từ lúc bấm nút Deploy đến khi pipeline kết thúc, nhóm khác tính tới khi toàn bộ traffic chuyển sang phiên bản mới, kết quả không thể so sánh trực tiếp. Tương tự, tỷ lệ lỗi sẽ sai lệch nếu nhóm này tính mọi pipeline thất bại, nhóm kia chỉ tính release production cần rollback. Thời gian phục hồi cũng dễ bị đánh giá thấp nếu đồng hồ bắt đầu từ lúc người trực nhận incident thay vì lúc người dùng bắt đầu bị ảnh hưởng.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, đo lường triển khai là một phần của phối hợp và quản trị. Nhóm cần chuẩn hóa event, mốc thời gian, mẫu số, quy tắc phân loại và cửa sổ quy kết. Sau đó mới dùng số liệu để nhận diện điểm nghẽn, đánh giá rủi ro, lập kế hoạch cải tiến và kiểm tra hiệu quả sau thay đổi.

## 1. Ba câu hỏi vận hành cần được đo

Ba nhóm metric chính trả lời ba câu hỏi:

- **Deployment time:** một lần triển khai mất bao lâu từ mốc bắt đầu đã thống nhất tới khi đạt trạng thái hoàn tất được định nghĩa?
- **Failure rate:** tỷ lệ lần triển khai hoặc production change gây thất bại theo định nghĩa đã thống nhất là bao nhiêu?
- **Recovery time:** khi một thay đổi gây ảnh hưởng, mất bao lâu để khôi phục dịch vụ hoặc đạt lại trạng thái vận hành chấp nhận được?

Ba metric này có quan hệ nhưng không thay thế nhau. Deployment nhanh không có nghĩa an toàn. Failure rate thấp không chứng minh tổ chức phục hồi nhanh. Recovery time ngắn không bù đắp hoàn toàn cho các lỗi nghiêm trọng lặp lại.

Cũng cần phân biệt các thuật ngữ thường bị trộn lẫn:

| Thuật ngữ | Ý nghĩa |
|---|---|
| Pipeline duration | Thời gian thực thi toàn bộ pipeline CI/CD |
| Deployment duration | Thời gian thực hiện một lần triển khai theo mốc bắt đầu/kết thúc đã chọn |
| Time to healthy | Thời gian từ khi bắt đầu triển khai tới khi workload đạt điều kiện health |
| Time to full traffic | Thời gian tới khi traffic chuyển hoàn toàn theo kế hoạch |
| Lead time for changes | Thời gian từ lúc thay đổi được tạo hoặc commit tới khi chạy production |
| Change failure rate | Tỷ lệ production change dẫn tới remediation hoặc service impairment cần xử lý |
| Failed deployment recovery time | Thời gian cần để khôi phục dịch vụ sau một production deployment thất bại |

Nếu dùng tên metric khác, hãy ghi rõ định nghĩa. Không nên gọi mọi khoảng thời gian là “deployment time” rồi so sánh chúng như cùng một đại lượng.

## 2. Xác định đơn vị đo trước khi tính

Đơn vị đo ảnh hưởng tới tử số, mẫu số và cách diễn giải.

Một pipeline có thể chạy nhiều lần cho cùng một release. Một release có thể triển khai lên staging, canary, production và nhiều region. Một production deployment có thể tạo nhiều workload rollout. Nếu không phân biệt các đối tượng, nhóm có thể đếm trùng hoặc bỏ sót.

Các đơn vị thường gặp:

- **Pipeline run:** một lần chạy CI/CD, có thể thất bại trước khi triển khai.
- **Deployment attempt:** một lần thử áp dụng release vào một môi trường.
- **Production deployment:** một lần thay đổi release/configuration có tác động tới production.
- **Release:** một phiên bản logic gồm artifact, config và metadata.
- **Change:** một tập thay đổi có thể liên kết với commit, PR, ticket hoặc release.
- **Incident:** sự kiện ảnh hưởng dịch vụ cần điều tra và xử lý.
- **Recovery action:** rollback, rollforward, traffic shift, feature disable hoặc hành động giảm thiểu khác.

Một release triển khai sang ba region có thể được tính là một release nhưng ba deployment attempt. Một lần retry do lỗi mạng có thể là hai attempt nhưng vẫn là một change. Cần lưu cả hai góc nhìn để đo thời gian thực thi và rủi ro thay đổi.

## 3. Đo deployment duration

Deployment duration là khoảng thời gian từ mốc bắt đầu triển khai tới mốc kết thúc đã chọn. Trước khi đo, cần xác định kết thúc có nghĩa gì.

Một số lựa chọn:

- Từ lúc orchestrator bắt đầu áp dụng thay đổi tới khi controller xác nhận rollout hoàn tất.
- Từ lúc bắt đầu cập nhật workload tới khi tất cả replica đạt readiness.
- Từ lúc bắt đầu rollout tới khi traffic đạt tỷ lệ mục tiêu.
- Từ lúc bắt đầu rollout tới khi smoke test và post-deploy verification đạt.

Mốc kết thúc càng gần trạng thái người dùng thực sự được phục vụ thì metric càng phản ánh đầy đủ quá trình phát hành, nhưng cũng bao gồm thêm thời gian chờ health check, traffic shift và xác minh.

Có thể theo dõi nhiều mốc riêng thay vì cố gắng gộp tất cả vào một con số.

### Ví dụ các mốc của một lần triển khai

~~~text
10:00:00  deployment_requested
10:00:12  deployment_started
10:01:05  first_new_pod_ready
10:02:40  all_new_pods_ready
10:03:10  traffic_shift_started
10:04:00  traffic_target_reached
10:05:30  post_deploy_verification_passed
10:05:30  deployment_completed
~~~

Trong ví dụ này:

- Queue/wait time: 12 giây nếu lấy requested tới started.
- Rollout execution: 2 phút 28 giây nếu lấy started tới all_new_pods_ready.
- Traffic convergence: 3 phút 48 giây nếu lấy started tới traffic_target_reached.
- End-to-end deployment duration: 5 phút 18 giây nếu lấy started tới verification passed.

Không có một lựa chọn đúng cho mọi tổ chức. Quan trọng là tên metric và mốc đo được công bố, dùng nhất quán và phản ánh mục tiêu vận hành.

## 4. Không nhầm deployment duration với lead time

Lead time for changes thường bắt đầu từ một mốc sớm hơn, chẳng hạn commit hoặc khi thay đổi được chấp nhận, và kết thúc khi thay đổi chạy production. Nó bao gồm thời gian review, chờ phê duyệt, build, kiểm thử, chờ lịch phát hành và triển khai.

Deployment duration chỉ đo giai đoạn triển khai theo contract đã chọn.

Ví dụ:

- Commit được tạo lúc thứ Hai 09:00.
- PR được review và merge lúc thứ Hai 15:00.
- Artifact build xong lúc 15:20.
- Release chờ cửa sổ production đến thứ Ba 10:00.
- Deployment bắt đầu 10:00 và hoàn tất 10:06.

Lead time có thể hơn một ngày, trong khi deployment duration chỉ khoảng sáu phút. Nếu nhóm dùng deployment duration để tuyên bố toàn bộ quy trình phát hành nhanh, họ đang bỏ qua phần chờ và luồng công việc trước deploy.

Nên giữ hai metric riêng nếu tổ chức muốn hiểu cả tốc độ đưa thay đổi tới production và hiệu quả thực thi rollout.

## 5. Định nghĩa failure rate rõ ràng

“Failure rate” có thể mang nhiều nghĩa. Trước khi tính, nhóm phải chọn loại failure cần đo.

**Pipeline failure rate** có thể tính số pipeline run thất bại chia cho tổng pipeline run đã kết thúc. Nó giúp theo dõi độ ổn định của CI/CD nhưng bao gồm cả lỗi build, test, artifact publishing hoặc hạ tầng pipeline.

**Deployment attempt failure rate** có thể tính số deployment attempt thất bại chia cho tổng attempt đã bắt đầu. Nó phản ánh khả năng thực hiện thao tác triển khai trong môi trường đích.

**Change failure rate** tập trung vào production change dẫn tới remediation hoặc suy giảm dịch vụ cần can thiệp, chẳng hạn rollback, rollforward khẩn cấp, hotfix, disable feature hoặc traffic reroute.

Ba tỷ lệ này không thể dùng thay thế nhau. Một pipeline test thất bại trước production có thể làm pipeline failure rate tăng nhưng không phải change failure. Một production deployment có thể kết thúc thành công về mặt kỹ thuật nhưng gây incident sau đó; nó có thể được tính là change failure theo attribution policy.

## 6. Công thức và mẫu số của failure rate

Một công thức thường dùng cho change failure rate:

\[
\text{Change Failure Rate} =
\frac{\text{Production changes gây failure cần remediation}}
{\text{Tổng production changes}}
\times 100\%
\]

Ví dụ, trong một cửa sổ có 40 production changes và 3 change cần rollback hoặc hotfix do gây suy giảm dịch vụ:

\[
\frac{3}{40}\times100\%=7.5\%
\]

Cần ghi rõ:

- Đơn vị trong tử số là change, release hay deployment attempt.
- Mẫu số có gồm config-only change, infrastructure change và feature flag change không.
- Canceled deployment có được tính không.
- Retry cùng release được tính một hay nhiều attempt.
- Một incident liên quan nhiều service được quy kết như thế nào.
- Thay đổi gây lỗi nhưng không cần remediation có được tính không.
- Cửa sổ quy kết sau deploy kéo dài bao lâu.

Nếu một release có nhiều deployment attempt ở nhiều region, mẫu số có thể đếm theo attempt hoặc theo change. Cả hai cách đều hữu ích, nhưng trả lời câu hỏi khác nhau. Đừng trộn chúng trong cùng biểu đồ.

## 7. Phân loại trạng thái triển khai để không làm sai tỷ lệ

Pipeline và deployment controller nên dùng các trạng thái nhất quán.

| Trạng thái | Cách diễn giải gợi ý |
|---|---|
| Succeeded | Hoàn tất theo tiêu chí đã định |
| Failed | Thất bại do lỗi trong attempt |
| Canceled before start | Hủy trước khi có thay đổi tới môi trường đích |
| Canceled after start | Dừng giữa quá trình; có thể đã có side effect |
| Partially applied | Một phần workload hoặc region đã thay đổi |
| Rolled back | Đã thực hiện rollback và xác minh theo contract |
| Rolled forward | Đã triển khai bản sửa hoặc release thay thế |
| Superseded | Attempt được thay thế bởi attempt khác |
| Unknown | Chưa xác định được trạng thái cuối |

Canceled before start thường không nên được tính là production change failure nếu chưa có thay đổi tác động tới production. Canceled after start cần xem xét vì một phần thay đổi có thể đã được áp dụng. Partially applied không nên tự động gộp vào failed hoặc canceled nếu hệ thống chưa xác minh trạng thái thực tế.

Cần giữ trạng thái nguyên thủy và quy tắc phân loại riêng trong tầng phân tích. Không sửa dữ liệu gốc chỉ để biểu đồ đẹp hơn.

## 8. Định nghĩa failed deployment recovery time

Failed deployment recovery time đo thời gian từ lúc một production deployment gây ảnh hưởng tới lúc dịch vụ được khôi phục về trạng thái vận hành chấp nhận được.

Một định nghĩa có thể dùng:

\[
\text{Recovery Time} =
t_{\text{service restored}} - t_{\text{impact start}}
\]

Tuy nhiên, cần xác định mốc impact start được lấy từ đâu. Có thể là thời điểm bắt đầu suy giảm theo telemetry, thời điểm hệ thống alert, hoặc thời điểm incident được xác nhận. Các mốc này khác nhau và tạo ra metric khác nhau.

Nên lưu riêng:

- **Time to detect:** từ lúc impact bắt đầu tới lúc phát hiện.
- **Time to acknowledge:** từ lúc alert/incident được tạo tới lúc người chịu trách nhiệm xác nhận.
- **Time to mitigate:** từ lúc bắt đầu incident tới khi tác động được giảm xuống.
- **Time to restore:** từ lúc impact bắt đầu tới khi dịch vụ trở lại trạng thái chấp nhận được.
- **Time to resolve:** tới khi nguyên nhân gốc và các công việc hậu sự cố được xử lý xong.

Một hệ thống có thể giảm traffic lỗi rất nhanh bằng cách tắt feature flag, nhưng nguyên nhân gốc chưa được sửa. Khi đó time to mitigate ngắn, còn time to resolve dài hơn. Không nên gọi cả hai là recovery time mà không nói rõ.

## 9. Chọn mốc bắt đầu và kết thúc của recovery

Để metric có thể so sánh, hãy định nghĩa rõ hai mốc.

**Impact start** có thể là:

- Request đầu tiên vi phạm SLI do release.
- Thời điểm error rate hoặc latency vượt guardrail trong khoảng xác nhận.
- Thời điểm một giao dịch nghiệp vụ đầu tiên bị lỗi.
- Thời điểm incident được xác nhận là có liên quan tới deployment.

**Service restored** có thể là:

- SLI trở lại trong ngưỡng cho phép trong một khoảng thời gian xác nhận.
- Traffic đã chuyển về phiên bản ổn định và health check đạt.
- Business transaction success phục hồi.
- Error budget burn trở lại mức chấp nhận được.
- Các luồng quan trọng đã được xác minh bằng synthetic transaction.

Không nên dùng thời điểm người trực đóng ticket làm mốc phục hồi nếu dịch vụ đã phục hồi từ trước. Đóng ticket có thể chậm do điều tra, ghi báo cáo và follow-up.

Cũng không nên kết thúc recovery ngay khi rollback command trả success. Cần xác minh user-facing service và business outcome.

## 10. Phân biệt MTTR và failed deployment recovery time

MTTR là một thuật ngữ có nhiều cách diễn giải: Mean Time To Repair, Mean Time To Recover hoặc Mean Time To Restore. Vì vậy, tài liệu metric phải nêu rõ tổ chức đang dùng định nghĩa nào.

Failed deployment recovery time hẹp hơn nếu chỉ tính incident được quy kết cho production deployment. MTTR tổng quát có thể gồm mọi loại incident, không chỉ release.

Khi báo cáo, nên đặt tên cụ thể:

- Mean failed-deployment recovery time.
- Median failed-deployment recovery time.
- p90 failed-deployment recovery time.
- Mean time to detect deployment-related incident.
- Mean time to mitigate deployment impact.

Không dùng chữ MTTR đơn lẻ trong dashboard nếu không có chú giải định nghĩa. Một nhóm có thể báo MTTR tính từ lúc ticket được tạo, trong khi nhóm khác tính từ lúc impact bắt đầu; so sánh trực tiếp sẽ sai.

## 11. Dùng trung vị và phân vị thay vì chỉ báo cáo trung bình

Thời gian triển khai và phục hồi thường có phân phối lệch. Nhiều lần deploy hoàn tất nhanh, nhưng một số ít lần kéo dài do migration, chờ capacity hoặc sự cố dependency.

Trung bình có thể bị kéo lên bởi một vài giá trị cực lớn. Nên theo dõi:

- Median (p50): trải nghiệm điển hình.
- p75 hoặc p90: phần lớn trường hợp chậm hơn.
- p95: tail behavior và trường hợp bất thường.
- Min/max: hữu ích cho điều tra, nhưng không nên là metric mục tiêu duy nhất.
- Count/sample size: số lượng quan sát tạo nên phân phối.

Ví dụ, 9 deployment mất 5 phút và một deployment mất 50 phút. Mean là 9,5 phút nhưng median là 5 phút. Cả hai đều có ích: median mô tả trường hợp điển hình, mean cho thấy tác động của lần triển khai kéo dài.

Với recovery time, cần đặc biệt cẩn trọng vì số incident thường ít và mỗi incident có mức độ nghiêm trọng khác nhau. Hãy báo cáo số lượng mẫu và khoảng thời gian quan sát cùng với phân vị.

## 12. Tách thời gian chờ khỏi thời gian thực thi

Deployment duration end-to-end có thể bao gồm thời gian chờ:

- Chờ approval.
- Chờ deployment window.
- Chờ runner hoặc worker.
- Chờ capacity.
- Chờ lock hoặc concurrency slot.
- Chờ image pull.
- Chờ rollout và readiness.
- Chờ traffic shift.
- Chờ smoke test.

Nếu mục tiêu là giảm thời gian pipeline, cần tách các thành phần để tìm bottleneck. Ví dụ, pipeline mất 20 phút nhưng application rollout chỉ mất 3 phút; 12 phút còn lại là chờ approval và runner.

Có thể ghi các khoảng:

\[
T_{\text{total}} =
T_{\text{queue}} +
T_{\text{approval}} +
T_{\text{execution}} +
T_{\text{health}} +
T_{\text{verification}}
\]

Cách phân rã phải tránh đếm trùng khoảng thời gian song song. Nếu hai bước chạy đồng thời, tổng thời gian end-to-end không đơn giản bằng tổng duration của từng bước.

## 13. Thiết kế event schema cho phép đo nhất quán

Các metric cần được tính từ event có định danh và timestamp rõ ràng. Không nên suy ra thời gian từ dòng log tự do nếu pipeline có thể phát event có cấu trúc.

Một deployment event có thể gồm:

- deployment_id.
- change_id hoặc release_id.
- service và environment.
- artifact digest.
- source revision.
- deployment strategy.
- region/cluster.
- attempt number.
- state.
- event_type.
- occurred_at.
- recorded_at.
- actor hoặc automation identity.
- correlation/incident ID.

Ví dụ event:

~~~json
{
  "event_type": "deployment_started",
  "deployment_id": "dep-2026-0042",
  "release_id": "orders-api-5.2.0",
  "service": "orders-api",
  "environment": "production",
  "region": "ap-southeast-1",
  "artifact_digest": "sha256:abc123...",
  "source_revision": "7b31c9a",
  "occurred_at": "2026-12-02T10:00:12Z",
  "recorded_at": "2026-12-02T10:00:13Z"
}
~~~

Đây là schema minh họa. Tên field và định dạng cần được chuẩn hóa trong hệ thống thực tế. occurred_at là thời điểm sự kiện xảy ra; recorded_at là lúc hệ thống ghi nhận. Hai giá trị giúp phát hiện event đến trễ hoặc bị replay.

## 14. Chuẩn hóa các timestamp quan trọng

Một deployment thường cần nhiều timestamp hơn started và completed.

Có thể ghi:

| Event | Ý nghĩa |
|---|---|
| change_created | Thay đổi được tạo |
| change_approved | Thay đổi được duyệt |
| artifact_built | Artifact hoàn tất |
| artifact_verified | Artifact vượt kiểm tra integrity/policy |
| deployment_requested | Yêu cầu triển khai được gửi |
| deployment_started | Orchestrator bắt đầu thực thi |
| first_instance_updated | Instance đầu tiên nhận version mới |
| first_instance_ready | Instance mới đầu tiên sẵn sàng |
| all_instances_ready | Toàn bộ instance mục tiêu sẵn sàng |
| traffic_shift_started | Bắt đầu chuyển traffic |
| target_traffic_reached | Đạt tỷ lệ traffic mục tiêu |
| verification_passed | Post-deploy verification đạt |
| deployment_completed | Deployment hoàn tất theo contract |
| impact_started | Bắt đầu có ảnh hưởng |
| incident_detected | Phát hiện incident |
| mitigation_applied | Biện pháp giảm thiểu có hiệu lực |
| service_restored | Dịch vụ trở lại trạng thái chấp nhận được |

Không phải mọi hệ thống cần tất cả event. Nhưng event được chọn phải có ý nghĩa ổn định và được phát ở đúng thời điểm.

## 15. Xử lý clock skew và event đến trễ

Tính duration bằng timestamp từ nhiều máy có thể sai nếu clock không đồng bộ. Nếu runner, controller, cluster node và monitoring backend có clock lệch nhau, event order có thể bị đảo.

Các biện pháp:

- Đồng bộ thời gian bằng NTP hoặc cơ chế tương đương.
- Lưu timestamp UTC có timezone.
- Phân biệt occurred_at và recorded_at.
- Dùng monotonic clock để đo duration trong cùng process khi phù hợp.
- Tránh tính duration âm hoặc suy ra thứ tự chỉ từ log ingestion time.
- Kiểm tra timestamp bất thường và đánh dấu dữ liệu không hợp lệ.
- Xử lý event trùng bằng event ID và idempotent ingestion.

Với duration được đo trong cùng orchestrator, monotonic clock thường phù hợp hơn wall clock vì nó không bị điều chỉnh theo giờ hệ thống. Với event giữa nhiều dịch vụ, cần đồng bộ clock và có quy tắc xử lý sai lệch.

## 16. Attribution window: khi nào một incident được quy cho release?

Không phải mọi incident xảy ra sau deploy đều do deploy gây ra. Một database outage, cloud provider issue hoặc traffic spike có thể xảy ra cùng thời điểm.

Cần có attribution policy để quyết định incident nào được tính là deployment-related change failure.

Có thể dựa trên:

- Bằng chứng kỹ thuật liên kết release với lỗi.
- Metric thay đổi ngay sau rollout ở treatment cohort.
- Trace cho thấy code path mới gây lỗi.
- Incident commander hoặc post-incident review xác nhận.
- Rollback/rollforward đã khắc phục tác động.
- Change ID hoặc release ID liên kết với incident.

Có thể dùng một cửa sổ theo dõi sau deploy để tìm incident tiềm năng, nhưng không nên tự động quy mọi incident trong cửa sổ đó cho release. Cửa sổ thời gian chỉ là cơ chế sàng lọc; attribution cuối cùng cần dựa trên policy và bằng chứng.

Nếu incident phát sinh nhiều giờ sau deploy do một batch job chạy định kỳ, release vẫn có thể là nguyên nhân. Vì vậy, cửa sổ cố định quá ngắn có thể bỏ sót lỗi trễ. Với luồng ít xảy ra, cần kết hợp theo dõi theo change lineage và business event.

## 17. Một incident có thể liên quan nhiều deployment

Một incident có thể xuất hiện sau khi nhiều service cùng phát hành. Một release cũng có thể gây lỗi ở nhiều service downstream.

Cần có quan hệ nhiều-nhiều giữa deployment, change và incident thay vì ép một incident chỉ thuộc một deployment.

Ví dụ:

- orders-api phát hành 5.2.
- pricing-service phát hành 3.1 trong cùng cửa sổ.
- checkout lỗi do contract không tương thích giữa hai phiên bản.
- Incident liên quan cả hai deployment.

Có thể lưu primary suspect, contributing changes và attribution status. Khi chưa đủ bằng chứng, dùng trạng thái pending investigation thay vì gán lỗi cho một nhóm theo thời điểm.

Với metric theo service, cần quy tắc phân bổ rõ. Không cộng một incident nhiều lần vào cùng mẫu số tổ chức nếu mục tiêu là đếm incident duy nhất.

## 18. Tính failure rate cho rollout nhiều giai đoạn

Canary và progressive delivery có nhiều stage. Một attempt có thể dừng ở 5% traffic và rollback trước khi mở rộng. Cần xác định đó là failed deployment, aborted rollout hay successful safety stop.

Ví dụ:

- Canary tự động dừng vì guardrail vượt ngưỡng.
- Traffic chưa chuyển tới phần lớn người dùng.
- Hệ thống rollback canary và production trở lại ổn định.

Đây là một lần rollout bị chặn do failure signal. Nó có thể được tính vào deployment attempt failure rate. Đối với change failure rate, tổ chức cần quyết định có tính hay không dựa trên việc production change thực sự gây impact cần remediation và định nghĩa đã công bố.

Không nên khuyến khích nhóm bỏ qua guardrail để tránh bị ghi nhận failure. Một hệ thống phát hiện lỗi sớm và dừng an toàn là một năng lực tốt. Báo cáo nên phân biệt:

- Safety abort trước impact.
- Deployment failed do lỗi thực thi.
- Production change gây impact.
- Rollback chủ động vì phát hiện rủi ro.
- Rollback không cần thiết do thay đổi kế hoạch.

## 19. Đo recovery khi rollback chỉ là một phần của quá trình

Một rollback có thể diễn ra theo nhiều bước:

1. Dừng rollout.
2. Tắt feature flag.
3. Chuyển traffic về phiên bản cũ.
4. Đợi connection drain.
5. Khôi phục config.
6. Xử lý dữ liệu hoặc queue.
7. Xác minh business flow.
8. Đối soát các giao dịch đã phát sinh.

Service có thể phục hồi trước khi toàn bộ bước hậu sự cố hoàn tất. Vì vậy, cần phân biệt service restored với incident resolved.

Ví dụ, checkout có thể phục hồi sau 8 phút nhờ tắt feature flag, nhưng nhóm cần thêm 2 giờ để đối soát các đơn hàng tạo dở. Recovery time của dịch vụ là 8 phút theo contract, trong khi incident resolution time là 2 giờ.

Nếu không phân biệt, tổ chức có thể báo recovery time quá dài dù người dùng đã được phục vụ lại, hoặc quá ngắn nếu service vẫn lỗi nhưng ticket đã đóng.

## 20. Đo partial recovery và degraded service

Không phải mọi incident đều chuyển từ “hỏng hoàn toàn” sang “khỏe hoàn toàn” tại một thời điểm.

Ví dụ:

- API đọc hoạt động nhưng API ghi vẫn lỗi.
- Một region đã phục hồi, region khác chưa.
- Tỷ lệ lỗi giảm nhưng latency vẫn cao.
- Traffic đã chuyển khỏi phiên bản mới nhưng queue backlog chưa xử lý hết.
- Một nhóm tenant đã phục hồi, nhóm khác vẫn bị ảnh hưởng.

Có thể ghi các mốc:

- Mitigated: tác động đã giảm xuống mức thấp hơn.
- Partially restored: một phần service/region/operation đã phục hồi.
- Fully restored: các SLI và business guardrail quan trọng đã đạt.
- Resolved: nguyên nhân và follow-up đã được xử lý theo quy trình incident.

Đối với báo cáo, nêu rõ phạm vi phục hồi. Một con số recovery time duy nhất có thể che giấu việc một số nhóm người dùng còn bị ảnh hưởng.

## 21. Phân đoạn metric để tìm điểm nghẽn

Không nên chỉ xem số liệu tổng hợp toàn tổ chức. Hãy phân đoạn theo những chiều có ý nghĩa:

- Service và team.
- Environment.
- Region/cluster.
- Deployment strategy.
- Application type: API, worker, frontend, stateful service.
- Change type: code, config, infrastructure, schema, security policy.
- Release size hoặc số component thay đổi.
- Approval path.
- Pipeline runner/worker pool.
- Time window và giờ triển khai.

Ví dụ, deployment duration tăng có thể không phải do ứng dụng mà do runner queue tại một region. Failure rate của database migration có thể cao hơn application rollout. Recovery time của một service stateful có thể dài hơn stateless API vì cần kiểm tra dữ liệu.

Phân đoạn cần đủ mẫu. Không nên xếp hạng team dựa trên một hoặc hai deployment trong tháng.

## 22. Dùng dashboard để phân rã thời gian triển khai

Dashboard nên cho biết thời gian end-to-end và các thành phần tạo nên nó.

Một bố cục tham khảo:

| Panel | Nội dung |
|---|---|
| Volume | Số deployment attempt và production change |
| Duration | p50/p90/p95 deployment duration |
| Queue/approval | Thời gian chờ runner, approval và deployment window |
| Rollout | Thời gian apply, readiness, traffic shift và verification |
| Failure | Attempt failure rate và change failure rate |
| Recovery | Median/p90 failed deployment recovery time |
| Outcome | SLI/SLO và business metric sau release |
| Segments | Service, environment, region, strategy và change type |
| Data quality | Event missing, timestamp invalid, attribution pending |

Cần hiển thị số lượng mẫu, cửa sổ thời gian và định nghĩa metric ngay trên dashboard hoặc liên kết tới tài liệu chuẩn.

Không nên dùng biểu đồ trung bình đơn lẻ. Median và p90 thường giúp nhìn rõ trường hợp điển hình và tail latency của quy trình.

## 23. Ví dụ tính ba metric cho một tháng

Giả sử một service có dữ liệu tháng như sau:

- 30 production changes.
- 3 change cần rollback hoặc hotfix do gây impact.
- 36 deployment attempts, vì một số change được triển khai nhiều region hoặc retry.
- Tổng deployment duration end-to-end của 36 attempt được ghi theo cùng contract.
- 2 incident có liên quan tới deployment.

Change failure rate:

\[
\frac{3}{30}\times100\%=10\%
\]

Deployment attempt failure rate phải dùng số attempt thất bại chia cho 36 attempt đã bắt đầu. Giả sử có 4 attempt thất bại:

\[
\frac{4}{36}\times100\%\approx11.1\%
\]

Hai tỷ lệ khác nhau vì đơn vị đo khác nhau. Bốn attempt thất bại không đồng nghĩa bốn change gây incident; có thể hai attempt retry thuộc cùng một change và một attempt bị safety abort trước impact.

Giả sử hai incident có recovery time lần lượt là 12 phút và 48 phút:

- Mean recovery time = 30 phút.
- Median recovery time = 30 phút.
- Sample size = 2.

Mẫu quá nhỏ để kết luận xu hướng ổn định. Dashboard nên hiển thị hai incident riêng và ghi số lượng mẫu, thay vì dùng con số 30 phút làm mục tiêu xếp hạng.

## 24. Đọc metric cùng với chất lượng và mức độ rủi ro

Một nhóm có thể giảm deployment duration bằng cách bỏ bớt smoke test, giảm thời gian soak hoặc chuyển traffic trước khi health ổn định. Metric tốc độ cải thiện nhưng rủi ro có thể tăng.

Vì vậy, đọc metric theo cặp:

- Deployment duration cùng change failure rate.
- Deployment duration cùng SLI/SLO sau deploy.
- Failure rate cùng mức độ nghiêm trọng và phạm vi ảnh hưởng.
- Recovery time cùng time to detect và time to mitigate.
- Số lần rollback cùng số lần safety abort trước impact.
- Throughput thay đổi cùng chất lượng và số change đang tồn tại.

Không tối ưu một chỉ số đơn lẻ. Mục tiêu là cải thiện tốc độ và độ tin cậy đồng thời, phù hợp với rủi ro và nhu cầu nghiệp vụ.

## 25. Tránh game metric và hành vi tối ưu sai

Khi metric trở thành mục tiêu đánh giá cá nhân hoặc team, người thực hiện có thể thay đổi cách ghi nhận thay vì cải thiện hệ thống.

Các ví dụ:

- Đặt deployment start muộn hơn để duration trông ngắn.
- Đóng incident trước khi người dùng thật sự phục hồi.
- Không ghi nhận hotfix hoặc rollback để giảm failure rate.
- Gộp nhiều thay đổi vào một release để giảm mẫu số.
- Chia một deployment thành nhiều phần để tăng số lần thành công.
- Tránh canary hoặc safety abort để không bị tính failure.
- Chỉ chọn service có traffic ổn định để báo cáo.
- Loại bỏ các incident khó quy kết mà không ghi rõ pending status.

Cách phòng tránh:

- Chuẩn hóa metric definitions và event source.
- Lưu raw event bất biến, không cho sửa timestamp tùy tiện.
- Audit thay đổi phân loại và attribution.
- Báo cáo numerator, denominator và sample size.
- Đánh giá nhiều metric cùng nhau.
- Dùng metric để tìm bottleneck và cải tiến, không làm bảng xếp hạng thiếu bối cảnh.
- Review ngoại lệ và dữ liệu bị loại khỏi báo cáo.

Một metric tốt giúp đặt câu hỏi đúng và dẫn tới hành động cải thiện. Nó không nên khuyến khích che giấu failure hoặc bỏ qua kiểm soát an toàn.

## 26. Governance: ai sở hữu định nghĩa và dữ liệu?

Để các nhóm so sánh được, tổ chức cần quản trị metric.

Các vai trò có thể gồm:

- **Platform/DevOps:** định nghĩa event schema, pipeline instrumentation và deployment state.
- **Service owner:** xác nhận mốc hoàn tất, health criteria và business impact.
- **Incident management:** quản lý impact start, detect, mitigate, restore và incident linkage.
- **Data/observability team:** quản lý ingestion, dashboard, aggregation và data quality.
- **Security/governance:** quy định retention, access control và audit.
- **Engineering leadership:** dùng xu hướng để quyết định đầu tư và cải tiến quy trình.

Một metric catalog nên ghi:

- Tên metric.
- Mục tiêu sử dụng.
- Công thức.
- Đơn vị đo.
- Numerator và denominator.
- Event source.
- Start/end timestamps.
- Attribution policy.
- Exclusion rules.
- Aggregation window.
- Owner.
- Phiên bản định nghĩa và ngày hiệu lực.

Khi thay đổi định nghĩa, cần tạo version mới hoặc ghi mốc thời gian áp dụng. Không nên tính lại lịch sử bằng định nghĩa mới mà không thông báo vì xu hướng có thể thay đổi chỉ do cách đo.

## 27. Chất lượng dữ liệu và xử lý sự kiện thiếu

Metric chỉ đáng tin khi event đủ và đúng.

Các lỗi dữ liệu thường gặp:

- Không có deployment_started.
- Thiếu deployment_completed sau khi controller restart.
- Event duplicate do retry.
- Timestamp không có timezone.
- occurred_at nằm sau recorded_at quá xa.
- Deployment ID không liên kết với release ID.
- Incident không liên kết với deployment.
- Một service phát version tag, service khác phát digest.
- Một region không gửi telemetry.
- Status bị ghi đè mà không lưu history.

Nên có data quality checks:

- Kiểm tra event bắt buộc theo state transition.
- Kiểm tra timestamp order và duration âm.
- Deduplicate theo event ID.
- Kiểm tra foreign key giữa deployment, change và incident.
- Cảnh báo missing telemetry theo service.
- Lưu trạng thái unknown/pending thay vì tự suy diễn.
- Theo dõi độ trễ ingestion.

Không nên tự điền timestamp còn thiếu bằng thời điểm pipeline kết thúc nếu không có bằng chứng. Đánh dấu dữ liệu incomplete và loại khỏi phép tính tương ứng theo policy.

## 28. Tách thời gian theo region và deployment strategy

Một lần release multi-region có thể triển khai tuần tự. Deployment duration tổng thể có thể dài vì đợi region cuối cùng, trong khi mỗi region riêng hoàn tất nhanh.

Nên đo cả:

- Duration theo từng region.
- Duration toàn release từ region đầu tiên bắt đầu tới region cuối cùng hoàn tất.
- Thời gian chờ giữa các wave.
- Thời gian xác minh sau mỗi wave.
- Thời gian dừng do guardrail hoặc approval.

Tương tự, canary, blue-green và rolling update có cấu trúc duration khác nhau. Với canary, soak time là thời gian quan sát có chủ đích; không nên gộp nó vào thời gian thực thi thuần túy mà không ghi rõ.

Có thể báo cáo rollout execution time và rollout observation time riêng. Điều này giúp nhóm hiểu thời gian dài đến từ thao tác kỹ thuật hay từ yêu cầu an toàn.

## 29. Recovery time cần phân loại theo hành động phục hồi

Các phương án khôi phục có đặc điểm thời gian và rủi ro khác nhau:

- Tắt feature flag.
- Dừng rollout.
- Chuyển traffic về backend cũ.
- Rollback application artifact.
- Rollback config.
- Rollforward hotfix.
- Revert network/IAM policy.
- Khôi phục database hoặc dữ liệu.
- Reconcile message hoặc giao dịch.

Ghi recovery action giúp giải thích vì sao recovery time thay đổi. Ví dụ, một lỗi có thể được giảm thiểu trong 2 phút bằng cách tắt flag, trong khi rollback image mất 12 phút. Một incident khác cần đối soát dữ liệu nên thời gian resolution dài hơn.

Không nên so recovery time giữa các incident mà bỏ qua mức độ nghiêm trọng, phạm vi, loại service và phương án khôi phục.

## 30. Liên kết metric với incident review và cải tiến

Sau mỗi production change gây failure, post-incident review nên cập nhật:

- Deployment/change ID liên quan.
- Thời điểm impact bắt đầu.
- Thời điểm phát hiện và acknowledge.
- Thời điểm mitigation có hiệu lực.
- Thời điểm service restored.
- Recovery action và kết quả.
- Nguyên nhân trực tiếp và yếu tố góp phần.
- Những guardrail hoặc test đã không phát hiện lỗi.
- Việc nào có thể tự động hóa.
- Hành động phòng ngừa và owner.

Không nên chỉ ghi “rollback mất 10 phút”. Cần biết 10 phút gồm phát hiện, quyết định, thực thi hay xác minh. Nếu 7 phút là chờ phê duyệt và 3 phút là thao tác kỹ thuật, cải tiến phù hợp có thể là điều chỉnh approval path cho tình huống khẩn cấp, không phải tối ưu câu lệnh deploy.

Theo dõi action item sau incident để xem change failure rate và recovery time có cải thiện bền vững hay không.

## 31. Ví dụ: pipeline nhanh nhưng recovery kéo dài

Một team triển khai trung bình trong 4 phút, nhưng recovery time khi có lỗi là 55 phút. Điều tra các incident gần đây cho thấy:

- Alert mất 12 phút mới phát hiện lỗi.
- Người trực mất 10 phút xác định release liên quan.
- Quy trình phê duyệt rollback mất 15 phút.
- Artifact và config cũ cần 8 phút để truy xuất.
- Triển khai rollback mất 5 phút.
- Smoke test và xác minh business flow mất 5 phút.

Tổng thời gian là 55 phút. Tối ưu thời gian rollout từ 4 xuống 3 phút sẽ không giải quyết phần lớn vấn đề.

Các cải tiến có thể gồm:

- Gắn release ID vào alert và trace để giảm thời gian điều tra.
- Tự động lưu rollback target và config revision.
- Preflight kiểm tra artifact/identity/network trước khi incident.
- Có quyền emergency approval theo policy.
- Tự động hóa traffic shift và post-rollback verification.
- Diễn tập rollback định kỳ.

Sau cải tiến, cần đo lại từng khoảng để xác nhận bottleneck đã giảm và guardrail vẫn được giữ.

## 32. Thiết kế SLO cho quy trình phát hành

Ngoài SLO của ứng dụng, tổ chức có thể định nghĩa mục tiêu vận hành cho quy trình phát hành.

Ví dụ:

- 95% deployment attempt hoàn tất trong thời gian mục tiêu.
- 99% production change không gây incident cần remediation.
- 90% deployment-related incident được mitigate trong một khoảng thời gian mục tiêu.
- 100% release production có artifact digest và config revision truy xuất được.

Đây là ví dụ minh họa, không phải ngưỡng chung. Mục tiêu phải dựa trên baseline, mức độ quan trọng, lịch sử và rủi ro của service.

Không nên dùng SLO thời gian triển khai để ép nhóm bỏ qua kiểm thử hoặc rút ngắn soak time khi thay đổi có rủi ro cao. Có thể đặt mục tiêu theo service class hoặc deployment strategy khác nhau.

## 33. Checklist đo lường trước khi công bố dashboard

Trước khi dùng metric trong review hoặc governance, nhóm nên xác nhận:

- Đã phân biệt pipeline duration, deployment duration và lead time chưa?
- Đã chọn start/end event cho deployment duration chưa?
- Đã định nghĩa pipeline failure, attempt failure và change failure riêng chưa?
- Numerator và denominator của failure rate có rõ không?
- Đơn vị đo là attempt, release hay production change?
- Canceled, retry, partial rollout và safety abort được phân loại chưa?
- Attribution window và incident linkage có được công bố không?
- Impact start và service restored có định nghĩa nhất quán không?
- Time to detect, mitigate, restore và resolve có được tách không?
- Có báo median, p90/p95 và sample size không?
- Event có deployment ID, release ID, service và environment không?
- Timestamp có timezone, occurred_at và recorded_at không?
- Có xử lý clock skew, duplicate và event đến trễ không?
- Có data quality check và trạng thái unknown không?
- Dashboard có phân đoạn theo service, region, strategy và change type không?
- Có đọc tốc độ cùng failure rate, recovery và SLI/SLO không?
- Có kiểm soát hành vi game metric và audit attribution không?
- Metric catalog có owner và version definition không?

## 34. Kết nối đo lường với phối hợp và quản trị

Deployment duration cho biết thời gian thực thi thay đổi theo contract đã chọn. Failure rate cho biết tỷ lệ thay đổi hoặc attempt không đạt theo một định nghĩa rõ ràng. Recovery time cho biết dịch vụ cần bao lâu để trở lại trạng thái chấp nhận được sau một deployment-related failure. Để ba metric này hữu ích, nhóm cần chuẩn hóa đơn vị đo, event, timestamp, mẫu số, attribution và quy tắc phân loại.

Khi dữ liệu đã nhất quán, nhóm có thể phân rã thời gian để tìm điểm nghẽn, phân đoạn failure theo service/strategy, đánh giá khả năng phục hồi và ưu tiên cải tiến có tác động. Dashboard cần hiển thị phân vị, số mẫu và bối cảnh; incident review cần liên kết deployment với impact và recovery action.

Mục tiêu của đo lường không phải làm cho con số đẹp hơn. Mục tiêu là biết quy trình đang chậm ở đâu, thay đổi nào thường gây lỗi, dịch vụ phục hồi ra sao và tổ chức cần cải thiện khâu nào để phát hành nhanh mà vẫn giữ chất lượng vận hành.

