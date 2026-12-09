# Quản lý quyền sở hữu, quy trình rà soát và phê duyệt thay đổi

Trong hệ thống khai báo, một thay đổi nhỏ trong đặc tả có thể khiến engine đọc thêm dữ liệu, thay đổi kết quả truy vấn, kích hoạt một tập quy tắc khác hoặc làm controller tạo và sửa tài nguyên. Vì vậy, quản lý thay đổi cần trả lời rõ ba câu hỏi: **ai chịu trách nhiệm cho đặc tả, ai có thẩm quyền rà soát và ai được phép phê duyệt để thay đổi có hiệu lực**.

Quyền sở hữu không chỉ là tên người viết file. Một đặc tả có thể liên quan đồng thời đến nghiệp vụ, schema dữ liệu, DSL, quyền truy cập, vận hành và tài nguyên do controller quản lý. Người hiểu quy tắc nghiệp vụ có thể xác nhận kết quả đúng; người phụ trách schema có thể đánh giá tương thích; người vận hành có thể xem xét tác động đến tải và khả năng phục hồi; người có thẩm quyền bảo mật có thể đánh giá quyền và ranh giới tin cậy.

Một quy trình tốt gắn trách nhiệm với phạm vi rõ ràng, lưu lại lý do thay đổi, yêu cầu đúng nhóm chuyên môn xem xét, tự động kiểm tra những điều có thể kiểm chứng và ghi lại quyết định phê duyệt. Việc triển khai sau đó phải có kế hoạch quan sát, xử lý lỗi và quay lui hoặc tiến hành sửa chữa có kiểm soát.

Bài học này áp dụng cho SQL và query DSL, rule engine, constraint model, Java-based configuration, schema, pipeline xử lý dữ liệu và desired-state controller. Mục tiêu là thiết lập một vòng đời thay đổi có thể truy vết, kiểm tra và chịu trách nhiệm.

## 1. Vì sao hệ thống khai báo cần quản lý thay đổi?

Đặc tả khai báo thường ngắn hơn phần triển khai mà engine tạo ra. Một dòng cấu hình hoặc predicate có thể ảnh hưởng đến nhiều thành phần.

Ví dụ:

~~~yaml
policy:
  eligibleOrders:
    where:
      status: PAID
      customerActive: true
    maximumAgeDays: 30
~~~

Thay đổi maximumAgeDays từ 30 thành 365 có thể:

- Làm tập đơn hàng đủ điều kiện lớn hơn.
- Tăng số hàng database phải đọc.
- Tăng kích thước state của pipeline.
- Thay đổi số kết quả của báo cáo.
- Tạo thêm công việc cho downstream consumers.
- Thay đổi quyết định nghiệp vụ hoặc nghĩa vụ lưu trữ.

Do đó, việc sửa file hợp lệ về cú pháp chưa đủ để chứng minh thay đổi an toàn.

### 1.1. Một thay đổi có nhiều loại tác động

| Loại tác động | Câu hỏi cần trả lời |
|---|---|
| Nghiệp vụ | Kết quả mới có đúng chính sách không? |
| Dữ liệu | Schema, nullability, cardinality hoặc retention có đổi không? |
| Thực thi | Query plan, solver search hoặc pipeline cost có đổi không? |
| Bảo mật | Quyền đọc/ghi và trust boundary có đổi không? |
| Vận hành | Có ảnh hưởng latency, throughput, recovery hoặc availability không? |
| Tích hợp | Consumer, API hoặc resource khác có còn tương thích không? |
| Tuân thủ | Có thay đổi audit, retention hoặc dữ liệu nhạy cảm không? |

### 1.2. Cú pháp hợp lệ không đồng nghĩa semantics đúng

Một YAML manifest có thể parse thành công nhưng chỉ định nhầm namespace. Một SQL query có thể chạy được nhưng thiếu tenant predicate. Một rule có thể type-check nhưng diễn đạt sai điều kiện nghiệp vụ. Một DSL compiler có thể sinh plan hợp lệ nhưng thay đổi thứ tự xử lý.

Review phải đi qua ý nghĩa và tác động, không dừng ở syntax validation.

## 2. Phân biệt các loại quyền sở hữu

Một thành phần có thể có nhiều loại owner. Không nên gom tất cả vào một vai trò duy nhất.

| Phạm vi | Trách nhiệm chính | Ví dụ |
|---|---|---|
| Product/domain owner | Xác nhận mục tiêu và quy tắc nghiệp vụ | Điều kiện đơn hàng hợp lệ |
| Specification owner | Duy trì DSL, query, rule hoặc manifest | Policy file, query definition |
| Schema/API owner | Quản lý contract dữ liệu và tương thích | Event schema, table schema |
| Platform/runtime owner | Quản lý engine và cách thực thi | Query runtime, solver, controller |
| Security owner | Rà soát quyền và trust boundary | Tenant isolation, secret access |
| Data owner/steward | Chất lượng, phân loại và sử dụng dữ liệu | Data product, retention |
| Service/resource owner | Chịu trách nhiệm vận hành thành phần | Database, topic, deployment |
| Change approver | Có thẩm quyền chấp thuận theo policy | Maintainer hoặc reviewer được chỉ định |

