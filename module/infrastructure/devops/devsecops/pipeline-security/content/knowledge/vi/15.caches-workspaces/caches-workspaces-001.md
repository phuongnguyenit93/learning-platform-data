# Phân biệt cache có thể bỏ với artifact phải được xác minh

Trong `DEVSECOPS_PIPELINE_SECURITY`, cache và artifact đều có thể chứa file được tạo hoặc tải trong quá trình CI/CD, nhưng chúng có vai trò và mức độ tin cậy khác nhau. **Cache là dữ liệu phụ trợ có thể xóa và tạo lại để tăng tốc công việc**. **Artifact là đầu ra cần được định danh, bảo vệ và xác minh trước khi chuyển sang bước tiếp theo hoặc phát hành**. Nếu pipeline dùng cache như nguồn sự thật, hoặc dùng artifact mà không kiểm tra nguồn gốc và tính toàn vẹn, dữ liệu cũ hay bị thay đổi có thể tác động tới build và release.

Một cache hợp lệ có thể bị xóa mà không làm thay đổi tính đúng đắn của quy trình: pipeline phải có khả năng tạo lại nội dung từ nguồn được tin cậy. Artifact thì khác: đó có thể là binary, package, container image, báo cáo scan, SBOM hoặc gói triển khai mà các bước sau cần dùng đúng phiên bản. Artifact cần được gắn với commit/run, digest, builder và bằng chứng bảo mật phù hợp. Cả hai đều cần kiểm soát quyền truy cập, nhưng không được áp dụng cùng một mô hình tin cậy.

## 1. Phân biệt cache, workspace và artifact

Ba loại dữ liệu này thường xuất hiện cạnh nhau trên runner, nhưng vòng đời và cách sử dụng khác nhau.

| Loại | Mục đích | Vòng đời | Mức tin cậy và cách dùng |
|---|---|---|---|
| Workspace | Thư mục làm việc của một job/run, chứa source checkout, file tạm và kết quả trung gian | Thường chỉ tồn tại trong job hoặc runner instance; cần dọn sau khi hoàn tất | Là vùng thực thi có thể bị job sửa. Không coi nội dung workspace là bằng chứng đáng tin nếu chưa xác minh. |
| Cache | Lưu dữ liệu có thể tái tạo để giảm thời gian tải/cài đặt/build | Có thể hết hạn, bị xóa hoặc được tạo lại bất cứ lúc nào | Là tối ưu hiệu năng; cache miss phải không làm sai kết quả. Phải coi dữ liệu cache là không đáng tin cho tới khi kiểm tra. |
| Artifact | Lưu đầu ra cần chuyển giao, kiểm thử, kiểm toán hoặc phát hành | Được giữ theo retention policy và có thể cần truy xuất lâu dài | Phải xác định đúng nguồn, digest, quyền sửa/xóa và provenance trước khi sử dụng. |

Ví dụ: package đã tải từ registry có thể được lưu trong cache package manager để lần chạy sau không tải lại. Nhưng file binary được tạo từ source commit cụ thể và được chuyển sang job deploy là artifact. Cache có thể được bỏ rồi tải lại; artifact phải được xác minh để chứng minh đúng binary đã qua test và security gate.

Một file không tự trở thành cache hay artifact chỉ vì nó nằm trong thư mục mang tên tương ứng. Vai trò được xác định bởi cách pipeline sử dụng, quyền ghi/đọc, cách định danh và yêu cầu tin cậy.

## 2. Vì sao cache không phải nguồn sự thật

Cache được thiết kế để tăng tốc, không phải để bảo đảm nội dung chính xác hoặc an toàn. Cache có thể cũ, thiếu, bị ghi bởi job không tin cậy, được khôi phục từ khóa gần đúng hoặc chứa file do một lần chạy trước tạo ra. Khi pipeline giả định cache luôn hợp lệ, dữ liệu cache có thể thay đổi kết quả build hoặc vượt qua bước tải và xác minh thông thường.

