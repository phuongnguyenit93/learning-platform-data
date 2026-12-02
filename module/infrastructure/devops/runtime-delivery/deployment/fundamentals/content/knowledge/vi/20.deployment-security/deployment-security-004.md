# Kiểm tra nguồn gốc, tính toàn vẹn và chữ ký gói

Artifact triển khai như container image, package, binary hoặc chart thường đi qua nhiều hệ thống trước khi tới production: source repository, CI runner, dependency registry, artifact registry, hệ thống kiểm thử và công cụ triển khai. Nếu không xác minh được artifact đến từ đâu và có bị thay đổi hay không, nhóm có thể vô tình triển khai một gói bị thay thế, build từ source không được duyệt hoặc được tạo bởi một pipeline không đáng tin cậy.

Ba câu hỏi cần trả lời trước khi triển khai là: **artifact có đúng nội dung đã được kiểm thử không**, **ai hoặc hệ thống nào tạo ra artifact đó**, và **chữ ký/bằng chứng có được phát hành bởi danh tính mà tổ chức tin cậy không**. Hash, chữ ký và provenance hỗ trợ các câu hỏi khác nhau; cần kết hợp chúng thành một quy trình kiểm tra có chính sách rõ ràng.

## 1. Phân biệt tính toàn vẹn, tính xác thực và nguồn gốc

Ba thuộc tính thường được kiểm tra cùng nhau nhưng không giống nhau:

- **Tính toàn vẹn (integrity):** nội dung artifact có còn đúng từng byte như phiên bản đã xác định hay không. Digest mật mã như SHA-256 giúp phát hiện nội dung bị thay đổi.
- **Tính xác thực (authenticity):** chữ ký có được tạo bởi khóa hoặc danh tính được tin cậy hay không. Xác minh chữ ký giúp xác nhận artifact được ký bởi chủ thể sở hữu danh tính tương ứng.
- **Nguồn gốc (provenance):** artifact được tạo từ source revision, builder, quy trình, dependency và tham số nào. Provenance cung cấp thông tin về chuỗi tạo artifact để đánh giá nó có phù hợp với chính sách hay không.

Một hash đúng không tự chứng minh ai tạo artifact. Một chữ ký hợp lệ không tự chứng minh source an toàn hoặc pipeline không bị xâm nhập. Provenance có thể mô tả quá trình build nhưng chỉ đáng tin khi nguồn phát hành provenance và chữ ký của nó được xác minh. Cần đánh giá cả ba thuộc tính thay vì dựa vào một dấu hiệu đơn lẻ.

## 2. Artifact và định danh bất biến

Artifact là đầu ra được tạo từ quá trình build hoặc đóng gói, ví dụ container image, executable, thư viện, package, Helm chart hay bundle triển khai. Mỗi artifact cần có định danh ổn định để test, ký, promote và deploy cùng một nội dung.

Các định danh thường gặp:

| Định danh | Ví dụ | Lưu ý |
|---|---|---|
| Tên package | `orders-api` | Mô tả loại artifact, không nhận diện một nội dung cụ thể |
| Version/tag | `2.5.0`, `release-candidate` | Tag có thể bị di chuyển nếu registry cho phép ghi đè |
| Digest | `sha256:...` | Nhận diện nội dung theo thuật toán hash; phù hợp để pin artifact |
| Build ID | `build-8421` | Liên kết artifact với lần chạy build |
| Source revision | Commit SHA | Cho biết source revision được khai báo làm đầu vào |
| Provenance reference | URI hoặc attestation digest | Tham chiếu bằng chứng về quá trình tạo artifact |

Với OCI image, nên triển khai bằng digest thay vì chỉ dựa vào tag có thể thay đổi:

```text
registry.example.com/orders-api@sha256:0123...abcd
```

Tag vẫn hữu ích cho con người và luồng phát hành, nhưng pipeline cần resolve tag thành digest, lưu digest đó trong release record và dùng cùng digest ở các môi trường. Nếu staging đã kiểm thử digest A thì production phải nhận digest A, không kéo lại tag rồi vô tình nhận digest B.

