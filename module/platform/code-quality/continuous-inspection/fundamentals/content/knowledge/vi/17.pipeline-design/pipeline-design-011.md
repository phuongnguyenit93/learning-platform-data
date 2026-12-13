# Tách cổng chất lượng mã khỏi các điều kiện phát hành khác

Trong một pipeline CI/CD, nhiều điều kiện có thể quyết định một thay đổi có được merge hoặc một phiên bản có được phát hành hay không. Quality Gate về chất lượng mã đánh giá kết quả phân tích mã theo các chính sách như finding mới, coverage, duplication, complexity và quy tắc kiến trúc. Điều kiện phát hành (release conditions) đánh giá phạm vi rộng hơn: build và test, bảo mật, dependency, cấu hình, dữ liệu, phê duyệt, khả năng triển khai và mức sẵn sàng vận hành.

Hai nhóm điều kiện có liên quan nhưng trả lời những câu hỏi khác nhau. Một Quality Gate đạt không chứng minh ứng dụng đã sẵn sàng phát hành; một release check thất bại cũng không nhất thiết có nghĩa mã vi phạm quy tắc chất lượng. Nếu gộp mọi điều kiện thành một trạng thái duy nhất, nhóm khó biết bước nào thất bại, ai chịu trách nhiệm và cần sửa gì. Thiết kế tốt giữ từng quyết định có phạm vi, nguồn bằng chứng, owner và trạng thái riêng, sau đó tổng hợp chúng ở đúng điểm merge hoặc release.

## 1. Hai loại cổng trả lời hai câu hỏi khác nhau

**Quality Gate về chất lượng mã** trả lời: “Kết quả phân tích mã có đáp ứng chính sách chất lượng của phạm vi này không?” Nó thường dựa trên scanner, rule, quality profile và metric.

**Release gate / release conditions** trả lời: “Phiên bản hoặc thay đổi này có đáp ứng tất cả điều kiện cần thiết để phát hành an toàn và đúng quy trình không?” Nó tổng hợp nhiều loại bằng chứng kỹ thuật, vận hành và nghiệp vụ.

| Khía cạnh | Code Quality Gate | Release conditions / Release gate |
|---|---|---|
| Mục tiêu | Kiểm soát chất lượng cấu trúc và đặc tính mã | Xác nhận phiên bản đủ điều kiện phát hành/triển khai |
| Phạm vi | Mã mới, module hoặc toàn dự án được phân tích | Artifact, ứng dụng, cấu hình, dữ liệu, môi trường và quy trình phát hành |
| Bằng chứng | Static analysis findings, coverage, duplication, complexity, architecture rules | Build/test, scan bảo mật, dependency/license, artifact provenance, migration, approvals, operational readiness |
| Thời điểm thường dùng | Commit, PR, nhánh chính, phân tích định kỳ | Trước merge vào nhánh phát hành, trước release hoặc trước deploy |
| Owner chính | Code owner, maintainer quality profile, nhóm kỹ thuật | Release owner, service owner, platform/operations, security hoặc business approver tùy điều kiện |
| Kết quả | Mã đạt/không đạt chính sách chất lượng đã định nghĩa | Phiên bản đủ/không đủ điều kiện phát hành theo chính sách tổng thể |
| Ví dụ thất bại | Có issue mới nghiêm trọng; coverage mã mới dưới ngưỡng | Migration chưa diễn tập; artifact sai chữ ký; chưa có phê duyệt bắt buộc |

Code Quality Gate có thể là một điều kiện bắt buộc trong release gate, nhưng không thay thế các điều kiện khác. Ngược lại, release approval không nên được dùng để che việc Quality Gate thất bại nếu chính sách yêu cầu mã phải đạt.

## 2. Những điều kiện thuộc Quality Gate về chất lượng mã

Quality Gate cần kiểm tra các chỉ số và finding có định nghĩa rõ, gắn với phạm vi phân tích cụ thể.

### Finding và rule

- Issue mới theo severity hoặc loại finding.
- Vi phạm rule bắt buộc trong quality profile.
- Finding bảo mật do static analysis phát hiện, nếu thuộc phạm vi profile.
- Vi phạm kiến trúc hoặc dependency direction được kiểm tra tự động.
- Finding mới so với baseline, phân biệt với issue legacy.

### Metric chất lượng

