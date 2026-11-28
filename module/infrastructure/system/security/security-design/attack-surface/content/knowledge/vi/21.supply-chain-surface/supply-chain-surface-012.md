# Typosquatting

Typosquatting là hành vi đăng ký hoặc phát hành tên miền, package, repository, artifact hay tài khoản có tên gần giống một tên hợp pháp để khiến người dùng hoặc hệ thống chọn nhầm. Trong software supply chain, attacker có thể đặt một package tên gần giống dependency phổ biến, tạo repository giống dự án chính thức, đăng ký domain giả mạo trang tải công cụ hoặc phát hành container image có tên dễ nhầm với image được tin cậy. Khi developer gõ sai tên, copy nhầm lệnh cài đặt hoặc resolver chọn sai nguồn, mã của attacker có thể được tải và thực thi trong môi trường phát triển hoặc build.

Typosquatting khai thác sự tương đồng về tên và thói quen lựa chọn, không nhất thiết phải xâm nhập package hợp pháp. Nó có thể xuất hiện ở package registry, domain, Git repository, container registry, CI action, plugin, extension, IaC module và tài liệu hướng dẫn. Một package giả có thể chứa mã độc ngay từ đầu, hoặc ban đầu trông vô hại rồi được cập nhật sau khi có người sử dụng.

Mục tiêu là giảm khả năng chọn nhầm, xác minh danh tính và nguồn phát hành, kiểm soát registry/namespace, phát hiện tên lookalike, bảo vệ credential và xử lý nhanh dependency đáng ngờ. Inventory cần liên kết tên canonical, namespace, registry/domain chính thức, owner, maintainer, consumer, version, integrity, provenance và bằng chứng xác minh.

## 1. Typosquatting là gì?

Typosquatting là kỹ thuật tạo một định danh gần giống định danh hợp pháp để thu hút traffic hoặc lượt cài đặt bị nhầm. Sai khác có thể rất nhỏ: thiếu/thừa ký tự, đảo vị trí, thay chữ bằng số, thêm dấu gạch, đổi hậu tố, thêm từ quen thuộc hoặc dùng ký tự Unicode nhìn giống nhau.

Trong supply chain, định danh bị nhắm đến có thể là:

- Tên package hoặc module trên registry.
- Tên organization, scope hoặc namespace.
- Domain tải tool, tài liệu hoặc package.
- Git repository, release page hoặc tài khoản maintainer.
- Container image, Helm chart hoặc artifact.
- CI action, build plugin, IDE extension hoặc editor package.
- Terraform/provider module, script hoặc binary.

Điểm nguy hiểm là package giả có thể được cài bằng một lệnh hợp lệ về mặt cú pháp. Build tool không thể biết người dùng định cài package chính thức hay tên gần giống nếu cấu hình không xác minh nguồn và danh tính.

## 2. Typosquatting trong supply-chain attack surface

Typosquatting tạo một điểm vào ở bước chọn dependency hoặc tải công cụ:

| Bề mặt | Ví dụ tình huống | Tác động có thể xảy ra |
|---|---|---|
| Package registry | Tên package gần giống thư viện phổ biến | Mã độc chạy trong install/build |
| Scope/namespace | Tên organization hoặc scope gần giống | Dependency lấy từ publisher giả |
| Domain | Trang tải tool có typo nhỏ | Developer tải binary giả |
| Git repository | Repository clone tên gần giống upstream | Clone/fork nhầm mã nguồn |
| Container registry | Image name/tag gần giống image chuẩn | Runtime chạy image giả |
| CI action/plugin | Action hoặc extension tên gần giống | Code chạy với token của workflow |
| IaC module | Module có tên gần giống module được review | Triển khai resource hoặc policy độc hại |
| Documentation/command | Lệnh cài đặt trong hướng dẫn giả | Developer tự thêm dependency độc hại |

Một dependency có thể đi từ typo trong tài liệu đến package manifest, lockfile, CI build, artifact và production. Vì vậy, cần theo dõi cả thời điểm lựa chọn ban đầu lẫn các lần cập nhật sau đó.

## 3. Phân biệt typosquatting với các kỹ thuật liên quan

Các kỹ thuật có thể kết hợp nhưng không đồng nghĩa:

| Kỹ thuật | Cách hoạt động | Điểm khác biệt chính |
|---|---|---|
| Typosquatting | Tên gần giống tên hợp pháp | Dựa vào lỗi gõ hoặc nhận diện nhầm |
| Combosquatting | Ghép tên thương hiệu/package với từ bổ sung | Tên có thể đúng chính tả nhưng tạo liên tưởng giả |
| Homograph attack | Dùng ký tự giống hình dạng, có thể từ Unicode | Khác biệt nằm ở ký tự nhìn giống nhau |
| Dependency confusion | Làm resolver chọn package từ nguồn không dự kiến, thường do xung đột tên/version | Không cần tên sai chính tả |
| Brandjacking | Mạo danh thương hiệu, tổ chức hoặc maintainer | Có thể dùng tên, logo, domain hoặc tài khoản |
| Repo/package takeover | Chiếm quyền tài khoản hoặc namespace hợp pháp | Dùng định danh thật nhưng quyền phát hành bị chiếm |