## 3. Hash và checksum dùng để làm gì?

Hash mật mã biến nội dung bất kỳ thành một digest có độ dài cố định. Khi tính lại hash của artifact nhận được và so sánh với digest tham chiếu, hệ thống có thể phát hiện nội dung khác biệt.

Ví dụ với SHA-256:

```bash
sha256sum orders-api-2.5.0.tar.gz
```

Kết quả có dạng:

```text
0123456789abcdef...  orders-api-2.5.0.tar.gz
```

Quy trình xác minh cơ bản:

1. Nhận artifact và digest tham chiếu từ nguồn được kiểm soát.
2. Tính digest của artifact nhận được bằng cùng thuật toán.
3. So sánh toàn bộ digest, không cắt ngắn để quyết định.
4. Từ chối sử dụng artifact nếu không khớp; ghi nhận nguồn, thời điểm và kết quả kiểm tra.

Điểm quan trọng là **digest tham chiếu phải đến từ nguồn đáng tin**. Nếu attacker thay cả artifact lẫn file checksum được lưu cạnh nó trong cùng một nơi không được bảo vệ, hai giá trị vẫn có thể khớp. Hash kiểm tra tính toàn vẹn tương đối với digest đã tin; nó không tự xác thực nguồn phát hành digest.

## 4. Chữ ký số bảo vệ điều gì?

Chữ ký số được tạo bằng khóa riêng tư và được xác minh bằng khóa công khai tương ứng. Với quy trình ký artifact, signer thường ký digest hoặc một statement gắn với digest thay vì ký tên file theo cách mơ hồ.

Khi xác minh chữ ký, hệ thống cần kiểm tra:

- Chữ ký toán học hợp lệ với nội dung/digest đang được kiểm tra.
- Chứng thư hoặc public key thuộc danh tính được tin cậy.
- Danh tính signer được phép ký loại artifact và service đó.
- Chữ ký gắn với đúng digest, repository, môi trường hoặc phạm vi theo policy.
- Chứng thư còn hiệu lực và không bị thu hồi theo mô hình trust đang sử dụng.
- Thuật toán và kích thước khóa đáp ứng chuẩn bảo mật của tổ chức.

Chữ ký hợp lệ chứng minh nội dung đã được ký bởi một danh tính sở hữu khóa tương ứng, trong giới hạn của trust model. Nó không chứng minh artifact không có lỗ hổng, không chứa mã độc hoặc được build đúng quy trình. Vì vậy, chữ ký phải đi cùng provenance, kiểm thử, scan và policy gate.

## 5. Provenance mô tả artifact được tạo như thế nào

Provenance là bằng chứng về quá trình tạo artifact. Một bản provenance tốt cho phép truy vết artifact về source và builder cụ thể, đồng thời mô tả các tham số và dependency có ảnh hưởng tới kết quả.

Các thông tin thường cần có:

- **Subject:** artifact và digest mà provenance mô tả.
- **Source:** repository, commit/revision và thông tin tham chiếu source.
- **Builder:** hệ thống, workflow hoặc danh tính đã thực hiện build.
- **Build definition:** pipeline/configuration revision hoặc định nghĩa build.
- **Invocation:** tham số và ngữ cảnh thực thi có ảnh hưởng tới build.
- **Dependencies/materials:** base image, package, source input và dependency quan trọng.
- **Timestamps:** thời điểm bắt đầu/kết thúc hoặc thời điểm tạo statement.
- **Environment:** toolchain hoặc môi trường build cần thiết để đánh giá khả năng tái lập.

Provenance cần liên kết chính xác tới digest của artifact. Nếu provenance chỉ ghi tên `orders-api:2.5.0` mà không có digest, tag có thể được thay thế và mối liên hệ giữa bằng chứng với nội dung triển khai trở nên yếu.

## 6. Attestation và định dạng bằng chứng

