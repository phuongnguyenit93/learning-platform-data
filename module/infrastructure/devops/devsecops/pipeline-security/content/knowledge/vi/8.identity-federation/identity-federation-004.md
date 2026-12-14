# Giới hạn quan hệ tin cậy theo tổ chức, kho mã và môi trường

Liên kết danh tính (identity federation) cho phép workload trong pipeline CI/CD chứng minh danh tính với một hệ thống bên ngoài, sau đó nhận quyền truy cập mà không cần lưu một khóa truy cập dài hạn trong repository hoặc runner. Một ví dụ phổ biến là job CI nhận token OIDC từ nền tảng, dùng token đó để xác thực với nhà cung cấp cloud và nhận session credential tạm thời.

Liên kết danh tính chỉ an toàn khi hệ thống cấp quyền xác minh đúng workload. Nếu trust policy chỉ kiểm tra rằng token đến từ một issuer quen thuộc, mọi repository hoặc workflow được issuer đó phục vụ có thể có cơ hội nhận quyền. Quan hệ tin cậy cần được giới hạn theo tổ chức, repository, workflow, ref, môi trường triển khai và mục đích sử dụng. Một job kiểm tra pull request không nên nhận cùng quyền cloud với job deploy production chỉ vì cả hai chạy trên cùng nền tảng CI/CD.

Bài học này tập trung vào cách thiết kế và kiểm chứng trust relationship cho pipeline. Mục tiêu là xác định chính xác workload nào được phép nhận danh tính nào, từ repository và ngữ cảnh nào, với audience và quyền nào; đồng thời bảo đảm thay đổi về repository, workflow hoặc môi trường không vô tình mở rộng phạm vi tin cậy.

## 1. Identity federation hoạt động như thế nào?

Trong mô hình federation, workload không nhất thiết giữ một secret dài hạn để đăng nhập vào cloud hoặc dịch vụ đích. Thay vào đó, nền tảng CI/CD phát hành một token danh tính có chữ ký. Workload chuyển token cho identity provider hoặc dịch vụ bảo mật của hệ thống đích. Bên nhận xác minh token và đối chiếu các claim với trust policy. Nếu tất cả điều kiện đạt, hệ thống cấp một credential tạm thời với quyền được định nghĩa bởi role hoặc policy.

Một luồng tổng quát:

~~~mermaid
sequenceDiagram
    participant W as CI Workload
    participant C as CI OIDC Issuer
    participant I as Cloud Identity Provider
    participant R as Cloud Role / Policy
    participant S as Cloud Service
    W->>C: Yêu cầu OIDC token
    C-->>W: Token có issuer, subject, audience và claims
    W->>I: Gửi token để trao đổi danh tính
    I->>I: Xác minh chữ ký, issuer, thời hạn và audience
    I->>R: Đánh giá trust policy và claims
    R-->>I: Cho phép hoặc từ chối
    I-->>W: Credential tạm thời nếu được phép
    W->>S: Gọi API theo quyền role
    S-->>W: Kết quả tác vụ
~~~

Các thành phần chính:

- **Workload:** job hoặc workflow đang chạy trong nền tảng CI/CD.
- **Issuer:** hệ thống phát hành token OIDC, thường là nền tảng CI/CD.
- **Subject (sub):** claim nhận diện ngữ cảnh của workload; cấu trúc cụ thể tùy issuer và cấu hình.
- **Audience (aud):** xác định dịch vụ hoặc bên nhận dự kiến của token.
- **Claims:** các thuộc tính khác như repository, tổ chức, branch/ref, workflow, environment, actor hoặc run context.
- **Identity provider:** cấu hình bên nhận để tin một issuer và xác minh token theo metadata/khóa công khai.
- **Trust policy:** điều kiện quyết định token nào được phép nhận một role hoặc danh tính đích.
- **Role/session:** danh tính và quyền tạm thời được cấp sau khi trust policy chấp thuận.

Federation tách việc chứng minh danh tính khỏi việc cấp quyền. Token có thể chứng minh một job đến từ repository hoặc workflow nào, nhưng quyền truy cập cuối cùng vẫn do role và policy của hệ thống đích quyết định. Vì vậy, cả trust policy lẫn permission policy đều phải được giới hạn.

