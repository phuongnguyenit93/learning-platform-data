# SBOM mô tả thành phần nhưng không tự chứng minh gói đáng tin cậy

Trong module `DEVSECOPS_PIPELINE_SECURITY`, Software Bill of Materials (SBOM) giúp nhóm biết artifact chứa những thư viện, package, module, framework và thành phần hệ thống nào. SBOM hỗ trợ kiểm kê dependency, rà soát license, xác định phạm vi ảnh hưởng khi có lỗ hổng và truy xuất thành phần trong chuỗi cung ứng phần mềm. Tuy nhiên, **SBOM là bản mô tả thành phần, không phải giấy chứng nhận rằng package hoặc artifact đáng tin cậy**.

Một SBOM có thể liệt kê đúng tên và phiên bản package nhưng không chứng minh package đến từ registry chính thức, không bị thay thế, được build từ source đã review hoặc không chứa mã độc. Ngay cả SBOM được ký cũng chỉ cho biết statement đó được ký bởi một danh tính nhất định và nội dung statement không bị thay đổi sau khi ký; độ tin cậy còn phụ thuộc signer, nguồn dữ liệu, cách tạo SBOM và mối liên hệ giữa SBOM với artifact thực tế.

Để đánh giá một gói phần mềm, pipeline cần kết hợp SBOM với digest, chữ ký package/artifact, provenance, nguồn registry, lockfile, kết quả kiểm tra và policy về builder. Mỗi bằng chứng trả lời một câu hỏi khác nhau. Không dùng SBOM thay cho xác minh nguồn gốc, tính toàn vẹn hoặc quyền phát hành.

## 1. SBOM cho biết điều gì?

SBOM là danh sách có cấu trúc mô tả các thành phần tạo nên một phần mềm hoặc artifact. Tùy công cụ và định dạng, SBOM có thể chứa:

- Tên package/thành phần, phiên bản, nhà cung cấp hoặc namespace.
- Package URL (PURL), CPE hoặc định danh khác để nhận diện thành phần.
- License khai báo, checksum hoặc hash của package.
- Mối quan hệ giữa package trực tiếp và dependency bắc cầu.
- Thành phần được khai báo, phát hiện trong binary/image hoặc lấy từ package manager.
- Thông tin nhà tạo SBOM, thời điểm tạo, công cụ và phiên bản công cụ.
- Thuộc tính nguồn, file, layer hoặc phạm vi mà công cụ đã phân tích.

SBOM hữu ích khi cần trả lời các câu hỏi như: artifact có dùng thư viện `libX` không; package nào đang ở phiên bản dễ bị ảnh hưởng; dependency nào được kéo gián tiếp; package nào có license cần review; thành phần nào xuất hiện trong image phát hành.

SBOM không tự trả lời được các câu hỏi: package có thực sự do maintainer chính thức phát hành không; registry có bị chiếm quyền không; package đã bị thay byte sau khi publish không; binary có được build từ source đã công bố không; dependency có chứa hành vi độc hại không; artifact có vượt qua security gate không.

| Thông tin trong SBOM | Giá trị sử dụng | Điều không thể suy ra chỉ từ thông tin đó |
|---|---|---|
| Tên và phiên bản | Nhận diện package, tra advisory | Package đến từ nhà cung cấp chính thức |
| PURL/CPE | Chuẩn hóa định danh để đối chiếu | Định danh không bị giả mạo hoặc gán sai |
| Dependency relationship | Hiểu quan hệ trực tiếp/bắc cầu | Đồ thị dependency đầy đủ mọi thành phần runtime |
| Hash package | So sánh byte với giá trị tham chiếu | Hash tham chiếu đến từ nguồn đáng tin |
| License | Hỗ trợ review nghĩa vụ license | License khai báo đầy đủ hoặc đúng với nội dung thực tế |
| Timestamp/tool metadata | Biết khi nào và bằng công cụ nào tạo SBOM | Công cụ đã quan sát đầy đủ và không bị sửa đổi |
| Chữ ký SBOM | Xác minh danh tính signer và tính toàn vẹn statement | Nội dung SBOM chính xác hoặc package an toàn |

## 2. Phân biệt SBOM với các bằng chứng khác

