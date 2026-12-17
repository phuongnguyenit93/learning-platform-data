# Quản lý phê duyệt theo mức ảnh hưởng của thay đổi

## 1. Vì sao pipeline dữ liệu cần phê duyệt dựa trên tác động?

Trong phát triển phần mềm, một pull request (PR) nhỏ có thể được hợp nhất sau khi kiểm thử. Với **Data Engineering**, thay đổi chỉ vài dòng SQL cũng có thể khiến doanh thu của nhiều báo cáo thay đổi, làm hỏng hợp đồng dữ liệu hoặc tái xử lý hàng tỷ bản ghi. Ngược lại, một sửa đổi mô tả cột có thể có rủi ro thấp và không cần chờ hội đồng phê duyệt lớn.

Ví dụ:

- Sửa chính tả phần mô tả model dbt, không thay đổi câu truy vấn hoặc contract.
- Thêm một cột nullable vào bảng lakehouse mà các consumer đã được kiểm tra tương thích.
- Đổi định nghĩa `net_revenue` từ “trừ hoàn tiền” thành “không trừ hoàn tiền”, nhưng vẫn giữ tên và kiểu cột.
- Sửa checkpoint của một job Spark Structured Streaming đang chạy production.
- Backfill 90 ngày dữ liệu vào fact table dùng cho báo cáo tài chính.
- Cấp thêm quyền đọc cột định danh khách hàng cho service account mới.

Các thay đổi trên không nên đi qua cùng một cơ chế phê duyệt. **Quản lý phê duyệt theo mức ảnh hưởng của thay đổi** (risk-/impact-based change approval) là quy trình xác định phạm vi, hậu quả và khả năng khôi phục của thay đổi, rồi lựa chọn **người phê duyệt, bằng chứng kiểm tra, điều kiện triển khai và theo dõi sau triển khai** tương ứng.

Trong chương **CI và triển khai**, bài học này áp dụng cho module `DATA_ENGINEERING`: thiết kế warehouse/lakehouse, ingestion batch/streaming, biến đổi bằng dbt và Spark, điều phối tác vụ, chất lượng dữ liệu, lineage, bảo mật và DataOps.

Sau bài học, người học có thể:

1. Phân biệt phê duyệt mã nguồn, phê duyệt phát hành và phê duyệt thao tác dữ liệu có tác động lớn.
2. Thiết kế bộ tiêu chí phân loại rủi ro có điều kiện bắt buộc, dựa trên cả schema và **ngữ nghĩa nghiệp vụ**.
3. Tích hợp phân loại tác động với pull request, CI/CD, catalog, data contract, test và chính sách quản trị.
4. Gắn quyền phê duyệt với vai trò phù hợp, lưu bằng chứng bất biến theo từng phiên bản phát hành.
5. Thực hiện triển khai có kiểm soát, giám sát, rollback và xử lý ngoại lệ hoặc khẩn cấp.

## 2. Những đối tượng nào cần được phê duyệt?

**Không nên xem “PR đã được approve” là đồng nghĩa “dữ liệu production có thể thay đổi ngay”.** Có ít nhất bốn quyết định tách biệt:

| Quyết định | Câu hỏi cần trả lời | Bằng chứng tiêu biểu |
| --- | --- | --- |
| **Code review / merge approval** | Code và định nghĩa dữ liệu có hợp lệ, dễ hiểu, an toàn để tích hợp? | PR diff, review, unit test, static checks |
| **Release / deployment approval** | Chính artifact và cấu hình đã kiểm thử có được triển khai vào môi trường đích không? | Artifact digest, environment, staging result, change window |
| **Data operation approval** | Có được backfill, replay, xóa partition, sửa dữ liệu lịch sử hoặc đổi quyền đang hoạt động không? | Dataset/partition, số bản ghi ước tính, dry-run, backup/checkpoint, rollback |
| **Exception / emergency approval** | Có được bỏ qua một gate hoặc triển khai khẩn cấp theo quy trình đã công bố không? | Incident ID, người có thẩm quyền, thời hạn, hậu kiểm |

Một PR có thể chứa nhiều tác động: cập nhật model dbt, thay đổi schema bảng và lịch Airflow; do đó **mức phê duyệt của PR hoặc release phải bao phủ tác động nghiêm trọng nhất**. Nếu cùng một đợt triển khai gồm các thay đổi độc lập, có thể chia release để giảm phạm vi và phê duyệt riêng.

Điểm phân biệt quan trọng:

- **Ý định được duyệt:** SQL/manifest/config của phiên bản đề xuất.
- **Artifact thực được triển khai:** image, package, dbt manifest, Spark JAR hoặc phiên bản job cụ thể.
- **Trạng thái dữ liệu thực sau triển khai:** schema, kết quả bảng, offset/checkpoint, chất lượng và freshness.
- **Thao tác thủ công:** quyền truy cập, chạy lại job, backfill hoặc migration ngoài pipeline tiêu chuẩn.

Các đối tượng này phải liên kết được với nhau qua commit SHA, artifact digest, release ID, run ID và audit trail.

## 3. Khung đánh giá tác động của thay đổi dữ liệu

Chỉ dùng số dòng code hoặc số file thay đổi sẽ đánh giá sai rủi ro. Nên xét nhiều chiều, ít nhất:

| Chiều tác động | Câu hỏi đánh giá | Ví dụ rủi ro cao |
| --- | --- | --- |
| **Hợp đồng & schema** | Có xóa/đổi tên trường, đổi kiểu, khóa, grain hoặc nullability? | Bỏ cột đang được dashboard đọc |
| **Ngữ nghĩa & tính đúng** | Công thức, bộ lọc, đơn vị, múi giờ hoặc định nghĩa chỉ số thay đổi? | Doanh thu chuyển từ net sang gross |
| **Phạm vi downstream** | Bao nhiêu pipeline, dashboard, dịch vụ, đối tác có thể bị ảnh hưởng? | Fact table cấp dữ liệu cho báo cáo trọng yếu |
| **Bảo mật & quản trị** | Có PII, quyền IAM, masking, retention, export hoặc chia sẻ ra ngoài? | Tắt masking trên cột khách hàng |
| **Vận hành & SLO** | Freshness, lịch chạy, chi phí, hiệu năng hoặc độ ổn định bị ảnh hưởng? | Streaming đổi watermark khiến dữ liệu trễ |
| **Khả năng phục hồi** | Có thể đảo ngược an toàn và nhanh không? | Ghi đè partition lịch sử không có snapshot/backup |
| **Quy mô thay đổi dữ liệu** | Đọc/ghi bao nhiêu ngày, partition, hàng, byte hoặc topic? | Backfill nhiều năm vào bảng production |
| **Mức độ quan sát** | Lineage, consumer inventory, tests, runbook có đủ tin cậy? | Không biết ai đang dùng bảng đích |

**Unknown cũng là một rủi ro.** Nếu chưa biết bảng có downstream hay không, không thể mặc định “không ảnh hưởng” chỉ vì catalog không hiển thị lineage. Cần kiểm tra usage logs, lịch chạy, ownership và consumer do nhóm khác duy trì.

### Lưu ý về dữ liệu lịch sử

Thay đổi có thể tác động **dữ liệu mới, dữ liệu cũ hoặc cả hai**:

- Thay SQL của job hằng ngày thường ảnh hưởng bản ghi mới, nhưng có thể thay cách tính khi chạy lại các partition.
- Thay schema bảng hoặc view có thể khiến truy vấn vào dữ liệu lịch sử đổi hành vi ngay lập tức.
- Backfill làm thay đổi dữ liệu quá khứ và có thể kích hoạt lại báo cáo đối soát, gửi sự kiện hoặc mô hình downstream.
- Thay retention hoặc xóa snapshot có thể làm mất khả năng rollback, ngay cả khi dữ liệu hiện tại còn đọc được.

