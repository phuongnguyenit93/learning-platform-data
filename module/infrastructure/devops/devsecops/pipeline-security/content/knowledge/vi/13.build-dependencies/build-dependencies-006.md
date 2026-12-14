# Script cài đặt và tác dụng phụ khi lấy phụ thuộc

Quá trình lấy dependency trong pipeline CI/CD có thể thực thi mã. Một lệnh cài package tưởng như chỉ tải file về có thể kích hoạt lifecycle hook, build backend, plugin, native extension hoặc script do package cung cấp. Các thành phần này thường chạy với quyền của tiến trình cài đặt và có thể kế thừa biến môi trường, token, filesystem, network access và credential mà job đang có. Nếu job tải dependency chưa được thẩm định trong khi giữ secret hoặc quyền ghi rộng, một package độc hại có thể lạm dụng quyền của pipeline mà không cần khai thác lỗ hổng của runner.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, dependency phải được xem là đầu vào có thể chứa mã thực thi. Cần phân biệt tải package với chạy script của package; xác định nguồn và phiên bản chính xác; kiểm soát lifecycle hook và build backend; giới hạn quyền của job; cô lập quá trình cài đặt/build; và xác minh artifact trước khi chuyển sang bước publish hoặc deploy. Lockfile và checksum giúp xác định nội dung được chọn, nhưng không chứng minh mã trong package là an toàn.

## 1. Tải dependency không chỉ là tải dữ liệu

Một package manager có thể thực hiện nhiều hoạt động trong một lệnh:

1. Đọc manifest và lockfile.
2. Giải quyết phiên bản trực tiếp và phiên bản bắc cầu.
3. Kết nối registry hoặc nguồn package để tải archive.
4. Kiểm tra integrity/hash nếu cấu hình có hỗ trợ.
5. Giải nén package và tạo cây dependency.
6. Chạy lifecycle script, plugin, build backend hoặc native extension theo quy tắc của hệ sinh thái.
7. Tạo file thực thi, binary, cache hoặc metadata dùng ở bước build/test.

Các bước cuối có thể thực thi mã do nhà phát hành package kiểm soát. Vì vậy, cần phân biệt:

- **Resolve/fetch:** xác định package và tải nội dung từ nguồn.
- **Install/configure:** giải nén, liên kết package, tạo môi trường hoặc chạy hook cài đặt.
- **Build:** thực thi compiler, build backend, plugin, script hoặc native extension để tạo đầu ra.
- **Run/test:** thực thi mã ứng dụng, test và công cụ đã cài.

Một package có thể không chạy script khi fetch nhưng chạy mã ở giai đoạn install hoặc build. Ngược lại, một lệnh cài đặt có thể tự động kết hợp nhiều giai đoạn. Cần đọc tài liệu và kiểm tra hành vi của đúng phiên bản package manager đang dùng, thay vì giả định lệnh install chỉ tải file.

## 2. Những loại script và tác dụng phụ thường gặp

| Thành phần | Ví dụ | Thời điểm có thể chạy | Tác động cần đánh giá |
|---|---|---|---|
| Lifecycle hook | preinstall, install, postinstall, prepare | Khi cài hoặc đóng gói package | Đọc environment, tải binary, tạo file hoặc gọi network |
| Build backend | PEP 517 backend, plugin build | Khi build package từ source distribution | Thực thi mã backend và dependency build |
| Native extension | Script cấu hình/biên dịch thư viện native | Khi cài package cần biên dịch | Chạy compiler và lệnh tùy chỉnh |
| Build script | Cargo build script, Makefile, Gradle task | Trong quá trình build | Đọc file, gọi tool, tạo code hoặc tải thành phần khác |
| Plugin | Maven/Gradle/plugin package manager | Khi build hoặc resolve cấu hình | Chạy logic của plugin trong tiến trình build |
| Package manager script | Script do dự án khai báo | Khi install, prepare, publish hoặc chạy command | Có thể thực hiện tác vụ tùy ý trong quyền của job |
| MSBuild target | File props/targets đi kèm package | Khi project được đánh giá hoặc build | Thay đổi task và hành vi build |

