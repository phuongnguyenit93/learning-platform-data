# Cô lập tác vụ build và tác vụ có quyền tạo tài nguyên

Trong một Internal Developer Platform (IDP), pipeline thường thực hiện nhiều loại công việc: lấy mã nguồn, cài dependency, chạy test, build image, quét bảo mật, publish artifact, tạo hạ tầng và triển khai ứng dụng. Các công việc này có mức độ tin cậy và quyền truy cập rất khác nhau. Tác vụ build phải chạy mã do lập trình viên đóng góp, bao gồm script và dependency có thể chưa được xác minh. Tác vụ cấp phát hoặc thay đổi tài nguyên lại cần credential có quyền tạo, sửa hoặc xóa tài nguyên trong cloud và các hệ thống dùng chung.

Nếu tất cả chạy trên cùng một runner, cùng workspace và cùng credential, mã độc hoặc dependency bị xâm nhập trong bước build có thể lấy credential triển khai, sửa cấu hình hạ tầng hoặc truy cập tài nguyên production. Vì vậy, cần tạo ranh giới tin cậy giữa **tác vụ xử lý mã nguồn** và **tác vụ có quyền tạo tài nguyên**. Ranh giới này phải được thực thi bằng runner, danh tính, credential, network policy, dữ liệu đầu vào và quy trình phê duyệt; chỉ tách thành hai stage trong cùng một job là chưa đủ.

## 1. Hiểu rủi ro khác nhau của build và provisioning

Tác vụ build thường thực thi nội dung do repository kiểm soát: `npm install`, build script, Makefile, test, compiler plugin, package lifecycle hook hoặc Dockerfile. Một pull request từ contributor hoặc fork có thể thay đổi các nội dung này. Dù pipeline chỉ định chạy “unit test”, lệnh test vẫn có thể thực thi mã tùy ý với quyền của runner.

Tác vụ provisioning hoặc deployment có thể cần quyền tạo network, database, cluster, IAM role, secret, bucket, DNS record hoặc workload. Credential của tác vụ này có giá trị cao vì có thể thay đổi môi trường và dữ liệu thật.

| Đặc điểm | Build/test/package | Provisioning và tạo tài nguyên |
|---|---|---|
| Mã được thực thi | Mã nguồn, build script, test, plugin và dependency | IaC đã được review, module được tin cậy và workflow điều phối |
| Mức độ tin cậy đầu vào | Có thể chưa tin cậy, nhất là PR từ fork | Phải qua xác minh nguồn, policy và approval theo môi trường |
| Credential cần thiết | Thường không cần quyền cloud; có thể cần quyền đọc dependency registry giới hạn | Cần workload identity hoặc credential ngắn hạn với quyền cụ thể |
| Quyền trên tài nguyên | Không nên có quyền tạo/sửa/xóa tài nguyên dùng chung | Có thể có quyền thay đổi tài nguyên trong scope được cấp |
| Hậu quả khi bị xâm nhập | Sửa artifact, đánh cắp dữ liệu build, đầu độc cache hoặc làm sai kết quả test | Tạo backdoor, exfiltrate dữ liệu, thay đổi IAM/network hoặc phá hủy tài nguyên |
| Cách cô lập | Runner tạm thời, sandbox, workspace riêng và không có secret nhạy cảm | Runner đặc quyền riêng, policy chặt, approval, audit và giới hạn blast radius |

Điểm cần bảo vệ là credential và quyền có thể thay đổi môi trường. Một build job bị xâm nhập không được phép nâng quyền thành provisioning job chỉ vì hai job nằm trong cùng pipeline.

## 2. Xác định trust boundary trong pipeline

Trust boundary là ranh giới mà tại đó mức tin cậy, danh tính hoặc quyền thay đổi. Với pipeline phân phối phần mềm, có thể xác định các vùng sau:

1. **Nguồn chưa tin cậy:** pull request, fork, branch chưa được bảo vệ, script và dependency mới.
2. **Vùng build:** runner thực thi source code, tạo binary hoặc container image, chạy test và sinh kết quả kiểm tra.
3. **Vùng artifact:** registry lưu artifact bất biến cùng digest, chữ ký, SBOM và provenance.
4. **Vùng xác minh/phê duyệt:** kiểm tra nguồn, chữ ký, policy, kết quả scan và approval cho môi trường đích.
5. **Vùng provisioning/deployment:** runner có workload identity giới hạn để tạo hoặc thay đổi tài nguyên.
6. **Vùng runtime:** ứng dụng chạy với workload identity riêng, không kế thừa credential build hoặc deploy.

