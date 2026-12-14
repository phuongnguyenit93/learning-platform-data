# Phân biệt mã băm, chữ ký và bằng chứng nguồn gốc bản dựng

Trong pipeline CI/CD, một artifact chỉ nên được phát hành hoặc triển khai khi tổ chức có thể xác định chính xác nội dung của nó, xác minh ai hoặc hệ thống nào đã ký, và hiểu artifact được tạo ra từ source cùng quy trình nào. Ba loại bằng chứng thường được dùng cho mục tiêu này là mã băm (hash), chữ ký số (digital signature) và bằng chứng nguồn gốc bản dựng (build provenance). Chúng liên quan nhưng giải quyết các câu hỏi khác nhau.

- **Hash** trả lời: nội dung hiện tại có khớp với một giá trị digest đã biết hay không?
- **Chữ ký số** trả lời: dữ liệu hoặc digest này có được ký bằng khóa tương ứng với một danh tính mà bên xác minh tin cậy hay không?
- **Provenance** trả lời: artifact được tạo từ source, builder, workflow, tham số và đầu vào nào?

Một hash hợp lệ không tự chứng minh artifact đến từ nhà cung cấp mong muốn. Một chữ ký hợp lệ không chứng minh quy trình build an toàn hoặc artifact không có lỗ hổng. Provenance có cấu trúc tốt cũng không đáng tin nếu bên xác minh không kiểm tra danh tính builder, chữ ký và policy. Muốn bảo vệ chuỗi cung ứng phần mềm, cần kết hợp ba loại bằng chứng và thực thi quyết định tại các điểm publish, promote và deploy.

## 1. Ba câu hỏi bảo đảm khác nhau

| Cơ chế | Đối tượng được kiểm tra | Câu hỏi chính | Không tự chứng minh |
|---|---|---|---|
| Hash/digest | Byte của file, image hoặc artifact | Nội dung có khớp digest đã biết không? | Ai tạo, ai phân phối hoặc nội dung có an toàn không |
| Chữ ký số | Message, manifest, digest hoặc attestation | Khóa ký có tạo chữ ký hợp lệ cho dữ liệu này không? | Chủ sở hữu khóa có được phép ký loại artifact này không; build có an toàn không |
| Provenance | Quan hệ giữa artifact, source, builder và quy trình | Artifact được tạo như thế nào và từ đầu vào nào? | Tính đúng đắn tuyệt đối của source, builder hoặc kết quả build |

Các cơ chế bổ sung cho nhau:

1. Hash tạo định danh nội dung để phát hiện thay đổi.
2. Chữ ký gắn digest hoặc statement với một khóa/danh tính có thể xác minh.
3. Provenance mô tả nguồn và quá trình tạo artifact.
4. Policy quyết định danh tính, nguồn, workflow, tham số và mức bảo đảm nào được chấp nhận.

Ví dụ, registry trả về image digest theo thuật toán SHA-256. Digest giúp xác định đúng image bytes. Chữ ký có thể chứng minh image digest được ký bởi identity của release builder. Attestation provenance có thể chỉ ra image được build từ repository và commit cụ thể bằng workflow đã phê duyệt. Deployment gate phải xác minh cả ba theo policy.

## 2. Hash và digest: kiểm tra tính toàn vẹn của nội dung

Hash là hàm một chiều ánh xạ dữ liệu có độ dài tùy ý thành một chuỗi có độ dài cố định. Trong chuỗi cung ứng phần mềm, digest thường được dùng để định danh chính xác file, package, container image, archive hoặc manifest.

Một số tính chất quan trọng:

- **Tính xác định:** cùng một nội dung và thuật toán tạo cùng một digest.
- **Khó tìm tiền ảnh:** với digest cho trước, rất khó tìm nội dung khác tạo cùng digest.
- **Khó tìm va chạm:** khó tìm hai nội dung khác nhau có cùng digest.
- **Nhạy với thay đổi:** một thay đổi nhỏ trong nội dung thường làm digest thay đổi đáng kể.

SHA-256 và SHA-512 thuộc họ SHA-2 và thường được dùng cho integrity digest. Không dùng MD5 hoặc SHA-1 làm cơ chế bảo đảm chống giả mạo trong quy trình bảo mật mới vì chúng không còn đáp ứng yêu cầu chống va chạm hiện đại.

Hash thường được biểu diễn cùng tên thuật toán, ví dụ sha256 theo sau là digest dạng hex. Cần giữ cả thuật toán và digest; không chỉ lưu chuỗi hex không rõ cách tạo.

