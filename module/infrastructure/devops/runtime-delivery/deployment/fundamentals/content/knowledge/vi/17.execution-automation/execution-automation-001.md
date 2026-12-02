# Từ thao tác thủ công có hướng dẫn đến quy trình thực thi tự động

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, triển khai ứng dụng gồm nhiều thao tác có quan hệ phụ thuộc: chọn artifact, kiểm tra cấu hình, chuẩn bị môi trường, chạy migration, cập nhật workload, điều phối traffic và xác minh sau phát hành. Khi các bước được thực hiện thủ công theo trí nhớ hoặc qua nhiều công cụ rời rạc, kết quả dễ khác nhau giữa người vận hành, môi trường và từng lần phát hành.

Tự động hóa thực thi giúp biến quy trình đó thành các bước có đầu vào, điều kiện, quyền hạn, kết quả và bằng chứng rõ ràng. Tuy nhiên, tự động hóa không chỉ là đưa một chuỗi lệnh vào script. Một quy trình đáng tin cậy cần biết khi nào được phép chạy, kiểm tra trạng thái trước khi thay đổi, xử lý retry an toàn, dừng khi điều kiện không đạt và xác minh kết quả sau mỗi giai đoạn.

Không phải mọi thao tác đều cần tự động hóa hoàn toàn ngay từ đầu. Một nhóm có thể bắt đầu bằng runbook thủ công có hướng dẫn, tiếp đến là công cụ tạo kế hoạch và kiểm tra trước thao tác, sau đó thêm approval và orchestration, cuối cùng tự động thực thi các bước có rủi ro đã được kiểm soát. Mức tự động hóa cần phù hợp với mức độ lặp lại, khả năng quan sát, tác động và yêu cầu phê duyệt của từng hành động.

Sau bài học này, người học có thể:

- Phân biệt thao tác thủ công, thủ công có hướng dẫn, tự động hóa từng bước và orchestration toàn quy trình.
- Chuyển một runbook triển khai thành workflow có trigger, precondition, approval, execution và verification.
- Thiết kế thao tác idempotent, retry có giới hạn, timeout và kiểm soát thực thi đồng thời.
- Kết hợp con người với automation tại các cổng quyết định quan trọng.
- Tích hợp workflow vào CI/CD mà vẫn giữ kiểm soát artifact, cấu hình, môi trường và quyền truy cập.
- Bảo vệ secret, ghi audit, quan sát tiến trình và phục hồi khi một bước thực thi thất bại.

## 1. Vì sao cần tự động hóa thực thi?

Một quy trình triển khai thường có nhiều bước lặp lại. Ví dụ, mỗi release cần xác minh artifact digest, kiểm tra cấu hình, xác nhận migration, triển khai staging, chạy smoke test, xin phê duyệt production, rollout và kiểm tra sức khỏe sau phát hành.

Nếu mỗi lần phát hành được thực hiện theo cách khác nhau, một số rủi ro dễ xuất hiện:

- Bỏ sót bước vì người vận hành làm theo trí nhớ.
- Dùng nhầm artifact hoặc cấu hình của môi trường khác.
- Chạy lệnh sai thứ tự hoặc lặp lại thao tác không an toàn.
- Không ghi lại ai đã thực hiện, thời điểm nào và kết quả ra sao.
- Phát hiện lỗi muộn vì không có kiểm tra sau từng bước.
- Khó khôi phục vì không biết workflow đã hoàn tất đến đâu.

Tự động hóa giúp chuẩn hóa các bước có thể mô tả và kiểm chứng. Nó giảm thao tác lặp, tăng khả năng tái tạo và cung cấp bằng chứng cho mỗi lần thực thi. Khi có workflow rõ ràng, nhóm cũng có thể đo thời gian từng bước, tỷ lệ thất bại và nguyên nhân thường gặp để cải thiện quy trình.

Tự động hóa không loại bỏ trách nhiệm vận hành. Người sở hữu dịch vụ vẫn cần quyết định mức rủi ro chấp nhận được, điều kiện phát hành và hành động khi hệ thống nằm ngoài trạng thái dự kiến.