## 2. Phân biệt xác minh token và quyết định tin cậy

Một cấu hình federation thường có hai lớp kiểm soát riêng:

| Lớp | Câu hỏi | Ví dụ kiểm soát |
|---|---|---|
| Xác minh token | Token có thật, còn hiệu lực và được phát hành bởi issuer được chấp nhận không? | Chữ ký, issuer URL, key ID, thời hạn, audience |
| Trust relationship | Workload cụ thể có được phép nhận danh tính hoặc role này không? | Organization ID, repository, workflow, ref, environment, subject |
| Authorization | Sau khi nhận role, workload được phép làm gì? | Quyền đọc một bucket, ghi một registry, triển khai một cluster |

Chỉ xác minh chữ ký và issuer là chưa đủ. Issuer có thể phục vụ hàng nghìn repository và nhiều tổ chức. Nếu trust policy cho phép mọi token từ issuer đó, ranh giới tin cậy đã rộng hơn mục đích của role.

Tương tự, trust policy chặt chẽ cũng không bù được permission policy quá rộng. Một workflow được phép nhận role chỉ để tải artifact không nên có quyền quản trị toàn bộ tài khoản cloud. Nên đánh giá độc lập:

1. **Ai được nhận role?** Trust policy.
2. **Role có thể làm gì?** Permission policy.
3. **Role được nhận trong ngữ cảnh nào và trong bao lâu?** Điều kiện claim, TTL và session policy.

## 3. Giới hạn tin cậy theo tổ chức

Tổ chức là ranh giới quản trị quan trọng. Một nền tảng CI/CD có thể phục vụ nhiều tổ chức hoặc tenant; do đó trust policy nên xác định chính xác tổ chức sở hữu repository, không chỉ kiểm tra tên issuer.

Các thuộc tính có thể dùng:

- Organization ID hoặc tenant ID bất biến nếu issuer cung cấp.
- Tên tổ chức khi cần đối chiếu và hệ thống bảo đảm tính duy nhất.
- Repository thuộc tổ chức được phê duyệt.
- Chính sách quản trị danh tính và quyền thành viên của tổ chức.
- Điều kiện repository phải thuộc tổ chức hiện tại, không phải fork bên ngoài.
- Danh sách tổ chức hoặc tenant được phép nhận role.

Ưu tiên định danh bất biến khi có thể. Tên tổ chức có thể đổi; một ID ổn định giúp tránh việc thay tên làm sai lệch ánh xạ hoặc tạo nhầm quyền. Nếu nền tảng chỉ cung cấp tên, cần có quy trình kiểm soát đổi tên, chuyển quyền sở hữu và cập nhật trust policy.

Không dùng wildcard rộng cho tổ chức nếu role chỉ phục vụ một nhóm repository. Nếu nhiều tổ chức cần cùng một dịch vụ, hãy xác định từng tổ chức rõ ràng hoặc tạo role riêng theo miền quản trị. Điều này giúp thu hồi quyền của một tổ chức mà không ảnh hưởng các workload khác.

## 4. Giới hạn tin cậy theo repository

Repository là ranh giới thực thi quan trọng vì workflow, script build, dependency và mã ứng dụng thường được quản lý tại đây. Trust policy nên xác định repository cụ thể được phép nhận role.

Các yếu tố cần xét:

| Thuộc tính | Vai trò trong trust policy | Cách dùng an toàn |
|---|---|---|
| Repository ID | Định danh repository | Ưu tiên ID bất biến nếu issuer cung cấp |
| Repository name | Tên repository dễ đọc | Dùng để quản trị và đối chiếu; theo dõi rename/transfer |
| Organization ID | Tổ chức sở hữu repository | Kết hợp với repository ID để xác định miền quản trị |
| Source repository | Nguồn của pull request/fork | Từ chối hoặc dùng role riêng cho mã ngoài tổ chức |
| Repository visibility | Public/private/internal | Chỉ là tín hiệu phụ, không thay thế kiểm tra danh tính |
| Repository owner | Tổ chức hoặc tài khoản sở hữu | Xác minh đúng owner, tránh chỉ kiểm tra tên repo |