Do đó, mô tả thay đổi cần nêu rõ **cửa sổ thời gian, dataset/version, consumer và kết quả kỳ vọng**.

## 4. Ma trận mức ảnh hưởng R0–R3

Bảng dưới là **quy ước nội bộ minh họa** để dạy cách thiết kế approval policy, không phải tiêu chuẩn bắt buộc của một nền tảng CI/CD.

| Mức | Đặc trưng | Ví dụ | Điều kiện phê duyệt tham khảo |
| --- | --- | --- | --- |
| **R0 — Rất thấp** | Tài liệu hoặc cấu hình không ảnh hưởng dữ liệu/quyền/triển khai | Sửa mô tả không đổi schema hoặc semantics | CI tài liệu, một reviewer theo quy ước nhóm; có thể tự động merge khi policy cho phép |
| **R1 — Thấp** | Thay đổi tương thích, phạm vi nhỏ, khôi phục đơn giản | Thêm cột optional đã kiểm tra; tối ưu job không đổi contract | Code owner + test tự động + smoke sau deploy |
| **R2 — Trung bình/cao** | Có khả năng ảnh hưởng downstream hoặc SLO; cần kiểm tra phối hợp | Đổi lịch/partition, nâng version Spark connector, backfill giới hạn | Data product owner và vận hành; staging, impact analysis, kế hoạch rollback, có thể yêu cầu consumer xác nhận |
| **R3 — Nghiêm trọng** | Breaking/đổi semantics trọng yếu, thay quyền nhạy cảm, dữ liệu quy mô lớn, rollback khó | Đổi định nghĩa KPI tài chính, bỏ cột dùng chung, xóa lịch sử, cấp quyền PII | Owner nghiệp vụ/consumer liên quan, Data Platform và Security/Governance theo phạm vi; phê duyệt phát hành tách biệt, kế hoạch giảm thiểu và giám sát chặt |

Việc gọi R2 là “trung bình/cao” chỉ để phân biệt R1/R3; tổ chức có thể đổi nhãn, nhưng **điều kiện xử lý phải xác định được bằng quy tắc**. Reviewer của R0 vẫn cần phù hợp với quy định repository; không suy rằng “rủi ro thấp” đồng nghĩa bỏ qua mọi kiểm tra.

### Điều kiện nâng mức bắt buộc (hard triggers)

Một số thay đổi **tối thiểu phải đánh giá ở R3**, bất kể tổng điểm rủi ro thấp:

1. Sửa nghĩa chỉ số tài chính hoặc business contract cốt lõi, đổi grain/đơn vị/múi giờ của dataset trọng yếu.
2. Đổi/xóa schema không tương thích đối với consumer production chưa được chuyển đổi.
3. Tạo/mở rộng quyền truy cập PII hoặc dữ liệu hạn chế, thay masking/row policy hay cơ chế audit.
4. Xóa/ghi đè dữ liệu production trọng yếu khi chưa chứng minh điểm khôi phục phù hợp.
5. Thay checkpoint, event key, logic exactly-once/dedup hoặc stateful processing khiến streaming có nguy cơ mất/trùng dữ liệu.
6. Tắt hoặc hạ cấp gate chất lượng, kiểm tra hợp đồng, retention hoặc logging bắt buộc.
7. Không rõ phạm vi downstream của thay đổi có thể ảnh hưởng nghiêm trọng đến dữ liệu trọng yếu.

Hard trigger có thể được xử lý qua cơ chế ngoại lệ được phê duyệt; **không hạ mức tự động chỉ vì một người đánh dấu thay đổi là “safe”**.

### Tại sao rollback ảnh hưởng đến mức phê duyệt?

Một phép đổi view logic có thể rollback nhanh bằng cách trỏ view về bản đã kiểm thử. Nhưng nếu pipeline đã ghi lại các partition và kích hoạt downstream, rollback code đơn thuần **không tự phục hồi dữ liệu**. Rủi ro cần đánh giá theo **khả năng khôi phục toàn bộ tác động**, không chỉ thời gian redeploy.

## 5. Chấm điểm hỗ trợ phân loại (không thay thế hard triggers)

Có thể dùng thang điểm đơn giản để sắp mức xử lý. Ví dụ mỗi chiều có điểm 0–3:

| Chiều | 0 | 1 | 2 | 3 |
| --- | --- | --- | --- | --- |
| Phạm vi consumer | Không có consumer bên ngoài nhóm | Một consumer không trọng yếu | Nhiều consumer | Consumer trọng yếu/đối tác ngoài |
| Tác động dữ liệu | Chỉ metadata | Additive, không đổi kết quả cũ | Đổi một phần kết quả/partition | Đổi nghĩa, grain hoặc xóa dữ liệu lớn |
| Vận hành/SLO | Không đổi | Tài nguyên có rủi ro thấp | Có thể ảnh hưởng freshness | Có nguy cơ gián đoạn nghiêm trọng |
| Phục hồi | Đảo ngược an toàn đã kiểm chứng | Rollback đơn giản | Cần backfill/đối soát | Khó khôi phục hoặc chưa có bằng chứng |

Tổng điểm `S = C + D + O + R` trong khoảng **0–12**. Quy tắc minh họa:

- `0–2`: ứng viên R0/R1, nhưng thay đổi có hành vi mới vẫn cần kiểm tra.
- `3–5`: tối thiểu R1, cân nhắc R2 theo đối tượng.
- `6–8`: tối thiểu R2.
- `9–12`: R3.

Nếu có **hard trigger**, lấy mức **cao hơn** giữa điểm và mức R3. Nếu thiếu bằng chứng đánh giá một chiều trọng yếu, ghi `unknown` và chuyển review thủ công theo chính sách; không thay `unknown` bằng 0.

Điểm số giúp làm rõ quyết định và thống nhất giữa các nhóm, nhưng không phải công thức có tính pháp lý. Cần hiệu chỉnh theo lịch sử incident và môi trường tổ chức. Ví dụ, một thay đổi cấp quyền PII có thể chỉ được 1 điểm theo số consumer và khả năng rollback, nhưng vẫn bắt buộc R3 vì nguy cơ bảo mật.

## 6. Quy trình nhận diện và phân loại thay đổi

Một quy trình đủ tin cậy phải kết hợp **tín hiệu tự động** và **xác nhận của con người**:

```mermaid
flowchart TD
    PR["PR: code, config, data contract, changelog"] --> DIFF["Phân tích diff và thay đổi schema"]
    META["Catalog / lineage / usage / owner"] --> IMPACT["Tổng hợp phạm vi ảnh hưởng"]
    DIFF --> IMPACT
    IMPACT --> RISK{"Đánh giá hard trigger và score"}
    RISK --> LEVEL["Gán R0–R3 và yêu cầu bằng chứng"]
    LEVEL --> CI["CI: tests, policy, bảo mật, contract"]
    CI --> APPROVE{"Reviewers đủ vai trò và CI đạt?"}
    APPROVE -- "Không" --> EDIT["Bổ sung bằng chứng hoặc sửa PR"]
    EDIT --> PR
    APPROVE -- "Có" --> MERGE["Merge, tạo artifact có digest"]
    MERGE --> STG["Deploy/test staging"]
    STG --> DEPLOY{"Phê duyệt deploy prod theo mức tác động"}
    DEPLOY -- "Chưa" --> HOLD["Giữ phát hành; giải quyết blocker"]
    HOLD --> DEPLOY
    DEPLOY -- "Có" --> PROD["Triển khai có quan sát"]
    PROD --> POST["Smoke, data tests, audit, rollback nếu cần"]
```

### Nguồn bằng chứng để tính impact

