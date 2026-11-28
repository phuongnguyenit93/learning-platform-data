# Configuration review

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Validation và testing**. Bài học hướng dẫn cách rà soát cấu hình hệ thống để xác định thiết lập làm tăng bề mặt tấn công, tạo quyền vượt mức cần thiết hoặc làm suy yếu khả năng phát hiện và ứng phó. Configuration review cần kiểm tra cấu hình được khai báo, cấu hình thực tế có hiệu lực và mục đích nghiệp vụ của từng thiết lập trước khi chấp nhận thay đổi hoặc đưa hệ thống vào vận hành.

## 1. Configuration review là gì?

**Configuration review** là quá trình đánh giá có hệ thống các thiết lập của ứng dụng, hệ điều hành, cloud, mạng, danh tính, database, container, nền tảng triển khai và công cụ vận hành. Mục tiêu là xác định cấu hình có phù hợp với yêu cầu bảo mật, baseline, kiến trúc và rủi ro của tài sản hay không.

Một cấu hình có thể nằm trong file, biến môi trường, command-line argument, database setting, control plane, policy của cloud hoặc giao diện quản trị. Cấu hình cuối cùng mà hệ thống sử dụng có thể được tổng hợp từ nhiều lớp: giá trị mặc định, file cấu hình, environment variable, secret manager, tham số deploy, policy kế thừa và thay đổi runtime.

Vì vậy, việc đọc một file cấu hình duy nhất chưa đủ để kết luận hệ thống đang an toàn. Reviewer cần hiểu nguồn giá trị, thứ tự ưu tiên, phạm vi áp dụng và cách xác minh giá trị hiệu lực.

## 2. Vì sao cấu hình sai làm tăng bề mặt tấn công?

Một thiết lập sai có thể mở thêm điểm vào, làm lộ dữ liệu hoặc cho phép một danh tính thực hiện hành động ngoài phạm vi cần thiết.

| Nhóm cấu hình | Ví dụ sai lệch | Rủi ro |
|---|---|---|
| Network | Mở cổng quản trị cho toàn Internet | Dò quét, brute force hoặc khai thác dịch vụ quản trị |
| Identity and access | Role có quyền `*` trên mọi tài nguyên | Tăng phạm vi tác động khi credential bị chiếm |
| Storage | Bucket hoặc object cho phép public read/write | Lộ hoặc sửa dữ liệu |
| Application | Debug mode, stack trace hoặc admin endpoint bật trong production | Lộ thông tin và mở chức năng ngoài dự kiến |
| TLS and certificates | Tắt xác minh chứng thư hoặc dùng cấu hình yếu | Mất bảo vệ danh tính và tính toàn vẹn của kênh |
| Database | Tài khoản ứng dụng có quyền quản trị schema hoặc server | Mở rộng tác động khi ứng dụng bị khai thác |
| Container and orchestration | Container privileged, host network hoặc mount nhạy cảm | Thoát khỏi ranh giới container hoặc truy cập node |
| Logging and monitoring | Tắt audit hoặc log thiếu sự kiện quan trọng | Khó phát hiện và điều tra sự cố |
| Secrets | Secret nằm trong image, repository hoặc log | Credential có thể bị trích xuất và tái sử dụng |
| CORS and headers | Cho phép origin rộng hoặc thiếu header bảo vệ phù hợp | Mở rộng khả năng truy cập hoặc khai thác từ trình duyệt |

Không phải mọi cấu hình khác baseline đều là lỗ hổng. Một số khác biệt có thể cần thiết cho nghiệp vụ hoặc do đặc thù nền tảng. Điều quan trọng là phải có lý do, người phê duyệt, phạm vi và bằng chứng cho ngoại lệ.

## 3. Xác định phạm vi và nguồn cấu hình

Trước khi review, xác định tài sản, môi trường, phiên bản, owner và phạm vi kiểm tra. Tìm các nguồn có thể ảnh hưởng đến cấu hình hiệu lực:

- File cấu hình ứng dụng, manifest, lockfile và tham số khởi động.
- Biến môi trường, secret manager, configuration service và feature flag.
- Infrastructure as Code, module, template và tham số pipeline.
- Cloud policy, security group, IAM role, storage policy và control plane setting.
- OS baseline, package, service unit, host firewall và runtime parameter.
- Kubernetes manifest, Helm values, admission policy, namespace và service account.
- Database parameter, account, role, extension và network binding.
- Reverse proxy, load balancer, API gateway, WAF và TLS certificate configuration.
- Logging, alerting, backup, retention và disaster recovery setting.