## 2. Các mức độ từ thao tác thủ công đến tự động hóa

Có thể xem tự động hóa như một quá trình trưởng thành qua nhiều mức. Một nhóm không cần nhảy thẳng từ thao tác thủ công sang triển khai production hoàn toàn tự động.

| Mức | Cách thực hiện | Đặc điểm | Ví dụ |
|---|---|---|---|
| 1. Thủ công | Người vận hành tự thực hiện từng lệnh | Linh hoạt nhưng phụ thuộc kinh nghiệm và dễ sai khác | Tự đăng nhập server và chạy lệnh deploy |
| 2. Thủ công có hướng dẫn | Runbook, checklist và lệnh mẫu được chuẩn hóa | Con người vẫn thao tác nhưng có thứ tự và tiêu chí rõ | Script preflight hiển thị kết quả, người vận hành xác nhận |
| 3. Tự động hóa từng bước | Công cụ thực hiện các bước xác định, có người khởi chạy hoặc phê duyệt | Giảm thao tác lặp, vẫn giữ điểm kiểm soát | Pipeline build, scan và deploy staging tự động |
| 4. Orchestration có kiểm soát | Workflow điều phối nhiều bước, trạng thái và approval | Tự động phối hợp dependency, retry và xác minh | Pipeline production có approval, canary và health gate |
| 5. Tự động hóa theo policy | Hệ thống tự quyết định trong phạm vi policy đã phê duyệt | Có thể tự dừng, tiếp tục hoặc rollback theo điều kiện | Tự động pause canary khi error rate vượt ngưỡng |

Mức cao hơn không phải lúc nào cũng tốt hơn. Một thao tác phá hủy dữ liệu, thu hồi hạ tầng quan trọng hoặc thay đổi có ảnh hưởng rộng có thể cần phê duyệt con người dù các bước kỹ thuật đã được tự động hóa.

Nên ưu tiên tự động hóa những thao tác lặp lại, có đầu vào rõ, kết quả đo được và cách phục hồi đã được kiểm tra. Các quyết định mơ hồ hoặc phụ thuộc đánh giá nghiệp vụ cần giữ người chịu trách nhiệm trong workflow.

## 3. Runbook là nền tảng của tự động hóa có hướng dẫn

Runbook mô tả cách thực hiện một công việc vận hành. Một runbook tốt không chỉ liệt kê lệnh; nó phải nói rõ điều kiện bắt đầu, đầu vào, kết quả mong đợi, cách xử lý khi lỗi và bằng chứng cần lưu.

Một runbook triển khai nên có:

- **Mục đích và phạm vi:** service, môi trường và loại thay đổi.
- **Owner:** nhóm chịu trách nhiệm và người liên hệ khi sự cố.
- **Preconditions:** artifact đã được kiểm tra, môi trường sẵn sàng, dependency đạt yêu cầu.
- **Inputs:** version, digest, config revision, deployment ID và tham số.
- **Actions:** các bước thực hiện theo thứ tự.
- **Expected results:** trạng thái cần đạt sau mỗi bước.
- **Stop conditions:** điều kiện bắt buộc dừng hoặc chuyển sang incident response.
- **Recovery:** cách retry, rollback, roll-forward hoặc escalation.
- **Audit evidence:** người thực hiện, thời điểm, kết quả và reference liên quan.

Ví dụ, thay vì viết “deploy phiên bản mới”, runbook nên nêu rõ cách xác định artifact đã phê duyệt, cách xác minh digest, cách kiểm tra môi trường, cách cập nhật workload, cách chờ readiness và cách xác nhận traffic thực tế.

Runbook có thể được lưu dưới dạng tài liệu, workflow definition hoặc script có kiểm tra. Khi chuyển sang automation, mỗi bước trong runbook cần được biến thành một thao tác có đầu vào và kết quả máy có thể xác minh.

## 4. Thiết kế workflow thực thi

Một workflow thực thi có thể được mô hình hóa thành chuỗi bước có trạng thái. Mỗi bước nhận dữ liệu từ bước trước, kiểm tra điều kiện và trả về kết quả.

Một cấu trúc tổng quát:

