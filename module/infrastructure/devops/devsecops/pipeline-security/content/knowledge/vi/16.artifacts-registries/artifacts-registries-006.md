# Ngăn thay thế artifact sau khi đã được phê duyệt

Trong module **DEVSECOPS_PIPELINE_SECURITY**, một artifact có thể đã vượt qua review mã nguồn, kiểm tra dependency, quét lỗ hổng, xác minh provenance và được phê duyệt phát hành. Tuy nhiên, nếu nội dung trong registry có thể bị ghi đè, tag có thể trỏ sang digest khác hoặc pipeline triển khai lại resolve một tên tham chiếu mutable, hệ thống vẫn có thể đưa một artifact khác vào production sau khi quyết định phê duyệt đã được đưa ra.

Để ngăn tình huống này, quyết định phê duyệt phải gắn với **định danh nội dung bất biến**, thường là digest mật mã của artifact. Registry phải bảo vệ quyền ghi, xóa, retag và quản trị; pipeline phải promote cùng một artifact qua các môi trường; và hệ thống triển khai phải xác minh lại digest, chữ ký, provenance cùng kết quả security gate ngay tại thời điểm sử dụng. Tên package, version hoặc tag giúp con người tìm artifact, nhưng không thay thế digest khi cần chứng minh chính xác bytes nào đã được duyệt.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao tag, tên file và version label không đủ để định danh artifact đã được phê duyệt.
- Dùng digest bất biến để liên kết build, scan, approval, promotion và deployment.
- Thiết kế quyền registry để ngăn overwrite, delete, retag và thay đổi metadata trái phép.
- Promote cùng artifact giữa các repository/environment mà không build lại hoặc thay nội dung.
- Xác minh chữ ký, provenance, SBOM và security gate gắn với đúng digest.
- Phòng ngừa race condition và TOCTOU giữa lúc kiểm tra và lúc triển khai.
- Áp dụng admission/deployment policy, audit và quy trình ứng phó khi phát hiện artifact bị thay thế.

## 1. Rủi ro thay thế artifact sau phê duyệt

Artifact thường được lưu trong package registry, OCI registry, object storage hoặc hệ thống release. Nhiều hệ thống cho phép người dùng gắn tag hoặc version label vào một nội dung. Nếu chính sách registry không bảo vệ tính bất biến, cùng một tên có thể được dùng lại cho nội dung khác.

Ví dụ một pipeline thực hiện:

1. Build `service-api:2.8.0`.
2. Quét lỗ hổng và phê duyệt tag `service-api:2.8.0`.
3. Một tài khoản hoặc job khác ghi đè tag đó sang image khác.
4. Deployment lấy lại `service-api:2.8.0` theo tag.

Ở bước cuối, production có thể nhận nội dung chưa từng được quét hoặc phê duyệt. Kết quả kiểm tra ban đầu vẫn có thể hiển thị PASS vì nó được thực hiện trên digest cũ, trong khi tag hiện tại đã trỏ tới digest mới.

Các đường thay thế thường gặp:

- Publisher ghi đè version/package đã phát hành.
- Người có quyền quản trị xóa artifact rồi upload nội dung khác cùng tên.
- Tag OCI như `stable`, `release` hoặc `2.8.0` bị di chuyển sang digest khác.
- Pipeline scan theo tag nhưng deploy cũng theo tag ở thời điểm khác.
- Một mirror hoặc replication job nhận nội dung khác upstream mà không xác minh digest.
- Cache trả về bytes cũ hoặc bị đầu độc nhưng vẫn mang tên package quen thuộc.
- Build lại ở giai đoạn deploy tạo artifact mới nhưng vẫn dùng version label cũ.
- Metadata approval, chữ ký hoặc attestation bị thay thế cùng với artifact.
- Một tài khoản có quyền ghi rộng sửa manifest, alias hoặc release pointer sau khi phê duyệt.

Vấn đề cốt lõi là quyết định phê duyệt chưa gắn chặt với nội dung cụ thể, hoặc nội dung đã được duyệt không được kiểm tra lại tại nơi tiêu thụ.

## 2. Phân biệt tên tham chiếu và định danh nội dung

Tên artifact và digest phục vụ hai mục đích khác nhau. Tên dễ đọc và tiện cho người vận hành; digest xác định chính xác nội dung theo thuật toán hash.

