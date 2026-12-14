# Action, plugin, template và thư viện dùng chung là mã được thực thi

Pipeline CI/CD thường sử dụng action, plugin, template, reusable workflow, container image và thư viện do nhóm khác phát triển. Các thành phần này giúp chuẩn hóa build, kiểm thử, quét bảo mật, ký artifact và triển khai. Tuy nhiên, khi được gọi trong pipeline, chúng có thể chạy mã với quyền của job, đọc biến môi trường, truy cập workspace, sử dụng token và kết nối mạng. Vì vậy, một thành phần bên thứ ba cần được đánh giá như mã thực thi trong chuỗi cung ứng phần mềm.

Không thể coi một action là an toàn chỉ vì nó phổ biến, có nhiều lượt tải, nằm trong marketplace hoặc được một tổ chức có tên tuổi phát hành. Tài khoản của maintainer có thể bị chiếm, repository có thể bị chuyển quyền sở hữu, tag có thể bị di chuyển, dependency bắc cầu có thể bị thay thế và một bản cập nhật có thể đưa vào hành vi mới. Rủi ro phụ thuộc vào nguồn gốc, nội dung, quyền thực tế, cách pin phiên bản, môi trường thực thi và khả năng phát hiện thay đổi.

Nguyên tắc xuyên suốt là **mỗi thành phần được đưa vào pipeline phải có nguồn tin cậy, phiên bản xác định, mục đích rõ ràng, quyền tối thiểu và quy trình cập nhật có kiểm soát**. Việc dùng chung template hoặc workflow không làm giảm yêu cầu kiểm tra; nếu thành phần dùng chung có quyền rộng, nó có thể trở thành điểm lan truyền rủi ro tới nhiều repository.

## 1. Nhận diện thành phần bên thứ ba trong pipeline

Thành phần bên thứ ba không chỉ là một dòng `uses:` trong workflow. Nó bao gồm mọi mã, image, cấu hình hoặc dịch vụ được pipeline tải về, gọi hoặc thực thi.

| Loại thành phần | Ví dụ | Rủi ro chính |
|---|---|---|
| CI action/task | Action checkout, upload artifact, scan, release | Mã action có thể đọc token, secret và workspace |
| Plugin/extension | Plugin của hệ thống CI, extension cho runner hoặc IDE build | Có thể chạy trong tiến trình đặc quyền hoặc mở rộng bề mặt quản trị |
| Reusable workflow | Workflow trung tâm build, scan hoặc deploy | Caller có thể kế thừa hành vi và quyền của workflow được gọi |
| Template | Pipeline template, project starter, buildpack, scaffolding | Cấu hình mặc định yếu có thể được sao chép vào nhiều dự án |
| Container image | Image runner, scanner, builder hoặc deploy tool | Image có thể chứa mã độc, package lỗi thời hoặc credential mặc định |
| Thư viện và package | Package manager dependency, SDK, compiler plugin | Dependency trực tiếp/bắc cầu có thể thực thi script hoặc mã lúc runtime |
| Script tải từ xa | Install script, shell bootstrap, binary release | Nội dung có thể thay đổi mà workflow không nhận biết |
| Dịch vụ SaaS tích hợp | Scanner, release service, artifact repository | Token/API và dữ liệu source được chuyển ra miền quản trị khác |

Mỗi loại có cơ chế pin và xác minh khác nhau. Git action có thể pin bằng commit SHA; container image bằng digest; package bằng version và lockfile kèm checksum; plugin có thể cần phiên bản, chữ ký và nguồn phân phối; SaaS cần quản lý ứng dụng tích hợp, scope token và audit log. Một quy tắc chung như “pin tất cả bằng SHA” không áp dụng được cho mọi loại thành phần.

### Thành phần bên thứ ba có thể thực hiện những gì?

Tùy nền tảng và cách cấu hình, thành phần được gọi có thể:

- Đọc các file trong workspace, biến môi trường và input của step.
- Đọc token do runner cung cấp hoặc secret được truyền vào job.
- Chạy process con, cài package và sửa file trong workspace.
- Truy cập mạng để tải dependency hoặc gửi dữ liệu tới endpoint bên ngoài.
- Ghi artifact, cache, output hoặc trạng thái triển khai.
- Sử dụng quyền của service account, cloud role hoặc workload identity mà job đang có.

Không phải action nào cũng tự động nhận mọi secret của repository; quyền phụ thuộc cách workflow truyền secret và môi trường thực thi. Tuy nhiên, nếu một thành phần chạy trong job đang giữ secret hoặc token, cần giả định mã của thành phần có thể đọc được những dữ liệu mà process đó có quyền truy cập. Hãy thiết kế job sao cho thành phần chỉ có mặt trong môi trường với quyền thực sự cần thiết.

