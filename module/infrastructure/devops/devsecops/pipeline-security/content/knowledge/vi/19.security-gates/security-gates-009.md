# Bảo vệ nguồn cấu hình chính sách và quyền sửa ngưỡng

Cổng bảo mật chỉ đáng tin khi chính sách mà nó thực thi được bảo vệ. Một pipeline có thể chạy scanner chính xác, xác minh chữ ký và tạo report đầy đủ, nhưng vẫn cho artifact đi qua nếu người sửa workflow có thể hạ ngưỡng severity, thêm đường dẫn vào danh sách bỏ qua, tắt một rule hoặc thay policy bundle trước khi gate chạy. Vì vậy, nguồn cấu hình policy và quyền thay đổi ngưỡng là một phần của ranh giới tin cậy CI/CD.

Trong `DEVSECOPS_PIPELINE_SECURITY`, policy phải có nguồn gốc, phiên bản, người chịu trách nhiệm và quy trình phê duyệt rõ ràng. Job xử lý mã nguồn có thể cung cấp dữ liệu để đánh giá, nhưng không được tự thay đổi quy tắc đang dùng để đánh giá chính job đó. Thay đổi ngưỡng, suppression, allowlist, ngoại lệ hoặc điều kiện bỏ qua cần được review theo mức rủi ro, kiểm thử trước khi áp dụng và lưu dấu vết kiểm toán.

Một policy gate vững chắc bảo vệ cả ba phần: **nội dung policy**, **đường phân phối policy** và **quyền quyết định policy**. Nội dung đúng nhưng được tải từ một tag mutable vẫn có thể bị thay; bundle đã ký nhưng do identity không được phép phát hành vẫn không đáng tin; quy trình review đầy đủ nhưng người có quyền admin có thể bypass mọi kiểm tra vẫn để lại lỗ hổng quản trị.

## 1. Những gì được xem là nguồn cấu hình policy

Policy không chỉ là một file `policy.yaml`. Quyết định cuối cùng có thể bị ảnh hưởng bởi nhiều nguồn cấu hình khác nhau:

| Nguồn | Ví dụ | Rủi ro nếu không được bảo vệ |
|---|---|---|
| Rule set | Rego, OPA bundle, Checkov rules, scanner rules | Xóa hoặc làm yếu quy tắc chặn |
| Threshold | Severity tối thiểu, CVSS cutoff, số finding cho phép | Hạ ngưỡng để finding nguy hiểm không còn blocking |
| Suppression/ignore | `.trivyignore`, baseline, exception file | Che finding bằng phạm vi quá rộng hoặc thời hạn vô hạn |
| Workflow definition | CI YAML, reusable workflow, job conditions | Bỏ qua scanner, đổi target hoặc dùng config khác |
| Scanner configuration | Config file, flags, plugin, profile | Tắt loại scan hoặc giảm coverage |
| Policy engine settings | Fail-open, timeout, cache, bundle source | Cho pipeline tiếp tục khi policy không tải được |
| Remote policy bundle | Registry, object store, policy service | Thay bundle từ xa hoặc trỏ sang version khác |
| Environment variables | `POLICY_REF`, `SEVERITY`, `IGNORE_FILE` | Override policy qua biến job hoặc environment |
| Admin console/API | Project setting, organization ruleset, exception UI | Thay policy ngoài luồng Git và không được review |
| Trust store | Public key, issuer, signer allowlist | Cho phép identity không được phê duyệt phát hành policy |

Hãy lập inventory tất cả nguồn có thể thay đổi quyết định gate. Nếu một giá trị được truyền qua biến môi trường, command-line flag, template hoặc giao diện quản trị, nó vẫn là cấu hình bảo mật và cần được quản lý. Không chỉ bảo vệ repository policy rồi bỏ qua quyền sửa project setting hoặc workflow variable.

## 2. Mô hình đe dọa khi policy có thể bị sửa

Người tấn công thường không cần vô hiệu hóa scanner. Họ có thể làm cho scanner chạy bình thường nhưng đánh giá theo quy tắc yếu hơn. Một số đường tấn công điển hình:

- Pull request thay `CRITICAL` thành `HIGH` hoặc chuyển ngưỡng chặn từ `8.0` lên `9.8`.
- Pull request thêm toàn bộ thư mục `src/` hoặc `**/*` vào ignore list.
- Workflow thay file policy được bảo vệ bằng file policy nằm trong nhánh chưa review.
- Job build ghi đè policy bundle trong workspace dùng chung trước khi release gate đọc.
- Variable cấp project hoặc organization override scanner arguments nhưng không xuất hiện trong diff Git.
- Remote policy được tham chiếu bằng tag `latest`, cho phép nội dung thay đổi mà không đổi workflow revision.
- Một administrator bypass required check hoặc sửa branch protection trong lúc release.
- Exception không có expiry tiếp tục che finding sau khi điều kiện rủi ro thay đổi.
- Runner có quyền ghi vào policy repository hoặc trust store, từ đó thay đổi các lần chạy sau.

Mục tiêu bảo vệ là ngăn một thay đổi mã không tin cậy tự hạ chuẩn đánh giá, đồng thời vẫn cho phép nhóm bảo mật cập nhật policy qua quy trình có kiểm soát.

