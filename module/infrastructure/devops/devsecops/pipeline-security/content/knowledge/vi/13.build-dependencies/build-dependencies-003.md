# Phụ thuộc trực tiếp, phụ thuộc bắc cầu và nội dung chỉ dùng khi dựng

Pipeline CI/CD không chỉ thực thi mã của repository. Nó còn tải và sử dụng thư viện, package, plugin, compiler, build tool, generator, action, container image và nhiều thành phần khác. Một thay đổi trong bất kỳ phụ thuộc nào cũng có thể làm thay đổi mã được thực thi hoặc artifact được tạo ra. Nếu pipeline không biết phụ thuộc đến từ đâu, phiên bản nào được chọn và thành phần nào tham gia vào quá trình build, tổ chức khó xác minh tính toàn vẹn của bản dựng.

Cần phân biệt ba nhóm quan trọng:

- **Phụ thuộc trực tiếp (direct dependency):** thành phần được dự án khai báo và sử dụng trực tiếp.
- **Phụ thuộc bắc cầu (transitive dependency):** thành phần được một phụ thuộc khác kéo vào, có thể qua nhiều tầng.
- **Phụ thuộc chỉ dùng khi dựng (build-time-only dependency):** thành phần cần để biên dịch, kiểm thử, đóng gói hoặc tạo artifact nhưng không nhất thiết được đưa vào runtime của sản phẩm.

Ba nhóm này có thể giao nhau. Một compiler hoặc plugin được khai báo trực tiếp nhưng chỉ tồn tại trong môi trường build. Một thư viện runtime có thể kéo theo nhiều phụ thuộc bắc cầu. Một công cụ build có thể được đóng gói trong image builder nhưng không xuất hiện trong image chạy production. Việc phân loại đúng giúp chọn cách khóa phiên bản, quét lỗ hổng, giới hạn quyền và xác minh artifact phù hợp.

## 1. Mô hình đồ thị phụ thuộc

Phụ thuộc phần mềm nên được xem như một đồ thị có hướng. Mỗi nút là một package, module, plugin, tool hoặc image; mỗi cạnh thể hiện quan hệ phụ thuộc hoặc yêu cầu một thành phần khác để thực hiện tác vụ.

Ví dụ:

~~~text
Ứng dụng
├── thư viện HTTP (trực tiếp)
│   ├── parser (bắc cầu)
│   │   └── utility (bắc cầu nhiều tầng)
│   └── TLS helper (bắc cầu)
└── framework (trực tiếp)
    └── logging API (bắc cầu)

Môi trường build
├── compiler (build-time)
├── build plugin (build-time)
│   └── archive library (build-time bắc cầu)
└── test runner (build-time)
~~~

Một dependency có thể được kéo vào bởi nhiều nhánh của đồ thị. Nếu chỉ loại bỏ một đường phụ thuộc nhưng vẫn còn đường khác, package đó vẫn có thể xuất hiện trong bản dựng. Vì vậy, khi điều tra lỗ hổng hoặc thay đổi phiên bản, cần xác định toàn bộ đường dẫn từ dependency gốc đến thành phần bị ảnh hưởng.

Đồ thị phụ thuộc cũng thay đổi theo nền tảng, kiến trúc, phiên bản runtime, profile build và tùy chọn resolver. Cùng một file khai báo có thể tạo ra đồ thị khác nhau nếu lockfile khác, registry khác hoặc môi trường build khác. Cần ghi nhận cả manifest lẫn kết quả phân giải thực tế.

## 2. Phân biệt direct, transitive và build-time-only

| Nhóm | Cách được đưa vào | Có thể xuất hiện ở đâu? | Kiểm soát trọng tâm |
|---|---|---|---|
| Direct dependency | Được dự án khai báo rõ | Source, runtime image hoặc môi trường build | Owner, mục đích, phiên bản, API sử dụng |
| Transitive dependency | Được dependency khác yêu cầu | Runtime, build hoặc test tùy nhánh đồ thị | Lockfile, graph analysis, nguồn và đường kéo vào |
| Build-time-only dependency | Được công cụ build/test/package yêu cầu | Builder, runner, build container hoặc test environment | Cô lập quyền, pin tool/plugin, provenance và cleanup |