- Line hoặc branch coverage trên mã mới.
- Duplication trên mã mới hoặc phạm vi đã chọn.
- Complexity theo hàm, phương thức hoặc module, tùy định nghĩa scanner.
- Maintainability metric hoặc remediation estimate nếu dự án có chính sách sử dụng.

### Tính đầy đủ của phân tích

Quality Gate cũng cần biết dữ liệu có đủ để đánh giá hay không: scanner có chạy thành công, report có được nạp, baseline có hợp lệ và kết quả có gắn đúng commit không. Thiếu report không đồng nghĩa metric đạt. Trạng thái cần phân biệt `Passed`, `Failed`, `Pending`, `Not evaluated` và `Error` theo khả năng nền tảng.

Các điều kiện này có thể được kiểm tra ở PR để phản hồi sớm, rồi chạy lại trên nhánh chính để theo dõi trạng thái toàn dự án. Mỗi lần chạy phải ghi rõ commit, baseline, scanner version, profile version và gate version.

## 3. Những điều kiện phát hành nằm ngoài Quality Gate mã

Một phiên bản có thể đạt các metric mã nhưng vẫn chưa sẵn sàng phát hành. Release conditions thường bao gồm những khía cạnh mà scanner mã không thể xác nhận đầy đủ.

### Build và kiểm thử hệ thống

- Build artifact thành công từ đúng commit và cấu hình phát hành.
- Unit, integration, contract, end-to-end hoặc regression suite bắt buộc đạt.
- Kiểm thử hiệu năng, tải, khả năng phục hồi hoặc tương thích đạt tiêu chí của dịch vụ.
- Smoke test trên môi trường staging hoặc môi trường tương đương đạt.

Một số test được chạy trong cùng pipeline PR, nhưng quyết định của test suite vẫn là trạng thái kiểm tra riêng. Không nên suy ra test đã đạt chỉ vì Quality Gate đạt.

### Bảo mật và dependency

- Dependency vulnerability scan và chính sách phiên bản thư viện.
- Container/image scan, infrastructure-as-code scan hoặc secret scan.
- Threat review, security test hoặc đánh giá rủi ro cho thay đổi nhạy cảm.
- Quyết định xử lý lỗ hổng nghiêm trọng, ngoại lệ có phê duyệt và thời hạn.

Static code analysis có thể phát hiện một số vấn đề bảo mật và đưa chúng vào Code Quality Gate. Release policy có thể cần đánh giá rộng hơn, chẳng hạn lỗ hổng trong image, runtime configuration hoặc dependency được triển khai. Cần xác định rõ nguồn finding và tránh tính cùng một finding hai lần trong báo cáo tổng hợp.

### Artifact và nguồn gốc phát hành

- Artifact được tạo từ commit/tag dự kiến.
- Artifact digest, chữ ký và provenance hợp lệ theo chính sách.
- SBOM hoặc danh sách thành phần được tạo nếu yêu cầu.
- Artifact được lưu ở registry đúng và không bị thay đổi sau khi kiểm tra.
- Phiên bản, tag và release notes nhất quán.

### Dữ liệu, cấu hình và khả năng tương thích

- Database migration đã được review, thử trên dữ liệu đại diện và có phương án rollback hoặc forward-fix.
- Cấu hình môi trường, secret reference và feature flag đã được kiểm tra.
- API/message/schema tương thích với consumer và phiên bản đang chạy.
- Kế hoạch triển khai theo giai đoạn, canary hoặc blue-green đã sẵn sàng khi cần.

### Vận hành và nghiệp vụ

- Monitoring, alert, dashboard và runbook sẵn sàng.
- SLO hoặc tiêu chí vận hành liên quan không bị vi phạm bởi kế hoạch phát hành.
- Có người trực và owner tiếp nhận sự cố nếu phát hành có rủi ro cao.
- Phê duyệt nghiệp vụ, compliance hoặc thay đổi theo lịch được hoàn tất khi chính sách yêu cầu.
- Kế hoạch truyền thông, hỗ trợ khách hàng hoặc chuyển đổi dữ liệu đã được chuẩn bị nếu cần.

Không phải mọi dự án đều cần mọi điều kiện trên. Chọn các release conditions dựa trên kiến trúc, mức rủi ro, quy định và loại thay đổi; tránh tạo một checklist dài mà không có owner hoặc bằng chứng cụ thể.

## 4. Vì sao cần tách trạng thái?

Nếu pipeline chỉ xuất một trạng thái `quality-check: failed`, người phát triển có thể không biết lỗi đến từ scanner, test, dependency hay approval. Một trạng thái tổng hợp không đủ để điều tra nguyên nhân hoặc đo thời gian xử lý.