Nếu một role chỉ dành cho repository release-service, không nên dùng điều kiện dạng repo:* hoặc wildcard bao phủ mọi repository trong tổ chức. Nếu nhiều repository thực sự cần role, hãy dùng allowlist có kiểm soát và đánh giá xem có nên tách role theo dịch vụ hoặc môi trường.

Cần xem xét thay đổi quyền sở hữu repository. Khi repository được chuyển sang tổ chức khác, fork hoặc đổi tên, claim có thể thay đổi theo issuer. Hãy xác minh hành vi của nền tảng và cập nhật trust policy có chủ đích. Không nên để một repository cũ vẫn có thể nhận role sau khi đã chuyển khỏi miền quản trị dự kiến.

## 5. Giới hạn theo workflow và nguồn định nghĩa workflow

Cùng một repository có thể chứa nhiều workflow với mức tin cậy và quyền khác nhau. Workflow kiểm tra pull request, quét dependency, publish package và deploy production không nên mặc định nhận cùng role.

Nếu issuer cung cấp claim về workflow path, workflow identity, reusable workflow hoặc workflow revision, hãy dùng chúng để giới hạn trust. Các điều kiện có thể gồm:

- Đường dẫn workflow được phép.
- Repository chứa định nghĩa workflow.
- Commit hoặc ref của workflow tái sử dụng.
- Danh tính reusable workflow được phê duyệt.
- Workflow phải chạy từ nhánh được bảo vệ.
- Workflow không được đến từ fork hoặc nguồn ngoài tổ chức.
- Điều kiện job/environment nếu nền tảng đưa vào token.

Một workflow được review hôm nay có thể thay đổi ngày mai. Nếu claim chỉ nhận diện tên workflow mà không ràng buộc nguồn hoặc revision, một người có quyền sửa file đó có thể thêm bước lấy credential. Do vậy, quyền sửa workflow cần được bảo vệ bằng review, CODEOWNERS hoặc cơ chế tương đương; các workflow tái sử dụng cần được pin phiên bản hoặc commit khi nền tảng hỗ trợ.

Không giả định mọi issuer đều đưa workflow path hoặc commit vào token theo cùng cách. Hãy kiểm tra claim thực tế và tài liệu của nền tảng. Nếu thiếu claim cần thiết, có thể bổ sung ranh giới ở repository, branch protection, environment approval hoặc tách role và workflow.

## 6. Giới hạn theo branch, ref và trạng thái review

Branch và ref giúp phân biệt mã đang phát triển với mã được phép phát hành. Trust policy nên giới hạn role nhạy cảm vào ref được bảo vệ, chẳng hạn nhánh release hoặc tag phát hành được kiểm soát.

Các điều kiện thường gặp:

- Chỉ chấp nhận branch chính hoặc branch release được bảo vệ.
- Chỉ chấp nhận tag theo quy ước phát hành và được ruleset bảo vệ.
- Từ chối ref từ fork hoặc branch không nằm trong allowlist.
- Ràng buộc commit với quy trình review và security gate.
- Xác minh đúng SHA của sự kiện, không chỉ tên branch.
- Không cấp role production cho workflow từ pull request chưa được merge.
- Đánh giá force push, tag replacement và xóa ref theo chính sách.

Tên branch là dữ liệu có thể thay đổi. Một claim ref cho biết ngữ cảnh ref, nhưng không tự chứng minh commit đã được review hoặc branch protection đã được thực thi. Trust policy nên kết hợp với quy tắc bảo vệ repository và gate tại pipeline.

Với tag, cần xác minh người hoặc workflow được phép tạo tag, commit đích và tính bất biến của release. Không cấp role ký hoặc deploy chỉ vì tag bắt đầu bằng v. Tên tag là một điều kiện định tuyến; danh tính và bằng chứng phê duyệt mới là cơ sở để tin cậy.

## 7. Giới hạn theo environment