```mermaid
flowchart LR
    S[Source / Pull Request] --> B[Build runner không có quyền cloud]
    B --> A[Artifact + digest + provenance]
    A --> V[Verify signature, SBOM, policy]
    V --> G[Approval theo môi trường]
    G --> P[Provision / deploy runner đặc quyền]
    P --> R[Runtime với workload identity riêng]
    B -.->|Không được truy cập| P
    B -.->|Không được lấy credential| R
```

Các vùng có thể được triển khai bằng nhiều công nghệ, nhưng phải giữ nguyên thuộc tính: source code chưa tin cậy không chạy trong môi trường có credential provisioning; artifact được chuyển qua một giao diện bất biến và có thể xác minh; runner đặc quyền chỉ thực thi đầu vào đã được kiểm tra.

## 3. Tách runner và execution environment

Tách build và provisioning thành runner pool hoặc execution environment khác nhau. Runner build cần được tối ưu cho khả năng thực thi mã nguồn nhưng không có quyền trên cloud account, cluster quản trị hoặc secret production. Runner provisioning cần được quản lý chặt, chỉ nhận job từ workflow được phép và không dùng lại workspace đã chạy source code không tin cậy.

Một mô hình tham khảo:

| Thành phần | Build runner | Provisioning runner |
|---|---|---|
| Nguồn job | PR, branch, release build theo policy | Workflow protected branch/tag hoặc release đã xác minh |
| Vòng đời | Ephemeral, hủy sau job | Ephemeral hoặc pool chuyên dụng được tái tạo sạch sau job |
| Workspace | Riêng cho từng job; không chia sẻ writable workspace | Tạo mới từ workflow/IaC đã review và artifact đã xác minh |
| Quyền hệ thống | Quyền tối thiểu để build trong sandbox | Quyền thực thi workflow được cho phép, không có quyền quản trị tổng quát |
| Credential | Không có credential triển khai; chỉ token đọc dependency có scope hẹp nếu cần | Token ngắn hạn, audience và scope giới hạn theo môi trường/tài nguyên |
| Network | Egress giới hạn đến source, registry và dependency cần thiết | Egress đến API quản trị, state backend và dịch vụ được phê duyệt |
| Cache | Cache riêng theo trust domain hoặc read-only cache đã kiểm chứng | Không dùng writable cache từ PR không tin cậy |
| Sau job | Hủy VM/container, workspace và credential | Thu hồi token, dọn workspace và ghi audit kết quả |

Container đơn lẻ không phải ranh giới bảo mật tuyệt đối khi chạy nhiều tenant không tin cậy trên cùng kernel. Với mã nguồn không tin cậy hoặc workload có rủi ro cao, cân nhắc VM ephemeral, microVM hoặc sandbox có isolation mạnh. Dù dùng container, vẫn cần hạn chế capability, chạy non-root, bật seccomp/AppArmor hoặc cơ chế tương đương và tránh mount Docker socket hoặc host filesystem không cần thiết.

## 4. Không cấp credential provisioning cho build job

Build job không nên nhận access key cloud, kubeconfig quản trị, database production credential, token tạo IAM role hoặc secret dùng để deploy. Nếu build cần tải dependency riêng, cấp token đọc có thời hạn ngắn và chỉ truy cập đúng package/project cần thiết.

Các quy tắc quan trọng:

- Không lưu cloud credential trong repository, pipeline variable dùng chung hoặc image build.
- Không truyền credential deploy qua environment variable của build job.
- Không để build runner có quyền đọc secret manager path của production.
- Không cấp quyền tạo service account, IAM policy, network hoặc secret cho build identity.
- Không dùng credential cá nhân hoặc token dài hạn của nhân viên trong pipeline.
- Không cho phép job từ fork nhận secret hoặc được chạy trên runner đặc quyền.
- Tách credential đọc source, publish artifact, provision và deploy theo mục đích.

Masking log chỉ giảm nguy cơ lộ qua output; nó không ngăn mã độc đọc biến môi trường hoặc gửi credential qua network. Biện pháp chính là không cấp credential mà job không cần.

## 5. Dùng workload identity federation cho tác vụ đặc quyền

Tác vụ provisioning nên xác thực bằng workload identity ngắn hạn thay vì access key tĩnh. CI/CD provider có thể phát hành OIDC token cho job; cloud hoặc IDP xác minh issuer, audience và claims rồi cấp quyền tạm thời.

Policy federation cần ràng buộc càng cụ thể càng tốt:

- Repository hoặc project được phép.
- Organization/tenant sở hữu repository.
- Branch hoặc tag được bảo vệ.
- Workflow file hoặc pipeline identity được phép.
- Environment đích như `staging` hoặc `production`.
- Audience dành riêng cho resource server.
- Thời hạn token và quyền được cấp.

