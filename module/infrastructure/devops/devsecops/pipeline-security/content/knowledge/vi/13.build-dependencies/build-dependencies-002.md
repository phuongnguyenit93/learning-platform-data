# Khóa phiên bản và xác minh toàn vẹn gói tải về

Trong `DEVSECOPS_PIPELINE_SECURITY`, pipeline thường tải thư viện, compiler, action, plugin, container image và công cụ build từ registry hoặc hệ thống phân phối bên ngoài. Nếu chỉ khai báo một khoảng phiên bản hoặc dùng tag có thể thay đổi, cùng một commit có thể nhận nội dung khác nhau ở các lần chạy. Nếu không xác minh tính toàn vẹn, một gói bị thay thế trên đường truyền hoặc tại nguồn phân phối có thể được đưa vào runner và ảnh hưởng tới mã nguồn, artifact hoặc bước phát hành.

Khóa phiên bản và xác minh toàn vẹn giải quyết hai câu hỏi liên quan nhưng khác nhau: **pipeline định sử dụng phiên bản nào** và **các byte được tải về có đúng là nội dung đã được chấp nhận hay không**. Khóa phiên bản giúp kết quả phân giải dependency có thể dự đoán; checksum/digest giúp phát hiện nội dung không khớp; chữ ký và provenance cung cấp bằng chứng về nguồn phát hành và quy trình tạo gói. Không một cơ chế đơn lẻ nào thay thế hoàn toàn các cơ chế còn lại.

## 1. Vì sao cần khóa phiên bản

Một dependency được khai báo bằng khoảng phiên bản như `>=2.0`, `^4.1` hoặc tag `latest` có thể được phân giải thành phiên bản khác ở những lần build khác nhau. Khi nhà phát hành phát hành bản mới, registry cập nhật metadata hoặc một tag bị di chuyển, pipeline có thể tải nội dung khác dù commit ứng dụng không thay đổi.

Hệ quả có thể gồm:

- Build không tái lập: cùng source commit tạo ra dependency graph hoặc artifact khác nhau.
- Regression: phiên bản mới thay đổi API, hành vi mặc định hoặc tương thích mà test chưa phát hiện.
- Supply-chain compromise: phiên bản hoặc tag bị thay thế có thể đưa mã độc vào build.
- Khó điều tra: không thể xác định chính xác package nào đã được sử dụng trong artifact phát hành.
- Bỏ qua kiểm soát: một thay đổi dependency xảy ra do resolver tự chọn phiên bản mới mà không có pull request review.

Khóa phiên bản giúp xác định rõ package và phiên bản mà pipeline cần dùng. Tuy nhiên, một phiên bản cụ thể vẫn có thể bị phân phối lại hoặc bị compromise nếu nguồn không bảo vệ nội dung. Vì vậy, cần kết hợp pinning với integrity verification và nguồn phân phối được quản lý.

## 2. Phân biệt các cơ chế định danh và xác minh

| Cơ chế | Nó chứng minh điều gì | Giới hạn |
|---|---|---|
| Version pin | Chọn một phiên bản cụ thể theo quy ước của hệ sinh thái | Không tự chứng minh artifact tải về là đúng hoặc publisher hợp lệ. |
| Lockfile | Ghi lại phiên bản được phân giải và metadata integrity theo package manager | Cần được cập nhật có review; hiệu quả phụ thuộc hệ sinh thái và chế độ restore. |
| Checksum/hash | Nội dung hiện tại có khớp digest mong đợi hay không | Nếu checksum lấy từ cùng nguồn bị xâm nhập, kẻ tấn công có thể thay cả gói lẫn checksum. |
| Chữ ký số | Nội dung được ký bởi khóa tương ứng với chữ ký đã xác minh | Cần tin cậy đúng khóa, publisher identity và quy trình quản lý khóa. |
| Provenance/attestation | Artifact được tạo từ nguồn, builder và quy trình được khai báo | Cần xác minh attestation, signer/builder identity và policy; chỉ có file provenance chưa đủ. |
| SBOM | Thành phần nào được khai báo trong artifact/image | Không chứng minh package an toàn hoặc không bị sửa đổi. |
| Reproducible build | Có thể tái tạo artifact tương đương từ đầu vào đã xác định | Cần môi trường/build process phù hợp; không thay thế xác minh nguồn và chữ ký. |

Một quy trình tốt xác định phiên bản, khóa kết quả phân giải, xác minh nội dung và kiểm tra nguồn gốc theo mức rủi ro. Với công cụ có quyền cao trên runner hoặc trong job publish/deploy, cần mức xác minh mạnh hơn so với package chỉ dùng trong test sandbox.