### 2.1 Hash phát hiện thay đổi như thế nào?

Giả sử pipeline tạo file release.tar.gz và tính SHA-256. Khi file được tải về, bên nhận tính lại SHA-256 trên đúng byte đã nhận rồi so sánh với digest tham chiếu.

- Nếu hai digest khớp, nội dung nhận được giống nội dung đã được dùng để tạo digest tham chiếu, với giả định thuật toán còn an toàn.
- Nếu khác nhau, file đã thay đổi, bị hỏng, hoặc hai bên đang băm các nội dung/biểu diễn khác nhau.

Hash không tự xác thực nguồn của digest tham chiếu. Nếu attacker thay được cả file và file checksum, phép so sánh vẫn có thể thành công. Digest cần đến từ một kênh hoặc statement có độ tin cậy độc lập, chẳng hạn metadata được ký hoặc API registry được xác thực.

### 2.2 Những điểm dễ sai khi dùng hash

- Băm file trước khi đóng gói nhưng xác minh file sau khi đóng gói.
- Dùng digest của tag image thay vì digest content-addressed.
- Băm một manifest nhưng triển khai artifact khác.
- Bỏ qua thuật toán và chỉ so chuỗi hex.
- Lấy checksum từ cùng endpoint không được xác thực với artifact.
- Chuẩn hóa hoặc giải nén nội dung trước khi băm theo cách khác với quy trình phát hành.
- So sánh digest của manifest image nhưng không hiểu các layer/manifest con theo platform.

Hash phải được tính trên đúng đối tượng sẽ được xác minh và triển khai. Với container image đa kiến trúc, cần hiểu digest của index/manifest list và digest manifest theo platform. Với package, xác định digest của file package cụ thể thay vì chỉ dựa vào tên/version.

## 3. Chữ ký số: xác thực nguồn ký và bảo vệ tính toàn vẹn

Chữ ký số sử dụng cặp khóa hoặc cơ chế ký tương ứng để tạo bằng chứng rằng dữ liệu đã được ký bằng private key. Bên xác minh dùng public key hoặc trust mechanism để kiểm tra chữ ký.

Một luồng cơ bản:

1. Người ký hoặc hệ thống ký tính toán dữ liệu cần ký, thường là message hoặc digest.
2. Hệ thống dùng private key để tạo chữ ký.
3. Artifact hoặc statement được phân phối cùng chữ ký và metadata cần thiết.
4. Bên xác minh lấy public key hoặc danh tính ký đáng tin.
5. Bên xác minh kiểm tra chữ ký trên đúng nội dung.
6. Policy kiểm tra signer có được phép ký artifact đó trong ngữ cảnh này không.

Chữ ký số có thể bảo vệ file, container image, release manifest, SBOM hoặc provenance statement. Với hệ thống ký hiện đại, private key nên được giữ trong KMS, HSM hoặc signing service có kiểm soát; pipeline chỉ nhận quyền yêu cầu ký theo policy thay vì export khóa bí mật về runner.

### 3.1 Chữ ký hợp lệ và danh tính đáng tin là hai bước khác nhau

Một phép kiểm tra chữ ký có thể xác nhận chữ ký toán học hợp lệ với public key. Nhưng bên xác minh vẫn phải trả lời:

- Public key thuộc về ai hoặc workload nào?
- Key có được tổ chức tin cậy cho loại artifact này không?
- Key có còn hiệu lực hay đã bị thu hồi?
- Chứng thư hoặc identity token có hợp lệ tại thời điểm ký không?
- Signer có được phép ký repository, branch, environment hoặc release này không?
- Có policy nào giới hạn nội dung và mục đích ký không?

Nếu lấy public key từ cùng nguồn không đáng tin với artifact, attacker có thể thay cả hai. Trust root, certificate chain, identity provider hoặc key distribution cần được quản lý độc lập và xác minh theo policy.

### 3.2 Chữ ký không chứng minh phần mềm an toàn

Một artifact độc hại vẫn có thể được ký hợp lệ nếu signing workflow hoặc khóa ký bị lạm dụng. Chữ ký chỉ gắn dữ liệu với một khóa/danh tính; nó không chứng minh code review đã tốt, dependency không có lỗ hổng hoặc build environment không bị xâm nhập.