1. **Trigger:** sự kiện khởi chạy, ví dụ release được tạo hoặc người có quyền yêu cầu deploy.
2. **Context:** service, môi trường, release ID, artifact digest và config revision.
3. **Preflight:** kiểm tra quyền, trạng thái môi trường, quota, dependency và policy.
4. **Plan:** xác định thay đổi dự kiến và các tài nguyên bị ảnh hưởng.
5. **Approval:** yêu cầu người có thẩm quyền chấp thuận nếu policy quy định.
6. **Execution:** thực hiện thay đổi theo thứ tự dependency.
7. **Verification:** kiểm tra trạng thái thực tế và tiêu chí sức khỏe.
8. **Completion:** ghi release record, audit event và kết quả.
9. **Recovery:** chuyển sang nhánh xử lý lỗi nếu một bước thất bại.

~~~mermaid
flowchart TD
    A["Trigger: release request"] --> B["Nạp context và artifact identity"]
    B --> C["Preflight và policy checks"]
    C --> D{"Preflight đạt?"}
    D -->|Không| X["Dừng và ghi lý do"]
    D -->|Có| E["Tạo execution plan"]
    E --> F{"Cần approval?"}
    F -->|Có| G["Chờ người có thẩm quyền"]
    G --> H{"Được duyệt?"}
    H -->|Không| X
    H -->|Có| I["Thực thi theo dependency"]
    F -->|Không| I
    I --> J["Health gate và smoke test"]
    J --> K{"Xác minh đạt?"}
    K -->|Không| L["Recovery / rollback / escalation"]
    K -->|Có| M["Ghi audit và release record"]
~~~

Workflow nên biểu diễn trạng thái như Pending, Running, WaitingApproval, Succeeded, Failed, Cancelled hoặc RecoveryRequired. Trạng thái giúp người vận hành biết quy trình đang dừng ở đâu và có thể tiếp tục từ bước nào.

Không nên chỉ lưu một cờ “pipeline thành công/thất bại”. Khi workflow gồm nhiều thao tác, cần ghi kết quả riêng cho từng bước để tránh chạy lại toàn bộ quy trình một cách mù quáng.

## 5. Preflight, plan và dry-run

Trước khi thay đổi môi trường, automation nên xác minh điều kiện và trình bày kế hoạch. Đây là cách phát hiện lỗi đầu vào trước khi tạo tác động.

**Preflight** có thể kiểm tra:

- Người hoặc service identity có quyền thực hiện không.
- Artifact tồn tại, digest đúng và chữ ký hợp lệ.
- Config revision đã được phê duyệt.
- Môi trường đích đúng service, region và account.
- Quota, capacity và dependency đủ điều kiện.
- Migration tương thích với phiên bản đang chạy.
- Không có deployment khác đang giữ lock hoặc thay đổi cùng tài nguyên.
- Change window và approval policy đã được đáp ứng.

**Plan** mô tả những gì workflow dự định thay đổi: workload nào, số replica, image digest, route, migration hoặc resource nào sẽ bị tác động.

**Dry-run** kiểm tra hoặc mô phỏng một thao tác mà không áp dụng thay đổi thật, nếu công cụ hỗ trợ. Dry-run hữu ích để xem phạm vi tác động nhưng không bảo đảm trạng thái môi trường sẽ không thay đổi giữa lúc plan và apply. Vì vậy, thao tác thực tế vẫn cần kiểm tra lại các điều kiện quan trọng ngay trước khi áp dụng.

Với hạ tầng khai báo, plan có thể hiển thị resource sẽ tạo, cập nhật hoặc xóa. Với deployment, plan có thể hiển thị image digest, config revision, rollout strategy và số lượng workload dự kiến. Người phê duyệt nên nhìn thấy thông tin đủ để đánh giá phạm vi và rủi ro.

## 6. Idempotency và thực thi an toàn khi retry

Một workflow có thể bị gián đoạn vì timeout, mất kết nối, worker restart hoặc người vận hành khởi chạy lại. Nếu thao tác không idempotent, retry có thể tạo tài nguyên trùng, gửi giao dịch lặp hoặc áp dụng thay đổi nhiều lần.