Attestation là một statement có cấu trúc, do một chủ thể phát hành, mô tả một thuộc tính hoặc kết quả liên quan đến artifact. Ví dụ: provenance cho biết cách build; SBOM attestation mô tả thành phần phần mềm; scan attestation ghi kết quả kiểm tra; test attestation ghi kết quả một bộ kiểm thử.

Trong hệ sinh thái supply chain, các định dạng và mô hình thường gặp gồm:

- **in-toto Statement:** biểu diễn subject và predicate mô tả bằng chứng.
- **SLSA provenance:** mô tả nguồn và quá trình build theo cấu trúc provenance của SLSA.
- **DSSE:** bao gói và ký payload attestation theo envelope có thể xác minh.
- **OCI artifact/manifest:** có thể lưu chữ ký hoặc attestation liên quan tới image trong registry theo cách công cụ hỗ trợ.

Một attestation cần được xác minh cả nội dung lẫn danh tính phát hành. Chỉ đọc file JSON provenance chưa đủ; attacker có thể tạo một JSON tùy ý. Cần xác minh chữ ký/envelope, subject digest và policy về builder/source trước khi tin các claim trong statement.

## 7. Liên kết source, build và artifact bằng digest

Chuỗi truy xuất nên tạo thành mối liên kết có thể kiểm tra:

```mermaid
flowchart TD
    A[Source repository va commit] --> B[Build workflow va builder identity]
    B --> C[Artifact va digest]
    B --> D[Provenance attestation]
    C --> E[Signature gan voi digest]
    D --> F[Ky attestation]
    E --> G[Verification policy]
    F --> G
    G --> H[Test, scan va release gate]
    H --> I[Promote cung digest qua moi truong]
    I --> J[Deploy production]
```

Release record nên lưu source revision, build execution ID, artifact digest, provenance reference, chữ ký/identity signer và kết quả policy verification. Khi có incident, nhóm có thể lần ngược từ digest đang chạy về commit và build đã tạo nó.

Không nên rebuild riêng một artifact mới cho production nếu mục tiêu là promote đúng artifact đã kiểm thử. Build lại cùng source không bảo đảm tạo ra cùng byte nếu dependency, timestamp, base image, compiler hoặc build environment đã thay đổi.

## 8. Quy trình ký artifact trong CI/CD

Signing nên là một bước được kiểm soát trong pipeline. Signer chỉ được phép ký artifact sau khi các điều kiện build và kiểm tra bắt buộc đạt.

Một quy trình tham khảo:

1. Checkout source revision đã xác định.
2. Build artifact trong builder được quản lý và có danh tính rõ.
3. Tính digest và publish artifact vào registry được kiểm soát.
4. Chạy test, vulnerability scan, license/policy check và các gate cần thiết trên đúng digest.
5. Tạo provenance và các attestation cần thiết, gắn subject với digest.
6. Ký artifact digest và ký attestation bằng danh tính được cho phép.
7. Lưu signature, attestation, kết quả kiểm tra và metadata vào registry/evidence store.
8. Trước deploy, xác minh lại chữ ký, signer, provenance và policy trên digest sẽ triển khai.
9. Promote cùng digest sang môi trường tiếp theo; không thay nội dung giữa các môi trường.

Signer không nên cấp quyền tùy ý cho mọi job trong repository. Cần giới hạn workflow, branch/tag, builder identity, environment và quyền truy cập khóa theo nguyên tắc least privilege.

## 9. Ví dụ ký và xác minh OCI image

Với công cụ hỗ trợ Sigstore Cosign, có thể ký image được tham chiếu bằng digest và xác minh chữ ký trước khi triển khai. Ví dụ dùng khóa công khai/riêng được quản lý riêng:

```bash
# Ky image theo digest
cosign sign --key cosign.key registry.example.com/orders-api@sha256:0123...abcd

# Xac minh bang public key tin cay
cosign verify --key cosign.pub registry.example.com/orders-api@sha256:0123...abcd
```

Đây là ví dụ cú pháp minh họa; cần kiểm tra phiên bản Cosign, cấu hình registry và quy trình quản lý khóa đang dùng. File private key không được lưu trong repository, artifact hoặc log. Với mô hình keyless, công cụ có thể dùng danh tính workload/OIDC và chứng thư ngắn hạn; khi đó policy phải kiểm tra đúng issuer và identity của signer, không chỉ xác nhận có một chữ ký.