Một người có thể giữ nhiều vai trò trong nhóm nhỏ, nhưng các trách nhiệm vẫn nên được phân biệt. Với thay đổi rủi ro cao, người đề xuất không nên tự thực hiện toàn bộ việc review và approval.

### 2.1. Owner chịu trách nhiệm, không phải độc quyền mọi quyết định

Owner đảm bảo có người duy trì thành phần, trả lời câu hỏi và xử lý vấn đề. Owner có thể mời reviewer từ nhóm khác khi thay đổi vượt qua ranh giới chuyên môn.

Ví dụ, team Order sở hữu policy tính điều kiện đơn hàng, nhưng thay đổi đọc thêm dữ liệu từ Customer cần schema/data owner review. Thay đổi tạo quyền đọc mới cần security review.

### 2.2. Phân biệt owner với operator

Owner quyết định hoặc chịu trách nhiệm về thiết kế và hành vi của thành phần. Operator triển khai, theo dõi và xử lý vận hành theo quyền được giao. Hai vai trò có thể thuộc cùng team nhưng không mặc định đồng nhất.

### 2.3. Trách nhiệm cần có người thay thế

Nếu chỉ một cá nhân biết cách phê duyệt hoặc phục hồi một đặc tả, tổ chức có single point of failure. Mỗi vùng quan trọng nên có owner chính, backup owner và đường escalation.

## 3. Xác định ownership bằng ranh giới rõ ràng

Ownership cần được gắn với những thành phần có thể nhận diện: thư mục, package, service, schema, topic, policy namespace hoặc resource group.

Ví dụ CODEOWNERS:

~~~text
/content/knowledge/policies/orders/   @team-order-domain
/schemas/orders/                      @team-data-platform
/infrastructure/production/           @team-platform-ops
/security/policies/                   @team-security
~~~

Đây là ví dụ về quy ước repository. Cú pháp và cách enforcement phụ thuộc nền tảng quản lý mã nguồn.

### 3.1. CODEOWNERS không tự bảo đảm approval

Một file CODEOWNERS có thể gợi ý reviewer hoặc xác định người chịu trách nhiệm. Để bắt buộc review, repository cần bật branch protection hoặc quy tắc tương đương: yêu cầu approval từ code owner, chặn merge khi check thất bại và giới hạn quyền bypass.

Không nên cho rằng chỉ thêm tên team vào file là đã tạo ra một approval gate.

### 3.2. Ownership map

Với hệ thống có nhiều loại đặc tả, có thể duy trì catalog ownership:

| Component | Owner | Backup | Required reviewers |
|---|---|---|---|
| Order eligibility policy | Order domain | Order platform | Domain, data |
| Customer event schema | Data platform | Integration team | Producer, consumer |
| Query execution config | Database platform | SRE | DBA, service owner |
| Tenant access policy | Security | Platform security | Security, domain |
| Deployment manifest | Service team | Platform ops | Service, operations |

Catalog nên chỉ ra cách liên hệ owner, nơi đặt source of truth và quy trình escalation. Thông tin này cần được cập nhật khi team hoặc service thay đổi.

### 3.3. Ownership theo component, không theo người sửa gần nhất

Người vừa sửa file không tự động trở thành owner. Ownership nên dựa trên quyết định tổ chức và trách nhiệm vận hành. Khi reviewer thay đổi, quyền sở hữu cần được cập nhật qua quy trình có audit.

## 4. Quyền sở hữu trong desired-state systems

Trong desired-state system, cần phân biệt:

- Người sở hữu source manifest.
- Người có quyền sửa desired spec.
- Controller sở hữu status hoặc field được sinh tự động.
- Operator hoặc platform team sở hữu cluster-level policy.
- Người dùng sở hữu một số field cấu hình.
- Admission policy có quyền từ chối hoặc chuẩn hóa resource.

Ví dụ một Deployment có thể chứa field do team ứng dụng khai báo và field do platform controller quản lý. Nếu hai controller cùng ghi một field, hệ thống có thể xuất hiện drift hoặc reconcile loop.

### 4.1. Field ownership

Một resource nên có quy ước ai quản lý từng nhóm field. Controller chỉ nên thay đổi field thuộc quyền của nó hoặc được ủy quyền rõ ràng.

Nếu engine hỗ trợ managed fields hoặc server-side apply, thông tin field manager có thể giúp phát hiện xung đột. Nhưng metadata kỹ thuật không thay thế quyết định ownership ở cấp tổ chức.

### 4.2. Source of truth

Cần xác định nơi nào là nguồn chính thức:

- Git manifest.
- Policy registry.
- Database configuration table.
- API resource.
- Controller-generated state.

Nếu có nhiều bản sao có thể chỉnh sửa độc lập, cần quy định bản nào thắng và cách đồng bộ. Không để một thao tác thủ công trên runtime bị ghi đè mà không có dấu vết.

### 4.3. Generated files

Artifact được sinh từ schema hoặc DSL compiler nên có nguồn gốc rõ ràng. Thay đổi trực tiếp generated output có thể bị ghi đè ở lần build sau hoặc tạo khác biệt không thể tái lập.

