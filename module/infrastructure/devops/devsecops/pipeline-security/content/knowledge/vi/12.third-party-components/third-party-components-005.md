# Phụ thuộc bắc cầu và script mà thành phần tải thêm

Một thành phần bên thứ ba thường không đứng riêng lẻ. Package có thể kéo theo dependency khác; action/plugin có thể cài công cụ hoặc tải binary khi chạy; image có thể cài package trong lúc build; module IaC có thể gọi provider hoặc module con. Vì vậy, chỉ kiểm tra tên và phiên bản của thành phần được khai báo trực tiếp chưa đủ để biết toàn bộ mã nào sẽ được đưa vào pipeline và thực thi trên runner.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần kiểm soát **phụ thuộc bắc cầu và script mà thành phần tải thêm**. Mục tiêu là nhận diện toàn bộ cây phụ thuộc và mọi bước tải/thi hành động, xác minh nguồn cùng nội dung, giới hạn quyền và mạng, rồi ghi bằng chứng để truy vết đến artifact phát hành. Một lockfile hoặc commit SHA là nền tảng quan trọng, nhưng không bảo đảm thành phần không tải thêm mã động hoặc chạy script cài đặt với quyền của job.

## 1. Hiểu cây phụ thuộc và đầu vào lồng nhau

**Phụ thuộc trực tiếp** là thành phần được khai báo trực tiếp trong manifest, workflow hoặc cấu hình build. **Phụ thuộc bắc cầu** là thành phần được một phụ thuộc khác yêu cầu. Cây có thể sâu nhiều cấp và thay đổi khi resolver chọn phiên bản hoặc tùy chọn theo hệ điều hành, kiến trúc hay môi trường.

Ví dụ:

```text
Repository
  └── application-library A (direct)
        ├── parser B (transitive)
        │     └── compression C (transitive)
        └── helper D (transitive)
              └── native-binary E (downloaded during install)
```

Thành phần E có thể không xuất hiện trong manifest ban đầu. Nó có thể được tải từ URL trong script cài đặt, được giải nén vào cache rồi gọi như một executable. Nếu chỉ review A và lockfile của ngôn ngữ mà không kiểm tra script tải E, nhóm có thể bỏ sót một nguồn mã thực thi khác.

Đầu vào lồng nhau còn xuất hiện ở nhiều lớp:

- Package phụ thuộc package khác hoặc tải binary theo nền tảng.
- Action gọi action con, tải CLI hoặc cài plugin trong lúc job chạy.
- Dockerfile tải package hệ điều hành, script bootstrap hoặc image phụ trong các chỉ thị build.
- Build plugin tải extension, compiler tool hoặc schema generator.
- Module IaC gọi module con và tải provider/plugin.
- Công cụ kiểm thử tải browser, driver, fixture hoặc image dịch vụ phụ trợ.
- Script deploy gọi CLI khác hoặc tải manifest từ endpoint bên ngoài.

Hãy xem mọi lần tải nội dung mới là một cạnh trong cây phụ thuộc, kể cả khi nội dung đó không được quản lý bởi package manager chính.

## 2. Vì sao dependency bắc cầu làm tăng rủi ro?

Mỗi dependency mở rộng phạm vi nhà phát hành, kho mã, registry, quy trình build và quyền có thể bị ảnh hưởng. Dependency bắc cầu thường ít được nhóm ứng dụng review trực tiếp nhưng vẫn có thể chạy mã trong lúc cài đặt, import, build hoặc test.

Các rủi ro chính:

- **Tấn công chuỗi cung ứng:** tài khoản maintainer, registry hoặc quy trình phát hành của một dependency bị chiếm quyền.
- **Dependency confusion/typosquatting:** resolver tải package cùng tên hoặc tên gần giống từ namespace/registry không được phép.
- **Install-time execution:** script `preinstall`, `install`, `postinstall`, build hook hoặc plugin thực thi trong lúc cài.
- **Dynamic download:** script tải binary, script shell, browser, compiler hoặc công cụ theo tag/URL có thể thay đổi.
- **Platform-specific behavior:** thành phần tải mã khác nhau tùy OS, kiến trúc hoặc biến môi trường; kiểm tra trên một runner có thể không bao phủ runner khác.
- **Privilege inheritance:** script cài đặt kế thừa quyền của tiến trình package manager, có thể đọc workspace, token hoặc secret trong môi trường.
- **Hidden network path:** thành phần mở kết nối ra host chưa được liệt kê trong allowlist hoặc gửi dữ liệu ra ngoài.
- **Incomplete inventory:** SBOM chỉ phản ánh package được công cụ nhận diện và có thể bỏ sót binary/script tải động nếu quy trình thu thập không bao phủ chúng.

Mức rủi ro phụ thuộc vào việc thành phần có thực thi mã hay không, quyền của tiến trình, khả năng truy cập mạng, dữ liệu mà nó đọc được và artifact nào được tạo sau đó.

## 3. Kiểm kê toàn bộ cây phụ thuộc

Tạo danh mục cho mỗi build target và môi trường. Danh mục cần thể hiện cả dependency do resolver quản lý và đầu vào tải thêm ngoài resolver.

| Nguồn | Cần kiểm kê | Bằng chứng phù hợp |
|---|---|---|
| Package manager | Dependency trực tiếp/gián tiếp, phiên bản resolve, optional/platform dependency | Lockfile, dependency tree, checksum/integrity và registry source |
| Script cài đặt | Lifecycle hook, build script, setup hook, lệnh con | Nội dung script, process log, network log và danh sách file được tạo |
| Action/plugin | Action con, CLI, binary, plugin hoặc script tải lúc runtime | Commit SHA, mã nguồn action, URL/digest tải thêm và quyền job |
| Container build | Image nền, package OS, script bootstrap, artifact tải trong `RUN` | Dockerfile, digest image, package manifest, checksum và build log |
| Toolchain/build plugin | Compiler plugin, extension, generator, annotation processor | Phiên bản, repository, lockfile và cấu hình plugin |
| IaC | Provider, module con, provisioner, external data source | Lockfile provider, module revision, source registry và plan log |
| Test/deploy tool | Browser, driver, scanner rule, CLI, schema và manifest | Phiên bản/digest, nguồn tải, cấu hình và quyền sử dụng |

Thu thập thông tin theo từng hệ điều hành và kiến trúc nếu resolver hoặc script có thể chọn nội dung khác nhau. Lưu cả dependency đã resolve và các URL/host thực tế được truy cập trong quá trình cài đặt hoặc build. Không ghi secret hay header xác thực vào báo cáo kiểm kê.

## 4. Lockfile giúp ích nhưng không bao phủ mọi script tải thêm

Lockfile thường khóa phiên bản dependency và đôi khi cả checksum của package. Nó giúp resolver chọn cùng một tập package, nhưng phạm vi bảo vệ tùy công cụ:

- Một package có thể chứa lifecycle script chạy sau khi tải về.
- Build backend có thể yêu cầu dependency bổ sung để biên dịch source distribution.
- Plugin có thể tải binary riêng từ URL không xuất hiện trong lockfile chính.
- Script cài đặt có thể lấy phiên bản mới nhất từ endpoint khác.
- Image build có thể chạy package manager của hệ điều hành mà không dùng lockfile ứng dụng.

Vì vậy, kiểm tra lockfile cần đi kèm review script cài đặt, hook build, plugin và lệnh mạng. Với các công cụ hỗ trợ, dùng chế độ locked/frozen và xác minh hash package; với đầu vào tải thêm, cần pin version/digest và kiểm tra độc lập.

Ví dụ minh họa trong `package.json`:

```json
{
  "scripts": {
    "postinstall": "node scripts/setup.js"
  }
}
```

Khi package manager cài dependency, `postinstall` có thể chạy script trong ngữ cảnh tiến trình cài đặt. Review `scripts/setup.js` và mọi script mà nó gọi; xác định nó có tải binary, ghi file vào thư mục dùng chung hoặc đọc biến môi trường hay không. Lockfile ghi phiên bản package nhưng không giải thích đầy đủ hành vi của script đó.