| Nguồn | Thu thập được | Giới hạn |
| --- | --- | --- |
| Git diff / SQL parser | File, model, câu lệnh SQL, cấu hình thay đổi | Không hiểu hết ý nghĩa nghiệp vụ |
| dbt `manifest.json`, `state:modified` | Model, ref/source, dependency, thay đổi cấu hình | Không phát hiện mọi consumer ngoài dbt |
| Warehouse/lakehouse schema diff | Cột, type, nullability, partition, metadata vật lý | Không xác định được công thức KPI có đúng không |
| Catalog/lineage | Dataset upstream/downstream, owner, phân loại | Có thể trễ hoặc thiếu tuyến truy cập |
| Query/BI usage logs | Consumer hoạt động, cột/bảng đang được dùng | Bỏ sót job hiếm chạy, export offline |
| Data contract | Grain, semantics, freshness, chất lượng, quyền | Phụ thuộc độ đầy đủ và việc thực thi contract |
| Orchestrator/runtime | Lịch chạy, task phụ thuộc, kết quả run | Không đủ để chứng minh tính đúng nghiệp vụ |
| IaC/IAM diff | Thay quyền, storage policy, retention, hạ tầng | Phải đối chiếu trạng thái thực để phát hiện drift |
| Reviewer/consumer xác nhận | Nhu cầu kinh doanh, chấp nhận rủi ro | Cần ghi rõ ai duyệt và bằng chứng liên quan |

**Không kết luận “không có downstream” chỉ vì sơ đồ lineage rỗng.** Nếu metadata thiếu, cần hỏi owner, đối chiếu usage và cân nhắc gắn trạng thái `impact_unknown`.

## 7. Ghi yêu cầu thay đổi có thể kiểm tra được

Mỗi thay đổi production nên có một **change record** liên kết với PR, release và các job dữ liệu. Ví dụ định dạng YAML sau chỉ là **schema nội bộ minh họa**; công cụ CI phải tự triển khai việc đọc/kiểm tra. Nó không phải cú pháp chuẩn của GitHub Actions, dbt hoặc Airflow.

```yaml
# change-request.yml (ví dụ)
change_id: DE-2027-042
title: "Thêm discount_vnd vào mart.fct_orders"
service: DATA_ENGINEERING
target_environment: prod
repository_commit: "<SHA sẽ được pipeline xác thực>"
affected_assets:
  - "warehouse.prod.mart.fct_orders"
change_type:
  - schema_additive
declared_risk: R1
contract:
  id: commerce.orders
  old_version: "1.3.0"
  new_version: "1.4.0"
  compatibility_claim: backward_compatible
owners:
  producer: team-data-commerce
  downstream:
    - finance-analytics
review_evidence:
  schema_diff_ref: "CI artifact: schema-diff"
  lineage_ref: "Catalog snapshot: impact-DE-2027-042"
  tests_ref: "CI artifact: build-and-tests"
deployment:
  strategy: expand_only
  staging_result_ref: "Staging run: orders-20270412-1"
  rollback_ref: "Runbook: restore-last-known-good"
  post_deploy_checks:
    - schema_matches_contract
    - no_new_data_quality_failures
    - freshness_within_slo
```

Các trường `ref` ở đây là tên tham chiếu minh họa, chưa phải URL hay bằng chứng hợp lệ. Trong sản xuất, nên liên kết artifact ID/hash bất biến và xác thực chúng tồn tại, thuộc đúng commit/release, không chấp nhận chuỗi do người gửi PR tự điền như bằng chứng đủ.

Thay đổi cấu trúc tương thích với **consumer cụ thể** mới xứng đáng R1. “Thêm cột” có thể phá consumer sử dụng `SELECT *` theo thứ tự vị trí hoặc decoder strict, nên vẫn cần kiểm tra hành vi thực tế.

### Quy tắc kiểm tra change record

1. `change_id`, `affected_assets`, `target_environment`, `change_type` không được rỗng.
2. Các asset phải thuộc môi trường khai báo; không chứa đường dẫn prod ngoài phạm vi release.
3. Có owner có thẩm quyền; thông tin owner khớp dữ liệu quản trị nếu nguồn này đáng tin.
4. `declared_risk` là đề xuất từ người tạo, **CI tính lại mức tối thiểu** bằng diff, trigger và thông tin catalog.
5. Với R2/R3, bắt buộc impact analysis, migration, kiểm tra dữ liệu và rollback phù hợp.
6. Với hard trigger về PII, yêu cầu phê duyệt security/governance bất kể `declared_risk`.
7. Mọi approval phải gắn với **commit/digest cụ thể**; nếu nội dung ảnh hưởng thay đổi, kiểm tra/phê duyệt liên quan phải được thực hiện lại.

## 8. Policy-as-code và các cổng kiểm soát trong CI

**Policy-as-code** giúp biến những điều kiện kiểm tra lặp lại thành quy tắc tự động. Không nên tự động hóa quyết định mang tính chủ quan bằng cách cho người viết PR tự khai mức rủi ro rồi CI tin ngay.

### Ví dụ thuật toán phân loại

Đây là **pseudocode** để diễn giải chính sách, chưa là script có thể chạy trực tiếp:

```text
inputs:
  git_diff, schema_diff, contract_diff, ia_c_diff
  catalog_impact, consumer_inventory, declared_change
  staging_results, tests, identity_context

risk = score_impact(
  consumers,
  data_correctness,
  operational_slo,
  recoverability
)

if breaking_contract_for_active_consumer:
    risk = max(risk, R3)
if changed_financial_semantics_or_grain:
    risk = max(risk, R3)
if changed_sensitive_access_or_masking:
    risk = max(risk, R3)
if destructive_prod_operation_without_verified_restore:
    risk = max(risk, R3)
if stateful_stream_change_has_data_loss_risk:
    risk = max(risk, R3)
if critical_downstream_impact_unknown:
    require_human_review()
    risk = max(risk, R3)

required_checks = policy.checks_for(risk, change_type)
required_roles = policy.reviewers_for(risk, affected_assets)

fail_if_required_checks_missing_or_failed()
fail_if_approval_not_bound_to_current_revision()
fail_if_required_roles_not_approved()

only_then_allow_release_or_environment_gate()
```

Cần có **nguồn chuẩn** cho owner, nhãn nhạy cảm, danh mục consumer và hệ thống nào được coi là trọng yếu. Các nhãn như `finance_critical` phải được steward quản lý, không thể chỉ được khai báo bởi chính người đề nghị thay đổi để hạ quyền review.

### Phân loại gate

| Gate | R0 | R1 | R2 | R3 |
| --- | --- | --- | --- | --- |
| Lint, unit test, secret scan | Theo phạm vi | Bắt buộc | Bắt buộc | Bắt buộc |
| Schema/contract compatibility | Nếu có thay đổi contract | Bắt buộc nếu liên quan | Bắt buộc | Bắt buộc, có xác nhận downstream |
| Data quality test | Nếu đổi logic | Trên dữ liệu thử | Trên staging gần thực tế | Bộ test mở rộng, đối soát nghiệp vụ |
| Impact analysis/lineage | Tối thiểu cho tài liệu liên quan | Kiểm tra tự động | Có owner xác nhận | Đầy đủ nguồn khả dụng + ghi giới hạn |
| Security/governance review | Khi liên quan | Khi liên quan | Theo thay đổi | Bắt buộc với hard trigger tương ứng |
| Data product/consumer approval | Theo quy định | Khi hợp đồng yêu cầu | Theo phạm vi ảnh hưởng | Bắt buộc cho bên bị ảnh hưởng trọng yếu |
| Production deployment gate | Policy dự án | Theo policy | Phê duyệt môi trường | Phê duyệt riêng, change window khi cần |
| Post-deploy verification | Smoke tối thiểu | Smoke + quality | Kiểm thử tác động, theo dõi SLO | Quan sát tăng cường, rollback trigger rõ |