Environment trong CI/CD đại diện cho một miền triển khai hoặc tài nguyên có mức độ nhạy cảm khác nhau, chẳng hạn development, staging và production. Claim environment có thể giúp hệ thống đích phân biệt job deploy production với job kiểm tra hoặc staging.

Một chính sách tốt thường:

- Dùng environment riêng cho mỗi mức triển khai.
- Chỉ cho phép branch/tag được bảo vệ triển khai vào environment nhạy cảm.
- Yêu cầu approval cho production theo chính sách tổ chức.
- Giới hạn người hoặc nhóm được phép phê duyệt.
- Cấp role cloud riêng theo environment.
- Ràng buộc trust policy với claim environment khi issuer hỗ trợ.
- Không để job pull request hoặc workflow thử nghiệm chọn environment production tùy ý.
- Ghi lại actor, approver, ref, commit, artifact digest và kết quả deploy.

Environment claim không tự chứng minh có approval hợp lệ. Nó chỉ hữu ích nếu nền tảng bảo đảm claim được phát hành sau khi các điều kiện bảo vệ môi trường đã đạt. Cần xác minh thứ tự thực thi và cách issuer tạo token. Nếu token được cấp trước khi approval, trust policy dựa riêng vào environment có thể không bảo vệ như mong muốn.

Một role production nên chỉ được cấp cho workflow deploy đã được review, chạy từ ref được bảo vệ và gắn với environment production. Role staging có thể có quyền khác và không nên kế thừa toàn bộ quyền production.

## 8. Audience: giới hạn bên nhận token

Audience (aud) xác định bên nhận dự kiến của token. Trust policy cần yêu cầu đúng audience do dịch vụ đích mong đợi, tránh chấp nhận token được phát hành cho một dịch vụ khác.

Ví dụ, token dùng để trao đổi với cloud provider nên có audience dành cho identity provider hoặc service tương ứng. Không nên chấp nhận wildcard hoặc danh sách audience rộng nếu không có nhu cầu rõ ràng.

Các nguyên tắc:

- Dùng audience riêng theo dịch vụ hoặc mục đích khi kiến trúc hỗ trợ.
- Kiểm tra audience ở bên nhận, không chỉ ở workflow.
- Không dùng cùng audience cho nhiều dịch vụ không liên quan nếu điều đó làm token có thể được phát lại ở sai nơi.
- Ghi lại audience được yêu cầu và audience thực tế trong quá trình kiểm thử.
- Xem xét token exchange hoặc federation qua nhiều tầng; mỗi bên cần xác minh audience của bước tiếp theo.
- Từ chối token thiếu audience hoặc có audience không nằm trong allowlist.

Audience không thay thế subject hoặc claim repository. Một token có audience chính xác vẫn có thể đến từ repository không được phép. Trust policy phải kết hợp audience với issuer và điều kiện workload.

## 9. Subject và claim: xác định chính xác workload

sub thường là claim chủ thể của token. Cấu trúc subject do issuer quyết định và có thể chứa tổ chức, repository, ref, environment hoặc ngữ cảnh khác. Trust policy cần hiểu chính xác định dạng subject đang dùng.

Không nên viết policy theo giả định rằng subject luôn có cùng cấu trúc giữa các nền tảng hoặc giữa các cấu hình. Ví dụ, một issuer có thể tạo subject dựa trên repository và branch; khi job sử dụng environment, subject có thể thay đổi để chứa environment thay cho ref. Một thay đổi về template subject có thể làm token hợp lệ bị từ chối hoặc policy vô tình trở nên rộng nếu được sửa bằng wildcard.

Hãy thực hiện các bước:

1. Lấy token mẫu từ một workflow thử nghiệm không có quyền nhạy cảm.
2. Giải mã phần header và payload để xem claim; không coi việc giải mã là xác minh chữ ký.
3. Đối chiếu issuer, audience, subject, organization, repository, ref, workflow và environment.
4. Kiểm tra tài liệu của issuer để hiểu claim nào ổn định, claim nào có thể thay đổi.
5. Xây dựng allowlist chính xác và kiểm thử.
6. Ghi nhận phiên bản cấu hình claim và người phê duyệt thay đổi.
7. Kiểm tra lại sau khi đổi workflow, reusable workflow, environment hoặc cấu hình OIDC.