**Idempotency** nghĩa là khi cùng một yêu cầu được thực hiện lại với cùng định danh, trạng thái cuối vẫn tương đương với việc thực hiện một lần, trong phạm vi mà thao tác hỗ trợ.

Các cách thiết kế:

- Gắn execution ID hoặc idempotency key cho mỗi yêu cầu.
- Kiểm tra trạng thái hiện tại trước khi tạo hoặc cập nhật tài nguyên.
- Dùng upsert hoặc thao tác khai báo desired state thay vì lệnh tạo mù.
- Lưu kết quả từng bước để biết thao tác đã hoàn tất hay chưa.
- Dùng unique constraint hoặc deduplication cho các sự kiện có thể gửi lặp.
- Thiết kế cleanup và rollback có thể chạy lại an toàn.
- Phân biệt timeout không rõ kết quả với thao tác chắc chắn thất bại.

Ví dụ, nếu lệnh deploy bị timeout sau khi server đã nhận yêu cầu, client không biết rollout đã bắt đầu hay chưa. Thay vì gửi một deployment mới với ID khác, workflow nên truy vấn deployment ID hiện tại và kiểm tra trạng thái thực tế trước khi quyết định retry.

Idempotency không có nghĩa là mọi thao tác đều có thể chạy vô hạn. Một migration phá hủy hoặc gửi email/notification có thể không idempotent tự nhiên; cần thiết kế guard, version record hoặc deduplication cụ thể.

## 7. Retry, timeout và kiểm soát lỗi tạm thời

Automation cần phân biệt lỗi tạm thời với lỗi không thể khắc phục bằng retry.

| Loại lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Tạm thời | API timeout, rate limit, node đang khởi tạo | Retry có giới hạn và backoff |
| Điều kiện chưa đạt | Dependency chưa Ready, quota tạm thời chưa cấp | Chờ trong thời hạn, kiểm tra lại |
| Lỗi cấu hình | Thiếu secret, sai endpoint, schema không hợp lệ | Dừng và yêu cầu sửa đầu vào |
| Lỗi quyền | Service identity không có permission | Dừng, báo owner hoặc IAM |
| Lỗi logic | Migration sai, artifact không tương thích | Dừng và chuyển sang xử lý kỹ thuật |
| Kết quả không xác định | Client timeout nhưng server có thể đã áp dụng thay đổi | Truy vấn trạng thái trước khi retry |

Retry nên có số lần tối đa, khoảng chờ tăng dần (exponential backoff) và jitter để nhiều worker không đồng loạt thử lại. Timeout cần được đặt cho từng bước và toàn workflow; không để một bước chờ vô hạn.

Khi hết retry, workflow cần chuyển sang trạng thái Failed hoặc RecoveryRequired và giữ lại bằng chứng. Không nên tiếp tục các bước phụ thuộc vào kết quả chưa xác định.

Một bước retry chỉ an toàn khi biết thao tác đó có thể lặp hoặc đã kiểm tra trạng thái trước khi chạy lại.

## 8. Orchestration và quản lý dependency giữa các bước

Automation thực hiện một hành động; orchestration điều phối nhiều hành động theo quan hệ phụ thuộc, điều kiện và trạng thái. Một quy trình triển khai có thể gồm nhiều nhánh độc lập nhưng vẫn phải tuân thủ thứ tự.

Ví dụ:

- Kiểm tra artifact và kiểm tra approval có thể chạy song song.
- Migration expand phải hoàn tất trước khi deploy code phụ thuộc schema mới.
- Deploy staging phải hoàn tất trước smoke test staging.
- Production rollout phải chờ approval.
- Traffic shift chỉ được thực hiện khi phiên bản mới Ready.
- Cleanup phiên bản cũ chỉ diễn ra sau khi xác minh hoàn tất.

Có thể biểu diễn workflow dưới dạng DAG (Directed Acyclic Graph), trong đó mỗi node là một tác vụ và cạnh biểu thị dependency. Orchestrator chỉ chạy node khi các điều kiện tiền nhiệm đã hoàn tất.

Các quyết định thiết kế:

- Bước nào có thể chạy song song?
- Bước nào cần tuần tự để tránh xung đột?
- Tài nguyên nào cần lock?
- Nếu một nhánh thất bại, nhánh khác có tiếp tục không?
- Có thể resume từ checkpoint nào?
- Bước nào cần approval?
- Có giới hạn concurrency giữa nhiều release không?

Không nên song song hóa các bước chỉ vì chúng độc lập về mặt script. Hai bước có thể cùng thay đổi database, DNS hoặc cùng dùng một lock; cần đánh giá tác động lên trạng thái chung trước khi chạy đồng thời.

## 9. Human-in-the-loop và cổng phê duyệt

Tự động hóa có thể thực hiện thao tác kỹ thuật, nhưng một số quyết định cần người chịu trách nhiệm xác nhận. Human-in-the-loop đặt con người vào đúng điểm có ý nghĩa trong workflow.

Các trường hợp thường cần approval:

- Phát hành production.
- Thay đổi schema có nguy cơ mất dữ liệu.
- Xóa hoặc thu hồi tài nguyên quan trọng.
- Thay đổi network, IAM hoặc secret.
- Mở rộng traffic từ canary lên toàn bộ người dùng.
- Kích hoạt rollback dữ liệu hoặc restore backup.
- Thực hiện thao tác ngoài change window.

Một approval tốt cần hiển thị:

- Service và môi trường.
- Release ID, artifact digest và config revision.
- Thay đổi dự kiến và phạm vi tác động.
- Kết quả preflight, test và security scan.
- Metric hiện tại và trạng thái dependency.
- Người yêu cầu, thời điểm và hạn phê duyệt.
- Các hành động có thể thực hiện sau khi duyệt.

Approval phải gắn với đúng execution plan. Nếu artifact digest hoặc config revision thay đổi sau khi duyệt, approval cũ không nên tự động áp dụng cho kế hoạch mới.

Có thể áp dụng separation of duties: người tạo release không phải là người duy nhất có thể phê duyệt thay đổi production. Quy tắc cụ thể phụ thuộc mức rủi ro và governance của tổ chức.

## 10. Tích hợp tự động hóa vào CI/CD

CI/CD pipeline là nơi thường bắt đầu tự động hóa thực thi vì nó đã có trigger, artifact, test result và release metadata.

Một pipeline triển khai có thể gồm:

1. Kiểm tra source và chạy test.
2. Build artifact một lần.
3. Gắn version, digest và provenance.
4. Chạy security scan và kiểm tra chữ ký.
5. Deploy integration hoặc staging.
6. Chạy smoke test và acceptance test.
7. Tạo execution plan cho production.
8. Chờ approval theo policy.
9. Deploy bằng cùng artifact digest.
10. Theo dõi rollout và health gate.
11. Ghi release record và thông báo kết quả qua hệ thống được phép.

Ví dụ workflow YAML mang tính khái niệm:

~~~yaml
pipeline:
  name: checkout-release
  inputs:
    service: checkout-api
    environment: production
    artifact_digest: required

  stages:
    - name: preflight
      run:
        - verify_artifact_digest
        - verify_signature
        - validate_config_revision
        - check_environment_capacity

    - name: staging
      run:
        - deploy_same_digest
        - run_smoke_tests
        - verify_business_flows

    - name: production_plan
      run:
        - generate_change_plan
        - evaluate_release_policy

    - name: production_approval
      approval:
        required: true
        role: production_release_approver

    - name: production_rollout
      run:
        - deploy_same_digest
        - wait_for_readiness
        - shift_traffic_gradually
        - verify_sli_gates

    - name: completion
      run:
        - record_release
        - store_execution_audit
~~~

Cú pháp trên là ví dụ mô tả cấu trúc, không phải file chạy trực tiếp trên một CI provider. Khi triển khai thật, cần dùng cú pháp và cơ chế bảo vệ của nền tảng cụ thể.

Pipeline nên truyền artifact digest và release metadata giữa các stage. Không build lại artifact ở production stage nếu mục tiêu là promote cùng gói đã kiểm tra. Secret cần được cấp qua identity hoặc secret provider của CI/CD, không lưu trong YAML hoặc log.

