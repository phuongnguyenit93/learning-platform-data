# Đối chiếu nguồn, chữ ký hoặc bằng chứng phát hành khi có

Trong module **DEVSECOPS_PIPELINE_SECURITY**, thành phần bên thứ ba có thể đi vào pipeline dưới dạng thư viện, package, action, plugin, image container, compiler, công cụ build hoặc binary tải trực tiếp. Mỗi thành phần đều có thể ảnh hưởng đến mã được thực thi và artifact cuối cùng. Tên package hoặc URL tải xuống chỉ cho biết nơi pipeline lấy dữ liệu; chúng chưa chứng minh nội dung đến từ nhà phát hành mong muốn hoặc không bị thay thế.

Trước khi sử dụng thành phần bên thứ ba, pipeline cần đối chiếu nguồn cung, định danh phiên bản và bằng chứng toàn vẹn phù hợp. Bằng chứng có thể là checksum được công bố qua kênh đáng tin cậy, chữ ký số, chữ ký tag/commit, provenance hoặc attestation của quy trình phát hành. Khi có chữ ký hoặc bằng chứng phát hành, phải xác minh danh tính ký và các thuộc tính liên quan theo policy; việc chữ ký hợp lệ tự nó không chứng minh phần mềm an toàn.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt xác minh nguồn tải, tính toàn vẹn nội dung, danh tính nhà phát hành và nguồn gốc quá trình build.
- Chọn bằng chứng phù hợp cho package, action, plugin, image container, archive và binary.
- Đối chiếu checksum, chữ ký số, chữ ký tag/commit và provenance/attestation trước khi sử dụng thành phần.
- Xác định trust anchor, danh tính ký, issuer, repository và workflow được phép.
- Thiết kế quy trình tiếp nhận thành phần, lưu bằng chứng và từ chối hoặc cách ly thành phần không xác minh được.
- Kiểm tra lại thành phần tại thời điểm build, publish và deploy để phát hiện thay đổi ngoài dự kiến.

## 1. Bốn câu hỏi khi tiếp nhận thành phần bên thứ ba

Không có một phép kiểm tra đơn lẻ trả lời được tất cả câu hỏi về nguồn gốc. Hãy tách các mục tiêu xác minh:

| Mục tiêu | Câu hỏi | Bằng chứng thường dùng |
|---|---|---|
| Nguồn cung (origin) | Thành phần được lấy từ nhà cung cấp, repository hoặc registry nào? | Registry/host được allowlist, namespace, repository ID, metadata nhà phát hành, kênh phát hành chính thức. |
| Định danh nội dung (integrity) | Bytes tải về có đúng nội dung đã được phê duyệt không? | Digest/checksum, lockfile, content-addressed reference, digest của image. |
| Danh tính nhà phát hành (authenticity) | Ai hoặc danh tính nào chịu trách nhiệm ký nội dung? | Chữ ký số, khóa công khai tin cậy, certificate identity, issuer và policy xác minh. |
| Nguồn gốc build (provenance) | Nội dung được tạo từ source, builder và quy trình nào? | Attestation/provenance, build identity, source commit, workflow, materials và subject digest. |

Ví dụ, tải package từ registry chính thức trả lời một phần câu hỏi về nguồn cung. So sánh SHA-256 giúp phát hiện nội dung khác với checksum đã biết. Xác minh chữ ký có thể liên kết nội dung với danh tính ký. Provenance có thể cho biết artifact được build từ repository và workflow nào. Các bằng chứng bổ sung cho nhau; không nên xem một bằng chứng là thay thế hoàn toàn các bằng chứng còn lại.

## 2. Xác minh nguồn tải và định danh phiên bản

Trước khi kiểm tra chữ ký hoặc checksum, cần xác định đúng thành phần và nguồn cung dự kiến. Kẻ tấn công có thể lợi dụng package gần giống tên, namespace không được kiểm soát, registry mirror sai cấu hình hoặc URL tải xuống bị thay đổi.

Khi tiếp nhận một thành phần, ghi nhận:

- Tên chuẩn, hệ sinh thái và namespace/package scope.
- Nhà phát hành hoặc tổ chức sở hữu repository.
- Registry, repository hoặc URL nguồn được phê duyệt.
- Phiên bản cụ thể, tag hoặc release ID.
- Digest nội dung hoặc image digest nếu có.
- Nền tảng/kiến trúc và biến thể binary cần dùng.
- Ngày phát hành, trạng thái hỗ trợ và thông tin bảo mật liên quan.
- Bằng chứng xác minh và policy đã áp dụng.

Ưu tiên registry và repository chính thức đã được tổ chức cho phép. Nếu dùng mirror hoặc proxy nội bộ, xác định cách mirror đồng bộ nội dung, giữ lại metadata/chữ ký và ghi nhận upstream. Không để thứ tự registry hoặc namespace resolution khiến package từ nguồn không mong muốn được chọn thay thế package nội bộ.

### Dùng phiên bản và định danh bất biến

- Pin dependency vào phiên bản cụ thể bằng lockfile hoặc cơ chế tương đương.
- Với action/plugin và tool build, ưu tiên commit SHA hoặc digest bất biến thay vì tag có thể di chuyển.
- Với container image, tham chiếu `image@sha256:...` khi cần bảo đảm đúng nội dung.
- Không dùng `latest`, `stable` hoặc branch mặc định làm định danh duy nhất cho thành phần nhạy cảm.
- Ghi nhận cả tên phiên bản lẫn digest để con người dễ đọc mà máy vẫn xác định được nội dung chính xác.
- Khi cập nhật phiên bản, tạo thay đổi có review và chạy lại các bước xác minh.

Pin một phiên bản giúp tránh nội dung thay đổi âm thầm giữa các lần build, nhưng không chứng minh phiên bản đó an toàn. Thành phần đã pin vẫn cần được kiểm tra nguồn, chữ ký, lỗ hổng và chính sách hỗ trợ.

## 3. Kiểm tra checksum và digest

Checksum hoặc digest là giá trị băm của nội dung. Khi tính digest từ file đã tải và so sánh với giá trị chuẩn đáng tin cậy, pipeline có thể phát hiện nội dung bị thay đổi hoặc tải nhầm.

Ví dụ tính SHA-256:

```bash
sha256sum vendor-tool.tar.gz
```

Trên PowerShell:

```powershell
Get-FileHash .\vendor-tool.zip -Algorithm SHA256
```

Kết quả phải được đối chiếu với checksum được nhà phát hành công bố qua kênh đã xác minh hoặc với digest đã được phê duyệt và lưu trong repository cấu hình. Nếu tải file và checksum từ cùng một endpoint đã bị chiếm quyền, kẻ tấn công có thể thay cả hai; phép so sánh khi đó không chứng minh được nguồn gốc.

### Lưu ý khi dùng checksum

- Ưu tiên SHA-256 hoặc thuật toán mạnh hơn theo policy hiện hành; không dùng MD5/SHA-1 làm bằng chứng bảo mật cho artifact mới.
- Lấy checksum qua kênh độc lập hoặc được ký, chẳng hạn trang release chính thức có chữ ký, metadata đã xác minh hoặc kho nội bộ được kiểm soát.
- Kiểm tra checksum đúng file, phiên bản, nền tảng và kiến trúc; không dùng checksum của archive khác.
- Với file nhiều nền tảng, lưu digest riêng cho từng artifact.
- Gắn digest vào lockfile, manifest hoặc hồ sơ thành phần để build sau có thể tái xác minh.
- Nếu checksum không khớp, dừng sử dụng, giữ bằng chứng và xác minh nguồn; không tự cập nhật checksum theo file vừa tải.

Checksum chứng minh bytes khớp với một giá trị tham chiếu. Nó không cho biết ai tạo file hoặc quy trình build có đáng tin cậy không, trừ khi chính giá trị checksum được xác thực bằng chữ ký hoặc một kênh tin cậy khác.

## 4. Xác minh chữ ký số

Chữ ký số liên kết nội dung hoặc metadata với một khóa ký. Để xác minh đúng, pipeline phải kiểm tra cả chữ ký và danh tính được phép sử dụng khóa đó.

Quy trình tổng quát:

1. Lấy artifact và chữ ký/attestation từ nguồn được xác định.
2. Xác định trust anchor: khóa công khai, certificate authority, identity provider hoặc danh tính ký được policy chấp nhận.
3. Xác minh chữ ký trên đúng nội dung hoặc digest.
4. Kiểm tra danh tính ký, issuer, thời hạn certificate và thông tin thu hồi nếu cơ chế hỗ trợ.
5. Đối chiếu repository, workflow, package name, tag hoặc release với nguồn đã phê duyệt.
6. Ghi lại kết quả xác minh, digest, danh tính ký và policy version.

Chữ ký hợp lệ chỉ cho biết dữ liệu được ký bởi một khóa hoặc danh tính tương ứng và chưa bị thay đổi sau khi ký. Nếu khóa bị đánh cắp, danh tính ký bị cấu hình quá rộng hoặc nhà phát hành bị xâm nhập, chữ ký vẫn có thể hợp lệ về mặt mật mã. Vì vậy, cần bảo vệ trust anchor, theo dõi sự cố của nhà phát hành và áp dụng policy về nguồn phát hành.

### Chữ ký khóa công khai và danh tính ký

Với chữ ký dựa trên khóa công khai, pipeline cần có khóa công khai hoặc certificate chain đáng tin cậy. Không tải khóa xác minh từ cùng một vị trí không xác thực với artifact rồi tự tin rằng nó đáng tin. Khóa cần được bootstrap từ nguồn quản trị tin cậy, có owner, fingerprint, thời hạn và quy trình thay đổi.

Với chữ ký keyless, danh tính ký có thể được xác minh qua certificate tạm thời và transparency log. Policy phải ràng buộc chính xác identity, issuer và ngữ cảnh phát hành, chẳng hạn repository và workflow. Không chấp nhận bất kỳ certificate hợp lệ nào chỉ vì nó được cấp bởi một issuer lớn.

### Ví dụ xác minh chữ ký blob bằng Cosign

Ví dụ sau minh họa xác minh blob đã ký keyless. Thay các giá trị giữ chỗ bằng artifact, chữ ký và danh tính thực tế đã được phê duyệt:

```bash
cosign verify-blob \
  --signature vendor-tool.sig \
  --certificate vendor-tool.pem \
  --certificate-identity 'https://github.com/vendor/project/.github/workflows/release.yml@refs/tags/vX.Y.Z' \
  --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' \
  vendor-tool.tar.gz
```

Ví dụ cần điều chỉnh theo cách nhà phát hành tạo chữ ký và phiên bản Cosign đang dùng. `certificate-identity` và `certificate-oidc-issuer` phải khớp danh tính phát hành đã được xác nhận độc lập; không sao chép identity chỉ từ tên file hoặc README của artifact chưa xác minh. Với chữ ký dùng khóa, hãy dùng public key được bootstrap an toàn và kiểm tra fingerprint theo policy.

## 5. Xác minh chữ ký tag và commit của mã nguồn

Một số dự án ký Git tag hoặc commit để liên kết mốc phát hành với danh tính maintainer. Điều này có thể giúp xác minh rằng tag/revision đến từ khóa hoặc danh tính được chấp nhận.

Ví dụ:

```bash
git verify-tag vX.Y.Z
git verify-commit <COMMIT_SHA>
```

Kết quả xác minh cần được đối chiếu với danh sách maintainer/key hoặc trust policy của tổ chức. Một tag được ký bởi khóa hợp lệ nhưng không thuộc maintainer được phê duyệt vẫn không đáp ứng policy. Đồng thời, chữ ký tag không chứng minh binary được build từ tag đó; cần provenance liên kết artifact digest với commit và builder.

Nếu dự án không ký tag/commit, hãy ghi nhận đây là bằng chứng không có sẵn và áp dụng các kiểm soát khác: repository chính thức, commit SHA đã review, checksum từ kênh đáng tin cậy, provenance từ hệ thống build được chấp nhận hoặc mirror nội bộ đã xác minh. Không tự tạo kết luận rằng thành phần an toàn chỉ vì không tìm thấy chữ ký.