Không thể kết luận một package là build-time-only chỉ từ tên hoặc vị trí khai báo. Một plugin có thể được dùng trong giai đoạn build nhưng tạo mã được đưa vào runtime; một test utility có thể vô tình được đóng gói vào image production. Cần xem xét cách build system phân loại scope và kiểm tra artifact cuối.

Tương tự, dependency bắc cầu không có nghĩa là ít quan trọng. Một package ở tầng sâu có thể xử lý dữ liệu không tin cậy, phân tích archive hoặc chạy trong mọi request của ứng dụng. Nó có thể có tác động lớn dù developer không khai báo trực tiếp.

## 3. Phụ thuộc trực tiếp: trách nhiệm của dự án

Phụ thuộc trực tiếp thường phản ánh lựa chọn kiến trúc của nhóm phát triển. Mỗi dependency cần có mục đích rõ ràng, người chịu trách nhiệm và lý do không dùng chức năng sẵn có của nền tảng.

Khi thêm một direct dependency, cần xem xét:

- Chức năng nào của ứng dụng cần package này?
- Có thể dùng thư viện chuẩn hoặc thành phần đã được tổ chức phê duyệt không?
- Package có được duy trì và phát hành từ nguồn chính thức không?
- Phiên bản nào được chọn và chính sách cập nhật ra sao?
- Package yêu cầu quyền, script cài đặt hoặc network access nào?
- License và điều khoản có phù hợp không?
- Package có kéo theo dependency bắc cầu lớn hoặc nhạy cảm không?
- Ai sẽ xử lý cảnh báo lỗ hổng và thay thế khi package ngừng duy trì?

Không nên thêm package chỉ vì một ví dụ trên Internet sử dụng nó. Dependency mới làm tăng bề mặt tấn công, chi phí cập nhật và số thành phần phải kiểm kê. Nếu chỉ cần một chức năng nhỏ, hãy cân nhắc chi phí và rủi ro của việc thêm cả một thư viện lớn.

## 4. Phụ thuộc bắc cầu: rủi ro ẩn trong đồ thị

Phụ thuộc bắc cầu thường ít được developer theo dõi trực tiếp nhưng vẫn có thể được build hoặc runtime tải và thực thi. Chúng có thể được kéo vào nhiều tầng và có nhiều phiên bản khác nhau trong cùng đồ thị.

Rủi ro thường gặp:

- Một dependency cập nhật phiên bản bắc cầu mà không có thay đổi manifest của ứng dụng.
- Hai thư viện yêu cầu các phiên bản khác nhau của cùng package.
- Resolver chọn phiên bản khác tùy thời điểm hoặc môi trường.
- Package bắc cầu bị chiếm namespace hoặc phát hành phiên bản độc hại.
- Một lỗ hổng ở package sâu ảnh hưởng nhiều ứng dụng.
- Một dependency không còn được duy trì nhưng vẫn được giữ qua chuỗi phụ thuộc.
- Một package xuất hiện trong runtime dù nhóm nghĩ nó chỉ dùng khi build.

Cần dùng lockfile hoặc cơ chế tương đương để ghi lại phiên bản đã phân giải. Scanner cần phân tích toàn bộ graph, không chỉ danh sách direct dependencies. Khi có cảnh báo, cần tìm đường dẫn phụ thuộc, phiên bản thực tế, phạm vi sử dụng và khả năng khai thác trong ứng dụng.

Không loại bỏ package bắc cầu bằng cách sửa lockfile thủ công nếu resolver có thể tái tạo lại nó. Hãy nâng cấp dependency gốc, dùng override/resolution có kiểm soát hoặc thay thế nhánh phụ thuộc theo hướng dẫn của hệ sinh thái.

