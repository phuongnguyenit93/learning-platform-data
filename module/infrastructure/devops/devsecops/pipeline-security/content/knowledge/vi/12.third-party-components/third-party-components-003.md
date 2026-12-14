# Ghim tham chiếu bất biến thay vì chỉ dựa vào tên phiên bản có thể đổi

Pipeline CI/CD thường lấy mã và công cụ từ nhiều nguồn bên ngoài repository: action/plugin, package, image container, module IaC, reusable workflow, compiler và script hỗ trợ. Nếu pipeline chỉ tham chiếu đến một tên có thể thay đổi như `latest`, `stable`, `main` hoặc một tag phát hành, nội dung được tải ở lần chạy sau có thể khác với nội dung đã được review trước đó. Một thay đổi ở upstream khi đó có thể đi thẳng vào runner và ảnh hưởng đến artifact mà không tạo ra thay đổi tương ứng trong repository của tổ chức.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần **ghim tham chiếu bất biến thay vì chỉ dựa vào tên phiên bản có thể đổi**. Tùy loại thành phần, tham chiếu bất biến có thể là commit SHA đầy đủ, digest của image, phiên bản package chính xác đi kèm checksum/integrity hash, hoặc bản lưu đã được xác minh trong registry nội bộ. Việc ghim phải áp dụng cả dependency trực tiếp lẫn dependency gián tiếp, đồng thời có quy trình cập nhật có kiểm soát để không giữ mã lỗi thời vô thời hạn.

## 1. Vì sao tên phiên bản có thể đổi là rủi ro?

Tên tham chiếu và nội dung thực tế không phải lúc nào cũng có quan hệ một-một:

- **Tag container:** `latest`, `stable` hoặc `v2` có thể được nhà phát hành trỏ sang digest mới.
- **Nhánh Git:** `main`, `master` hoặc nhánh release tiếp tục di chuyển khi có commit mới.
- **Tag Git:** tag có thể bị xóa và tạo lại hoặc bị di chuyển nếu máy chủ không áp dụng chính sách bảo vệ phù hợp.
- **Khoảng phiên bản package:** khai báo như `^2.4`, `>=1.0` hoặc `*` có thể resolve thành phiên bản khác ở những lần cài đặt sau.
- **Action/plugin theo major tag:** tham chiếu `@v3` có thể nhận bản vá hoặc thay đổi mới dưới cùng tên tag; nếu tag bị chiếm quyền, nó có thể trỏ đến mã độc.
- **URL tải binary/script:** cùng một URL có thể trả về nội dung khác nhau theo thời gian hoặc theo vị trí mạng.
- **Module và provider:** tham chiếu đến nhánh Git, phiên bản không khóa hoặc nguồn registry không được kiểm soát có thể làm thay đổi công cụ được thực thi.

Khi tham chiếu di động được dùng trong pipeline đặc quyền, lần chạy mới có thể thực thi mã mà reviewer chưa từng xem. Điều này làm suy yếu khả năng tái lập build, truy vết sự cố và chứng minh artifact được tạo từ đầu vào đã phê duyệt.

## 2. Phân biệt tên dễ đọc, phiên bản và định danh nội dung

| Kiểu tham chiếu | Ví dụ | Đặc điểm | Cách sử dụng an toàn hơn |
|---|---|---|---|
| Tên nhánh | `main`, `release` | Di chuyển theo commit mới. | Dùng commit SHA đầy đủ cho đầu vào build; theo dõi nhánh riêng để nhận cập nhật. |
| Tag Git | `v2.4.1` | Có thể bị di chuyển nếu chính sách cho phép. | Xác minh tag/release rồi pin commit SHA; xác minh chữ ký nếu upstream hỗ trợ. |
| Tag image | `service:stable` | Có thể trỏ sang digest khác. | Dùng `service@sha256:...` sau khi xác minh digest. |
| Phiên bản package | `2.4.1` | Xác định phiên bản logic nhưng nguồn phân phối có thể thay nội dung hoặc package có thể bị republish trong một số hệ sinh thái. | Ghim phiên bản chính xác trong lockfile và xác minh checksum/integrity hash. |
| Khoảng phiên bản | `^2.4`, `>=1.0` | Cho phép resolver chọn phiên bản khác. | Dùng lockfile được review và chế độ cài đặt tôn trọng lockfile. |
| URL tải | `/downloads/tool/latest` | Nội dung tại URL có thể đổi. | Lưu trữ artifact theo version/digest, xác minh checksum/chữ ký và nguồn phát hành. |
| Digest nội dung | `sha256:<digest>` | Định danh nội dung cụ thể theo thuật toán băm. | Xác minh digest từ nguồn tin cậy và dùng chính digest trong pipeline. |
| Commit SHA | SHA-1 hoặc SHA-256 đầy đủ của Git object | Định danh một commit cụ thể trong repository. | Pin commit đầy đủ; xác minh repository, lịch sử và chữ ký theo chính sách. |