Các rủi ro thường gặp:

- **Cache poisoning:** job không tin cậy ghi nội dung độc hại vào cache mà job tin cậy khôi phục sau đó.
- **Cache key quá rộng:** nhiều nhánh, repository hoặc môi trường dùng chung một key, khiến dữ liệu vượt qua ranh giới tin cậy.
- **Fallback không kiểm soát:** cache restore dùng prefix hoặc key gần đúng và nhận nội dung không tương ứng với lockfile/toolchain hiện tại.
- **Dữ liệu cũ:** cache chứa package hoặc build output từ phiên bản trước, khiến test không chạy trên đúng đầu vào hiện tại.
- **Cache chứa secret:** file cấu hình, credential hoặc token bị lưu lại và được job khác đọc.
- **Cache được coi là artifact:** pipeline triển khai trực tiếp file trong cache mà không xác minh digest, provenance hoặc security gate.
- **Cache không đầy đủ:** cache miss hoặc cache bị xóa làm pipeline thất bại vì quy trình phụ thuộc vào dữ liệu không thể tái tạo.

Quy tắc cơ bản là cache hit chỉ giúp giảm công việc lặp lại. Nội dung được khôi phục vẫn phải phù hợp với key, phạm vi truy cập và kiểm tra integrity của công cụ sử dụng. Cache miss phải dẫn tới quy trình tải/tạo mới từ nguồn được phê duyệt, không dẫn tới hành vi bỏ qua kiểm tra.

## 3. Artifact cần được xác minh vì sao?

Artifact là đầu ra có thể ảnh hưởng trực tiếp tới người dùng hoặc môi trường vận hành. Một artifact sai hoặc bị thay thế có thể mang mã độc, chứa dependency ngoài dự kiến, không tương ứng với source đã review hoặc bỏ qua security gate.

Trước khi sử dụng artifact, cần trả lời:

- Artifact đến từ repository, commit và workflow nào?
- Builder identity và image/toolchain nào đã tạo nó?
- Artifact có digest nào và digest có khớp nội dung đang tải không?
- Provenance/attestation có hợp lệ và signer có được tin cậy không?
- Artifact đã qua các gate bắt buộc nào, theo policy version nào?
- SBOM, scan report và metadata có tham chiếu cùng digest không?
- Artifact có bị thay đổi, đóng gói lại hoặc ghi đè sau khi xác minh không?
- Job hiện tại có quyền đọc đúng artifact và không thể thay thế bằng artifact của run khác không?

Không coi tên file, tag, tên branch, đường dẫn tải hoặc trạng thái xanh của workflow là bằng chứng duy nhất. Dùng digest bất biến để xác định nội dung, và liên kết digest với provenance cùng kết quả kiểm tra.

## 4. Ranh giới tin cậy của cache

Cache có thể được chia sẻ giữa nhiều lần chạy để tiết kiệm thời gian, nhưng việc chia sẻ phải tôn trọng nguồn tạo và mức tin cậy của job. Một pull request từ fork có thể chạy script do contributor kiểm soát; nếu job đó ghi cache dùng chung với nhánh release, dữ liệu do contributor tạo có thể được đưa vào môi trường đặc quyền sau này.

Phân tách cache theo các chiều phù hợp:

- Repository hoặc project; tránh dùng cache chung toàn tổ chức nếu không có lý do.
- Trust tier: pull request/fork, branch phát triển, protected branch và release.
- Hệ điều hành, kiến trúc và runtime/toolchain khi nội dung phụ thuộc môi trường.
- Lockfile hoặc dependency manifest digest.
- Build configuration, compiler flags và phiên bản builder khi cache chứa build output.
- Quyền ghi và đọc: job không tin cậy không được ghi vùng cache mà job đặc quyền tin cậy.