| Định danh | Ví dụ | Tính chất | Cách sử dụng |
|---|---|---|---|
| Tên package | `service-api` | Có thể tồn tại qua nhiều version và nguồn | Tìm kiếm, hiển thị và phân loại. |
| Version | `2.8.0` | Có ý nghĩa phát hành nhưng có thể bị ghi đè nếu registry cho phép | Quản lý tương thích và release. |
| Tag | `stable`, `production`, `2.8.0` | Thường là con trỏ có thể thay đổi | Alias thuận tiện; không dùng làm bằng chứng duy nhất. |
| File path/URL | `releases/service-api.tar.gz` | Vị trí lưu trữ có thể phục vụ bytes khác theo thời gian | Truy cập artifact; cần xác minh digest sau khi tải. |
| Digest | `sha256:<DIGEST>` | Định danh nội dung cụ thể theo thuật toán hash | Liên kết approval, signature, scan, promotion và deploy. |

Một tag có thể tiếp tục tồn tại trong khi nội dung phía sau đã thay đổi. Ngược lại, cùng một digest có thể được tham chiếu bởi nhiều tag hoặc được copy qua nhiều repository. Vì vậy, hãy lưu cả tên/version để dễ quản lý và digest để kiểm soát tính toàn vẹn.

### OCI image reference

Ví dụ:

```text
registry.example.internal/team/service-api:2.8.0
registry.example.internal/team/service-api@sha256:<IMAGE_DIGEST>
```

Tham chiếu thứ nhất dùng tag. Tham chiếu thứ hai dùng digest. Với bước phê duyệt và triển khai, nên dùng digest đã được xác minh. Tag vẫn có thể được giữ để người dùng tìm kiếm hoặc xem release, nhưng không được quyết định nội dung thực tế sẽ chạy.

### Package và file archive

Với package manager hoặc file release, ghi digest của chính file đã tải và so sánh sau khi lấy từ registry. Không giả định URL hoặc version string đảm bảo bytes không thay đổi. Nếu package manager hỗ trợ lockfile có integrity/hash, kiểm tra giá trị đó và liên kết nó với hồ sơ phê duyệt.

## 3. Gắn phê duyệt với digest chính xác

Approval chỉ có ý nghĩa khi nó mô tả artifact cụ thể. Một record phê duyệt nên chứa:

- Tên package/image và version hiển thị.
- Digest artifact được phê duyệt.
- Repository/registry nguồn và namespace.
- Source commit và builder identity từ provenance.
- Kết quả chữ ký và provenance verification.
- SBOM và kết quả vulnerability/license scan gắn với digest.
- Security policy version và thời điểm đánh giá.
- Người hoặc workload phê duyệt, lý do và thời điểm.
- Environment hoặc phạm vi sử dụng được phép.
- Hạn hiệu lực hoặc điều kiện cần đánh giá lại nếu policy yêu cầu.

Không lưu quyết định chỉ dưới dạng “version 2.8.0 đã approved”. Nếu version label bị ghi đè, record đó không còn xác định được bytes nào đã được duyệt. Approval phải tham chiếu digest; khi digest thay đổi, cần một lần xác minh và quyết định mới.

### Mọi thay đổi nội dung đều tạo một đối tượng cần đánh giá lại

Nếu artifact được nén lại, chỉnh metadata, ký lại theo cách thay đổi bytes hoặc chuyển đổi định dạng, digest có thể thay đổi. Không được tự động áp dụng approval của digest cũ cho digest mới. Bước chuyển đổi cần có record liên kết input digest với output digest, công cụ thực hiện, builder identity và bằng chứng kiểm tra mới phù hợp.

## 4. Thiết kế quyền registry theo nhiệm vụ

Registry là ranh giới bảo mật của chuỗi phát hành. Một tài khoản có thể upload artifact không nên mặc nhiên được xóa package, ghi đè version, sửa tag release hoặc thay đổi policy xác minh.

Tách vai trò:

| Vai trò | Quyền phù hợp | Quyền không nên có mặc định |
|---|---|---|
| Build uploader | Upload artifact vào repository staging hoặc namespace của build run | Xóa release, ghi đè version đã phát hành, sửa quyền registry. |
| Release publisher | Publish digest đã được phê duyệt vào repository release | Sửa artifact bytes, bỏ qua security gate hoặc quản trị registry. |
| Consumer/deployer | Đọc artifact theo digest từ repository được phép | Upload, retag, delete hoặc thay đổi metadata phê duyệt. |
| Repository curator | Quarantine, promote hoặc deprecate theo policy | Thay nội dung artifact đã duyệt mà không tạo digest mới. |
| Registry administrator | Quản trị cấu hình, storage, replication và quyền | Dùng credential admin trong pipeline thông thường. |
| Security approver | Đọc bằng chứng và ghi quyết định approval | Thay bytes artifact hoặc tự cấp quyền publisher rộng. |

Các nguyên tắc phân quyền:

- Dùng identity riêng cho từng pipeline/service; không chia sẻ token publisher giữa nhiều repository.
- Tách quyền upload staging khỏi quyền publish release.
- Tách write khỏi delete, overwrite, retag và permission administration.
- Dùng token ngắn hạn hoặc workload identity; giới hạn repository, namespace và action.
- Không cấp quyền quản trị registry cho runner build hoặc deployment job.
- Yêu cầu approval độc lập cho thay đổi policy, retention, immutability và replication.
- Thu hồi identity của job/repository đã ngừng hoạt động.
- Audit mọi lần upload, overwrite, delete, retag, promote và thay đổi quyền.

Nếu nền tảng registry không thể tách riêng từng hành động, dùng repository riêng, service account riêng hoặc lớp promotion trung gian để thu hẹp phạm vi quyền. Không để credential có thể sửa artifact release xuất hiện trong job xử lý pull request hoặc mã chưa tin cậy.

## 5. Bật cơ chế bất biến trong registry và object storage

Khi nền tảng hỗ trợ, bật chính sách ngăn ghi đè version/tag phát hành. Cơ chế có thể mang tên immutable tags, immutable packages, write-once, retention lock hoặc object lock tùy hệ thống.

Thiết kế nên bảo đảm:

- Version release đã publish không thể bị ghi đè bằng bytes khác.
- Tag release được bảo vệ khỏi di chuyển ngoài quy trình được phê duyệt.
- Artifact đã phát hành không bị xóa bởi publisher thông thường.
- Metadata liên quan tới digest và approval có quyền ghi riêng.
- Object storage có versioning/retention phù hợp để giảm nguy cơ xóa hoặc thay thế.
- Backup và replication bảo toàn digest, metadata và bằng chứng xác minh.
- Quy trình break-glass có người phê duyệt, thời hạn và audit riêng.

Không phải mọi registry đều hỗ trợ bất biến tuyệt đối. Khi không có tính năng đó, cần kết hợp ACL chặt, repository release chỉ append, version naming không tái sử dụng, audit độc lập và xác minh digest ở consumer. Cần kiểm tra thực tế rằng API upload, delete, retag và administrative override không thể vượt qua policy.

### Không tái sử dụng version đã phát hành

Nếu phát hiện lỗi trong artifact `2.8.0`, không upload bytes đã sửa dưới cùng version đó. Tạo version mới hoặc release revision mới, tính digest mới, tạo provenance/attestation mới, chạy lại gate và phê duyệt lại. Việc giữ version bất biến giúp người tiêu thụ biết chính xác nội dung mà một version từng đại diện.

## 6. Build một lần, promote cùng artifact

Một nguyên tắc quan trọng là build artifact một lần trong môi trường được kiểm soát, sau đó promote chính artifact đó qua các môi trường. Không build lại source riêng cho staging và production nếu mục tiêu là đảm bảo production nhận đúng nội dung đã kiểm tra.

Luồng tham khảo:

1. Build tạo artifact và digest trong repository staging.
2. Tạo provenance, SBOM và chữ ký/attestation gắn với digest.
3. Chạy security gate trên đúng digest.
4. Ghi approval cho digest và environment được phép.
5. Promotion chuyển cùng nội dung sang repository hoặc namespace release.
6. Xác minh digest ở đích sau khi copy/replication.
7. Deployment lấy artifact bằng digest và kiểm tra lại bằng chứng.

Promotion nên là thao tác chuyển quyền truy cập hoặc sao chép nội dung đã xác minh, không phải chạy lại build script. Nếu copy giữa registry làm thay đổi manifest representation hoặc bytes, cần tính digest mới và tạo bằng chứng chuyển đổi liên kết với digest nguồn; không giả định digest cũ vẫn mô tả nội dung mới.