Không nên chỉ kiểm tra tên repository nếu bất kỳ branch hoặc workflow nào trong repository đều có thể lấy token production. Claim có sẵn khác nhau giữa các CI provider; cần xác minh chính xác claim và semantics trước khi viết trust policy.

Ví dụ policy minh họa:

```json
{
  "issuer": "https://token.actions.example",
  "audience": "cloud-provisioner",
  "subject": "repo:commerce/orders-api:environment:production",
  "permissions": [
    "database.update",
    "service.deploy"
  ],
  "resourceScope": "project-commerce-production",
  "tokenTtl": "10m"
}
```

Đây là mô hình khái niệm, không phải cú pháp trust policy của nhà cung cấp cụ thể. Policy thực tế phải kiểm tra chữ ký, issuer, audience, subject và các điều kiện bổ sung; quyền phải được giới hạn theo resource ARN/ID hoặc phạm vi tương đương. Nếu workflow không thỏa điều kiện, không cấp token.

## 6. Phân tách các loại danh tính máy

Một pipeline thường cần nhiều danh tính cho các nhiệm vụ khác nhau. Không nên dùng một service principal có toàn bộ quyền từ build đến production.

| Danh tính | Nhiệm vụ | Quyền nên có |
|---|---|---|
| Source fetch identity | Lấy source hoặc submodule | Read đúng repository cần thiết |
| Dependency reader | Tải package/private module | Read đúng registry/project và không publish |
| Artifact publisher | Đẩy artifact sau build | Push vào repository artifact được chỉ định, không sửa/xóa artifact release đã ký nếu không cần |
| Provenance signer | Ký provenance/attestation | Ký payload đã xác minh theo policy; không có quyền deploy |
| Provisioner | Tạo hoặc cập nhật hạ tầng | Quyền resource cụ thể trong project/environment được cấp |
| Deployer | Triển khai artifact vào runtime | Quyền cập nhật workload đích; không quản trị toàn bộ cloud account |
| Runtime workload | Truy cập dependency khi ứng dụng chạy | Chỉ quyền cần thiết cho chính service và environment |

Tùy kiến trúc, một số vai trò có thể được gộp, nhưng cần đánh giá quyền thực tế và hậu quả khi identity bị xâm nhập. Tách identity giúp thu hồi hoặc xoay vòng một quyền mà không làm gián đoạn toàn bộ pipeline.

## 7. Chuyển artifact qua ranh giới bằng digest bất biến

Provisioning hoặc deploy runner không nên nhận workspace chứa source code tùy ý từ build runner. Thay vào đó, build tạo artifact và xuất ra một tham chiếu bất biến như OCI image digest hoặc package checksum.

Một handoff an toàn nên gồm:

- Artifact name và digest bất biến.
- Source repository và commit SHA.
- Pipeline run ID và builder identity.
- SBOM hoặc metadata dependency.
- Provenance/attestation được ký.
- Kết quả test, scan và policy check cần thiết.
- Target environment và release ID nếu đã xác định.

Ví dụ:

```text
registry.example/commerce/orders-api@sha256:4b8d...e91a
```

Không nên deploy bằng tag mutable như `latest` hoặc `production` nếu tag có thể bị ghi đè. Deployer cần lấy đúng digest đã được phê duyệt và xác minh registry trả về đúng nội dung. Nếu artifact bị thay đổi, digest sẽ khác và việc xác minh phải thất bại.

## 8. Xác minh provenance và chữ ký trước khi cấp quyền triển khai

Provenance mô tả artifact được tạo ra như thế nào: source nào, builder nào, workflow nào và các tham số build nào. Attestation có chữ ký giúp bên nhận xác minh thông tin đó đến từ builder được tin cậy và không bị sửa đổi.

Trước khi deploy, hệ thống có thể kiểm tra:

1. Digest artifact khớp với release record.
2. Chữ ký artifact hoặc attestation hợp lệ theo trust root đã cấu hình.
3. Builder identity nằm trong danh sách được phép.
4. Source repository và revision thuộc phạm vi tin cậy.
5. Workflow definition là phiên bản đã được review.
6. SBOM có mặt và không vi phạm policy dependency.
7. Kết quả vulnerability scan, malware scan và license policy đáp ứng ngưỡng.
8. Artifact chưa bị thu hồi hoặc đánh dấu không an toàn.

Chỉ kiểm tra chữ ký chưa đủ nếu bất kỳ builder nào cũng được tin cậy. Policy cần xác minh danh tính builder, source và quy trình tạo artifact. Tương tự, SBOM chỉ mô tả thành phần được nhận diện; nó không tự chứng minh artifact an toàn hoặc không có lỗ hổng.