Vì vậy, cần giới hạn ai/điều gì được phép ký, kiểm soát nguồn và workflow, tách signing job khỏi build không tin cậy, và chỉ ký artifact đã qua security gate.

## 4. Provenance: mô tả nguồn và quá trình tạo artifact

Provenance là statement có cấu trúc mô tả artifact được tạo ra từ đâu và bằng cách nào. Trong build pipeline, provenance thường liên kết subject artifact với thông tin về source, builder, invocation và các tham số liên quan.

Các trường thường gặp:

| Thành phần | Ý nghĩa |
|---|---|
| Subject | Artifact hoặc digest mà provenance mô tả |
| Builder identity | Hệ thống hoặc workload đã thực hiện build |
| Build type | Loại quy trình/build definition được sử dụng |
| Source | Repository, commit, ref hoặc source archive |
| Invocation | Tham số, trigger, workflow run và ngữ cảnh build |
| Dependencies/materials | Các đầu vào ảnh hưởng đến build như dependency, base image hoặc toolchain |
| Metadata | Thời gian, run ID, builder version và thông tin thực thi |
| Signature/attestation | Cơ chế xác thực statement và nguồn phát hành |

Provenance có thể được biểu diễn theo các chuẩn hoặc định dạng như SLSA provenance và in-toto Statement. Attestation là cách đóng gói statement cùng bằng chứng xác thực để bên khác kiểm tra. Tên trường và mức chi tiết phụ thuộc phiên bản schema và hệ thống phát hành.

Provenance hữu ích khi cần chứng minh artifact được build từ commit đã review, bằng builder được tổ chức quản lý, trong workflow được phép và với các đầu vào đã ghi nhận.

## 5. Phân biệt provenance với SBOM và checksum

Ba loại tài liệu thường đi cùng artifact nhưng không thay thế nhau:

- **Checksum/digest:** định danh byte của artifact.
- **SBOM:** liệt kê thành phần phần mềm và quan hệ dependency trong một sản phẩm hoặc phạm vi được mô tả.
- **Provenance:** mô tả cách artifact được tạo, source và builder đã tham gia.

| Bằng chứng | Có thể trả lời | Không tự trả lời |
|---|---|---|
| Digest | File/image có đúng nội dung đã tham chiếu không? | Có dependency nào bên trong? Ai build? |
| SBOM | Artifact khai báo hoặc chứa những component nào? | Component được lấy từ đâu và build bằng workflow nào? |
| Provenance | Artifact được tạo từ source/builder/materials nào? | Artifact có hoàn toàn không có lỗ hổng không? |
| Signature | Bằng chứng được ký bởi identity/key nào? | Nội dung có đúng hoặc an toàn không? |

SBOM có thể được ký và có provenance riêng. Provenance có thể tham chiếu digest của SBOM hoặc artifact. Một pipeline trưởng thành liên kết chúng bằng digest và subject rõ ràng để tránh nhầm lẫn giữa các file hoặc phiên bản.

## 6. Chuỗi bằng chứng từ source đến deployment

Một luồng bảo đảm điển hình:

~~~mermaid
flowchart TD
    A["Source repository và commit đã review"] --> B["Workflow/build definition được phê duyệt"]
    B --> C["Builder identity được xác minh"]
    C --> D["Build với dependency/toolchain đã ghi nhận"]
    D --> E["Artifact và digest"]
    D --> F["Provenance statement"]
    E --> G["Ký artifact hoặc attestation"]
    F --> G
    G --> H["Registry lưu artifact và bằng chứng"]
    H --> I["Deployment gate xác minh digest, signer, provenance"]
    I --> J{"Policy đạt?"}
    J -->|Có| K["Deploy đúng digest"]
    J -->|Không| L["Từ chối và ghi audit"]
~~~

Điều quan trọng là deployment phải dùng chính artifact digest đã được xác minh. Nếu gate kiểm tra một tag nhưng deployment sau đó pull tag đã di chuyển, artifact triển khai có thể khác artifact được xác minh.

Chuỗi bằng chứng nên có định danh bất biến xuyên suốt:

- Repository và commit SHA.
- Workflow run ID và workflow revision.
- Builder identity.
- Dependency snapshot hoặc materials.
- Artifact digest.
- Signature/attestation identity.
- Deployment environment và release record.

Khi một trường không có hoặc không được nền tảng bảo đảm, policy cần xử lý rõ: từ chối, yêu cầu bổ sung bằng chứng hoặc áp dụng ngoại lệ có thời hạn.