Phân biệt giúp chọn biện pháp đúng. Namespace allowlist và registry precedence giúp giảm dependency confusion; xác minh publisher, tên canonical và domain giúp giảm typosquatting; MFA và quyền publish giúp giảm takeover. Một incident có thể chứa nhiều kỹ thuật cùng lúc.

## 4. Các dạng biến đổi tên thường gặp

Tên giả có thể được tạo bằng nhiều kiểu biến đổi:

- **Omission:** bỏ một ký tự.
- **Insertion:** thêm một ký tự.
- **Substitution:** thay một ký tự bằng ký tự gần giống.
- **Transposition:** đảo vị trí hai ký tự liền kề.
- **Duplication:** lặp một ký tự.
- **Separator variation:** thêm/bỏ dấu gạch ngang, gạch dưới hoặc dấu chấm.
- **Prefix/suffix variation:** thêm từ như `official`, `secure`, `dev`, `cli` hoặc `api`.
- **Homoglyph:** dùng ký tự Unicode có hình dạng gần giống chữ Latin.
- **TLD variation:** dùng hậu tố domain khác nhưng tạo cảm giác liên quan.

Không phải mọi biến thể đều độc hại. Một dự án có thể hợp pháp dùng tên khác nhau giữa package và repository; hệ sinh thái cũng có quy tắc chuẩn hóa riêng. Cần kết hợp độ tương đồng tên với publisher, nguồn, thời điểm, hành vi và quan hệ ownership.

## 5. Package typosquatting

Package typosquatting thường nhắm vào dependency có tên phổ biến hoặc package nội bộ mà tên chưa được đăng ký trên public registry. Attacker tạo package gần giống rồi chờ developer hoặc resolver chọn nhầm.

Rà soát:

- Tên dependency có khớp chính xác với package được phê duyệt không?
- Package có nằm trong namespace/scope chính thức không?
- Publisher và maintainer có liên hệ được với dự án gốc không?
- Repository/source URL có khớp với upstream?
- Release history, version và thời điểm phát hành có hợp lý không?
- Package có lifecycle script, binary hoặc network behavior bất thường không?
- Package có yêu cầu quyền hoặc dependency ngoài dự kiến không?
- Có package tương tự xuất hiện đột ngột với lượt tải tăng nhanh không?

Không cài thử package đáng ngờ trên máy developer hoặc runner có credential. Phân tích trong sandbox không có secret và network bị giới hạn.

## 6. Domain typosquatting và trang tải công cụ

Domain giả có thể mạo danh trang chủ, documentation, package registry, source hosting hoặc trang tải binary. Developer có thể copy lệnh cài đặt từ trang đó, đăng nhập bằng tài khoản công ty hoặc tải file được ký bằng certificate hợp lệ của domain giả.

Kiểm soát:

- Duy trì danh sách domain chính thức cho toolchain và registry.
- Bookmark hoặc dùng portal nội bộ thay vì tìm kiếm lại mỗi lần.
- Kiểm tra hostname đầy đủ, không chỉ logo và giao diện.
- Xác minh checksum/chữ ký binary qua kênh độc lập.
- Theo dõi domain lookalike và certificate mới của domain gần giống.
- Bảo vệ domain chính thức bằng MFA, registrar lock và DNS change control.
- Dùng DNS filtering hoặc secure web gateway theo policy.
- Cảnh báo khi browser/CI truy cập domain mới trong luồng tải tool.

HTTPS chỉ xác nhận kết nối đến domain được nêu trong certificate; nó không chứng minh domain đó thuộc nhà cung cấp chính thức mà tổ chức định truy cập.

## 7. Unicode homoglyph và canonicalization

Một số ký tự Unicode có hình dạng gần giống chữ Latin. Ví dụ, chữ Latin `a` và một số ký tự từ bảng chữ cái khác có thể trông gần như nhau trong font thông thường. Domain quốc tế hóa được biểu diễn qua IDNA/Punycode; package registry có quy tắc chấp nhận và chuẩn hóa tên riêng.

Rà soát:

- Hiển thị cả tên gốc và dạng canonical/ASCII khi phù hợp.
- Kiểm tra code point, script mixing và ký tự confusable.
- Chuẩn hóa Unicode theo quy tắc của registry trước khi so sánh.
- Không tự áp dụng một thuật toán normalization chung cho mọi package ecosystem.
- Cảnh báo tên trộn nhiều writing system bất thường.
- Với domain, kiểm tra hostname ASCII/Punycode và certificate subject/SAN.
- Giữ nguyên tên package canonical trong manifest và lockfile.

Không tự động chặn mọi tên có Unicode hoặc ký tự ngoài ASCII; nhiều hệ sinh thái hỗ trợ hợp pháp. Dùng policy theo registry, namespace và loại tài sản.

## 8. Package name normalization theo hệ sinh thái