Ghi nhận mối quan hệ giữa cấu hình nguồn và cấu hình đang chạy. Ví dụ, một biến môi trường có thể ghi đè giá trị trong file; một policy ở cấp organization có thể kế thừa xuống project; một tham số runtime có thể được thay đổi qua console mà không cập nhật IaC.

## 4. Xây dựng baseline bảo mật

Baseline là tập hợp cấu hình mong muốn cho một loại tài sản hoặc môi trường. Baseline nên dựa trên yêu cầu bảo mật, kiến trúc, hướng dẫn của nhà cung cấp, tiêu chuẩn nội bộ và mức độ rủi ro. Có thể tham khảo các benchmark như CIS khi phù hợp, nhưng cần xác nhận phiên bản, phạm vi và tính tương thích với workload.

Một baseline cần mô tả:

1. Thiết lập nào bắt buộc, khuyến nghị hoặc không áp dụng.
2. Giá trị mong muốn và phạm vi tài sản được áp dụng.
3. Lý do bảo mật và rủi ro mà thiết lập giảm thiểu.
4. Cách thu thập giá trị hiệu lực và cách kiểm thử.
5. Điều kiện ngoại lệ, người phê duyệt và thời hạn rà soát.
6. Chủ sở hữu baseline và lịch cập nhật khi nền tảng thay đổi.

Không nên sao chép một baseline chung cho mọi môi trường. Development, staging, production, hệ thống xử lý dữ liệu nhạy cảm và workload chuyên dụng có thể cần cấu hình khác nhau. Mỗi khác biệt phải được giải thích bằng yêu cầu rõ ràng.

## 5. Quy trình configuration review

Một quy trình review có thể triển khai theo các bước:

1. **Xác định mục tiêu:** tài sản, môi trường, thay đổi hoặc baseline cần đánh giá.
2. **Thu thập bằng chứng:** lấy cấu hình nguồn, cấu hình hiệu lực, phiên bản và owner.
3. **So sánh baseline:** tìm giá trị khác biệt, thiết lập thiếu hoặc cấu hình không được quản lý.
4. **Phân tích tác động:** xác định tài sản, điểm vào, danh tính, dữ liệu và đường tấn công liên quan.
5. **Xác minh ngoại lệ:** kiểm tra lý do nghiệp vụ, kiểm soát bù, phê duyệt và thời hạn.
6. **Đưa ra kết luận:** pass, fail, needs investigation hoặc approved exception theo tiêu chí nội bộ.
7. **Theo dõi khắc phục:** gán owner, mức ưu tiên, hạn hoàn thành và bằng chứng sửa.
8. **Kiểm tra lại:** xác minh cấu hình hiệu lực sau thay đổi và lưu kết quả review.

```mermaid
flowchart TD
    A[Chọn tài sản và phạm vi] --> B[Thu thập cấu hình nguồn và runtime]
    B --> C[So sánh baseline]
    C --> D{Có sai lệch?}
    D -->|Không| E[Kiểm tra bằng chứng và ghi PASS]
    D -->|Có| F[Phân tích rủi ro và tác động]
    F --> G{Ngoại lệ được phê duyệt?}
    G -->|Có| H[Ghi exception và thời hạn]
    G -->|Không| I[Tạo remediation và owner]
    I --> J[Áp dụng thay đổi]
    H --> K[Review lại theo lịch]
    J --> L[Kiểm tra cấu hình hiệu lực]
    L --> K
    E --> K
```

## 6. Các nhóm cấu hình cần rà soát

### Network và exposure

Kiểm tra public IP, listener, port, route, firewall, security group, ingress, egress, DNS, proxy và network policy. Xác nhận chỉ nguồn cần thiết được kết nối và không có giao diện quản trị, debug hoặc database bị mở rộng. Kiểm tra cả IPv4 và IPv6, cùng các đường qua NAT, peering và load balancer.

### Identity và authorization

Rà soát user, service account, role, policy, group membership, federation, trust relationship và credential. Tìm wildcard permission, quyền quản trị không cần thiết, account không có owner, key dài hạn và principal không còn sử dụng. Xác nhận quyền được giới hạn theo tài nguyên, hành động, tenant và thời gian.

### Application và API

Kiểm tra debug mode, admin route, CORS, security header, cookie, session, request size, timeout, upload, serialization, error handling và rate limit. Xác nhận secret không nằm trong client bundle hoặc log. Cấu hình xác thực và phân quyền phải phù hợp với endpoint và loại dữ liệu.

### Data store và backup

Rà soát network binding, authentication, database role, encryption at rest, key management, backup access, retention, replication và public access. Xác nhận tài khoản ứng dụng chỉ có quyền cần thiết và backup không bị mở rộng cho principal không liên quan.