Các bằng chứng trong chuỗi cung ứng phần mềm bổ sung cho nhau. Một pipeline đáng tin cần biết mỗi bằng chứng xác nhận điều gì và giới hạn của nó.

| Bằng chứng | Câu hỏi chính | Giới hạn cần nhớ |
|---|---|---|
| SBOM | Artifact được mô tả là gồm những thành phần nào? | Có thể thiếu, sai, cũ hoặc không gắn với đúng artifact |
| Digest/checksum | Nội dung có khớp với giá trị hash kỳ vọng không? | Không chứng minh nguồn phát hành của giá trị hash kỳ vọng |
| Chữ ký package/artifact | Nội dung có khớp với chữ ký và signer được xác minh không? | Không chứng minh nội dung không có lỗ hổng hoặc mã độc |
| Provenance | Artifact được tạo từ source, builder và quy trình nào? | Chỉ đáng tin khi attestation và builder identity được xác minh |
| Lockfile | Dependency resolution dự kiến gồm package/phiên bản nào? | Không chứng minh package được tải đúng nguồn hoặc byte an toàn |
| Vulnerability scan | Thành phần có khớp với advisory đã biết không? | Không phát hiện mọi lỗi hoặc hành vi độc hại |
| VEX | Tình trạng ảnh hưởng/khả năng khai thác của một lỗ hổng đối với sản phẩm là gì? | Không thay thế SBOM, provenance hoặc xác minh package |
| Build attestation | Build run khai báo input, builder và output nào? | Claims phải được xác thực và đối chiếu với artifact thực tế |

Ví dụ: SBOM cho biết image có package `openssl` ở một phiên bản cụ thể. Vulnerability scanner đối chiếu phiên bản đó với advisory. Provenance cho biết image được tạo từ commit nào bởi builder nào. Chữ ký xác nhận digest image do signer được chấp nhận ký. Digest giúp xác định đúng image đang được triển khai. Không một bằng chứng riêng lẻ nào thay thế được toàn bộ chuỗi này.

## 3. SBOM không chứng minh nguồn gốc package

Tên package và phiên bản có thể giống nhau giữa nhiều registry hoặc namespace. Một package có tên `acme-utils` phiên bản `2.1.0` trong SBOM không cho biết package được lấy từ registry nội bộ, public registry hay mirror bị xâm nhập.

Các nguy cơ nguồn gốc thường gặp:

- **Dependency confusion:** package nội bộ bị phân giải từ public registry do cấu hình nhiều nguồn hoặc mapping sai.
- **Typosquatting:** package có tên gần giống package chính thức được thêm vào dependency tree.
- **Namespace takeover:** tài khoản hoặc namespace của maintainer bị chiếm quyền.
- **Registry compromise:** registry/mirror phục vụ nội dung đã bị thay đổi hoặc metadata sai.
- **Package substitution:** nội dung tải về không khớp bản phát hành mà nhóm kỳ vọng.
- **Build-from-source mismatch:** SBOM mô tả dependency source nhưng artifact thực tế chứa binary khác.
- **Unrecorded download:** script cài đặt tải binary hoặc plugin động ngoài hệ thống package manager nên không xuất hiện trong SBOM.

SBOM có thể ghi tên, phiên bản và PURL chính xác mà vẫn mô tả một package giả mạo. Vì vậy, hãy xác minh registry, namespace, maintainer, package signature/provenance và digest theo chính sách nguồn gói. Với package nội bộ, dùng source mapping rõ ràng và registry được phê duyệt; không dựa vào tên package để suy ra nguồn.

## 4. SBOM không chứng minh tính toàn vẹn của package

Tính toàn vẹn trả lời liệu byte đang sử dụng có giống byte đã được xác định trước đó hay không. SBOM có thể chứa checksum, nhưng checksum chỉ có ý nghĩa khi giá trị tham chiếu được lấy từ nguồn tin cậy và được đối chiếu đúng với file đang dùng.

Ví dụ, nếu kẻ tấn công thay package trong mirror và đồng thời thay SBOM hoặc checksum được tạo từ chính mirror đó, hai dữ liệu có thể khớp nhau nhưng đều mô tả nội dung đã bị thay. Một SBOM không ký được tải từ cùng nguồn không đáng tin không tạo ra một trust anchor độc lập.