Tác dụng phụ không chỉ là cài thêm file. Script có thể tạo process, sửa PATH, thay cấu hình Git, ghi cache, tải binary, truy cập dịch vụ nội bộ, sửa artifact hoặc gửi dữ liệu ra ngoài. Một package có tên và phiên bản hợp lệ vẫn có thể chứa script không an toàn.

### 2.1. Ví dụ đường thực thi gián tiếp

Một workflow có thể chỉ gọi package manager, nhưng chuỗi thực thi thực tế dài hơn:

~~~mermaid
flowchart TD
    A["Workflow gọi package manager"] --> B["Đọc manifest và lockfile"]
    B --> C["Tải dependency"]
    C --> D["Lifecycle hook / Build backend / Plugin"]
    D --> E["Process chạy với quyền của job"]
    E --> F["Environment / Filesystem / Cache"]
    E --> G["Network / API / Registry"]
    E --> H["Binary / Artifact / Build output"]
~~~

Khi đánh giá bảo mật, phải truy vết cả script được gọi trực tiếp và những thành phần mà nó gọi tiếp. Một package có thể tải một công cụ khác hoặc gọi script con trong lúc cài đặt; việc chỉ review lệnh install trong workflow sẽ bỏ sót đường thực thi này.

## 3. Rủi ro khi script cài đặt thừa hưởng quyền của job

Script cài đặt thường chạy dưới cùng user và security context với package manager. Nếu job có quyền đọc source riêng tư, token ghi repository, secret cloud, credential registry hoặc OIDC permission, script có thể thử sử dụng những quyền đó.

Các rủi ro chính:

- **Lộ secret:** script đọc biến môi trường hoặc file được mount rồi truyền dữ liệu qua network, log, cache hoặc artifact.
- **Sửa repository:** token ghi có thể được dùng để thay branch, tag, release hoặc workflow.
- **Thay package:** credential registry có thể cho phép publish package độc hại dưới namespace hợp lệ.
- **Leo thang qua workload identity:** mã chạy trong job có OIDC permission có thể yêu cầu token và thử đổi lấy credential ở cloud.
- **Làm nhiễm cache:** script ghi file hoặc binary mà job tin cậy dùng ở lần chạy sau.
- **Thay đầu ra build:** script có thể thay binary, manifest, checksum hoặc metadata trước khi artifact được upload.
- **Truy cập mạng nội bộ:** job có route đến registry, metadata service hoặc control plane có thể bị lợi dụng làm điểm truy cập.

Không cần package thoát khỏi container hoặc sandbox để thực hiện các hành động này. Nếu tiến trình được phép đọc secret hoặc dùng token, mã package có thể sử dụng quyền hợp lệ ngay trong môi trường cách ly.

## 4. Lockfile và checksum giúp gì, không giúp gì?

Lockfile ghi lại phiên bản dependency đã giải quyết, thường gồm cả dependency bắc cầu và thông tin nguồn tải. Integrity hash giúp xác minh archive tải về khớp với giá trị được ghi nhận. Các cơ chế này giảm nguy cơ version drift, dependency substitution và thay đổi ngoài ý muốn giữa các lần build.

Tuy nhiên:

- Lockfile không chứng minh package được chọn là an toàn.
- Hash chỉ chứng minh nội dung khớp với giá trị tham chiếu; nếu package độc hại đã được khóa vào lockfile thì hash vẫn đúng.
- Lockfile không tự bảo đảm registry, tài khoản phát hành hoặc quy trình cập nhật package đáng tin.
- Lockfile không ngăn script hợp lệ của package thực thi trong job.
- Một package có thể kéo theo plugin, build backend hoặc binary khác không được nhóm nhận diện nếu chỉ nhìn dependency trực tiếp.

Do đó, cần kết hợp lockfile với review thay đổi dependency, nguồn registry được phê duyệt, kiểm tra hash/chữ ký khi có, quét lỗ hổng, đánh giá script và provenance của package. Mọi thay đổi lockfile nên được review như thay đổi mã có thể làm thay đổi hành vi pipeline.