Gate “bắt buộc nếu liên quan” phải được hiện thực thành điều kiện kiểm tra cụ thể. Ví dụ, nếu CI phát hiện thay đổi model nhưng không tìm được contract, hãy báo **thiếu metadata** và yêu cầu bổ sung; đừng bỏ qua kiểm tra với lý do “không có contract”.

### Cơ chế không thể thay bằng checkbox

- Một hộp thoại “đã đánh giá impact” mà không có evidence.
- Reviewer chỉ thấy nhãn `low-risk` do chính tác giả PR thêm vào.
- Approval cũ còn hiệu lực sau khi commit bị sửa hoặc artifact được build lại.
- Reviewer đồng thời là người tạo thay đổi và triển khai với quyền vượt gate, trong khi policy yêu cầu phân tách nhiệm vụ.
- Một staging test thành công nhưng chạy trên dữ liệu/cấu hình không đại diện cho rủi ro production.

## 9. Vai trò phê duyệt và phân tách trách nhiệm

Người phê duyệt phải có **hiểu biết và thẩm quyền đối với tác động**, không chỉ có quyền nhấn nút merge.

| Vai trò | Chịu trách nhiệm đánh giá | Khi cần tham gia |
| --- | --- | --- |
| **Tác giả thay đổi** | Change record, tests, kế hoạch triển khai/rollback, thông báo | Mọi thay đổi |
| **Code owner / reviewer kỹ thuật** | Độ đúng code/SQL, kiến trúc, khả năng kiểm thử | R0–R3 theo policy |
| **Data product owner** | Grain, KPI, consumer impact, chấp nhận rủi ro nghiệp vụ | R2/R3 và thay đổi semantics |
| **Consumer owner** | Reader/BI/dashboard chịu được thay đổi, lịch migration | Breaking change hoặc giao diện dùng chung |
| **Data platform / SRE / on-call** | Tài nguyên, freshness, checkpoint, rollback và cửa sổ triển khai | R2/R3, batch lớn, streaming |
| **Security / governance / steward** | PII, IAM, masking, retention, chính sách audit | Khi thay đổi ranh giới bảo mật/quản trị |
| **Release/deployment approver** | Cho phép đưa artifact/config đã kiểm tra vào environment | Theo rủi ro và policy của môi trường |
| **Incident commander** | Phê duyệt hoặc điều phối ngoại lệ khẩn cấp theo quy định | Sự cố cần xử lý ngoài quy trình thường |

Các vai trò có thể do cùng một nhóm đảm nhiệm ở tổ chức nhỏ, nhưng cần nêu rõ nguyên tắc **không tự phê duyệt thay đổi rủi ro cao** nếu tổ chức yêu cầu độc lập. Nhóm có thể định nghĩa tối thiểu hai người khác nhau cho R3 và áp dụng quy trình thay thế khi reviewer vắng mặt.

**Ví dụ phân tách:** kỹ sư viết code, tech lead review chất lượng, product owner xác nhận KPI, security xác nhận quyền PII, release approver chấp thuận thời điểm deploy. Nếu đổi sai logic, biết ai đã kiểm tra phần nào sẽ giúp truy nguyên lỗ hổng của quy trình và cải tiến.

## 10. Áp dụng với dbt, warehouse và hợp đồng dữ liệu

### 10.1. Thay đổi hình thức và thay đổi ngữ nghĩa

Hai SQL dưới đây đều trả về một cột `net_revenue_vnd` kiểu số, nhưng **khác bản chất**:

```sql
-- V1: doanh thu ròng sau khi trừ hoàn tiền (ví dụ)
SELECT
    SUM(paid_amount_vnd - refunded_amount_vnd) AS net_revenue_vnd
FROM mart.order_payments;
```

```sql
-- V2: bỏ khoản hoàn tiền dù giữ nguyên tên cột
SELECT
    SUM(paid_amount_vnd) AS net_revenue_vnd
FROM mart.order_payments;
```

Schema diff có thể báo **không đổi**, nhưng kết quả nghiệp vụ sẽ khác. Với KPI báo cáo tài chính, đây là hard trigger R3 theo ma trận minh họa. Cần owner nghiệp vụ xác nhận định nghĩa, thông báo consumer, test số liệu và kế hoạch phiên bản hóa chỉ số hoặc giai đoạn chuyển tiếp.

### 10.2. Những điểm cần có trong PR dbt

- Diff logic SQL, file model/schema, tests, macro, source/ref và materialization.
- Nếu dùng dbt model contract, đối chiếu danh sách cột/kiểu và khả năng hỗ trợ của adapter.
- Chạy `dbt parse`, `dbt compile` và các kiểm thử phù hợp để phát hiện lỗi khai báo/biên dịch.
- Khi có môi trường và quyền phù hợp, chạy `dbt build` với dữ liệu thử, kiểm tra logic/quality; tránh ghi đè prod từ CI.
- So sánh manifest của bản đã triển khai để ước tính các model downstream thay đổi hoặc bị ảnh hưởng.
- Kiểm tra cùng contract về grain, semantics, loại tiền, múi giờ, nullability, uniqueness, freshness.
- Dùng catalog/BI usage và consumer owner để xác nhận downstream ngoài đồ thị dbt.

Tùy phiên bản dbt và adapter, thông tin state, manifest và kiểm tra contract có giới hạn. **Manifest chỉ mô tả dependency được khai báo**, không thấy hết truy vấn thủ công hoặc BI ngoài project.

### 10.3. Additive schema có luôn rủi ro thấp?

Không. Thêm `discount_vnd` nullable vào fact table có thể là R1 khi:

1. Contract cho phép cột mới.
2. Consumer không phụ thuộc số vị trí hoặc xử lý nghiêm ngặt `SELECT *`.
3. Kiểu, default/null semantics và mô tả được công bố.
4. Chất lượng dữ liệu và quyền truy cập mới đã được kiểm tra.
5. Không tự ý thay định nghĩa các cột cũ.

Nếu thêm cột đồng thời làm tăng phân loại nhạy cảm hoặc phá query đã biết, phải nâng mức và yêu cầu reviewer tương ứng.

## 11. Phê duyệt với Spark, streaming và job điều phối

### 11.1. Spark batch

Điểm kiểm tra bao gồm source/target, partition, schema evolution, thuật toán dedup, điều kiện join, shuffle/performance và cách xử lý dữ liệu đến muộn.

Ví dụ đổi join từ `left` sang `inner` có thể làm rơi dòng thiếu reference. Dù chỉ đổi một từ, cần test số hàng, tập khóa, phân phối dữ liệu, các bản ghi mất và mục đích nghiệp vụ. Nếu bảng đích phục vụ nhiều consumer trọng yếu, mức risk có thể R2/R3.

### 11.2. Streaming

Những thay đổi sau cần xét kỹ:

| Thay đổi | Rủi ro | Bằng chứng tối thiểu |
| --- | --- | --- |
| Thay consumer group | Có thể đọc lại hoặc bỏ qua dữ liệu tùy offset | Test offset/replay, kế hoạch cutover |
| Thay checkpoint/state schema | Có thể không khôi phục state hoặc phát trùng | Kế hoạch migration checkpoint, kiểm thử fault recovery |
| Thay event key/partitioning | Đổi thứ tự theo khóa, phân tán trạng thái | Contract và test ordering/dedup |
| Thay watermark/late-event policy | Bỏ dữ liệu muộn hoặc tăng trễ | Test dữ liệu đến muộn, freshness và correctness |
| Thay serializer/schema registry setting | Consumer không giải mã được bản tin | Kiểm thử backward/forward theo format |
| Tạo thêm sink/export | Mở rộng phạm vi phát tán dữ liệu | Security/governance và downstream owner review |