Review nên tập trung vào source of truth và xác minh generated artifact tương ứng. Nếu repository yêu cầu commit artifact sinh ra, phải kiểm tra nó khớp với source và generator version.

## 5. Vai trò đề xuất, review, approval và triển khai

Một quy trình có thể phân chia trách nhiệm như sau:

~~~text
Requester / Author
       |
       v
Owner checks scope and completeness
       |
       v
Domain + technical + security review
       |
       v
Automated validation gates
       |
       v
Authorized approver
       |
       v
Staged deployment
       |
       v
Monitoring and audit
       |
       v
Close change or rollback/remediate
~~~

Các vai trò:

- **Requester:** nêu vấn đề, nhu cầu và tác động mong muốn.
- **Author:** chuẩn bị thay đổi, test và tài liệu.
- **Owner:** xác nhận phạm vi và đảm bảo đúng reviewer.
- **Reviewer:** đánh giá một khía cạnh chuyên môn.
- **Approver:** chấp thuận theo quyền được quy định.
- **Operator/releaser:** thực hiện triển khai theo quy trình.
- **Incident owner:** điều phối xử lý nếu thay đổi gây sự cố.

Một người có thể đảm nhiệm nhiều vai trò trong thay đổi nhỏ. Với thay đổi có rủi ro lớn, cần tách quyền để giảm xung đột lợi ích và sai sót.

## 6. Phân loại mức độ rủi ro của thay đổi

Không phải mọi thay đổi đều cần cùng một số vòng review. Phân loại rủi ro giúp chọn đúng mức kiểm soát.

| Mức | Ví dụ | Review/gate thường cần |
|---|---|---|
| Thấp | Sửa mô tả, đổi comment, format | Owner review hoặc check tự động |
| Trung bình | Thêm filter không đổi contract | Domain owner, test và plan review |
| Cao | Đổi schema, semantics, query scope hoặc resource quyền hạn | Domain, data/platform, security khi liên quan; rollout plan |
| Rất cao | Thay đổi quyền production, migration phá tương thích, xóa dữ liệu | Nhiều approver độc lập, migration/recovery plan, change window và audit |

Mức rủi ro cần xét blast radius, khả năng phục hồi, độ nhạy dữ liệu, tính không đảo ngược và số hệ thống phụ thuộc. Không chỉ xét số dòng diff.

### 6.1. Tác động nhỏ trong file có thể có blast radius lớn

Đổi một predicate từ AND sang OR có thể mở rộng tập dữ liệu đáng kể. Đổi một selector trong manifest có thể áp dụng cho nhiều resource. Thay một default trong schema có thể ảnh hưởng mọi producer/consumer.

Hãy đánh giá semantics và phạm vi áp dụng, không dùng kích thước diff làm đại diện cho rủi ro.

### 6.2. Thay đổi khẩn cấp

Emergency change có thể dùng quy trình rút gọn để khôi phục dịch vụ, nhưng vẫn cần người chịu trách nhiệm, ghi lại lý do, phạm vi và hành động. Sau khi ổn định, phải bổ sung review và hậu kiểm theo policy.

## 7. Yêu cầu của một change proposal tốt

Một đề xuất thay đổi nên giúp reviewer hiểu điều gì sẽ khác và vì sao.

Nội dung tối thiểu:

1. Vấn đề hiện tại hoặc mục tiêu cần đạt.
2. Owner và service/component bị ảnh hưởng.
3. Đặc tả hiện tại và đặc tả sau thay đổi.
4. Semantics dự kiến, bao gồm null, ordering, defaults và side effects nếu liên quan.
5. Các consumer hoặc resource phụ thuộc.
6. Tác động dữ liệu, hiệu năng, bảo mật và vận hành.
7. Kiểm thử đã chạy và kết quả.
8. Plan preview hoặc diff nếu engine hỗ trợ.
9. Cách rollout và quan sát.
10. Kế hoạch rollback hoặc forward-fix.
11. Migration và compatibility window.
12. Reviewer/approver cần thiết.

### 7.1. Mô tả bằng hành vi trước và sau

Ví dụ:

- Trước: query chỉ lấy đơn đã thanh toán trong 30 ngày.
- Sau: query lấy đơn đã thanh toán trong 90 ngày.
- Tác động: tăng số hàng đọc và thay đổi báo cáo doanh thu theo kỳ.
- Kiểm soát: benchmark trên dữ liệu đại diện, xem plan và xác nhận quyền truy cập theo tenant.

Mô tả như vậy giúp reviewer tập trung vào hệ quả.

### 7.2. Nêu rõ điều không biết

Nếu chưa đo được cardinality, chưa xác định được consumer tương thích hoặc chưa có rollback an toàn, ghi rõ điều đó. Không trình bày giả định như một guarantee.

## 8. Quy trình review nhiều lớp

Một thay đổi declarative có thể cần nhiều loại review. Mỗi reviewer nên tập trung vào phần thuộc chuyên môn.

### 8.1. Domain review

Xác nhận:

- Quy tắc mới có đúng nghiệp vụ?
- Có trường hợp biên nào bị bỏ sót?
- Thứ tự ưu tiên rule có đúng?
- Default có thay đổi hành vi không?
- Kết quả sai hoặc thiếu có gây hậu quả gì?