## 6. Xác minh provenance và attestation phát hành

Provenance là mô tả có thể kiểm chứng về cách artifact được tạo ra. Attestation là bằng chứng được ký hoặc bảo vệ về một thuộc tính của subject, ví dụ digest artifact và nguồn gốc build. Provenance có thể bao gồm:

- Subject: tên và digest của artifact được mô tả.
- Source: repository, commit SHA, tag hoặc revision đầu vào.
- Builder: hệ thống và danh tính thực hiện build.
- Build definition: workflow, pipeline, build type hoặc cấu hình build.
- Materials: dependency, toolchain hoặc đầu vào quan trọng.
- Invocation: tham số, trigger và ngữ cảnh chạy cần thiết.
- Metadata: thời điểm, run ID, thông tin liên kết và phiên bản schema.

Khi xác minh provenance, không chỉ kiểm tra “có file attestation”. Cần xác minh chữ ký/danh tính tạo attestation, subject digest khớp artifact đang dùng, repository/commit đúng, builder nằm trong allowlist, workflow được phê duyệt và materials đáp ứng policy.

### Các câu hỏi khi đánh giá provenance

1. Attestation mô tả đúng digest của file/image/package đang được cài đặt không?
2. Ai tạo attestation và danh tính đó có được tin cậy không?
3. Builder có phải dịch vụ build được quản lý, không phải runner tùy ý không?
4. Source repository và commit có đúng upstream đã phê duyệt không?
5. Workflow/build definition có nằm trong phạm vi policy không?
6. Dependency và toolchain có được ghi nhận đủ để đánh giá rủi ro không?
7. Attestation có được ký và lưu theo cách chống thay thế không?
8. Có bằng chứng nào cho thấy artifact đã được kiểm tra hoặc release được phê duyệt không?

Provenance không tự chứng minh source code là vô hại. Nó giúp xác định nguồn và quy trình tạo artifact để người tiêu thụ áp dụng policy. Một builder đáng tin vẫn có thể build mã độc nếu source đã bị xâm nhập hoặc review thất bại.

### Ví dụ xác minh GitHub artifact attestation

Với artifact được phát hành qua GitHub và có attestation tương ứng, có thể dùng GitHub CLI để xác minh theo repository dự kiến:

```bash
gh attestation verify ./vendor-tool.tar.gz --repo vendor/project
```

Đây là ví dụ minh họa; cần kiểm tra phiên bản GitHub CLI, loại artifact và dạng attestation mà nhà phát hành cung cấp. Kết quả phải được đánh giá theo repository, workflow, source digest và policy của tổ chức. Nếu artifact được lấy từ một nguồn khác hoặc cần ràng buộc chặt hơn, cấu hình thêm điều kiện xác minh mà công cụ hỗ trợ hoặc dùng policy engine để kiểm tra predicate.

## 7. Xác minh container image

Container image thường được tham chiếu bằng registry, repository và tag. Tag có thể thay đổi, vì vậy cần lấy digest và xác minh chữ ký/attestation cho đúng digest đó.

Quy trình đề xuất:

1. Xác định registry và repository image được phép.
2. Resolve tag thành digest và ghi lại digest.
3. Tải metadata/chữ ký/attestation từ registry hoặc transparency log theo cơ chế nhà phát hành.
4. Xác minh chữ ký và danh tính ký, bao gồm issuer và repository/workflow nếu keyless.
5. Xác minh provenance gắn với digest; kiểm tra source commit, builder và build definition.
6. Quét image và đánh giá SBOM/lỗ hổng theo security gate.
7. Triển khai bằng digest đã xác minh, không resolve lại tag mutable ở production.

Ví dụ Cosign cho image keyless:

```bash
cosign verify \
  --certificate-identity 'https://github.com/vendor/project/.github/workflows/release.yml@refs/tags/vX.Y.Z' \
  --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' \
  registry.example.com/vendor/tool@sha256:<IMAGE_DIGEST>
```

Các giá trị identity, issuer, registry và digest là chỗ giữ chỗ. Policy cần xác định chính xác danh tính nhà phát hành. Xác minh chữ ký image không thay thế quét lỗ hổng, kiểm tra cấu hình runtime hoặc xác minh nguồn của base image.