Đối với package manager hoặc định dạng package riêng, quy trình có thể dùng detached signature, signed metadata hoặc repository metadata ký. Cần dùng cơ chế xác minh chuẩn của hệ sinh thái package và cấu hình trust root đúng; không tự thay thế bằng một checksum tải từ cùng nguồn không đáng tin.

## 10. Xác minh signer và danh tính phát hành

Một chữ ký chỉ hữu ích khi danh tính signer được ràng buộc với quyền phát hành cụ thể. Policy nên xác định ai hoặc workload nào được ký artifact của service, từ repository nào, branch/tag nào và workflow nào.

Với chữ ký dựa trên chứng thư, cần kiểm tra:

- Issuer hoặc certificate authority nằm trong trust root được cấu hình.
- Subject/SAN hoặc workload identity khớp với danh tính CI được mong đợi.
- Repository, workflow, branch, tag hoặc environment claims phù hợp với policy.
- Chứng thư còn hiệu lực theo quy tắc xác minh và timestamp liên quan.
- Chữ ký tham chiếu đúng artifact digest.

Với chữ ký dựa trên public key tĩnh, cần xác minh public key lấy từ kho tin cậy được quản lý, có owner, phiên bản và quy trình rotation. Không lấy public key đi kèm artifact từ cùng một vị trí không xác thực rồi coi đó là trust anchor.

## 11. Quản lý khóa ký và danh tính workload

Khóa ký là tài sản có giá trị cao vì ai kiểm soát khóa có thể tạo chữ ký trông hợp lệ. Cần bảo vệ khóa riêng và giới hạn khả năng sử dụng.

Các nguyên tắc:

- Lưu khóa riêng trong KMS, HSM hoặc secret manager được kiểm soát; hạn chế export nếu nền tảng hỗ trợ.
- Tách quyền build, quyền ký và quyền deploy khi mức độ rủi ro yêu cầu.
- Dùng danh tính workload ngắn hạn/OIDC keyless khi phù hợp để giảm nhu cầu giữ private key lâu dài.
- Chỉ cấp quyền ký cho workflow và repository đã được xác thực.
- Ghi audit cho thao tác ký, đổi policy, tạo khóa và thu hồi khóa.
- Có quy trình rotation, backup/restore và thu hồi khi nghi ngờ khóa bị lộ.
- Không ghi private key, token hoặc credential vào log, cache build hay artifact.

Keyless signing không loại bỏ yêu cầu trust. Hệ thống xác minh vẫn phải tin issuer, kiểm tra identity claims và áp dụng policy về workflow. Nếu pipeline bị chiếm quyền nhưng vẫn có danh tính hợp lệ, attacker có thể cố sử dụng quyền ký được cấp; vì vậy cần bảo vệ source, runner và pipeline definition.

## 12. SBOM và bằng chứng về dependency

Software Bill of Materials (SBOM) liệt kê các thành phần phần mềm có trong artifact hoặc được dùng trong quá trình build, tùy phạm vi công cụ tạo. SBOM có thể giúp kiểm kê dependency, phiên bản, license và đối chiếu với thông tin lỗ hổng.

SBOM nên được gắn với artifact digest cụ thể và có thể được phát hành dưới dạng attestation đã ký. Nếu SBOM chỉ gắn với tên/version có thể thay đổi, khó xác định nó mô tả đúng image nào.

SBOM không chứng minh artifact an toàn. Nó có thể thiếu thành phần, không phản ánh runtime dependency hoặc chưa được cập nhật khi build thay đổi. Cần kiểm tra nguồn tạo, định dạng, phạm vi và thời điểm. Khi một lỗ hổng mới được công bố, digest và SBOM giúp xác định artifact/deployment nào có thể bị ảnh hưởng.

## 13. Reproducible build và mức độ tin cậy của builder