Không phải mọi loại cache đều cần key bao gồm mọi yếu tố trên. Cần xác định yếu tố nào ảnh hưởng nội dung cache. Với package download cache, lockfile, package manager và registry thường quan trọng; với compiler cache, compiler version, target architecture, flags và source inputs có thể quan trọng hơn.

### Cache key và fallback key

Cache key nên phản ánh đầu vào quyết định nội dung cache. Nếu key quá chung, cache có thể được dùng sai context. Nếu key quá cụ thể, cache hit ít hơn nhưng kết quả vẫn đúng. Có thể dùng fallback key để tìm dữ liệu gần đúng, nhưng phải bảo đảm dữ liệu được công cụ tiêu thụ xác minh hoặc tái kiểm tra trước khi ảnh hưởng tới build.

Ví dụ key khái niệm:

```text
cache-key = hash(
  repository-id,
  trust-tier,
  operating-system,
  architecture,
  package-manager-version,
  lockfile-digest
)
```

Đây là mô hình minh họa, không phải cú pháp của một CI provider. Không đưa secret value vào cache key; key thường được hiển thị trong log và metadata. Nếu cần phân biệt credential context, dùng tên environment/trust tier không bí mật và ACL riêng.

## 5. Ngăn cache poisoning và truy cập chéo

Một cache có thể bị poisoning khi job không tin cậy ghi dữ liệu mà job có quyền cao hơn khôi phục. Điều này có thể xảy ra với package cache, compiler cache, build cache, cache thư mục tool hoặc cache chứa script đã biên dịch.

Biện pháp bảo vệ:

1. Tách namespace/cache scope theo repository và trust tier.
2. Chỉ cho job thuộc trust tier phù hợp ghi cache mà job cùng tier sẽ khôi phục.
3. Không cho pull request từ fork ghi cache dùng chung với protected branch/release.
4. Dùng cache read-only hoặc cache riêng cho job không tin cậy nếu nền tảng hỗ trợ.
5. Xác minh integrity của package hoặc nội dung được khôi phục; không thực thi script từ cache chỉ vì nó có mặt.
6. Tránh lưu build output có thể chứa mã thực thi trong cache dùng chung giữa các mức tin cậy.
7. Giới hạn kích thước, retention và quyền xóa; theo dõi cache bất thường hoặc key mới.
8. Có thể xóa cache nghi bị poisoning và tạo lại từ nguồn tin cậy; không cố cứu nội dung không xác định nguồn.

Nếu hệ thống cache không hỗ trợ ACL đủ chi tiết, hãy tách cache backend, runner pool hoặc namespace theo trust tier. Không dùng một key khó đoán như biện pháp bảo mật thay cho quyền truy cập. Tên key bí mật không ngăn được một job có quyền ghi/đọc cache.

## 6. Những gì nên và không nên lưu trong cache

Cache phù hợp với dữ liệu có thể tạo lại và không mang giá trị phát hành độc lập.

| Dữ liệu | Có thể cache? | Điều kiện |
|---|---|---|
| Package đã tải | Có | Khóa theo lockfile/toolchain/registry; package manager vẫn xác minh integrity. |
| Dependency metadata | Có | Chấp nhận stale metadata theo policy; refresh khi cần và không bỏ qua advisory. |
| Compiler cache | Có | Cách ly theo compiler, flags, target và trust tier; kiểm tra cache không làm thay đổi tính đúng đắn. |
| Build intermediate | Có thể | Chỉ khi build system có cơ chế cache an toàn, key đầy đủ và kiểm tra tính hợp lệ. |
| Test output tạm | Có thể | Nếu chỉ dùng để tăng tốc hoặc debug; không thay thế test bắt buộc của commit hiện tại. |
| Secret, token, private key | Không | Không lưu trong cache; lấy qua secret manager khi job được phép sử dụng. |
| Credential helper/config có token | Không | Xóa hoặc cấu hình để không ghi credential vào cache/home directory. |
| Artifact release | Không nên dùng cache làm nơi lưu | Lưu trong artifact/registry store có digest, ACL, provenance và retention. |
| Scan report/SBOM cần kiểm toán | Không dùng cache làm bản chính | Lưu như artifact/bằng chứng gắn với commit/run và artifact digest. |
| Workspace của job trước | Không | Dùng workspace riêng; không tái sử dụng dữ liệu thực thi ngoài quy trình kiểm tra. |