## 5. Kiểm tra lifecycle hook và build script

Các hệ sinh thái có cơ chế thực thi khác nhau. Cần biết chính xác lệnh nào chạy tự động khi cài đặt, resolve hoặc build:

- **Node.js:** các script lifecycle như `preinstall`, `install`, `postinstall`, `prepare` và script của dependency có thể chạy khi package manager cài hoặc chuẩn bị package.
- **Python:** source distribution có thể dùng PEP 517 build backend và build dependency; quá trình tạo wheel có thể thực thi mã của backend hoặc script trong package.
- **Rust:** `build.rs` có thể chạy trong quá trình build crate và sinh cấu hình hoặc file đầu ra.
- **Java/Maven/Gradle:** plugin, extension, annotation processor và task có thể chạy mã trong lifecycle build.
- **Go:** generator hoặc script được gọi từ Makefile/build pipeline có thể tải và thực thi công cụ bổ sung.
- **.NET:** MSBuild target, task hoặc package build asset có thể thực thi trong restore/build tùy cấu hình.
- **Terraform/IaC:** provider, provisioner, external data source hoặc module có thể thực thi plugin và gọi API khi plan/apply.

Khi review, ghi rõ hook nào được bật, lúc nào chạy, user nào thực thi, biến môi trường nào có mặt, network nào được phép và file nào có thể sửa. Không giả định package chỉ chứa thư viện được import; nhiều package thực thi mã ngay trong giai đoạn cài đặt.

### Hạn chế script cài đặt khi phù hợp

Nếu package manager hỗ trợ tắt lifecycle script, cân nhắc dùng chế độ đó trong giai đoạn tải/resolve, sau đó chỉ chạy các bước build cần thiết trong môi trường cô lập. Ví dụ `npm ci --ignore-scripts` có thể ngăn lifecycle script tự chạy trong quá trình cài đặt, nhưng một số dependency cần script để biên dịch native module hoặc chuẩn bị binary. Nếu phải cho phép, dùng allowlist và thực thi rõ ràng từng bước sau khi review.

Không bật hoặc tắt script một cách máy móc. Cần thử nghiệm chức năng, xác định script bắt buộc, kiểm tra nội dung và giới hạn quyền khi chạy. Việc bỏ qua hook không thay thế kiểm tra dependency; mã có thể vẫn được thực thi ở giai đoạn build hoặc runtime.

## 6. Theo dõi binary và script tải động

Một dependency có thể tải binary theo OS/architecture từ URL trong mã cài đặt. Các URL dạng `latest`, tag di động hoặc endpoint CDN có thể trả về nội dung khác nhau giữa các lần chạy.

Với mỗi lần tải thêm, cần xác định:

- URL, host, scheme và cơ chế redirect.
- Publisher, repository và quy trình phát hành của binary.
- Phiên bản và digest/checksum mong đợi.
- Chữ ký hoặc attestation nếu nhà cung cấp hỗ trợ.
- Đường dẫn lưu, quyền file và tiến trình nào sẽ thực thi binary.
- Dữ liệu môi trường hoặc tham số nào được gửi đến endpoint.
- Cách cập nhật, thu hồi và chặn phiên bản bị phát hiện có vấn đề.

Ưu tiên lưu binary đã xác minh trong registry/artifact repository nội bộ theo digest. Không thực thi nội dung tải về chỉ vì HTTPS thành công hoặc tên file có phiên bản. TLS bảo vệ kênh truyền; nó không chứng minh publisher hay nội dung là đúng.

Ví dụ kiểm tra checksum trước khi chạy:

```sh
curl --fail --location --output tool.tar.gz "$APPROVED_TOOL_URL"
printf '%s  %s\n' "$EXPECTED_SHA256" "tool.tar.gz" | sha256sum --check --status
tar -xzf tool.tar.gz -C "$TOOL_DIR"
```

Đây chỉ là ví dụ minh họa. `APPROVED_TOOL_URL` và `EXPECTED_SHA256` phải đến từ cấu hình đã review và nguồn tin cậy độc lập; không lấy cả binary lẫn checksum từ cùng một endpoint không được xác minh. Cần kiểm tra an toàn đường dẫn archive trước khi giải nén, và chỉ thực thi binary sau khi xác minh nguồn, digest và quyền.