Reproducible build là khả năng tạo lại artifact có nội dung giống hệt từ cùng đầu vào và quy trình được xác định. Nó giúp đối chiếu rằng artifact được phát hành có thể được tái tạo độc lập, nhưng không phải lúc nào cũng dễ đạt được.

Những yếu tố ảnh hưởng khả năng tái lập:

- Dependency được pin theo version và digest, không lấy phiên bản mới nhất không kiểm soát.
- Base image, compiler, build tool và plugin được xác định rõ.
- Build không phụ thuộc dữ liệu môi trường không ổn định như timestamp ngẫu nhiên hoặc file từ network không pin.
- Locale, timezone, thứ tự file và biến môi trường ảnh hưởng kết quả được kiểm soát.
- Build script và pipeline definition có revision rõ ràng.

Provenance có thể cho biết builder và input; reproducible build bổ sung cách kiểm tra độc lập nội dung đầu ra. Một build có thể có provenance tốt nhưng không reproducible; ngược lại, artifact tái lập được vẫn cần xác minh source, builder và policy.

## 14. Chính sách xác minh trước khi triển khai

Không nên chỉ xác minh chữ ký bằng một lệnh chung rồi chấp nhận mọi signer. Deployment gate cần policy có điều kiện rõ ràng.

Một policy có thể yêu cầu:

- Artifact digest được pin trong release manifest.
- Chữ ký hợp lệ và signer thuộc danh tính CI được cho phép cho service đó.
- Provenance có subject digest khớp artifact sẽ triển khai.
- Source repository và revision thuộc nguồn được phép.
- Builder/workflow nằm trong danh sách tin cậy.
- Build/test/scan attestation có kết quả và policy version phù hợp.
- SBOM tồn tại nếu loại workload hoặc chính sách yêu cầu.
- Artifact không bị đánh dấu revoked hoặc blocked trong inventory/security policy.
- Evidence đủ mới và không bị thay đổi sau khi được phát hành.

Ví dụ policy khái niệm:

```yaml
verificationPolicy:
  artifact:
    requireDigest: true
    allowedRegistry: registry.example.com
  signature:
    required: true
    allowedSigner: ci://trusted/orders-api/release
  provenance:
    required: true
    allowedSource: https://git.example.com/platform/orders-api
    allowedBranch: main
    allowedBuilder: ci://production-builders/standard
  attestations:
    requireTests: true
    requireVulnerabilityScan: true
    requireSBOM: true
  onFailure: deny
```

Đây là policy minh họa, không phải schema chuẩn của một sản phẩm. Trong hệ thống thật, phải xác định cú pháp và semantics của policy engine, cách xác minh identity và nguồn dữ liệu evidence. Không được coi một trường YAML là có hiệu lực nếu công cụ triển khai không thực thi nó.

## 15. Kiểm tra provenance và chữ ký trong admission/deployment gate

Việc kiểm tra cần được thực hiện tại điểm artifact được đưa vào môi trường, không chỉ trong pipeline build. Nếu một người có thể bỏ qua CI và deploy trực tiếp image khác, kiểm tra ở build stage chưa đủ.

Các điểm thực thi policy có thể gồm:

- Release pipeline trước khi cấp quyền deploy.
- Deployment controller trước khi áp dụng manifest.
- Kubernetes admission controller hoặc policy engine trước khi cho workload được tạo.
- Artifact registry policy khi pull hoặc promote.
- Runtime security control khi workload khởi chạy, nếu nền tảng hỗ trợ.

Admission gate nên từ chối artifact không có digest, chữ ký không hợp lệ, signer không được phép hoặc provenance không đạt policy. Cần ghi lý do từ chối để người vận hành biết cần sửa trust configuration hay artifact. Không nên có một đường deploy production bỏ qua gate mà không có cơ chế ngoại lệ được kiểm soát và audit.

## 16. Rotation, thu hồi và xử lý chữ ký không còn tin cậy

Khóa ký hoặc danh tính workload có thể bị lộ, thu hồi hoặc thay đổi theo chính sách. Cần có quy trình chuyển trust từ khóa cũ sang khóa mới mà không làm gián đoạn kiểm tra artifact hợp lệ.