### 8.2. Data/schema review

Xác nhận:

- Field, type, nullability và default.
- Event identity và version.
- Producer/consumer compatibility.
- Backfill và retention.
- Data lineage và ownership.
- Migration có bảo toàn dữ liệu không?

### 8.3. Runtime/performance review

Xác nhận:

- Logical/physical plan có thay đổi?
- Access path hoặc index có còn phù hợp?
- Cardinality và state size có thể tăng?
- Solver branching hoặc pipeline fan-out có tăng?
- Retry, checkpoint, memory và network có đủ?
- Có benchmark hoặc plan comparison?

### 8.4. Security review

Xác nhận:

- Query scope và tenant boundary.
- Data classification.
- Secrets và credentials.
- Service account permissions.
- Function/capability allowlist.
- Audit và retention.
- Có mở rộng quyền hoặc trust boundary không?

### 8.5. Operations review

Xác nhận:

- Monitoring và alert.
- Rollout strategy.
- Recovery/rollback.
- Capacity và rate limits.
- Maintenance window.
- Runbook và escalation.
- Có thể nhận diện thay đổi trong production không?

### 8.6. Review phải có kết luận cụ thể

Reviewer nên để lại trạng thái rõ: approved, changes requested hoặc comment cần giải đáp. Một biểu tượng reaction hoặc trao đổi ngoài hệ thống không nên thay thế approval được lưu trong change record nếu policy yêu cầu audit.

## 9. Phê duyệt và separation of duties

Approval xác nhận thay đổi đã qua các bước kiểm soát theo policy. Nó không phải bằng chứng tuyệt đối rằng thay đổi không có lỗi.

### 9.1. Quyền approval dựa trên phạm vi

Một người có thể phê duyệt domain logic nhưng không có quyền phê duyệt production security policy. Cần quy định nhóm approver cho từng loại tài nguyên hoặc mức rủi ro.

### 9.2. Tách người tạo và người phê duyệt

Với thay đổi nhạy cảm, nên yêu cầu ít nhất một reviewer độc lập với author. Với quyền production, schema migration phá tương thích hoặc thay đổi dữ liệu không đảo ngược, có thể cần hai approver thuộc các trách nhiệm khác nhau.

### 9.3. Approval phải gắn với phiên bản diff

Nếu author sửa nội dung sau khi được approve, approval cũ có thể không còn hợp lệ. Nền tảng quản lý thay đổi nên reset approval khi commit mới làm thay đổi nội dung cần review hoặc lưu digest/version đã được duyệt.

### 9.4. Không bypass kiểm soát mà không có lý do

Quyền bypass nên giới hạn cho vai trò đặc biệt và có audit. Nếu phải bypass trong sự cố, ghi người thực hiện, thời điểm, lý do và hậu kiểm.

## 10. Branch protection và change gates

Một repository có thể dùng các quy tắc như:

- Pull request bắt buộc.
- Required code owner review.
- Số lượng approval tối thiểu.
- CI checks phải pass.
- Chặn force push hoặc direct push vào protected branch.
- Chặn merge khi conversation chưa được resolve.
- Signed commit hoặc verified identity nếu policy yêu cầu.
- Giới hạn bypass quyền quản trị.

Cấu hình cụ thể phụ thuộc nền tảng. Điều cần đạt là không thể đưa thay đổi quan trọng vào nhánh phát hành chỉ bằng một thao tác cá nhân ngoài quy trình.

### 10.1. CODEOWNERS và branch rules phải khớp

Nếu CODEOWNERS chỉ định team nhưng branch protection không yêu cầu code owner approval, review có thể chỉ mang tính gợi ý. Ngược lại, required reviewer không đúng team có thể tạo approval hình thức.

Kiểm tra định kỳ ownership map, team membership và branch policy.

### 10.2. Approval không thay thế CI

Reviewer không thể kiểm tra thủ công mọi trường hợp input hoặc mọi schema combination. Automated validation bổ sung bằng cách chạy lặp lại các kiểm tra xác định được.

### 10.3. CI pass không thay thế review nghiệp vụ

CI có thể chứng minh file hợp lệ, test pass và plan được tạo. Nó không tự biết thay đổi có phù hợp chính sách kinh doanh hoặc có được phép mở rộng dữ liệu hay không.

## 11. Automated validation cho declarative artifacts

Tùy loại đặc tả, pipeline CI có thể gồm:

1. Parse và lint.
2. Schema validation.
3. Type checking và name resolution.
4. Static policy/security checks.
5. Unit và integration tests.
6. Compatibility checks.
7. Logical/physical plan generation.
8. Plan diff và cost thresholds.
9. Performance benchmark.
10. Desired-state diff/preview.
11. Package/signature/provenance validation.

### 11.1. Syntax và schema validation

Kiểm tra YAML/JSON/DSL parse được và field có đúng schema. Phát hiện typo, field không hỗ trợ, kiểu dữ liệu sai và version không tương thích.

### 11.2. Semantic validation

Kiểm tra điều kiện nghiệp vụ, invariant, nullability, range, duplicate rule, unresolved symbol và quyền truy cập. Một file đúng schema vẫn có thể sai semantics.