## 5. Phụ thuộc chỉ dùng khi dựng

Build-time dependency gồm compiler, linker, build plugin, package manager plugin, code generator, transpiler, test runner, linter, formatter, SAST/SCA tool và công cụ đóng gói. Một số thành phần chỉ chạy trong pipeline nhưng có quyền đọc source, environment và credential của job.

Các điểm cần kiểm soát:

- Build tool có thể thực thi script hoặc plugin do repository lựa chọn.
- Package manager có thể chạy lifecycle hook khi cài hoặc build.
- Compiler/plugin có thể tải thêm binary hoặc module.
- Test runner có thể nạp test code và fixture không tin cậy.
- Code generator có thể tạo source hoặc file cấu hình được đưa vào artifact.
- Build image có thể chứa nhiều công cụ hơn runtime image.
- Build cache có thể lưu dữ liệu từ plugin hoặc script đã chạy.

Không xem build-time dependency là an toàn chỉ vì nó không nằm trong image production. Nó vẫn có thể làm sai lệch artifact, đọc secret, sửa output hoặc exfiltrate dữ liệu trong lúc build.

Nên tách builder và runtime image theo nguyên tắc multi-stage build. Chỉ sao chép output cần thiết sang runtime image; không mang package manager, compiler, credential hoặc cache build vào image cuối nếu không cần.

## 6. Phân loại scope trong manifest và build system

Các hệ sinh thái dùng tên scope khác nhau. Ví dụ:

- JavaScript/Node.js phân biệt dependencies và devDependencies.
- Maven có scope như compile, runtime, test và provided.
- Gradle có configurations như implementation, runtimeOnly, testImplementation và plugin classpath.
- Python dùng dependency groups hoặc optional extras theo công cụ quản lý.
- .NET phân biệt package reference và các thành phần tooling theo project/build.
- Rust có dependencies và dev-dependencies.

Tên scope không luôn tương đương giữa các hệ sinh thái. Cần đọc tài liệu của resolver và kiểm tra kết quả build. Một package nằm trong devDependencies có thể vẫn được script build sử dụng; một plugin build có thể được nạp vào daemon hoặc môi trường thực thi lâu dài.

Hãy ghi nhận:

1. Manifest nào khai báo dependency.
2. Scope nào được khai báo.
3. Resolver nào chọn phiên bản.
4. Lockfile hoặc metadata nào ghi kết quả.
5. Thành phần nào được tải vào builder.
6. Thành phần nào xuất hiện trong runtime image hoặc package cuối.
7. Những script hoặc plugin nào được thực thi trong quá trình cài/build.

Không chỉ kiểm tra file manifest bằng mắt. Dùng lệnh hoặc công cụ của hệ sinh thái để xuất dependency tree và so sánh với artifact thực tế.

## 7. Lockfile và khả năng tái tạo đồ thị phụ thuộc

Manifest thường mô tả dải phiên bản được chấp nhận; lockfile ghi lại phiên bản cụ thể và metadata cần thiết để resolver tái tạo đồ thị. Lockfile giúp giảm khác biệt giữa máy developer, runner và các lần build.

Thực hành tốt:

- Commit lockfile vào repository khi hệ sinh thái hỗ trợ.
- Dùng chế độ cài đặt tôn trọng lockfile trong CI.
- Không tự động cập nhật lockfile trong job phát hành nếu chưa có review.
- Review diff lockfile như thay đổi mã nguồn.
- Kiểm tra package mới, version mới, registry mới và dependency bắc cầu tăng thêm.
- Xác minh integrity hash hoặc checksum do package manager ghi nhận.
- Tạo lockfile bằng phiên bản package manager được kiểm soát.
- Không chỉnh sửa lockfile thủ công trừ trường hợp công cụ yêu cầu và thay đổi được xác minh.

Ví dụ với npm:

~~~bash
npm ci
~~~

Lệnh này cài theo package-lock và phù hợp cho CI khi lockfile được quản lý đúng. Nó không tự chứng minh package an toàn; vẫn cần xác minh registry, integrity, script cài đặt và chính sách dependency.