## 2. Thiết lập danh mục và chủ sở hữu

Không thể quản lý rủi ro nếu tổ chức không biết pipeline đang dùng thành phần nào. Cần tạo inventory có thể đối chiếu với cấu hình thực tế.

Danh mục tối thiểu nên ghi:

- Tên thành phần, loại, nhà phát hành và repository/registry nguồn.
- Phiên bản, commit SHA hoặc image digest đang được sử dụng.
- Các dependency trực tiếp và bắc cầu quan trọng nếu có thể thu thập.
- Repository, project, workflow và job đang gọi thành phần.
- Quyền token, secret, runner, network và resource mà thành phần có thể tiếp cận.
- Mục đích sử dụng, mức độ quan trọng, dữ liệu được xử lý và owner nội bộ.
- Nguồn provenance/chữ ký, kết quả kiểm tra bảo mật và ngày đánh giá gần nhất.
- Kênh thông báo bảo mật, lịch cập nhật và quy trình thay thế/ngừng sử dụng.

| Trường inventory | Ví dụ giá trị | Lý do cần lưu |
|---|---|---|
| Component | `vendor/security-scan-action` | Nhận diện duy nhất thành phần |
| Source | Repository hoặc registry chính thức | Phân biệt nguồn chính chủ và mirror |
| Immutable reference | Commit SHA hoặc image digest | Xác định nội dung thực thi |
| Consumer | `payments-api` / `security.yml` | Xác định phạm vi bị ảnh hưởng |
| Permissions | `contents: read`, không secret | Đánh giá blast radius |
| Owner | Platform Security | Chịu trách nhiệm review và cập nhật |
| Verification | Signature/provenance/policy result | Bằng chứng về nguồn gốc và tính toàn vẹn |
| Review date | Ngày đánh giá | Theo dõi độ mới của đánh giá |

Inventory nên được tạo tự động từ workflow, lockfile, manifest, image reference và SBOM khi có thể. Tuy vậy, dữ liệu tự động cần được đối chiếu với thực tế runtime: một script có thể tải thêm binary hoặc package không xuất hiện trong file khai báo ban đầu.

### Phân loại mức độ quan trọng

Không phải mọi thành phần đều có cùng rủi ro. Ưu tiên đánh giá sâu với thành phần:

- Chạy trước khi source được kiểm thử hoặc chạy trên pull request không tin cậy.
- Nhận token ghi repository, publish package, ký artifact hoặc deploy production.
- Có quyền truy cập cloud, mạng nội bộ, Docker socket hoặc runner host.
- Được gọi bởi nhiều repository hoặc reusable workflow ở cấp tổ chức.
- Xử lý source riêng tư, secret, artifact chưa phát hành hoặc dữ liệu khách hàng.
- Có khả năng thay đổi nội dung build, kết quả scan hoặc trạng thái security gate.

Một scanner có quyền ghi kết quả scan nhưng không có quyền sửa source thường có blast radius nhỏ hơn một action release có quyền ghi package và OIDC production. Hãy đánh giá theo quyền thực tế và vị trí trong luồng pipeline, không chỉ theo nhãn “security tool” hay “official action”.

## 3. Xác minh nguồn phát hành và danh tính maintainer

Tên repository hoặc tổ chức phát hành là một tín hiệu, không phải bằng chứng duy nhất. Trước khi chấp nhận một thành phần mới, xác minh nguồn và cách nhà phát hành quản lý bản phát hành.

Các bước kiểm tra:

1. Tìm trang dự án chính thức và liên kết tới repository/registry được nhà phát hành công bố.
2. Kiểm tra namespace, owner, lịch sử repository, maintainer và thay đổi quyền sở hữu gần đây.
3. Xác nhận package/image được tải từ registry hoặc registry mirror được phê duyệt.
4. Kiểm tra release notes, commit liên quan, thay đổi dependency và file workflow phát hành.
5. Xác minh chữ ký, provenance hoặc attestation nếu nhà phát hành cung cấp.
6. Đối chiếu digest/checksum của artifact với metadata từ kênh độc lập đáng tin cậy.
7. Ghi lại nguồn tham chiếu và bằng chứng đã dùng để phê duyệt.

Tránh tải script qua URL không cố định rồi thực thi trực tiếp, ví dụ `curl ... | sh`. Nếu buộc phải dùng bootstrap script, tải về từ nguồn đã allowlist, xác minh checksum/chữ ký, pin phiên bản và review nội dung trước khi chạy. TLS bảo vệ đường truyền nhưng không chứng minh nội dung ở URL là bản phát hành đã được phê duyệt.

### Rủi ro namespace và dependency confusion