## 9. Cô lập dữ liệu trung gian và cache build

Workspace, cache và artifact tạm có thể chứa source, object file, package riêng, token hoặc dữ liệu từ job trước. Nếu build runner được tái sử dụng, job sau có thể đọc dữ liệu còn sót hoặc lợi dụng cache bị đầu độc.

Các biện pháp:

- Dùng workspace mới cho mỗi job và hủy sau khi hoàn tất.
- Tách cache theo repository, trust level và branch; không chia sẻ writable cache giữa PR không tin cậy và release job.
- Kiểm tra cache key có bao gồm lock file, toolchain version và cấu hình build quan trọng.
- Không cache secret, token hoặc file chứa credential.
- Xem cache như đầu vào có thể bị thao túng; xác minh checksum hoặc tái tạo khi rủi ro cao.
- Tách quyền đọc cache khỏi quyền ghi cache nếu có thể.
- Không để provisioning runner đọc cache build có thể bị ghi bởi PR không tin cậy.
- Dọn artifact tạm, workspace và credential theo retention policy.

Cache poisoning có thể khiến build dùng binary hoặc dependency không tương ứng với source đã review. Với release quan trọng, cân nhắc build sạch hoặc tái xác minh artifact từ nguồn đáng tin cậy trước khi ký và phát hành.

## 10. Giới hạn network của từng execution environment

Network access là một phần của ranh giới bảo mật. Mã độc trong build job có thể gửi source hoặc token ra ngoài nếu runner được phép kết nối Internet tùy ý. Provisioning runner cũng cần kết nối API quản trị, nhưng chỉ nên tới các endpoint cần thiết.

| Vùng | Egress cần thiết | Egress nên hạn chế |
|---|---|---|
| Build | Source control, dependency registry, artifact registry và dịch vụ kiểm tra được duyệt | Cloud management API, production database, secret manager production và endpoint tùy ý |
| Artifact verification | Registry, signature/attestation store, vulnerability database và policy service | Runtime data plane hoặc endpoint không liên quan |
| Provisioning | Cloud control plane, IaC state backend, secret broker và policy service được duyệt | Internet tùy ý, endpoint không liên quan và dữ liệu ứng dụng production |
| Runtime | Dependency mà ứng dụng cần theo network policy | Runner management, CI control plane hoặc secret của service khác |

Có thể dùng egress proxy, allowlist DNS/domain, private endpoint và network segmentation. Allowlist cần được duy trì vì registry/CDN có thể dùng nhiều hostname; nếu mở rộng quá rộng, lợi ích cô lập giảm. Theo dõi DNS và network flow giúp phát hiện runner gọi endpoint bất thường.

## 11. Không cho build code điều khiển provisioning workflow

Một nguy cơ thường gặp là pipeline gọi script từ repository để thực hiện provisioning. Nếu script đó có thể được sửa bởi pull request hoặc branch chưa bảo vệ, kẻ tấn công có thể thay đổi lệnh chạy trong context có credential.

Các quy tắc thiết kế:

- Provisioning workflow và policy nên được quản lý trong repository hoặc hệ thống được bảo vệ, với review riêng.
- Build job chỉ xuất artifact và metadata; không được gửi lệnh shell tùy ý sang provisioning runner.
- Provisioning API nhận tham số có schema như service ID, environment, profile và artifact digest.
- Module IaC được pin version/commit và lấy từ registry hoặc repository được kiểm soát.
- Không thực thi script post-build do artifact cung cấp với quyền cloud.
- Thay đổi workflow đặc quyền cần approval hoặc code owner review độc lập.
- Runner chỉ nhận job từ queue/identity đã được xác thực; không nhận payload qua endpoint công khai không kiểm soát.

Nếu ứng dụng cần mô tả tài nguyên, nên cung cấp manifest khai báo theo schema được công bố. Nền tảng kiểm tra manifest rồi ánh xạ sang module IaC chuẩn. Điều này hạn chế việc người dùng đưa một shell script tùy ý vào vùng có quyền quản trị.

## 12. Tách IaC plan khỏi IaC apply

Infrastructure as Code (IaC) có thể tạo tài nguyên và thay đổi quyền. Với Terraform/OpenTofu hoặc công cụ tương tự, cần phân biệt bước kiểm tra/plan và bước apply có tác động.

Plan vẫn có rủi ro: provider plugin, module, external data source hoặc provisioner có thể thực thi code, đọc file và gọi network. Vì vậy, không nên chạy IaC từ pull request không tin cậy với credential rộng. Plan cho PR có thể chạy trong sandbox không có credential hoặc với read-only identity rất giới hạn, tùy module và provider.