Ví dụ với Python, công cụ quản lý có thể tạo lock file hoặc requirements đã pin kèm hash. Cần chọn chế độ cài đặt có kiểm tra hash và tránh cài từ nguồn không được phép. Với Maven hoặc Gradle, cần khóa phiên bản plugin và dependency, đồng thời quản lý repository resolution.

Lockfile cũng cần được cập nhật có chủ đích. Một lockfile cũ có thể giữ lỗ hổng đã biết; một update tự động không review có thể kéo phiên bản bị xâm nhập. Cần cân bằng giữa khả năng tái tạo và cập nhật bảo mật.

## 8. Kiểm soát nguồn registry và ngăn dependency confusion

Package manager có thể lấy dependency từ public registry, private registry, mirror hoặc nhiều nguồn cùng lúc. Cấu hình nguồn không rõ ràng có thể khiến package nội bộ bị thay thế bởi package cùng tên ở registry công khai.

Các kiểm soát:

- Dùng registry nội bộ hoặc proxy được quản lý làm điểm truy cập chuẩn khi phù hợp.
- Khai báo namespace/scope cho package nội bộ.
- Giới hạn nguồn được phép theo project hoặc package manager.
- Tránh fallback tự động sang public registry cho namespace nội bộ.
- Bảo vệ quyền publish package và namespace.
- Kiểm tra package name, owner, registry URL và metadata trước khi thêm dependency.
- Dùng lockfile và integrity hash để cố định nội dung đã chọn.
- Theo dõi thay đổi cấu hình registry trong repository và runner image.

Dependency confusion có thể xảy ra khi package manager tìm package nội bộ ở một nguồn nhưng cấu hình ưu tiên hoặc fallback cho phép lấy package cùng tên từ public registry. Typosquatting khai thác lỗi gõ tên package hoặc tên gần giống. Cần kiểm tra cả nguồn và tên, không chỉ phiên bản.

Không cho phép package install script hoặc build tool tải binary tùy ý từ Internet nếu tác vụ không cần. Dùng egress policy và mirror để giảm nguồn tải không kiểm soát.

## 9. Pin phiên bản, checksum và tính bất biến

Pin phiên bản giúp build chọn nội dung dự kiến. Mức bảo đảm tăng khi kết hợp định danh phiên bản với integrity verification.

Các lớp định danh:

| Cơ chế | Điều nó xác định | Giới hạn |
|---|---|---|
| Version range | Tập phiên bản resolver có thể chọn | Không cố định một phiên bản |
| Exact version | Phiên bản được yêu cầu | Nội dung registry vẫn cần integrity verification |
| Lockfile | Phiên bản và graph đã phân giải | Phải được review và cập nhật an toàn |
| Checksum/hash | Nội dung byte cụ thể | Giá trị hash phải đến từ nguồn tin cậy |
| Signature | Danh tính ký và nội dung được ký | Cần xác minh trust root và trạng thái khóa |
| Digest | Nội dung image/artifact bất biến | Không tự chứng minh nguồn gốc hoặc an toàn |

Không dùng checksum lấy từ cùng một kênh không đáng tin như binary làm bằng chứng độc lập. Với package manager, dùng integrity metadata được resolver xác minh và registry được kiểm soát. Với container image, pin digest và xác minh chữ ký/provenance. Với action và reusable workflow, pin commit SHA đầy đủ và review nguồn.

Pin không thay thế cập nhật. Cần quy trình nâng cấp có review, kiểm tra lỗ hổng và rollback có kiểm soát. Không tiếp tục pin phiên bản đã bị xác định độc hại chỉ vì build cần tính tái tạo.

## 10. Build scripts và lifecycle hooks là mã có thể thực thi

Cài đặt dependency không phải lúc nào cũng chỉ tải file. Package manager có thể chạy lifecycle scripts, plugin hoặc hook. Những script này có thể thực thi với quyền của runner và truy cập dữ liệu mà job được cấp.