Tên package tương tự, namespace gần giống hoặc registry ưu tiên sai có thể khiến pipeline tải nhầm package. Cấu hình package manager nên xác định scope/namespace và registry chính xác; không để package nội bộ bị phân giải từ public registry chỉ vì cấu hình fallback. Dùng registry proxy hoặc allowlist khi phù hợp, khóa version và kiểm tra checksum.

Với container image, tránh tên ngắn mơ hồ như `scanner:latest` nếu có thể bị phân giải từ registry khác. Dùng registry đầy đủ, repository rõ ràng và digest bất biến. Với package, phân biệt package nội bộ và public, kiểm tra owner, nguồn publish và chữ ký nếu hệ sinh thái hỗ trợ.

## 4. Pin phiên bản bất biến

Một tag hoặc tên phiên bản có thể trỏ tới nội dung khác trong tương lai. Pin bất biến giúp lần chạy sau thực thi đúng nội dung đã review.

| Thành phần | Cách tham chiếu nên ưu tiên | Cách tham chiếu rủi ro hơn |
|---|---|---|
| GitHub Action | Full commit SHA | `@main`, `@v2` hoặc tag có thể di chuyển |
| Reusable workflow | Full commit SHA của repository nguồn | Branch hoặc tag mutable |
| Container image | Digest `sha256:...` | `latest` hoặc tag mutable |
| Package | Version khóa trong lockfile kèm integrity/checksum | Range rộng hoặc cài phiên bản mới nhất khi chạy |
| Binary release | Version cố định và checksum/chữ ký xác minh | Tải URL “latest” không kiểm tra |
| Plugin CI | Phiên bản cụ thể và nguồn phân phối đã xác minh | Tự động cập nhật plugin không qua review |
| Template | Commit/version bất biến và lịch sử nguồn | Sao chép template mới nhất không theo dõi thay đổi |

### Ví dụ pin action bằng commit SHA

```yaml
steps:
  - name: Checkout source
    uses: actions/checkout@<FULL_COMMIT_SHA>

  - name: Upload test report
    uses: actions/upload-artifact@<FULL_COMMIT_SHA>
    with:
      name: test-report
      path: reports/
```

`<FULL_COMMIT_SHA>` là placeholder. Trước khi sử dụng, thay bằng commit SHA đầy đủ của release đã kiểm tra. Ghi chú version dễ đọc trong comment hoặc inventory, nhưng tham chiếu thực thi vẫn phải là SHA bất biến. Khi cập nhật, review diff giữa commit cũ và commit mới.

### Ví dụ pin container image bằng digest

```yaml
jobs:
  scan:
    runs-on: ubuntu-latest
    container:
      image: registry.example.internal/security/scanner@sha256:<IMAGE_DIGEST>
    steps:
      - run: scanner --version
      - run: scanner scan ./src
```

Digest trong ví dụ là placeholder. Cần lấy digest từ registry tin cậy, xác minh provenance/chữ ký và lưu trong inventory. Pin digest bảo đảm nội dung image được định danh, nhưng không chứng minh image an toàn; vẫn phải đánh giá image, dependency và quyền runtime.

### Lockfile và dependency bắc cầu

Với package manager, commit lockfile và bật chế độ cài đặt tái lập phù hợp, ví dụ `npm ci` thay cho cài đặt có thể cập nhật lockfile ngoài ý muốn. Kiểm tra checksum/integrity của package, nguồn registry và script lifecycle. Lockfile giúp cố định phiên bản nhưng không ngăn package độc hại đã được khóa; cần scan, review và quy trình cập nhật.

## 5. Xác minh chữ ký, checksum và provenance

Pin phiên bản trả lời câu hỏi “nội dung nào được gọi?”. Chữ ký và provenance bổ sung bằng chứng “ai phát hành, được tạo ở đâu và từ source nào?”.

### Checksum

Checksum giúp phát hiện nội dung tải về không khớp giá trị mong đợi. Tuy nhiên, nếu checksum và binary được lấy từ cùng một nguồn đã bị xâm nhập, kẻ tấn công có thể thay cả hai. Lấy checksum từ release metadata đã được xác minh, kênh ký độc lập hoặc manifest nội bộ đã được phê duyệt.

### Chữ ký

Chữ ký số có thể chứng minh artifact được ký bởi khóa hoặc identity tương ứng và nội dung không thay đổi sau khi ký. Cần xác minh chain of trust, identity signer, issuer, thời hạn và policy. Không chấp nhận chữ ký chỉ vì “có chữ ký”; signer phải đúng nhà phát hành hoặc builder được tin cậy.

### Provenance/attestation