Để kiểm tra tính toàn vẹn:

1. Lấy digest kỳ vọng từ release record, provenance hoặc metadata được xác thực độc lập.
2. Tải package/artifact từ registry đã được allowlist.
3. Tính digest của nội dung thực tế và so sánh với giá trị kỳ vọng.
4. Xác minh chữ ký package/artifact nếu nhà cung cấp hỗ trợ.
5. Kiểm tra signer identity, issuer, trust root và phạm vi ký.
6. Ghi nhận digest cuối cùng trong build record và liên kết với SBOM/provenance.

Không dùng tên file, tag hoặc version label làm bằng chứng tính toàn vẹn. Một package cùng version có thể bị thay byte nếu registry cho phép ghi đè hoặc mirror không có chính sách bất biến.

## 5. SBOM không chứng minh package không độc hại

SBOM mô tả thành phần mà công cụ nhận diện được. Nó không phân tích đầy đủ hành vi của mọi byte trong package và không thể kết luận rằng mã không chứa backdoor, logic đánh cắp dữ liệu hoặc hành vi kích hoạt theo điều kiện.

Package độc hại vẫn có thể có:

- Tên, phiên bản và license hợp lệ về mặt cú pháp.
- Dependency tree bình thường.
- PURL trỏ đến package có tên quen thuộc.
- Không có CVE đã biết tại thời điểm quét.
- SBOM được tạo và ký bởi pipeline nội bộ.

Các kiểm soát bổ sung có thể gồm review mã nguồn, kiểm tra maintainer/release, malware scanning, static/dynamic analysis, sandbox execution, package signature verification, provenance verification và kiểm soát quyền của job cài đặt. Với package đóng hoặc binary không thể review source, cần thêm bằng chứng từ nhà cung cấp, chữ ký, provenance, đánh giá độc lập và kiểm soát runtime phù hợp.

Không coi “không có CVE” là “an toàn”. Vulnerability database chỉ chứa các lỗ hổng đã được công bố/nhận diện; hành vi độc hại và lỗ hổng chưa biết có thể không xuất hiện trong kết quả.

## 6. Chọn định dạng SBOM và hiểu giới hạn của nó

Hai định dạng phổ biến là SPDX và CycloneDX. Cả hai có thể mô tả thành phần và quan hệ nhưng mô hình dữ liệu, trường thông tin và khả năng biểu diễn khác nhau. Chọn định dạng theo công cụ, consumer, yêu cầu pháp lý/khách hàng và hệ sinh thái; tránh chuyển đổi qua lại làm mất metadata.

| Định dạng | Đặc điểm | Lưu ý khi sử dụng |
|---|---|---|
| SPDX | Chuẩn mở tập trung vào mô tả package, file, license, quan hệ và thông tin supply chain | Xác định phiên bản schema và profile; kiểm tra trường bắt buộc và license data |
| CycloneDX | Chuẩn SBOM hỗ trợ component, service, dependency graph và các use case bảo mật | Xác định phiên bản schema, loại component và dependency relationship |

Một file JSON hợp lệ về cú pháp chưa chắc là SBOM đầy đủ hoặc chính xác. Cần validate theo schema tương ứng, kiểm tra định danh, quan hệ, timestamp, supplier, tool metadata và subject artifact. Consumer nên công bố rõ phiên bản schema được chấp nhận để tránh parser hiểu sai hoặc bỏ qua field quan trọng.

Nếu tổ chức dùng cả hai định dạng, hãy xác định định dạng gốc, cách chuyển đổi và cách giữ lại thông tin không ánh xạ được. Không dùng một bản chuyển đổi đã mất metadata làm bằng chứng duy nhất nếu policy cần trường đó.

## 7. Tạo SBOM từ đúng artifact sẽ phát hành

SBOM có thể được tạo từ source tree, lockfile, package manager, filesystem, container image hoặc binary. Mỗi cách nhìn thấy một phần khác nhau của hệ thống.