Cần xem xét:

- Script cài đặt được khai báo trong package.
- Plugin chạy trong quá trình resolve hoặc compile.
- Build file có thể gọi shell, tải script hoặc sửa môi trường.
- Test setup có thể thực thi mã từ repository hoặc dependency.
- Generator có thể đọc file ngoài phạm vi và tạo output.
- Hook có thể chạy trong cả bước cài đặt, build hoặc publish.

Các biện pháp:

- Chỉ cài dependency từ nguồn được phép.
- Xem xét script lifecycle trước khi cấp quyền cao.
- Tắt hoặc giới hạn script cài đặt nếu hệ sinh thái hỗ trợ và dự án không cần.
- Chạy cài đặt/build trong runner tạm thời, không có secret production.
- Giới hạn network egress và quyền filesystem.
- Tách bước build khỏi publish và deploy.
- Ghi nhận tool version, dependency graph và kết quả kiểm tra.

Không chạy package install từ pull request không tin cậy trong job có token write hoặc secret phát hành. Nếu cần kiểm tra mã, dùng job riêng với quyền đọc và runner cô lập.

## 11. Cache dependency và nguy cơ poisoning

Cache giúp giảm thời gian build nhưng cũng có thể đưa dữ liệu giữa các lần chạy. Nếu job không tin cậy có thể ghi cache được job phát hành sử dụng, attacker có thể tìm cách làm bẩn dependency, compiler output hoặc script được tải lại.

Thiết kế cache cần:

- Phân vùng cache theo trust boundary, repository và loại job.
- Dùng key dựa trên lockfile, tool version, OS/architecture và cấu hình build cần thiết.
- Không cho job fork ghi cache dùng bởi release job.
- Không cache credential, file secret hoặc workspace đầy đủ.
- Giới hạn quyền đọc/ghi và thời hạn lưu.
- Xác minh nội dung sau khi restore nếu cache có thể ảnh hưởng artifact.
- Xóa cache khi phát hiện dependency hoặc runner bị xâm nhập.
- Ghi log nguồn cache và cache key cho mỗi lần build.

Cache nên được xem là dữ liệu đầu vào không đáng tin cho đến khi được xác minh. Không giả định cache an toàn chỉ vì được lưu trong hệ thống CI chính thức; quyền ghi cache và cách key được tạo mới là yếu tố quyết định.

## 12. Quản lý dependency trong builder và runtime image

Nhiều pipeline tạo container image bằng multi-stage build. Builder cần compiler, package manager và test tools; runtime thường chỉ cần binary và thư viện thực thi.

Thực hành tốt:

- Dùng builder image riêng có version/digest được kiểm soát.
- Dùng runtime base image tối thiểu, đã được phê duyệt.
- Không sao chép thư mục toolchain, cache hoặc credential sang runtime stage.
- Pin base image bằng digest.
- Quét cả builder image và runtime image theo chính sách phù hợp.
- Ghi SBOM cho artifact cuối và, khi cần, cho builder.
- Xác minh artifact cuối không chứa package build-only ngoài dự kiến.
- Cập nhật base image và toolchain theo quy trình review.

Một package có thể được đánh dấu build-time-only nhưng output của nó có thể được nhúng vào binary. SBOM runtime có thể không liệt kê compiler, nhưng compiler vẫn là một phần quan trọng của chuỗi cung ứng build. Cần lưu thông tin builder, toolchain và provenance để truy ngược cách artifact được tạo.

## 13. Đánh giá lỗ hổng theo đường phụ thuộc và khả năng ảnh hưởng

Số lượng cảnh báo không cho biết đầy đủ rủi ro. Cần xác định package bị ảnh hưởng nằm ở đâu, có được tải hoặc thực thi không và có thể tác động đến artifact hay runtime hay không.

Khi nhận cảnh báo:

1. Xác định package, ecosystem, version và nguồn.
2. Tìm dependency path từ ứng dụng hoặc build tool đến package.
3. Xác định package thuộc runtime, build, test hay optional feature.
4. Kiểm tra chức năng hoặc code path có gọi thành phần bị ảnh hưởng không.
5. Xem xét khả năng khai thác trong môi trường pipeline.
6. Kiểm tra có bản vá hoặc phiên bản an toàn không.
7. Đánh giá tác động tới artifact đã phát hành và các build trước.
8. Ghi nhận quyết định nâng cấp, giảm thiểu hoặc chấp nhận rủi ro có thời hạn.

Không bỏ qua lỗ hổng chỉ vì package là transitive hoặc build-time. Một lỗ hổng trong build plugin có thể sửa artifact trước khi phát hành; một package test có thể thực thi mã trong runner có secret. Ngược lại, một cảnh báo không có đường thực thi trong môi trường cụ thể có thể được ưu tiên khác nếu có bằng chứng rõ ràng.

## 14. Cập nhật dependency và kiểm soát thay đổi

Cập nhật dependency cần diễn ra liên tục nhưng phải có thể review và truy vết.

Một quy trình phù hợp:

1. Theo dõi advisory và bản phát hành từ nguồn chính thức.
2. Tạo pull request cập nhật manifest/lockfile.
3. Hiển thị dependency graph diff, package mới, version thay đổi và nguồn.
4. Chạy unit/integration test và security scan.
5. Xác minh checksum, signature hoặc provenance theo loại package.
6. Review thay đổi script, plugin và permission.
7. Merge theo branch protection.
8. Build artifact mới và ghi commit SHA cùng dependency snapshot.
9. Theo dõi lỗi sau phát hành và có phương án rollback.

Tự động hóa tạo pull request không có nghĩa tự động merge mọi update. Có thể phân loại patch/minor/major, nhưng cần nâng mức kiểm tra khi package có quyền cao, thay đổi nguồn, thêm script cài đặt hoặc tác động đến crypto, authentication, parser và build tool.

Không trì hoãn vô thời hạn việc cập nhật bảo mật. Nếu chưa thể nâng cấp, ghi rõ owner, lý do, biện pháp bù trừ và ngày xem xét lại.

## 15. SBOM và provenance cho dependency

SBOM mô tả thành phần được đưa vào sản phẩm hoặc artifact. Provenance mô tả cách artifact được tạo, bao gồm source, builder và quy trình build. Hai loại bằng chứng bổ sung cho nhau.

SBOM nên phân biệt hoặc cung cấp đủ metadata để nhận diện:

- Package name, version và ecosystem.
- Supplier/author khi có.
- PURL hoặc định danh thành phần chuẩn.
- Dependency relationship.
- License và checksum nếu được hỗ trợ.
- Runtime/build scope nếu công cụ có khả năng biểu diễn.
- Artifact hoặc image mà SBOM mô tả.

Provenance cần liên kết artifact với:

- Repository và commit SHA.
- Workflow và builder identity.
- Toolchain và build parameters quan trọng.
- Dependency lockfile hoặc snapshot.
- Thời điểm build và định danh run.
- Digest artifact đầu ra.

SBOM không tự chứng minh thành phần an toàn; provenance không tự chứng minh dependency không có lỗ hổng. Cần xác minh chữ ký/attestation và áp policy ở bước publish/deploy. Khi phát hiện lỗ hổng mới, SBOM giúp tìm artifact bị ảnh hưởng mà không phải đoán từ manifest hiện tại.

## 16. Phân tách quyền giữa dependency resolution, build và publish

Các bước khác nhau cần quyền khác nhau:

| Giai đoạn | Quyền phù hợp | Quyền nên tránh |
|---|---|---|
| Resolve dependency | Đọc registry và mirror được phép | Publish package hoặc deploy |
| Install/build | Đọc source, dependency và ghi workspace tạm | Secret production, quyền quản trị repository |
| Test/scan | Đọc artifact/source và ghi kết quả | Ghi registry release hoặc ký artifact |
| Publish | Ghi đúng package/repository sau gate | Quản trị toàn registry hoặc cloud |
| Sign | Gọi signing service cho artifact đã xác minh | Export private key hoặc ký nội dung tùy ý |
| Deploy | Đọc artifact theo digest và cập nhật đúng environment | Sửa dependency source hoặc workflow |