**Không phải mọi Spark checkpoint change đều gây mất dữ liệu**, nhưng không thể coi việc đổi path là tham số hiệu năng đơn thuần. Phải chứng minh cách start offset, state, idempotency và tính nhất quán với sink. Với hệ thống “exactly once”, cam kết thực tế phụ thuộc nguồn, engine, sink, transaction và cấu hình, không chỉ tên của chế độ xử lý.

### 11.3. Orchestrator và lịch chạy

Một thay đổi Airflow DAG hoặc hệ điều phối tương đương có thể ảnh hưởng:

- Thứ tự dependency: downstream chạy trước khi upstream đủ dữ liệu.
- Retry: có thể ghi trùng nếu job không idempotent.
- Backfill: chạy lại hàng loạt ngày và phát sinh tải lớn hoặc sửa dữ liệu đã đóng sổ.
- Scheduling: thay múi giờ, thời điểm phát hành báo cáo và freshness SLO.
- Connection: đổi workload identity, endpoint, warehouse hoặc quyền.
- SLA/alert: tắt nhầm thông báo sự cố.

Phê duyệt cần xem cả **định nghĩa DAG** và **cơ chế chạy lại**. Một thay đổi retry từ 1 lên 5 có thể R1 nếu job đã idempotent và chi phí nhỏ; có thể R3 nếu job gửi thanh toán hoặc phát external event nhiều lần mà chưa có khóa idempotency.

## 12. Phê duyệt thao tác dữ liệu lịch sử và backfill

Backfill/replay thường không được mô tả đầy đủ bằng PR code; nó là **thao tác dữ liệu có phạm vi thời gian, tài nguyên và hậu quả riêng**. Ví dụ một model dbt đã an toàn nhưng chạy lại toàn bộ 365 ngày có thể tác động sản phẩm tài chính đã khóa kỳ.

Trước khi phê duyệt cần có:

1. **Lý do và phạm vi:** dataset, environment, partitions, từ ngày/đến ngày và số bản ghi/byte ước tính.
2. **Dữ liệu gốc/snapshot:** nguồn có còn đầy đủ không? Khi cần restore, bằng chứng snapshot/backup là gì?
3. **Idempotency:** chạy lại có tạo duplicate hoặc phát side effect (email/event/billing) không?
4. **Đối soát:** so sánh row count, distinct keys, tổng tiền, nulls, distribution và business invariants.
5. **Ảnh hưởng consumer:** có báo cáo downstream tự refresh, CDC/event replay hoặc bảng tổng hợp cần làm mới không?
6. **Chi phí và hiệu năng:** cluster quota, thời gian chạy, cạnh tranh tài nguyên và ảnh hưởng SLO.
7. **Rollback và thời hạn:** có thể hủy giữa chừng không, những partition nào đã cập nhật, cách xác định điểm nhất quán.
8. **Người duyệt:** data product owner, vận hành và owner consumer khi dữ liệu quan trọng.

### Ví dụ giới hạn phạm vi backfill

Giả sử kế hoạch sửa dữ liệu 14 ngày, từ ngày **01/04/2027** đến hết **14/04/2027**, chỉ cho `mart.fct_orders` trong `prod`. Một change record nên ghi:

```yaml
operation: backfill
asset: warehouse.prod.mart.fct_orders
window:
  start_inclusive: "2027-04-01T00:00:00Z"
  end_exclusive: "2027-04-15T00:00:00Z"
estimated_partitions: 14
dry_run_result: "CI artifact: backfill-plan-042"
restore_point: "Snapshot ID: snapshot-before-042"
required_checks:
  - no_duplicate_order_id
  - gross_and_net_amount_reconciled
  - downstream_refresh_plan_confirmed
```

Các giá trị là **minh họa** và chưa đủ làm phê duyệt: CI phải xác thực snapshot/plan thật, quyền của runtime, phạm vi ghi trong câu lệnh và dữ liệu đầu ra trước khi chạy. Dùng khoảng `[start, end)` giúp tránh trùng ngày khi chia job thành các batch; hệ thống cần thống nhất timezone.

### Hệ quả của tác vụ không thể rollback ngay

Nếu job ghi vào hệ lưu trữ có snapshot hỗ trợ time travel, khả năng rollback vẫn bị giới hạn bởi retention, quyền, concurrent writers và downstream đã tiêu thụ dữ liệu sai. Nếu job đã phát sự kiện ra ngoài hoặc email, khôi phục snapshot **không thu hồi được** tác động ngoài hệ thống. Phê duyệt phải xem đầy đủ chuỗi hậu quả.

## 13. Áp dụng phê duyệt trong pipeline CI/CD

Một quy trình triển khai có thể chia thành các cổng sau.

### Bước A — PR và phân tích trước merge

CI kiểm tra code, lint, unit tests, schema diff, data contract, bí mật, policies và thay đổi IAM/IaC. Change analyzer tính mức R0–R3, sinh report có bằng chứng, gợi ý người có thẩm quyền.

Với R2/R3, PR phải có impact analysis, kế hoạch migration và rollback, tập consumer ảnh hưởng và owner xác nhận. Nếu không biết owner, PR báo **blocking dependency** thay vì tự hạ mức.

### Bước B — Build artifact có thể nhận diện

Tạo một artifact duy nhất cho một release: container image, JAR, dbt project bundle/manifest hoặc package đã đóng gói. Ghi hash/digest, dependency versions, commit và config version.

Bằng chứng phê duyệt phải tham chiếu chính artifact này. Nếu pipeline build lại sau khi người dùng duyệt, phải xác nhận kết quả tương đương và phê duyệt theo policy áp dụng.

### Bước C — Staging/canary

Triển khai bằng môi trường test có quyền riêng, kiểm tra end-to-end và đối soát dữ liệu:

- Schema hợp đồng và mô hình downstream.
- Data tests và khác biệt business metrics.
- Query performance, Spark resource use, streaming lag và freshness.
- IAM, masking, phân loại dữ liệu và audit logging.
- Migration/backfill trên dữ liệu đại diện khi thích hợp.
- Khả năng rollback và idempotency khi chạy lại.

**Staging không phải bằng chứng hoàn toàn tương đương prod** nếu kích thước dữ liệu, quyền, định dạng, timezone hoặc dữ liệu muộn khác biệt; report cần ghi rõ khoảng trống.

### Bước D — Gate production

Chỉ triển khai nếu mọi kiểm tra/approval còn hiệu lực trên **cùng release và config đích**, có change window hoặc on-call coverage nếu rủi ro cao. Reviewer được xem các dữ kiện cô đọng: điều gì thay đổi, tác động, kết quả staging, rủi ro còn lại và kế hoạch rollback.

### Bước E — Sau triển khai

Đo trạng thái thực tế: artifact đang chạy, schema/contract của asset, kết quả test, độ tươi mới, số dòng, metric nghiệp vụ, lỗi consumer và lineage. Với phát hành R3, có thể dùng thời gian quan sát tăng cường trước khi đóng change record.

Nếu smoke hoặc data quality không đạt, **dừng mở rộng rollout**, kích hoạt rollback/mitigation và ghi incident. Trạng thái job thành công không đồng nghĩa dữ liệu đúng.

### Ví dụ cấu hình gate triển khai

Đoạn YAML sau minh họa **cấu trúc policy nội bộ**, không phải file cấu hình trực tiếp có thể chạy trên một CI product:

```yaml
# policy/deployment-approval.yml — minh họa
policies:
  R0:
    required_reviews: [code_owner]
    required_checks: [lint, secret_scan]
    production_gate: standard
  R1:
    required_reviews: [code_owner]
    required_checks: [lint, unit_test, contract_test, smoke_test]
    production_gate: standard
  R2:
    required_reviews: [code_owner, data_owner, platform_oncall]
    required_checks:
      [lint, unit_test, contract_test, integration_test,
       impact_report, rollback_plan, staging_smoke]
    production_gate: manual_approval
  R3:
    required_reviews:
      [code_owner, data_owner, platform_oncall, relevant_consumer_owner]
    conditional_reviews: [security_if_sensitive_change]
    required_checks:
      [contract_test, integration_test, impact_report, data_reconciliation,
       rollback_plan, staging_smoke, release_approval_record]
    production_gate: restricted_manual_approval
rules:
  risk_floor_if_unknown_critical_impact: R3
  bind_approval_to_commit_and_artifact: true
  invalidate_on_relevant_changes: true
```