Nếu một cache được dùng để lưu dữ liệu mà các bước sau phụ thuộc về mặt chức năng, hãy xem xét chuyển dữ liệu đó thành artifact được quản lý. Ví dụ, báo cáo test hoặc package cần chuyển cho job khác nên được upload thành artifact có định danh run và checksum, thay vì dựa vào thư mục cache có thể bị ghi đè.

## 7. Workspace phải được cô lập và làm sạch

Workspace thường chứa source checkout, script, dependency unpacked, file tạm và output. Nó chịu ảnh hưởng trực tiếp từ job, nên phải được xem là vùng không đáng tin sau khi job kết thúc. Dùng workspace riêng theo job/run và không cho job sau đọc lại tùy tiện.

Các yêu cầu:

- Tạo workspace riêng cho mỗi job hoặc run; tránh chia sẻ giữa job khác trust tier.
- Giới hạn quyền filesystem cho user chạy job; không cho sửa agent, host configuration hoặc audit log.
- Không đặt secret vào file trong workspace trừ khi ứng dụng bắt buộc và có biện pháp bảo vệ/xóa rõ ràng.
- Không dùng workspace làm cache dài hạn hoặc artifact store.
- Dọn file tạm, checkout, credential helper và container/volume do job tạo.
- Với runner dùng một lần, hủy instance/sandbox sau job khi có thể.
- Với runner dài hạn, xác minh process, mount, file và quyền đã trở về baseline trước khi nhận job tiếp theo.
- Nếu cleanup thất bại hoặc trạng thái không xác định, cách ly runner thay vì đánh dấu sạch.

Workspace sạch không có nghĩa artifact đã được xác minh. Sau khi output được tạo, cần tính digest, tạo provenance và upload vào kho artifact có quyền truy cập riêng.

## 8. Quản lý artifact theo digest và provenance

Artifact cần được lưu ở hệ thống phù hợp như artifact store, package registry hoặc container registry. Hệ thống lưu trữ cần hỗ trợ ACL, retention, audit và định danh nội dung. Với artifact phát hành, ưu tiên digest bất biến thay vì tag có thể di chuyển.

Metadata cần gắn với artifact:

- Repository và source commit/merge candidate.
- Workflow, run ID, job ID và builder identity.
- Builder image/toolchain digest và dependency materials quan trọng.
- Artifact name/type/platform và content digest.
- Provenance/attestation, signer identity và kết quả xác minh.
- SBOM, scan report và security gate result gắn cùng digest.
- Thời gian tạo, retention policy, owner và trạng thái phát hành.

Artifact được upload cần được kiểm tra digest ở phía nhận hoặc sau khi tải lại. Nếu artifact được transform, ký, nén lại hoặc đóng gói lại làm thay đổi byte, tính digest mới và tạo bằng chứng phù hợp. Không giữ provenance cũ rồi gắn nó vào nội dung mới.

## 9. Phân quyền đọc, ghi và promote artifact

Không nên để mọi job có quyền ghi artifact vào cùng namespace. Tách quyền theo giai đoạn:

| Giai đoạn | Quyền gợi ý | Kiểm soát |
|---|---|---|
| Build | Ghi artifact ứng viên vào vùng tạm của repository/run | Không ghi đè release chính thức; danh tính build riêng. |
| Verify/scan | Đọc artifact ứng viên và ghi báo cáo xác minh | Không sửa nội dung artifact đang kiểm tra. |
| Attest/sign | Tạo attestation cho digest đã xác định | Khóa/danh tính ký được bảo vệ; job build không tự lấy private key. |
| Publish | Đọc artifact đã xác minh và ghi vào namespace phát hành cụ thể | Chỉ cấp sau gate; publish đúng digest; audit người/workload thực hiện. |
| Deploy | Đọc artifact release theo digest | Không có quyền thay đổi artifact hoặc ghi registry nếu không cần. |
| Retention/admin | Quản lý retention, xóa và policy | Quyền quản trị tách khỏi job build/deploy thông thường. |

Artifact staging và release nên tách namespace hoặc ACL. Job không tin cậy có thể upload candidate trong phạm vi giới hạn, nhưng không được ghi vào nơi deploy production lấy artifact. Job publish chỉ nhận credential ngắn hạn sau khi provenance, scan và approval đạt.

## 10. Luồng xử lý cache và artifact

```mermaid
flowchart TD
    Start[Job bắt đầu] --> Checkout[Checkout source vào workspace riêng]
    Checkout --> Cache{Cache phù hợp và đúng scope?}
    Cache -->|Có| Restore[Khôi phục cache]
    Cache -->|Không| Fetch[Tải/tạo lại từ nguồn tin cậy]
    Restore --> VerifyDep[Xác minh dependency/integrity]
    Fetch --> VerifyDep
    VerifyDep --> Build[Build và test]
    Build --> Output[Tạo output ứng viên]
    Output --> Digest[Tính artifact digest]
    Digest --> Provenance[Tạo provenance và SBOM]
    Provenance --> Store[Lưu artifact trong store có ACL]
    Store --> Gate[Verify digest, provenance và security gate]
    Gate --> Decision{Đạt policy?}
    Decision -->|Không| Block[Chặn publish/deploy]
    Decision -->|Có| Promote[Publish/promote đúng digest]
    Promote --> Deploy[Deploy theo digest đã xác minh]
    Block --> Cleanup[Cleanup workspace và runner state]
    Deploy --> Cleanup
    Cleanup --> End[Kết thúc job/run]
```

Cache được dùng trước hoặc trong build để giảm tải, nhưng nội dung cache phải được công cụ xác minh theo cơ chế của nó. Artifact được tạo sau build, định danh bằng digest và chuyển qua gate. Hai luồng này không nên dùng chung cơ chế lưu trữ/quyền nếu yêu cầu tin cậy khác nhau.

## 11. Ví dụ cấu hình khái niệm

Đoạn YAML dưới đây mô tả ranh giới giữa cache, workspace và artifact. Đây không phải cú pháp của một nền tảng CI cụ thể; cần chuyển thành cấu hình thực tế và xác minh quyền hiệu lực.

```yaml
jobs:
  build:
    runner: isolated-build-runner
    workspace:
      scope: per-job
      cleanup: required
    cache:
      key:
        - repository_id
        - trust_tier
        - operating_system
        - toolchain_version
        - lockfile_digest
      write_scope: same_trust_tier
      may_contain_secrets: false
    permissions:
      source: read
      candidate_artifact: write
      release_artifact: none
    steps:
      - checkout_exact_commit
      - restore_cache_if_scope_matches
      - install_dependencies_in_locked_mode
      - verify_package_integrity
      - build_and_test
      - calculate_artifact_digest
      - create_provenance_and_sbom
      - upload_candidate_artifact_by_digest

  verify:
    needs: [build]
    permissions:
      candidate_artifact: read
      release_artifact: none
    steps:
      - verify_digest_and_provenance
      - scan_exact_artifact_digest
      - evaluate_required_gates

  publish:
    needs: [verify]
    condition: all_required_gates_pass
    identity: short_lived_publish_identity
    permissions:
      candidate_artifact: read
      release_artifact: write_specific_package
    steps:
      - promote_existing_artifact_by_digest
```