Một quy trình rotation có thể gồm:

1. Tạo khóa hoặc identity mới trong trust system.
2. Cập nhật signer để phát hành chữ ký mới bằng identity mới.
3. Cập nhật verifier policy để chấp nhận khóa mới; nếu cần, duy trì khóa cũ trong thời gian chuyển tiếp có giới hạn.
4. Kiểm tra artifact mới được ký và xác minh bằng policy mới.
5. Ngừng phát hành chữ ký bằng khóa cũ.
6. Thu hồi hoặc loại khóa cũ khỏi trust store sau khi đánh giá artifact còn cần xác minh.
7. Lưu audit về thời điểm, phạm vi và lý do rotation.

Nếu khóa bị nghi ngờ xâm phạm, cần xử lý như sự cố bảo mật: thu hồi quyền ký, xác định khoảng thời gian và artifact có thể bị ảnh hưởng, rà soát audit log, ký lại artifact hợp lệ bằng identity mới nếu cần và chặn artifact không xác minh được. Không tự động tin mọi chữ ký cũ chỉ vì chúng có timestamp trước thời điểm phát hiện; cần xem mô hình timestamp, transparency log và bằng chứng thu hồi của hệ thống đang dùng.

## 17. Xử lý lỗi xác minh

Khi verification thất bại, không nên bỏ qua cảnh báo chỉ để hoàn tất phát hành. Trước tiên cần xác định loại lỗi:

| Lỗi | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Digest mismatch | Artifact bị thay đổi, tải sai hoặc manifest tham chiếu sai | Từ chối artifact, tải lại từ nguồn tin cậy và điều tra nguồn sai khác |
| Signature missing | Chưa ký, signature không được publish hoặc registry không trả về | Kiểm tra signing step và lưu trữ signature; không tự bỏ qua policy |
| Invalid signature | Nội dung không khớp chữ ký, chữ ký hỏng hoặc thuật toán/key không phù hợp | Kiểm tra đúng digest, signer và trust configuration |
| Unknown signer | Verifier không tin public key/issuer hoặc identity không nằm trong allowlist | Xác minh danh tính qua nguồn tin cậy và cập nhật policy theo quy trình |
| Provenance subject mismatch | Attestation mô tả digest khác artifact đang deploy | Tạo/thu thập provenance đúng artifact; không sửa claim bằng tay |
| Untrusted builder/source | Build từ repository, branch hoặc workflow không được phép | Kiểm tra nguồn và builder; build lại trong môi trường được tin cậy nếu cần |
| Expired/revoked certificate | Chứng thư hết hạn hoặc bị thu hồi | Đánh giá timestamp/trust policy, rotation và trạng thái thu hồi |
| Missing attestation | Bước build/test/scan không tạo hoặc không publish evidence | Bổ sung evidence từ lần chạy có thể xác minh; không tự tạo kết quả giả |

Nếu artifact không thể xác minh nguồn gốc, lựa chọn an toàn là giữ nó ngoài production cho tới khi có bằng chứng đáng tin. Rebuild từ source được duyệt trong builder tin cậy có thể là cách khôi phục, nhưng phải tạo digest mới và chạy lại các gate tương ứng.

## 18. Ví dụ: promote cùng một image từ staging sang production

Giả sử pipeline build `orders-api` từ commit `a1b2c3d`, publish image digest `sha256:0123...abcd`, tạo provenance và ký image. Staging triển khai đúng digest đó và các test đạt.

Khi promote production:

1. Release manifest tham chiếu digest `sha256:0123...abcd`.
2. Deployment gate tải metadata và signature tương ứng với digest.
3. Verifier xác nhận chữ ký thuộc signer CI được phép.
4. Verifier kiểm tra provenance có subject digest khớp và source revision là `a1b2c3d` từ repository được cho phép.
5. Policy kiểm tra test/scan attestation bắt buộc và trạng thái finding.
6. Nếu tất cả gate đạt, deploy đúng digest đã kiểm thử trên staging.
7. Deployment record lưu digest, provenance reference, signer identity và kết quả verification.