## 7. Ghim mọi lớp phụ thuộc và nguồn tải

Áp dụng pinning theo đúng loại thành phần:

- Package: phiên bản chính xác, lockfile và integrity hash.
- Git dependency/action: repository đúng và commit SHA đầy đủ.
- Container image: OCI digest, bao gồm image con theo platform khi cần.
- Binary: version, checksum/chữ ký và nguồn lưu trữ được kiểm soát.
- Provider/module IaC: version chính xác, lockfile/hash hoặc commit SHA.
- Build plugin/generator: phiên bản, nguồn và dependency của chính plugin.
- Browser/driver/scanner rule: phiên bản hoặc digest và nguồn cập nhật.

Kiểm tra cả tham chiếu nằm trong script. Một action được pin vào commit vẫn có thể tải CLI theo tag di động; một image được pin theo digest vẫn có thể cài package không khóa trong `RUN`; một package có lockfile vẫn có thể tải binary trong `postinstall`. Pinning phải bao phủ toàn bộ chuỗi từ thành phần gốc đến nội dung được thực thi cuối cùng.

## 8. Giới hạn mạng trong lúc cài đặt và build

Network egress là một kiểm soát quan trọng để phát hiện và hạn chế script tải mã tùy ý. Runner cài dependency không nên có quyền truy cập mọi host Internet hoặc mạng nội bộ chỉ vì package manager cần tải package.

- Dùng registry/proxy nội bộ làm nguồn package được phép.
- Allowlist domain/endpoint cần thiết cho package, image và binary đã phê duyệt.
- Chặn truy cập metadata endpoint, control plane và dịch vụ production từ job cài dependency thông thường.
- Ghi nhận DNS, host, port và thời điểm kết nối trong môi trường nhạy cảm.
- Tách bước tải đầu vào khỏi bước build; xác minh và lưu đầu vào trước khi chạy build offline khi có thể.
- Điều tra mọi kết nối ngoài danh sách, đặc biệt kết nối đến host mới hoặc gửi lượng dữ liệu bất thường.
- Không dùng proxy có credential rộng trong job chạy mã không đáng tin.

Nếu một dependency thực sự cần truy cập dịch vụ ngoài trong lúc cài, xác định mục đích và giới hạn đúng endpoint. Không mở toàn bộ outbound chỉ để xử lý một lỗi build chưa được điều tra.

## 9. Chạy script bên thứ ba trong môi trường cô lập

Script cài đặt và build hook cần được xem là mã thực thi. Chúng có thể chạy dưới cùng user và quyền với package manager, do đó có thể đọc file trong workspace, biến môi trường và credential mà job đang giữ.

Thiết kế môi trường cài đặt an toàn:

- Dùng runner/container tạm thời, user không phải root và workspace riêng.
- Không cấp secret production, token ghi repository, quyền ký hoặc quyền deploy cho bước cài dependency.
- Chỉ cấp credential đọc registry riêng, scope hẹp và thời hạn ngắn nếu cần tải package riêng tư.
- Giới hạn filesystem, volume mount, process, CPU, memory và network.
- Không mount Docker socket, host root hoặc thư mục home chứa credential vào container cài đặt.
- Tách job xử lý pull request/fork khỏi job build/phát hành tin cậy.
- Thu hồi credential, dọn workspace và hủy runner sau khi hoàn tất.

Việc chạy trong container không tự bảo đảm cô lập nếu container có privileged mode, host mount, socket quản trị hoặc quyền mạng rộng. Kiểm tra cấu hình runtime và runner thực tế.

## 10. Tách bước tải, xác minh và thực thi

Một thiết kế tốt phân chia các thao tác để giảm khả năng nội dung chưa xác minh được thực thi ngay:

1. **Resolve:** lấy dependency tree từ manifest/lockfile và xác định mọi nguồn ngoài.
2. **Fetch:** tải package, image, plugin và binary từ registry/endpoint được phép.
3. **Verify:** kiểm tra phiên bản, digest, checksum, chữ ký, publisher và policy.
4. **Store:** lưu đầu vào đã xác minh trong kho nội bộ bất biến hoặc cache có kiểm soát.
5. **Execute:** chạy install/build hook trong runner cô lập, không có secret ngoài nhu cầu.
6. **Record:** ghi dependency đã resolve, script được phép, nguồn tải, builder identity và kết quả scan.
7. **Publish:** chỉ phát hành artifact sau khi security gate và kiểm tra provenance đạt yêu cầu.

Tách bước không có nghĩa mọi package đều có thể được xác minh hoàn toàn trước khi chạy. Một số package cần thực thi build backend để tạo artifact. Trong trường hợp đó, ghi rõ mã nào phải chạy, kiểm tra source trước, giới hạn quyền và giữ môi trường thực thi không có credential không liên quan.

## 11. SBOM và giới hạn của công cụ kiểm kê

SBOM cung cấp danh sách thành phần trong sản phẩm hoặc artifact tại một thời điểm. Nó hữu ích để truy vấn package và phiên bản bị ảnh hưởng khi có advisory. Tuy nhiên, SBOM có thể không phản ánh đầy đủ:

- Binary được script tải sau khi package manager hoàn tất.
- Tool hoặc plugin chỉ được tải trong một nhánh workflow hiếm khi chạy.
- Script tạm thời được thực thi rồi xóa khỏi workspace.
- Dependency chỉ xuất hiện trên một OS/architecture.
- Nội dung được tải ở runtime sau khi artifact đã phát hành.

Kết hợp SBOM với lockfile, danh sách action/plugin, image digest, network log, process inventory và build provenance. Ghi rõ phạm vi quét, công cụ, phiên bản, thời điểm và giới hạn phát hiện. Không tuyên bố SBOM đầy đủ nếu các đường tải động chưa được khảo sát.

## 12. Phát hiện thay đổi bất thường trong dependency

Theo dõi thay đổi của cây phụ thuộc qua pull request và các lần build:

- Package mới hoặc publisher/namespace mới.
- Thay đổi phiên bản gián tiếp không giải thích được.
- Thêm lifecycle hook, build script, plugin hoặc binary download.
- Thêm host/URL, redirect hoặc endpoint mới trong quá trình cài đặt.
- Thay đổi quyền yêu cầu, biến môi trường, filesystem hoặc network.
- Binary hoặc image digest khác với digest đã phê duyệt.
- Thay đổi trong SBOM, provenance hoặc chữ ký.

Tự động hóa có thể tạo báo cáo diff giữa lockfile/SBOM trước và sau, nhưng maintainer cần review các thay đổi có ảnh hưởng đến mã thực thi hoặc quyền. Nếu package update thêm script cài đặt mới, đánh giá script đó như thay đổi mã nguồn có tác động bảo mật.

## 13. Xử lý khi dependency bắc cầu hoặc script tải thêm bị nghi ngờ

Khi có cảnh báo hoặc hành vi bất thường:

1. Xác định package/action/image/plugin, phiên bản, digest, URL và nguồn phát hiện.
2. Tìm repository, lockfile, workflow, runner, cache và artifact có chứa thành phần.
3. Tạm dừng cài đặt hoặc thực thi phiên bản bị nghi ngờ; chặn nguồn tải trong proxy/policy nếu cần.
4. Bảo toàn lockfile, script, binary, log tải, network event, process log, SBOM và provenance.
5. Xác định quyền của tiến trình khi script chạy; đánh giá secret, token, workspace và cloud resource có thể bị truy cập.
6. Thu hồi/rotate credential có khả năng bị lộ và cô lập runner/cache liên quan.
7. Xác minh bản thay thế từ nguồn tin cậy, pin nội dung và review mọi hook/script mới.
8. Build lại trên runner sạch, quét artifact, tạo SBOM/provenance mới và triển khai theo phê duyệt.

