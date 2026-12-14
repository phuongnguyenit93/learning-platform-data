# Định danh artifact bằng nội dung thay vì chỉ tên tệp hoặc tag

Tên tệp, package version hoặc container tag giúp con người tìm artifact, nhưng không đảm bảo rằng hai lần tải cùng tên nhận được cùng một nội dung. Tag `latest`, `stable` hoặc `v2.1.0` có thể được cập nhật; một file có thể bị thay thế trong storage; registry có thể trả về nội dung khác nếu quyền publish bị lạm dụng. Trong pipeline CI/CD, quyết định kiểm tra, phê duyệt, phát hành và triển khai phải gắn với đúng byte đã được xác minh.

Trong phần **Artifact và registry** của module `DEVSECOPS_PIPELINE_SECURITY`, bài học này tập trung vào **định danh artifact bằng nội dung thay vì chỉ tên tệp hoặc tag**. Nguyên tắc là tính digest mật mã trên nội dung artifact, lưu digest cùng metadata và provenance, xác minh lại sau mỗi lần chuyển giao, rồi dùng digest làm định danh khi promotion hoặc deploy. Tên và tag vẫn hữu ích để tra cứu, nhưng digest mới xác định chính xác nội dung được chấp nhận.

## 1. Tên artifact và định danh nội dung khác nhau thế nào?

Một artifact thường có nhiều thuộc tính:

- **Tên hiển thị:** ví dụ `service.tar.gz`, `backend`, `release-2.1.0`.
- **Version:** phiên bản sản phẩm do nhóm phát hành quản lý, ví dụ `2.1.0`.
- **Tag:** nhãn registry trỏ đến một manifest hoặc nội dung, ví dụ `stable` hay `2.1.0`.
- **Digest:** giá trị hash được tính từ nội dung cụ thể, ví dụ `sha256:...`.
- **Provenance/attestation:** bằng chứng mô tả artifact được tạo từ source, workflow và builder nào.
- **Signature:** bằng chứng mật mã gắn nội dung hoặc digest với danh tính ký được tin cậy.

Tên, version và tag là metadata có thể thay đổi hoặc được tái sử dụng tùy chính sách registry. Digest là định danh dựa trên nội dung. Nếu chỉ một byte thay đổi, digest của toàn bộ file sẽ thay đổi với xác suất va chạm không đáng kể khi dùng thuật toán hash an toàn như SHA-256.

| Thuộc tính | Trả lời câu hỏi | Có thể thay đổi mà không đổi nội dung? |
|---|---|---|
| Tên file | Người dùng gọi artifact là gì? | Có |
| Package version | Nhóm phát hành gắn phiên bản nào? | Có thể bị publish lại nếu registry cho phép |
| Tag container | Tên nào trỏ tới image? | Có |
| Digest | Chính xác nội dung nào? | Không, trừ khi nội dung giống hệt hoặc xảy ra va chạm hash |
| Signature | Ai đã ký hoặc xác nhận nội dung? | Signature có thể khác; cần kiểm tra signer |
| Provenance | Nội dung được tạo như thế nào và từ đâu? | Là bằng chứng riêng, cần xác minh |

Một release có thể giữ cùng tên và version nhưng nội dung đã bị thay thế. Ngược lại, cùng một digest có thể được tham chiếu bởi nhiều tên hoặc version. Vì vậy, hãy dùng tên/version để hiển thị và digest để xác minh, promotion và triển khai.

## 2. Digest mật mã hoạt động ra sao?

Digest là kết quả của hàm băm mật mã áp dụng lên byte của một đối tượng. Với SHA-256, đầu ra có độ dài 256 bit, thường biểu diễn bằng 64 ký tự hex. Registry OCI thường biểu diễn digest theo dạng `sha256:<hex>`.

Ví dụ với file:

```bash
sha256sum dist/service.tar.gz
```

Ví dụ kết quả có dạng:

```text
<64_HEX_CHARACTERS>  dist/service.tar.gz
```

Giá trị thực tế phải được tính từ file trong pipeline. Không sao chép ví dụ placeholder vào manifest phát hành.

Các tính chất quan trọng:

- Cùng một chuỗi byte tạo cùng digest với cùng thuật toán.
- Thay đổi byte, metadata nằm trong file hoặc thứ tự byte sẽ làm digest thay đổi.
- Digest không phụ thuộc tên file; đổi tên file không đổi digest.
- Digest có thể được tính lại ở nơi nhận để phát hiện file bị thay đổi trong quá trình lưu trữ hoặc truyền tải.
- Digest không tự nói lên ai tạo artifact, artifact có an toàn hay source có được review hay không.