Provenance mô tả artifact được tạo ra như thế nào: source repository/revision, builder identity, workflow, tham số build và dependency theo mức chi tiết của định dạng. Attestation có thể liên kết thông tin đó với digest của artifact. Khi dùng thành phần CI bên thứ ba, provenance giúp kiểm tra action/image được phát hành từ nguồn nào và artifact build có thực sự xuất phát từ source đã khai báo không.

Trước khi tin provenance, kiểm tra:

- Subject digest có trùng với artifact đang sử dụng không?
- Builder identity có nằm trong danh sách tin cậy không?
- Source repository và revision có đúng dự án không?
- Workflow/build definition có được review và pin không?
- Tham số và dependency có phù hợp policy không?
- Chữ ký/attestation có được xác minh bằng trust root được quản lý không?

SBOM mô tả các thành phần trong package/image; provenance mô tả nguồn gốc và quá trình tạo. Hai loại bằng chứng bổ sung cho nhau, không thay thế nhau. Một SBOM không chứng minh binary được build bởi builder tin cậy; provenance không nhất thiết liệt kê đầy đủ mọi package nếu định dạng không có dữ liệu đó.

## 6. Đánh giá mã và hành vi của thành phần

Trước khi đưa một action, plugin hoặc script vào pipeline có quyền nhạy cảm, cần review cách nó hoạt động. Xem source ở đúng commit sẽ được pin, không chỉ đọc README hoặc trang giới thiệu.

Các vùng cần xem:

- Entry point và mọi script được gọi, bao gồm script tải hoặc giải nén từ xa.
- Dependency và package lifecycle hook; các bước cài đặt có thể thực thi mã.
- Cách đọc input, biến môi trường, secret và token.
- Các lời gọi mạng, domain, endpoint và dữ liệu được gửi đi.
- Cách tạo/đọc/ghi file, workspace, artifact và cache.
- Quyền cần thiết và hành động thực hiện qua API.
- Cơ chế xử lý lỗi, retry, logging và telemetry.
- Cách xác minh certificate, host key, checksum và chữ ký.
- Khả năng thực thi shell hoặc binary được tải động.

Không phải mọi thành phần đều có source dễ đọc. Với binary đóng, plugin thương mại hoặc dịch vụ SaaS, yêu cầu thông tin nhà cung cấp, chữ ký, provenance, SBOM, tài liệu quyền, chính sách dữ liệu và kênh thông báo sự cố. Nếu bằng chứng không đủ so với mức quyền cần cấp, giới hạn sử dụng vào sandbox hoặc chọn giải pháp khác.

### Phân biệt action theo kiểu triển khai

Trong GitHub Actions, action có thể là JavaScript, composite hoặc Docker:

- **JavaScript action:** mã Node.js và dependency được thực thi trong runner process context. Kiểm tra source, package lock và dependency đóng gói.
- **Composite action:** tập hợp các step shell/action khác. Review toàn bộ step, input và cách truyền secret; composite action không tự tạo sandbox.
- **Docker action:** chạy trong container, nhưng có thể được mount workspace, nhận input/env và truy cập mạng. Container không mặc nhiên cô lập khỏi mọi tài nguyên host.

Tên loại action không quyết định mức an toàn. Điều quan trọng là quyền token, secret, volume, network, runner và dữ liệu mà action có thể truy cập.

## 7. Quyền tối thiểu khi gọi thành phần bên thứ ba

Một thành phần chỉ nên nhận những quyền cần thiết cho nhiệm vụ. Hãy thiết kế permission ở cấp workflow/job và chỉ truyền secret cụ thể cho step cần dùng.

Ví dụ job scan chỉ đọc source:

```yaml
permissions:
  contents: read

jobs:
  scan:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      security-events: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - uses: vendor/security-scan-action@<FULL_COMMIT_SHA>
        with:
          config: .security/scanner.yml
```

Placeholder SHA phải được thay bằng commit đã xác minh. `security-events: write` chỉ nên cấp nếu action thực sự cần gửi kết quả lên nền tảng; nếu scan chỉ xuất report artifact, có thể không cần quyền này. Không cấp `contents: write`, `packages: write` hoặc `id-token: write` chỉ vì action có thể cần trong một cấu hình khác.

### Tách job có mức tin cậy khác nhau

- Job test/lint chạy mã pull request không nhận secret production và chỉ có token đọc.
- Job publish chỉ chạy trên ref đã bảo vệ, có quyền ghi đúng package namespace và không thực thi mã không tin cậy trong cùng ngữ cảnh.
- Job ký chỉ nhận quyền ký artifact có digest xác định; khóa ký ưu tiên nằm trong KMS/HSM hoặc signing service.
- Job deploy dùng identity riêng theo environment và xác minh provenance trước khi thao tác.
- Action không cần quyền cloud không được chạy trong job đã có OIDC token hoặc cloud credential.