### OS, container và orchestration

Kiểm tra service đang chạy, package, patch level, user privilege, filesystem permission, container capability, privileged mode, host path, host network, namespace, admission control và image provenance. Xác định cấu hình có thể cho phép container tác động đến node hoặc workload khác.

### Logging, monitoring và recovery

Xác nhận audit được bật cho thao tác nhạy cảm, log có thời gian lưu phù hợp, đồng bộ thời gian, cảnh báo có owner và backup có thể khôi phục. Không ghi token, password, private key hoặc dữ liệu cá nhân vượt nhu cầu.

## 7. Đánh giá sai lệch theo rủi ro

Một sai lệch cần được đánh giá theo tác động thực tế, không chỉ theo số lượng setting khác baseline. Xem xét:

- Mức độ phơi bày của tài sản và khả năng tiếp cận từ Internet hoặc tenant khác.
- Quyền mà cấu hình cấp cho user, service hoặc workload.
- Độ nhạy cảm của dữ liệu và chức năng bị ảnh hưởng.
- Khả năng kết hợp sai lệch với điểm yếu khác để tạo attack path.
- Khả năng phát hiện, phạm vi ảnh hưởng và thời gian tồn tại.
- Kiểm soát bù có thực sự được triển khai và kiểm thử hay chỉ được mô tả trên giấy.

Ví dụ, quyền `read` rộng trên dữ liệu công khai có thể ít nghiêm trọng hơn quyền `write` trên kho dữ liệu khách hàng. Một port quản trị công khai kết hợp với mật khẩu mặc định có thể tạo đường tấn công trực tiếp. Một thiết lập TLS không theo baseline cần được đánh giá theo loại dữ liệu, peer và khả năng downgrade thực tế.

Phân loại kết quả theo tiêu chí nội bộ, ví dụ critical, high, medium, low hoặc informational. Ghi rõ bằng chứng và lý do để người xử lý có thể tái hiện đánh giá.

## 8. Ví dụ: rà soát cấu hình storage cloud

Một nhóm triển khai bucket để lưu file xuất báo cáo. Review phát hiện bucket có policy cho phép public read và service account của ứng dụng có quyền quản trị toàn bộ bucket. File xuất có thể chứa thông tin khách hàng.

**Phân tích:** public read làm dữ liệu có thể truy cập ngoài dự kiến; quyền quản trị rộng làm tăng tác động nếu credential ứng dụng bị chiếm. Cần kiểm tra policy hiệu lực ở cấp bucket, project/account và organization, cùng cấu hình public access block và quyền truy cập qua URL được ký.

**Khắc phục:** tắt public access theo baseline, giới hạn service account chỉ đọc/ghi prefix cần thiết, tách quyền quản trị cho pipeline, bật audit access và xác định retention. Nếu có yêu cầu chia sẻ công khai một số file, dùng bucket hoặc prefix riêng với dữ liệu đã được phê duyệt và thời hạn rõ ràng.

Ví dụ checklist review:

```text
asset: report-export-bucket
environment: production
data_classification: customer-confidential

check: public_access
expected: disabled
observed: enabled
result: FAIL

check: application_identity
expected: read-write on approved prefix only
observed: bucket administrator
result: FAIL

check: audit_logging
expected: enabled with approved retention
observed: enabled
result: PASS

action: disable public access and narrow application role
owner: storage-platform-team
retest: verify effective policy and access from an external principal
```

Đây là ví dụ minh họa cách ghi kết quả, không phải định dạng bắt buộc của một sản phẩm cloud cụ thể. Khi sửa, kiểm tra các policy kế thừa và đường truy cập thay thế để chắc chắn public access thực sự bị chặn.

## 9. Quản lý ngoại lệ và thay đổi cấu hình

Có thể cần ngoại lệ khi một workload phụ thuộc vào thiết lập khác baseline. Ngoại lệ phải ghi:

- Tài sản, môi trường và setting cụ thể.
- Giá trị hiện tại và giá trị mong muốn.
- Lý do nghiệp vụ và tác động nếu thay đổi.
- Rủi ro còn lại và biện pháp bù đã kiểm chứng.
- Owner, người phê duyệt và ngày hết hạn.
- Điều kiện kích hoạt review lại hoặc thu hồi ngoại lệ.

Mọi thay đổi cần được review trước khi triển khai nếu có thể. Kiểm tra diff, nguồn thay đổi, người phê duyệt, phạm vi tác động và kế hoạch rollback. Với thay đổi khẩn cấp, lưu lý do, người thực hiện và review sau triển khai theo quy trình.