Với artifact là thư mục, cần xác định cách đóng gói hoặc cách tạo manifest có thứ tự ổn định. Hash một thư mục không có định nghĩa chuẩn nếu không quy định thứ tự file, đường dẫn, quyền, symlink và metadata. Thực tế thường tính digest trên một archive đã được tạo theo quy tắc xác định hoặc trên từng blob và một manifest tổng hợp.

## 3. Dùng digest cho file, package và container image

### File và archive

Với tarball, zip hoặc binary, tính digest trên đúng file sẽ được phát hành. Nếu file được nén lại, thêm timestamp hoặc thay đổi thứ tự entry, byte archive có thể khác dù nội dung giải nén tương đương. Nếu cần build tái lập, hãy chuẩn hóa timestamp, thứ tự file, owner/mode và metadata archive trước khi tính digest.

Khi upload và download, xác minh cùng một digest:

```bash
set -euo pipefail

sha256sum dist/service.tar.gz > dist/SHA256SUMS
sha256sum --check dist/SHA256SUMS
```

Lệnh trên minh họa cách tạo và kiểm tra checksum. Nếu file checksum và artifact cùng được tạo bởi một job chưa được tin cậy, kẻ tấn công có thể thay cả hai. Để chứng minh nguồn, checksum cần được liên kết với provenance hoặc signature được xác minh qua trust root độc lập.

### Package registry

Package registry thường định danh package bằng tổ hợp namespace, tên và version. Một số registry hỗ trợ immutable version, checksum hoặc content digest. Cần xác định registry thực sự bảo đảm điều gì:

- Version có bị cấm ghi đè sau khi publish không?
- Registry cung cấp digest/checksum nào và tính trên file nào?
- Có thể tải đúng package version/digest bằng API không?
- Có audit log cho publish, delete, unpublish hoặc thay đổi metadata không?
- Có hỗ trợ signature, provenance hoặc trusted publishing không?

Lưu package coordinate cùng digest, ví dụ `group:name:version` cộng SHA-256 của file tải về. Không coi version là bằng chứng nội dung nếu registry cho phép ghi đè hoặc tái phát hành.

### OCI container image

Với OCI/Docker registry, image tag là tên tham chiếu có thể thay đổi. Digest định danh nội dung manifest hoặc image index. Ví dụ:

```text
registry.example.com/team/service@sha256:<64_HEX_DIGEST>
```

Đối với image đa kiến trúc, một digest có thể trỏ đến manifest index chứa các manifest theo platform. Client chọn manifest phù hợp với kiến trúc khi pull. Cần hiểu digest đang lưu là digest của index hay manifest platform cụ thể và ghi nhận platform khi cần tái lập. Không thay thế digest bằng tag sau khi đã xác minh.

Digest OCI thường được tính trên byte manifest hoặc index theo chuẩn registry, không đơn giản là hash của toàn bộ filesystem đã giải nén. Các layer có digest riêng và được tham chiếu từ manifest. Khi kiểm tra image, xác minh digest của đối tượng được pull và chữ ký/provenance tương ứng với digest đó.

## 4. Vì sao tag không đủ để xác định artifact?

Tag là một con trỏ tiện lợi. Người có quyền ghi registry có thể cập nhật tag để nó trỏ sang digest khác. Ví dụ, `service:stable` hôm nay có thể trỏ tới digest A và ngày mai trỏ tới digest B.

Một số tình huống:

- Job test pull `service:2.1.0` ở thời điểm đầu, nhưng deploy pull cùng tag sau khi tag đã bị ghi đè.
- Một người publish image mới dưới tag `latest` mà không có pull request hoặc approval tương ứng.
- Registry mirror đồng bộ tag theo lịch, tạo khoảng thời gian tag ở mirror và registry gốc trỏ tới digest khác nhau.
- Workflow ghi tag release nhưng không lưu digest thực tế được push.
- Hệ thống triển khai cấu hình image bằng tag, nên lần restart hoặc scale-out sau có thể kéo nội dung mới.

Các kiểm soát:

- Dùng immutable tag policy nếu registry hỗ trợ, đặc biệt cho version phát hành.
- Không cho phép overwrite/delete tag release tùy tiện; audit mọi thay đổi.
- Ghi digest vào release metadata ngay sau khi build/publish.
- Promotion và deployment tham chiếu digest, không resolve tag lại.
- Nếu cần tag thân thiện, gắn tag vào digest đã xác minh nhưng tiếp tục giữ digest làm định danh có thẩm quyền.
- Kiểm tra digest từ registry sau khi push và đối chiếu với digest candidate.