## 3. Khóa phiên bản trực tiếp và dependency bắc cầu

Dependency trực tiếp được khai báo trong manifest của dự án. Dependency bắc cầu được package khác kéo vào. Nếu chỉ khóa package trực tiếp, dependency bắc cầu vẫn có thể thay đổi theo metadata của registry hoặc resolver.

Các nguyên tắc:

- Ghim phiên bản trực tiếp theo quy ước phù hợp với package manager.
- Commit lockfile vào repository nếu hệ sinh thái hỗ trợ và dự án sử dụng lockfile.
- Dùng chế độ cài đặt/restore tôn trọng lockfile và thất bại khi manifest cùng lockfile không nhất quán.
- Không tái tạo lockfile tự động trong job phát hành; thay đổi lockfile phải đi qua pull request review.
- So sánh toàn bộ dependency graph trước và sau khi nâng cấp.
- Kiểm tra nguồn registry, integrity metadata và license của dependency bắc cầu.
- Hạn chế dependency không cần thiết; mỗi package mới làm tăng mã được đưa vào build.

### Khoảng phiên bản và phiên bản chính xác

Các cú pháp như `^`, `~`, `>=`, wildcard hoặc tag có thể cho phép resolver chọn phiên bản khác. Chúng hữu ích cho thư viện phát triển nhưng không nhất thiết phù hợp với mọi pipeline. Trong môi trường build/release, lockfile cần ghi nhận phiên bản thực tế; công cụ cài đặt phải chạy ở chế độ locked/frozen để không tự thay đổi kết quả phân giải.

Không nên hiểu pinning là giữ phiên bản mãi mãi. Phiên bản được ghim vẫn cần được cập nhật theo quy trình có kiểm soát để nhận bản vá bảo mật và sửa lỗi. Mục tiêu là thay đổi dependency có chủ đích, được review và truy vết, thay vì để thay đổi xảy ra ngầm trong mỗi lần build.

## 4. Lockfile và chế độ cài đặt bất biến

Lockfile là bản ghi của dependency resolution. Nó thường bao gồm phiên bản chính xác, nguồn tải và hash/integrity metadata. Pipeline nên dùng chế độ cài đặt không tự điều chỉnh lockfile.

| Hệ sinh thái | Tệp/cơ chế thường dùng | Chế độ hoặc kiểm tra cần cân nhắc |
|---|---|---|
| Node.js/npm | `package-lock.json` hoặc lockfile tương ứng | `npm ci` cài theo lockfile và thất bại nếu manifest không khớp; kiểm tra integrity metadata của package. |
| Python/pip | Requirements/constraints và hash trong requirements | `--require-hashes` yêu cầu hash cho các package được cài theo chế độ hash-checking; cần pin toàn bộ dependency phù hợp. |
| Go | `go.mod`, `go.sum` | `go mod verify` kiểm tra module cache đã tải theo checksum được ghi; quản lý `GOSUMDB`/proxy theo policy. |
| .NET/NuGet | `packages.lock.json` | Dùng locked restore mode để không tự cập nhật dependency resolution. |
| Container | Image reference | Dùng digest `@sha256:...` thay cho tag trôi nổi trong job nhạy cảm. |
| Git dependency/action | Commit reference | Ghim commit SHA bất biến; xác minh repository và nguồn phát hành. |
| Maven/Gradle | Dependency lock/verification metadata theo công cụ | Bật dependency locking hoặc dependency verification; quản lý checksum/signature từ repository tin cậy. |

Các khả năng và cú pháp thay đổi theo phiên bản công cụ. Hãy xác minh tài liệu của package manager đang dùng và thử hành vi khi lockfile thiếu, bị sửa hoặc không đồng bộ. Không giả định rằng chỉ commit lockfile là đủ nếu job vẫn chạy lệnh có thể tự cập nhật nó.

## 5. Xác minh checksum và digest

Hash như SHA-256 tạo dấu vân tay của nội dung. Khi tải package hoặc binary, tính hash của file và so sánh với giá trị mong đợi lấy từ nguồn được tin cậy. Nếu hai giá trị khác nhau, dừng pipeline và điều tra; không tự tải lại nhiều lần rồi bỏ qua mismatch.

Ví dụ trên Linux:

```bash
sha256sum tool.tar.gz
sha256sum --check tool.tar.gz.sha256
```

Ví dụ trên PowerShell:

```powershell
Get-FileHash -LiteralPath '.\tool.zip' -Algorithm SHA256
```