Một phiên bản chính xác dễ đọc vẫn có giá trị cho quản lý thay đổi, nhưng không phải lúc nào cũng đủ để chứng minh nội dung tải về. Digest hoặc checksum gắn với nội dung cụ thể giúp xác minh rằng dữ liệu nhận được khớp với dữ liệu đã duyệt. Commit SHA cũng cần gắn với repository đúng; cùng một chuỗi định danh ở repository khác không đại diện cho cùng một nguồn tin cậy.

## 3. Ghim action, plugin và reusable workflow

Action và plugin chạy mã trong ngữ cảnh job CI. Chúng có thể đọc workspace, biến môi trường, token và dữ liệu mà job được cấp. Nếu tham chiếu theo tag di động, nội dung thực thi có thể thay đổi mà file workflow không đổi.

Các nguyên tắc:

- Pin action/plugin vào commit SHA đầy đủ, không chỉ dùng nhánh hoặc tag major như `@v3`.
- Giữ comment phiên bản dễ đọc để maintainer biết SHA đang đại diện cho release nào.
- Xác minh repository upstream, publisher và release trước khi chọn SHA.
- Review mã và thay đổi quyền của action trước khi cập nhật; chú ý script cài đặt, binary tải về và dependency lồng nhau.
- Với reusable workflow, pin revision của workflow được gọi và giới hạn quyền được truyền từ caller.
- Không truyền toàn bộ secret hoặc token có quyền rộng cho action chỉ cần đọc mã hoặc ghi trạng thái.
- Tách action bên thứ ba khỏi job có secret production nếu không cần thiết.

Ví dụ minh họa:

```yaml
steps:
  - name: Use reviewed action release
    # Thay chuoi mau bang commit SHA day du da xac minh.
    uses: vendor/security-action@<full-commit-sha> # release v2.4.1
```

Giữ tag release trong comment giúp người đọc nhận diện phiên bản, còn commit SHA là tham chiếu được pipeline dùng để lấy nội dung. Không sao chép SHA từ một ví dụ hoặc một bài viết; phải lấy từ repository chính thức và xác minh đúng release. Nếu upstream cung cấp chữ ký tag hoặc provenance, kiểm tra theo policy trước khi chấp nhận.

Pinning action không tự động pin các script hoặc binary mà action tải trong lúc chạy. Review mã action để xác định nó có tải nội dung từ URL, gọi package manager hoặc chạy công cụ được chọn theo tag di động hay không. Những đầu vào lồng nhau cũng cần phiên bản/digest và xác minh riêng.

## 4. Ghim image container theo digest

Tag image như `build-tools:stable` hoặc `database:15` thuận tiện cho con người nhưng có thể trỏ đến nội dung mới. Đối với pipeline, dùng digest OCI để xác định manifest/image cụ thể.

```yaml
jobs:
  build:
    container:
      # Digest minh hoa; thay bang digest da xac minh tu registry tin cay.
      image: registry.example.invalid/build-tools@sha256:<64-hex-digest>
```

Khi pin image:

- Xác minh registry, namespace và publisher; tránh nhầm image cùng tên từ namespace khác.
- Lấy digest từ registry được phê duyệt và kiểm tra chữ ký/provenance nếu có.
- Ghi cả tag dễ đọc và digest trong hồ sơ thành phần, nhưng cấu hình chạy phải tham chiếu digest.
- Xác định image theo platform/architecture khi manifest list có nhiều image con; ghi nhận digest thực tế được runner kéo về.
- Pin image nền trong Dockerfile và image của service container, runner, scanner, database test và công cụ phụ trợ.
- Quét image theo policy và cập nhật khi có bản vá; digest bất biến không có nghĩa image không có lỗ hổng.
- Không dùng tag `latest` trong build phát hành hoặc job có quyền cao.

Với Dockerfile, mọi chỉ thị `FROM` cần được xem xét. Image nền được pin không bảo đảm các lệnh `RUN` tải package hoặc script từ mạng cũng bất biến. Cần khóa package repository, phiên bản package và checksum đầu vào trong bước build image.