Tách trạng thái giúp:

- Xác định chính xác điều kiện thất bại và người chịu trách nhiệm.
- Phân biệt lỗi chất lượng mã với lỗi build, test hoặc hạ tầng.
- Không để một kết quả pass ở nhóm này che một kết quả fail ở nhóm khác.
- Áp dụng thời điểm và mức bắt buộc khác nhau cho PR, release và deploy.
- Theo dõi xu hướng từng loại kiểm tra và phát hiện nơi pipeline gây chậm.
- Quản lý ngoại lệ đúng phạm vi mà không nới toàn bộ chính sách.

Ví dụ, PR có thể có Code Quality Gate `Passed`, unit test `Passed`, nhưng integration test `Failed`. Khi đó, mã đáp ứng chính sách static quality nhưng thay đổi chưa được xác nhận hoạt động đúng khi tích hợp. PR chưa nên được merge nếu integration check là required check.

Một trường hợp khác: toàn bộ kiểm tra kỹ thuật đạt nhưng release chưa có phê duyệt nghiệp vụ bắt buộc. Đây là release condition đang chờ, không phải lỗi code quality.

## 5. Mô hình pipeline với các cổng độc lập

Một pipeline có thể chạy các job độc lập hoặc song song sau khi checkout và build. Mỗi job công bố trạng thái riêng. Điểm tổng hợp sẽ kiểm tra các điều kiện bắt buộc cho hành động tương ứng.

```mermaid
flowchart TD
    A[Commit / Pull Request] --> B[Checkout đúng commit và baseline]
    B --> C[Build]
    C --> D[Unit và component tests]
    C --> E[Static code analysis]
    C --> F[Dependency / secret / container scans]
    D --> G[Integration và contract tests]
    E --> H[Code Quality Gate]
    F --> I[Security và dependency policy]
    G --> J[PR merge policy]
    H --> J
    I --> J
    J --> K{Required checks đạt?}
    K -- Không --> L[Chặn merge và hiển thị check thất bại]
    K -- Có --> M[Merge / build release candidate]
    M --> N[Artifact provenance và release tests]
    N --> O[Migration, config và operational readiness]
    O --> P[Approvals / Release Gate]
    P --> Q{Release conditions đạt?}
    Q -- Không --> R[Chặn release/deploy; xử lý điều kiện cụ thể]
    Q -- Có --> S[Phát hành / triển khai]
    S --> T[Smoke test và theo dõi sau deploy]
```

Sơ đồ là một mẫu tham khảo. Trong hệ thống thực tế, dependency scan hoặc test có thể chạy trước/sau build; một số release conditions được kiểm tra thủ công hoặc qua hệ thống khác. Điều quan trọng là mỗi kết quả gắn với đúng artifact, commit, môi trường và thời điểm.

## 6. Quyết định ở từng thời điểm trong vòng đời thay đổi

Không cần áp dụng cùng một bộ điều kiện ở mọi bước. Chọn gate theo hành động mà pipeline sắp thực hiện.

| Thời điểm | Code Quality Gate | Điều kiện khác thường gặp | Quyết định chính |
|---|---|---|---|
| Local / pre-commit | Lint, rule nhanh, test mục tiêu | Formatter, kiểm tra secret cục bộ | Phản hồi sớm cho lập trình viên |
| Pull request | Finding mới, coverage/duplication/complexity mã mới | Build, unit test, integration test, dependency/security scan | Có đủ điều kiện merge không? |
| Nhánh chính | Metric toàn dự án, finding mới sau merge | Test rộng, artifact build, scan định kỳ | Nhánh chính có ở trạng thái chấp nhận được không? |
| Release candidate | Phân tích mã trên commit/tag phát hành | Regression, performance, security, SBOM, migration rehearsal | Phiên bản có đủ bằng chứng phát hành không? |
| Trước deploy | Thường dùng kết quả Code Quality Gate đã gắn với artifact/commit | Approval, config, capacity, rollout plan, maintenance window | Có được phép triển khai vào môi trường đích không? |
| Sau deploy | Có thể phân tích lại hoặc xác minh finding nếu cần | Smoke test, health check, SLO, alert và rollback trigger | Triển khai có hoạt động ổn định không? |