## 8. Xác minh package và thư viện theo hệ sinh thái

Các hệ sinh thái package có cơ chế khóa phiên bản, checksum, chữ ký hoặc provenance khác nhau. Hãy sử dụng cơ chế chính thức của hệ sinh thái và bổ sung policy nội bộ.

| Hệ sinh thái | Cơ chế thường dùng | Điểm cần xác minh |
|---|---|---|
| npm | `package-lock.json`, integrity hash, registry policy và provenance nếu nhà phát hành cung cấp | Package name/scope, registry, version, integrity và publisher identity. |
| Python/PyPI | Hash trong requirements/lockfile, trusted publisher/provenance khi có, signature/attestation theo dự án | Index nguồn, package/version, wheel/sdist digest và nguồn phát hành. |
| Maven/Gradle | Repository allowlist, checksum, PGP signature hoặc metadata tương ứng | Group/artifact/version, repository, signing key và dependency resolution. |
| NuGet | Package source mapping, lock file, signature validation | Package ID, feed, signer và policy trust của certificate. |
| Go modules | `go.sum`, module proxy/checksum database | Module path, version, checksum và nguồn module. |
| RubyGems | Gem checksum/signature khi có và Gemfile.lock | Gem name, source, version và thông tin signer nếu dự án cung cấp. |
| Container/OCI | Digest, Cosign signature, provenance/attestation | Registry, repository, digest, signer identity và builder. |

Không phải mọi package đều có chữ ký hoặc provenance. Khi bằng chứng không có, hãy ghi nhận rõ và dùng tổ hợp kiểm soát khác: nguồn registry được duyệt, lockfile/hash, review dependency, quét lỗ hổng, mirror nội bộ và quy trình phê duyệt phiên bản. Với thành phần có quyền thực thi cao như compiler, build plugin hoặc action, có thể áp dụng ngưỡng chấp nhận nghiêm ngặt hơn.

### Lockfile và hash không thay thế việc kiểm tra nhà phát hành

Lockfile giúp cố định phiên bản và đôi khi chứa hash nội dung. Nó không tự xác nhận nhà phát hành hoặc quy trình build. Nếu lockfile được cập nhật bởi một thay đổi độc hại, pipeline có thể lặp lại chính xác một package không mong muốn. Vì vậy, thay đổi lockfile cần review, kiểm tra nguồn registry và bằng chứng phát hành phù hợp.

## 9. Action, plugin và công cụ build

Action và plugin có thể chạy trực tiếp trong job CI, thường với quyền token, secret và filesystem của job. Compiler, build tool và plugin cũng có thể thực thi mã trong lúc cài đặt hoặc build. Đây là nhóm thành phần cần chú ý đặc biệt vì chúng tham gia vào môi trường có quyền.

Trước khi dùng action/plugin:

- Xác minh repository nguồn và nhà phát hành; tránh bản sao hoặc fork không được phê duyệt.
- Kiểm tra release/tag, commit SHA và lịch sử thay đổi.
- Pin theo commit SHA đầy đủ hoặc digest bất biến; không chỉ pin tag có thể di chuyển.
- Xác minh chữ ký tag/commit hoặc attestation nếu dự án cung cấp.
- Đọc quyền mà action yêu cầu, network destination, script cài đặt và hook hậu xử lý.
- Kiểm tra dependency bắc cầu, binary tải trong runtime và hành vi gửi telemetry.
- Giới hạn permission của job; action không nên nhận token/secret rộng hơn nhu cầu.
- Theo dõi advisory, compromise notice và thay đổi owner/repository.

Pin action theo SHA bảo đảm pipeline tham chiếu một commit cụ thể. Nó không chứng minh commit đó do maintainer mong muốn tạo ra hoặc không chứa mã độc. Khi có chữ ký/provenance, hãy xác minh thêm; khi không có, cần review source, lịch sử, owner và mức quyền của job.

### Công cụ tải binary trực tiếp

Nếu pipeline tải một binary từ URL:

1. Dùng URL HTTPS của nguồn chính thức đã allowlist.
2. Pin phiên bản và nền tảng/kiến trúc.
3. Tải checksum và chữ ký từ nguồn đã xác minh.
4. Xác minh checksum/chữ ký trước khi giải nén hoặc thực thi.
5. Kiểm tra archive path và nội dung trước khi cài đặt.
6. Ghi digest và nguồn vào manifest build.

Không chạy `curl | sh` hoặc tải script rồi thực thi ngay mà không kiểm tra nội dung và nguồn. Nếu nhà phát hành chỉ cung cấp script cài đặt, hãy pin revision, review nội dung, xác minh chữ ký nếu có và chạy trong runner cách ly với quyền tối thiểu.

## 10. Xử lý khi không có chữ ký hoặc provenance

Không phải nhà phát hành nào cũng ký artifact hoặc phát hành attestation. Việc thiếu bằng chứng cần được phân loại, không được tự động coi là bằng chứng giả mạo và cũng không được bỏ qua mà không có quyết định.

Một quy trình ngoại lệ có thể gồm:

1. Ghi rõ loại bằng chứng không có: chữ ký, checksum độc lập, provenance hay release approval.
2. Xác minh nguồn chính thức, repository, maintainer và kênh phát hành.
3. Cố định phiên bản và digest; lưu checksum đã được đối chiếu qua kênh tin cậy.
4. Review source/release notes, lịch sử thay đổi, issue/advisory và dependency quan trọng.
5. Quét mã, dependency, malware và license theo policy.
6. Đánh giá quyền thực thi của thành phần; plugin/build tool có thể cần kiểm soát nghiêm hơn thư viện chỉ được link vào ứng dụng.
7. Yêu cầu owner và người phê duyệt chấp nhận rủi ro, nêu lý do và thời hạn rà soát lại.
8. Ưu tiên mirror nội bộ, kiểm tra lại digest và giám sát thay đổi của nhà phát hành.

Với thành phần quan trọng có thể ảnh hưởng tới production, tổ chức có thể từ chối sử dụng nếu không có bằng chứng tối thiểu theo policy. Ngoại lệ cần có phạm vi, owner, kiểm soát bù trừ và ngày hết hạn; không biến thiếu bằng chứng thành trạng thái được chấp nhận vĩnh viễn.

## 11. Tích hợp xác minh vào pipeline

Việc xác minh cần chạy tự động tại thời điểm dependency được giải quyết, artifact được tạo và trước khi publish/deploy. Không nên chỉ kiểm tra một lần khi thêm dependency rồi giả định mọi lần build sau đều dùng cùng nội dung.

| Giai đoạn | Kiểm tra | Kết quả cần lưu |
|---|---|---|
| Tiếp nhận dependency | Nguồn registry, namespace, phiên bản, lockfile/hash, chữ ký/provenance nếu có | Component identity, source URL, version, digest và bằng chứng. |
| Build | Xác minh lại dependency/toolchain; kiểm tra action/plugin và binary tải về | Build input manifest, digest, builder identity và kết quả xác minh. |
| Tạo artifact | Tạo digest, SBOM, provenance và chữ ký theo policy | Artifact digest, subject, signer và attestation. |
| Security gate | Kiểm tra nguồn, chữ ký, provenance, lỗ hổng, license và policy | Pass/fail, ngoại lệ, policy version và lý do. |
| Publish | Xác minh lại artifact và quyền publisher | Package/version/digest, registry và publish identity. |
| Deploy | Xác minh digest, chữ ký, provenance và approval | Digest triển khai, target, approver, deployment identity và kết quả. |

### Gate phải từ chối khi không xác minh được bằng chứng bắt buộc

Với điều kiện bắt buộc như digest khớp, chữ ký hợp lệ, danh tính ký đúng hoặc provenance đúng nguồn, pipeline nên fail closed: không publish hoặc deploy khi không thể xác minh. Lỗi kết nối tới transparency log, registry hoặc identity provider không nên được hiểu thành xác minh thành công.

Nếu policy cho phép thành phần không có chữ ký, phải có rule ngoại lệ rõ ràng theo component và owner. Không dùng một flag chung như `skip-signature-check=true` cho toàn workflow. Ghi lại quyết định, người phê duyệt, thời hạn và các kiểm soát bù trừ.