## 3. Tách policy khỏi mã đang được đánh giá

Một pull request không nên có quyền sửa policy hiệu lực để tự đánh giá chính nó. Có thể lưu policy trong cùng repository để thuận tiện phát triển, nhưng release gate phải lấy policy đã được bảo vệ từ revision tin cậy, hoặc dùng policy repository/service riêng.

Các mô hình thường dùng:

| Mô hình | Cách hoạt động | Điều kiện bảo vệ |
|---|---|---|
| Policy repository riêng | Nhóm security quản lý rules và phát hành version độc lập | Repo riêng có review, branch protection, release identity và audit |
| Policy directory được bảo vệ | Policy nằm trong repo ứng dụng nhưng có CODEOWNERS/ruleset riêng | Workflow phải dùng revision đã được phê duyệt; PR không tự chạy policy sửa đổi để quyết định release |
| Central policy service | Gate truy vấn policy từ service được quản trị | Authentication, authorization, version pinning, audit và availability policy |
| Signed policy bundle | Policy được build thành bundle, ký và phân phối bất biến | Consumer xác minh chữ ký, digest và signer identity trước khi load |

Với repository ứng dụng, scan pull request có thể chạy policy candidate để phản hồi sớm cho tác giả. Tuy nhiên, kết quả đó chỉ là kiểm tra thử. Quyết định merge, publication hoặc deployment phải được thực hiện lại bằng policy revision tin cậy. Không cho candidate policy ghi đè policy đang áp dụng cho protected branch.

## 4. Xác định một nguồn sự thật cho policy hiệu lực

Nhiều hệ thống dễ phát sinh cấu hình chồng lấn: rule trong repository, biến môi trường trong CI, setting trên giao diện scanner, policy bundle từ registry và override trong deployment environment. Nếu không có thứ tự ưu tiên rõ, người review khó biết ngưỡng nào thực sự được dùng.

Mỗi gate nên có một policy identity xác định, gồm:

- Policy name và policy ID.
- Repository hoặc service nguồn.
- Revision, release version hoặc bundle digest.
- Engine/version thực thi.
- Environment/scope áp dụng.
- Threshold và suppression profile hiệu lực.
- Thứ tự ưu tiên giữa default, organization policy, project policy và exception.
- Người/team sở hữu và người được phép phê duyệt thay đổi.

Ưu tiên cấu hình bất biến được version hóa. Nếu cần override theo môi trường, hãy biểu diễn override thành một file hoặc policy object có version và review, không để giá trị bí mật trong một biến console không thể truy nguyên. Khi có nhiều lớp policy, ghi lại giá trị cuối cùng sau khi resolve và nguồn đã cung cấp từng giá trị.

## 5. Quyền sửa policy phải theo least privilege

Không phải ai có quyền sửa source code cũng cần quyền sửa security threshold. Phân quyền theo nhiệm vụ giúp giảm khả năng một contributor tự nới lỏng gate để merge thay đổi của mình.

Vai trò tham khảo:

| Vai trò | Quyền phù hợp | Quyền không nên mặc định có |
|---|---|---|
| Developer | Đề xuất thay đổi source và policy candidate, xem finding | Phê duyệt policy production hoặc bypass gate |
| Code owner của policy | Review nội dung rule thuộc phạm vi sở hữu | Tự phát hành mọi policy mà không có kiểm soát release |
| Security policy maintainer | Sửa rule, threshold, suppression schema và test | Sửa artifact ứng dụng hoặc tự deploy production |
| Policy approver | Phê duyệt thay đổi rủi ro cao hoặc exception | Thay đổi không cần audit |
| Policy release service | Ký/phát hành bundle đã qua kiểm tra | Tự quyết định nội dung policy không qua review |
| CI runner/job identity | Đọc policy và gửi kết quả scan | Ghi policy repository hoặc trust store |
| Deployment controller | Đọc policy và thực thi quyết định | Sửa policy hoặc tự cấp exception |
| Platform administrator | Quản trị hạ tầng và quyền vận hành theo quy trình | Bypass không ghi nhận hoặc dùng chung identity với policy author |

Quyền `write` vào repository policy, quyền merge protected branch, quyền tạo release bundle, quyền ký bundle và quyền sửa organization ruleset nên được xem xét riêng. Một tài khoản không cần nắm tất cả các quyền này để thực hiện công việc thường ngày.

## 6. Bảo vệ repository policy bằng review và branch rules

Nếu policy được quản lý trong Git, áp dụng bảo vệ tương đương hoặc nghiêm ngặt hơn code quan trọng:

- Bật protected branch/ruleset cho nhánh phát hành policy.
- Bắt buộc pull request; chặn direct push và force push.
- Yêu cầu review từ code owner của policy.
- Yêu cầu ít nhất một reviewer độc lập; với thay đổi threshold lớn có thể cần hai approver thuộc hai vai trò khác nhau.
- Dismiss approval cũ khi commit mới thay đổi nội dung đã review.
- Yêu cầu status check từ workflow tin cậy và ràng buộc đúng workflow/source.
- Chặn merge nếu policy unit test, fixture test hoặc schema validation thất bại.
- Hạn chế bypass cho administrator; mọi ngoại lệ phải được ghi audit.
- Bảo vệ file workflow dùng để publish policy và file định nghĩa reviewer.