| Cách tạo | Có thể phát hiện | Điểm mù thường gặp |
|---|---|---|
| Phân tích manifest/lockfile | Dependency được khai báo và phiên bản resolution | Package được tải động, vendored code hoặc file được chép thủ công |
| Quét source tree | File package, manifest và một số thư viện vendored | Thành phần chỉ xuất hiện sau build hoặc trong base image |
| Quét filesystem/image | Package hệ điều hành, file và thành phần trong image | Dependency động, plugin tải lúc runtime hoặc file bị che bởi layer/volume |
| Phân tích binary | Library hoặc symbol có thể nhận diện trong binary | Static linking, stripped symbol, custom format và false positive/negative |
| Thu thập từ build process | Thành phần thực sự được dùng trong quá trình build | Công cụ có thể bỏ sót tiến trình ngoài luồng hoặc tải không được instrument |

Một quy trình tốt thường kết hợp manifest/lockfile với quét artifact cuối cùng. SBOM từ source cho biết dependency dự kiến; SBOM từ image/package cuối cùng giúp kiểm tra nội dung thực tế được đóng gói. Nếu hai SBOM khác nhau, cần giải thích package nào được thêm, loại bỏ hoặc thay đổi trong build.

Tạo SBOM trước khi đóng gói có thể bỏ sót dependency được copy vào image ở bước sau. Tạo SBOM chỉ từ image có thể không cho biết source hoặc dependency resolution ban đầu. Hãy tạo SBOM ở thời điểm phù hợp và gắn với digest của artifact cụ thể.

## 8. Đánh giá độ đầy đủ và chất lượng SBOM

Không phải SBOM nào cũng có chất lượng như nhau. Một file có hàng trăm component không nhất thiết đầy đủ; một file ít component có thể chính xác với ứng dụng nhỏ hoặc có thể đã bỏ sót nhiều dependency.

Kiểm tra chất lượng nên xem:

- **Scope:** SBOM mô tả source, package, image, layer hay toàn bộ artifact?
- **Completeness:** thành phần trực tiếp, bắc cầu, hệ điều hành, vendored và runtime có được bao phủ không?
- **Identity:** package có tên, version, PURL/CPE hoặc định danh ổn định phù hợp không?
- **Relationships:** dependency graph có thể hiện quan hệ chính xác và không mâu thuẫn không?
- **Supplier/source:** nguồn hoặc nhà cung cấp có được ghi khi có thể xác định không?
- **Hashes:** checksum có gắn với đúng component/file và có thể đối chiếu không?
- **Tool metadata:** công cụ và phiên bản tạo SBOM có được ghi nhận không?
- **Timestamp:** thời điểm tạo và revision được phân tích có rõ không?
- **Subject binding:** SBOM có tham chiếu digest của artifact được phát hành không?
- **Schema validity:** tài liệu có hợp lệ theo phiên bản SPDX/CycloneDX khai báo không?

Các giới hạn cần ghi rõ: công cụ không phân tích được định dạng nào, thư mục nào bị loại trừ, dependency nào tải động, package nào không có version, hoặc phần nào bị scan lỗi. Không âm thầm coi kết quả thiếu dữ liệu là đầy đủ.

Một SBOM có thể được tạo thành công nhưng chứa `unknown` version hoặc không có PURL. Điều này không nhất thiết làm SBOM vô dụng, nhưng consumer cần biết độ tin cậy của từng component và quyết định có chấp nhận hay yêu cầu bổ sung bằng chứng.

## 9. Liên kết SBOM với artifact bằng digest và provenance

SBOM cần được gắn với artifact cụ thể. Nếu SBOM không có subject digest hoặc không thể xác định artifact nào được mô tả, consumer có thể áp dụng nhầm inventory cho một package khác.

Một record có thể liên kết:

- Artifact name/type và digest.
- Repository, commit SHA và build run ID.
- Builder identity và workflow revision.
- SBOM format/schema version và SBOM digest.
- Tool/version và scope được phân tích.
- Provenance/attestation reference.
- Thời điểm tạo và policy version.

Ví dụ metadata khái niệm:

```json
{
  "subject": {
    "name": "payments-api",
    "digest": {
      "sha256": "<ARTIFACT_DIGEST>"
    }
  },
  "sbom": {
    "format": "SPDX",
    "version": "SPDX-2.3",
    "digest": "<SBOM_DIGEST>",
    "scope": "final-container-image"
  },
  "build": {
    "repository": "acme/payments-api",
    "commit": "<SOURCE_COMMIT_SHA>",
    "runId": "build-4821",
    "builder": "trusted-release-builder"
  }
}
```

Các giá trị là placeholder và đây không phải schema attestation chuẩn. Trong hệ thống thực tế, dùng định dạng provenance/attestation được hỗ trợ, ký statement bằng danh tính builder được kiểm soát và xác minh subject digest trước khi consumer chấp nhận.

Không gắn SBOM bằng cách chỉ đặt hai file cạnh nhau trong cùng archive. Một attacker có thể thay cả artifact và SBOM. Dùng attestation hoặc record có chữ ký, liên kết digest artifact và digest SBOM, lưu ở kho có quyền riêng và kiểm tra nguồn phát hành.

## 10. Ký SBOM có ích gì và không có ích gì?

Ký SBOM bảo vệ tính toàn vẹn của tài liệu và xác nhận danh tính đã ký statement. Consumer có thể phát hiện SBOM bị sửa sau khi ký và đánh giá signer có được phép phát hành inventory cho sản phẩm đó không.

Nhưng chữ ký SBOM không chứng minh:

- Công cụ tạo SBOM đã quan sát mọi thành phần.
- SBOM phản ánh đúng artifact cuối cùng.
- Package trong SBOM đến từ registry đáng tin.
- Package không chứa mã độc hoặc lỗ hổng chưa biết.
- Người ký đã review từng dependency.
- Artifact được build theo quy trình an toàn.

Một SBOM được ký bởi builder tin cậy vẫn có thể thiếu dependency nếu scanner không hỗ trợ định dạng đó. Một SBOM do vendor ký có thể chứng minh vendor phát hành inventory, nhưng consumer vẫn cần xác minh package digest và chữ ký artifact. Danh tính signer chỉ là một phần của trust decision.

Khi ký SBOM, nên ký attestation có subject là artifact digest và predicate chứa SBOM hoặc reference đến SBOM digest. Cách này giúp gắn inventory với đúng artifact. Nếu SBOM được tạo sau build, ghi rõ builder/tool identity và thời điểm tạo; nếu nó được tạo từ image đã publish, lưu digest image đã quét.

## 11. Ví dụ tạo SBOM cho container image

Ví dụ sau dùng Syft để tạo SPDX JSON từ image được định danh bằng digest. Tên image và digest là placeholder; cần thay bằng image đã được build và xác minh. Cú pháp CLI có thể thay đổi theo phiên bản Syft, vì vậy pin phiên bản tool và kiểm tra tài liệu của bản đang dùng.

```bash
set -euo pipefail

IMAGE_REF="registry.example.com/acme/payments-api@sha256:<VERIFIED_IMAGE_DIGEST>"

# Tạo inventory từ image cuối cùng, không chỉ từ source tree.
syft "$IMAGE_REF" -o spdx-json=sbom.spdx.json

# Validate schema và policy bằng công cụ đã được pin trong runner image.
./ci/validate-sbom.sh sbom.spdx.json "$IMAGE_REF"

# Tính digest của SBOM để liên kết vào build record.
sha256sum sbom.spdx.json > sbom.spdx.json.sha256
```

Ví dụ không chứng minh Syft phát hiện mọi thành phần. `validate-sbom.sh` phải kiểm tra schema, component identity, scope và subject digest; không chỉ kiểm tra file tồn tại. Digest SBOM phải được ghi vào build record được bảo vệ. Không đặt file checksum cạnh SBOM rồi tin cả hai nếu job không có ranh giới ghi phù hợp.

Với image private, cấp token đọc registry tối thiểu cho đúng job và không đưa token vào log. Scanner nên chạy trên runner sạch, image được pull theo digest và có network egress phù hợp. Nếu công cụ quét image yêu cầu giải nén layer, bảo vệ thư mục tạm và xóa sau khi hoàn tất.

## 12. Ví dụ gắn SBOM với image bằng attestation