## 11. Bảo vệ quyền thực thi và secret

Automation có thể thực hiện nhiều thao tác nhanh hơn con người, vì vậy quyền của automation cần được giới hạn cẩn thận. Một pipeline có quyền quản trị toàn bộ cloud account có thể gây tác động lớn nếu workflow hoặc credential bị lạm dụng.

Các nguyên tắc bảo vệ:

- Cấp quyền tối thiểu theo service, môi trường và loại hành động.
- Dùng workload identity hoặc credential ngắn hạn khi có thể.
- Tách identity build, deploy staging và deploy production.
- Giới hạn quyền đọc/ghi artifact registry.
- Yêu cầu approval cho thao tác có tác động lớn.
- Không truyền secret qua command line hoặc log nếu có cách an toàn hơn.
- Mask hoặc redact giá trị nhạy cảm trong output.
- Lưu audit cho thay đổi IAM, config, flag và resource.
- Đặt policy chặn xóa nhầm production hoặc shared resource.
- Thường xuyên rà soát quyền của service account và runner.

Automation nên nhận secret tại thời điểm thực thi từ secret manager hoặc identity provider. Artifact và workflow definition chỉ nên chứa tham chiếu, không chứa giá trị bí mật.

Cần tách quyền đọc trạng thái khỏi quyền thay đổi trạng thái. Một bước preflight có thể chỉ cần quyền đọc; bước deploy mới cần quyền ghi. Điều này giảm phạm vi ảnh hưởng nếu một phần workflow bị xâm phạm.

## 12. Quan sát, audit và khả năng truy vết

Một workflow tự động chỉ hữu ích khi người vận hành biết nó đang làm gì, đã làm gì và vì sao dừng.

Mỗi execution nên có một định danh duy nhất và ghi nhận:

- Trigger và người hoặc hệ thống khởi chạy.
- Service, môi trường và release ID.
- Artifact digest, config revision và migration version.
- Phiên bản workflow definition.
- Thời điểm bắt đầu/kết thúc từng bước.
- Kết quả preflight, approval và policy evaluation.
- Retry count, timeout và lỗi.
- Resource ID hoặc deployment ID bị tác động.
- Health check và kết quả sau rollout.
- Recovery action nếu có.

Các chỉ số vận hành hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Execution success rate | Tỷ lệ workflow hoàn tất thành công |
| Step failure rate | Bước thường xuyên gây lỗi |
| Lead time | Thời gian từ yêu cầu đến khi hoàn tất |
| Manual intervention rate | Tỷ lệ workflow cần người can thiệp |
| Retry rate | Tần suất lỗi tạm thời |
| Approval wait time | Thời gian chờ phê duyệt |
| Recovery duration | Thời gian xử lý sau khi workflow thất bại |
| Drift rate | Tần suất trạng thái thực tế lệch với trạng thái mong muốn |

Log cần có correlation ID để liên kết pipeline, deployment event, cloud operation và telemetry của ứng dụng. Không ghi secret hoặc payload nhạy cảm vào audit. Audit cần được bảo vệ khỏi sửa/xóa trái phép và giữ theo retention policy.

## 13. Xử lý lỗi, resume và phục hồi

Workflow có thể thất bại sau khi một số bước đã hoàn tất. Vì vậy, hệ thống cần biết trạng thái từng bước và cách tiếp tục mà không gây tác động lặp.

Một cách xử lý:

1. Dừng các bước phụ thuộc vào bước thất bại.
2. Xác định lỗi tạm thời, lỗi đầu vào, lỗi quyền hay lỗi logic.
3. Truy vấn trạng thái thực tế của tài nguyên bị tác động.
4. Kiểm tra bước đã hoàn tất một phần hay chưa.
5. Retry nếu thao tác idempotent và lỗi có thể khắc phục.
6. Resume từ checkpoint nếu trạng thái đã được xác minh.
7. Thực hiện compensation hoặc rollback nếu workflow đã tạo tác động không mong muốn.
8. Ghi RecoveryRequired nếu cần người có thẩm quyền xử lý.