Nếu nhiều action chạy trong cùng job có secret, mỗi action có thể có cơ hội đọc dữ liệu đó. Khi cần tách tin cậy, tách job và không chuyển secret/artifact trung gian nhạy cảm qua kênh dùng chung.

## 8. Kiểm soát secret, network và runner

Thành phần bên thứ ba có thể gửi dữ liệu ra ngoài qua network, ghi log hoặc để lại file. Hạn chế quyền truy cập giúp giảm tác động nếu action hoặc dependency bị xâm nhập.

### Secret

- Không truyền `secrets: inherit` cho reusable workflow nếu không cần tất cả secret.
- Truyền secret tường minh và giới hạn ở step cần dùng.
- Dùng token ngắn hạn, audience riêng và role scope nhỏ.
- Không cấp secret cho pull request từ fork hoặc workflow chạy mã chưa tin cậy.
- Không coi masking log là cơ chế ngăn exfiltration; action có thể gửi secret qua network.
- Không lưu secret trong input, output, artifact, cache hoặc file cấu hình được upload.

### Network

- Xác định domain/endpoint mà action cần truy cập và giới hạn egress khi có thể.
- Cấm hoặc giám sát kết nối tới metadata service, control plane và mạng nội bộ nếu không cần.
- Tránh script tải binary từ URL động; pin version, checksum và nguồn.
- Theo dõi domain mới, lưu lượng bất thường và lượng dữ liệu outbound của runner.
- Không tắt xác minh TLS để khắc phục lỗi kết nối.

### Runner

- Dùng runner ephemeral cho job thực thi action không tin cậy hoặc có secret nhạy cảm.
- Tách runner pool theo mức tin cậy, repository và môi trường.
- Không mount Docker socket, host filesystem hoặc credential directory vào action thông thường.
- Xóa workspace, process, file tạm và cache sau job; tái tạo runner khi có rủi ro tồn dư.
- Không chạy action từ pull request trên runner có quyền mạng nội bộ hoặc production credential.

## 9. Quản trị reusable workflow và template dùng chung

Reusable workflow và template có tác động rộng vì một thay đổi có thể ảnh hưởng nhiều repository. Thành phần trung tâm cần được quản lý như một sản phẩm nội bộ với owner, release process và compatibility policy.

### Reusable workflow

- Xác định repository/caller nào được phép gọi; không mặc định mọi caller trong tổ chức đều có cùng mức tin cậy.
- Pin reusable workflow vào commit SHA hoặc ref bất biến.
- Khai báo input có schema và giới hạn; tránh input tự do điều khiển runner, role, shell command hoặc environment.
- Chỉ nhận secret cần thiết và truyền tường minh; không dùng `secrets: inherit` theo mặc định.
- Đặt permission thấp trong workflow trung tâm và không nâng quyền vượt caller nếu nền tảng cho phép kiểm soát.
- Review cả workflow nguồn lẫn caller vì quyền hiệu lực phụ thuộc hai phía.
- Ghi lại caller, workflow revision, run ID và artifact digest để điều tra.

### Template

Template pipeline cần có default an toàn: token read-only, action/image pin bất biến, không secret trong job test, environment protection cho deploy và security gate bắt buộc. Mỗi template cần versioning và changelog để dự án biết khi nào có thay đổi bảo mật.

Không chỉ sửa template gốc rồi giả định mọi repository đã được cập nhật. Cần inventory consumer, kế hoạch rollout, cảnh báo phiên bản cũ và cách kiểm tra drift. Với template được copy vào repository, có thể dùng bot hoặc policy check để phát hiện cấu hình đã lệch khỏi baseline.

### Plugin và extension của nền tảng CI

Plugin có thể chạy trong server, controller, agent hoặc runner với quyền khác nhau. Trước khi cài:

- Xác định plugin chạy ở đâu và tài khoản OS/API nào được sử dụng.
- Kiểm tra quyền truy cập credential store, job configuration, build log và network.
- Xác minh nguồn phát hành, chữ ký, phiên bản tương thích và lịch sử lỗ hổng.
- Thử trên môi trường staging; kiểm tra tác động tới controller/agent và plugin khác.
- Hạn chế admin cài plugin tùy ý; ghi nhận người phê duyệt và thời điểm cập nhật.
- Có kế hoạch rollback, disable và gỡ plugin khi phát hiện compromise.

## 10. Kiểm soát thư viện, package và dependency bắc cầu

Thư viện dùng trong script build, action, plugin và ứng dụng có thể kéo theo dependency bắc cầu. Một package được tin cậy có thể phụ thuộc vào package khác đã bị chiếm quyền hoặc bị phát hành phiên bản độc hại.