Ví dụ `CODEOWNERS` minh họa:

```text
# Policy và threshold cần nhóm security review.
/policy/                 @org/security-policy-owners
/policy-tests/           @org/security-policy-owners
/.github/workflows/publish-policy.yml @org/platform-security
/scanner-config/         @org/security-policy-owners
```

Tên nhóm ở ví dụ cần thay bằng team thực tế. CODEOWNERS chỉ xác định reviewer cần thiết; repository ruleset/branch protection phải thực thi yêu cầu review. Nếu administrator có quyền bypass ruleset, cần giới hạn quyền đó và theo dõi việc sử dụng.

## 7. Bảo vệ workflow thực thi policy

Một policy repository có thể được bảo vệ tốt nhưng workflow gọi policy vẫn có thể bị sửa để tải bundle khác, thêm flag bỏ qua hoặc bỏ bước gate. Workflow và reusable workflow có quyền phát hành hoặc deploy cần được quản lý như code nhạy cảm.

Các điểm cần kiểm soát:

- Review file workflow, composite action, reusable workflow và script gọi scanner.
- Ghim action/plugin bên thứ ba theo commit SHA hoặc artifact digest được xác minh.
- Không lấy script gate từ branch/tag mutable.
- Tách job scan không tin cậy khỏi job release/sign/deploy.
- Hạn chế `permissions`/token scope cho từng job.
- Không cấp write permission cho pull request từ fork hoặc workflow untrusted.
- Không để input từ pull request điều khiển shell command hoặc policy path mà không validate.
- Đảm bảo required status check được phát hành bởi đúng workflow identity.
- Bảo vệ workflow dispatch input và environment variable có thể override threshold.

Không nên dùng một workflow candidate trong pull request để làm required check cho protected branch nếu contributor có thể sửa chính logic check. Có thể chạy feedback workflow trên candidate, nhưng required gate cần chạy bằng workflow revision đã được bảo vệ hoặc một service bên ngoài repository.

## 8. Ghim policy bundle theo version và digest

Nếu policy được tải từ registry, object storage hoặc policy service, không tham chiếu bằng tag có thể thay đổi như `latest`, `stable` hoặc `production`. Consumer cần biết chính xác bundle nào đã được load.

Ví dụ tham chiếu:

```text
registry.example.internal/security/policies/pipeline@sha256:<full-bundle-digest>
```

Quy trình an toàn:

1. Build bundle từ revision policy đã được merge và kiểm thử.
2. Tính digest của bundle.
3. Ký bundle bằng policy release identity được bảo vệ.
4. Publish vào registry/repository chỉ release service được ghi.
5. Cập nhật consumer reference bằng digest đã phê duyệt.
6. Consumer xác minh chữ ký, signer identity và digest trước khi load.
7. Ghi policy digest vào từng decision record.

Nếu cần alias version như `v3.4`, lưu alias để thuận tiện tìm kiếm nhưng release gate vẫn phải resolve và ghi digest cụ thể. Nếu bundle thay đổi, digest thay đổi và cần một release/version mới. Không ghi đè bundle đã phát hành.

## 9. Xác minh nguồn gốc policy bundle

Policy bundle cũng là artifact trong chuỗi cung ứng. Chữ ký hợp lệ không đủ nếu signer không được phép phát hành policy production hoặc provenance trỏ đến source không được bảo vệ.

Verifier nên kiểm tra:

- Digest của bundle tải về.
- Chữ ký và signer identity được phép phát hành policy.
- Issuer/key và trạng thái trust hiện tại.
- Provenance của bundle: policy repository, commit, workflow và builder.
- Policy test result và schema version.
- Release channel/environment được phép sử dụng bundle.
- Thời điểm phát hành và trạng thái revoke/rollback nếu có.

Không cho policy author tự tạo bundle rồi tự đánh dấu `trusted=true`. Release service nên lấy source revision đã được bảo vệ, chạy test và ký bằng identity riêng. Consumer phải xác minh bằng trust root được phân phối độc lập với bundle.

## 10. Quy trình thay đổi threshold

Threshold quyết định khi nào finding trở thành blocking. Thay đổi threshold cần được mô tả như thay đổi policy có tác động, không phải chỉnh một con số để làm pipeline xanh.

Một quy trình thay đổi nên có:

1. **Lý do:** finding thực tế, thay đổi threat model, yêu cầu pháp lý hoặc điều chỉnh baseline.
2. **Phạm vi:** scanner, rule category, repository, artifact type và environment bị ảnh hưởng.
3. **Trước/sau:** giá trị hiện tại, giá trị đề xuất và các finding sẽ đổi trạng thái.
4. **Đánh giá rủi ro:** finding nào có thể không còn blocking; có biện pháp bù nào không.
5. **Test:** fixture, lịch sử report hoặc canary run chứng minh kết quả mong muốn.
6. **Review độc lập:** security owner và approver theo mức rủi ro.
7. **Phát hành:** policy version mới, digest, signer và effective time.
8. **Theo dõi:** so sánh decision/finding sau rollout, có phương án rollback.