## 5. Các hệ sinh thái package có hành vi thực thi khác nhau

Không có một công tắc chung áp dụng cho mọi package manager. Nhóm cần hiểu đúng cách hệ sinh thái của mình xử lý script.

| Hệ sinh thái | Cơ chế có thể thực thi mã | Kiểm soát cần xem xét |
|---|---|---|
| npm | Lifecycle scripts như preinstall, install, postinstall, prepare | Lockfile, chính sách scripts, package được phép chạy hook, quyền của job |
| pnpm/Yarn | Lifecycle scripts và build scripts của dependency | Cấu hình cho phép script theo package, pin phiên bản package manager |
| Python/pip | PEP 517 build backend khi build từ source distribution; native build | Ưu tiên wheel đã kiểm tra khi phù hợp, hash/lock, build isolation và runner không có secret |
| Cargo/Rust | build.rs và tiến trình build script của crate | Cargo.lock, chế độ locked/frozen phù hợp, kiểm soát crate và sandbox build |
| Maven/Gradle | Plugin và task được gọi trong quá trình build; wrapper có thể tải distribution | Pin plugin/wrapper, xác minh checksum, review build logic và giới hạn quyền |
| Ruby/Bundler | Native extension và hook/plugin của gem | Gemfile.lock, nguồn gem được phê duyệt, đánh giá native extension |
| Composer/PHP | Composer scripts và plugin | Lockfile, giới hạn plugin/script, không chạy composer với secret phát hành |
| NuGet/.NET | MSBuild props/targets và task được package cung cấp khi project được đánh giá/build | Lock mode, nguồn package, review build targets và quyền của build job |

Hành vi cụ thể thay đổi theo phiên bản công cụ và cấu hình dự án. Trước khi bật chính sách chặn script, cần thử trên đúng toolchain và xác định package nào thật sự cần hook để build đúng. Tránh tắt tất cả script một cách máy móc rồi vô tình tạo một quy trình không tái lập hoặc khiến nhóm bật lại quyền rộng mà không review.

### 5.1. Ví dụ với npm

Npm hỗ trợ tùy chọn **--ignore-scripts** để bỏ qua các script được khai báo trong package metadata trong quá trình cài đặt. Các command được gọi rõ ràng như **npm test** hoặc **npm run build** vẫn chạy script mà người dùng yêu cầu; cần hiểu chính xác semantics của phiên bản npm đang dùng.

~~~bash
# Cài dependency từ lockfile và bỏ qua lifecycle scripts trong giai đoạn cài.
npm ci --ignore-scripts

# Chỉ chạy các script dự án đã được review trong job build riêng.
npm run build
~~~

Đây là ví dụ kiểm soát, không phải cấu hình phù hợp cho mọi dự án. Một số dependency cần install script để tải binary hoặc biên dịch native module; khi bỏ qua hook, package có thể không hoạt động. Nếu cần cho phép script, lập allowlist package cụ thể, review script và chạy trong job cô lập không có secret hoặc quyền publish. Không bật script hàng loạt chỉ để sửa lỗi cài đặt.

### 5.2. Ví dụ với Python

Khi pip cài package từ source distribution, build backend theo PEP 517 có thể chạy để tạo wheel. Build isolation tạo môi trường Python riêng cho dependency build nhưng không phải sandbox bảo mật: backend vẫn có thể chạy mã và sử dụng quyền hệ điều hành, filesystem hoặc network mà runner cung cấp.

Nếu hệ sinh thái và dependency cho phép, có thể ưu tiên wheel đã được kiểm tra, khóa phiên bản và hash, hoặc dùng wheelhouse nội bộ được tạo bởi builder riêng. Tùy chọn chỉ dùng binary như **--only-binary=:all:** có thể giúp tránh build từ source cho package phù hợp, nhưng sẽ thất bại nếu không có wheel tương thích. Không nên bỏ qua lỗi rồi tự động cài source trong job có quyền cao.

### 5.3. Ví dụ với Cargo