Mỗi registry có quy tắc tên riêng. Có hệ sinh thái không phân biệt chữ hoa/thường; có nơi chuẩn hóa dấu chấm, gạch dưới hoặc gạch ngang; có nơi hỗ trợ scope hoặc namespace.

Biện pháp:

- Tra cứu canonical name theo API/tài liệu của registry cụ thể.
- So sánh tên sau khi áp dụng đúng quy tắc normalization của ecosystem.
- Giữ nguyên exact package identifier trong manifest và lockfile.
- Tránh tạo alias nội bộ khác nhau chỉ vì khác dấu phân cách.
- Kiểm tra scope và registry source cùng lúc với tên.
- Không dùng phép so sánh string đơn giản để kết luận hai package là một.

Ví dụ, một số registry Python chuẩn hóa tên package bằng cách coi chuỗi dấu gạch ngang, gạch dưới và dấu chấm như nhau trong canonical project name. Quy tắc này không được áp dụng máy móc cho npm, NuGet, Cargo hoặc registry khác.

## 9. Typosquatting nhắm vào package nội bộ

Tên package nội bộ có thể dễ bị nhầm nếu tên ngắn, thiếu namespace hoặc chỉ tồn tại trong private registry. Attacker có thể đăng ký tên tương tự trên public registry hoặc lợi dụng cấu hình resolver không rõ precedence.

Kiểm soát:

- Dùng scope/namespace thuộc organization cho package nội bộ.
- Bảo vệ namespace trên public registry nếu có thể đăng ký.
- Khai báo registry riêng cho scope nội bộ.
- Không fallback âm thầm từ private registry sang public registry.
- Dùng package allowlist cho build production.
- Theo dõi tên gần giống package nội bộ có mặt trên registry công khai.
- Review dependency mới và package name trong pull request.
- Duy trì catalog canonical name, owner và registry source.

Không chỉ dựa vào tiền tố tên như internal- nếu resolver vẫn có thể lấy package từ public registry. Ranh giới nguồn phải được thực thi bằng cấu hình registry và policy.

## 10. Repository, organization và maintainer impersonation

Attacker có thể tạo repository hoặc tài khoản maintainer có tên gần giống dự án chính thức, sau đó phát hành release, issue hoặc hướng dẫn cài đặt giả. Một repository có nhiều star hoặc fork không tự chứng minh ownership.

Rà soát:

- Repository URL có nằm trong danh mục nguồn chính thức không?
- Organization owner có khớp với website và package metadata không?
- Release có chữ ký/provenance hoặc xác nhận từ maintainer đã biết không?
- Repository có lịch sử commit và release hợp lý không?
- Maintainer mới có xuất hiện đột ngột không?
- README có lệnh cài đặt hoặc link tải chuyển sang domain lạ không?
- Repository có đổi tên, transfer hoặc đổi owner gần đây không?

Xác minh qua nhiều kênh độc lập như website chính thức, package metadata, source hosting organization và release attestation. Không dùng duy nhất README của repository đang bị nghi ngờ để xác nhận chính nó.

## 11. Container image, Helm chart và artifact name

Container image và chart có thể được chọn bằng tên dễ nhầm với image chính thức. Tag có thể thay đổi theo thời gian; namespace registry quan trọng không kém image name.

Kiểm soát:

- Dùng registry hostname và namespace đầy đủ.
- Pin image bằng digest thay vì chỉ tag mutable.
- Duy trì allowlist registry/repository cho workload production.
- Verify signature và provenance theo trust policy.
- Kiểm tra publisher, source repository và build identity.
- Hạn chế pull từ namespace public khi có bản mirror nội bộ được phê duyệt.
- Kiểm tra chart dependency và image reference trong manifest.
- Ghi audit cho image pull, chart update và registry change.

Không giả định image có tên giống upstream là image do upstream phát hành. Namespace, digest, signature và provenance mới là bằng chứng cần kiểm tra.

## 12. CI action, plugin và extension typosquatting

Workflow CI có thể gọi action, plugin hoặc extension theo tên. Một tên gần giống action phổ biến có thể khiến workflow chạy code bên ngoài với token và quyền runner.

Rà soát:

- Action/plugin source có phải organization/repository chính thức không?
- Có pin theo commit SHA bất biến hoặc version đã xác minh không?
- Marketplace publisher và source repository có khớp không?
- Plugin có quyền truy cập token, workspace, network hoặc artifact nào?
- Có action cùng tên gần giống được tạo gần đây không?
- Workflow có dùng short name mơ hồ thay vì fully qualified source không?
- Có policy review thay đổi workflow dependency không?

Ưu tiên source fully qualified và immutable reference khi nền tảng hỗ trợ. Không cấp token write hoặc secret rộng cho job chỉ vì action có tên quen thuộc.

## 13. IaC module, provider và script tải về

Infrastructure-as-code module, provider, chart và script cài đặt có thể tạo hoặc thay đổi cloud resource. Tên gần giống module chính thức có thể khiến người vận hành triển khai sai resource hoặc policy.

Kiểm soát:

- Dùng registry/provider source đầy đủ và version constraint rõ ràng.
- Pin provider/module version và verify checksum/signature nếu có.
- Review source, maintainer, resource behavior và permission.
- Kiểm tra module mới có thay đổi IAM, network, storage hoặc public exposure không.
- Không chạy install script từ domain chưa xác minh.
- Dùng private module registry hoặc mirror được kiểm soát.
- Review lockfile và provider checksum.
- Tách plan/review khỏi apply có quyền production.

Không đánh giá module chỉ bằng README và ví dụ. Đọc resource/data source thực tế, output và dependency để hiểu tác động.

## 14. Cách attacker biến tên giả thành thực thi mã

Một chuỗi tấn công thường có các bước:

1. Chọn một package, domain, action hoặc image có nhiều người sử dụng.
2. Đăng ký định danh gần giống hoặc chiếm một namespace ít được bảo vệ.
3. Phát hành nội dung trông hợp lệ và tối ưu metadata để được tìm thấy.
4. Chờ developer gõ sai, copy nhầm lệnh hoặc resolver chọn nguồn ngoài ý muốn.
5. Mã cài đặt/build chạy trong context của người dùng hoặc CI.
6. Thu thập credential, sửa output, cài persistence hoặc thay đổi artifact.
7. Phát tán kết quả qua package, image hoặc release tiếp theo.

Không phải package typosquat nào cũng chứa malware ngay từ phiên bản đầu. Một số có thể đợi đủ lượt tải, thay maintainer hoặc cập nhật sau khi tạo được niềm tin.

## 15. Dấu hiệu nhận diện package hoặc artifact đáng ngờ

Các tín hiệu cần xem xét:

- Tên có độ tương đồng cao với dependency quan trọng nhưng publisher khác.
- Package mới được tạo ngay trước khi có lượt tải bất thường.
- Maintainer/repository URL không liên hệ được với dự án gốc.
- Release history rất ít, nhảy version bất thường hoặc thay đổi lớn không giải thích.
- Install script, binary hoặc network destination không liên quan chức năng.
- Source code bị obfuscate hoặc chứa payload không giải thích được.
- Dependency tree kéo thêm package không cần thiết.
- Package metadata sao chép mô tả/logo của dự án khác.
- Release xuất hiện ngoài lịch hoặc kênh phát hành thông thường.
- Integrity hash, signature hoặc provenance không có/không khớp.

Không dùng một tín hiệu riêng lẻ làm kết luận. Package mới có thể hợp pháp; maintainer ít hoạt động không tự động là độc hại. Kết hợp tên, ownership, code, hành vi và provenance.

## 16. Phân tích mức độ tương đồng tên

Tổ chức có thể dùng công cụ phát hiện lookalike để so sánh tên package/domain/repository với danh mục tài sản quan trọng.

Phương pháp:

- Exact match sau canonicalization theo ecosystem.
- Edit distance hoặc Damerau-Levenshtein để phát hiện thêm/bớt/đảo ký tự.
- Token similarity để phát hiện prefix/suffix hoặc combosquatting.
- Unicode confusable detection và script-mixing analysis.
- Domain/TLD similarity và Punycode inspection.
- Namespace/owner relationship và registry source.

Đặt ngưỡng cảnh báo theo mức độ quan trọng của package và độ phổ biến của tên. Một tên ngắn có thể có nhiều kết quả tương đồng hợp pháp; cần triage bằng publisher và nguồn thay vì tự động block mọi candidate.

## 17. Developer workflow và lỗi chọn nhầm

Typosquatting thường đi qua hành vi thường ngày: tìm kiếm package, copy lệnh cài đặt, đọc blog, mở issue hoặc chọn action trong marketplace.

Giảm lỗi:

- Duy trì catalog dependency và lệnh cài đặt được phê duyệt.
- Dùng template project có registry/scope đã cấu hình.
- Dùng autocomplete từ catalog nội bộ thay cho tìm kiếm web không kiểm soát.
- Hiển thị publisher, namespace và source rõ trong công cụ developer.
- Review dependency name cùng source URL trong pull request.
- Hướng dẫn kiểm tra package trước lần cài đầu tiên.
- Tự động cảnh báo khi package mới có tên gần giống package quan trọng.
- Không copy lệnh từ comment, issue hoặc gist chưa xác minh.

Giảm thao tác thủ công và làm nguồn chính thức dễ chọn hơn sẽ giảm khả năng người dùng phải nhớ chính xác mọi chi tiết tên.

## 18. Package allowlist và dependency policy

Allowlist giới hạn package được sử dụng trong build hoặc runtime. Có thể áp dụng theo namespace, registry, publisher, package name, version hoặc digest.

Thiết kế:

- Xác định package được phê duyệt cho production build.
- Dùng exact package name và registry source.
- Yêu cầu review cho dependency mới hoặc đổi namespace.
- Áp dụng allowlist cho package nhạy cảm và toolchain.
- Kiểm tra dependency graph, bao gồm transitive dependencies.
- Có exception với owner, lý do và expiry.
- Tự động kiểm tra manifest/lockfile trong CI.
- Quản lý allowlist theo ứng dụng và trust boundary.