Code Quality Gate trên PR thường kiểm soát mã mới. Release conditions có thể áp dụng trên toàn artifact hoặc môi trường. Nếu source commit không đổi nhưng artifact được đóng gói lại với dependency hoặc cấu hình khác, release checks cần xác minh artifact thực tế thay vì chỉ dựa vào trạng thái PR cũ.

## 7. Tạo trạng thái tổng hợp mà không làm mất chi tiết

Pipeline có thể có một trạng thái tổng hợp như `merge-ready` hoặc `release-ready`, nhưng trạng thái này phải được tính từ các check độc lập và vẫn giữ chi tiết từng check.

Ví dụ, một policy merge có thể yêu cầu:

- Build đạt.
- Unit test và integration test bắt buộc đạt.
- Code Quality Gate đạt.
- Security/dependency policy đạt hoặc có exception hợp lệ.
- Các review bắt buộc đã được phê duyệt.

Release policy có thể yêu cầu thêm:

- Artifact digest/provenance hợp lệ.
- Release regression suite đạt.
- Migration và cấu hình được xác nhận.
- Operational readiness và approval hoàn tất.

Trạng thái tổng hợp không nên thay thế trạng thái gốc. Nếu `release-ready` thất bại, giao diện cần chỉ ra điều kiện nào thất bại, kết quả gần nhất, thời điểm chạy và owner.

### Trạng thái nên phân biệt

| Trạng thái | Ý nghĩa | Hành động thường dùng |
|---|---|---|
| Passed | Check đã chạy và mọi điều kiện bắt buộc đạt | Có thể xem xét các check khác |
| Failed | Check chạy xong nhưng có điều kiện không đạt | Xem finding, metric hoặc bằng chứng và sửa |
| Pending / Running | Check chưa hoàn tất | Chờ kết quả đúng commit/artifact |
| Not evaluated | Check không chạy hoặc thiếu dữ liệu cần thiết | Xác định vì sao bị bỏ qua; áp dụng policy cho check bắt buộc |
| Error | Công cụ/hạ tầng không thực hiện được kiểm tra | Điều tra job, kết nối, quyền hoặc parser |
| Waived / Exception approved | Điều kiện không đạt nhưng có ngoại lệ được phê duyệt | Giữ nguyên kết quả gốc và ghi quyết định ngoại lệ riêng |

Không coi `Not evaluated` hoặc `Error` là `Passed`. Nếu check là bắt buộc, tổ chức có thể áp dụng fail-closed. Nếu check chỉ mang tính thông tin, hiển thị trạng thái unknown và ghi rõ nó không tham gia quyết định chặn.

## 8. Tránh trùng lặp chính sách giữa các cổng

Một finding có thể xuất hiện ở nhiều công cụ hoặc chính sách. Ví dụ, dependency vulnerability có thể được báo bởi SCA scanner, container scanner và release policy. Nếu mỗi nơi tạo một điều kiện riêng mà không liên kết identity, dashboard có thể đếm ba lần hoặc đưa ra quyết định mâu thuẫn.

Để giảm trùng lặp:

- Xác định nguồn authoritative cho từng loại finding hoặc artifact.
- Lưu finding ID, package/version, CVE/advisory, image digest hoặc asset identity để đối chiếu.
- Phân biệt việc phát hiện với quyết định chấp nhận rủi ro.
- Code Quality Gate có thể kiểm tra finding static analysis; dependency/release policy kiểm tra thành phần triển khai và khả năng khai thác trong môi trường.
- Nếu cùng một vấn đề được tiêu thụ ở nhiều gate, chia sẻ một kết quả có provenance thay vì tạo bản ghi độc lập không liên kết.
- Tránh đặt cùng một điều kiện ở cả merge gate và release gate nếu không có lý do; nếu kiểm tra lại ở release, giải thích khác biệt về artifact hoặc thời điểm.

Một số vấn đề bảo mật cần được chặn ở nhiều giai đoạn vì rủi ro thay đổi theo artifact và môi trường. Điều này có thể hợp lý nếu mỗi lần kiểm tra xác minh một khía cạnh khác nhau. Ví dụ, static analysis kiểm tra luồng dữ liệu trong source; container scan kiểm tra image đã đóng gói; release assessment xem xét reachability và exposure trong môi trường đích.

## 9. Ownership: ai chịu trách nhiệm cho từng điều kiện?

Mỗi check cần có owner có thể giải thích kết quả và hướng dẫn khắc phục. Không nên tạo một gate chung mà không ai chịu trách nhiệm cho một phần của nó.