Không đưa token thật có quyền nhạy cảm vào ticket hoặc tài liệu. Dùng token thử nghiệm, loại bỏ chữ ký và các giá trị nhạy cảm khỏi bản ghi, chỉ giữ claim cần phân tích.

## 10. Thiết kế trust policy theo nguyên tắc allowlist

Trust policy nên mô tả chính xác những workload được phép nhận role. Hãy bắt đầu từ danh sách cho phép và từ chối mặc định. Tránh điều kiện wildcard rộng rồi cố gắng thêm ngoại lệ.

Một policy thường cần kết hợp:

- Issuer cụ thể.
- Audience chính xác.
- Tổ chức hoặc tenant được phê duyệt.
- Repository cụ thể hoặc danh sách repository.
- Workflow identity được phép.
- Branch/ref hoặc tag được bảo vệ.
- Environment được phê duyệt.
- Điều kiện phụ về actor hoặc event nếu issuer cung cấp và tổ chức cần dùng.

Ví dụ policy logic dạng khái niệm:

~~~text
ALLOW token IF
  issuer == trusted_ci_issuer
  AND audience == cloud_identity_exchange
  AND organization_id == approved_org_id
  AND repository_id == approved_repository_id
  AND workflow_identity == approved_release_workflow
  AND ref == protected_release_ref
  AND environment == production
ELSE DENY
~~~

Đây là mô tả logic, không phải cú pháp dùng trực tiếp cho nhà cung cấp cụ thể. Cú pháp, tên claim và cách so khớp cần theo tài liệu của identity provider.

Không dùng wildcard cho các trường quyết định miền tin cậy như tổ chức, repository, workflow hoặc environment nếu không có lý do. Nếu phải dùng pattern, hãy giới hạn pattern ở một nhóm có ranh giới quản trị rõ ràng và kiểm thử trường hợp ngoài phạm vi.

## 11. Tách role theo mục đích và môi trường

Một trong những cách giảm tác động là không dùng chung một role cho mọi giai đoạn pipeline. Có thể tách:

| Role | Workload được phép | Quyền gợi ý |
|---|---|---|
| CI read | Workflow kiểm tra mã trên repository được phép | Đọc artifact hoặc dependency, đọc metadata cần thiết |
| Build publish candidate | Workflow build từ nhánh được bảo vệ | Ghi artifact vào vùng candidate riêng |
| Release signer | Workflow release đã được review và phê duyệt | Gọi dịch vụ ký cho đúng artifact/repository |
| Registry publisher | Job publish release | Ghi đúng package hoặc repository trong registry |
| Staging deploy | Workflow deploy staging | Cập nhật tài nguyên staging |
| Production deploy | Workflow deploy production đã được phê duyệt | Triển khai đúng service và môi trường production |

Mỗi role nên có trust policy riêng. Không nên để role CI read có thể được nhận bởi workflow production chỉ vì cùng repository; cũng không nên cho role production chấp nhận mọi workflow trong repository.

Permission policy của role cần giới hạn tài nguyên và hành động. Nếu job chỉ cần tải artifact, cấp quyền đọc đúng object hoặc package. Nếu job cần deploy một service, tránh cấp quyền quản trị toàn bộ subscription hoặc cloud account. Khi có thể, dùng session policy hoặc resource-level policy để thu hẹp quyền thêm nữa.

## 12. Ví dụ: trust policy cho pipeline GitHub Actions và cloud

Giả sử tổ chức có repository payments-service, workflow release được review trong .github/workflows/release.yml, và environment production. Job chỉ được nhận role deploy production khi chạy từ nhánh phát hành được bảo vệ và vượt qua approval.

Một bộ điều kiện thiết kế có thể gồm:

| Claim hoặc điều kiện | Giá trị được chấp nhận |
|---|---|
| Issuer | OIDC issuer chính thức của GitHub |
| Audience | Audience dành cho cloud identity provider |
| Organization | ID hoặc tên tổ chức được phê duyệt |
| Repository | payments-service thuộc tổ chức đó |
| Workflow | Workflow release đã được review |
| Ref | Nhánh hoặc tag phát hành được bảo vệ |
| Environment | production |
| Event/source | Không phải pull request từ fork hoặc ref không tin cậy |

Quy trình:

1. Người có thẩm quyền tạo release từ commit đã merge và được review.
2. Workflow release chạy trong repository được phê duyệt.
3. Job deploy yêu cầu OIDC token với audience dành cho cloud.
4. Cloud identity provider xác minh chữ ký, issuer, audience và claim.
5. Trust policy kiểm tra organization, repository, workflow, ref và environment.
6. Nếu đạt, cloud cấp session credential ngắn hạn gắn với role production.
7. Permission policy giới hạn role vào service và tài nguyên production cần thiết.
8. Job triển khai artifact theo digest đã xác minh và ghi audit.

Với GitHub Actions, claim và subject thực tế phụ thuộc cấu hình issuer và việc sử dụng environment hoặc reusable workflow. Cần lấy token thử nghiệm, kiểm tra claim thực tế và đối chiếu tài liệu GitHub hiện hành trước khi viết điều kiện cụ thể. Bảng trên mô tả mục tiêu policy, không khẳng định tên claim hoặc chuỗi subject cố định cho mọi cấu hình.

## 13. Những thay đổi có thể làm lệch trust relationship

Trust policy cần được xem xét khi có thay đổi ở bất kỳ thành phần nào sau:

- Repository được đổi tên, chuyển tổ chức hoặc chuyển quyền sở hữu.
- Tổ chức thay đổi ID, tenant hoặc cấu trúc quản trị.
- Workflow được đổi tên, di chuyển, tách hoặc hợp nhất.
- Workflow tái sử dụng chuyển sang repository khác hoặc đổi revision.
- Branch mặc định, branch release hoặc tag ruleset thay đổi.
- Environment được đổi tên, thay approval hoặc thay branch restriction.
- Issuer thay đổi claim, subject template, audience hoặc signing key.
- Cloud role được gắn với permission policy mới.
- Repository mới được thêm vào allowlist hoặc wildcard được mở rộng.
- Hệ thống chuyển từ một nền tảng CI/CD sang nền tảng khác.

Mọi thay đổi nên đi qua review. Nếu trust policy không còn khớp với token mới, không nên khắc phục bằng cách mở rộng wildcard toàn tổ chức. Hãy xác định claim nào đã thay đổi và cập nhật điều kiện hẹp nhất có thể.

Khi repository bị chuyển khỏi tổ chức được tin cậy, cần thu hồi quyền và xác minh token từ repository đó không còn nhận role. Khi một workflow production được di chuyển, phải xác nhận workflow mới có cùng kiểm soát review, branch protection và environment approval trước khi cập nhật allowlist.

## 14. Kiểm thử trust policy bằng cả trường hợp hợp lệ và không hợp lệ

Một trust policy không được coi là an toàn chỉ vì một workflow hợp lệ nhận được credential. Cần chứng minh những workload ngoài phạm vi bị từ chối.

Ma trận kiểm thử gợi ý:

| Trường hợp | Kết quả mong muốn |
|---|---|
| Repository được phê duyệt, workflow release đúng, ref được bảo vệ, environment production | Được cấp role production nếu approval và gate đã đạt |
| Repository khác trong cùng tổ chức | Bị từ chối |
| Repository cùng tên nhưng thuộc tổ chức khác | Bị từ chối |
| Fork bên ngoài | Bị từ chối |
| Branch tính năng hoặc ref không được phép | Bị từ chối role production |
| Pull request chưa được merge | Không nhận role publish/deploy |
| Workflow kiểm tra thay vì workflow release | Bị từ chối role release/deploy |
| Workflow tái sử dụng từ nguồn không được phê duyệt | Bị từ chối |
| Environment staging yêu cầu role production | Bị từ chối |
| Audience không đúng | Bị từ chối |
| Issuer không đúng | Bị từ chối |
| Token hết hạn hoặc chữ ký không hợp lệ | Bị từ chối |
| Repository đã chuyển khỏi tổ chức được phép | Bị từ chối |
| Claim bắt buộc bị thiếu | Bị từ chối |