## 12. Bảo vệ trust anchor và dữ liệu xác minh

Hệ thống xác minh chỉ đáng tin khi trust anchor và policy được bảo vệ. Nếu kẻ tấn công có thể thay public key, sửa danh sách identity được phép hoặc thay policy verify, pipeline có thể chấp nhận artifact giả mạo.

Các biện pháp cần có:

- Lưu public key/fingerprint và policy trong repository hoặc hệ thống cấu hình được review độc lập.
- Giới hạn ai có quyền thêm, xóa hoặc thay trust anchor.
- Theo dõi rotation, expiration và revocation của key/certificate.
- Bảo vệ OIDC issuer/audience và danh tính ký; không chấp nhận certificate chỉ dựa trên issuer chung.
- Lưu transparency log reference, attestation và kết quả verify trong kho audit có quyền hạn chế.
- Tách người quản trị registry, người quản trị trust policy và người phê duyệt release khi phù hợp.
- Khi nhà phát hành thông báo khóa bị lộ, đánh giá lại artifact đã ký trong khoảng thời gian ảnh hưởng.
- Không tải public key mới từ cùng một kênh chưa xác minh với artifact rồi tự động tin cậy.

### Xử lý rotation và thu hồi khóa

Khi khóa ký được xoay vòng, xác định thời điểm khóa cũ/ngày hiệu lực, fingerprint mới và artifact nào được ký bằng từng khóa. Policy có thể chấp nhận khóa cũ cho artifact phát hành trước một mốc nhất định nếu có lý do và bằng chứng; nhưng phải từ chối khóa bị thu hồi hoặc có dấu hiệu compromise theo quy trình tổ chức.

Không xóa khóa cũ khỏi inventory mà không lưu fingerprint, thời gian sử dụng và trạng thái thu hồi. Những dữ liệu này cần cho điều tra và xác minh artifact lịch sử.

## 13. Kịch bản tấn công và cách phòng ngừa

| Kịch bản | Điểm yếu | Kiểm soát trọng tâm |
|---|---|---|
| Package giả mạo có tên gần giống | Chỉ kiểm tra tên, không kiểm tra namespace/registry | Registry allowlist, package source mapping, review dependency và lockfile. |
| File tải về bị thay thế | Không kiểm tra digest hoặc checksum lấy cùng kênh không tin cậy | Digest được phê duyệt, checksum qua kênh độc lập và chữ ký. |
| Tag release bị di chuyển | Pipeline dùng tag mutable | Pin commit SHA/digest và xác minh chữ ký tag/commit. |
| Khóa nhà phát hành bị lộ | Chỉ kiểm tra chữ ký hợp lệ | Trust policy, theo dõi compromise/revocation, provenance và đánh giá nguồn phát hành. |
| Action độc hại được phát hành dưới tag cũ | Pin theo tag thay vì commit SHA | Pin SHA, review diff và xác minh chữ ký/provenance nếu có. |
| Artifact không có liên kết tới source | Chỉ kiểm tra checksum | Yêu cầu provenance gắn subject digest với repository, commit và builder. |
| Attestation hợp lệ nhưng từ workflow không được phép | Chỉ kiểm tra chữ ký, không kiểm tra identity/predicate | Policy ràng buộc signer, issuer, source, workflow và build type. |
| Registry mirror bị cấu hình sai | Không xác minh upstream và digest | Kiểm soát mirror, audit đồng bộ và xác minh nội dung sau mirror. |
| Thành phần không có chữ ký được tự động chấp nhận | Không có ngoại lệ/owner | Quy trình exception có scope, lý do, kiểm soát bù trừ và thời hạn. |

Một thành phần có thể vượt qua checksum nhưng vẫn độc hại ngay từ lúc phát hành. Một chữ ký hợp lệ có thể đến từ danh tính bị chiếm quyền. Một provenance chính xác có thể cho thấy artifact được build từ source đã bị xâm nhập. Vì vậy, xác minh nguồn gốc phải phối hợp với review mã, quản lý dependency, quét lỗ hổng, security gate và kiểm toán phát hành.