Apply cần chạy trên provisioning runner được bảo vệ, với:

- Module/provider đã pin và được kiểm tra nguồn.
- Source revision và plan được liên kết với review/approval.
- State backend được xác thực, mã hóa, locking và phân quyền riêng.
- Workload identity có quyền trong đúng account/project và resource scope.
- Policy check trên plan trước khi apply.
- Approval gắn với plan digest hoặc nội dung thay đổi đã xem.
- Audit và lưu execution record sau khi hoàn tất.

Không nên tạo plan ở một context rồi apply một plan khác sau khi mã hoặc biến đầu vào đã thay đổi. Nếu plan hết hạn hoặc desired state đổi, cần tạo plan mới và yêu cầu review lại theo policy.

## 13. Bảo vệ state backend và dữ liệu provisioning

IaC state có thể chứa resource identifiers, endpoint, thuộc tính cấu hình và trong một số trường hợp cả secret value. Do đó state backend cần được xem là dữ liệu nhạy cảm.

Các kiểm soát quan trọng:

- Phân vùng state theo project, service hoặc environment phù hợp.
- Mã hóa khi truyền và khi lưu.
- Bật versioning/backup và locking để tránh ghi đè đồng thời.
- Giới hạn quyền đọc state; không cấp cho build runner hoặc developer không cần quyền.
- Không in state hoặc output chứa secret vào log pipeline.
- Dùng backend role riêng cho provisioning identity.
- Kiểm tra retention và quy trình phục hồi state.

State không phải artifact bàn giao cho build job. Build job không cần biết resource state để tạo image. Nếu cần output như endpoint hoặc resource ID cho bước deploy, provisioning workflow nên trả về metadata tối thiểu qua một kênh có xác thực và phân quyền.

## 14. Bảo vệ approval và protected environment

Production provisioning hoặc deployment cần quy tắc phê duyệt độc lập theo mức rủi ro. Approval phải gắn với nội dung cụ thể: artifact digest, source revision, environment, IaC plan hoặc action parameters.

Các biện pháp:

- Chỉ protected branch/tag và workflow được phép khởi chạy production job.
- Tách người yêu cầu và người phê duyệt khi policy yêu cầu separation of duties.
- Yêu cầu approval cho environment hoặc resource tier nhạy cảm.
- Hiển thị diff/plan, artifact digest và phạm vi tác động trước khi duyệt.
- Hết hiệu lực approval nếu payload, plan hoặc target thay đổi.
- Revalidate authorization, policy và artifact trước khi thực thi.
- Ghi người duyệt, thời điểm, lý do và nội dung đã phê duyệt.

Không nên coi việc merge pull request là approval duy nhất cho mọi hành động production. Review mã nguồn và phê duyệt một thay đổi hạ tầng cụ thể là hai quyết định có thể cần những người và bằng chứng khác nhau.

## 15. Quản lý secret trong từng giai đoạn

Mỗi giai đoạn chỉ nên nhận secret cần thiết cho công việc đó:

| Giai đoạn | Secret/credential có thể cần | Điều không nên cấp |
|---|---|---|
| Build | Token đọc package registry hoặc source phụ trợ có scope hẹp | Cloud admin, production secret, deploy key rộng |
| Sign artifact | Quyền yêu cầu ký qua signing service hoặc identity ký giới hạn | Export private signing key vào workspace build |
| Provision | Workload identity ngắn hạn cho project/environment cụ thể | Access key dài hạn có quyền toàn account |
| Deploy | Token cập nhật đúng cluster/namespace/workload | Quyền quản trị cluster hoặc đọc mọi Kubernetes Secret |
| Runtime | Workload identity và secret reference của chính service | Credential build, deploy hoặc service khác |

Signing key nên được giữ trong HSM/KMS hoặc signing service; builder yêu cầu ký theo policy thay vì tải private key về runner. Secret không được truyền giữa các job qua artifact công khai hoặc log. Khi cần chia sẻ kết quả, dùng reference và quyền truy cập có thời hạn.

## 16. Ngăn nâng quyền qua artifact và build output

Artifact là đầu vào cho provisioning/deployment nhưng không nên được phép mang theo lệnh đặc quyền tùy ý. Cần phân biệt dữ liệu mô tả artifact với code có thể thực thi.

- Artifact digest xác định nội dung, không tự chứng minh nội dung đáng tin.
- Provenance xác định builder/source/parameters nhưng phải được xác minh chữ ký và policy.
- SBOM mô tả dependency, không thay thế scan hoặc review.
- Manifest triển khai cần schema, allowlist và policy; không cho phép tùy ý đặt privileged flag hoặc service account.
- Metadata từ build không được phép tự cấp quyền hoặc thay đổi target environment.
- Provisioning runner không chạy hook/script từ image để quyết định quyền cấp phát.