Trong các ví dụ này, file checksum phải được tạo/nhận theo quy trình tin cậy và có định dạng phù hợp với công cụ kiểm tra. Lệnh `Get-FileHash` chỉ tính hash; người vận hành phải so sánh kết quả với digest mong đợi. Không đưa hash được tải cùng từ một endpoint không xác minh vào làm căn cứ duy nhất.

### Hash và chữ ký khác nhau

Hash giúp phát hiện nội dung khác với digest đã biết. Chữ ký số gắn nội dung với khóa ký; khi xác minh, cần biết khóa thuộc publisher nào và khóa đó được tin cậy ra sao. Nếu một attacker thay package và tự tạo checksum mới, hash vẫn có thể khớp với checksum giả. Chữ ký/provenance có thể cung cấp bằng chứng mạnh hơn nếu trust root và danh tính signer được quản lý độc lập.

### Kiểm tra digest ở thời điểm sử dụng

Với container image, artifact hoặc binary được dùng nhiều lần, lưu digest đã xác minh và tham chiếu đúng digest trong các job sau. Không xác minh một tag rồi lại pull tag đó ở bước deploy nếu tag có thể thay đổi giữa hai thời điểm. Dùng digest bất biến để nối bước build, scan, publish và deploy.

## 6. Xác minh chữ ký và nguồn phát hành

Chữ ký chỉ có ý nghĩa khi xác minh được danh tính signer và phạm vi chữ ký. Cần biết:

- Ai hoặc hệ thống nào ký package/image/binary?
- Khóa ký có thuộc publisher chính thức hoặc builder được phê duyệt không?
- Khóa công khai/trust root được lấy từ đâu và ai quản lý?
- Chữ ký bao phủ đúng artifact/digest đang được tải hay chỉ bao phủ metadata khác?
- Có kiểm tra thời hạn, trạng thái thu hồi hoặc policy của signer không?
- Có xác minh provenance/attestation về repository, commit, workflow và builder không?

Với hệ sinh thái hỗ trợ Sigstore/cosign hoặc cơ chế ký tương đương, áp dụng policy xác minh theo tài liệu chính thức. Ví dụ, xác minh chữ ký container cần ràng buộc danh tính signer/issuer mong đợi, không chỉ kiểm tra rằng “có chữ ký”. Với chữ ký GPG hoặc X.509, cần xác minh fingerprint/certificate chain theo trust store được quản lý. Không tự động tin mọi khóa được tìm thấy trong cùng registry với artifact.

## 7. Nguồn tải và registry được quản lý

Không phải registry nào cũng có mức kiểm soát giống nhau. Pipeline cần ưu tiên nguồn chính thức hoặc mirror nội bộ có quy trình đồng bộ, xác minh và lưu metadata.

Các yêu cầu cho nguồn phân phối:

- Registry/repository được allowlist và gắn với publisher/namespace đã phê duyệt.
- TLS và xác minh chứng thư được bật; không bỏ qua lỗi certificate để pipeline tiếp tục.
- Package được tải theo phiên bản/digest cụ thể; không dùng URL không xác định nguồn.
- Mirror nội bộ giữ lại digest, signature, metadata và nguồn gốc upstream.
- Có kiểm soát package mới, package bị thay thế, yanked release và publisher transfer.
- Có khả năng chặn package/version đã biết bị compromise hoặc bị cấm theo policy.
- Quyền ghi registry/mirror được tách khỏi quyền đọc của runner test.

Mirror nội bộ giúp kiểm soát nguồn và giảm phụ thuộc vào endpoint bên ngoài, nhưng mirror không tự chứng minh package an toàn. Nếu mirror đồng bộ package độc hại hoặc không xác minh upstream, nó chỉ lưu trữ rủi ro ở vị trí khác. Cần xác minh integrity và provenance trước khi package được đưa vào vùng được phê duyệt.

## 8. Khóa action, plugin, workflow và container image

Các thành phần pipeline có thể được tham chiếu bằng tag hoặc tên dễ thay đổi. Với job có secret hoặc quyền ghi, nên ghim nội dung bất biến và review cập nhật.

| Thành phần | Cách tham chiếu ưu tiên | Kiểm tra khi cập nhật |
|---|---|---|
| GitHub-style action hoặc Git dependency | Commit SHA đầy đủ | Repository nguồn, tag/commit, diff, publisher, permission và dependency. |
| Reusable workflow | Commit SHA hoặc revision bất biến được nền tảng hỗ trợ | Trigger, job permissions, secret inheritance, runner và gate. |
| Container image | `image@sha256:digest` | Digest, chữ ký, SBOM, user, entrypoint, package và capability. |
| Plugin/tool binary | Phiên bản chính xác và checksum/chữ ký | Nguồn tải, integrity, install script và quyền runtime. |
| Compiler/SDK | Phiên bản cụ thể từ nguồn được quản lý | Release artifact, checksum/signature, toolchain dependency và thay đổi build. |