Không phải mọi workflow đều có rollback tự động. Ví dụ, nếu một migration đã ghi dữ liệu mới, việc chạy lại migration ngược có thể làm mất thông tin. Nếu gửi thông báo hoặc gọi API bên ngoài, thao tác bù có thể là gửi một sự kiện sửa sai thay vì xóa dấu vết cũ.

Nên phân biệt:

- **Retry:** thực hiện lại cùng một thao tác sau lỗi tạm thời.
- **Resume:** tiếp tục workflow từ bước đã xác minh hoàn tất.
- **Compensation:** thực hiện hành động bù để xử lý tác động đã xảy ra.
- **Rollback:** đưa hệ thống về phiên bản hoặc trạng thái trước nếu điều đó an toàn.
- **Roll-forward:** áp dụng thay đổi mới để sửa trạng thái hiện tại.

Runbook cần nêu rõ phương án cho từng bước có tác động lớn. Không nên để automation tự suy đoán cách đảo ngược một thao tác không có semantics đảo ngược.

## 14. Chuyển đổi dần từ quy trình thủ công sang tự động

Một nhóm có thể triển khai tự động hóa theo lộ trình:

**Giai đoạn 1 — Chuẩn hóa thủ công:** thống nhất runbook, checklist, tham số và tiêu chí thành công. Ghi lại thời gian và lỗi thường gặp.

**Giai đoạn 2 — Tự động hóa kiểm tra:** tạo script preflight, validate config, verify artifact và dry-run. Người vận hành vẫn quyết định và thực hiện bước thay đổi.

**Giai đoạn 3 — Tự động hóa thao tác lặp:** cho pipeline deploy staging, chạy test và ghi release metadata. Các bước production vẫn có approval.

**Giai đoạn 4 — Orchestration:** liên kết các bước, dependency, retry, checkpoint, approval và recovery thành workflow có trạng thái.

**Giai đoạn 5 — Policy-based execution:** tự động tiếp tục, dừng hoặc rollback trong phạm vi policy đã được kiểm tra. Giữ approval cho các hành động vượt ngưỡng rủi ro.

Ở mỗi giai đoạn, nên so sánh kết quả với quy trình cũ: tỷ lệ lỗi, thời gian thực hiện, số lần can thiệp và khả năng truy vết. Chỉ nâng mức tự động hóa khi nhóm hiểu rõ các lỗi có thể xảy ra và có cách phục hồi phù hợp.

## 15. Ví dụ: chuyển release thủ công sang workflow có hướng dẫn

Một nhóm trước đây triển khai checkout API bằng cách người trực tự chọn image tag, đăng nhập cluster, chạy lệnh cập nhật, chờ Pod Ready rồi kiểm tra log. Quy trình mới được chuyển đổi theo từng bước.

**Ban đầu:** runbook yêu cầu nhập service, môi trường và version; người vận hành kiểm tra release ticket, artifact và cấu hình bằng checklist.

**Bước tự động hóa đầu tiên:** script preflight đọc release metadata, xác minh artifact digest, kiểm tra config revision và hiển thị deployment plan. Script không thay đổi môi trường.

**Bước tiếp theo:** pipeline tự deploy staging bằng digest đã phê duyệt, chạy smoke test và lưu kết quả. Nếu test thất bại, workflow dừng.

**Production execution:** pipeline tạo plan, kiểm tra change window và yêu cầu production approver. Sau approval, workflow triển khai cùng digest, chờ readiness và chuyển traffic theo từng bước.

**Verification:** hệ thống theo dõi error rate, latency, business success và dependency health. Nếu vượt ngưỡng, workflow pause rollout và chuyển sang recovery runbook.

**Completion:** release record lưu artifact digest, config revision, approval, thời điểm và kết quả. Người vận hành chỉ cần xử lý ngoại lệ thay vì tự chạy từng lệnh.