## 7. Trust root và danh tính của builder

Bên xác minh cần biết builder nào được tin cậy. Trust root có thể là public key đã được quản lý, certificate authority, workload identity provider hoặc trust policy của dịch vụ ký.

Đối với CI/CD, danh tính builder nên gắn với các thuộc tính khó giả mạo và có thể kiểm tra:

- Nền tảng/issuer chính xác.
- Tổ chức và repository.
- Workflow hoặc reusable workflow được phê duyệt.
- Commit/ref hoặc branch được bảo vệ.
- Environment nếu build hoặc ký phụ thuộc approval.
- Builder service/account được quản lý.
- Run ID hoặc invocation ID duy nhất.

Không chỉ tin tên hiển thị của runner hoặc chuỗi do workflow tự ghi vào provenance. Nếu mã không tin cậy có thể tự tạo statement tùy ý và ký bằng khóa có quyền rộng, provenance không còn chứng minh builder thực tế.

Ưu tiên provenance được phát hành bởi dịch vụ build hoặc control plane có danh tính riêng, tách khỏi mã build. Nếu runner tự tạo attestation, cần ràng buộc identity token với repository/workflow/ref và bảo đảm signing service chỉ chấp nhận claim đã xác minh.

## 8. Xác minh chữ ký và provenance theo policy

Không nên dừng ở thông báo "signature valid". Bên nhận cần đánh giá nội dung bằng policy.

Một policy xác minh có thể kiểm tra:

1. Digest trong attestation khớp artifact đang được xét.
2. Chữ ký hoặc certificate chain hợp lệ.
3. Signer identity thuộc allowlist.
4. Issuer và audience đúng.
5. Repository và commit nằm trong phạm vi được phê duyệt.
6. Workflow/build type đúng với release policy.
7. Builder identity thuộc hệ thống tin cậy.
8. Source ref đáp ứng branch/tag protection.
9. Dependency/materials đáp ứng policy.
10. Provenance có các trường bắt buộc và schema được hỗ trợ.
11. Attestation không bị thay đổi hoặc phát lại sai ngữ cảnh.
12. Artifact chưa bị thu hồi hoặc đánh dấu không được triển khai.

Ví dụ logic dạng khái niệm:

~~~text
ALLOW DEPLOY IF
  artifact.digest == verified_attestation.subject.digest
  AND signature.identity IN approved_builder_identities
  AND provenance.source.repository == approved_repository
  AND provenance.source.commit == reviewed_commit
  AND provenance.build.workflow == approved_release_workflow
  AND provenance.builder == trusted_builder
  AND environment == approved_target
ELSE DENY
~~~

Đây là policy minh họa, không phải cú pháp trực tiếp của một nhà cung cấp. Cần ánh xạ trường theo schema và hệ thống xác minh thực tế. Không bỏ qua trường không có chỉ vì tool trả về trạng thái thành công chung.

## 9. Quy trình ký artifact an toàn

Signing key là tài sản có giá trị cao. Nếu private key bị lấy khỏi runner hoặc workflow có thể ký nội dung tùy ý, attacker có thể tạo artifact mang chữ ký hợp lệ.

Các nguyên tắc:

- Ưu tiên KMS, HSM hoặc signing service thay vì lưu private key lâu dài trong secret store của runner.
- Cấp quyền ký theo workload identity ngắn hạn.
- Giới hạn signer theo repository, workflow, ref và environment.
- Chỉ cho ký digest của artifact đã qua gate.
- Tách job build và job ký; job ký nhận artifact theo digest, không chạy script từ source.
- Bảo vệ signing policy và trust root khỏi thay đổi bởi workflow thông thường.
- Ghi audit cho mọi yêu cầu ký, danh tính, digest và kết quả.
- Có quy trình key rotation, disable và xử lý khi nghi key bị lộ.
- Không dùng cùng key cho development, staging và production nếu cần phân tách trust.
- Giới hạn khả năng ký nhiều loại artifact hoặc namespace không liên quan.

Job ký nên càng nhỏ và ít quyền càng tốt. Nó không cần compiler, package manager hoặc quyền sửa source. Nó chỉ cần xác minh đầu vào và yêu cầu signing service ký đúng digest theo policy.

## 10. Ký bằng khóa dài hạn và ký bằng danh tính ngắn hạn

Có hai mô hình phổ biến:

**Khóa dài hạn được quản lý:** private key được giữ trong KMS/HSM hoặc hệ thống bảo vệ khóa. Workflow được xác thực và được cấp quyền gọi thao tác ký. Ưu điểm là kiểm soát khóa rõ; cần quản lý rotation, access policy và audit.

**Ký dựa trên identity ngắn hạn/keyless:** workload nhận identity token từ CI/OIDC, signing service xác minh issuer/subject/audience và tạo chữ ký hoặc chứng thư ngắn hạn. Bằng chứng có thể được ghi vào transparency log tùy hệ thống. Ưu điểm là giảm nhu cầu phân phối private key dài hạn; cần bảo vệ trust policy và issuer claims.

Keyless không có nghĩa không cần trust root. Bên xác minh vẫn phải tin CA/issuer, xác minh certificate identity và áp policy cho workflow. Nếu trust policy chấp nhận mọi workflow từ một tổ chức, một workflow không tin cậy có thể được cấp danh tính ký.

Dù dùng mô hình nào, phải xác minh chữ ký trên đúng digest và kiểm tra identity với allowlist. Không chỉ dựa vào việc có certificate hoặc chữ ký tồn tại.

## 11. Chống giả mạo và phát lại attestation

Attestation cần được ràng buộc với artifact và ngữ cảnh cụ thể để tránh bị sao chép hoặc dùng lại sai mục đích.

Các kiểm soát:

- Subject trong statement phải chứa digest của artifact.
- Xác minh signature trên đúng payload/statement.
- Kiểm tra issuer, audience và identity.
- Ràng buộc source repository, commit và workflow.
- Dùng run ID/invocation ID và thời điểm để hỗ trợ truy vết.
- Không chấp nhận attestation của artifact khác chỉ vì tên hoặc version giống nhau.
- Không dùng tag di động làm định danh artifact.
- Kiểm tra trạng thái thu hồi và trust policy hiện hành.
- Giới hạn thời gian hiệu lực hoặc freshness nếu quy trình yêu cầu.
- Lưu evidence ở nơi không bị job tạo artifact tùy ý sửa.

Attestation cũ có thể vẫn hợp lệ về chữ ký nhưng không còn đáp ứng policy mới, ví dụ builder bị thu hồi hoặc workflow đã bị phát hiện xâm nhập. Bên xác minh cần kiểm tra trạng thái hiện tại của signer, builder và artifact, không chỉ xác minh chữ ký một lần rồi lưu kết quả vô thời hạn.

## 12. Reproducible build và vai trò trong xác minh

Reproducible build là khả năng tạo ra cùng output từ cùng source, toolchain, dependency và điều kiện build được kiểm soát. Khi hai builder độc lập tạo artifact có digest giống nhau, đây là bằng chứng bổ sung rằng kết quả có thể tái tạo.

Tuy nhiên:

- Build không tái tạo được không tự động có nghĩa artifact độc hại; timestamp, đường dẫn, randomness hoặc metadata có thể làm output khác.
- Build tái tạo được không tự chứng minh source hoặc toolchain an toàn.
- Hai builder cùng dùng một dependency hoặc image bị xâm nhập có thể tái tạo cùng artifact độc hại.
- So sánh cần chuẩn hóa môi trường và hiểu phần output không deterministic.

Reproducibility bổ sung cho provenance và chữ ký. Provenance nói builder nào tạo artifact; reproducible build giúp kiểm tra độc lập output có thể được tái tạo từ đầu vào đã công bố hay không. Với hệ thống quan trọng, có thể dùng builder độc lập hoặc rebuild verification để tăng mức bảo đảm.

## 13. Xác minh provenance cho container image

Container image thường được tham chiếu bằng tag dễ đọc, nhưng tag có thể di chuyển. Deployment nên dùng digest bất biến và xác minh evidence cho đúng digest.

Các bước:

1. Pull hoặc truy vấn image theo digest.
2. Xác minh digest với metadata registry.
3. Kiểm tra chữ ký image hoặc attestation.
4. Xác minh signer identity và trust policy.
5. Kiểm tra provenance subject khớp digest image.
6. Xác minh source repository, commit và workflow.
7. Kiểm tra builder identity và build type.
8. Kiểm tra SBOM, materials và policy lỗ hổng.
9. Kiểm tra image chưa bị thu hồi hoặc blocklist.
10. Deploy chính digest đã xác minh, không resolve lại một tag di động.

Ví dụ lệnh minh họa với công cụ ký image:

~~~bash
cosign verify registry.example/team/service@sha256:IMAGE_DIGEST
~~~