Nếu manifest production chỉ ghi tag `2.5.0` và tag đã bị di chuyển sang digest khác, pipeline phải resolve lại và xác minh digest mới. Không được tái sử dụng kết quả test của digest cũ cho digest mới chỉ vì tên tag giống nhau.

## 19. Checklist kiểm tra nguồn gốc và chữ ký gói

**Định danh và tính toàn vẹn**

- [ ] Artifact có định danh và digest bất biến.
- [ ] Release manifest pin đúng digest sẽ triển khai.
- [ ] Digest được tính lại hoặc xác minh bằng registry/tool tin cậy.
- [ ] Không dựa riêng vào tag có thể thay đổi hoặc checksum tải cùng artifact từ nguồn không tin cậy.

**Chữ ký và signer**

- [ ] Artifact hoặc statement liên quan được ký theo chính sách.
- [ ] Chữ ký xác minh trên đúng digest.
- [ ] Public key/issuer được lấy từ trust store đáng tin.
- [ ] Signer identity được giới hạn theo service, repository, workflow và môi trường.
- [ ] Khóa riêng được bảo vệ trong KMS/HSM/secret manager hoặc dùng workload identity phù hợp.
- [ ] Có quy trình rotation, thu hồi và audit.

**Provenance và attestation**

- [ ] Provenance subject khớp artifact digest.
- [ ] Source repository/revision và builder identity được xác minh.
- [ ] Build definition/toolchain/dependency quan trọng được ghi nhận.
- [ ] Test, scan và SBOM attestation được kiểm tra theo policy.
- [ ] Attestation có chữ ký hoặc cơ chế xác thực nguồn phát hành.

**Deployment gate và evidence**

- [ ] Verification được thực thi trước khi deploy và không có đường bypass không kiểm soát.
- [ ] Staging và production dùng cùng artifact digest khi promote.
- [ ] Verification failure làm pipeline dừng theo policy.
- [ ] Release record lưu digest, signer, provenance, policy result và deployment ID.
- [ ] Có quy trình xử lý artifact thiếu bằng chứng hoặc signer không còn tin cậy.

## 20. Những sai lầm thường gặp

- **Coi checksum là chữ ký:** hash khớp không xác thực ai phát hành digest.
- **Tin chữ ký mà không kiểm tra signer:** chữ ký của một identity không được phép không nên được chấp nhận.
- **Ký tag thay vì nội dung bất biến:** tag có thể trỏ tới artifact khác sau khi ký.
- **Chỉ kiểm tra signature có tồn tại:** không kiểm tra chữ ký có gắn đúng digest hay signer có được phép không.
- **Coi provenance là bằng chứng tự xác thực:** provenance không ký hoặc không xác minh identity có thể bị thay thế.
- **Rebuild ở production:** artifact có thể khác artifact đã test dù source revision giống nhau.
- **Cấp quyền ký cho mọi workflow:** pipeline bị xâm nhập có thể ký artifact độc hại bằng danh tính hợp lệ.
- **Lưu private key trong repository hoặc log:** làm lộ khả năng ký artifact giả.
- **Coi SBOM là chứng nhận an toàn:** SBOM chỉ mô tả thành phần trong phạm vi nó thu thập.
- **Bỏ qua lỗi verification để phát hành:** phá vỡ ý nghĩa của policy gate.
- **Không kiểm tra artifact đang chạy:** release record có thể ghi tag đúng nhưng workload thực tế dùng digest khác.

Kiểm tra nguồn gốc, tính toàn vẹn và chữ ký cần được thực hiện trên đúng digest sẽ triển khai. Hash giúp phát hiện thay đổi, chữ ký xác thực signer trong trust model và provenance mô tả cách artifact được tạo. Khi các bằng chứng được liên kết, xác minh theo policy và lưu cùng release record, nhóm có thể promote cùng một artifact qua các môi trường và từ chối gói không chứng minh được nguồn gốc đáng tin cậy.