Quy trình mới giảm thao tác thủ công nhưng vẫn giữ con người tại cổng quyết định production. Sau khi workflow được diễn tập đủ và policy rõ ràng, một số bước có thể được tự động hóa thêm.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Tự động hóa một quy trình chưa được chuẩn hóa | Script tái tạo sai sót và khác biệt hiện tại | Chuẩn hóa runbook trước |
| Viết một script dài không có trạng thái | Khó resume và khó xác định bước đã chạy | Chia thành task có kết quả và checkpoint |
| Retry mọi lỗi | Lặp thao tác phá hủy hoặc che lỗi cấu hình | Phân loại lỗi và giới hạn retry |
| Không dùng idempotency key | Tạo tài nguyên hoặc giao dịch trùng | Định danh execution và deduplicate |
| Bỏ qua dry-run hoặc plan | Không biết phạm vi thay đổi trước khi apply | Hiển thị plan và kiểm tra lại precondition |
| Approval không gắn với artifact cụ thể | Kế hoạch có thể đổi sau khi duyệt | Gắn approval với digest, config và execution plan |
| Dùng credential quản trị rộng | Tăng phạm vi ảnh hưởng khi runner bị xâm phạm | Least privilege và identity riêng |
| Ghi secret vào log | Lộ credential qua pipeline output | Secret provider và redaction |
| Không kiểm tra trạng thái sau timeout | Retry có thể chạy lặp một thao tác đã thành công | Query trạng thái trước retry |
| Tự động rollback mọi lỗi | Có thể gây mất dữ liệu hoặc đưa bản lỗi bảo mật trở lại | Chọn recovery theo loại thay đổi |
| Không ghi audit | Khó điều tra và xác định trách nhiệm | Execution ID và audit record |
| Tự động hóa hoàn toàn quá sớm | Lỗi có thể lan rộng trước khi phát hiện | Tăng mức tự động hóa theo bằng chứng |

## 17. Checklist thiết kế workflow thực thi

### Thiết kế quy trình

- [ ] Mục đích, phạm vi và owner được xác định.
- [ ] Trigger và đầu vào được xác thực.
- [ ] Mỗi bước có precondition và expected result.
- [ ] Dependency và thứ tự chạy được mô tả.
- [ ] Workflow có trạng thái, checkpoint và khả năng resume.
- [ ] Có điều kiện stop, cancel và recovery.

### An toàn thực thi

- [ ] Thao tác có thể retry được thiết kế idempotent.
- [ ] Retry, backoff và timeout có giới hạn.
- [ ] Có lock hoặc concurrency control cho tài nguyên dùng chung.
- [ ] Dry-run/plan được dùng khi phù hợp.
- [ ] Approval gắn với đúng execution plan và artifact identity.
- [ ] Có giới hạn blast radius và policy bảo vệ production.

### Bảo mật và audit

- [ ] Service identity có least privilege.
- [ ] Secret được lấy từ provider an toàn và không xuất hiện trong log.
- [ ] Build, staging và production có quyền riêng phù hợp.
- [ ] Thay đổi có actor, timestamp và execution ID.
- [ ] Audit record được bảo vệ và lưu theo retention policy.

### Xác minh và cải tiến

- [ ] Có health gate và business verification sau thay đổi.
- [ ] Metric và log liên kết với release ID.
- [ ] Có hướng dẫn xử lý từng loại lỗi.
- [ ] Đã diễn tập retry, resume và recovery.
- [ ] Theo dõi success rate, failure rate và manual intervention.
- [ ] Có kế hoạch dọn dẹp workflow và runbook đã lỗi thời.

## 18. Kết luận

Tự động hóa thực thi đáng tin cậy bắt đầu từ quy trình được chuẩn hóa và có thể kiểm chứng. Runbook cung cấp hướng dẫn; preflight và plan giúp phát hiện vấn đề trước khi thay đổi; automation thực hiện các bước lặp; orchestration quản lý dependency và trạng thái; approval giữ con người tại các quyết định có rủi ro; audit và observability cung cấp bằng chứng sau mỗi lần chạy.

Khi workflow có idempotency, retry có giới hạn, quyền tối thiểu, checkpoint và phương án recovery rõ ràng, nhóm có thể chuyển dần từ thao tác thủ công sang quy trình tự động mà vẫn kiểm soát được tác động. Mục tiêu là làm cho mỗi lần thực thi có thể lặp lại, giải thích, xác minh và phục hồi khi cần.