Ví dụ chỉ minh họa kiểm tra chữ ký theo cấu hình trust của công cụ. Trong thực tế cần cung cấp hoặc cấu hình đúng certificate identity, issuer và policy. Lệnh xác minh chữ ký không tự thay thế kiểm tra provenance, SBOM hoặc vulnerability policy.

## 14. Xác minh provenance cho package và binary

Với package hoặc binary, cần xác định digest của đúng file được tải về và bằng chứng build tương ứng.

Kiểm soát:

- Dùng package coordinate đầy đủ: ecosystem, namespace, name, version và registry.
- Xác minh checksum từ metadata đáng tin cậy hoặc signature.
- Kiểm tra provenance subject khớp digest của package.
- Xác minh builder và source repository/commit.
- Xem xét dependency snapshot, toolchain và build parameters.
- Kiểm tra license và vulnerability policy.
- Không chỉ tin metadata do chính package archive tự khai báo.
- Lưu digest và attestation cùng release record.

Nếu package manager có integrity field trong lockfile, hãy dùng nó để xác minh nội dung tải về. Nếu package được ký bởi nhà cung cấp, xác minh key/certificate và trust chain độc lập. Nếu provenance được phát hành, kiểm tra nó gắn với đúng digest chứ không chỉ cùng tên/version.

## 15. Provenance cho các thành phần build và dependency

Artifact cuối không chỉ phụ thuộc source trực tiếp. Compiler, build plugin, base image, dependency và script đều có thể ảnh hưởng output.

Provenance nên ghi các materials quan trọng:

- Source repository, commit và submodule.
- Lockfile và dependency graph.
- Base image và image digest.
- Compiler, linker và build tool version.
- Build plugins và action/workflow revisions.
- Build flags, target platform và cấu hình có ảnh hưởng.
- Generated source hoặc code generator.
- External materials được tải trong build.
- Builder image hoặc worker identity.

Không phải mọi hệ thống đều ghi đầy đủ mọi material. Cần xác định các đầu vào nào quan trọng với mức rủi ro và bổ sung metadata nếu thiếu. Với build không thể ghi lại toàn bộ dependency, lockfile/SBOM và builder image digest có thể cung cấp bằng chứng bổ trợ.

Một provenance statement chỉ liệt kê repository và commit nhưng bỏ qua builder hoặc dependency có thể chưa đủ để đáp ứng policy release có rủi ro cao.

## 16. Lưu trữ và phân phối bằng chứng

Chữ ký, provenance và SBOM cần được lưu cùng artifact hoặc trong hệ thống evidence có thể truy vấn bằng digest.

Yêu cầu:

- Artifact và evidence có định danh liên kết rõ ràng.
- Evidence không bị job không tin cậy sửa hoặc xóa.
- Có retention phù hợp với vòng đời sản phẩm và yêu cầu audit.
- Có thể tìm bằng artifact digest, repository, commit, workflow run và release ID.
- Có kiểm soát truy cập để chỉ principal được phép mới publish hoặc thay evidence.
- Có bản sao hoặc cơ chế phục hồi phù hợp.
- Có audit cho upload, download, verify, revoke và delete.
- Không lưu private key hoặc secret trong provenance.

Với transparency log, cần hiểu dữ liệu nào được ghi, cách kiểm tra inclusion proof và cách xử lý khi signer/certificate bị thu hồi. Transparency log hỗ trợ phát hiện và kiểm tra lịch sử, nhưng không tự quyết định artifact có được phép deploy hay không.

## 17. Security gate tại publish, promote và deploy

Kiểm tra bằng chứng cần diễn ra tại điểm có quyết định rủi ro. Có thể kiểm tra khi publish artifact, khi promote giữa môi trường và ngay trước deploy.

| Điểm kiểm soát | Điều kiện cần xác minh |
|---|---|
| Build complete | Builder identity và workflow đúng; source/materials được ghi nhận |
| Sign/attest | Artifact digest đúng; signing identity được phép |
| Publish | Signature/provenance/SBOM được gắn với artifact; registry đúng |
| Promote | Digest không thay đổi; evidence vẫn đáp ứng policy |
| Deploy | Digest, signer, provenance, source, environment và approval đạt policy |
| Runtime audit | Artifact đang chạy khớp digest đã phê duyệt |