Allowlist cần có cơ chế cập nhật và xử lý emergency. Một danh sách cũ không được duy trì có thể chặn bản vá bảo mật hoặc tạo ngoại lệ thủ công không kiểm soát.

## 19. Registry configuration và source precedence

Package manager có thể đọc nhiều registry hoặc repository. Nếu thứ tự ưu tiên không rõ, cùng một package name có thể được lấy từ nguồn ngoài dự kiến.

Rà soát:

- Registry mặc định và registry theo scope là gì?
- Private package có thể fallback sang public registry không?
- Git URL/archive URL có được phép không?
- Resolver có xác minh TLS và integrity không?
- Credential registry có scope read-only không?
- Ai có thể thay cấu hình registry hoặc mirror?
- Build runner có thể truy cập registry trực tiếp ngoài proxy không?

Ví dụ cấu hình scope cho npm có thể chỉ định package nội bộ dùng registry riêng:

```ini
@example-org:registry=https://packages.example.invalid/npm/
always-auth=true
```

Đây chỉ là ví dụ minh họa. Tên scope, registry URL, authentication và cấu hình package manager cần được thay bằng giá trị tổ chức đã xác minh. Không đưa token thật vào file cấu hình được commit.

## 20. Namespace ownership và phòng ngừa đăng ký nhầm

Tổ chức nên chủ động bảo vệ tên package, scope, domain, repository organization và artifact namespace quan trọng.

Biện pháp:

- Đăng ký/bảo vệ namespace chính thức trên registry cần dùng.
- Bật MFA và giới hạn quyền owner/publisher.
- Dùng nhiều maintainer được xác minh nhưng tránh quyền publish quá rộng.
- Bảo vệ domain bằng registrar lock, MFA và DNS change approval.
- Theo dõi thay đổi owner, maintainer và organization transfer.
- Đăng ký các package name nội bộ quan trọng khi policy cho phép.
- Thiết lập contact và quy trình xử lý abuse với registry/provider.
- Lưu bằng chứng ownership và danh sách kênh phát hành chính thức.

Không đăng ký hàng loạt tên gần giống chỉ để giữ chỗ nếu điều khoản registry hoặc chính sách pháp lý không cho phép. Tập trung bảo vệ namespace thực sự cần thiết và có owner.

## 21. Publisher identity và release trust

Publisher identity giúp xác định ai có quyền phát hành package hoặc artifact. Chỉ nhìn tên maintainer không đủ; cần kiểm tra quyền, nguồn xác thực và bằng chứng phát hành.

Kiểm soát:

- Dùng organization-owned publisher account.
- Bật MFA và phishing-resistant authentication khi hỗ trợ.
- Dùng trusted publishing/OIDC thay cho long-lived publish token khi phù hợp.
- Giới hạn quyền publish theo package/namespace.
- Review maintainer addition/removal và ownership transfer.
- Verify package signature hoặc provenance từ publisher identity được tin cậy.
- Theo dõi release bất thường và cảnh báo khi quyền publish thay đổi.
- Có quy trình revoke publisher token và quarantine release.

Trusted publishing giảm rủi ro token lâu dài nhưng không tự bảo đảm workflow an toàn. Cần bảo vệ workflow identity, branch protection và build provenance.

## 22. Lockfile, version pinning và integrity verification

Sau khi chọn package đúng, lockfile và integrity metadata giúp giữ nguyên dependency đã được review. Chúng cũng giúp phát hiện khi package name, source hoặc version thay đổi.

Thực hành:

- Commit lockfile và review mọi thay đổi.
- Pin exact version cho dependency nhạy cảm khi phù hợp.
- Kiểm tra registry/source được ghi trong lockfile nếu ecosystem hỗ trợ.
- Xác minh checksum/integrity hash và chữ ký.
- Không xóa lockfile để “sửa nhanh” lỗi dependency.
- Không chấp nhận package chỉ vì tên khớp nếu publisher/source không khớp.
- Rebuild từ cache/registry đã xác minh khi điều tra.

Lockfile không bảo vệ khỏi package độc hại đã được chọn và lock. Nó làm dependency selection có thể review và phát hiện thay đổi, nhưng trust assessment vẫn cần thiết.

## 23. Domain protection, DNS và certificate monitoring

Domain lookalike có thể được dùng để host binary, documentation, registry proxy hoặc login giả. Bảo vệ domain chính thức và phát hiện domain giả là hai phần bổ trợ.

Biện pháp:

- Duy trì danh mục domain chính thức và subdomain.
- Bật MFA/lock tại registrar và phân quyền DNS.
- Dùng DNSSEC khi phù hợp với kiến trúc.
- Bật certificate transparency monitoring cho domain lookalike.
- Theo dõi typo variant có rủi ro cao theo brand/package name.
- Dùng DNS/web filtering cho endpoint tải công cụ.
- Xác minh hostname đầy đủ trong browser và automation.
- Có quy trình report/takedown với registrar, hosting provider và registry.