Trong thực tế, cần chuyển policy này thành cơ chế có thực trên GitHub/GitLab/Jenkins/Argo CD/OPA hoặc nền tảng đang dùng. Không thể trông đợi file YAML tự tạo reviewer quyền hạn nếu pipeline không có bộ thực thi policy.

### Khi dùng GitHub hoặc GitLab

Các nền tảng Git hosting thường có cơ chế như branch protection/rulesets, CODEOWNERS, required status checks, environments và deployment approvals. Cần phân biệt:

- **CODEOWNERS** khai báo người/nhóm liên quan đến đường dẫn; yêu cầu review thực sự phải được kích hoạt bằng branch protection hoặc ruleset phù hợp.
- **Môi trường có required reviewers** được cấu hình tại phần quản trị environment của nền tảng, không tự xuất hiện chỉ nhờ ghi `environment: production` trong workflow.
- **Approval gắn với PR** và **approval cho deployment environment** giải quyết hai thời điểm khác nhau; R3 có thể cần cả hai.
- Quyền bypass, admin override, default approval behavior và các gói tính năng phụ thuộc cấu hình/dịch vụ; phải kiểm tra tenant thực tế.
- Chỉ cho phép deploy những artifact được tạo từ commit/branch/tag đã được bảo vệ và đã vượt gate.

Đối với pipeline tạo data backfill, cần một bước kiểm soát **tham số runtime** độc lập: việc reviewer đã duyệt code không có nghĩa người vận hành được phép thay `start_date` từ 14 ngày thành 365 ngày khi nhấn nút chạy.

## 14. Bằng chứng phê duyệt và audit trail

Một approval đáng tin cậy cần ghi **người duyệt đã thấy và chấp thuận chính xác điều gì**. Bản ghi tối thiểu:

| Nhóm | Trường gợi ý |
| --- | --- |
| Đối tượng | Change ID, PR, repository, target environment, affected assets |
| Phiên bản | Commit SHA, artifact digest, config revision, contract version |
| Phân loại | Risk level, hard triggers, score, người/nguồn đánh giá |
| Kiểm tra | Tên check, kết quả, thời gian, CI run, artifact/report hash |
| Phê duyệt | Approver identity/role, thời gian, quyết định, giới hạn và lý do |
| Ngoại lệ | Gate bị miễn, người chấp nhận rủi ro, thời hạn, điều kiện bù trừ |
| Triển khai | Người/service thực thi, release ID, thời điểm, trạng thái |
| Hậu kiểm | Smoke, data quality, incident, rollback, closure |

Một bản ghi mẫu (thông tin giả lập):

```json
{
  "change_id": "DE-2027-042",
  "risk_level": "R2",
  "target_environment": "prod",
  "commit_sha": "example-commit-sha",
  "artifact_digest": "sha256:example-digest",
  "config_revision": "example-config-revision",
  "affected_assets": ["warehouse.prod.mart.fct_orders"],
  "checks": {
    "schema_compatibility": "PASSED",
    "data_quality": "PASSED",
    "staging_reconciliation": "PASSED"
  },
  "approvals": [
    {"role": "data_owner", "identity": "reviewer-a", "decision": "APPROVED"},
    {"role": "platform_oncall", "identity": "reviewer-b", "decision": "APPROVED"}
  ],
  "release_id": "orders-20270412",
  "deployment_status": "PENDING"
}
```

`deployment_status=PENDING` có nghĩa là **chưa triển khai**. Không ghi `DEPLOYED` chỉ vì PR được duyệt hoặc image đã build thành công.

Bản ghi phê duyệt cần được lưu ở nơi có phân quyền, thời hạn lưu và audit phù hợp; chống việc tự sửa/xóa trái phép. Không ghi token, mật khẩu hay sample PII để làm “bằng chứng”. Log phê duyệt có thể tham chiếu đến test report, manifest, schema diff có hash, tránh sao chép dữ liệu nhạy cảm vào hệ thống ticket.

## 15. Phê duyệt hết hiệu lực khi nào?

Không nên dùng approval vô thời hạn. Một approval cần được đánh giá lại nếu:

1. **Commit hoặc nội dung thay đổi sau review:** cần chạy lại check và phê duyệt theo policy. Branch protection nên được cấu hình để phát hiện stale approval.
2. **Artifact digest hoặc dependency thay đổi:** chính bản build đã duyệt không còn là bản phát hành.
3. **Config production khác staging về trường tác động:** phải xác minh lại phạm vi, IAM, target, checkpoint hoặc feature flags.
4. **Tăng phạm vi backfill:** từ 14 lên 90 ngày, từ một bảng sang nhiều bảng hoặc từ staging sang prod.
5. **Có incident hoặc data quality/SLO giảm mạnh:** rủi ro hiện tại khác thời điểm duyệt.
6. **Thời hạn approval vượt ngưỡng nội bộ:** ví dụ release bị hoãn nhiều tuần trong khi catalog/consumer đã thay đổi.
7. **Consumer mới xuất hiện:** breaking change có thể ảnh hưởng thêm đơn vị chưa nằm trong phân tích cũ.

Nếu chỉ sửa lỗi chính tả không liên quan và policy hỗ trợ phân biệt diff, tổ chức có thể chọn cách tái xác nhận tối giản. Quy tắc phải rõ, có audit trail; không mặc định rằng mọi nền tảng có khả năng phân loại “chỉ thay tài liệu”.

## 16. Canary, rollback và giảm phạm vi ảnh hưởng

Phê duyệt R2/R3 nên gắn với **chiến lược phát hành an toàn** phù hợp cho kiểu dữ liệu.

| Kỹ thuật | Phù hợp | Giới hạn |
| --- | --- | --- |
| **Shadow run** | Chạy logic mới trên dữ liệu đầu vào đại diện, ghi ra sink riêng | Cần kiểm soát dữ liệu nhạy cảm và chi phí; khác biệt với prod thật |
| **Dual write/parallel publication** | Bảng/topic v1-v2 cùng tồn tại khi chuyển contract | Cần đối soát và xử lý trùng/sai lệch; không bảo đảm commit nguyên tử giữa hai sink |
| **Canary theo partition/nhóm consumer** | Giới hạn số ngày/bảng/nhóm đọc phiên bản mới | Một số KPI cần đủ kỳ mới đối soát được |
| **Feature flag ở tầng consumer** | Chuyển dashboard/service sang phiên bản mới từng nhóm | Phải quản lý ngữ nghĩa và các phiên bản contract |
| **Snapshot/time travel** | Khôi phục bảng lakehouse khi format và retention cho phép | Không tự khôi phục ảnh hưởng downstream hay hành động bên ngoài |
| **Blue/green publish** | Dùng hai bảng/view rồi chuyển alias có kiểm soát | Cần xử lý query đang chạy, cache, quyền và phụ thuộc |
| **Pause/checkpointed migration** | Backfill theo partition, có điểm dừng | Cần khóa idempotency, kế hoạch resume và đối soát |

Các ngưỡng rollback nên mô tả trước:

- Data tests về khóa, nullability, total amount hoặc business invariants thất bại.
- Dữ liệu mới trễ quá SLO đã công bố.
- Tỷ lệ lỗi consumer/deserialize tăng vượt baseline được phê duyệt.
- Sai lệch parity v1-v2 vượt dung sai đã công bố.
- Có quyền truy cập nhạy cảm bất ngờ hoặc sự kiện audit không còn đủ.