| Nhóm điều kiện | Owner thường gặp | Bằng chứng cần cung cấp |
|---|---|---|
| Code Quality Gate | Code owner / quality maintainer | Finding, rule, metric, baseline và hướng dẫn sửa |
| Build và test | Nhóm phát triển / test owner | Build log, test report, coverage artifact |
| Dependency và security | Security/platform owner | Advisory, package/image, reachability, exception và mitigation |
| Artifact provenance | Build/release engineering | Commit, digest, signature, provenance và SBOM nếu có |
| Migration và cấu hình | Service owner / database owner | Kế hoạch migration, kết quả rehearsal, config validation |
| Operational readiness | SRE / operations / service owner | Dashboard, alert, runbook, SLO và rollback plan |
| Business/compliance approval | Người phê duyệt được chỉ định | Approval record và phạm vi chấp thuận |

Owner không nhất thiết là người trực tiếp sửa lỗi. Họ chịu trách nhiệm giải thích chính sách, xác minh bằng chứng và điều phối xử lý. Với nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò, nhưng trách nhiệm từng điều kiện vẫn cần rõ.

## 10. Ngoại lệ phải giới hạn đúng cổng và đúng rủi ro

Khi một check thất bại, có thể có lý do hợp lệ để chấp nhận rủi ro trong một trường hợp cụ thể. Ngoại lệ cần được ghi riêng với:

- Check ID và điều kiện đang thất bại.
- Commit, artifact, release hoặc môi trường được áp dụng.
- Lý do, bằng chứng và rủi ro còn lại.
- Biện pháp giảm thiểu.
- Người phê duyệt và owner.
- Thời hạn hoặc điều kiện hết hiệu lực.
- Kế hoạch khắc phục nếu ngoại lệ chỉ là tạm thời.

Không dùng một ngoại lệ release để thay đổi Code Quality Gate chung. Không hạ ngưỡng coverage toàn dự án để giải quyết một PR cụ thể. Nếu vấn đề là false positive, xác minh và xử lý finding theo quy trình phù hợp. Nếu vấn đề là thiếu dữ liệu, sửa pipeline hoặc ghi nhận check chưa đánh giá.

Một trạng thái `Waived` không nên bị hiển thị như `Passed` mà không có dấu vết. Người xem cần biết điều kiện gốc không đạt và ngoại lệ đã được chấp thuận bởi ai.

## 11. Ví dụ: Quality Gate đạt nhưng release chưa sẵn sàng

Một phiên bản dịch vụ thanh toán có kết quả như sau:

| Check | Kết quả | Diễn giải |
|---|---|---|
| Code Quality Gate | Passed | Không có issue mới thuộc mức bị chặn; coverage mã mới đạt ngưỡng |
| Unit tests | Passed | Các test đơn vị bắt buộc đạt |
| Integration tests | Passed | Tương tác với database và provider sandbox đạt |
| Dependency policy | Passed | Không có dependency finding vi phạm policy hiện hành |
| Artifact provenance | Passed | Artifact được tạo từ commit dự kiến và digest được ghi nhận |
| Database migration rehearsal | Failed | Migration có thể khóa bảng lâu hơn cửa sổ cho phép |
| Operational readiness | Pending | Dashboard và alert cho metric giao dịch mới chưa được xác minh |
| Release approval | Pending | Service owner chưa phê duyệt kế hoạch rollout |

Trong trường hợp này, Code Quality Gate đã đạt nhưng release gate chưa đạt. Nhóm cần tối ưu migration, xác minh monitoring và hoàn tất approval trước khi phát hành. Không cần sửa lại code chỉ vì release gate đang chặn; cần xử lý đúng điều kiện thất bại.

Ngược lại, nếu Code Quality Gate thất bại vì một issue nghiêm trọng mới, việc có approval phát hành không tự động biến mã thành đạt. Chính sách cần quy định rõ liệu có ngoại lệ được phép hay không, ai có quyền phê duyệt và rủi ro nào được chấp nhận.

## 12. Ví dụ: pipeline PR và release tách biệt

Một cấu hình khái niệm có thể biểu diễn các check riêng như sau:

```yaml
merge_policy:
  required_checks:
    - build
    - unit_tests
    - integration_tests
    - code_quality_gate
    - dependency_policy

release_policy:
  required_checks:
    - release_regression_suite
    - artifact_provenance
    - migration_rehearsal
    - configuration_validation
    - operational_readiness
    - release_approval
```