Không chấp nhận mô tả chung như “giảm false positive” nếu không có finding ID, dữ liệu và kết quả kiểm chứng. Nếu finding là false positive, ưu tiên suppression chính xác cho finding đó thay vì hạ threshold cho toàn bộ scanner.

## 11. Không chỉ dựa vào severity số học

CVSS hoặc severity do scanner gán là đầu vào hữu ích, nhưng không thể đại diện toàn bộ rủi ro. Một finding mức High trong thư viện không được sử dụng ở runtime có thể khác với một finding Medium trên endpoint public có đường khai thác thực tế. Ngược lại, một lỗi chưa có CVE có thể nghiêm trọng do cấu hình, dữ liệu hoặc quyền bị phơi lộ.

Policy có thể kết hợp:

- Severity/CVSS và loại finding.
- Exploitability, known exploited status hoặc threat intelligence được tổ chức chấp nhận.
- Reachability và việc thành phần có nằm trong runtime path không.
- Public exposure, dữ liệu nhạy cảm và quyền của workload.
- Environment: development, staging, production.
- Asset criticality và owner.
- Mitigation đã được xác minh.
- Thời gian tồn tại của finding và SLA khắc phục.

Nếu thay đổi threshold theo môi trường, hãy lưu các profile riêng và nêu lý do. Không dùng một profile permissive cho production chỉ vì nó được dùng trong pull request. Một profile có thể cho phép cảnh báo để developer sửa sớm, trong khi publication/deployment gate áp dụng mức chặn chặt hơn.

## 12. Bảo vệ suppression, ignore và baseline

Suppression có thể cần thiết để xử lý false positive, finding đã chấp nhận hoặc rule không phù hợp với một resource cụ thể. Tuy nhiên, suppression có tác động gần giống việc thay policy: nó làm một finding không còn ảnh hưởng đến quyết định.

Mỗi suppression nên có:

- Rule ID/finding ID và target cụ thể.
- Repository, file, resource ID hoặc artifact digest trong phạm vi.
- Lý do kỹ thuật và bằng chứng.
- Owner chịu trách nhiệm.
- Approver có thẩm quyền.
- Ngày tạo, ngày hết hạn và điều kiện review lại.
- Biện pháp bù hoặc ticket khắc phục nếu rủi ro được chấp nhận.

Không dùng wildcard rộng như `**/*`, toàn bộ namespace hoặc toàn repository nếu finding chỉ liên quan một file/resource. Không xóa raw finding khỏi report; giữ cả finding trước suppression và trạng thái sau suppression. Khi digest hoặc resource thay đổi, cần đánh giá lại suppression thay vì tự áp dụng vô hạn.

## 13. Threshold, suppression và exception là ba cơ chế khác nhau

Ba cơ chế này thường bị gộp nhưng có tác động khác nhau:

| Cơ chế | Tác động | Phạm vi nên dùng |
|---|---|---|
| Threshold | Xác định mức/rule nào làm gate chặn | Profile chung cho scanner, loại artifact hoặc environment |
| Suppression | Loại một finding/rule cụ thể khỏi kết quả hiệu lực | Finding/resource/path đã xác minh |
| Exception | Cho phép một release hoặc resource tiếp tục dù policy có finding | Một digest/resource, environment và thời hạn cụ thể |

Hạ threshold để giải quyết một false positive sẽ ảnh hưởng mọi finding tương tự. Suppress một rule quá rộng có thể che cả những trường hợp thật. Exception không làm finding biến mất; nó ghi nhận quyết định chấp nhận rủi ro có kiểm soát. Báo cáo cần giữ rõ cơ chế nào đã tác động đến decision.

## 14. Quản lý exception có thời hạn

Exception không phải cách sửa policy lâu dài. Nó là quyết định tạm thời khi tổ chức hiểu rủi ro nhưng cần tiếp tục vì lý do vận hành hoặc chưa có bản sửa.

Một exception record nên có:

- Finding ID/rule ID và artifact digest hoặc resource ID.
- Environment được phép.
- Lý do và đánh giá rủi ro.
- Biện pháp giảm thiểu và kế hoạch khắc phục.
- Người yêu cầu, owner và approver.
- Thời điểm bắt đầu và expiry.
- Ticket/change reference.
- Điều kiện thu hồi sớm nếu rủi ro thay đổi.

Gate phải tự kiểm tra expiry và scope mỗi lần đánh giá. Exception cho staging không tự động cho phép production; exception cho digest cũ không tự động áp dụng cho digest mới. Khi exception hết hạn, trạng thái quay về policy mặc định và cần quyết định mới nếu chưa khắc phục.

## 15. Bảo vệ biến môi trường và override trong CI

Một workflow có thể đọc threshold từ environment variable hoặc input. Nếu người mở pull request có thể đặt biến này, họ có thể làm thay đổi policy mà không sửa file policy.

Biện pháp:

- Không lấy threshold production từ input tự do của pull request.
- Dùng protected variables/environment và giới hạn ai được sửa.
- Không cho fork workflow đọc secret hoặc variable có quyền publish/deploy.
- Validate enum/range của input và từ chối giá trị ngoài allowlist.
- Ghi giá trị hiệu lực sau khi resolve, nguồn cung cấp và policy version.
- Không cho script từ repository ghi đè biến của policy engine qua file dotenv hoặc output channel không tin cậy.
- Tách biến hiển thị/logging khỏi giá trị thực thi.