Một cách phổ biến là tạo attestation có subject là image digest và predicate chứa SBOM. Với Cosign, cú pháp và loại predicate phụ thuộc phiên bản; ví dụ minh họa dưới đây cần được kiểm tra với phiên bản tool đã pin:

```bash
set -euo pipefail

IMAGE_REF="registry.example.com/acme/payments-api@sha256:<VERIFIED_IMAGE_DIGEST>"

# Chỉ job có workload identity được trust policy giới hạn mới thực hiện.
cosign attest --yes \
  --type spdxjson \
  --predicate sbom.spdx.json \
  "$IMAGE_REF"

# Consumer xác minh attestation theo identity và issuer được cho phép.
cosign verify-attestation \
  --type spdxjson \
  --certificate-identity "<APPROVED_BUILDER_IDENTITY>" \
  --certificate-oidc-issuer "<APPROVED_OIDC_ISSUER>" \
  "$IMAGE_REF"
```

Các giá trị trong dấu ngoặc nhọn là placeholder. Cần xác minh phiên bản Cosign và predicate type được sử dụng; identity và issuer phải khớp trust policy thực tế. Lệnh verify cần được bổ sung kiểm tra nội dung predicate và subject digest theo policy. Việc verify-attestation thành công về chữ ký không tự chứng minh SBOM đầy đủ hoặc package đáng tin.

Signer nên tách khỏi job build/test không tin cậy. Nếu cùng job có thể sửa SBOM, thay artifact và gọi signer, chữ ký có thể xác nhận dữ liệu do chính job độc hại tạo ra. Dùng builder identity, signing policy và artifact store được kiểm soát; consumer xác minh provenance, SBOM attestation và artifact digest độc lập.

## 13. Kết hợp SBOM với chữ ký package và nguồn registry

Để đánh giá package, cần kiểm tra cả inventory và nguồn gốc của từng package quan trọng. Với dependency trực tiếp hoặc có quyền cao, có thể áp dụng yêu cầu chặt hơn so với package ít ảnh hưởng.

Một quy trình kiểm tra package có thể gồm:

1. Xác định package bằng PURL, namespace, version và registry nguồn.
2. Đối chiếu package với lockfile và source mapping đã review.
3. Xác minh digest/checksum theo metadata tin cậy.
4. Xác minh package signature/provenance nếu nhà cung cấp hỗ trợ.
5. Kiểm tra maintainer, ownership, release history và advisory.
6. Đánh giá dependency bắc cầu, install script và hành vi runtime.
7. Ghi kết quả vào dependency inventory và policy record.

Nếu package không có chữ ký, điều đó không tự động có nghĩa package độc hại; nhưng cần ghi nhận thiếu bằng chứng và áp dụng kiểm soát bù trừ như registry nội bộ, checksum được xác minh, review source hoặc sandbox. Ngược lại, package có chữ ký hợp lệ vẫn có thể chứa mã độc hoặc lỗ hổng; phải đánh giá nội dung và nguồn phát hành.

Không đồng nhất chữ ký package với chữ ký SBOM. Chữ ký package bảo vệ artifact/package cụ thể. Chữ ký SBOM bảo vệ tài liệu inventory. Provenance liên kết artifact với quy trình tạo. Các đối tượng và claims khác nhau nên consumer phải xác minh đúng từng loại.

## 14. Dùng SBOM để rà soát lỗ hổng và VEX

SBOM hỗ trợ vulnerability management bằng cách cung cấp danh sách thành phần để đối chiếu với advisory. Tuy nhiên, kết quả scanner phụ thuộc định danh package, phiên bản, dữ liệu vulnerability và cách ánh xạ component.

Các giới hạn:

- Một package có thể được nhận diện sai do thiếu PURL/CPE hoặc version.
- Advisory có thể chưa được công bố hoặc database chưa cập nhật.
- Version string có thể chứa vendor backport khiến so sánh đơn giản gây false positive.
- Dependency có thể hiện diện trong image nhưng không được nạp trong runtime, hoặc ngược lại được tải động sau khi deploy.
- Một lỗ hổng có thể bị ảnh hưởng bởi cách build, compile flag hoặc cấu hình sử dụng.