Các trường như `write_scope` hoặc `may_contain_secrets` là mô tả policy, không phải trường chuẩn của mọi CI provider. Cần bảo đảm runner và cache service thực thi scope; không chỉ dựa vào YAML comment hoặc tên key. Job verify phải quét đúng digest được build, và publish phải lấy chính digest đó.

## 12. Restore cache an toàn

Khi khôi phục cache, pipeline nên kiểm tra key, scope và nguồn tạo. Với package manager, để package manager xác minh hash/integrity; với compiler cache, dùng cơ chế cache được công cụ hỗ trợ và phân tách theo toolchain/target. Không chạy file thực thi từ cache trước khi xác minh nguồn hoặc chữ ký nếu file đó có thể bị job khác ghi.

Quy trình restore nên có các bước:

1. Tính cache key từ đầu vào không bí mật và yếu tố ảnh hưởng nội dung.
2. Yêu cầu cache trong namespace và trust tier đúng.
3. Kiểm tra metadata cache như owner, source run, thời gian, key và phạm vi.
4. Khôi phục dữ liệu vào workspace riêng, không ghi vào thư mục hệ thống/agent.
5. Để package manager/build tool xác minh integrity và tính tương thích.
6. Nếu không hợp lệ, xóa/loại cache và tải/tạo lại từ nguồn được phê duyệt.
7. Chỉ ghi cache mới sau khi dữ liệu được tạo trong job có quyền phù hợp.

Cache hit không phải điều kiện để bỏ qua security scan, test bắt buộc hoặc xác minh dependency. Cache miss cũng không phải lý do để bỏ qua gate nhằm giữ thời gian build.

## 13. Artifact promotion và bảo đảm cùng một nội dung đi qua các bước

Promotion là quá trình chuyển artifact từ vùng ứng viên sang vùng phát hành hoặc từ môi trường thử nghiệm sang môi trường tiếp theo. Cần bảo đảm promotion giữ nguyên nội dung đã được xác minh.

Các nguyên tắc:

- Scan, sign, publish và deploy cùng tham chiếu một digest.
- Job promotion sao chép/promote artifact đã có, không build lại từ source hoặc lấy lại tag trôi nổi.
- Nếu registry copy làm thay đổi manifest hoặc media representation, xác minh digest theo đúng đối tượng được phát hành và ghi nhận phép biến đổi.
- Giữ provenance, SBOM và scan result gắn với subject digest.
- ACL ngăn job build ghi đè artifact đã promote.
- Tag release nên được bảo vệ/immutable nếu registry hỗ trợ, nhưng digest vẫn là định danh nội dung chính.
- Deploy controller xác minh artifact digest và provenance trước khi áp dụng.

Nếu artifact bị thay đổi sau scan, kết quả scan cũ không còn chứng minh nội dung mới an toàn. Phải tính digest mới và chạy lại kiểm tra phù hợp.

## 14. Retention, xóa và khôi phục

Cache và artifact cần retention policy khác nhau. Cache thường có TTL ngắn hoặc có thể bị eviction để giải phóng dung lượng. Artifact cần giữ theo nhu cầu release, rollback, audit và điều tra. Không áp dụng TTL cache cho artifact phát hành nếu điều đó làm mất bằng chứng hoặc khả năng khôi phục.

| Dữ liệu | Retention gợi ý | Kiểm soát xóa |
|---|---|---|
| Cache package/compiler | TTL hoặc eviction theo dung lượng; có thể tái tạo | Cho phép xóa theo namespace; không ảnh hưởng artifact đã phát hành. |
| Workspace/job temp | Xóa sau job hoặc hủy runner dùng một lần | Cleanup tự động; nếu cleanup thất bại thì cách ly runner. |
| Candidate artifact | Giữ đủ lâu cho verify, review và promotion | Xóa theo run/retention policy; không cho job khác ghi đè. |
| Release artifact | Theo chính sách release/rollback/audit | Xóa cần quyền quản trị và audit; có thể cần retention lock. |
| Provenance, SBOM, scan evidence | Giữ cùng hoặc lâu hơn artifact theo yêu cầu kiểm toán | Bảo vệ chống sửa/xóa; giữ liên kết digest. |