Cargo có thể chạy build script **build.rs** của crate trong quá trình build. **Cargo.lock** và chế độ **--locked**/**--frozen** giúp giữ dependency graph ổn định, nhưng không ngăn build script thực thi. Cần review crate mới, kiểm soát network của build, dùng cache/vendor có nguồn rõ ràng và chạy compiler trong runner không có credential phát hành.

## 6. Tách fetch, install và build theo ranh giới quyền

Tách giai đoạn giúp giảm số thành phần được tiếp cận credential:

1. **Resolve và fetch:** dùng lockfile, registry allowlist và quyền đọc tối thiểu; không có secret production hoặc token ghi.
2. **Install/build có thể thực thi script:** chạy trên runner ephemeral, không có credential phát hành, giới hạn filesystem và network.
3. **Kiểm tra đầu ra:** quét dependency, binary và artifact; xác minh digest và provenance.
4. **Publish/sign/deploy:** job riêng lấy credential ngắn hạn sau khi policy đạt; không chạy lại hook chưa thẩm định trong job có quyền cao.

Trong một số dự án, fetch và install không thể tách hoàn toàn vì package manager tự động chạy hook. Khi đó, coi toàn bộ lệnh cài đặt là thực thi mã không tin cậy và cấp quyền tương ứng. Có thể tải archive vào kho nội bộ trước, sau đó build trong sandbox không có network hoặc chỉ có egress giới hạn.

Không truyền secret qua output, cache hoặc artifact giữa các giai đoạn. Job sau cần credential thì tự lấy từ secret manager hoặc workload identity theo danh tính và điều kiện riêng.

## 7. Thiết kế runner cho dependency có script

Vì hook và build backend có thể thực thi mã tùy ý, job cài dependency cần được cấu hình như job chạy mã chưa thẩm định:

- Runner ephemeral hoặc VM sạch cho mỗi job.
- User không đặc quyền; không chạy package manager với quyền quản trị host nếu không cần.
- Không truyền secret phát hành, khóa ký, cloud key hoặc token ghi.
- Không cấp OIDC permission nếu bước cài dependency không cần federation.
- Không mount home directory, Docker socket, SSH agent hoặc credential store của host.
- Network egress chỉ đến registry, mirror và dịch vụ build được phép.
- Giới hạn CPU, memory, process, thời gian và dung lượng file.
- Tách workspace, cache và artifact theo repository, branch và mức tin cậy.
- Ghi log nguồn package, phiên bản, hash, script policy và kết quả build.

Container có thể giảm truy cập host nhưng vẫn chia sẻ kernel; nếu mã nguồn ngoài có mức độ rủi ro cao, cân nhắc VM hoặc microVM dùng một lần. Dù dùng công nghệ nào, không cấp secret mà tiến trình cần bảo vệ khỏi chính nó.

## 8. Quản lý registry, mirror và nguồn package

Nguồn tải dependency là một phần của trust boundary. Một package manager có thể tìm package từ nhiều registry, URL, Git repository hoặc nguồn được khai báo trong manifest. Cấu hình không rõ ràng có thể dẫn đến dependency confusion, typosquatting hoặc tải nhầm package từ nguồn ngoài.

Các kiểm soát:

- Khai báo registry/mirror được phép cho từng namespace hoặc scope.
- Không để package nội bộ có thể bị thay thế bởi package cùng tên từ registry công cộng.
- Kiểm tra tên package, namespace, maintainer và lịch sử phiên bản khi thêm dependency mới.
- Pin version và commit SHA cho dependency lấy trực tiếp từ Git.
- Dùng lockfile và integrity hash; xác minh chữ ký/provenance khi hệ sinh thái hỗ trợ.
- Proxy hoặc mirror nội bộ nên ghi nhận nguồn upstream, digest và thời điểm cache.
- Chặn URL tùy ý hoặc repository không được phê duyệt trong cấu hình build nếu không có ngoại lệ.

Mirror nội bộ giúp kiểm soát nguồn và khả năng tái lập, nhưng không tự làm package an toàn. Nếu mirror đã lưu package độc hại, nó sẽ tiếp tục phân phối đúng nội dung đó. Cần quy trình review, quarantine và loại bỏ package bị phát hiện.

## 9. Kiểm soát script theo allowlist và ngoại lệ

Một số package cần script để tải binary tương thích nền tảng, biên dịch native extension hoặc tạo file cần thiết. Thay vì cho phép mọi script, hãy quản lý ngoại lệ theo từng package và phiên bản.

Một bản ghi allowlist nên có:

- Tên package và namespace đầy đủ.
- Phiên bản hoặc phạm vi phiên bản được phép.
- Registry/source và integrity hash.
- Tên hook hoặc build step được phép chạy.
- Mục đích kỹ thuật và tác dụng phụ dự kiến.
- Owner chịu trách nhiệm và người phê duyệt.
- Quyền cần thiết, network endpoint và filesystem path.
- Runner/job được phép chạy hook.
- Ngày rà soát, hạn ngoại lệ và điều kiện thu hồi.

Khi nâng phiên bản package, review lại script vì nội dung hook có thể thay đổi. Không coi việc package đã nằm trong allowlist là chấp thuận mọi phiên bản tương lai. Nếu script bắt buộc cần network, chỉ cho phép endpoint cần thiết và không cấp secret có thể bị đọc.

## 10. Cache dependency và tác dụng phụ giữa các lần chạy

Cache tăng tốc build nhưng có thể trở thành kênh persistence hoặc truyền dữ liệu giữa các mức tin cậy. Một job pull request có thể ghi file vào cache; job release sau đó khôi phục cache và thực thi file đó trong ngữ cảnh có quyền cao.

Thiết kế cache an toàn:

- Phân tách cache theo repository, branch, hệ điều hành, toolchain và mức độ tin cậy.
- Không để job không tin cậy ghi cache được job publish/deploy sử dụng.
- Dùng key có lockfile hash và phiên bản toolchain; không chỉ dùng một key cố định cho mọi branch.
- Không cache thư mục chứa secret, credential hoặc file cấu hình nhạy cảm.
- Kiểm tra nguồn cache và digest nếu cache có thể chứa binary/script thực thi.
- Có thời hạn, quy trình purge và audit cho cache nhạy cảm.
- Nếu không thể chứng minh nguồn cache, tạo lại từ dependency đã xác minh.

Cache dependency nên ưu tiên archive bất biến và metadata nguồn hơn là cache toàn bộ workspace. Không dùng cache như bằng chứng provenance; nó chỉ là tối ưu hiệu năng.

## 11. Kiểm tra và chứng minh đầu ra sau build

Sau khi script cài đặt và build chạy xong, không tự động tin artifact. Job kiểm tra cần xác minh:

1. Dependency graph thực tế khớp lockfile được review.
2. Nguồn package, version và hash khớp registry/policy được phép.
3. Script hoặc build backend được chạy nằm trong chính sách cho phép.
4. Kết quả scan và security gate gắn với đúng artifact digest.
5. Provenance xác định source commit, builder identity và đầu vào build.
6. Artifact không chứa secret, credential, file tạm hoặc dữ liệu không dự kiến.
7. Job publish chỉ nhận artifact đã xác minh và dùng quyền ghi riêng.

SBOM có thể mô tả các thành phần được đưa vào artifact; provenance mô tả cách artifact được tạo. Hai loại bằng chứng bổ sung cho nhau nhưng không chứng minh package không có mã độc. Cần kết hợp kiểm tra dependency, review nguồn, scan, sandbox và kiểm soát quyền.

## 12. Phát hiện hành vi bất thường của script cài đặt

Các tín hiệu cần theo dõi:

- Dependency mới thêm lifecycle hook, build backend hoặc plugin mà không có lý do rõ ràng.
- Script cài đặt tải binary từ domain không nằm trong registry hoặc mirror được phê duyệt.
- Job cài dependency truy cập secret manager, cloud metadata hoặc API không thuộc nhiệm vụ.
- Process cài đặt đọc environment, file credential hoặc thư mục host ngoài dự kiến.
- Network egress tăng đột biến hoặc kết nối đến endpoint mới.
- Script sửa file ngoài workspace, cấu hình Git, PATH hoặc cache dùng chung.
- Hash package tải về không khớp lockfile hoặc metadata registry.
- Artifact đầu ra chứa file thực thi, script hoặc dependency không có trong SBOM.
- Job dependency chạy với token ghi, secret production hoặc OIDC permission không cần thiết.

Log nên liên kết repository, commit, lockfile hash, package/version, registry, integrity hash, script policy, run ID, job ID, runner identity và artifact digest. Không ghi secret hoặc token thô. Nếu package manager chạy hook nền hoặc ẩn output, bật telemetry phù hợp ở runner/process/network để vẫn có thể truy vết.

## 13. Ứng phó khi phát hiện dependency script độc hại

Khi nghi ngờ package hoặc hook đã thực thi hành vi trái phép:

1. Dừng job và ngăn runner nhận công việc mới; bảo toàn log và metadata.
2. Thu hồi hoặc xoay vòng credential mà job có thể đã đọc.
3. Cô lập runner và giữ lại thông tin process, network, workspace, cache và artifact phục vụ điều tra.
4. Xác định package, phiên bản, registry, digest, hook, build backend và các dependency bắc cầu liên quan.
5. Tìm mọi workflow/repository đã tải hoặc chạy cùng package/version.
6. Quarantine package ở mirror/registry nội bộ và ngăn pipeline tiếp tục resolve phiên bản đó.
7. Kiểm tra repository, registry, cloud resource và môi trường triển khai xem có thay đổi trái phép không.
8. Xóa cache/artifact có nguy cơ; build lại từ dependency đã xác minh trong runner sạch.
9. Cập nhật lockfile, allowlist, registry policy và security gate; ghi nhận bài học và owner.

Nếu script có thể đã đọc secret, giả định credential đã bị sao chép ngay cả khi log không cho thấy rò rỉ. Xóa package khỏi cache không thu hồi token đã bị lấy; cần xử lý ở hệ thống phát hành credential và điều tra các hành động sau đó.

## 14. Checklist bảo vệ quá trình lấy và cài dependency

- [ ] Lockfile được commit, review và dùng ở chế độ không tự thay đổi trong CI.
- [ ] Registry, mirror, Git source và namespace package được giới hạn theo policy.
- [ ] Package mới và thay đổi lockfile được review, gồm cả dependency bắc cầu.
- [ ] Đã xác định lifecycle hook, build backend, plugin và native extension có thể chạy.
- [ ] Script không cần thiết bị tắt; ngoại lệ được allowlist theo package/version và có owner.
- [ ] Job cài dependency không có secret phát hành, token ghi hoặc quyền production.
- [ ] OIDC permission chỉ cấp cho job tin cậy cần federation.
- [ ] Runner ephemeral, user không đặc quyền và network egress được giới hạn.
- [ ] Không mount credential host, Docker socket hoặc workspace dùng chung có quyền rộng.
- [ ] Cache tách theo mức tin cậy và không được job không tin cậy ghi cho job release.
- [ ] Dependency hash/chữ ký/provenance được xác minh theo khả năng hệ sinh thái.
- [ ] Artifact được quét, kiểm tra digest và provenance trước khi publish/deploy.
- [ ] Có log liên kết package/version, script, runner, run ID và artifact digest.
- [ ] Có runbook quarantine package, thu hồi credential và build lại từ nguồn sạch.

## Kết luận

Script cài đặt và build backend biến quá trình lấy dependency thành một hoạt động thực thi mã. Lockfile, checksum và registry nội bộ giúp kiểm soát nội dung được chọn, nhưng không ngăn một package hợp lệ về mặt integrity thực hiện tác dụng phụ nguy hiểm. Pipeline cần nhận diện hook và plugin theo từng hệ sinh thái, review thay đổi dependency, giới hạn script được phép chạy, không cấp secret hoặc quyền ghi rộng cho job cài đặt, cô lập runner và kiểm soát cache/network. Sau build, artifact phải được xác minh bằng digest, scan và provenance trước khi chuyển sang publish, signing hoặc deploy.