Không dùng một ngưỡng ngẫu nhiên chung cho tất cả dataset. Rủi ro tài chính có thể yêu cầu đối soát chính xác theo từng khóa; một phép tổng hợp có làm tròn có thể dùng dung sai được owner xác nhận. **Nêu rõ đơn vị, phạm vi và thời điểm so sánh** trước khi phát hành.

## 17. Trường hợp phê duyệt khẩn cấp và ngoại lệ

Khi pipeline production đang gây sai dữ liệu hoặc gián đoạn, có thể cần hotfix khẩn cấp. Điều này **không làm biến mất trách nhiệm kiểm soát**; thay vào đó tổ chức dùng một luồng được thiết kế trước.

### Một luồng khẩn cấp hợp lý

1. Mở incident/change khẩn cấp, mô tả tác động hiện tại và lý do không chờ quy trình thường.
2. Chỉ định người chịu trách nhiệm và một approver khẩn cấp độc lập theo policy, nếu có thể.
3. Xác định thay đổi tối thiểu, phạm vi asset/run, giới hạn dữ liệu và rollback.
4. Chạy các kiểm tra tự động tối thiểu có thể thực hiện mà không làm sự cố nặng thêm.
5. Ghi bằng chứng phê duyệt, artifact và thời điểm; triển khai có giám sát.
6. Xác minh data correctness, freshness, quyền và downstream; lưu timeline.
7. Hậu kiểm sau sự cố, hoàn thiện tests và quy trình chính thức, đóng ngoại lệ.

Một exception cho phép bỏ qua **một gate cụ thể** phải ghi: ai duyệt, vì sao, khi nào hết hạn, biện pháp bù trừ, ai chịu trách nhiệm hậu kiểm. Không nên cung cấp “bypass all checks” lâu dài cho mọi người hoặc tắt hệ logging bắt buộc chỉ để triển khai nhanh.

Nếu thay đổi có nguy cơ xóa dữ liệu không thể khôi phục hoặc cấp quyền nhạy cảm ngoài phạm vi, người vận hành phải tuân thủ chính sách bảo mật và tiêu chí chấp nhận rủi ro tương ứng; ưu tiên cô lập tác vụ gây hại hơn là phát hành vội.

## 18. Đánh giá chất lượng của quy trình approval

Quá nhiều phê duyệt gây chậm phát hành, nhưng quá ít có thể khiến incident tăng. Cần đo **cả tốc độ và chất lượng**:

| Chỉ số | Cách hiểu |
| --- | --- |
| Tỷ lệ thay đổi theo R0–R3 | Thấy phân bố rủi ro, phát hiện bất thường nếu gần như mọi PR được gán R0 |
| Thời gian chờ approval theo mức | Phát hiện nút cổ chai ở review hoặc môi trường |
| Tỷ lệ R2/R3 có đủ evidence | Kiểm tra việc thực thi chính sách |
| Change failure rate | Tỷ lệ thay đổi gây incident/rollback trong khoảng quan sát |
| Thời gian phát hiện và khôi phục | Đo hiệu quả canary, monitoring và runbook |
| Phần trăm breaking changes phát hiện trước deploy | Đánh giá quality của impact analysis |
| Tỷ lệ missing owner/unknown downstream | Đo nợ metadata và rủi ro chưa thấy |
| Số ngoại lệ khẩn cấp và hậu kiểm quá hạn | Phát hiện lạm dụng bypass |
| Số lần approval bị stale sau thay đổi artifact | Đánh giá ràng buộc approval với phiên bản |
| Tỷ lệ deploy có post-deploy quality check | Tránh đóng change record khi chỉ thấy job xanh |

Ví dụ nội bộ có thể đặt mục tiêu: “100% R3 có đủ approver theo policy, 100% backfill production có phạm vi và restore plan”. Đây là mục tiêu minh họa; cần định nghĩa cách đếm, mẫu số và ngoại lệ.

Không nên tối ưu chỉ “giảm thời gian phê duyệt” bằng cách cho toàn bộ PR thành R0. Hãy dùng dữ liệu incident và mức độ tác động để điều chỉnh policy, phân loại và công cụ cung cấp bằng chứng nhanh hơn.

## 19. Tình huống hoàn chỉnh: thay đổi model doanh thu

### Bối cảnh

Nhóm Data Engineering vận hành pipeline:

```text
payments (nguồn giao dịch)
    -> ingest batch
    -> Spark: silver.order_payments
    -> dbt: mart.fct_revenue
    -> dashboard Finance và hệ thống đối soát tháng
```

V1 của `mart.fct_revenue` tính doanh thu ròng bằng `SUM(paid_amount_vnd - refunded_amount_vnd)` theo ngày UTC. Một PR đề xuất sửa thành `SUM(paid_amount_vnd)` nhưng giữ tên `net_revenue_vnd`. PR cũng thêm một model phụ để làm báo cáo nhanh hơn.

Dữ liệu mẫu (VND, đã chuẩn hóa theo cùng khoảng ngày):

| Ngày UTC | Paid (VND) | Refunded (VND) | V1 net revenue (VND) | V2 theo PR (VND) |
| --- | ---: | ---: | ---: | ---: |
| 01/04/2027 | 1.000.000 | 100.000 | 900.000 | 1.000.000 |
| 02/04/2027 | 2.000.000 | 300.000 | 1.700.000 | 2.000.000 |
| **Tổng** | **3.000.000** | **400.000** | **2.600.000** | **3.000.000** |

Tổng doanh thu báo cáo sẽ tăng **400.000 VND**, tức khoảng **15,38% so với V1** trên mẫu này, dù schema không đổi. Không thể gọi đó là tối ưu code không ảnh hưởng nghiệp vụ.

### Đánh giá mức rủi ro

- **Ngữ nghĩa:** đổi KPI financial `net_revenue_vnd` → hard trigger R3.
- **Consumer:** dashboard Finance và đối soát cuối tháng → có downstream trọng yếu.
- **Dữ liệu lịch sử:** nếu thay view/model toàn bộ, các kỳ cũ có thể hiển thị số mới ngay.
- **Phục hồi:** có thể rollback code, nhưng cần kiểm tra partition đã ghi lại và báo cáo đã được gửi.
- **Test:** cần business owner xác nhận định nghĩa mới và kiểm thử đối soát trước/sau.

Nếu sản phẩm thật sự cần doanh thu trước hoàn tiền, một thiết kế ít gây hiểu nhầm là tạo **chỉ số `gross_revenue_vnd` riêng** và giữ `net_revenue_vnd` đúng contract hiện tại, hoặc phát hành contract mới có migration rõ ràng. Tên cột nên mô tả nghĩa nghiệp vụ.

### Phê duyệt và triển khai đề xuất

1. Yêu cầu chủ sản phẩm Finance giải thích nhu cầu; xác nhận đây là đổi định nghĩa hay yêu cầu thêm chỉ số mới.
2. Cập nhật contract/changelog và impact analysis; xác định dashboard, kỳ báo cáo và consumer khác qua catalog, query logs và owner.
3. Đối soát dữ liệu mẫu cùng dữ liệu staging đại diện; chạy kiểm tra đúng nghĩa nghiệp vụ.
4. Lấy review kỹ thuật, owner Finance, consumer đối soát và vận hành theo policy R3.
5. Xuất bản song song chỉ số cũ/mới hoặc tách tên/phiên bản; công bố kế hoạch migration và khả năng quay lại.
6. Ghi release artifact, kết quả test, approvers, thời điểm cutover và kiểm tra sau triển khai.
7. Theo dõi dashboard, tổng tiền, freshness và downstream; chỉ đóng change sau khi đạt exit criteria.