### 11.3. Plan preview

Nếu engine hỗ trợ explain hoặc dry-run, tạo plan trước và sau thay đổi. Lưu ý plan preview không phải lúc nào cũng dự đoán chính xác runtime khi dữ liệu, statistics hoặc environment thay đổi.

### 11.4. Cost guard

Có thể đặt ngưỡng cảnh báo cho estimated rows, state size, memory hoặc fan-out. Không dùng một con số cost duy nhất làm hard gate nếu model chưa hiệu chỉnh; kết hợp plan review với benchmark và dữ liệu đại diện.

### 11.5. Policy-as-code

Một số quy tắc có thể tự động kiểm tra:

- Không dùng wildcard quyền rộng.
- Không cho phép raw SQL fragment từ input.
- Không tạo resource public ngoài policy.
- Không bỏ tenant predicate bắt buộc.
- Không xóa field chưa có migration.
- Không dùng image tag mutable trong production nếu policy yêu cầu immutable reference.

Policy-as-code cần version, owner, test và quy trình ngoại lệ giống các đặc tả khác.

## 12. Rà soát semantics của thay đổi

Reviewer cần kiểm tra những thay đổi có thể không lộ ra qua syntax diff.

### 12.1. Predicate và logic

- AND đổi thành OR có làm mở rộng tập kết quả?
- NOT có tương tác đúng với NULL/UNKNOWN?
- Rule priority có đổi?
- Closed-world và open-world assumption có khác?
- Default hoặc fallback có thay đổi?

### 12.2. Data shape và type

- Field mới nullable hay required?
- Type widening có ảnh hưởng consumer?
- Timestamp có đổi timezone?
- Decimal precision/scale có đủ?
- Enum có giá trị mới mà consumer cũ không hiểu?

### 12.3. Ordering và determinism

- Query có dựa vào thứ tự không được bảo đảm?
- Parallel execution có làm thay đổi thứ tự observable?
- Solver có trả nghiệm khác khi heuristic đổi?
- Replay có cùng input snapshot và reference data?

### 12.4. Side effects và retry

- Function mới có gọi network hoặc ghi dữ liệu?
- Retry có thể lặp tác dụng phụ?
- Consumer có idempotent?
- Controller có ghi field ngoài ownership?
- Thay đổi có tạo thêm notification hoặc event?

### 12.5. Authorization

- Query có đọc thêm bảng hoặc cột nhạy cảm?
- Tenant predicate có còn được áp dụng?
- Service account có cần quyền mới?
- DSL function registry có mở capability mới?
- Data export có vượt phạm vi người dùng?

## 13. Schema evolution và tương thích

Thay đổi schema hoặc event contract cần được review theo cả producer và consumer.

### 13.1. Backward compatibility

Consumer mới đọc được dữ liệu cũ không? Field mới có default? Enum cũ có xử lý giá trị mới an toàn?

### 13.2. Forward compatibility

Consumer cũ có bỏ qua field mới hoặc từ chối event không? Có parser strict chỉ chấp nhận schema đã biết?

### 13.3. Expand-and-contract migration

Một cách triển khai phổ biến:

1. Thêm field hoặc contract mới theo cách tương thích.
2. Deploy consumer có thể đọc cả cũ và mới.
3. Deploy producer bắt đầu ghi field mới.
4. Backfill dữ liệu nếu cần.
5. Chuyển consumer sang dùng field mới.
6. Xác nhận không còn reader cũ.
7. Loại bỏ field cũ trong một thay đổi riêng.

Không xóa field cũ ngay khi producer mới đã deploy; consumer cũ có thể vẫn đang chạy.

### 13.4. Versioning của DSL và policy

Policy cần biết DSL version, schema version và function registry version. Khi semantics của toán tử hoặc default thay đổi, policy cũ có thể cần migration hoặc giữ runtime compatibility.

Không dùng một version duy nhất cho nhiều contract độc lập nếu chúng có vòng đời khác nhau.

## 14. Review query và execution plan

Với thay đổi SQL hoặc query DSL, review nên xem cả câu truy vấn lẫn plan.

Cần kiểm tra:

- Filter và join predicate.
- Tenant scope.
- Null semantics.
- Projection và dữ liệu nhạy cảm.
- Cardinality ước lượng.
- Access path và index.
- Join order/algorithm.
- Sort, aggregate và spill.
- Parameter sensitivity.
- Plan khác nhau theo dữ liệu đại diện.

Ví dụ thay đổi:

~~~sql
WHERE status = 'PAID'
  AND created_at >= :start_time
~~~

thành:

~~~sql
WHERE status IN ('PAID', 'REFUNDED')
  AND created_at >= :start_time
~~~

Đây là thay đổi semantics có thể tăng số hàng, thay đổi index selectivity và tác động báo cáo. Reviewer cần xác nhận nghiệp vụ và đo workload, dù SQL vẫn parse và test đơn giản vẫn pass.

### 14.1. Plan diff cần lưu context

Lưu database version, schema/index version, statistics context, representative parameters và plan. Nếu không, plan diff có thể so sánh hai môi trường không tương đương.