Các kiểm soát cần áp dụng:

- Commit lockfile và dùng chế độ cài đặt tái lập; không cài `latest` trong pipeline phát hành.
- Xác định registry và namespace theo scope; ngăn dependency confusion và typosquatting.
- Xác minh checksum/integrity và chữ ký package khi hệ sinh thái hỗ trợ.
- Quét lỗ hổng, malware, license và dependency không còn được duy trì.
- Review thay đổi dependency graph, đặc biệt package mới, maintainer mới, postinstall hook hoặc dependency được tải từ Git URL.
- Hạn chế script lifecycle tự động; chạy cài đặt dependency trong job không có secret và quyền ghi nhạy cảm khi có thể.
- Tạo SBOM cho artifact phát hành và lưu cùng digest.
- Theo dõi advisory của upstream và xác định repository/artifact bị ảnh hưởng.

Không chỉ dựa vào số lượng lỗ hổng. Một dependency không có CVE vẫn có thể độc hại hoặc bị chiếm quyền; một CVE có thể không ảnh hưởng nếu code path không được sử dụng. Kết hợp nguồn gốc, hành vi, mức độ phơi nhiễm và khả năng khai thác.

## 11. Đưa thành phần vào danh sách cho phép

Allowlist giúp giảm số nguồn và thành phần mà pipeline có thể thực thi. Tuy nhiên, allowlist chỉ theo tên repository hoặc namespace có thể quá rộng nếu mọi phiên bản trong đó được chấp nhận.

Một policy allowlist nên xác định:

- Nhà phát hành/repository/registry cụ thể.
- Loại thành phần và phiên bản/digest được phép.
- Owner nội bộ và lý do sử dụng.
- Quyền tối đa và loại runner được phép thực thi.
- Điều kiện chữ ký/provenance và scan.
- Quy trình cập nhật, hết hạn và ngoại lệ.

Ví dụ policy mô tả:

```yaml
third_party_components:
  - name: vendor/security-scan-action
    type: git-action
    source: https://github.com/vendor/security-scan-action
    immutable_ref: <FULL_COMMIT_SHA>
    owner: platform-security
    max_permissions:
      contents: read
      security-events: write
    secrets: none
    runner_class: ephemeral-untrusted-safe
    review_required: true
```

Đây là cấu trúc minh họa để quản lý nội bộ, không phải schema chuẩn của GitHub. Cần xác định parser và policy engine của tổ chức, kiểm tra nguồn/commit thật và bảo đảm `secrets: none` phản ánh cách job thực sự truyền secret. Allowlist nên được kiểm tra tự động trong pull request và đối chiếu định kỳ với workflow đang chạy.

### Ngoại lệ

Nếu một dự án cần thành phần chưa được allowlist, yêu cầu ngoại lệ phải nêu lý do, owner, repository/job sử dụng, quyền cần thiết, bằng chứng nguồn gốc và thời hạn. Ngoại lệ không được mở quyền toàn tổ chức hoặc kéo dài vô thời hạn. Khi hết hạn, pipeline cần chặn sử dụng hoặc yêu cầu review lại theo policy.

## 12. Cập nhật và quản lý vòng đời

Pin bất biến giúp tái lập, nhưng không có nghĩa giữ nguyên phiên bản mãi mãi. Phiên bản cũ có thể chứa lỗ hổng hoặc không còn được nhà phát hành hỗ trợ. Cần quy trình cập nhật có kiểm soát.

Một quy trình phù hợp:

1. Theo dõi release, advisory, CVE và thông báo compromise từ upstream.
2. Xác định mọi consumer của thành phần qua inventory.
3. Lấy phiên bản mới từ nguồn đã xác minh và kiểm tra signature/provenance/checksum.
4. Review diff source, dependency graph, permission, network behavior và release notes.
5. Chạy lint, test và security scan trong sandbox không có secret production.
6. Thử nghiệm với một repository đại diện; kiểm tra output, quyền và tương thích.
7. Mở pull request cập nhật immutable reference/lockfile/digest; yêu cầu owner review.
8. Rollout theo nhóm consumer, theo dõi lỗi và có kế hoạch rollback về bản đã xác minh.
9. Cập nhật inventory, bằng chứng kiểm tra và ngày review.

### Cập nhật khẩn cấp

Khi upstream công bố compromise hoặc lỗ hổng có thể bị khai thác trong pipeline, cần đánh giá mức độ ảnh hưởng theo quyền và job đã sử dụng thành phần. Có thể tạm chặn version/digest, disable workflow hoặc chuyển sang runner sandbox. Sau đó xác định run nào đã thực thi phiên bản bị ảnh hưởng, credential nào có mặt, artifact nào được tạo và môi trường nào đã nhận bản phát hành.