Nếu artifact chứa Helm chart, Kubernetes manifest hoặc Terraform module, cần kiểm tra nội dung trước khi áp dụng. Các trường như `hostPath`, privileged container, cluster-wide RBAC, public ingress hoặc IAM wildcard cần được policy đánh giá. Chữ ký hợp lệ không đồng nghĩa cấu hình an toàn.

## 17. Thiết kế pipeline nhiều giai đoạn với ranh giới rõ ràng

Một pipeline có thể chia thành các giai đoạn sau:

1. **Validate source:** kiểm tra format, policy repository và metadata; PR không tin cậy chạy trên runner không có secret.
2. **Build and test:** compile, test và package trong runner ephemeral.
3. **Scan and attest:** tạo SBOM, quét dependency/image, ký artifact và provenance qua service được kiểm soát.
4. **Publish:** đẩy artifact bất biến vào registry; ghi digest vào release record.
5. **Verify:** kiểm tra signature, provenance, source, scan result và policy.
6. **Plan/provision:** runner riêng tạo hoặc cập nhật hạ tầng theo manifest/IaC đã review.
7. **Approve:** yêu cầu approval theo environment và mức tác động.
8. **Deploy:** runner có deploy identity giới hạn triển khai đúng artifact digest.
9. **Verify runtime:** kiểm tra rollout, health gate và lưu kết quả.

Không nhất thiết mọi dự án đều cần chín stage tách biệt, nhưng các trust boundary và quyền tương ứng phải được bảo toàn. Có thể dùng một pipeline orchestration để điều phối nhiều runner, miễn là mỗi job có identity và execution environment riêng.

## 18. Ví dụ cấu hình pipeline minh họa

Ví dụ dưới đây mô tả ý tưởng tách job build khỏi job provisioning. Đây là YAML giả lập để minh họa ranh giới, không phải file có thể chạy trực tiếp trên một CI provider cụ thể.

```yaml
stages:
  - build
  - verify
  - provision
  - deploy

build_image:
  stage: build
  runner: untrusted-ephemeral
  permissions:
    source: read
    artifact_registry: write
    cloud: none
    production_secrets: none
  script:
    - ./ci/build-and-test.sh
    - ./ci/publish-image-by-digest.sh

verify_release:
  stage: verify
  runner: isolated-verification
  needs: [build_image]
  permissions:
    artifact_registry: read
    attestation: verify
    cloud: none
  script:
    - verify-digest-and-provenance
    - verify-sbom-and-policy

provision_production:
  stage: provision
  runner: protected-provisioner
  needs: [verify_release]
  environment: production
  identity: federated-production-provisioner
  permissions:
    resource_scope: project-commerce-production
    cloud: scoped-temporary
  approval: required
  script:
    - validate-reviewed-manifest
    - terraform-plan-and-policy-check
    - apply-approved-plan

deploy_production:
  stage: deploy
  runner: protected-deployer
  needs: [provision_production]
  environment: production
  identity: federated-orders-api-deployer
  permissions:
    workload_scope: orders-api-production
  script:
    - deploy-verified-artifact-digest
    - verify-rollout-and-health
```

Trong thiết kế thực tế, cần cấu hình điều kiện trigger để job provisioning không chạy từ fork hoặc pull request chưa tin cậy. `needs` chỉ biểu diễn quan hệ phụ thuộc trong pipeline; nó không tự tạo trust boundary. Runner, identity, permissions, protected environment và kiểm tra đầu vào mới thực thi ranh giới đó.

## 19. Xử lý pull request từ fork và nhánh chưa bảo vệ

Pull request từ fork có thể sửa workflow, build script hoặc dependency. Nếu pipeline chạy nội dung đó với secret hoặc runner đặc quyền, contributor có thể lấy credential mà không cần quyền trực tiếp vào repository gốc.

Với PR không tin cậy:

- Chỉ chạy job trên runner ephemeral thuộc vùng untrusted.
- Không cấp repository secret, deployment token hoặc cloud identity.
- Tắt quyền ghi vào registry release và cache dùng chung; nếu cần artifact tạm, dùng namespace riêng có TTL.
- Không chạy workflow đặc quyền theo nội dung do PR thay đổi.
- Không dùng kết quả PR để tự động triển khai production.
- Chỉ promote sau khi thay đổi được review/merge theo branch protection và build lại hoặc xác minh lại từ revision tin cậy.

Một số CI provider có cơ chế workflow event khác nhau, ví dụ workflow được định nghĩa từ branch gốc nhưng chạy trên mã PR. Cần đọc semantics của provider và kiểm tra chính xác workflow file nào được dùng, token có quyền gì và secret có được cung cấp không. Không dựa vào tên event hoặc UI label để suy đoán mức tin cậy.