Nếu cần tham số hóa threshold, giá trị được phép phải đến từ profile đã review. Input của job chỉ được chọn profile trong danh sách, không được tự cung cấp con số tùy ý cho gate production.

## 16. Không để job không tin cậy ghi đè policy workspace

Một lỗi phổ biến là checkout policy vào cùng workspace mà build/test script có thể ghi. Sau khi scanner hoặc release job tải policy, một process khác có thể thay file trước khi policy engine đọc hoặc trước khi report được tạo.

Các biện pháp:

- Dùng policy bundle bất biến theo digest.
- Lưu policy trong workspace riêng hoặc mount read-only cho process cần đọc.
- Không chia sẻ workspace writable giữa job untrusted và job policy/release đặc quyền.
- Xác minh digest/signature ngay trước khi load.
- Chạy policy engine với input được serialize từ nguồn tin cậy, không đọc lại file có thể bị sửa.
- Tách runner/job identity và cache theo trust domain.
- Nếu dùng remote policy service, xác thực endpoint và response, ghi policy revision.

Read-only mount chỉ là một lớp bảo vệ filesystem. Cần kiểm tra cả process có quyền thay đường dẫn, symlink, environment variable hoặc policy reference trước khi engine sử dụng hay không.

## 17. Bảo vệ remote policy service và bundle distribution

Policy service có thể trả policy theo organization, project, environment hoặc artifact type. Nếu service bị chiếm, policy yếu có thể được áp dụng đồng loạt. Nếu client dùng cache, cần biết cache nào được tin và có thể bị thay hay không.

Yêu cầu:

- Xác thực client theo workload identity và giới hạn project/environment scope.
- TLS và endpoint allowlist; không chấp nhận redirect sang nguồn không được phép.
- Policy response có version/digest và chữ ký hoặc kênh xác thực phù hợp.
- Phân quyền riêng cho read, publish, approve và administer.
- Audit request, policy version được trả và thay đổi cấu hình.
- Bundle immutable; không overwrite nội dung đã phát hành.
- Cache có digest, expiry và quy tắc stale/offline rõ.
- Có quy trình thu hồi version bị lỗi và phát hành version thay thế.

Nếu policy service không khả dụng, quyết định phải theo mode đã định. Với production gate bắt buộc, không tự động chuyển sang policy rỗng hoặc profile permissive. Nếu dùng last-known-good cache, xác minh chữ ký/digest và giới hạn thời gian sử dụng.

## 18. Fail-open, fail-closed và trạng thái policy không khả dụng

Policy engine có thể lỗi vì timeout, network, schema mismatch, chữ ký không hợp lệ hoặc bundle không tải được. Cần phân biệt lỗi thực thi policy với policy decision `allow`.

| Tình huống | Trạng thái | Hướng xử lý gợi ý |
|---|---|---|
| Policy tải và xác minh thành công, không có vi phạm | `ALLOW` | Tiếp tục nếu các gate khác đạt |
| Policy phát hiện vi phạm | `DENY` | Chặn và lưu finding |
| Policy bundle thiếu hoặc digest sai | `INVALID_POLICY` | Không dùng bundle; giữ gate |
| Policy service timeout | `UNAVAILABLE` | Retry giới hạn hoặc dùng cache đã xác minh theo policy |
| Schema không tương thích | `INCOMPATIBLE` | Không đoán semantics; giữ gate và cập nhật consumer |
| Cache quá hạn | `STALE_POLICY` | Không pass production nếu vượt giới hạn |
| Không có policy được cấu hình | `NO_POLICY` | Không coi là allow; yêu cầu cấu hình/owner |

Fail-closed không nhất thiết có nghĩa dừng mọi hoạt động phát triển. Có thể cho phép build thử nghiệm trong môi trường cô lập với trạng thái degraded, nhưng không được quảng bá hoặc triển khai production khi gate bắt buộc không thể đưa ra quyết định đáng tin. Mọi ngoại lệ fail-open cần có phạm vi, thời hạn, approver và audit.

## 19. Kiểm thử policy trước khi phát hành

Policy thay đổi có thể làm hàng nghìn repository đổi trạng thái gate. Trước khi publish, cần kiểm thử nội dung và tác động.

Các loại test:

- **Schema validation:** policy đúng schema và engine version hỗ trợ.
- **Unit/fixture tests:** input vi phạm phải deny; input hợp lệ phải allow.
- **Negative tests:** policy không bị bypass bằng field thiếu, null, casing hoặc nested configuration.
- **Regression tests:** finding đã chặn trước đây không vô tình chuyển thành allow.
- **Mutation tests:** thử bỏ rule, đổi comparator, đảo điều kiện để kiểm tra test có bắt được không.
- **Historical replay:** chạy policy candidate trên report lịch sử đã loại dữ liệu nhạy cảm.
- **Canary:** áp dụng trước cho một nhóm repository/environment có owner.
- **Performance tests:** bảo đảm policy không timeout hoặc làm giảm coverage.