Đưa cấu hình vào Infrastructure as Code hoặc configuration management khi phù hợp để có lịch sử, review và khả năng tái tạo. Hạn chế thay đổi thủ công qua console; nếu cần, cập nhật lại nguồn khai báo để tránh lần deploy sau ghi đè hoặc tạo drift.

## 10. Bằng chứng và chất lượng review

Kết quả review cần đủ để người khác kiểm tra lại. Bằng chứng có thể gồm:

- Snapshot cấu hình hiệu lực, command output hoặc API response đã loại bỏ bí mật.
- File cấu hình, commit, pull request hoặc version của module IaC.
- Phiên bản baseline và quy tắc đánh giá đã sử dụng.
- Tài sản, môi trường, thời điểm, reviewer và người chịu trách nhiệm.
- Kết quả kiểm thử truy cập hoặc policy evaluation.
- Ticket khắc phục, exception approval và bằng chứng retest.

Không đưa secret, token, private key hoặc dữ liệu cá nhân vào ảnh chụp, ticket hay báo cáo. Nếu cần bằng chứng về secret, chỉ ghi metadata như secret ID, owner và trạng thái rotation.

Review cần phân biệt `not applicable`, `not checked`, `failed` và `passed`. Không coi một mục chưa kiểm tra là pass. Nếu công cụ không đọc được cấu hình hiệu lực hoặc thiếu quyền, ghi rõ giới hạn và yêu cầu owner cung cấp bằng chứng.

## 11. Kiểm thử quy trình configuration review

Kiểm thử chất lượng quy trình bằng các tình huống:

1. Thay một security group để mở port quản trị rộng; review phải phát hiện sai lệch và liên kết với tài sản.
2. Đặt environment variable ghi đè giá trị an toàn trong file; quy trình phải phát hiện giá trị runtime thực tế.
3. Tạo role có wildcard permission; review phải xác định principal, resource và hành động được cấp.
4. Bật debug mode trong production manifest; pipeline hoặc reviewer phải phát hiện.
5. Tạo public storage policy qua quyền kế thừa ở cấp cao hơn; review phải kiểm tra effective policy.
6. Thêm ngoại lệ có thời hạn; hệ thống phải lưu owner, approver và ngày hết hạn.
7. Thay cấu hình qua console nhưng không cập nhật IaC; quy trình phải ghi nhận khác biệt giữa nguồn khai báo và runtime.
8. Khắc phục một finding; retest phải xác minh giá trị hiệu lực và đường truy cập thực tế.
9. Cung cấp bằng chứng chứa secret trong môi trường thử nghiệm; quy trình báo cáo phải loại bỏ hoặc che dữ liệu nhạy cảm.

Theo dõi tỷ lệ tài sản được review đúng lịch, số sai lệch theo mức rủi ro, tuổi tồn tại của finding, số ngoại lệ quá hạn, tỷ lệ retest thành công và số cấu hình không có owner. Dùng kết quả để cải thiện baseline và phạm vi kiểm tra.

## 12. Checklist configuration review

- [ ] Phạm vi, môi trường, owner và mục tiêu review được xác định.
- [ ] Đã thu thập cả cấu hình khai báo và cấu hình hiệu lực.
- [ ] Baseline có phiên bản, owner, phạm vi và tiêu chí rõ ràng.
- [ ] Network, identity, application, data store, OS/container và logging được xem xét.
- [ ] Sai lệch được liên kết với tài sản, dữ liệu, quyền và attack path.
- [ ] Ngoại lệ có lý do, biện pháp bù, approver và ngày hết hạn.
- [ ] Thay đổi cấu hình có diff, review, kế hoạch triển khai và rollback.
- [ ] Bằng chứng đủ để tái hiện nhưng không chứa secret hoặc dữ liệu nhạy cảm.
- [ ] Kết quả phân biệt pass, fail, not checked và not applicable.
- [ ] Finding có owner, ưu tiên, hạn xử lý và bằng chứng retest.
- [ ] Cấu hình runtime và nguồn IaC được đối chiếu.
- [ ] Baseline và lịch review được cập nhật khi kiến trúc hoặc nền tảng thay đổi.

## Kết luận

Configuration review giúp phát hiện các thiết lập làm tăng bề mặt tấn công trước khi chúng trở thành đường vào hoặc mở rộng quyền. Hãy xác định đúng phạm vi, thu thập cấu hình hiệu lực, so sánh với baseline, đánh giá tác động theo tài sản và luồng dữ liệu, quản lý ngoại lệ có thời hạn rồi retest sau khắc phục. Bằng chứng rõ ràng và review định kỳ giúp duy trì cấu hình phù hợp khi hệ thống phát triển.