Tag có thể hữu ích trong giao diện người dùng hoặc tài liệu, nhưng policy phát hành nên quyết định theo digest.

## 5. Digest đảm bảo tính toàn vẹn, không đảm bảo tính xác thực

Đây là điểm dễ nhầm nhất:

- **Integrity:** nội dung nhận được có đúng bằng nội dung đã được hash hoặc phê duyệt hay không?
- **Authenticity:** nội dung hoặc digest có thực sự đến từ builder/publisher được tin cậy hay không?
- **Provenance:** artifact được tạo từ source, workflow, builder và đầu vào nào?
- **Security:** artifact có đáp ứng yêu cầu bảo mật, không có lỗ hổng/chức năng độc hại và đã vượt qua gate hay không?

Nếu kẻ tấn công thay artifact và đồng thời thay file checksum không được bảo vệ, phép so khớp vẫn có thể thành công. Nếu kẻ tấn công có quyền publish artifact và ký bằng một khóa không được bảo vệ, signature cũng không đủ. Phải xác minh danh tính signer, trust policy, builder và provenance.

Một quy trình đáng tin cậy cần kết hợp:

1. Tính digest trên artifact cuối.
2. Tạo provenance liên kết digest với repository, commit, workflow và builder.
3. Ký attestation/provenance bằng danh tính builder được quản lý.
4. Xác minh chữ ký và claims theo policy độc lập với job tạo artifact.
5. Kiểm tra security gate trên đúng digest.
6. Lưu digest và bằng chứng ở nơi không bị job build tùy ý ghi đè.

SBOM bổ sung danh mục dependency bên trong artifact. SBOM nên được gắn với digest của artifact mà nó mô tả; nếu artifact thay đổi, cần tạo hoặc xác minh lại SBOM tương ứng.

## 6. Tạo manifest phát hành gắn với digest

Manifest giúp liên kết tên sản phẩm, version, source và artifact digest. Một manifest có thể chứa:

| Trường | Mục đích |
|---|---|
| `artifact_name` | Tên dễ đọc của artifact |
| `version` | Version sản phẩm |
| `repository` | Repository nguồn đã xác minh |
| `source_commit` | Commit SHA đã checkout |
| `workflow_run` | Workflow path/revision và run ID |
| `builder` | Danh tính runner/builder |
| `artifact_digest` | Digest của file hoặc OCI object |
| `media_type` | Loại nội dung, ví dụ tar.gz hoặc OCI image |
| `platform` | OS/architecture nếu artifact phụ thuộc platform |
| `sbom_digest` | Digest của SBOM gắn với artifact |
| `provenance_ref` | Vị trí hoặc identifier của attestation |
| `signature_ref` | Signature/attestation và danh tính signer |

Ví dụ manifest minh họa:

```json
{
  "artifact_name": "service",
  "version": "2.1.0",
  "repository": "https://github.com/ORG/REPO",
  "source_commit": "<FULL_COMMIT_SHA>",
  "workflow_run": "build-release/12345",
  "builder": "trusted-ci-builder",
  "artifact_digest": "sha256:<64_HEX_DIGEST>",
  "media_type": "application/gzip",
  "sbom_digest": "sha256:<SBOM_DIGEST>",
  "provenance_ref": "attestation://release/12345"
}
```

Các giá trị trong ví dụ là placeholder, không phải bằng chứng thực tế. Manifest cần được ký hoặc được gắn vào attestation có thể xác minh. Không tin manifest chỉ vì nó nằm cạnh artifact trong cùng một thư mục hoặc được tải từ cùng một nguồn không đáng tin.

Nếu một release chứa nhiều file, manifest nên liệt kê từng file cùng digest và vai trò. Với OCI image đa kiến trúc, ghi digest index và platform manifest theo chính sách để client biết chính xác đối tượng nào được xác minh.

## 7. Xác minh digest ở từng ranh giới chuyển giao

Digest cần được kiểm tra ở nơi artifact được tạo, lưu, tải và triển khai. Chỉ tính hash một lần ở build job không bảo đảm file vẫn nguyên vẹn ở các bước sau.

Quy trình tham khảo:

1. **Sau build:** tính digest của artifact hoàn chỉnh; ghi source SHA, workflow run và builder identity.
2. **Khi upload:** lưu artifact trong store có kiểm soát và giữ digest/metadata cùng run ID.
3. **Khi verify:** tải artifact, tính lại digest và so với digest đã được xác minh qua provenance/attestation.
4. **Khi publish:** kiểm tra lại digest ngay trước khi push; ghi digest trả về từ registry.
5. **Khi promote:** dùng cùng digest cho môi trường staging và production; không build lại hoặc resolve lại tag.
6. **Khi deploy:** cấu hình workload bằng digest và xác minh runtime thực sự chạy image digest đã phê duyệt.
7. **Khi audit:** liên kết digest với approval, package version, registry record và deployment ID.

Nếu bất kỳ bước nào cho digest khác, dừng luồng. Không tự động chấp nhận giá trị mới chỉ vì tên file hoặc version vẫn giống. Tạo lại candidate hoặc điều tra nguyên nhân thay đổi.

## 8. Ví dụ: tính và kiểm tra digest của artifact

Ví dụ workflow dưới đây tạo package tarball, tính SHA-256 và upload candidate. Action được ghim bằng placeholder SHA đầy đủ đã review.

```yaml
name: artifact-build

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          ref: ${{ github.sha }}
          persist-credentials: false

      - name: Build package
        run: |
          npm ci
          npm test
          npm pack --ignore-scripts --pack-destination dist

      - name: Calculate content digest
        shell: bash
        run: |
          set -euo pipefail
          test -n "$(find dist -maxdepth 1 -type f -name '*.tgz' -print -quit)"
          sha256sum dist/*.tgz > dist/SHA256SUMS
          sha256sum --check dist/SHA256SUMS

      - name: Upload candidate
        uses: actions/upload-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: service-candidate
          path: dist/
          if-no-files-found: error
          retention-days: 7
```

Khi job verify hoặc publish tải artifact, nó cần tính lại SHA-256 của tarball và so sánh với digest được cung cấp qua provenance/attestation đã xác minh. `SHA256SUMS` trong cùng artifact chỉ hỗ trợ kiểm tra lỗi truyền tải hoặc thay đổi ngẫu nhiên; nếu build job bị xâm nhập, kẻ tấn công có thể thay cả tarball và checksum.

Ví dụ kiểm tra tại nơi nhận:

```bash
set -euo pipefail

sha256sum --check dist/SHA256SUMS
ACTUAL="$(sha256sum dist/service-2.1.0.tgz | cut -d ' ' -f 1)"
test "$ACTUAL" = "$EXPECTED_SHA256"
```

`EXPECTED_SHA256` phải đến từ metadata/provenance đã xác minh hoặc hệ thống promotion đáng tin cậy. Không lấy expected digest từ một file do cùng nguồn không tin cậy cung cấp rồi coi phép so sánh là xác thực nguồn.

## 9. Promotion và triển khai bằng digest

Sau khi artifact đã được xác minh, các môi trường nên sử dụng cùng digest. Ví dụ:

```text
staging:    registry.example.com/team/service@sha256:<APPROVED_DIGEST>
production: registry.example.com/team/service@sha256:<APPROVED_DIGEST>
```

Promotion từ staging sang production là thay đổi trạng thái phê duyệt hoặc quyền truy cập của cùng một artifact, không phải build lại một package khác có cùng version. Nếu cần rebuild, đó là artifact mới với digest mới và phải qua toàn bộ gate.

Với Kubernetes, cấu hình image trong workload manifest bằng digest. Sau deploy, kiểm tra image ID/digest mà runtime báo cáo; tag hiển thị trong manifest không đủ để chứng minh node đã chạy đúng nội dung. Với registry proxy hoặc mirror, xác minh digest ở mirror và bảo đảm nội dung được sao chép nguyên vẹn.

Không tạo alias `stable` rồi để production chỉ tham chiếu alias đó nếu mục tiêu là chứng minh chính xác nội dung. Nếu tổ chức bắt buộc dùng tag cho một hệ thống cũ, lưu mapping tag→digest tại thời điểm promotion và kiểm tra mapping trước khi triển khai.

## 10. Registry policy và lưu trữ bất biến

Registry là nơi lưu và phân phối artifact, nên cấu hình của registry ảnh hưởng trực tiếp đến độ tin cậy.

Các kiểm soát nên xem xét:

- **Immutable versions/tags:** ngăn ghi đè version hoặc tag phát hành; giới hạn quyền xóa.
- **Namespace isolation:** tách package nội bộ, team và môi trường; ngăn package công khai trùng tên gây dependency confusion.
- **Least privilege:** token chỉ được push/pull đúng repository hoặc package; tách quyền publish và quản trị registry.
- **Retention:** giữ artifact và provenance đủ lâu cho kiểm toán, điều tra và rollback; không để lifecycle policy xóa bằng chứng cần thiết.
- **Replication:** kiểm tra digest sau khi replicate giữa region/registry; không chỉ dựa vào tên tag.
- **Audit log:** ghi actor, token identity, package/version, digest, hành động push/delete/retag và thời điểm.
- **Quarantine/scanning:** quét artifact trước khi cho phép consumer tải hoặc deploy; gắn trạng thái policy với digest.
- **Access control:** giới hạn ai có thể thay đổi retention, immutability, trust root và signing policy.

Không dùng một credential quản trị registry cho mọi job. Build job thường chỉ cần pull dependency; publish job chỉ cần push package cụ thể; consumer/deploy job chỉ cần pull artifact được phép. Credential quản trị registry nên nằm trong quy trình quản trị riêng và được kiểm toán chặt chẽ.

## 11. Xử lý khi digest không khớp hoặc artifact bị thay thế

Sai khác digest có thể do lỗi tải, sai file, quy trình nén không ổn định, registry bị thay đổi hoặc sự cố bảo mật. Dù nguyên nhân nào, không tiếp tục promotion trước khi xác định được lý do.

Quy trình xử lý:

1. Dừng publish/deploy và đánh dấu candidate là không hợp lệ.
2. Lưu digest mong đợi, digest thực tế, artifact ID, registry, run ID và thời điểm.
3. Kiểm tra provenance/signature, nguồn upload, actor và audit log registry.
4. Xác định artifact có bị thay đổi trong build, upload, replication, download hay sau publish.
5. Nếu nghi ngờ credential bị lộ, thu hồi/luân chuyển token và kiểm tra các package khác do cùng identity publish.
6. Cách ly hoặc thu hồi version/digest bị ảnh hưởng theo khả năng registry.
7. Rebuild từ source và đầu vào đã xác minh trong builder sạch; tạo digest/provenance mới.
8. Chỉ promotion lại sau khi security gate và approval mới thành công.

Không ghi đè digest cũ trong hồ sơ để “sửa” sai khác. Giữ bằng chứng ban đầu để có thể điều tra và xác định consumer nào đã tải artifact.

## 12. Checklist định danh artifact bằng nội dung

- **File/package:** Digest được tính trên đúng byte sẽ phát hành?
- **Thuật toán:** Dùng thuật toán hash được tổ chức chấp thuận và có định dạng digest rõ ràng?
- **Container:** Image được tham chiếu bằng OCI digest; đã phân biệt index và platform manifest?
- **Tag/version:** Registry có immutable version/tag policy? Tag có được dùng như metadata thay vì bằng chứng nội dung?
- **Manifest:** Có liên kết tên, version, source commit, workflow run, builder, digest và media type?
- **Authenticity:** Signature/provenance được xác minh theo signer/builder identity và trust policy?
- **SBOM:** SBOM có gắn với digest của artifact mà nó mô tả?
- **Transfer:** Digest được tính lại sau download, replication và trước publish/deploy?
- **Promotion:** Staging và production dùng cùng digest đã phê duyệt?
- **Registry:** Có least privilege, audit log, retention và hạn chế ghi đè/xóa?
- **Runtime:** Hệ thống triển khai có thể xác nhận digest thực sự đang chạy?
- **Incident:** Có quy trình dừng promotion, quarantine, thu hồi credential và giữ bằng chứng khi digest không khớp?

Security gate nên từ chối artifact nếu digest không khớp, signature/provenance không hợp lệ, source/builder không được phép, manifest thiếu trường bắt buộc hoặc registry cho phép thay đổi nội dung phát hành ngoài kiểm soát. Ngoại lệ cần có owner, lý do, phạm vi và thời hạn.

## Kết luận

Định danh bằng nội dung giúp pipeline phân biệt chính xác artifact đã được kiểm tra với một file hoặc image khác mang cùng tên. Hãy tính digest trên artifact hoàn chỉnh, liên kết digest với source và builder bằng provenance, xác minh signature, kiểm tra lại ở mỗi ranh giới chuyển giao và promotion/deploy bằng digest bất biến. Tên file, version và tag vẫn hỗ trợ con người quản lý release; digest cùng bằng chứng nguồn gốc mới là cơ sở để quyết định artifact nào được công bố và chạy trong production.