Nếu script đã chạy trong job có secret, hãy đánh giá secret có thể bị đọc ngay cả khi không xuất hiện trong log. Mã độc có thể gửi dữ liệu ra ngoài mà không tạo thông báo rõ ràng. Phạm vi điều tra cần dựa trên quyền và khả năng truy cập của tiến trình.

## 14. Ví dụ luồng kiểm soát dependency bắc cầu

```mermaid
flowchart TD
    A[Manifest and lockfile] --> B[Resolve full dependency tree]
    B --> C[Inventory hooks and nested downloads]
    C --> D[Fetch from approved registries]
    D --> E[Verify version, digest, signature and source]
    E --> F[Store verified inputs]
    F --> G[Isolated install/build runner]
    H[No unrelated secrets + restricted egress] --> G
    G --> I[Run reviewed hooks and build scripts]
    I --> J[Scan output and generate SBOM]
    J --> K[Provenance and security gates]
    K --> L[Publish immutable artifact]
```

Luồng này cần được điều chỉnh theo package manager và nền tảng CI. Nếu công cụ không hỗ trợ tải và xác minh tách biệt, giới hạn quyền và mạng ngay trong môi trường thực thi, đồng thời ghi lại nội dung được tải cùng script đã chạy.

## 15. Checklist kiểm soát phụ thuộc bắc cầu và script tải thêm

- [ ] Đã tạo dependency tree đầy đủ, gồm dependency trực tiếp, gián tiếp và theo platform.
- [ ] Đã liệt kê action/plugin con, provider/module, toolchain, image và binary tải động.
- [ ] Đã review lifecycle hook, build script, plugin, generator và lệnh cài đặt.
- [ ] Lockfile được commit và pipeline dùng chế độ locked/frozen phù hợp.
- [ ] Package, image, Git source và binary được pin theo version/digest/commit và xác minh nội dung.
- [ ] Nguồn tải được allowlist; registry namespace và publisher được xác minh.
- [ ] Network egress trong install/build bị giới hạn và có thể kiểm tra.
- [ ] Script bên thứ ba chạy trong runner cô lập, không có secret production hoặc quyền phát hành không cần thiết.
- [ ] Credential đọc package riêng tư có scope hẹp và thời hạn ngắn.
- [ ] Cache chỉ nhận nội dung từ writer tin cậy; không dùng cache không rõ nguồn trong job phát hành.
- [ ] SBOM được đối chiếu với lockfile, image và binary tải thêm; giới hạn kiểm kê được ghi rõ.
- [ ] Có diff dependency/script/network giữa các lần cập nhật và review thay đổi bất thường.
- [ ] Có quy trình chặn, điều tra, thu hồi credential và build lại khi dependency bị compromise.
- [ ] Artifact phát hành có digest, provenance và kết quả security gate liên kết được với đầu vào.

## 16. Hồ sơ cần lưu để kiểm toán

Với mỗi pipeline hoặc artifact, lưu các thông tin sau:

1. **Cây phụ thuộc:** package trực tiếp/gián tiếp, phiên bản, nguồn, platform và lockfile.
2. **Danh mục script:** lifecycle hook, build backend, action/plugin, generator, script tải thêm và tiến trình thực thi.
3. **Danh mục tải động:** URL/host, binary/image, version/digest, checksum/chữ ký và publisher.
4. **Quyền thực thi:** user, runner, biến môi trường được cấp, secret reference, filesystem/network scope và thời gian chạy.
5. **Bằng chứng xác minh:** registry audit, digest, chữ ký, SBOM, network log, scan result và review.
6. **Build output:** artifact digest, provenance, workflow run ID, builder identity và security gate.
7. **Ngoại lệ/sự cố:** lý do, phạm vi, biện pháp bù, credential đã thu hồi, artifact thay thế và người phê duyệt.

Rà soát lại khi thêm dependency, nâng package manager, đổi action/plugin, thay image nền hoặc cập nhật script cài đặt. Kiểm soát tốt phụ thuộc bắc cầu đòi hỏi nhìn thấy cả mã được khai báo lẫn mã được tải thêm, xác minh từng nguồn, giới hạn quyền thực thi và liên kết được các đầu vào đó với artifact phát hành.