### Vì sao không build lại khi deploy?

Build lại có thể dùng dependency mới, toolchain khác, môi trường khác hoặc script đã thay đổi. Ngay cả khi source commit giống nhau, artifact tạo ra có thể không giống bản đã qua gate. Deploy stage nên nhận artifact đã được xác minh, không tự resolve lại dependency và biên dịch source.

## 7. Ngăn TOCTOU giữa scan và deploy

TOCTOU (time-of-check to time-of-use) xảy ra khi hệ thống kiểm tra một đối tượng ở thời điểm đầu nhưng sử dụng một đối tượng khác hoặc một phiên bản đã thay đổi ở thời điểm sau.

Ví dụ không an toàn:

1. Scanner quét `service-api:stable` và ghi PASS.
2. Tag `stable` bị chuyển sang digest khác.
3. Deployment kéo `service-api:stable`.
4. Production chạy digest chưa được quét.

Để phòng ngừa:

- Resolve tag thành digest ngay khi tiếp nhận artifact.
- Lưu digest đó trong kết quả scan, approval và release record.
- Không dùng lại tag mutable trong các bước promotion/deploy.
- Kiểm tra digest thực tế sau khi pull và trước khi khởi chạy.
- Xác minh chữ ký/provenance/attestation gắn với đúng digest.
- Nếu tag được dùng để tìm artifact, resolve một lần rồi truyền digest qua các bước tiếp theo.
- Khi digest thay đổi, invalidate approval và chạy lại các gate cần thiết.

Không để bước deploy tự lấy tag mới nhất sau khi bước approval hoàn tất. Deployment input phải là digest bất biến đã được chấp thuận.

## 8. Xác minh chữ ký và provenance tại thời điểm sử dụng

Xác minh ở bước build hoặc publish là cần thiết nhưng chưa đủ nếu artifact có thể bị thay thế sau đó. Consumer cần kiểm tra lại tại nơi tải hoặc triển khai.

Policy verification nên kiểm tra:

1. Digest của bytes nhận được khớp digest được ghi trong release/approval record.
2. Chữ ký artifact hoặc attestation hợp lệ theo trust anchor được quản lý.
3. Signer identity và issuer nằm trong allowlist.
4. Provenance subject khớp digest đang được sử dụng.
5. Source repository, commit và builder identity đáp ứng policy.
6. SBOM và scan result tham chiếu cùng digest.
7. Approval còn hiệu lực và áp dụng cho đúng environment/service.
8. Artifact không bị quarantine, revoke hoặc block sau thời điểm phê duyệt.

Chữ ký hợp lệ không tự chứng minh artifact đã được phê duyệt. Một artifact có thể được ký bởi một key hợp lệ nhưng không thuộc release workflow được phép. Cần xác minh signer identity, predicate/provenance và approval policy.

### Ví dụ Cosign với OCI image

Ví dụ sau minh họa việc xác minh chữ ký keyless trên một digest cụ thể:

```bash
cosign verify \
  --certificate-identity 'https://github.com/example-org/service-api/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' \
  registry.example.internal/team/service-api@sha256:<APPROVED_DIGEST>
```

Giá trị identity, issuer, registry và digest là chỗ giữ chỗ. Cần dùng danh tính phát hành thực tế đã được phê duyệt, kiểm tra cấu hình subject/claim của nền tảng và pin phiên bản công cụ xác minh. Sau khi xác minh chữ ký, tiếp tục kiểm tra provenance, approval và policy; không chỉ dựa vào exit code của lệnh ký/xác minh nếu policy cần thêm điều kiện.

## 9. Kiểm soát promotion giữa registry và môi trường

Promotion có thể xảy ra giữa repository staging và release, giữa registry vùng này và vùng khác, hoặc giữa các môi trường dev/test/staging/production. Mỗi lần chuyển cần giữ nguyên liên kết tới artifact đã phê duyệt.

Một promotion record nên ghi:

- Source repository/registry và destination repository/registry.
- Artifact name, version và digest trước khi chuyển.
- Digest sau khi chuyển và kết quả so sánh.
- Công cụ/service thực hiện promotion và identity của nó.
- Approval reference, policy version và environment được phép.
- Thời điểm, request ID và người/workload yêu cầu.
- Chữ ký/provenance/attestation được giữ nguyên hay tạo mới.
- Lý do chuyển đổi nếu representation hoặc metadata thay đổi.

### Promotion theo digest

Promotion API hoặc script cần nhận digest đã phê duyệt làm đầu vào. Không nhận tên tag rồi tự resolve một nội dung bất kỳ tại thời điểm chạy. Sau khi copy, đọc lại digest từ destination và xác minh nó khớp nguồn nếu nội dung không đổi.

Nếu registry destination tạo manifest khác hoặc chuyển media type, xác định rõ digest mới. Tạo record chuyển đổi được ký hoặc lưu trong audit, liên kết source digest với destination digest và nêu công cụ/phiên bản đã thực hiện. Security gate cần áp dụng cho digest cuối cùng sẽ được deploy.

### Promotion không được làm mất bằng chứng

Copy artifact mà bỏ chữ ký, provenance hoặc SBOM có thể làm consumer không thể xác minh nguồn. Nếu hệ thống registry không copy các referrer/attestation tự động, cần có bước chuyển chúng riêng và xác minh lại. Không đánh dấu promotion hoàn tất cho đến khi artifact và bằng chứng bắt buộc đều có mặt ở destination.

## 10. OCI image: manifest list và multi-architecture

Với OCI image đa kiến trúc, tag có thể trỏ tới một image index/manifest list, trong đó mỗi platform có manifest và layer digest riêng. Cần xác định digest nào đang được phê duyệt và runtime thực tế sẽ lấy manifest nào.

Các điểm cần kiểm tra:

- Digest của image index/list và danh sách platform được công bố.
- Digest của manifest cho từng platform được hỗ trợ.
- Chữ ký/provenance áp dụng cho index, từng manifest hoặc cả hai theo policy.
- Runtime target architecture và digest thực tế được pull.
- SBOM/scan result tương ứng với platform-specific image nếu nội dung khác nhau.
- Registry mirror có giữ nguyên index và child manifest hay thực hiện chuyển đổi.

Nếu chỉ phê duyệt digest của một platform nhưng production chạy platform khác, quyết định approval có thể không bao phủ image thực tế. Ghi rõ policy chọn index digest hay child manifest digest và xác minh đúng digest runtime sử dụng.

## 11. Package registry và artifact dạng file

Nguyên tắc digest áp dụng cho package manager và file release, không chỉ container image.

### Package version

- Bật immutable package/version nếu registry hỗ trợ.
- Không cho publisher ghi đè version đã phát hành.
- Dùng integrity hash/lockfile và xác minh bytes sau khi tải.
- Lưu signature/provenance reference cùng package digest.
- Tách quyền publish, yank/deprecate và delete.
- Với package đã bị thu hồi, ngăn pipeline resolve nó cho build mới theo policy.

### File release và archive

- Tạo digest cho từng file và manifest release.
- Ký manifest chứa danh sách tên file, kích thước, digest và metadata phát hành.
- Đặt artifact vào object storage có versioning/retention phù hợp.
- Không tái sử dụng URL release để phục vụ nội dung khác mà không tạo version/digest mới.
- Xác minh digest sau khi tải xuống từ CDN, mirror hoặc object store.
- Bảo vệ quyền xóa và thay metadata của object.

Một file có cùng tên và kích thước vẫn có thể chứa bytes khác. So sánh tên, version label hoặc kích thước không thay thế việc tính digest.

## 12. Bảo vệ metadata, tag và release pointer

Metadata cũng có thể bị thay đổi để khiến người dùng chọn nhầm artifact. Ví dụ, manifest release có thể trỏ tới digest khác; tag `production` có thể bị di chuyển; alias trong package index có thể thay đổi phiên bản mặc định.

Kiểm soát:

- Giới hạn quyền tạo/sửa tag, alias, channel và release manifest.
- Lưu lịch sử thay đổi metadata và audit log ở hệ thống độc lập.
- Ký release manifest hoặc lưu approval record gắn digest.
- Không cho pipeline consumer tự sửa tag release.
- Bảo vệ API quản trị và credential registry bằng MFA/SSO hoặc workload identity.
- Yêu cầu review độc lập khi đổi default channel hoặc retag artifact production.
- Cảnh báo khi tag/alias trỏ tới digest mới sau khi approval đã được ghi.
- Kiểm tra lại metadata và digest tại consumer, không tin cache metadata lâu dài.