## 20. Quản lý quyền và thay đổi workflow đặc quyền

Workflow có quyền provisioning là một phần của control plane. Người có quyền sửa workflow, runner labels, environment protection hoặc federation trust policy có thể gián tiếp cấp quyền tạo tài nguyên.

Các kiểm soát nên gồm:

- Code owner review cho workflow, IaC module và policy đặc quyền.
- Branch protection và bắt buộc review độc lập.
- Tách quyền quản trị runner khỏi quyền contributor sửa ứng dụng.
- Chỉ cho phép runner đặc quyền nhận job từ repository/project được allowlist.
- Không cho người dùng tự gắn label runner đặc quyền vào job tùy ý.
- Theo dõi thay đổi trust policy, environment protection và secret permission.
- Kiểm tra định kỳ danh sách workflow được phép dùng production identity.

Một workflow được review hôm nay có thể bị thay đổi sau này. Vì vậy, provisioning identity nên ràng buộc với workflow/ref hoặc workload identity cụ thể nếu nền tảng hỗ trợ, đồng thời kiểm tra thay đổi workflow qua quy trình quản trị.

## 21. Audit và truy vết từ source đến tài nguyên

Khi một tài nguyên được tạo hoặc thay đổi, cần truy ngược được source revision, artifact, pipeline, provisioning identity, người phê duyệt và plan đã áp dụng.

Execution record nên lưu:

- Repository, commit SHA, branch/tag và pull request liên quan.
- Pipeline run ID, workflow revision và builder identity.
- Artifact digest, signature/attestation reference và SBOM reference.
- Provisioning request ID, service ID, environment và resource scope.
- Workload identity, token subject/audience ở dạng metadata an toàn, không lưu token.
- IaC module/provider version, plan digest và state backend reference.
- Approval ID, requester, approver, thời điểm và nội dung đã duyệt.
- Resource IDs được tạo/thay đổi, kết quả và correlation ID.
- Deployer identity, release ID và health verification sau triển khai.

Không ghi secret value, private key hoặc bearer token vào audit. Dữ liệu audit cần chống sửa đổi, phân quyền và được chuyển tới hệ thống lưu trữ tập trung theo retention policy. Liên kết source-to-resource giúp điều tra khi phát hiện artifact độc hại hoặc credential bị lạm dụng.

## 22. Dọn dẹp và thu hồi sau khi job kết thúc

Runner tạm thời và credential ngắn hạn vẫn có thể để lại dữ liệu nếu cleanup không đầy đủ. Sau mỗi job cần:

- Thu hồi hoặc để hết hạn workload token theo TTL ngắn.
- Hủy VM/container và workspace.
- Xóa file tạm có thể chứa secret hoặc dữ liệu source.
- Thu hồi dynamic credential/lease được cấp cho job.
- Xóa artifact tạm hoặc cache theo retention policy.
- Đóng network access và ephemeral resource không còn cần.
- Ghi trạng thái cleanup; cảnh báo nếu cleanup thất bại.

Không nên coi việc job kết thúc là bằng chứng mọi credential đã bị thu hồi. Cần theo dõi lease, token TTL và tài nguyên tạm còn tồn tại. Với provisioning job thất bại một phần, cleanup phải kiểm tra resource đã tạo để tránh rò rỉ hoặc xóa nhầm tài nguyên đang được sử dụng.

## 23. Xử lý sự cố khi ranh giới bị vi phạm

Nếu phát hiện build runner có credential provisioning hoặc provisioning runner thực thi mã không được review, cần coi đó là sự cố bảo mật tiềm tàng.

Quy trình phản ứng có thể gồm:

1. Dừng job và cô lập runner/worker liên quan.
2. Thu hồi token, session và credential có thể đã bị truy cập.
3. Xác định job, repository, source revision, artifact và resource scope bị ảnh hưởng.
4. Kiểm tra network flow, runner logs, audit cloud và secret manager access.
5. Đánh giá artifact được tạo trong thời gian nghi ngờ; quarantine hoặc revoke signature nếu cần.
6. Xác minh tài nguyên, IAM, network policy và workload có bị thay đổi trái phép không.
7. Tạo lại runner từ image sạch và khôi phục trust policy sau khi xử lý nguyên nhân.
8. Xoay vòng credential bị ảnh hưởng, cập nhật incident và thực hiện post-incident review.

Không nên chỉ xóa workspace hoặc restart runner rồi tiếp tục pipeline. Cần xác định credential nào có thể bị lộ và tài nguyên nào có thể đã bị thay đổi.