### 14.2. Không ép optimizer theo cảm tính

Index hint hoặc plan forcing có thể hữu ích trong trường hợp cụ thể, nhưng tăng coupling với engine và dữ liệu. Chỉ áp dụng khi có evidence, owner và kế hoạch xem xét lại.

## 15. Review rule engine, constraint model và DSL

### 15.1. Rule engine

Xem rule priority, activation, salience, conflict resolution, recursion và termination. Thêm một rule có thể kích hoạt nhiều rule khác hoặc tạo vòng lặp.

Review cần có test cho thứ tự kích hoạt và các rule tương tác.

### 15.2. Constraint model

Xem domain, invariant, objective, bounds và solver termination criteria. Một constraint mới có thể khiến model infeasible hoặc làm search space lớn hơn.

Yêu cầu test với model feasible, infeasible và trường hợp biên. Ghi rõ timeout có nghĩa chưa tìm được nghiệm hay đã chứng minh không có nghiệm.

### 15.3. DSL compiler

Review grammar, AST, type rules, name resolution, optimizer rewrites và generated plan. Khi thay đổi semantics, cần versioning hoặc migration cho source đã lưu.

### 15.4. Function registry và capability

Function mới cần khai báo signature, purity/effect, determinism, cost, timeout và quyền sử dụng. Function có side effect cần review cao hơn function thuần vì retry hoặc reorder có thể tạo hành vi quan sát được.

## 16. Review desired-state changes

Với manifest hoặc configuration desired state, cần kiểm tra:

- Resource identity và namespace.
- Field ownership.
- Defaults và admission mutation.
- Selector/label ảnh hưởng tập resource.
- Replica, storage, network và permission.
- Quota và capacity.
- Controller behavior và reconciliation.
- Immutable fields.
- Destructive replacement.
- Drift giữa Git và runtime.

### 16.1. Diff và plan preview

Một công cụ diff có thể chỉ ra resource nào sẽ tạo, sửa, thay thế hoặc xóa. Reviewer nên chú ý các thay đổi có thể gây downtime, mất volume, đổi endpoint hoặc mở quyền.

### 16.2. Drift không tự động cho phép overwrite

Runtime có thể khác Git vì emergency fix, autoscaling hoặc controller khác quản lý. Trước khi apply, cần biết ai sở hữu thay đổi đó và nguồn nào là authoritative.

### 16.3. Destructive change

Xóa database, volume, topic hoặc secret reference cần xác nhận dependency và backup/recovery. Một manifest diff có dấu delete không cho biết dữ liệu có thể khôi phục hay không.

## 17. Rollout có kiểm soát

Sau approval, không phải lúc nào cũng nên áp dụng đồng loạt.

Các chiến lược có thể gồm:

- Development/staging trước production.
- Canary theo tenant hoặc partition.
- Percentage rollout.
- Shadow evaluation.
- Dual-read hoặc dual-write trong migration.
- Feature flag.
- Phased schema migration.
- Reconciliation theo batch.

### 17.1. Shadow evaluation

Có thể chạy policy mới song song với policy hiện tại nhưng chỉ ghi decision khác biệt, chưa thực hiện side effect. So sánh kết quả trên dữ liệu thật đã được kiểm soát để tìm semantic drift.

Shadow mode cần tránh gọi lại external side effects. Function trong policy mới nên thuần hoặc dùng snapshot/capability giả lập.

### 17.2. Canary

Áp dụng thay đổi cho một phần traffic/resource. Theo dõi latency, error rate, query plan, resource usage, decision distribution và business metrics.

Canary phải có tiêu chí dừng rõ ràng. Nếu chỉ quan sát nhưng không định nghĩa threshold, rollout không có cơ chế kiểm soát.

### 17.3. Feature flag

Feature flag giúp bật/tắt hành vi theo phạm vi. Flag cần owner, default, expiry và audit. Flag cũ không được dọn có thể tạo nhiều nhánh logic và khiến trạng thái khó hiểu.

### 17.4. Reconciliation rollout

Với desired-state controller, apply manifest có thể kích hoạt reconcile nhiều lần. Cần theo dõi convergence, resource replacement, error và drift. Không đánh giá rollout chỉ bằng việc API server chấp nhận manifest.

## 18. Rollback, forward-fix và migration

Không phải mọi thay đổi đều có thể rollback bằng cách revert file.

### 18.1. Rollback cấu hình

Nếu chỉ thay đổi policy hoặc config có version, có thể khôi phục version trước. Cần bảo đảm runtime còn hỗ trợ schema và function registry của version đó.

### 18.2. Database migration

Thay đổi schema có thể phá dữ liệu hoặc không tương thích với ứng dụng cũ. Có thể cần forward migration để sửa dữ liệu thay vì chạy migration ngược.

### 18.3. Event đã phát không thể thu hồi đơn giản

Nếu policy mới đã phát event hoặc gọi external API, revert code không xóa tác dụng phụ đã xảy ra. Cần compensating action hoặc reconciliation.

### 18.4. Rollback plan cần điều kiện

Ghi rõ:

- Tín hiệu kích hoạt rollback.
- Ai có quyền quyết định.
- Artifact/version cần khôi phục.
- Dữ liệu có bị thay đổi không thể đảo ngược?
- Consumer có thể replay không?
- Có cần pause producer hoặc controller?
- Sau rollback cần xác minh gì?

### 18.5. Forward-fix

Khi state đã tiến tới một schema mới hoặc side effect đã xảy ra, forward-fix có thể an toàn hơn rollback. Quyết định cần owner dữ liệu/nghiệp vụ và vận hành cùng thống nhất.

## 19. Audit trail và provenance

Một thay đổi có thể truy vết cần lưu:

- Change/request ID.
- Author.
- Owner và reviewers.
- Approvers.
- Thời điểm đề xuất, review, approval và deploy.
- Commit hoặc artifact digest.
- Policy/schema/DSL version.
- CI results.
- Plan preview hoặc diff.
- Environment và rollout scope.
- Deployment actor.
- Kết quả quan sát.
- Rollback/incident liên quan.

### 19.1. Gắn approval với artifact

Nếu artifact thay đổi sau approval, cần approval mới. Digest hoặc immutable version giúp xác định chính xác nội dung đã được duyệt.

### 19.2. Provenance của generated artifacts

Ghi generator version, source revision và build identity. Điều này giúp xác minh artifact sinh ra từ đúng source và có thể tái tạo.

### 19.3. Audit log phải được bảo vệ

Người có quyền sửa policy không nên tùy ý sửa/xóa audit record của chính thay đổi đó. Cần retention, access control, integrity protection và khả năng xuất bằng chứng khi điều tra.

### 19.4. Không đưa secrets vào change record

Diff, plan và log có thể chứa literal hoặc thông tin nhạy cảm. Redact secrets, hạn chế quyền xem và giữ metadata cần thiết để truy vết.

## 20. Xử lý xung đột ownership và quyết định

Xung đột có thể xuất hiện khi hai team sửa cùng policy, hai controller cùng quản lý field hoặc một change ảnh hưởng nhiều service.

Quy trình xử lý:

1. Xác định source of truth và owner hiện tại.
2. Xác định phạm vi field/resource bị tranh chấp.
3. Đọc contract và quyết định ownership đã ghi.
4. Mời owner của các dependency liên quan.
5. Tách thay đổi nếu có thể.
6. Ghi quyết định, lý do và thời hạn nếu là ngoại lệ.
7. Cập nhật ownership map nếu trách nhiệm thực sự thay đổi.

Không giải quyết xung đột chỉ bằng cách để team có quyền ghi cuối cùng thắng. Điều đó tạo race condition ở cấp tổ chức.

### 20.1. Decision record

Một quyết định quan trọng nên lưu:

- Context và vấn đề.
- Các phương án đã cân nhắc.
- Lý do chọn phương án.
- Tác động và rủi ro đã biết.
- Owner quyết định.
- Ngày xem xét lại hoặc điều kiện hết hiệu lực.

Decision record giúp reviewer tương lai hiểu vì sao policy hiện tại tồn tại.

## 21. Chuyển giao quyền sở hữu

Khi service, schema hoặc policy chuyển team, cần bàn giao có kiểm soát.

Checklist bàn giao:

- Owner mới và backup được xác nhận.
- Quyền repository, registry và runtime được cập nhật.
- Runbook và dependency map được chuyển giao.
- Pending changes và known risks được liệt kê.
- Alert, dashboard và incident routing được cập nhật.
- Secrets/credentials được rotation nếu cần.
- Ownership catalog và CODEOWNERS được sửa.
- Quyền cũ được thu hồi đúng thời điểm.
- Có xác nhận nhận trách nhiệm.

Không nên đổi tên team trong một file rồi coi việc chuyển giao đã hoàn tất nếu quyền runtime và quy trình incident vẫn thuộc nhóm cũ.

## 22. Thay đổi khẩn cấp và hậu kiểm

Khi production đang gặp sự cố, có thể cần thay đổi nhanh để giảm tác động.

Một emergency change tối thiểu vẫn cần:

- Incident/change ID.
- Người yêu cầu và người thực hiện.
- Lý do khẩn cấp.
- Phạm vi thay đổi.
- Người chấp thuận theo emergency policy.
- Thời điểm và artifact được áp dụng.
- Kết quả sau thay đổi.
- Hạn hoàn tất hậu kiểm.

Sau khi hệ thống ổn định:

1. Tạo change record chính thức.
2. Review diff và quyết định khẩn cấp.
3. Chạy lại test/validation bị bỏ qua nếu an toàn.
4. Kiểm tra audit và permissions.
5. Ghi incident follow-up.
6. Cập nhật runbook hoặc policy nếu cần.
7. Xóa quyền bypass tạm thời.

Emergency path không nên trở thành con đường thường xuyên để né review.

## 23. Đo chất lượng quy trình thay đổi

Có thể theo dõi:

- Lead time từ đề xuất đến deploy.
- Tỷ lệ change cần sửa sau review.
- Change failure rate.
- Số incident liên quan đến config/policy.
- Thời gian phát hiện và khôi phục.
- Tỷ lệ thay đổi có owner và backup hợp lệ.
- Tỷ lệ artifact có provenance đầy đủ.
- Số lần bypass approval.
- Số reconcile loop hoặc plan regression sau deploy.
- Tỷ lệ rollback/forward-fix.