Tag có thể vẫn được dùng cho trải nghiệm người dùng, nhưng hệ thống deploy nên nhận digest từ một release record đã được xác minh. Nếu người vận hành nhập tag, hệ thống cần resolve và hiển thị digest/approval trước khi thực hiện.

## 13. Cache, mirror và replication không được thay đổi artifact âm thầm

Cache và mirror có thể phục vụ artifact từ vị trí khác registry gốc. Chúng cần bảo toàn bytes và metadata xác minh.

Các yêu cầu:

- Cache key và record phải gắn với digest, không chỉ tên/tag.
- Kiểm tra digest sau khi lấy từ cache hoặc mirror.
- Tách cache theo trust tier và repository; không dùng cache ghi bởi job không tin cậy cho release.
- Mirror phải giữ hoặc chuyển tiếp chữ ký, provenance, SBOM và release metadata cần thiết.
- Replication cần ghi source/destination digest và trạng thái hoàn tất.
- Không cho mirror ghi đè version đã được khóa bất biến.
- Khi upstream hoặc source artifact bị revoke, cập nhật trạng thái ở mirror/cache và ngăn phân phối tiếp.
- Có quy trình purge/quarantine và audit khi phát hiện mismatch.

Nếu mirror thực hiện nén lại, chuyển media type hoặc chỉnh manifest, digest có thể thay đổi. Khi đó phải tạo record chuyển đổi và áp dụng kiểm tra cho nội dung đích. Không dùng checksum của upstream để xác nhận một bản đã bị biến đổi.

## 14. Admission control tại thời điểm triển khai

Kiểm tra ở pipeline có thể bị bỏ qua bởi một đường triển khai khác, một tài khoản quản trị hoặc một automation không dùng cùng workflow. Admission control giúp áp dụng policy ngay tại cluster hoặc nền tảng chạy workload.

Với Kubernetes hoặc nền tảng tương tự, policy có thể yêu cầu:

- Image reference phải dùng digest, không chỉ tag mutable.
- Registry phải thuộc allowlist.
- Chữ ký image phải hợp lệ theo signer identity được phép.
- Provenance phải chỉ ra repository, commit và builder nằm trong policy.
- Artifact phải có approval cho environment/namespace/service tương ứng.
- Image không ở trạng thái revoked/quarantined.
- Scan/attestation evidence phải gắn với đúng digest.
- Không chấp nhận image mới chưa được xác minh khi admission service không hoạt động, nếu policy yêu cầu fail closed.

Admission controller hoặc policy engine cần được bảo vệ như thành phần có đặc quyền. Giới hạn ai có thể sửa policy, tắt webhook hoặc tạo exception. Audit mọi quyết định allow/deny và thay đổi policy.

### Ví dụ manifest Kubernetes dùng digest

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-api
spec:
  template:
    spec:
      containers:
        - name: service-api
          image: registry.example.internal/team/service-api@sha256:<APPROVED_DIGEST>