Nếu artifact được promote từ staging sang production, nên giữ nguyên digest. Rebuild lại ở mỗi môi trường tạo artifact mới và cần provenance/signature mới. Nếu policy yêu cầu build riêng theo environment, phải ghi rõ quan hệ giữa source, build và artifact tương ứng.

Gate cần fail closed với điều kiện bắt buộc. Nếu hệ thống xác minh không truy cập được trust root hoặc evidence store, cần có quyết định rõ ràng về việc dừng hay dùng ngoại lệ khẩn cấp. Không tự động bỏ qua kiểm tra chỉ để deployment tiếp tục.

## 18. Thu hồi signer, builder hoặc artifact

Bằng chứng từng hợp lệ có thể mất độ tin cậy khi key, identity, builder hoặc source bị xâm nhập.

Các trường hợp cần xử lý:

- Private signing key bị lộ.
- Workload identity hoặc OIDC trust policy bị mở rộng sai.
- Builder image hoặc runner bị xâm nhập.
- Workflow release bị thay đổi trái phép.
- Repository/maintainer bị chiếm quyền.
- Artifact digest bị đánh dấu độc hại.
- Certificate hoặc signing identity bị thu hồi.
- Provenance được tạo bởi builder không còn được tin cậy.

Quy trình:

1. Xác định signer/builder/artifact và khoảng thời gian có thể bị ảnh hưởng.
2. Chặn signer hoặc builder khỏi việc tạo evidence mới.
3. Thu hồi key/certificate hoặc cập nhật trust policy.
4. Tìm artifact và attestation đã được ký trong khoảng thời gian liên quan.
5. Đánh giá release và môi trường đã triển khai.
6. Rebuild từ source và builder đã xác minh.
7. Ký lại artifact mới bằng identity hợp lệ.
8. Cập nhật blocklist hoặc policy để chặn artifact cũ.
9. Ghi audit và thông báo theo quy trình nội bộ.

Không xóa evidence cũ chỉ vì nó bị thu hồi. Giữ lại bằng chứng để điều tra, nhưng đánh dấu rõ trạng thái không còn được chấp nhận cho publish/deploy.

## 19. Kiểm thử cơ chế hash, signature và provenance

Cần kiểm thử cả đường hợp lệ lẫn đường bị từ chối.

| Trường hợp | Kết quả mong muốn |
|---|---|
| Artifact không thay đổi, digest tham chiếu đúng | Hash verification đạt |
| Một byte của artifact bị sửa | Digest mismatch |
| Artifact và checksum bị thay cùng nguồn không tin cậy | Không được xem là xác thực nguồn; cần chữ ký/trust channel |
| Chữ ký hợp lệ từ signer được phép | Signature verification đạt |
| Chữ ký hợp lệ từ signer ngoài allowlist | Policy từ chối |
| Chữ ký bị thay đổi hoặc không khớp digest | Verification thất bại |
| Provenance subject khác artifact digest | Từ chối |
| Source repository hoặc commit ngoài allowlist | Từ chối |
| Builder/workflow không được phê duyệt | Từ chối |
| Provenance thiếu trường bắt buộc | Từ chối hoặc chuyển ngoại lệ theo policy |
| Attestation bị phát lại cho artifact khác | Từ chối do subject mismatch |
| Builder/signing identity bị thu hồi | Từ chối evidence theo trust policy hiện hành |
| Artifact được deploy bằng tag đã di chuyển | Từ chối; yêu cầu digest đã xác minh |

Dùng artifact thử nghiệm và key/identity không có quyền production. Ghi lại digest, signer identity, statement, policy version và kết quả. Không thử bằng cách làm lộ private key hoặc đưa token nhạy cảm vào log.

## 20. Audit và truy vết bằng chứng phát hành

Audit cần cho phép truy ngược từ deployment về artifact, build run, source commit và signer.

Các trường nên ghi:

- Artifact name, version và digest.
- Repository, commit SHA, ref và source revision.
- Workflow ID/revision, run ID và trigger.
- Builder identity và build type.
- Materials/dependency snapshot hoặc SBOM digest.
- Provenance/attestation digest và schema.
- Signer identity, issuer, certificate/key ID và thời điểm ký.
- Kết quả hash, signature và provenance verification.
- Policy version, quyết định allow/deny và lý do.
- Registry location, promotion record và deployment environment.
- Người phê duyệt hoặc approval reference nếu có.

Không ghi private key, token hoặc raw secret vào audit. Log xác minh cần được lưu ở nơi job phát hành hoặc deploy không thể tùy ý sửa. Gắn correlation ID giữa CI run, signing service, registry và deployment controller.