Quyền xóa artifact cần tách khỏi quyền upload của job build. Với artifact quan trọng, cân nhắc immutable storage hoặc retention lock. Backup/replication cũng cần bảo vệ integrity và ACL tương đương; một bản backup không được kiểm soát có thể trở thành đường thay thế artifact.

## 15. Kiểm thử cache poisoning và artifact substitution

Kiểm thử bảo mật nên chứng minh pipeline không tin cache sai scope và không chấp nhận artifact bị thay thế.

| Tình huống | Kết quả mong đợi |
|---|---|
| Pull request từ fork cố ghi cache protected branch | Bị từ chối hoặc ghi vào namespace riêng của trust tier thấp. |
| Cache key không khớp lockfile/toolchain | Không khôi phục hoặc công cụ xác minh và từ chối nội dung không phù hợp. |
| Cache bị xóa | Pipeline tải/tạo lại và vẫn hoàn thành đúng các gate. |
| Cache chứa file thực thi bị thay đổi | Integrity/signature check thất bại; file không được thực thi. |
| Cache chứa secret hoặc credential helper | Secret scanning/phân tích phát hiện; loại bỏ cache và xử lý credential nếu bị lộ. |
| Workspace job trước còn process/file | Runner không được tái sử dụng cho tới khi sạch hoặc được tái tạo. |
| Artifact digest khác provenance subject | Verification thất bại và chặn publish/deploy. |
| Artifact bị ghi đè sau scan | Digest mismatch; phải xác minh và scan lại. |
| Job build cố ghi vào release namespace | Registry/ACL từ chối. |
| Job deploy dùng tag thay vì digest | Policy yêu cầu digest đã xác minh và từ chối tham chiếu không đủ tin cậy. |
| Artifact hoặc attestation bị xóa trái phép | Audit/cảnh báo phát hiện; phục hồi từ bản lưu có integrity đã xác minh. |

Kiểm thử cần chạy từ đúng danh tính và runner context. Một lệnh kiểm tra bằng tài khoản quản trị không chứng minh job thông thường bị giới hạn. Lưu kết quả allow/deny cùng run ID và policy version.

## 16. Audit và giám sát

Để điều tra một lần build, cần biết cache nào được khôi phục, ai ghi cache, artifact nào được tạo và digest nào được promote. Log nên liên kết dữ liệu từ CI orchestrator, cache service, artifact store, registry và deploy system.

Các trường nên lưu:

- Repository, workflow, event, ref, commit SHA, run ID, job ID và runner identity.
- Cache key, namespace/trust tier, source run/owner, hit/miss, thời điểm restore/save và kết quả integrity check.
- Workspace ID/path logic, runner image digest và trạng thái cleanup; tránh ghi nội dung file nhạy cảm.
- Artifact name/type, digest, storage location, upload/download/promote event và principal.
- Provenance/attestation reference, signer/builder identity, SBOM và scan result gắn với digest.
- Policy decision, approval, retention action, delete event và exception ID.
- Thời điểm, correlation ID và kết quả allow/deny của mỗi hành động.

Không ghi secret value, token hoặc nội dung file có thể chứa dữ liệu nhạy cảm vào audit. Log cần được gửi ra khỏi runner, có quyền ghi/xóa hạn chế và được giữ theo retention policy. Cảnh báo khi cache được ghi bởi trust tier không phù hợp, cache key bất thường, artifact bị ghi đè/xóa, digest không khớp hoặc một job không có quyền cố promote/publish.

## 17. Xử lý khi cache hoặc artifact bị nghi ngờ

Khi phát hiện cache poisoning hoặc artifact substitution, dừng việc sử dụng nội dung liên quan và xác định phạm vi ảnh hưởng.