Ngoài kiểm thử logic, cần kiểm tra quyền thực tế của session sau khi cấp. Một role có trust policy chặt vẫn có thể được gắn permission quá rộng. Thử cả thao tác được phép và thao tác phải bị từ chối, ví dụ role staging không thể sửa tài nguyên production hoặc role đọc artifact không thể ghi đè package.

## 15. Giám sát và kiểm toán liên kết danh tính

Audit cần cho phép truy ngược một session cloud hoặc hành động tài nguyên về workload đã nhận danh tính. Các trường nên ghi:

- Issuer và audience.
- Subject và các claim đã dùng để quyết định.
- Organization và repository ID/name.
- Workflow identity, revision và run ID.
- Ref, commit SHA, event type và environment.
- Role hoặc principal được cấp.
- Thời điểm phát hành token và thời hạn session.
- Tài nguyên, API và hành động được thực hiện.
- Kết quả allow/deny của trust policy.
- Người phê duyệt hoặc policy approval nếu có.
- Correlation ID để liên kết log giữa CI/CD, identity provider và cloud.

Không ghi raw token, private key hoặc secret vào audit. Có thể ghi fingerprint, token ID hoặc session ID do hệ thống cung cấp nếu an toàn. Log cần được lưu ở miền quyền mà workflow hoặc role được kiểm toán không thể tùy ý sửa hoặc xóa.

Cảnh báo nên tập trung vào thay đổi trust policy, thêm repository vào allowlist, mở rộng audience, dùng wildcard mới, tạo session từ branch lạ, role production được nhận ngoài lịch release hoặc một workflow bất ngờ gọi API nhạy cảm. Cần giám sát cả sự kiện bị từ chối vì các lần từ chối lặp lại có thể cho thấy cấu hình sai hoặc nỗ lực truy cập ngoài phạm vi.

## 16. Quy trình thay đổi trust relationship an toàn

Khi cần thêm repository, workflow hoặc environment vào trust policy, hãy dùng quy trình có thể kiểm toán:

1. **Yêu cầu:** nhóm sở hữu nêu tác vụ, tài nguyên, quyền và lý do cần federation.
2. **Xác định workload:** ghi organization, repository, workflow, ref, environment và issuer.
3. **Lấy claim thực tế:** dùng workflow thử nghiệm không có quyền nhạy cảm để kiểm tra token.
4. **Thiết kế allowlist:** chọn điều kiện hẹp nhất và tách role theo môi trường/mục đích.
5. **Review permission:** xác minh role chỉ có quyền tài nguyên và hành động cần thiết.
6. **Kiểm thử âm:** xác minh repository, ref, workflow, audience và environment ngoài phạm vi đều bị từ chối.
7. **Phê duyệt:** chủ sở hữu repository, cloud/security và người quản trị trust policy phê duyệt theo quy trình.
8. **Triển khai:** cập nhật policy qua thay đổi có version, review và audit.
9. **Kiểm tra sau triển khai:** xác minh workload hợp lệ nhận đúng role và các trường hợp ngoài phạm vi vẫn bị từ chối.
10. **Rà soát định kỳ:** loại bỏ repository, workflow hoặc environment không còn cần quyền.

Với thay đổi có thể mở rộng quyền production, nên dùng phê duyệt độc lập và kế hoạch rollback. Không để cùng một workflow vừa sửa trust policy vừa tự cấp quyền mới cho chính nó mà không có kiểm soát bên ngoài.

## 17. Những sai lầm thường gặp