## 24. Đo lường hiệu quả cô lập build và provisioning

Một số chỉ số có thể giúp đánh giá mức độ tách biệt và khả năng kiểm soát:

- Tỷ lệ build job chạy trên runner ephemeral và không có quyền cloud.
- Số build job nhận secret hoặc token vượt ngoài danh sách cho phép.
- Tỷ lệ provisioning job dùng workload identity ngắn hạn.
- Tỷ lệ deploy chỉ dùng artifact digest đã xác minh provenance.
- Tỷ lệ production job gắn với protected workflow/ref và approval hợp lệ.
- Số lần runner đặc quyền nhận job từ source không tin cậy.
- Số credential hoặc resource tạm không được cleanup đúng hạn.
- Số lần policy chặn artifact, workflow hoặc plan không hợp lệ.
- Thời gian truy vết từ resource ID về release, artifact và source revision.
- Số sự cố do cache poisoning, secret exposure hoặc quyền runner quá rộng.

Không nên tối ưu tốc độ pipeline bằng cách tái sử dụng runner đặc quyền cho mọi job nếu điều đó làm mất ranh giới tin cậy. Thời gian build có thể cải thiện bằng cache an toàn, image chuẩn và parallelism trong vùng build; không cần cấp thêm quyền provisioning.

## 25. Ví dụ: build image và cấp database cho một dịch vụ

Nhóm `team-commerce` cập nhật `orders-api`. Pull request chạy trên build runner ephemeral, không có cloud credential và không thể truy cập secret production. Runner lấy dependency từ registry bằng token chỉ đọc, chạy test, build image và publish image theo digest. Một job verification độc lập kiểm tra signature, provenance, SBOM và kết quả scan.

Sau khi thay đổi được merge vào protected branch, release workflow chọn artifact digest đã xác minh. Provisioning runner nhận OIDC token có subject ràng buộc với repository, workflow và production environment. Nó đọc manifest database đã review, kiểm tra policy và tạo plan. Plan được hiển thị để approver xem; sau approval, runner áp dụng đúng plan trong project production được giới hạn.

Provisioning workflow trả resource reference và endpoint metadata cho deployment workflow. Deployer dùng identity riêng để cập nhật đúng workload `orders-api`, trỏ tới image digest đã xác minh. Sau rollout, hệ thống chạy health check và ghi release record liên kết commit, artifact, plan, resource ID, approval và kết quả.

Nếu build runner bị xâm nhập, nó không có credential để tạo database hoặc sửa IAM. Nếu provisioning workflow bị gọi từ một pull request không tin cậy, trust policy và protected environment từ chối cấp token. Nếu artifact digest không khớp provenance, verification dừng trước khi provisioning/deployment bắt đầu.

## 26. Mẫu rà soát ranh giới tin cậy

Trước khi đưa pipeline vào sử dụng, nhóm nền tảng và nhóm ứng dụng có thể rà soát:

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Source trust | PR/fork/branch nào được xem là chưa tin cậy? |
| Runner | Build và provisioning có execution environment riêng, ephemeral và sạch không? |
| Isolation | Mã không tin cậy có thể truy cập host, Docker socket hoặc workspace job khác không? |
| Identity | Build, artifact publish, provision, deploy và runtime dùng identity nào? |
| Credentials | Job có nhận đúng credential tối thiểu, TTL và audience không? |
| Network | Egress của từng runner có được giới hạn theo nhiệm vụ không? |
| Artifact handoff | Digest, provenance, SBOM và signature được xác minh thế nào? |
| Cache | Cache có phân vùng theo trust domain và chống poisoning không? |
| IaC | Module/provider được pin; plan và apply có được tách và review không? |
| State | State backend được mã hóa, khóa và phân quyền thế nào? |
| Approval | Approval gắn với artifact, plan, resource và environment cụ thể không? |
| Workflow governance | Ai được sửa workflow đặc quyền, runner config và federation policy? |
| Audit | Có thể truy vết từ source revision đến tài nguyên đã tạo không? |
| Cleanup | Token, lease, workspace, runner và tài nguyên tạm được thu hồi ra sao? |
| Incident response | Có thể cô lập runner, revoke credential và quarantine artifact không? |

Cô lập tác vụ build và tác vụ có quyền tạo tài nguyên giúp giảm khả năng mã nguồn hoặc dependency không tin cậy chiếm được quyền quản trị môi trường. Khi runner, identity, credential, network và artifact handoff được phân tách rõ, IDP có thể tự động hóa toàn bộ đường đi từ source đến runtime mà vẫn kiểm soát được quyền, nguồn gốc artifact và phạm vi tác động của mỗi job.