1. **Cách ly dữ liệu:** vô hiệu hóa cache key/namespace nghi vấn hoặc chặn artifact digest bị ảnh hưởng khỏi promotion/deploy.
2. **Xác định nguồn:** tìm principal, runner, repository, workflow, run ID và thời điểm ghi cache/upload artifact.
3. **Đối chiếu bằng chứng:** kiểm tra cache metadata, source commit, lockfile, artifact digest, provenance, SBOM và audit registry.
4. **Đánh giá thực thi:** xác định job nào đã khôi phục cache hoặc chạy artifact nghi vấn; kiểm tra runner, process và outbound activity.
5. **Thu hồi credential:** nếu cache/workspace có thể chứa secret, coi credential liên quan là có nguy cơ và thu hồi/rotate.
6. **Tái tạo:** xóa cache không tin cậy và tạo lại từ nguồn được phê duyệt; với artifact, build lại từ đầu vào xác minh và tạo provenance mới.
7. **Đánh giá phát hành:** xác định artifact đã publish/deploy, môi trường và người dùng có thể bị ảnh hưởng.
8. **Khôi phục:** chỉ promote artifact mới sau khi digest, provenance, security gate và approval đạt.
9. **Cập nhật kiểm soát:** thu hẹp cache scope, sửa ACL, tăng telemetry và thêm kiểm thử âm tính.

Không chỉ xóa cache rồi đóng sự cố nếu cache đã được thực thi trong runner có secret hoặc quyền publish. Cần điều tra hành vi trong khoảng thời gian cache bị nghi ngờ và xác định artifact/credential có thể đã bị tác động.

## 18. Checklist triển khai

- [ ] Workspace, cache và artifact có mục đích, vòng đời và quyền truy cập riêng.
- [ ] Cache chỉ chứa dữ liệu có thể tái tạo; cache miss không làm thay đổi tính đúng đắn hoặc bỏ qua gate.
- [ ] Cache key phản ánh repository, trust tier và các đầu vào ảnh hưởng nội dung.
- [ ] Job không tin cậy không thể ghi cache mà job protected/release sẽ khôi phục.
- [ ] Cache không chứa secret, token, private key hoặc credential helper.
- [ ] Nội dung cache được công cụ tiêu thụ xác minh; file thực thi không được chạy chỉ vì có trong cache.
- [ ] Workspace riêng theo job/run, quyền ghi giới hạn và cleanup được xác minh.
- [ ] Artifact được lưu trong store/registry có ACL, retention và audit.
- [ ] Artifact được định danh bằng digest; provenance, SBOM và scan result tham chiếu cùng digest.
- [ ] Build chỉ ghi candidate; publish/promote dùng danh tính riêng sau khi policy đạt.
- [ ] Job verify không sửa artifact; job deploy chỉ đọc artifact đã xác minh.
- [ ] Artifact được promote theo digest, không build lại hoặc lấy tag trôi nổi sau khi scan.
- [ ] Quyền xóa/ghi đè artifact phát hành tách khỏi quyền upload thông thường.
- [ ] Có kiểm thử cache poisoning, artifact substitution, digest mismatch và cleanup failure.
- [ ] Audit liên kết cache, workspace, artifact, runner, run ID, principal và policy decision.
- [ ] Có quy trình cách ly cache/artifact nghi vấn, thu hồi credential và đánh giá release bị ảnh hưởng.

Cache có thể bị xóa và tạo lại mà không làm thay đổi kết quả đúng của pipeline; artifact cần được bảo vệ và xác minh vì các bước sau phụ thuộc vào đúng nội dung đó. Khi workspace được cô lập, cache được phân vùng theo trust tier, artifact được định danh bằng digest và promotion yêu cầu provenance cùng security gate hợp lệ, pipeline có thể tận dụng cache để tăng tốc mà vẫn giữ được tính toàn vẹn của sản phẩm phát hành.