- **Chỉ tin issuer:** chấp nhận mọi repository hoặc tổ chức trên cùng nền tảng CI/CD.
- **Dùng wildcard quá rộng:** cho phép repository hoặc workflow ngoài mục đích nhận role.
- **Chỉ kiểm tra tên repository:** bỏ qua organization, repository ID hoặc thay đổi quyền sở hữu.
- **Chỉ kiểm tra branch:** không ràng buộc workflow, environment hoặc nguồn pull request.
- **Coi environment claim là approval:** không xác minh token được cấp sau khi điều kiện bảo vệ môi trường đã đạt.
- **Dùng cùng role cho mọi giai đoạn:** job kiểm tra có thể nhận quyền publish hoặc deploy.
- **Audience dùng chung không cần thiết:** token có thể được chấp nhận ở sai dịch vụ.
- **Tin subject mà không kiểm tra định dạng:** thay đổi template subject có thể làm policy sai hoặc quá rộng.
- **Chỉ kiểm thử đường thành công:** không chứng minh workload ngoài allowlist bị từ chối.
- **Bỏ qua permission policy:** trust policy chặt nhưng role vẫn có quyền quản trị quá mức.
- **Không cập nhật sau chuyển repository:** repository đã rời tổ chức vẫn còn quan hệ tin cậy.
- **Không liên kết audit:** không thể truy ngược hành động cloud về workflow và commit.

## 18. Tiêu chí hoàn thành một vòng thiết kế federation

Một trust relationship có thể được xem là đủ cơ sở để sử dụng khi:

1. Issuer và audience được xác định chính xác và kiểm tra bằng token thực tế.
2. Tổ chức và repository được giới hạn bằng định danh ổn định hoặc quy tắc kiểm soát thay đổi tương đương.
3. Workflow được xác định rõ và có kiểm soát quyền sửa.
4. Ref/branch/tag và trạng thái review phù hợp với mục đích role.
5. Environment production được bảo vệ và approval được xác minh đúng thời điểm.
6. Trust policy dùng allowlist và từ chối mặc định; wildcard có lý do và phạm vi rõ.
7. Permission policy của role chỉ cấp quyền cần thiết.
8. Credential phiên có TTL phù hợp và không bị lưu lại trong runner hoặc artifact.
9. Kiểm thử dương và âm chứng minh đúng workload được phép và workload ngoài phạm vi bị từ chối.
10. Audit liên kết được claim, workflow run, commit, role và hành động tài nguyên.
11. Có quy trình rà soát khi repository, workflow, environment hoặc issuer thay đổi.
12. Có chủ sở hữu và lịch xem xét cho trust relationship.

Nếu issuer không cung cấp claim cần thiết để phân biệt repository hoặc environment, hãy ghi nhận giới hạn và bổ sung kiểm soát ở lớp khác, chẳng hạn tách role, repository, workflow hoặc environment. Không giả định một claim tồn tại chỉ vì tên trường đó xuất hiện trong tài liệu của nền tảng khác.

## 19. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ thiết kế liên kết danh tính và trust policy:

- **OpenID Connect Core:** định nghĩa các claim và cơ chế xác thực dựa trên OpenID Connect.
- **OpenID Connect Discovery:** cách công bố metadata của issuer và endpoint liên quan.
- **RFC 7519 – JSON Web Token (JWT):** cấu trúc claim và cách biểu diễn token.
- **RFC 7523 – JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** sử dụng JWT trong luồng OAuth.
- **GitHub Actions – OpenID Connect:** cách workflow lấy token OIDC và cấu hình trust với cloud provider.
- **AWS IAM – Configuring a role for OIDC federation:** điều kiện trust policy cho OIDC provider và role.
- **Microsoft Entra Workload ID Federation:** mô hình federated identity credential và điều kiện subject/audience/issuer.
- **Google Cloud Workload Identity Federation:** cách ánh xạ attribute và giới hạn principal theo provider.
- **NIST SP 800-207, Zero Trust Architecture:** nguyên tắc xác minh rõ ràng và cấp quyền theo ngữ cảnh.

Tên claim, subject template và hành vi cấp token thay đổi theo issuer và cấu hình. Hãy dùng tài liệu hiện hành của nền tảng, kiểm tra token thử nghiệm và xác minh policy ở hệ thống đích. Mục tiêu là tạo quan hệ tin cậy có phạm vi hẹp, quyền tối thiểu và bằng chứng đủ để kiểm toán mọi lần cấp danh tính.