```

Manifest tham chiếu digest đã được phê duyệt. Placeholder phải được thay bằng digest thực tế lấy từ release record. Admission policy vẫn cần xác minh chữ ký, provenance, registry và approval; việc viết digest vào YAML không tự chứng minh digest đó hợp lệ.

## 15. Phòng ngừa thay thế qua quyền quản trị và break-glass

Quyền quản trị registry thường có thể vượt qua các ràng buộc mà publisher thông thường không thể thay đổi. Vì vậy, cần bảo vệ cả thao tác quản trị và quy trình khẩn cấp.

- Dùng SSO/MFA và tài khoản quản trị cá nhân; không chia sẻ admin credential.
- Tách quyền quản trị storage, identity, retention và repository policy khi nền tảng hỗ trợ.
- Yêu cầu approval kép hoặc quy trình change management cho việc tắt immutability, xóa release hoặc thay trust policy.
- Giới hạn session quản trị, ghi audit và cảnh báo hành động bất thường.
- Break-glass phải có lý do, ticket/incident reference, người phê duyệt và thời hạn.
- Sau khi dùng break-glass, rà soát mọi artifact/tag/metadata bị tác động và xác minh digest.
- Xoay vòng credential nếu có nguy cơ bị lộ; thu hồi session và token không còn cần thiết.
- Thực hiện kiểm tra quyền định kỳ và loại bỏ admin account không dùng.

Không nên cho phép một người vừa thay đổi artifact, vừa sửa approval record và xóa audit về thao tác đó. Các chức năng này cần được tách hoặc có log bất biến độc lập.

## 16. Audit và phát hiện thay thế artifact

Audit cần ghi nhận mọi thao tác làm thay đổi khả năng tìm kiếm hoặc sử dụng artifact, không chỉ upload bytes.

Sự kiện cần lưu:

- Upload/publish: identity, repository, package/version, digest và source run.
- Tag/alias change: giá trị trước/sau và digest tương ứng.
- Overwrite/delete/undelete: actor, API, object version và lý do.
- Promotion/replication: source/destination, digest trước/sau, tool và approval reference.
- Signature/attestation: signer identity, subject digest và verifier result.
- Approval: người/workload phê duyệt, policy version, environment và thời điểm.
- Download/pull/deploy: consumer identity, digest thực tế, target và run/deployment ID.
- Policy/permission change: người sửa, quyền cũ/mới và approval.
- Quarantine/revoke: lý do, package/digest và phạm vi ảnh hưởng.

Gửi audit log tới hệ thống độc lập với registry và runner; giới hạn quyền sửa/xóa. Liên kết sự kiện bằng digest, request ID, run ID và deployment ID để truy vấn toàn bộ vòng đời artifact.

### Cảnh báo cần có

- Digest của tag release thay đổi sau khi đã được phê duyệt.
- Có overwrite/delete/retag trên repository phát hành.
- Publisher upload version đã tồn tại.
- Artifact được deploy có digest khác release approval.
- Replication/mirror trả digest khác source.
- Deployment pull bằng tag mutable hoặc không có digest trong release record.
- Attestation/approval bị xóa, thay thế hoặc không còn truy vấn được.
- Một tài khoản thường thực hiện thao tác quản trị hoặc break-glass ngoài quy trình.

## 17. Xử lý khi phát hiện artifact bị thay thế

Khi digest thực tế khác digest được phê duyệt, hãy coi đây là sự cố integrity cho tới khi xác minh được nguyên nhân.

1. **Dừng promotion/deploy:** chặn artifact và tag liên quan khỏi được sử dụng tiếp.
2. **Xác định digest:** thu thập digest đã phê duyệt, digest hiện tại trong registry và digest thực tế trên môi trường chạy.
3. **Bảo toàn bằng chứng:** lưu registry audit, tag history, object version, request ID, approval record, signature và deployment log.
4. **Cách ly:** chuyển artifact nghi vấn sang quarantine hoặc repository điều tra; ngăn consumer tải mới.
5. **Đánh giá phạm vi:** truy vấn mọi pipeline, environment và workload đã dùng digest bị ảnh hưởng.
6. **Kiểm tra quyền:** xác định identity đã upload, retag, delete hoặc sửa metadata; thu hồi token/session nghi bị lộ.
7. **Xác minh lại nguồn:** lấy artifact từ build store hoặc backup đáng tin, kiểm tra digest, signature và provenance.
8. **Khôi phục:** publish artifact đúng dưới version/release mới hoặc khôi phục object version theo quy trình được kiểm soát; không âm thầm tái sử dụng cùng version.
9. **Triển khai lại:** chỉ deploy digest đã xác minh và có approval mới nếu nội dung hoặc policy đã thay đổi.
10. **Khắc phục gốc:** sửa ACL, immutability, pipeline reference, admission policy, replication hoặc audit gap.

Nếu artifact đã chạy trong production, đánh giá theo quy trình incident response của môi trường đó. Không chỉ sửa tag để trỏ lại digest cũ rồi kết thúc sự cố; cần xác định ai đã thay đổi, artifact nào thực sự được chạy và liệu credential hoặc control plane có bị xâm nhập không.

## 18. Kiểm thử khả năng chống thay thế

Các kiểm soát cần được kiểm thử định kỳ bằng repository và artifact thử nghiệm, không thực hiện trên release production thật.

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Publisher thường cố ghi đè version đã phát hành | Registry từ chối thao tác và ghi audit. |
| Consumer cố retag artifact release | Không có quyền; request bị từ chối. |
| Tag mutable đổi digest sau scan | Gate/deploy phát hiện mismatch và dừng. |
| Artifact copy sang registry khác | Digest được xác minh lại; bằng chứng cần thiết vẫn truy vấn được. |
| Mirror trả bytes khác upstream | Digest mismatch, artifact bị quarantine và không được promote. |
| Approval record tham chiếu digest A nhưng deploy nhận digest B | Deployment bị từ chối. |
| Signature hợp lệ nhưng signer không nằm trong allowlist | Policy từ chối. |
| Artifact bị revoke sau khi approval | Consumer/admission chặn sử dụng mới theo policy. |
| Cache trả artifact cũ hoặc không rõ nguồn | Digest/approval check thất bại hoặc cache entry bị bỏ qua. |
| Registry admin dùng break-glass | Có approval, thời hạn, audit và hậu kiểm đầy đủ. |
| Deployment manifest dùng tag thay vì digest | Admission policy từ chối hoặc yêu cầu resolve/approval trước khi chạy. |

Kiểm thử nên xác nhận cả kết quả từ chối lẫn audit event được tạo. Một thao tác bị chặn nhưng không có log có thể làm giảm khả năng điều tra; một log PASS không chứng minh registry thực sự ngăn được overwrite.

## 19. Checklist ngăn thay thế artifact sau phê duyệt

- [ ] Mỗi artifact release có digest bất biến và record phê duyệt tham chiếu digest đó.
- [ ] Tag/version chỉ dùng làm alias; pipeline scan, promotion và deploy truyền digest cụ thể.
- [ ] Registry bật immutability/write-once hoặc có ACL và repository append-only tương đương.
- [ ] Quyền upload, publish, retag, overwrite, delete và administration được tách biệt.
- [ ] Publisher không thể sửa artifact đã phát hành hoặc approval record ngoài phạm vi.
- [ ] Build một lần; promote cùng artifact qua môi trường, không build lại ở deploy stage.
- [ ] Digest được xác minh sau upload, copy, replication, cache restore và pull.
- [ ] Chữ ký, provenance, SBOM và scan result gắn với đúng subject digest.
- [ ] Approval ghi signer/builder, source commit, policy version, environment và thời điểm.
- [ ] Deployment/admission xác minh digest, signer, provenance, approval và trạng thái revoke.
- [ ] OCI multi-architecture image xác định rõ index digest và platform manifest digest được phê duyệt.
- [ ] Mirror/cache bảo toàn hoặc liên kết lại bằng chứng; mismatch làm dừng promotion.
- [ ] Registry admin, break-glass và policy change được bảo vệ, phê duyệt và audit độc lập.
- [ ] Audit ghi upload, overwrite, delete, retag, promotion, pull, deploy và permission change.
- [ ] Có cảnh báo khi digest tag release đổi hoặc deployment dùng digest không khớp approval.
- [ ] Đã kiểm thử các trường hợp overwrite, retag, digest mismatch, revoked artifact và unauthorized signer.
- [ ] Có quy trình quarantine, điều tra, thu hồi credential và phục hồi artifact đúng.

Nếu một mục chưa đạt, ghi rõ registry/repository, artifact/version/digest, quyền hoặc bước pipeline bị ảnh hưởng, owner và thời hạn khắc phục. Ưu tiên các đường cho phép thay nội dung sau scan, bỏ qua approval hoặc deploy bằng tag mutable.

## Kết luận

Ngăn thay thế artifact sau khi phê duyệt đòi hỏi quyết định phát hành phải gắn với digest bất biến và được kiểm tra lại tại mọi điểm sử dụng. Registry cần giới hạn quyền upload, overwrite, retag, delete và quản trị; pipeline cần build một lần, promote cùng artifact và xác minh digest sau replication; deployment/admission phải kiểm tra chữ ký, provenance, approval và trạng thái revoke trên đúng digest sẽ chạy. Khi tag chỉ đóng vai trò alias, audit độc lập ghi lại toàn bộ vòng đời và các trường hợp mismatch đều bị chặn, tổ chức có thể bảo đảm production nhận đúng artifact đã được kiểm tra và phê duyệt trong pipeline CI/CD.