Certificate hợp lệ trên domain lookalike không làm domain đó trở thành nguồn chính thức. Cần xác minh ownership qua nguồn độc lập.

## 24. Phát hiện trong source repository và CI

CI có thể kiểm tra package manifest, lockfile, workflow, image reference và IaC module trước khi build.

Các kiểm tra phù hợp:

- So sánh dependency mới với catalog canonical package.
- Cảnh báo tên gần giống dependency trọng yếu.
- Kiểm tra publisher, registry và source URL.
- Phát hiện package mới không có lockfile hoặc integrity metadata.
- Kiểm tra CI action/plugin có source fully qualified và version pin.
- Kiểm tra container image có registry/namespace/digest rõ.
- Chặn dependency từ registry không được phép.
- Lưu kết quả review cùng commit/build evidence.

Đặt cảnh báo theo mức độ rủi ro. Với package mới hoặc tên tương tự một dependency trọng yếu, có thể yêu cầu human review trước khi merge.

## 25. Runtime và endpoint monitoring

Typosquatting có thể chỉ bị phát hiện sau khi package được cài hoặc code bắt đầu chạy. Theo dõi hành vi runtime giúp phát hiện package đã lọt qua bước review.

Tín hiệu:

- Process mới hoặc child process bất thường sau install/build.
- Kết nối outbound đến domain/IP chưa từng thấy.
- Đọc environment variable hoặc file credential không phù hợp chức năng.
- Truy cập keychain, SSH directory hoặc cloud metadata bất thường.
- Thay đổi startup script, shell profile hoặc scheduled task.
- Tạo file binary hoặc executable ngoài output dự kiến.
- DNS query đến domain lookalike.
- Package gửi telemetry hoặc dữ liệu ra ngoài không có trong tài liệu.

Không phải mọi network call hoặc process con đều độc hại. Baseline theo tool/job và điều tra theo package, thời điểm cài, identity và destination.

## 26. Quản lý false positive và triage

Tên gần giống có thể là sản phẩm độc lập hợp pháp, fork chính thức hoặc package compatibility. Hệ thống phát hiện cần hỗ trợ analyst phân biệt.

Triage:

1. Xác định package/domain/repository bị cảnh báo và tên canonical gần nhất.
2. Kiểm tra registry, owner, maintainer và source repository.
3. So sánh lịch sử phát hành và quan hệ với dự án gốc.
4. Kiểm tra code, script, binary, network behavior và dependency graph trong sandbox.
5. Xác minh signature, provenance và integrity.
6. Xác định package có được cài trong repository/build nào không.
7. Ghi kết luận, confidence, evidence và owner xử lý.

Không kết luận chỉ dựa trên edit distance hoặc tuổi package. Kết hợp nguồn, hành vi và bằng chứng phát hành để giảm false positive.

## 27. Ứng phó khi phát hiện dependency typosquat

Khi package hoặc artifact bị nghi ngờ đã được chọn nhầm, cần ngăn tiếp tục cài đặt và xác định build/host bị ảnh hưởng.

Quy trình:

1. Xác định package name, registry, version, digest, publisher và thời điểm phát hiện.
2. Ngừng thêm dependency và chặn version/namespace trong registry proxy hoặc CI policy.
3. Xác định repository, lockfile, build job, developer workstation và artifact đã sử dụng package.
4. Cô lập runner/máy bị ảnh hưởng nếu có dấu hiệu thực thi mã độc.
5. Bảo toàn package tarball, lockfile, build log, process/network telemetry và provenance.
6. Xác định secret/token có thể đã bị đọc; revoke và rotate theo phạm vi.
7. Xác định artifact/package downstream cần quarantine, rebuild hoặc thu hồi.
8. Thay dependency bằng nguồn chính thức đã xác minh.
9. Rebuild trong môi trường sạch và verify digest/signature/provenance.
10. Báo registry/domain provider và phối hợp abuse/takedown khi phù hợp.
11. Cập nhật allowlist, namespace protection, alert và developer guidance.

Không chỉ xóa dòng dependency khỏi manifest. Cần kiểm tra lockfile, cache, installed package, artifact đã phát hành và credential có thể đã bị truy cập.

## 28. Inventory cho typosquatting exposure

Inventory nên mô tả tên chính thức, nguồn tin cậy và các dependency/endpoint tiêu thụ nó.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Canonical name, ecosystem, namespace | Xác định tên chuẩn |
| Source | Registry, domain, repository, publisher | Xác minh nguồn |
| Ownership | Organization, owner, maintainer, contact | Giao trách nhiệm |
| Criticality | Usage, business impact, privilege | Ưu tiên giám sát |
| Consumers | Repository, build job, service, image | Xác định phạm vi |
| Integrity | Version, digest, signature, provenance | Xác minh artifact |
| Naming risk | Known variants, homoglyph, lookalike domain | Theo dõi tên giả |
| Policy | Allowlist, registry mapping, approval | Ngăn chọn nhầm |
| Monitoring | Registry alert, DNS alert, runtime signal | Phát hiện |
| Incident | Blocked version, affected builds, remediation | Theo dõi xử lý |
| Lifecycle | Review date, support status, owner | Duy trì độ mới |
| Evidence | Scan result, audit reference, test date | Truy vết |