Không chỉ nâng phiên bản rồi kết thúc điều tra. Nếu thành phần độc hại đã chạy với token hoặc secret, cần thu hồi credential và kiểm tra log truy cập, artifact, cache, repository và cloud resource liên quan.

## 13. Kiểm tra thay đổi thành phần trong pull request

Thay đổi thêm, xóa hoặc nâng phiên bản action/plugin/template/library cần được review theo nội dung thực thi và quyền của job.

Checklist review:

1. Nguồn repository/registry có đúng nhà phát hành không?
2. Tham chiếu có bất biến và khớp với release đã xác minh không?
3. Có chữ ký, checksum hoặc provenance không; trust root có đúng không?
4. Source diff có thay đổi đọc secret, network, file system, shell hoặc telemetry không?
5. Dependency bắc cầu có thay đổi đáng kể hoặc thêm lifecycle script không?
6. Permission token/job có tăng không; secret có được truyền thêm không?
7. Runner, container, volume hoặc network access có thay đổi không?
8. Security gate có bị bỏ qua hoặc kết quả scan có thể bị giả mạo không?
9. Artifact output, cache key và provenance có thay đổi không?
10. Có owner, test, rollback và cập nhật inventory không?

Với action chạy trong job có quyền cao, nên yêu cầu review độc lập của Platform/Security owner. CODEOWNERS hỗ trợ xác định reviewer; branch protection hoặc ruleset phải bắt buộc approval để kiểm soát có hiệu lực.

## 14. Phát hiện hành vi bất thường

Ngay cả thành phần đã được phê duyệt cũng cần giám sát trong runtime. Theo dõi hành vi lệch khỏi mục đích đã khai báo:

- Domain/IP mới hoặc kết nối outbound bất thường.
- Đọc file ngoài workspace hoặc thư mục cấu hình dự kiến.
- Truy cập biến môi trường/secret không cần thiết.
- Tải binary hoặc package không có trong manifest.
- Tạo process shell hoặc thay đổi runner service không mong đợi.
- Ghi đè artifact, sửa cache hoặc thay đổi kết quả security scan.
- Tăng quyền token hoặc yêu cầu OIDC từ job không nằm trong release workflow.
- Thay đổi owner, repository visibility hoặc release artifact upstream.

Log cần liên kết component reference, commit/digest, workflow run, job, runner, repository, source revision, network destination và artifact đầu ra. Không ghi giá trị secret hoặc token. Có thể dùng network egress policy, endpoint telemetry, audit API và artifact scanning để tăng khả năng phát hiện.

## 15. Ứng phó khi thành phần bên thứ ba bị compromise

Khi nghi ngờ một action, plugin, template, image hoặc package bị xâm nhập, xử lý theo phạm vi ảnh hưởng thay vì chỉ xóa tham chiếu khỏi workflow.

1. **Chặn phiên bản bị ảnh hưởng:** denylist commit/tag/digest/package version và ngăn pipeline mới sử dụng.
2. **Cô lập đường thực thi:** disable workflow/plugin hoặc chuyển job sang runner sandbox; dừng release nếu chưa xác định được artifact an toàn.
3. **Xác định consumer:** dùng inventory để tìm repository, workflow, job và run đã thực thi thành phần.
4. **Đánh giá quyền tại thời điểm chạy:** xác định token, secret, OIDC role, network và resource mà job có thể truy cập.
5. **Thu hồi credential:** rotate secret, revoke session/key và rà soát IAM/API token nếu thành phần có thể đọc chúng.
6. **Kiểm tra đầu ra:** xác minh artifact digest, provenance, package, cache, image và lần deploy liên quan.
7. **Điều tra thay đổi:** xem source diff, release metadata, audit log, network egress và hành vi runner.
8. **Thay thế bằng bản tin cậy:** chọn phiên bản đã xác minh hoặc giải pháp thay thế; pin bất biến và review lại quyền.
9. **Bổ sung kiểm soát:** cập nhật allowlist, policy, test và cảnh báo để ngăn tái diễn.

Nếu thành phần đã chạy trong job có quyền publish hoặc production, xem xét artifact được tạo trong khoảng thời gian ảnh hưởng là không đáng tin cho đến khi được xác minh độc lập. Việc upstream phát hành bản sửa không tự chứng minh artifact cũ không bị can thiệp.

## 16. Ví dụ pipeline có kiểm soát thành phần

Workflow minh họa dưới đây tách kiểm tra source, scan và deploy; các action được pin bằng placeholder SHA. Thay placeholder bằng commit thực tế đã xác minh trước khi dùng.