## 14. Bằng chứng cần lưu cho mỗi thành phần

Để có thể điều tra và tái xác minh, lưu hồ sơ thành phần theo định danh bất biến. Không chỉ lưu tên và phiên bản.

Một record nên có:

- Tên, namespace, phiên bản và loại thành phần.
- Nguồn tải, registry/repository và nhà phát hành.
- Digest/checksum, thuật toán và file/variant được kiểm tra.
- Chữ ký, certificate identity, issuer, fingerprint hoặc trust anchor đã dùng.
- Provenance/attestation reference, subject digest, source commit và builder identity.
- Thời điểm xác minh, công cụ và phiên bản công cụ, policy version.
- Kết quả: pass, fail, unavailable hoặc exception.
- Người/nhóm phê duyệt ngoại lệ và ngày hết hạn nếu có.
- Workflow/run ID, commit SHA và artifact nào đã sử dụng thành phần.

Không lưu private key hoặc secret value trong hồ sơ. Bảo vệ metadata xác minh khỏi bị sửa; khi artifact được promote qua nhiều môi trường, giữ nguyên liên kết tới cùng digest và bằng chứng gốc.

## 15. Checklist đối chiếu nguồn và bằng chứng phát hành

- [ ] Đã xác định tên chuẩn, namespace, nhà phát hành, registry/repository và phiên bản cụ thể.
- [ ] Nguồn tải nằm trong allowlist; mirror/proxy có upstream và cơ chế xác minh rõ ràng.
- [ ] Thành phần được pin bằng version lock, commit SHA hoặc digest bất biến phù hợp.
- [ ] Checksum được đối chiếu với nguồn tham chiếu đáng tin cậy, không lấy và tin cả artifact lẫn checksum từ cùng kênh không xác thực.
- [ ] Chữ ký được xác minh trên đúng nội dung/digest và danh tính ký/issuer nằm trong policy.
- [ ] Chữ ký tag/commit được kiểm tra với maintainer/key được phê duyệt nếu dự án cung cấp.
- [ ] Provenance/attestation được xác minh về signer, subject digest, source repository/commit, builder và workflow.
- [ ] Action/plugin/tool build được pin, review mã và kiểm tra quyền, dependency cùng hook hậu xử lý.
- [ ] Image container được tham chiếu bằng digest và xác minh chữ ký/provenance trước deploy.
- [ ] Thành phần thiếu chữ ký/provenance có đánh giá rủi ro, owner, ngoại lệ có thời hạn và kiểm soát bù trừ.
- [ ] Security gate từ chối khi bằng chứng bắt buộc không hợp lệ hoặc không thể xác minh.
- [ ] Trust anchor, public key, identity policy và quy trình rotation/revocation được bảo vệ.
- [ ] Hồ sơ lưu digest, nguồn, danh tính ký, provenance, policy version, run ID và kết quả xác minh.
- [ ] Artifact được kiểm tra lại trước publish/deploy; không dựa vào tag mutable hoặc kết quả cũ không gắn digest.

Nếu một mục chưa đạt, ghi rõ component, nguồn, bằng chứng thiếu/sai, workflow và artifact bị ảnh hưởng, owner và biện pháp cần hoàn thành trước khi sử dụng hoặc phát hành.

## Kết luận

Đối chiếu nguồn, checksum, chữ ký và provenance giúp pipeline biết thành phần bên thứ ba đến từ đâu, nội dung có bị thay đổi không, ai ký và artifact được tạo bằng quy trình nào. Hãy xác minh đúng digest, danh tính ký và builder theo policy; pin phiên bản bất biến; lưu bằng chứng; và từ chối phát hành khi điều kiện bắt buộc không đạt. Khi chữ ký hoặc provenance không có, ghi nhận rõ khoảng trống và áp dụng quy trình ngoại lệ có thời hạn cùng kiểm soát bù trừ. Các bước này cần kết hợp với review, quét lỗ hổng và quyền tối thiểu để giảm rủi ro từ dependency, action, plugin, image và công cụ build trong toàn bộ pipeline CI/CD.