Ví dụ bản ghi:

```yaml
canonical_dependency:
  ecosystem: npm
  package: "@example-org/telemetry"
  registry: internal-approved-registry
  owner: platform-observability
  criticality: high
trust:
  publisher: verified-organization
  source_repository: approved-source
  integrity: lockfile-and-digest
  provenance: required-for-release
consumers:
  - repository: service-a
    environment: production
  - repository: service-b
    environment: production
policy:
  allowed_registry: internal-approved-registry
  new_dependency_review: required
  publisher_change_review: required
monitoring:
  lookalike_detection: enabled
  registry_change_alert: enabled
lifecycle:
  owner_review_date: recorded-in-evidence
```

Các giá trị chỉ minh họa. Không lưu token registry, credential publisher hoặc nội dung package nhạy cảm vào inventory.

## 29. Kiểm thử typosquatting có phạm vi

Kiểm thử cần xác định package/domain/repository quan trọng, registry, consumer và loại hành động được phép. Không đăng ký tên giả trên registry công khai hoặc phát hành package thử có thể bị người khác cài nhầm.

Kế hoạch nên ghi:

- Ecosystem, registry, namespace và canonical package nằm trong scope.
- Domain/repository/artifact source được phép kiểm tra.
- Các consumer, repository và build job liên quan.
- Quyền read-only và API query được phép.
- Danh sách test fixture/lookalike nội bộ không phát tán công khai.
- Phạm vi DNS, domain monitoring và certificate monitoring.
- Giới hạn request rate và thời gian.
- Không đăng ký/publish package hoặc domain lookalike ngoài môi trường lab.
- Điều kiện dừng, owner và cách xóa fixture.
- Evidence, audit reference và người xác nhận.

Các bước xác minh an toàn:

1. Đối chiếu canonical name, owner, registry và source repository.
2. Kiểm tra normalization rule đúng ecosystem.
3. Tạo tập biến thể giả lập trong lab và đánh giá detection/triage.
4. Xác minh CI cảnh báo dependency mới có tên gần giống package trọng yếu.
5. Kiểm tra registry scope, source precedence và private/public fallback.
6. Xác minh lockfile/integrity và publisher/provenance gate.
7. Kiểm tra container image, CI action và IaC source có namespace/digest rõ.
8. Xác minh domain allowlist, DNS filtering và certificate alert.
9. Kiểm tra block/quarantine workflow trong registry sandbox.
10. Đối chiếu log, false positive handling và inventory.
11. Sau khắc phục, lặp lại test và cập nhật evidence.

Không cài package nghi ngờ trên workstation hoặc runner có secret. Không tạo domain/package giả trên Internet công khai để thử khả năng phát hiện; dùng fixture và registry sandbox do tổ chức kiểm soát.

## 30. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên độ phổ biến và quyền của dependency, mức độ giống tên, nguồn phát hành, hành vi package và phạm vi consumer.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Name similarity | Tên có gần giống package/domain quan trọng không? |
| Source trust | Registry, publisher, domain và repository có được xác minh không? |
| Privilege | Package chạy ở build/runner có secret hoặc publish permission không? |
| Exposure | Bao nhiêu repository, service và developer có thể chọn nhầm? |
| Integrity | Lockfile, digest, signature và provenance có khớp không? |
| Registry policy | Private namespace có thể fallback sang public không? |
| Behavior | Install script, binary và network access có phù hợp chức năng không? |
| Detection | Có alert, triage owner và block mechanism không? |
| Recovery | Có thể xác định build/artifact và rotate credential bị ảnh hưởng không? |

Các trường hợp thường cần ưu tiên cao:

- Package mới có tên gần giống dependency phổ biến hoặc nội bộ.
- Package giả có install hook chạy trong runner có secret.
- Resolver có thể lấy package cùng tên từ public registry ngoài dự kiến.
- CI action/plugin có tên gần giống nhưng publisher không xác minh.
- Domain lookalike được dùng trong lệnh tải tool hoặc đăng nhập.
- Container image được tham chiếu bằng tên/tag mơ hồ không có registry/digest.
- Package publisher/maintainer thay đổi bất thường.
- Không có lockfile, integrity hoặc provenance cho artifact quan trọng.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ dependency quan trọng có canonical owner/source | Đo inventory coverage |
| Tỷ lệ package nội bộ dùng namespace/registry được kiểm soát | Đo namespace protection |
| Số lookalike alert được xác minh theo mức rủi ro | Đo detection workload |
| Tỷ lệ dependency mới qua review publisher/source | Đo onboarding control |
| Tỷ lệ build dùng lockfile và integrity verification | Đo dependency integrity |
| Số lần resolver fallback sang public registry ngoài policy | Phát hiện source confusion |
| Tỷ lệ artifact có signature/provenance | Đo release assurance |
| Thời gian chặn package/domain đáng ngờ | Đo containment |
| Tỷ lệ consumer được xác định khi incident | Đo blast-radius visibility |
| Số false positive và thời gian triage | Đo chất lượng detection |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không dùng số lượng tên tương tự làm chỉ số rủi ro duy nhất; cần xét publisher, hành vi, privilege và consumer.