VEX (Vulnerability Exploitability eXchange) bổ sung thông tin về trạng thái ảnh hưởng của vulnerability đối với một sản phẩm cụ thể, ví dụ affected, not affected, fixed hoặc under investigation theo schema sử dụng. VEX có thể giải thích vì sao một advisory không ảnh hưởng trong cấu hình nhất định, nhưng phải có nguồn và lý do đáng tin; không dùng VEX để tùy tiện xóa finding.

SBOM và VEX giúp ưu tiên xử lý lỗ hổng, nhưng không xác minh package có đúng nguồn hay không. Một package độc hại không có CVE vẫn có thể nguy hiểm. Cần kết hợp kiểm tra nguồn, chữ ký, provenance và phân tích hành vi.

## 15. Security gate dựa trên SBOM

Pipeline có thể dùng SBOM làm đầu vào cho gate, nhưng cần định nghĩa rõ tiêu chí. Không nên chỉ yêu cầu “có file SBOM” rồi cho release tiếp tục.

Ví dụ policy gate:

| Kiểm tra | Điều kiện chấp nhận gợi ý | Hành động khi không đạt |
|---|---|---|
| SBOM tồn tại | Được tạo cho artifact cuối cùng | Dừng release hoặc tạo lại SBOM |
| Schema | Hợp lệ theo phiên bản SPDX/CycloneDX được chấp nhận | Từ chối tài liệu không hợp lệ |
| Subject binding | Digest SBOM/attestation gắn đúng artifact digest | Từ chối SBOM không xác định được artifact |
| Completeness | Có các trường và phạm vi bắt buộc | Ghi finding hoặc yêu cầu bổ sung |
| Component identity | Package quan trọng có định danh đủ để tra cứu | Yêu cầu sửa inventory hoặc review thủ công |
| Source policy | Package đến từ registry/namespace được phép | Chặn dependency từ nguồn không được phê duyệt |
| Integrity/signature | Digest và chữ ký package hợp lệ khi policy yêu cầu | Quarantine package/artifact |
| Vulnerability policy | Finding không vượt ngưỡng hoặc có exception hợp lệ | Chặn release hoặc chuyển review |
| Provenance | Builder/source/workflow được tin cậy | Không ký/publish |
| Attestation signer | Identity và issuer nằm trong trust policy | Từ chối bằng chứng |

Gate cần phân biệt `pass`, `fail`, `error` và `not_run`. Nếu SBOM generator lỗi, parser không hiểu schema hoặc vulnerability database không truy cập được, không được coi là không có finding. Quyết định ngoại lệ cần có owner, lý do, thời hạn và approval; ngoại lệ phải gắn với digest cụ thể.

## 16. Quản lý phiên bản, cập nhật và lưu trữ SBOM

SBOM có giá trị khi consumer có thể tìm đúng inventory cho đúng artifact và biết nó được tạo bằng công cụ nào. Hãy lưu SBOM trong artifact repository hoặc hệ thống evidence có quyền truy cập và retention phù hợp.

Nên quản lý:

- SBOM format và schema version.
- Artifact digest và SBOM digest.
- Repository, commit, workflow/run ID và builder identity.
- Tool/version, scan scope và thời điểm tạo.
- Provenance/attestation và signer identity.
- Kết quả validate, vulnerability scan và policy gate.
- Phiên bản dependency database/rule set nếu kết quả phụ thuộc dữ liệu đó.
- Lịch tái quét khi advisory mới xuất hiện.
- Quan hệ giữa artifact cũ, bản rebuild và SBOM tương ứng.

Không sửa SBOM cũ tại chỗ để phản ánh trạng thái mới. Nếu thành phần thay đổi hoặc artifact được rebuild, tạo SBOM mới gắn với digest mới. Nếu vulnerability database cập nhật nhưng artifact không đổi, có thể tạo kết quả scan mới và liên kết nó với cùng artifact digest, đồng thời giữ timestamp và phiên bản database để phân biệt lần đánh giá.

SBOM có thể chứa thông tin nội bộ như package private, tên module, version, đường dẫn hoặc cấu trúc sản phẩm. Không công khai mọi SBOM mặc định. Phân loại dữ liệu, giới hạn người đọc và chia sẻ đúng phiên bản đã được phê duyệt cho khách hàng hoặc consumer.