Ví dụ fixture test dạng bảng:

| Input fixture | Kỳ vọng |
|---|---|
| Critical finding trên production image | Deny |
| High finding có exception còn hạn, đúng digest và scope | Allow with exception |
| Exception hết hạn | Deny hoặc hold |
| Finding ở digest khác exception | Deny |
| Policy input thiếu severity | Unknown/deny theo schema |
| Scanner report không hợp lệ | Hold/deny; không chạy policy như không có finding |
| Không có policy bundle | Hold; không dùng empty policy |

Policy test phải chạy trong workflow được bảo vệ. Người thay policy không được tự bỏ test hoặc thay expected result mà không có review tương ứng.

## 20. Quy trình phát hành policy có kiểm soát

Một policy release có thể theo luồng:

```mermaid
flowchart TD
    A[Đề xuất thay đổi policy] --> B[Review owner và threat impact]
    B --> C[Schema, unit, negative và regression tests]
    C --> D[Replay report lịch sử và canary]
    D --> E{Approver chấp thuận?}
    E -- Không --> F[Chỉnh sửa hoặc từ chối]
    E -- Có --> G[Build policy bundle]
    G --> H[Tính digest và ký bằng release identity]
    H --> I[Publish immutable version]
    I --> J[Consumer verify signer và digest]
    J --> K[Rollout theo environment]
    K --> L[Theo dõi decision và rollback nếu cần]
```

Các bước phát hành cần lưu commit nguồn, reviewer, test report, bundle digest, signer, thời điểm và danh sách consumer được cập nhật. Không cập nhật trực tiếp bundle production bằng cách sửa object tại chỗ.

## 21. Phân tách người đề xuất, người duyệt và người phát hành

Với thay đổi có tác động rộng, nên áp dụng separation of duties. Người viết policy có thể không phải người duyệt cuối; release service ký bundle sau khi kiểm tra điều kiện chứ không cho author giữ private key.

Phân tách tham khảo:

- Policy author tạo pull request và giải thích thay đổi.
- Domain owner review tác động đến rule thuộc phạm vi.
- Security approver đánh giá thay đổi threshold, suppression hoặc exception lớn.
- CI policy-test identity chạy kiểm thử và phát hành kết quả.
- Release identity ký bundle đã qua review/test.
- Policy administrator quản lý quyền và trust store, có audit riêng.
- Consumer chỉ có quyền đọc bundle và xác minh.

Với nhóm nhỏ, một người có thể giữ nhiều vai trò nhưng không nên tự phê duyệt thay đổi nhạy cảm của chính mình. Cần có biện pháp thay thế như approver độc lập, dual control hoặc review từ nhóm quản trị khác.

## 22. Bảo vệ quyền bypass và break-glass

Administrator hoặc owner có thể có khả năng bypass required checks, force merge hoặc triển khai khẩn cấp. Không thể luôn loại bỏ quyền này, nhưng cần giảm phạm vi và kiểm toán.

Break-glass nên yêu cầu:

- Identity cá nhân/workload được xác thực mạnh; không dùng tài khoản chia sẻ.
- Lý do, ticket/incident và phạm vi resource/release cụ thể.
- Thời hạn ngắn và tự hết hiệu lực.
- Approver độc lập khi tình huống cho phép; nếu khẩn cấp không thể chờ, phải hậu kiểm bắt buộc.
- Audit event không thể bị người thực hiện xóa hoặc sửa.
- Thông báo cho owner security/platform.
- Rà soát sau sự kiện và thu hồi quyền tạm thời.

Không dùng break-glass để thay đổi policy vĩnh viễn. Nếu một ngưỡng liên tục gây cản trở, mở thay đổi policy bình thường với dữ liệu và test. Bypass phải giữ lại trạng thái `BYPASSED_WITH_APPROVAL`, không ghi như một lần pass bình thường.

## 23. Quản lý rollback policy

Policy mới có thể tạo false positive lớn, timeout hoặc chặn nhầm release. Cần có kế hoạch rollback nhưng không được quay về một policy yếu hoặc không rõ nguồn.

Rollback an toàn:

- Chỉ quay về bundle version trước đã được ký và lưu bất biến.
- Ghi lý do, người phê duyệt và phạm vi rollback.
- Xác minh digest/signer của version trước như một release mới.
- Xác định artifact/release đã được đánh giá bằng policy lỗi và có cần đánh giá lại không.
- Không xóa audit record của version bị rollback.
- Tạo bản sửa policy và test trước khi rollout lại.

Nếu rollback do policy quá permissive hoặc rule bị bỏ sót, cần đánh giá lại các artifact đã được allow trong khoảng thời gian đó. Không chỉ đổi pointer về version cũ rồi coi sự cố đã kết thúc.

## 24. Audit mọi thay đổi ảnh hưởng đến quyết định gate

Audit cần trả lời được: ai thay đổi gì, thay đổi ở đâu, được ai duyệt, policy version nào được sử dụng và decision nào bị ảnh hưởng.

Record nên có:

- Actor identity, role và authentication context.
- Policy ID, repository/path hoặc remote object.
- Revision/digest trước và sau.
- Field thay đổi: threshold, rule, suppression, exception, workflow hoặc trust setting.
- Pull request/change ticket và reviewers/approvers.
- Test run, test result và release ID.
- Thời điểm hiệu lực, rollout scope và consumer.
- Các decision bị ảnh hưởng hoặc số lượng artifact/resource được đánh giá lại.
- Bypass/break-glass, lý do và expiry.

Log cần được lưu ở nơi policy author hoặc runner không thể tùy ý sửa. Không ghi secret, private key hoặc token. Có thể lưu reference đến PR, bundle và test report nếu các reference đó có retention phù hợp.

## 25. Gắn policy revision vào từng quyết định security gate

Một kết quả `ALLOW` chỉ có thể được diễn giải khi biết policy nào đã tạo ra nó. Cùng một report có thể được allow theo threshold cũ và deny theo threshold mới. Vì vậy, decision record phải gắn với policy digest/revision và engine version.

Metadata quyết định nên gồm:

- Artifact digest hoặc resource snapshot ID.
- Source commit/workflow run.
- Policy ID, revision, bundle digest và signer.
- Engine/version, schema version và evaluation timestamp.
- Threshold profile, suppression/exception references.
- Scanner report references và trạng thái execution/coverage/freshness.
- Decision: allow, deny, hold, allow with exception hoặc bypassed.
- Rule IDs tạo ra decision và lý do.
- Environment và target deployment.

Không chỉ ghi `security_gate=passed`. Nếu policy được cập nhật sau khi artifact build, có thể cần re-evaluate report hoặc scan lại tùy thay đổi rule và freshness. Decision cũ vẫn phải giữ lịch sử, nhưng không nhất thiết đủ điều kiện cho lần deploy mới.

## 26. Ví dụ cấu hình threshold có kiểm soát

Ví dụ dưới đây minh họa profile policy có version và phạm vi rõ:

```yaml
apiVersion: security.example.internal/v1
kind: PipelinePolicy
metadata:
  name: production-release
  version: "4.2.0"
spec:
  scope:
    environments: ["production"]
    artifactTypes: ["container-image", "package"]
  vulnerability:
    blockSeverities: ["CRITICAL", "HIGH"]
    maxCvss: 8.9
    requireCurrentAdvisoryData: true
  evidence:
    requireSignature: true
    requireProvenance: true
    requireSbom: true
    requireScanCompletion: true
  exceptions:
    requireApprover: true
    maxDurationDays: 14
    bindToArtifactDigest: true
```

Đây là schema minh họa, không phải định dạng chuẩn của một scanner hoặc policy engine. Giá trị `maxCvss` không thay thế quy tắc severity; policy cần định nghĩa cách xử lý finding thiếu CVSS, known-exploited advisory và rule không có score. Profile production cần được review theo threat model thực tế, không sao chép nguyên các con số ví dụ.

## 27. Ngăn threshold bị override qua command line

Một file policy có thể quy định `CRITICAL`, nhưng workflow lại gọi scanner với `--severity HIGH` hoặc `--ignore-unfixed`, làm kết quả thay đổi. Cần xác định công cụ ưu tiên config file, environment variable hay command-line flag.

Biện pháp:

- Tập trung tạo command/config trong adapter được bảo vệ.
- Không cho job truyền option tùy ý vào scanner gate production.
- Allowlist các option không làm giảm policy; reject option unknown.
- Ghi effective command/config sau khi loại secret.
- Test xung đột giữa config file, environment variable và command-line.
- Kiểm tra wrapper không âm thầm bỏ option khi parse lỗi.
- Tách scan exploratory khỏi scan authoritative dùng để quyết định release.

Nếu scanner hỗ trợ profile/config riêng, policy service nên chọn profile theo environment và phát hành reference đã version hóa. Job chỉ được chọn target; không được tự giảm severity threshold hoặc thay suppression file.

## 28. Kiểm soát cache của policy và rule bundle

Cache giúp giảm thời gian tải policy nhưng có thể làm consumer dùng version cũ hoặc bị đầu độc. Cache policy cần được phân biệt với cache build/dependency.

Yêu cầu:

- Key cache bao gồm policy ID, version/digest và engine compatibility.
- Chỉ cache bundle đã xác minh chữ ký và digest.
- Không dùng chung cache writable giữa job untrusted và release job.
- Cache có expiry và maximum staleness theo môi trường.
- Khi policy bị revoke, có cơ chế invalidate hoặc denylist.
- Ghi digest thực tế được load, không chỉ cache key.
- Nếu cache miss và service unavailable, trả `UNAVAILABLE`, không dùng bundle rỗng.

Không dùng cache key chỉ theo tên `production-policy`; nội dung có thể thay đổi mà key không đổi. Nếu bundle digest khác expected digest, không load dù file tồn tại trong cache.

## 29. Thay đổi policy ảnh hưởng nhiều repository

Một rule dùng chung có thể tác động hàng trăm repository. Rollout cần có chiến lược để tránh vừa áp dụng đột ngột vừa tạo khoảng trống kiểm soát.

Quy trình rollout:

1. Chạy policy candidate ở chế độ report-only trên tập dữ liệu lịch sử.
2. Phân tích số finding mới, repository/resource bị ảnh hưởng và false positive.
3. Chọn nhóm canary có owner rõ và đại diện các loại workload.
4. Chạy song song policy cũ và mới, ghi khác biệt decision.
5. Review thay đổi allow/deny và điều chỉnh rule nếu có căn cứ.
6. Phê duyệt release, ký bundle và rollout theo environment.
7. Theo dõi tỷ lệ deny, unknown, exception và thời gian xử lý.
8. Dừng rollout hoặc rollback nếu policy có lỗi ngoài dự kiến.

Report-only không được dùng làm required release gate. Sau giai đoạn canary, chuyển sang enforcement theo lịch và thông báo rõ effective time. Nếu policy mới làm một artifact đã được allow chuyển thành deny, xác định quy tắc áp dụng cho artifact đang chờ deploy và artifact đang chạy.

## 30. Kiểm thử chống sửa policy trái phép

Ngoài test rule logic, cần kiểm thử chính quy trình quản trị:

- Pull request không thuộc code owner sửa threshold phải bị chặn review/merge.
- Pull request tự phê duyệt hoặc approval cũ sau commit mới không được tính.
- Workflow candidate không thể ghi policy bundle production.
- Job untrusted không thể sửa organization/project variable bảo vệ.
- Consumer từ chối bundle sai digest hoặc signer không được allowlist.
- Tag mutable bị thay không làm consumer load policy mới ngoài dự kiến.
- Policy service timeout không chuyển sang empty policy hoặc fail-open ngoài phạm vi.
- Exception hết hạn hoặc sai digest không còn tác dụng.
- Admin bypass tạo audit event và không được ghi thành pass thông thường.
- Rollback chỉ dùng bundle đã ký và lưu bất biến.

Thực hiện test bằng repository, identity và policy bundle canary. Không thử bypass trên production đang xử lý release thật. Lưu kết quả kiểm thử như bằng chứng cho control design.

## 31. Checklist review một thay đổi policy

Trước khi merge hoặc phát hành policy mới, reviewer nên xác nhận:

- [ ] Nguồn policy và owner được xác định; revision đích là protected.
- [ ] Lý do thay đổi và threat/risk context được ghi rõ.
- [ ] Threshold trước/sau và finding bị ảnh hưởng được liệt kê.
- [ ] Suppression/exception có scope, owner, approver và expiry.
- [ ] Thay đổi không làm mất coverage hoặc bỏ qua scanner bắt buộc.
- [ ] Workflow và adapter vẫn dùng đúng policy revision đã phê duyệt.
- [ ] Schema, unit, negative, regression và mutation tests đạt.
- [ ] Historical replay/canary cho thấy tác động có thể giải thích.
- [ ] Policy bundle được build từ commit đã review, ký và phát hành bất biến.
- [ ] Consumer xác minh signer, digest và policy version.
- [ ] Rollout/rollback plan và effective time được xác định.
- [ ] Audit record có actor, reviewers, approver, test result và release reference.

## 32. Checklist bảo vệ quyền sửa threshold và policy

Định kỳ rà soát:

- [ ] Danh sách người/team có write, merge, release, signing và admin permission.
- [ ] CODEOWNERS và branch rules thực thi required review cho policy/workflow.
- [ ] Direct push, force push và bypass được hạn chế.
- [ ] Organization/project variables có thể override threshold được bảo vệ.
- [ ] Workflow/reusable workflow và action/plugin được pin và review.
- [ ] Policy bundle được version hóa, ký, ghim digest và lưu immutable.
- [ ] Runner/job untrusted không có quyền ghi policy repository, bundle hoặc trust store.
- [ ] Remote policy service có authn/authz, audit và cache freshness.
- [ ] Threshold, suppression và exception được quản lý riêng.
- [ ] Exception tự hết hạn và gắn với digest/resource/environment cụ thể.
- [ ] Fail-open/break-glass có scope, expiry, approver và audit.
- [ ] Mỗi gate decision ghi policy digest, engine version và effective threshold.
- [ ] Có test định kỳ cho unauthorized change, stale bundle, bypass và rollback.

## 33. Nguyên tắc áp dụng

Bảo vệ policy như một artifact có đặc quyền. Xác định mọi nguồn cấu hình có thể làm thay đổi quyết định gate, chọn nguồn sự thật rõ ràng, tách policy khỏi mã không tin cậy và phân quyền riêng cho author, reviewer, approver, release signer, consumer và administrator. Bảo vệ repository/workflow bằng review và branch rules; phát hành bundle bất biến có chữ ký và digest; ghi policy revision cùng mỗi quyết định.

Thay đổi threshold cần có lý do, phân tích tác động, test và phê duyệt độc lập. Suppression và exception phải gắn đúng finding, artifact/resource, environment và expiry. Không cho job tự override bằng biến hoặc command-line flag; không dùng policy rỗng khi service lỗi; không biến bypass thành pass bình thường. Khi policy được cập nhật, rollout theo canary, theo dõi decision và giữ khả năng rollback về bundle đã xác minh. Những kiểm soát này bảo đảm security gate phản ánh chuẩn bảo mật mà tổ chức đã phê duyệt, thay vì chuẩn mà một job có thể tự hạ xuống.