## 31. Ví dụ thực hành: dependency có tên gần giống package nội bộ

Một nhóm phát triển dùng package nội bộ `@example-org/telemetry` thông qua registry riêng. Một pull request thêm package có tên gần giống nhưng không thuộc scope chính thức. Resolver của một job test có cấu hình fallback sang public registry. Package mới có install hook và gửi request outbound trong lúc cài đặt.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Package name gần giống canonical name | Developer có thể chọn nhầm | CI cảnh báo lookalike và yêu cầu review |
| Public fallback cho scope nội bộ | Resolver có thể lấy package ngoài tổ chức | Khóa scope vào registry nội bộ |
| Publisher không thuộc organization | Nguồn không xác minh | Kiểm tra owner/source và chặn package |
| Install hook chạy trong test job | Có thể truy cập token và workspace | Chạy install không secret trong sandbox |
| Lockfile không được review | Thay đổi dependency khó nhận biết | Commit và review lockfile/integrity |

Nhóm xác nhận canonical package và registry source, loại bỏ dependency không hợp lệ, cập nhật cấu hình scope, tách test runner khỏi release credential và thêm lookalike check cho dependency mới. Build được chạy lại từ cache sạch trong runner cô lập; audit xác nhận package giả không được publish hoặc đưa vào artifact.

Ví dụ cho thấy lỗi gõ có thể trở thành thực thi code trong build. Kiểm soát tên cần đi cùng registry source, publisher identity, install isolation và dependency review.

## 32. Sai lầm thường gặp

- **Chỉ kiểm tra chính tả bằng mắt:** homoglyph và normalization khác nhau có thể khó nhận ra.
- **Tin package có nhiều lượt tải:** lượt tải không chứng minh publisher hợp pháp.
- **Chỉ xem README:** nội dung có thể sao chép từ dự án chính thức.
- **Dùng public registry fallback cho package nội bộ:** tạo đường chọn nhầm nguồn.
- **Không review dependency mới:** typo có thể lọt vào lockfile và CI.
- **Cho install script chạy với secret:** package giả có thể đánh cắp credential.
- **Dùng tên image không đầy đủ:** bỏ qua registry và namespace.
- **Không pin action/plugin:** workflow có thể đổi nguồn thực thi.
- **Coi HTTPS là xác minh thương hiệu:** domain giả vẫn có thể có certificate hợp lệ.
- **Dựa vào edit distance làm kết luận:** tên gần nhau có thể hợp pháp.
- **Không bảo vệ namespace chính thức:** attacker có thể đăng ký tên liên quan.
- **Chỉ xóa manifest entry:** cache, lockfile và artifact cũ vẫn có thể chứa package.
- **Không truy vết consumer:** khó xác định phạm vi build/deploy đã bị ảnh hưởng.

## 33. Checklist quản lý typosquatting

- [ ] Đã kiểm kê canonical package, domain, repository, image, action và namespace quan trọng.
- [ ] Mỗi dependency quan trọng có owner, registry/source và publisher được xác minh.
- [ ] Package nội bộ dùng scope/namespace và registry riêng.
- [ ] Source precedence rõ; private package không fallback sang public ngoài policy.
- [ ] Dependency mới và thay đổi lockfile được review.
- [ ] Canonicalization/normalization đúng theo từng ecosystem.
- [ ] Lookalike, homoglyph, combosquatting và domain variant được giám sát phù hợp.
- [ ] CI action/plugin dùng source đầy đủ và version/digest pin.
- [ ] Container image dùng registry/namespace rõ và digest được pin.
- [ ] Publisher account có MFA, quyền publish giới hạn và audit.
- [ ] Package signature, integrity và provenance được xác minh khi hỗ trợ.
- [ ] Install script và package build chạy trong runner không có secret không cần thiết.
- [ ] Domain chính thức được bảo vệ bằng registrar/DNS control và certificate monitoring.
- [ ] Runtime egress và process behavior được theo dõi theo baseline.
- [ ] Có quy trình triage false positive và block/quarantine package.
- [ ] Incident response bao gồm cache, lockfile, artifact, consumer và credential rotation.
- [ ] Kiểm thử dùng fixture/lab, không publish tên giả ra registry công khai.
- [ ] Inventory có evidence, review date, exception và lifecycle status.

Typosquatting khai thác sự nhầm lẫn về tên ở điểm lựa chọn package, domain hoặc artifact. Khi tổ chức xác định nguồn canonical, bảo vệ namespace, cấu hình registry rõ ràng, xác minh publisher và provenance, cô lập build/install và theo dõi lookalike, khả năng chọn nhầm dependency độc hại và lan truyền mã không tin cậy qua supply chain sẽ giảm đáng kể.