## 17. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi SBOM là chứng nhận an toàn | Bỏ qua nguồn gốc, tính toàn vẹn và hành vi package | Kết hợp digest, chữ ký, provenance và scan |
| Chỉ tạo SBOM từ source tree | Bỏ sót thành phần được thêm vào image/package sau build | Tạo thêm SBOM từ artifact cuối cùng |
| Chỉ tạo SBOM từ image | Thiếu thông tin dependency resolution hoặc source | Kết hợp lockfile/source inventory và provenance |
| SBOM không gắn digest artifact | Có thể áp dụng nhầm inventory cho artifact khác | Dùng subject digest và attestation được xác thực |
| Tin SBOM ký là package đáng tin | Chữ ký chỉ bảo vệ statement và signer identity | Xác minh package source, digest, chữ ký package và builder |
| Dựa vào tên/version để xác định nguồn | Package giả có thể dùng cùng định danh | Kiểm tra registry, namespace, PURL, digest và maintainer |
| Coi không có CVE là không có rủi ro | Mã độc hoặc lỗ hổng chưa biết không xuất hiện trong database | Review nguồn, hành vi và quyền thực thi |
| Không kiểm tra schema/chất lượng | SBOM có thể thiếu component hoặc relationship | Validate schema, scope, completeness và tool metadata |
| Dùng SBOM cũ cho artifact mới | Inventory không phản ánh nội dung hiện tại | Tạo và gắn SBOM mới với digest mới |
| Gate chỉ kiểm tra file tồn tại | SBOM rỗng/sai/không gắn artifact vẫn được chấp nhận | Gate theo schema, subject, source và policy |
| Công khai SBOM không phân loại | Lộ cấu trúc package nội bộ và thông tin sản phẩm | Giới hạn quyền truy cập và chia sẻ có kiểm soát |

## 18. Checklist đánh giá SBOM và độ tin cậy của package

- [ ] SBOM mô tả đúng scope: source, package, image hoặc artifact cuối cùng.
- [ ] SBOM có format/schema version và vượt qua validation.
- [ ] Component có định danh phù hợp như name, version, PURL/CPE và supplier khi có.
- [ ] Dependency relationship trực tiếp/bắc cầu được thể hiện theo khả năng công cụ.
- [ ] Có ghi nhận tool/version, thời điểm, revision và giới hạn phân tích.
- [ ] SBOM được liên kết với artifact bằng digest; không chỉ dựa vào tên file/tag.
- [ ] Digest artifact và SBOM được lấy/ghi qua nguồn bằng chứng được bảo vệ.
- [ ] Provenance xác nhận source, builder, workflow và output digest theo policy.
- [ ] Package source/registry/namespace được allowlist và đối chiếu lockfile.
- [ ] Package digest/checksum và chữ ký được xác minh khi có hoặc khi policy yêu cầu.
- [ ] Không coi SBOM ký là bằng chứng package không có mã độc hoặc lỗ hổng.
- [ ] Vulnerability scan, VEX và security gate được đánh giá theo đúng artifact digest.
- [ ] Trạng thái gate phân biệt pass/fail/error/not_run; thiếu dữ liệu không mặc định pass.
- [ ] SBOM và attestation được lưu với quyền, retention và audit phù hợp.
- [ ] Artifact rebuild hoặc thay đổi dependency tạo SBOM mới gắn với digest mới.
- [ ] Có quy trình điều tra khi SBOM không khớp artifact hoặc package bị nghi xâm nhập.

SBOM giúp pipeline nhìn thấy thành phần trong phần mềm, nhưng độ tin cậy của package phải được đánh giá bằng nhiều bằng chứng độc lập. Hãy xác minh package đến từ nguồn được phép, nội dung khớp digest kỳ vọng, chữ ký thuộc signer phù hợp và provenance mô tả đúng build; đồng thời kiểm tra SBOM được tạo từ đúng artifact và có đủ chất lượng để hỗ trợ scan. Khi các bằng chứng được liên kết bằng digest và policy rõ ràng, SBOM trở thành một phần hữu ích của chuỗi tin cậy thay vì bị hiểu nhầm là lời bảo đảm rằng mọi dependency đều an toàn.