## 5. Ghim package và dependency bằng lockfile

Package manager thường giải quyết dependency theo manifest và quy tắc phiên bản. Nếu chỉ commit manifest có khoảng phiên bản, hai lần cài đặt có thể chọn các phiên bản khác nhau. Lockfile ghi lại kết quả resolve cụ thể và thường chứa checksum/integrity metadata.

Thực hành cần áp dụng:

- Commit lockfile cùng repository cho ứng dụng và công cụ build khi hệ sinh thái hỗ trợ.
- Dùng chế độ cài đặt khóa, ví dụ chế độ frozen/locked, để pipeline dừng nếu manifest và lockfile không khớp.
- Pin phiên bản trực tiếp và kiểm tra dependency gián tiếp được resolver ghi nhận.
- Xác minh checksum/integrity hash hoặc chữ ký package khi package manager hỗ trợ.
- Dùng registry được phê duyệt; kiểm soát namespace và nguồn để giảm nguy cơ dependency confusion/typosquatting.
- Không dùng lệnh cài đặt bỏ qua lockfile hoặc tự động nâng cấp dependency trong job phát hành.
- Cập nhật lockfile qua pull request có review, test và security scan.

Ví dụ cách tiếp cận theo hệ sinh thái:

| Hệ sinh thái | Tệp/biện pháp khóa | Kiểm tra trong CI |
|---|---|---|
| Node.js | `package-lock.json`, `pnpm-lock.yaml` hoặc `yarn.lock` | Dùng chế độ frozen/immutable install; kiểm tra integrity và nguồn registry. |
| Python | Lockfile của công cụ quản lý dependency; pin phiên bản và hash | Cài đặt với hash bắt buộc khi công cụ hỗ trợ; tránh dependency không khóa. |
| Rust | `Cargo.lock` | Dùng chế độ `--locked`; kiểm tra nguồn crate và checksum. |
| Go | `go.mod`, `go.sum` | Giữ checksum, kiểm soát module proxy và version; xác minh module nguồn. |
| Java | Lock/version catalog hoặc dependency constraints được quản lý; checksum repository khi hỗ trợ | Cố định phiên bản, repository và kiểm tra dependency đã resolve. |
| .NET | `packages.lock.json` và package source mapping | Dùng locked restore, kiểm soát feed và nguồn package. |
| Terraform | `.terraform.lock.hcl` | Dùng `terraform init -lockfile=readonly` trong pipeline phát hành và review hash provider. |

Không phải mọi hệ sinh thái đều có lockfile giống nhau. Chọn cơ chế khóa chính thức của package manager, commit tệp cần thiết và kiểm tra pipeline thực sự tôn trọng nó. Một lockfile cũ không thay thế việc cập nhật bảo mật; cần có lịch review và quy trình nâng cấp.

## 6. Ghim module, provider và công cụ IaC

IaC có thể thay đổi hạ tầng và thường chạy với quyền cloud đáng kể. Module hoặc provider thay đổi ngoài dự kiến có thể tạo tài nguyên không an toàn, đọc state hoặc thực hiện API ngoài phạm vi dự kiến.

- Pin provider theo phiên bản chính xác và commit lockfile có hash đã xác minh.
- Pin module theo version cố định nếu registry đảm bảo bất biến; nếu dùng Git source, tham chiếu commit SHA đầy đủ.
- Không tham chiếu module qua nhánh `main` hoặc tag có thể di chuyển trong pipeline triển khai.
- Kiểm tra source registry, namespace, publisher và dependency của module.
- Review thay đổi module/provider và kết quả plan trước khi apply.
- Dùng role riêng cho plan và apply khi có thể; quyền apply chỉ cấp sau phê duyệt.
- Lưu phiên bản công cụ IaC, provider, module và digest runner trong provenance.

Ví dụ tham chiếu Git module:

```hcl
module "network" {
  source = "git::https://example.invalid/platform/iac-modules.git//network?ref=<full-commit-sha>"
}
```

Giá trị trong ví dụ là placeholder. Với module registry, dùng phiên bản cố định theo quy tắc registry và khóa provider bằng lockfile. Cần xác minh nguồn và nội dung module trước khi cấp quyền apply.

## 7. Pin toolchain và runner image

Build có thể không tái lập nếu compiler, SDK, runtime hoặc package manager được cài từ kênh thay đổi theo thời gian. Runner do dịch vụ CI quản lý cũng có thể được cập nhật image theo lịch mà không thay đổi workflow.