Nếu dependency script có thể chạy trong install/build, không cấp credential publish vào cùng job. Tách job publish sau khi artifact được tạo, kiểm tra và chuyển qua một kênh có tính toàn vẹn. Job publish chỉ nhận artifact theo digest và token ngắn hạn.

Không truyền secret qua cache hoặc artifact để chuyển giữa các giai đoạn. Nếu job sau cần xác thực, cấp danh tính riêng tại job đó.

## 17. Ví dụ: xử lý một lỗ hổng trong dependency bắc cầu

Một scanner phát hiện package parser trong dependency graph có lỗ hổng nghiêm trọng. Ứng dụng không khai báo package này trực tiếp; nó được kéo vào bởi thư viện HTTP.

Quy trình:

**Xác định ảnh hưởng**

- Xuất dependency tree từ lockfile đang dùng.
- Xác định đường dẫn thư viện HTTP đến parser.
- Kiểm tra parser xuất hiện ở runtime hay chỉ trong tool/test scope.
- Xác định version thực tế và artifact đã phát hành có chứa package.
- Kiểm tra code path có xử lý dữ liệu không tin cậy qua parser không.

**Chọn biện pháp**

- Nâng thư viện HTTP lên phiên bản đã thay dependency bắc cầu.
- Nếu chưa có bản phát hành phù hợp, dùng override/resolution có kiểm soát nếu tương thích.
- Chạy test hồi quy và security scan trên toàn graph.
- Xem xét giới hạn đầu vào hoặc tắt chức năng bị ảnh hưởng như biện pháp tạm thời.
- Không xóa thủ công package khỏi lockfile nếu resolver sẽ kéo lại hoặc ứng dụng vẫn cần API đó.

**Xác minh và phát hành**

- Review diff lockfile và dependency path.
- Xác minh registry, integrity metadata và phiên bản mới.
- Build lại từ commit được bảo vệ.
- Tạo SBOM và provenance mới.
- Publish artifact mới theo digest.
- Đánh giá có cần thay thế hoặc thu hồi artifact cũ không.

Ví dụ này cho thấy dependency bắc cầu cần được quản lý như thành phần thực tế của sản phẩm, dù nó không xuất hiện trong manifest cấp cao.

## 18. Kiểm tra dependency bằng policy và security gate

Một pipeline có thể áp dụng các gate sau:

- Manifest và lockfile phải nhất quán.
- Không dùng dependency từ registry ngoài allowlist.
- Không có package mới chưa được review khi có quyền hoặc rủi ro cao.
- Dependency phải có version/integrity được pin theo chính sách.
- Không có package hoặc version trong denylist.
- Lỗ hổng vượt ngưỡng không được đi tiếp nếu chưa có ngoại lệ.
- License phải đáp ứng policy.
- Build plugin và action phải đến từ nguồn đã chấp thuận.
- Image builder và runtime phải được xác minh digest.
- SBOM và provenance phải được tạo, ký hoặc attest theo policy.
- Artifact deploy phải khớp digest và bằng chứng của lần build đã duyệt.

Gate cần phân biệt cảnh báo với điều kiện chặn. Một lỗi nghiêm trọng hoặc dependency bị xác định độc hại có thể chặn ngay; một cảnh báo license cần xem xét theo quy trình pháp lý; một lỗ hổng có mức rủi ro thấp có thể được theo dõi theo SLA. Mọi ngoại lệ phải có owner, lý do, thời hạn và bằng chứng.

## 19. Những sai lầm thường gặp