Nếu nền tảng bắt buộc sử dụng tag, cần hiểu cơ chế bảo vệ tag và cách phát hiện tag bị di chuyển. Tổ chức có thể dùng bot tạo pull request cập nhật SHA/digest định kỳ; review vẫn cần xem nội dung và tác động, không chỉ chấp nhận thay đổi tự động.

## 9. Xử lý package tải động trong pipeline

Một số workflow tải binary hoặc installer trong lúc chạy. Đây là rủi ro đáng chú ý vì mã được thực thi có thể không xuất hiện trong dependency manifest hoặc lockfile của dự án.

Ví dụ không nên dùng:

```bash
curl -fsSL https://downloads.example.invalid/tool/latest/install.sh | bash
```

Mẫu này tải nội dung có thể thay đổi và thực thi ngay mà không xác minh digest hoặc chữ ký. Thiết kế tốt hơn là:

- Xác định phiên bản cụ thể và nguồn phát hành chính thức.
- Tải artifact vào file tạm trong runner cách ly.
- Xác minh checksum/chữ ký theo metadata được tin cậy độc lập.
- Kiểm tra publisher, version và platform/architecture.
- Chỉ thực thi sau khi mọi bước xác minh thành công.
- Ghi digest, nguồn và phiên bản vào build metadata/SBOM.
- Không chạy installer với quyền quản trị nếu không cần; ưu tiên đưa tool vào image đã được phê duyệt.

Nếu công cụ có cơ chế tự cập nhật, tắt hoặc quản lý cơ chế đó theo policy để tránh thay đổi ngoài quy trình pinning. Không để script bootstrap tải phiên bản mới nhất trong mỗi lần build mà không có review.

## 10. Bảo vệ lockfile và quy trình cập nhật

Lockfile là một phần của chuỗi cung ứng phần mềm nên cần được bảo vệ như mã nguồn. Thay đổi lockfile có thể đưa thêm hàng trăm dependency bắc cầu hoặc thay nội dung tải về.

Các kiểm soát:

- Đặt lockfile trong version control và bảo vệ bằng CODEOWNERS/owner của ứng dụng hoặc build.
- Yêu cầu review khi lockfile thay đổi, đặc biệt khi có package mới, registry mới hoặc integrity metadata thay đổi.
- Dùng bot cập nhật dependency nhưng giới hạn quyền bot; pull request phải chạy policy, license, vulnerability và test.
- Không cho job pull request ghi đè lockfile trên nhánh chính hoặc cập nhật dependency trong lúc release.
- Kiểm tra manifest và lockfile đồng bộ; build phải thất bại nếu cần cập nhật lockfile nhưng không được phép.
- Ghi lại lý do nâng cấp, phiên bản trước/sau và advisory liên quan.
- Giữ khả năng rollback bằng cách lưu commit/lockfile trước đó và xác định ảnh hưởng của phiên bản cũ.

Không nên phê duyệt lockfile chỉ vì bot tạo pull request. Bot có thể xác định phiên bản mới nhưng không đánh giá đầy đủ quyền, hành vi, nguồn và rủi ro của dependency trong bối cảnh pipeline.

## 11. Ví dụ các chế độ cài đặt an toàn

Các lệnh dưới đây minh họa chế độ cài đặt theo lockfile hoặc kiểm tra integrity. Cần dùng đúng package manager và phiên bản được tổ chức hỗ trợ.

### npm

```bash
npm ci
```

`npm ci` cài theo lockfile và không cập nhật lockfile như quy trình `npm install` thông thường. Pipeline nên thất bại nếu manifest và lockfile không khớp. Cần review thay đổi `package-lock.json`, integrity metadata và lifecycle scripts của package.

### Python/pip

```bash
python -m pip install --require-hashes -r requirements.txt
```

Chế độ hash-checking yêu cầu khai báo hash cho package được cài theo quy tắc của pip. Tệp requirements cần pin phiên bản và cung cấp hash phù hợp cho mọi artifact được phép cài. Kiểm tra rằng không có dependency bị bỏ qua hoặc nguồn ngoài policy.

### Go

```bash
go mod verify
```