Đây là ví dụ tổ chức policy, không phải schema chuẩn của một CI provider. Tên check và cách liên kết required status tùy nền tảng. Cấu hình thực tế cần bảo đảm trạng thái được gắn đúng commit hoặc artifact, không dùng kết quả cũ cho một phiên bản mới.

## 13. Những lỗi thường gặp khi gộp cổng

1. **Một boolean cho mọi thứ:** không biết lỗi đến từ chất lượng mã, test, security hay release approval.
2. **Quality Gate đạt được xem là sẵn sàng phát hành:** bỏ qua migration, artifact, cấu hình và operational readiness.
3. **Release approval che Quality Gate fail:** biến quyết định nghiệp vụ thành cách bỏ qua chính sách chất lượng.
4. **Đếm một finding nhiều lần:** cùng dependency issue xuất hiện ở nhiều scanner mà không có identity chung.
5. **Không có owner:** check thất bại nhưng không ai biết cách giải quyết.
6. **Dùng trạng thái cũ:** kết quả gate của commit trước hoặc artifact khác được dùng cho release hiện tại.
7. **Coi Error/Unknown là Passed:** thiếu bằng chứng nhưng pipeline vẫn cho qua.
8. **Ngoại lệ không có thời hạn:** rủi ro tạm thời trở thành chính sách ngầm lâu dài.
9. **Chạy mọi check ở mọi giai đoạn:** pipeline chậm mà không tăng đáng kể khả năng phát hiện ở thời điểm phù hợp.
10. **Không lưu provenance:** không biết quyết định release dựa trên commit, scanner, profile và artifact nào.

## 14. Checklist thiết kế pipeline

- [ ] Code Quality Gate có phạm vi và điều kiện riêng, rõ ràng.
- [ ] Release conditions được liệt kê theo loại rủi ro và hành động phát hành.
- [ ] Mỗi check có owner, nguồn dữ liệu và tiêu chí Passed/Failed/Unknown.
- [ ] Kết quả gắn đúng commit, baseline, artifact digest và môi trường.
- [ ] Required checks cho merge khác với điều kiện phê duyệt release khi mục tiêu khác nhau.
- [ ] Test, security, dependency, artifact, migration, configuration và operational readiness được phân công rõ.
- [ ] Các finding trùng giữa scanner được liên kết và tránh đếm lặp.
- [ ] Ngoại lệ có phạm vi, lý do, người phê duyệt, mitigation và thời hạn.
- [ ] Error/Not evaluated không tự chuyển thành Passed.
- [ ] Dashboard giữ trạng thái từng check cùng trạng thái tổng hợp.
- [ ] Pipeline chạy lại các check cần thiết khi commit hoặc artifact thay đổi.
- [ ] Lịch sử quyết định có thể truy nguyên theo phiên bản cấu hình và bằng chứng.

## 15. Nguyên tắc thực hành

- Dùng Code Quality Gate để kiểm soát finding và metric chất lượng mã trong phạm vi phân tích.
- Dùng release conditions để xác nhận build, test, bảo mật, artifact, migration, cấu hình, vận hành và approval.
- Có thể tổng hợp các check thành merge-ready hoặc release-ready, nhưng vẫn giữ kết quả gốc của từng check.
- Không suy ra release readiness từ một Quality Gate đạt.
- Không dùng approval hoặc ngoại lệ release để âm thầm thay đổi chính sách chất lượng mã.
- Gắn mỗi kết quả với đúng commit, baseline, artifact và môi trường.
- Phân biệt Failed, Pending, Not evaluated, Error và Waived.
- Gán owner cho từng nhóm điều kiện và cung cấp hướng xử lý cụ thể.
- Tránh đếm trùng finding giữa các scanner; chia sẻ identity và provenance.
- Thiết kế thời điểm chạy theo quyết định cần đưa ra để giữ phản hồi nhanh và bằng chứng đầy đủ.

Quality Gate và release gate phối hợp để bảo vệ các quyết định khác nhau trong vòng đời phần mềm. Khi tách rõ phạm vi, bằng chứng, owner và trạng thái, nhóm biết chính xác mã có đáp ứng tiêu chuẩn chất lượng hay không, phiên bản có đủ điều kiện phát hành hay chưa và cần xử lý vấn đề ở đâu. Cách thiết kế này giúp CI/CD minh bạch, dễ điều tra và tránh việc một kết quả đạt ở một lĩnh vực che khuất rủi ro ở lĩnh vực khác.