Kiểm soát gồm:

- Pin image runner hoặc build container theo digest khi nền tảng hỗ trợ.
- Khóa phiên bản compiler, SDK, runtime, linker và package manager.
- Lưu manifest toolchain và nguồn tải; xác minh checksum/chữ ký của binary.
- Tránh cài gói hệ điều hành từ repository không pin trong lúc build.
- Nếu phải dùng runner image do nhà cung cấp quản lý, ghi nhận phiên bản thực tế, theo dõi thay đổi và kiểm tra khả năng chọn image cụ thể.
- Tách runner build, test và deploy theo quyền; runner deploy không cần toàn bộ toolchain phát triển.
- Tạo runner từ cấu hình đã review và ưu tiên runner tạm thời cho job nhạy cảm.

Pin toolchain giúp xác định môi trường nhưng không làm cho toolchain an toàn mặc định. Theo dõi advisory, phát hành bảo mật và ngày EOL; lên lịch cập nhật có kiểm soát thay vì giữ phiên bản cũ vô thời hạn.

## 8. Ghim script tải về và binary bên ngoài

Một số pipeline tải công cụ từ URL hoặc chạy lệnh cài đặt trực tuyến. URL ổn định không phải định danh nội dung. Nếu server, CDN hoặc tài khoản phát hành bị chiếm, cùng một URL có thể trả về binary khác.

Áp dụng:

- Ưu tiên package/registry chính thức có versioning và metadata kiểm chứng.
- Tải từ endpoint đã phê duyệt; giới hạn redirect và scheme/host.
- Xác minh checksum được công bố qua kênh tin cậy độc lập với tệp tải về.
- Kiểm tra chữ ký số hoặc attestation nếu nhà cung cấp hỗ trợ.
- Lưu binary vào artifact repository nội bộ theo digest sau khi xác minh.
- Không chạy `curl | sh` hoặc tải script rồi thực thi ngay mà không kiểm tra nội dung và nguồn.
- Ghi lại URL nguồn, digest, phiên bản, ngày tiếp nhận và người phê duyệt.

Checksum chỉ có ý nghĩa khi giá trị mong đợi đến từ nguồn tin cậy. Nếu cả binary và checksum được tải từ cùng một nguồn đã bị chiếm quyền, kẻ tấn công có thể thay cả hai. Chữ ký cần được xác minh bằng khóa công khai đã được thiết lập tin cậy trước đó.

## 9. Ghim dependency gián tiếp và đầu vào lồng nhau

Một package trực tiếp có thể kéo theo hàng chục dependency gián tiếp. Action có thể gọi một action khác, image có thể cài package lúc khởi động, module IaC có thể tham chiếu module con, và script build có thể tải compiler plugin. Chỉ ghim thành phần cấp cao nhất không đủ nếu các đầu vào bên dưới vẫn di động.

Để kiểm soát toàn bộ cây phụ thuộc:

1. Tạo lockfile hoặc danh sách dependency đã resolve, gồm cả dependency gián tiếp.
2. Tạo SBOM cho artifact hoặc image phát hành.
3. Ghi digest và nguồn của image nền, action, plugin, toolchain và binary được tải trong pipeline.
4. Review script cài đặt, lifecycle hook, plugin loader và lệnh tải động.
5. Kiểm soát package source và registry namespace; tránh resolver tự chuyển sang nguồn không được phê duyệt.
6. Quét lỗ hổng, license và secret trên dependency/artifact.
7. So sánh SBOM giữa các bản phát hành để nhận biết thành phần mới hoặc thay đổi bất thường.

Nếu một dependency được tải ở runtime thay vì lúc build, ghi rõ nguồn và phiên bản mà ứng dụng thực sự nhận. Với thành phần có thể thay đổi trong khi ứng dụng chạy, cần đánh giá riêng vì pinning ở build không kiểm soát được nội dung tải sau triển khai.

## 10. Xác minh nguồn và nội dung trước khi pin

Pin một tham chiếu sai nguồn chỉ khiến nội dung sai được giữ cố định. Trước khi chấp nhận commit SHA, digest hoặc checksum, cần xác minh:

- Repository, namespace, publisher và registry có đúng nguồn chính thức không?
- Phiên bản/digest có khớp release đã được thông báo không?
- Chữ ký tag, chữ ký package hoặc attestation có hợp lệ theo trust root của tổ chức không?
- Có thông báo compromise, thu hồi phiên bản hoặc cảnh báo bảo mật nào không?
- Dependency mới có yêu cầu quyền, hook cài đặt hoặc truy cập mạng bất thường không?
- Mã nguồn và thay đổi có được review, quét và thử nghiệm trong môi trường cô lập không?
- Digest được ghi nhận có đúng với nội dung runner thực sự tải về không?

Không chỉ tin vào tên tài khoản, dấu sao, số lượt tải hoặc vị trí đầu trong kết quả tìm kiếm. Các tín hiệu phổ biến không chứng minh danh tính nhà phát hành hay tính toàn vẹn của artifact.

## 11. Quản lý cập nhật pinning có kiểm soát

Ghim bất biến giúp build ổn định nhưng có thể khiến tổ chức tiếp tục dùng phiên bản cũ có lỗ hổng. Vì vậy, pinning phải đi cùng quy trình cập nhật chủ động.

Quy trình cập nhật nên gồm:

1. **Phát hiện:** bot hoặc hệ thống theo dõi thông báo phiên bản mới, advisory, EOL và thu hồi package.
2. **Đề xuất:** tạo pull request cập nhật SHA/digest/lockfile, nêu phiên bản cũ/mới và nguồn phát hành.
3. **Xác minh:** kiểm tra publisher, chữ ký, provenance, digest và advisory.
4. **Review:** maintainer và code owner xem thay đổi, dependency mới, quyền và hành vi script.
5. **Kiểm thử:** chạy test, scanner, compatibility check và build độc lập nếu phù hợp.
6. **Phê duyệt:** security gate phải đạt; ngoại lệ có lý do và thời hạn.
7. **Phát hành:** merge thay đổi, build artifact mới, ghi provenance và theo dõi sau cập nhật.
8. **Thu hồi:** nếu bản mới có vấn đề, chặn digest/phiên bản, quay về bản đã xác minh hoặc áp dụng bản sửa được phê duyệt.

Không cập nhật tham chiếu pinning bằng cách thay chuỗi SHA/digest hàng loạt mà không review. Tự động hóa có thể mở pull request, nhưng quyết định chấp nhận vẫn cần kiểm tra nguồn, phạm vi thay đổi và kết quả bảo mật.

## 12. Xử lý khi tham chiếu đã pin bị thu hồi hoặc nghi compromise

Tham chiếu bất biến vẫn có thể trỏ đến nội dung độc hại hoặc bị phát hiện có lỗ hổng sau này. Khi có cảnh báo:

1. Xác định commit/digest/phiên bản bị ảnh hưởng và nguồn cảnh báo.
2. Tìm tất cả repository, workflow, runner image, cache, artifact và môi trường đang sử dụng tham chiếu đó.
3. Chặn tham chiếu trong registry/proxy hoặc policy nếu có nguy cơ thực thi mã độc.
4. Dừng đường phát hành liên quan và bảo toàn log, lockfile, SBOM, provenance, digest và audit event.
5. Đánh giá quyền mà thành phần đã có: secret, token, registry, signing service và cloud.
6. Thu hồi/rotate credential có thể đã bị đọc; cô lập runner/cache nếu có dấu hiệu thực thi trái phép.
7. Xác minh bản thay thế từ nguồn tin cậy và cập nhật pinning qua review.
8. Build lại artifact bị ảnh hưởng từ runner sạch, xác minh digest/provenance và triển khai theo phê duyệt.

Không xóa ngay artifact hoặc log gốc trước khi lưu bằng chứng. Nếu thành phần chỉ có lỗ hổng nhưng chưa có dấu hiệu compromise, đánh giá khả năng khai thác, mức tiếp xúc và bản vá; nếu có dấu hiệu phát hành trái phép, xử lý theo quy trình sự cố chuỗi cung ứng.

## 13. Ngoại lệ cho tham chiếu không thể ghim

Một số dịch vụ hoặc công cụ không cung cấp digest, commit SHA hoặc phiên bản bất biến. Khi chưa thể thay thế, ghi nhận ngoại lệ có thời hạn và biện pháp bù:

- Nêu rõ thành phần, nguồn, URL/tag, repository và workflow sử dụng.
- Giải thích vì sao không có tham chiếu bất biến và phương án thay thế đã xem xét.
- Giới hạn job, runner, network, quyền và môi trường có thể sử dụng thành phần.
- Lưu checksum tại thời điểm tiếp nhận và bản sao nội bộ nếu điều khoản sử dụng cho phép.
- Xác minh nội dung mỗi lần cập nhật; không tự động tin tag hoặc URL.
- Ghi owner, người phê duyệt, ngày hết hạn và kế hoạch loại bỏ ngoại lệ.
- Đánh giá lại khi nhà cung cấp hỗ trợ digest, có bản thay thế hoặc xuất hiện advisory.