Lệnh này kiểm tra module đã tải trong module cache có khớp checksum đã ghi nhận hay không. Nó không tự thay thế việc review `go.mod`, `go.sum`, nguồn module và chính sách proxy/checksum database.

### Container image

```text
registry.example.invalid/team/builder@sha256:<approved-digest>
```

Job sử dụng digest đã được phê duyệt thay vì tag trôi nổi. Cần xác minh digest từ registry, chữ ký/provenance theo policy và SBOM của image.

## 12. Xử lý mismatch hoặc nguồn không hợp lệ

Khi hash không khớp, chữ ký sai, digest thay đổi hoặc registry trả artifact không đúng phiên bản, pipeline phải dừng trước khi thực thi package. Không tự động thử một mirror bất kỳ rồi tiếp tục nếu chưa xác minh nguồn và nội dung.

Quy trình xử lý:

1. Dừng bước cài đặt/thực thi và đánh dấu gate integrity thất bại.
2. Lưu package name, version, source URL/registry, expected digest, actual digest, thời gian và run ID; không lưu secret trong log.
3. Xác minh metadata từ nguồn phát hành chính thức và kênh tin cậy độc lập.
4. Kiểm tra advisory, thông báo compromise, thay đổi publisher hoặc sự cố registry.
5. Nếu package có thể đã được thực thi, xác định runner/job/artifact chịu ảnh hưởng và thu hồi credential có nguy cơ.
6. Cập nhật lockfile/digest qua pull request có review khi phiên bản hợp lệ được xác nhận.
7. Chỉ mở lại pipeline sau khi xác minh integrity, nguồn và kết quả kiểm thử.

Không ghi đè expected digest bằng actual digest chỉ để làm cho pipeline xanh. Mismatch là tín hiệu cần điều tra; thay đổi digest phải là một quyết định có review và bằng chứng nguồn gốc.

## 13. Liên kết dependency với artifact phát hành

Sau khi dependency được xác minh, cần giữ lại thông tin để biết artifact phát hành đã sử dụng thành phần nào. Build metadata, SBOM và provenance nên liên kết:

- Source commit và repository.
- Lockfile/manifest digest.
- Danh sách dependency trực tiếp và bắc cầu cùng phiên bản.
- Package source, integrity digest và chữ ký/provenance nếu có.
- Builder image digest, toolchain và workflow/run ID.
- Artifact digest và kết quả security gate.

Job publish/deploy nên tham chiếu artifact theo digest và xác minh provenance trước khi hành động. Không build lại từ dependency range trôi nổi ở bước publish. Nếu artifact phải được build lại, cần tạo metadata mới, xác minh lại dependency và chạy lại các gate liên quan.

## 14. Checklist triển khai

- [ ] Dependency trực tiếp và bắc cầu được xác định; phiên bản được khóa theo hệ sinh thái.
- [ ] Lockfile được commit, review và sử dụng ở chế độ locked/frozen trong CI.
- [ ] Job không tự cập nhật dependency hoặc lockfile trong lúc build/release.
- [ ] Package/action/image/tool được lấy từ nguồn và publisher được phê duyệt.
- [ ] Artifact tải về được xác minh bằng checksum/digest; chữ ký/provenance được kiểm tra khi có.
- [ ] Trust root/public key được quản lý độc lập với file package/checksum tải cùng nguồn.
- [ ] Container image, action và reusable workflow được ghim vào digest/commit bất biến khi phù hợp.
- [ ] Dependency graph và SBOM được so sánh khi nâng cấp; package mới, license và advisory được review.
- [ ] Script cài đặt, lifecycle hook, endpoint mạng và hành vi tải động được kiểm tra.
- [ ] Mismatch hash, chữ ký sai, package thiếu hoặc nguồn không xác định làm pipeline thất bại.
- [ ] Runner cài dependency trong môi trường cách ly, không có credential phát hành không cần thiết.
- [ ] Build metadata/provenance liên kết source, lockfile, builder, dependency và artifact digest.
- [ ] Có quy trình cập nhật định kỳ, rollback và ứng phó khi package/registry bị compromise.
- [ ] Bằng chứng pinning, integrity, signature, test và approval được lưu theo commit/run ID.

Khóa phiên bản giúp pipeline sử dụng đúng dependency đã được review; lockfile giữ kết quả phân giải; checksum/digest phát hiện nội dung không khớp; chữ ký và provenance giúp xác minh nguồn phát hành. Khi các cơ chế này được thực thi trong môi trường build cách ly và liên kết với artifact cuối cùng, pipeline giảm nguy cơ nhận mã hoặc công cụ không được phê duyệt từ chuỗi cung ứng bên ngoài.