- **Chỉ quét direct dependencies:** bỏ sót package bắc cầu nhiều tầng.
- **Bỏ qua build-time dependency:** không nhận ra plugin/compiler có thể sửa artifact hoặc đọc secret.
- **Không commit lockfile:** mỗi lần build có thể chọn đồ thị khác nhau.
- **Tin exact version là đủ:** bỏ qua checksum, signature và nguồn registry.
- **Cho package manager truy cập mọi registry:** tăng nguy cơ dependency confusion.
- **Chạy install script với quyền cao:** dependency không tin cậy có thể thực thi mã trong job có secret.
- **Chia sẻ cache giữa job khác mức tin cậy:** tạo đường cache poisoning.
- **Chỉ quét runtime image:** bỏ qua builder và toolchain đã tạo artifact.
- **Không kiểm tra artifact cuối:** package build-only có thể lọt vào runtime image.
- **Cập nhật lockfile tự động không review:** kéo thay đổi ngoài dự kiến vào release.
- **Bỏ qua package vì không khai báo trực tiếp:** không xử lý được lỗ hổng trong graph.
- **Coi SBOM là chứng nhận an toàn:** SBOM mô tả thành phần nhưng không tự xác minh chúng.
- **Không liên kết provenance với dependency snapshot:** khó xác định artifact được tạo từ graph nào.

## 20. Tiêu chí hoàn thành một vòng quản lý build dependency

Một pipeline có thể được xem là quản lý dependency có kiểm soát khi:

1. Phụ thuộc trực tiếp, bắc cầu và build-time-only được nhận diện.
2. Dependency graph được tạo từ resolver và lockfile thực tế.
3. Mỗi direct dependency có mục đích và owner.
4. Registry, namespace và nguồn tải được giới hạn.
5. Lockfile được quản lý, review và dùng trong CI.
6. Phiên bản và nội dung được pin hoặc xác minh bằng integrity metadata.
7. Build scripts, plugins và lifecycle hooks được xem là mã thực thi.
8. Cache được phân vùng theo trust boundary và không chứa credential.
9. Builder và runtime image được phân biệt, quét và pin.
10. Scanner phân tích toàn bộ dependency graph và hỗ trợ truy ngược dependency path.
11. SBOM và provenance liên kết được artifact với source, builder và dependency snapshot.
12. Security gate chặn dependency không được phép hoặc lỗ hổng vượt policy.
13. Quy trình update, ngoại lệ và rollback có owner và thời hạn.
14. Có bằng chứng rằng artifact cuối chỉ chứa thành phần dự kiến.

Nếu chưa thể xác định scope hoặc nguồn của một dependency, hãy ghi nhận khoảng trống và điều tra trước khi cấp quyền phát hành. Không coi package manager cài thành công là bằng chứng rằng dependency hợp lệ hoặc an toàn.

## 21. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ quản lý dependency và build:

- **NIST SP 800-218, Secure Software Development Framework (SSDF):** thực hành phát triển phần mềm an toàn và bảo vệ quy trình build.
- **NIST SP 800-161 Rev. 1, Cybersecurity Supply Chain Risk Management Practices:** quản lý rủi ro chuỗi cung ứng phần mềm.
- **OWASP Dependency-Check và Dependency-Track:** phân tích và theo dõi rủi ro dependency.
- **OWASP Software Component Verification Standard (SCVS):** khung xác minh thành phần phần mềm.
- **SLSA:** provenance và mức bảo đảm của quy trình build.
- **CycloneDX và SPDX:** định dạng SBOM.
- **Tài liệu package manager tương ứng:** lockfile, integrity verification, repository configuration và lifecycle scripts.
- **Tài liệu container builder:** multi-stage build, image digest, cache và secret handling.

Tên scope, lockfile và hành vi resolver khác nhau giữa hệ sinh thái. Hãy đối chiếu tài liệu phiên bản đang dùng, kiểm tra dependency graph thực tế và xác minh artifact đầu ra. Mục tiêu là biết chính xác mã nào được kéo vào pipeline, vì sao nó có mặt, ai chịu trách nhiệm và bằng chứng nào liên kết nó với bản dựng được phát hành.