Không dùng ngoại lệ để bỏ qua kiểm soát cho thành phần có quyền cao hoặc nguồn không xác định. Nếu thành phần không thể xác minh nguồn/nội dung và có khả năng thực thi trong job đặc quyền, cần cân nhắc chặn sử dụng cho đường phát hành.

## 14. Ví dụ chuỗi tham chiếu được ghim

```text
Source repository: commit SHA đầy đủ
CI action: commit SHA đầy đủ + release tag trong comment
Container image: OCI digest sha256
Package dependencies: lockfile + checksum/integrity
Terraform provider: version chính xác + lockfile hash
Git module: commit SHA đầy đủ
Build tool binary: version + checksum/chữ ký
Artifact đầu ra: digest + provenance được ký
```

Chuỗi trên cho thấy mỗi loại thành phần có cách định danh phù hợp. Không cố ép mọi nguồn vào cùng một cơ chế: package manager cần lockfile và integrity; image cần digest; Git source cần commit; binary cần checksum/chữ ký. Tất cả đều cần nguồn tin cậy và bằng chứng xác minh.

## 15. Checklist ghim tham chiếu bất biến

- [ ] Không dùng `latest`, `stable`, nhánh Git hoặc tag di động làm tham chiếu thực thi trong pipeline phát hành.
- [ ] Action/plugin/reusable workflow được pin vào commit SHA đầy đủ và nguồn upstream được xác minh.
- [ ] Image runner, image nền và service container được pin theo digest khi hỗ trợ.
- [ ] Package trực tiếp/gián tiếp được khóa bằng lockfile và checksum/integrity hash.
- [ ] Provider/module IaC được pin theo version hoặc commit và có lockfile/hash phù hợp.
- [ ] Binary/script tải ngoài có version, checksum/chữ ký và nguồn lưu trữ được kiểm soát.
- [ ] Dependency lồng nhau và nội dung tải trong lúc chạy được nhận diện.
- [ ] Registry/mirror có allowlist nguồn, quyền ghi hạn chế, versioning và audit.
- [ ] Tham chiếu pinning được review cùng thay đổi workflow và dependency.
- [ ] Có quy trình bot đề xuất cập nhật, kiểm tra advisory và test trước khi merge.
- [ ] Có cách chặn/thu hồi digest hoặc phiên bản bị compromise và truy vết artifact bị ảnh hưởng.
- [ ] Ngoại lệ không thể pin có owner, biện pháp bù và ngày hết hạn.
- [ ] SBOM/provenance liên kết dependency, builder và digest artifact phát hành.
- [ ] Artifact triển khai được tham chiếu bằng digest đã kiểm tra qua các môi trường.

## 16. Hồ sơ cần lưu để kiểm toán

Với mỗi thành phần bên thứ ba, lưu hồ sơ gồm:

1. **Danh tính nguồn:** tên, namespace, repository/registry, publisher và chủ sở hữu nội bộ.
2. **Tham chiếu thực thi:** commit SHA, digest, phiên bản chính xác, lockfile và checksum/integrity hash.
3. **Bằng chứng xác minh:** chữ ký, provenance, metadata release, nguồn lấy digest và kết quả kiểm tra.
4. **Phạm vi sử dụng:** repository, workflow, job, runner image, artifact và môi trường triển khai liên quan.
5. **Lịch sử cập nhật:** phiên bản trước/sau, pull request, reviewer, test, security gate và ngày áp dụng.
6. **Trạng thái hỗ trợ/rủi ro:** advisory, EOL, thu hồi, ngoại lệ, biện pháp bù và ngày đánh giá lại.
7. **Liên kết phát hành:** SBOM, artifact digest, provenance, chữ ký và lần triển khai sử dụng thành phần.

Rà soát lại khi thêm action/plugin, package, image, provider, module hoặc binary mới; khi upstream thay đổi cách phát hành; và khi có advisory hoặc cảnh báo compromise. Pinning có hiệu quả khi tham chiếu thực thi xác định đúng nội dung đã được xác minh, cập nhật đi qua review, và artifact phát hành có thể truy vết ngược đến toàn bộ thành phần đã sử dụng.