Không dùng chỉ số approval count để đánh giá chất lượng. Nhiều approval không đảm bảo review có chiều sâu; thời gian review quá dài cũng không tự chứng minh kiểm soát tốt.

### 23.1. Học từ thay đổi thất bại

Sau incident, xem lại:

- Owner có đúng không?
- Reviewer cần thiết có tham gia không?
- CI thiếu check nào?
- Plan preview có phản ánh production?
- Rollout có đủ nhỏ?
- Alert có phát hiện sớm?
- Rollback có khả thi?
- Có decision record hoặc runbook phù hợp?

Mục tiêu là cải thiện quy trình và hệ thống, không chỉ tìm người để quy trách nhiệm.

## 24. Ví dụ end-to-end: thay đổi policy eligibility

Giả sử team Order muốn thay đổi policy để chấp nhận cả đơn đã thanh toán và đã hoàn tiền trong báo cáo đối soát.

### 24.1. Đề xuất

Author ghi rõ:

- Policy owner: Order domain.
- Schema owner: Data platform.
- Consumer: Reconciliation service.
- Thay đổi predicate status.
- Tác động dự kiến lên cardinality và báo cáo.
- Có thể cần backfill lịch sử.

### 24.2. Review

Domain reviewer xác nhận semantics của REFUNDED. Data reviewer xác nhận enum/status compatibility. Runtime reviewer kiểm tra query plan và dữ liệu tăng. Security reviewer tham gia nếu query scope hoặc dữ liệu nhạy cảm thay đổi.

### 24.3. CI

Pipeline chạy:

- YAML/DSL schema validation.
- Type checking.
- Unit tests cho PAID, REFUNDED và trạng thái khác.
- Integration tests với database.
- Query plan preview.
- Benchmark trên dữ liệu đại diện.
- Authorization test theo tenant.

### 24.4. Approval

Approver xác nhận reviewer cần thiết đã đồng ý, diff vẫn là phiên bản được review và rollout plan có tiêu chí dừng. Approval được gắn với commit/artifact digest.

### 24.5. Rollout

Policy mới chạy shadow để so sánh decision distribution. Sau khi chấp nhận sai khác dự kiến, bật cho một nhóm tenant nhỏ rồi mở rộng dần.

### 24.6. Theo dõi và kết thúc

Theo dõi query latency, rows read, số bản ghi đối soát, error rate và consumer lag. Nếu vượt ngưỡng, dừng rollout và chuyển về policy version trước hoặc forward-fix theo migration plan.

Change record lưu owner, approvals, CI, artifact version và kết quả quan sát.

## 25. Checklist quản lý quyền sở hữu và thay đổi

- [ ] Mỗi policy, schema, DSL và resource có owner xác định.
- [ ] Có backup owner và đường escalation.
- [ ] Ownership map và CODEOWNERS được cập nhật.
- [ ] Branch protection thực thi required review khi cần.
- [ ] Source of truth được xác định.
- [ ] Field ownership giữa user, controller và platform rõ ràng.
- [ ] Change proposal mô tả before/after và blast radius.
- [ ] Rủi ro được phân loại theo tác động và khả năng phục hồi.
- [ ] Domain, data, runtime, security và operations review đúng phạm vi.
- [ ] CI kiểm tra syntax, schema, semantics, security và compatibility.
- [ ] Plan/diff được tạo và review khi engine hỗ trợ.
- [ ] Approval gắn với đúng artifact version/digest.
- [ ] Author và approver được tách khi policy yêu cầu.
- [ ] Rollout có scope, metrics và stop criteria.
- [ ] Rollback hoặc forward-fix có điều kiện và owner.
- [ ] Audit trail có provenance và được bảo vệ.
- [ ] Emergency change có hậu kiểm.
- [ ] Ownership transfer có bàn giao quyền và runbook.
- [ ] Kết quả production được phản hồi vào quy trình.

## 26. Nguyên tắc ghi nhớ

Quản lý thay đổi trong hệ thống khai báo bắt đầu bằng việc xác định ai sở hữu đặc tả, dữ liệu, engine và tài nguyên bị ảnh hưởng. Một thay đổi cần có mục tiêu, phạm vi, semantics, tác động và bằng chứng kiểm thử. Review phải có đúng chuyên môn; approval phải được thực thi bằng quyền và policy; rollout phải có quan sát và phương án phục hồi.

CODEOWNERS giúp định tuyến trách nhiệm nhưng cần branch protection để trở thành gate. CI kiểm tra những điều có thể tự động hóa nhưng không thay thế domain review. Plan preview giúp nhìn thấy cách engine dự định thực thi nhưng không thay thế runtime monitoring. Rollback source không tự đảo ngược event, migration hoặc external side effect đã xảy ra.

**Một thay đổi chỉ có thể được quản lý tốt khi trách nhiệm, quyết định, artifact và kết quả triển khai đều truy vết được.** Hãy gắn ownership với ranh giới rõ, phê duyệt theo mức rủi ro, giữ audit trail và kiểm tra hành vi sau khi engine áp dụng đặc tả.