## 20. Bài thực hành: phân loại và thiết kế approval

### Dữ kiện

Một tổ chức dùng ma trận R0–R3 và điểm số ở phần 4–5. Trong production có ba data product:

- `warehouse.prod.mart.fct_orders`: fact đơn hàng, một dòng/đơn hoàn tất; consumer gồm Finance dashboard và dịch vụ phân tích nội bộ.
- `lakehouse.prod.silver.orders_clean`: dữ liệu chuẩn hóa do Spark tạo, feed vào dbt.
- Topic `orders.completed.prod`: stream sự kiện, có consumer chạy liên tục; state/checkpoint phục vụ đối soát.

Ba thay đổi **độc lập**, mỗi thay đổi có một PR/change record riêng:

| Thay đổi | Nội dung | Thông tin được biết |
| --- | --- | --- |
| **A** | Sửa mô tả cột `order_id`, không sửa SQL/schema/config | CI kiểm tra Markdown đạt, không có dữ liệu bị thay |
| **B** | Thêm `discount_vnd` optional vào fact, giữ nguyên các cột cũ | Hai consumer đăng ký; một dashboard dùng `SELECT *`; chưa có test tương thích |
| **C** | Đổi checkpoint và cách khử trùng của stream `orders.completed.prod` | Job stateful, có replay 7 ngày, chưa có kế hoạch migration state và đối soát |

Giả định có người đề xuất `declared_risk`: A = R0, B = R1, C = R1. Policy áp dụng hard trigger R3 cho thay đổi stateful stream có nguy cơ mất/trùng dữ liệu và không có bằng chứng recovery.

**Yêu cầu thực hành:**

1. Với A, B, C, phân loại mức tối thiểu hợp lý và giải thích **bằng chứng quyết định**.
2. Chỉ ra vì sao tự khai B là R1 có thể chưa đủ; cần kiểm thử nào cho dashboard `SELECT *`?
3. Với C, mô tả ít nhất ba nguy cơ của việc đổi checkpoint/dedup và phê duyệt bắt buộc.
4. Đề xuất approvers cho từng thay đổi; phân biệt review code và approval deploy production.
5. Viết danh sách cổng CI cần thiết cho thay đổi B và C.
6. Thiết kế một change record cho C: affected asset, source/target, checkpoint, contract, rollback, test, environment, artifact digest.
7. Mô tả điều kiện dừng rollout và bằng chứng hậu kiểm của C.
8. Nếu trong quá trình review có consumer mới xuất hiện trong lineage, approval đã cấp cần được xử lý ra sao?

### Gợi ý tự đối chiếu

| Thay đổi | Nhận định | Lý do |
| --- | --- | --- |
| **A** | Có thể R0 | Chỉ đổi tài liệu, không đổi contract/số liệu; vẫn theo policy review tài liệu và CI |
| **B** | Không nên coi R1 đã được chứng minh; tạm nâng review/giữ gate | Dashboard dùng `SELECT *` có thể phụ thuộc thứ tự/số cột; cần consumer test, sau đó xác nhận mức thực |
| **C** | R3 cho tới khi chứng minh được an toàn và policy cho phép phân loại lại | Checkpoint và dedup stateful có khả năng làm lặp/mất event; chưa có migration/recovery |

**Với B**, bộ test cần kiểm tra downstream query thực tế, schema expected, xử lý nullable và dữ liệu mẫu, cũng như khả năng rollback. Nếu consumer được sửa hoặc xác nhận chịu được cột mới, và không có tác động khác, B có thể đạt R1 sau khi đủ bằng chứng.

**Với C**, cần sự tham gia của data product owner, nhóm stream/platform, owner consumer và người duyệt release theo policy. Kiểm tra các trường hợp replay offset, retry sau lỗi, out-of-order/late events, dedup theo khóa, khôi phục state và parity trước/sau. Ghi rõ không được xóa checkpoint cũ hoặc mở rộng consumer trước khi hoàn tất test.

### Một bài kiểm tra nhận định định lượng

Giả sử một thay đổi không có hard trigger có điểm: phạm vi consumer = 2, tác động dữ liệu = 1, vận hành/SLO = 2, phục hồi = 1. Khi đó:

```text
S = 2 + 1 + 2 + 1 = 6
Theo rubric minh họa: tổng 6 -> tối thiểu R2
```

Nếu cùng thay đổi lại mở quyền đọc PII chưa được kiểm soát, **hard trigger nâng lên R3** bất kể S. Nếu phạm vi consumer chưa biết, không chấm chiều đó bằng 0 để hạ mức; phải yêu cầu impact review.

## 21. Checklist trước khi bấm Approve hoặc Deploy

### Với người đề nghị thay đổi

- [ ] Mô tả chính xác thay đổi logic, schema, contract, SLO, quyền và dữ liệu lịch sử.
- [ ] Có danh sách asset và environment; nêu rõ phạm vi thời gian/partition nếu backfill.
- [ ] Có bằng chứng downstream từ lineage, usage và owner; đánh dấu giới hạn còn thiếu.
- [ ] Đã phân loại R0–R3 và kiểm tra hard triggers; không tự chọn mức thấp thiếu căn cứ.
- [ ] Có test đúng kiểu thay đổi: unit, contract, consumer, data quality, security và performance khi cần.
- [ ] Có migration, canary/parallel run, rollback và tiêu chí dừng phù hợp.
- [ ] Có release artifact, config revision và CI report được liên kết.

### Với người phê duyệt

- [ ] Vai trò reviewer phù hợp với ảnh hưởng kỹ thuật/nghiệp vụ/bảo mật.
- [ ] Những thay đổi nhạy cảm đã có review độc lập theo policy.
- [ ] Kết quả CI/staging dùng đúng commit/artifact/config được đề nghị.
- [ ] Các sai lệch dữ liệu được giải thích và chấp nhận có căn cứ.
- [ ] Không có consumer trọng yếu chưa được xác nhận khi yêu cầu review.
- [ ] Có runbook và nguồn quan sát kiểm chứng kết quả sau deploy.
- [ ] Approval có dấu thời gian, danh tính, phạm vi và bị đánh giá lại khi thay đổi nội dung.

### Với người vận hành production

- [ ] Deployment gate đúng môi trường đã được phê duyệt; không bypass ngoài quy trình.
- [ ] Tham số runtime, ngày backfill, bucket/topic/checkpoint khớp change record.
- [ ] Chỉ promote artifact đã kiểm tra, không build ngầm lại hoặc sửa config thủ công.
- [ ] Theo dõi schema thực, freshness, data tests, metric nghiệp vụ và consumer.
- [ ] Khi rollback, kiểm tra cả trạng thái dữ liệu đã ghi, offset và tác động downstream.
- [ ] Lưu audit trail và kết quả hậu kiểm; đóng change khi đạt tiêu chí.

## 22. Ghi nhớ cốt lõi

Một quy trình CI/CD tốt trong Data Engineering phải cho phép thay đổi **rủi ro thấp đi nhanh**, đồng thời có đủ bằng chứng và người chịu trách nhiệm khi thay đổi **có thể làm sai dữ liệu, gián đoạn downstream hoặc mở rộng quyền truy cập**. Phê duyệt theo mức ảnh hưởng bắt đầu từ hiểu contract, ngữ nghĩa và phạm vi thực tế, rồi kết hợp chính sách tự động với đánh giá của owner phù hợp.

Việc triển khai an toàn không kết thúc ở nút *Approve*. Cần ràng buộc approval với commit/artifact và môi trường, kiểm thử trên staging, quan sát kết quả production, có kế hoạch khôi phục dữ liệu và giữ audit trail. Đây là cách kết nối **dbt, Spark, warehouse/lakehouse, streaming, data quality, lineage và DataOps** thành quy trình phát hành có thể kiểm chứng và cải tiến liên tục.