## 21. Những sai lầm thường gặp

- **Coi hash là chữ ký:** digest khớp không chứng minh ai tạo artifact.
- **Lấy checksum cùng nguồn với file:** attacker có thể thay cả hai.
- **Chỉ kiểm tra chữ ký toán học:** không xác minh danh tính và quyền của signer.
- **Cho rằng chữ ký chứng minh artifact an toàn:** signer hoặc workflow có thể bị lạm dụng.
- **Coi provenance là chứng nhận chất lượng:** statement có thể thiếu materials hoặc được phát hành bởi builder không đáng tin.
- **Không ràng buộc subject digest:** provenance có thể bị gắn nhầm artifact.
- **Deploy theo tag sau khi verify digest:** tag có thể di chuyển và trỏ sang nội dung khác.
- **Dùng khóa ký trong runner:** tăng nguy cơ private key bị lấy cắp.
- **Không tách build và signing:** mã build không tin cậy có thể sử dụng quyền ký.
- **Không kiểm tra builder identity:** workflow tự khai báo tên builder không đủ tin cậy.
- **Không cập nhật trust policy sau sự cố:** signer bị thu hồi vẫn có thể được chấp nhận.
- **Không lưu evidence cùng release:** khó điều tra và chứng minh nguồn gốc sau này.

## 22. Tiêu chí hoàn thành một vòng xác minh hash, chữ ký và provenance

Một artifact có thể được xem là đủ bằng chứng để đi tiếp khi:

1. Artifact được định danh bằng digest trên đúng nội dung sẽ publish/deploy.
2. Thuật toán hash đáp ứng chính sách hiện hành.
3. Digest tham chiếu đến từ nguồn hoặc statement được xác thực độc lập.
4. Chữ ký được xác minh trên đúng artifact hoặc attestation payload.
5. Signer identity, issuer và quyền ký nằm trong allowlist.
6. Provenance subject khớp digest của artifact.
7. Source repository, commit, workflow và builder đáp ứng policy.
8. Materials/toolchain quan trọng được ghi nhận đủ cho mức rủi ro.
9. SBOM và provenance được liên kết bằng digest nếu policy yêu cầu.
10. Artifact được publish/promote/deploy theo digest bất biến.
11. Security gate kiểm tra evidence tại đúng điểm ra quyết định.
12. Có quy trình thu hồi signer, builder và artifact.
13. Audit liên kết deployment với run, commit, digest, signer và policy version.
14. Kiểm thử âm chứng minh artifact hoặc evidence ngoài phạm vi bị từ chối.

Nếu thiếu một loại bằng chứng, cần nêu rõ câu hỏi nào chưa được trả lời và quyết định có thể đưa ra ở mức nào. Không coi hash, chữ ký hoặc provenance riêng lẻ là bằng chứng toàn diện cho chuỗi cung ứng.

## 23. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ thiết kế hash, chữ ký và provenance:

- **NIST FIPS 180-4, Secure Hash Standard:** tiêu chuẩn các hàm băm SHA.
- **NIST FIPS 186-5, Digital Signature Standard:** thuật toán và yêu cầu chữ ký số.
- **RFC 8032, Edwards-Curve Digital Signature Algorithm (EdDSA):** chữ ký EdDSA.
- **RFC 7515, JSON Web Signature (JWS):** biểu diễn chữ ký trên nội dung JSON/web.
- **in-toto Attestation Framework:** statement và attestation cho chuỗi cung ứng phần mềm.
- **SLSA Provenance:** mô tả nguồn và quy trình tạo artifact theo mức bảo đảm.
- **Sigstore documentation:** ký artifact và xác minh danh tính ký trong quy trình phần mềm.
- **DSSE (Dead Simple Signing Envelope):** định dạng envelope để ký payload có kiểu.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** thực hành phát triển và bảo vệ quy trình build.
- **NIST SP 800-161 Rev. 1:** quản lý rủi ro an ninh mạng trong chuỗi cung ứng.

Tên trường, schema và lệnh xác minh phụ thuộc công cụ và phiên bản đang dùng. Hãy kiểm tra tài liệu hiện hành, xác minh trust root độc lập và thực thi policy dựa trên digest, signer identity cùng provenance. Mục tiêu là chứng minh artifact đang được phát hành chính là artifact đã được tạo bởi builder và source được phép, theo quy trình có thể kiểm toán.