```yaml
name: controlled-pipeline

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Run tests
        run: ./ci/test.sh

  scan:
    needs: verify
    runs-on: ubuntu-latest
    permissions:
      contents: read
      security-events: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - uses: vendor/security-scan-action@<FULL_COMMIT_SHA>
        with:
          scan-path: ./src

  release:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: [verify, scan]
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Verify release artifact provenance
        run: ./ci/verify-provenance.sh
      - name: Deploy
        run: ./ci/deploy.sh
```

Ví dụ chỉ thể hiện cách tách quyền và dependency; chưa phải workflow triển khai hoàn chỉnh. Cần cấu hình artifact được tạo và truyền qua job bằng digest, xác minh provenance của đúng artifact, environment protection và OIDC trust policy ở cloud. Scanner cần được đánh giá và pin; `security-events: write` chỉ giữ nếu action cần ghi kết quả vào nền tảng. Runner và network cần được cô lập theo mức tin cậy.

## 17. Chỉ số quản trị thành phần

Theo dõi các chỉ số giúp phát hiện thành phần không được kiểm soát:

- Tỷ lệ action/reusable workflow được pin bằng commit SHA.
- Tỷ lệ container image được tham chiếu bằng digest.
- Tỷ lệ dependency có lockfile và checksum/integrity.
- Tỷ lệ thành phần có owner, nguồn và ngày review trong inventory.
- Tỷ lệ thành phần quan trọng có signature/provenance được xác minh.
- Số thành phần không nằm trong allowlist hoặc có phiên bản mutable.
- Số job bên thứ ba có secret/token/permission vượt mức cần thiết.
- Thời gian từ advisory/compromise tới khi xác định consumer và chặn phiên bản.
- Tỷ lệ repository đã cập nhật template/workflow dùng chung theo baseline.
- Số ngoại lệ quá hạn và số runner dùng chung giữa các mức tin cậy.

Chỉ số cần gắn với bằng chứng và mức độ rủi ro. Tỷ lệ pin SHA cao không tự chứng minh thành phần an toàn nếu commit đó chưa được review; tỷ lệ scan cao không đủ nếu scanner có thể bị bỏ qua hoặc kết quả không được ràng buộc với artifact phát hành.

## 18. Checklist trước khi đưa thành phần vào pipeline

- [ ] Thành phần có owner nội bộ và mục đích sử dụng rõ ràng.
- [ ] Repository/registry nguồn đã được xác minh là nguồn chính thức.
- [ ] Phiên bản được pin bất biến bằng SHA, digest hoặc lockfile phù hợp.
- [ ] Checksum/chữ ký/provenance được xác minh theo trust root đã phê duyệt.
- [ ] Source, dependency, release notes và hành vi network/file system đã được review.
- [ ] Quyền token, secret và OIDC được giới hạn theo job và resource.
- [ ] Job chạy trên runner phù hợp với mức tin cậy; không có quyền host/network không cần thiết.
- [ ] Input, output, artifact và cache được kiểm tra và không chứa secret ngoài ý muốn.
- [ ] Security gate không thể bị thành phần tự sửa hoặc giả mạo kết quả.
- [ ] Có inventory, owner, lịch cập nhật, quy trình ngoại lệ và rollback.
- [ ] Có log để liên kết component reference với workflow run và artifact digest.
- [ ] Có quy trình ứng phó nếu upstream bị compromise.

## 19. Câu hỏi tự đánh giá

1. Pipeline đang thực thi những action, plugin, template, image và thư viện nào, và ai chịu trách nhiệm cho từng thành phần?
2. Có thành phần nào được tham chiếu bằng branch, tag mutable hoặc `latest` không?
3. Thành phần có thể đọc token/secret nào và có thể gửi dữ liệu tới endpoint nào?
4. Reusable workflow dùng chung có giới hạn caller, input, secret và permission không?
5. Dependency bắc cầu và script cài đặt có được kiểm soát không?
6. Có bằng chứng về signer, builder, source revision và digest cho artifact của thành phần quan trọng không?
7. Khi một phiên bản bị compromise, inventory có xác định được mọi consumer và lần chạy bị ảnh hưởng không?
8. Có thể thu hồi credential, chặn digest và dừng deploy trong thời gian phù hợp không?
9. Template dùng chung đã được cập nhật tới các repository tiêu thụ chưa?
10. Có kiểm thử chứng minh thành phần không được cấp quyền ngoài mục đích đã phê duyệt không?

Action, plugin, template và thư viện dùng chung là một phần của mã thực thi trong pipeline. Khi tổ chức kiểm soát được nguồn, phiên bản, provenance, quyền, runner và vòng đời cập nhật của chúng, việc tái sử dụng giúp chuẩn hóa quy trình mà vẫn giữ được ranh giới tin cậy và khả năng kiểm toán từ source đến artifact phát hành.
