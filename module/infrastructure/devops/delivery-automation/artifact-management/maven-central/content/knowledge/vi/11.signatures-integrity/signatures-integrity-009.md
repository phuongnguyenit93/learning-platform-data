# Hiểu giới hạn của chữ ký: không tự chứng minh thư viện an toàn hoặc không có lỗi

Một file JAR có chữ ký OpenPGP hợp lệ vẫn có thể chứa mã độc, lỗ hổng bảo mật hoặc lỗi logic. Chữ ký chỉ cho biết những byte đang kiểm tra khớp với dữ liệu đã được ký bằng khóa riêng tương ứng; để kết luận khóa đó thuộc đúng nhà phát hành, người tiêu thụ còn phải xác minh danh tính của khóa. Ngay cả khi danh tính đúng, chữ ký cũng không chứng minh mã nguồn sạch, build đáng tin cậy hay thư viện phù hợp với ứng dụng.

Trong chương **Ký và toàn vẹn** của module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL`, mục tiêu là hiểu đúng điều chữ ký và checksum có thể xác nhận, giới hạn của chúng, và những kiểm soát bổ sung cần có trong quy trình xuất bản thư viện JVM. Đây là nền tảng để tránh biến thông báo “Good signature” thành một kết luận an toàn quá mức.

## 1. Chữ ký số xác nhận điều gì?

Với chữ ký OpenPGP, người phát hành dùng **khóa riêng** để tạo chữ ký cho một tệp. Người tiêu thụ dùng khóa công khai tương ứng để kiểm tra chữ ký. Maven Central thường phân phối chữ ký tách rời có phần mở rộng `.asc` cạnh tệp gốc.

Ví dụ bộ artifact:

```text
retry-client-1.6.0.pom
retry-client-1.6.0.pom.asc
retry-client-1.6.0.jar
retry-client-1.6.0.jar.asc
retry-client-1.6.0-sources.jar
retry-client-1.6.0-sources.jar.asc
retry-client-1.6.0-javadoc.jar
retry-client-1.6.0-javadoc.jar.asc
```

Tệp `.asc` không chứa một bản sao của JAR; nó chứa dữ liệu chữ ký dùng để kiểm tra đúng tệp đã ký. Nếu một byte của JAR thay đổi sau khi ký, phép xác minh phải thất bại. Nếu tệp được ký lại bằng một khóa khác, người tiêu thụ phải kiểm tra khóa mới có thuộc đúng nhà phát hành hay không.

Một chữ ký hợp lệ mang lại bằng chứng về hai điểm:

1. **Toàn vẹn của nội dung đã ký:** dữ liệu đưa vào phép xác minh trùng khớp với dữ liệu mà chữ ký được tạo ra cho nó.
2. **Khả năng kiểm soát khóa ký:** chữ ký được tạo bằng khóa riêng tương ứng với khóa công khai dùng để xác minh, với điều kiện thuật toán và khóa còn hợp lệ.

Điểm thứ hai thường được diễn đạt là “artifact được ký bởi khóa X”. Muốn chuyển từ câu đó sang “artifact do nhóm Acme phát hành”, cần một bước khác: xác minh fingerprint của khóa X thực sự gắn với nhóm Acme.

## 2. Những điều chữ ký không tự chứng minh

| Câu hỏi | Chữ ký hợp lệ có trả lời được không? | Bằng chứng cần thêm |
| --- | --- | --- |
| Các byte của JAR có khớp với dữ liệu đã ký? | Có, nếu xác minh đúng chữ ký và đúng file. | Không cần thêm cho riêng kết luận toàn vẹn. |
| Khóa ký có phải khóa công khai được chỉ định? | Có. | Xác nhận fingerprint và trạng thái khóa. |
| Khóa đó có thật sự thuộc tổ chức/maintainer được nêu tên? | Không tự động. | Fingerprint lấy từ kênh độc lập đáng tin cậy và quy trình xác nhận danh tính. |
| JAR được build từ commit source được công bố? | Không. | Provenance, liên kết build, reproducible build hoặc quy trình tái tạo độc lập. |
| Source code không có mã độc? | Không. | Review, phân tích mã, kiểm tra dependency và quy trình bảo vệ source. |
| Thư viện không có lỗ hổng hoặc lỗi logic? | Không. | Test, phân tích bảo mật, fuzzing, đánh giá dependency và phản hồi vận hành. |
| CI/CD không bị xâm nhập? | Không. | Kiểm soát pipeline, runner, quyền, secret và log kiểm toán. |
| Dependency bắc cầu đều an toàn? | Không. | SBOM, kiểm tra lỗ hổng, nguồn gốc và chính sách dependency. |
| Artifact sẽ chạy đúng trong mọi môi trường? | Không. | Consumer tests, ma trận JDK/OS và kiểm tra tương thích. |

GnuPG nói rõ rằng chữ ký tốt không có nghĩa phần mềm đáng tin cậy, ổn định hoặc không có lỗi; nó cho biết nội dung nhận được khớp với thứ người ký đã ký. Đây là giới hạn cốt lõi cần ghi nhớ khi đọc kết quả xác minh. Tham khảo [GnuPG FAQ – xác minh file tải xuống](https://www.gnupg.org/faq/gnupg-faq.html#8.19).

## 3. Phân biệt chữ ký, checksum, TLS và namespace verification

Các cơ chế này giải quyết những câu hỏi khác nhau. Chúng bổ sung cho nhau chứ không thay thế nhau.

| Cơ chế | Cung cấp bằng chứng gì? | Không tự chứng minh gì? |
| --- | --- | --- |
| **Checksum** (SHA-256, SHA-512, MD5, SHA-1) | Giá trị digest để phát hiện nội dung tải về khác với nội dung dùng tính digest. | Không xác thực ai đã tạo checksum. Nếu attacker thay cả artifact và checksum ở cùng nguồn, phép so sánh vẫn có thể khớp. |
| **Chữ ký OpenPGP** | Khóa riêng tương ứng đã ký đúng nội dung; có thể kiểm tra byte có bị thay đổi sau khi ký. | Không chứng minh khóa thuộc đúng tổ chức nếu fingerprint chưa được xác minh; không đánh giá chất lượng phần mềm. |
| **HTTPS/TLS** | Bảo vệ kết nối tới máy chủ và xác thực endpoint theo chứng thư TLS trong phiên kết nối. | Không chứng minh nội dung được đăng lên server là an toàn hoặc được build từ source đáng tin. |
| **Namespace verification** | Publisher đã chứng minh quyền kiểm soát namespace theo quy trình Central. | Không chứng minh mọi artifact trong namespace không có lỗi hoặc mã độc. |
| **Build provenance/attestation** | Ghi lại source, builder, workflow, tham số và quan hệ giữa đầu vào với artifact theo định dạng được dùng. | Không tự bảo đảm builder hay source không bị xâm nhập; phải tin cậy và xác minh chuỗi phát sinh attestation. |
| **Reproducible build** | Một lần build độc lập với cùng đầu vào tạo ra output có thể so sánh byte-for-byte, nếu quy trình tái lập đúng. | Không chứng minh source đầu vào không độc hại hoặc output không có lỗi. |

Maven Central hiện yêu cầu các tệp triển khai được ký GPG/PGP và có file `.asc` tương ứng; các file checksum là ngoại lệ. Tài liệu requirements hiện hành cũng yêu cầu checksum `.md5` và `.sha1`, đồng thời hỗ trợ `.sha256` và `.sha512`. Đây là quy tắc bundle của repository, **không phải khuyến nghị dùng MD5/SHA-1 làm bằng chứng bảo mật**. Khi đánh giá nội dung, ưu tiên đối chiếu SHA-256/SHA-512 nếu được cung cấp và xác minh chữ ký bằng khóa đã tin cậy. Chính sách Central có thể thay đổi, vì vậy kiểm tra lại [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) khi cấu hình release.

Một checksum khớp chỉ cho biết hai bên tính trên cùng nội dung; một chữ ký hợp lệ còn ràng buộc nội dung với khóa ký. Nhưng cả hai đều cần nguồn tin cậy để có ý nghĩa trong mô hình đe dọa thực tế.

## 4. Vì sao phải xác minh fingerprint của khóa công khai?

Một chữ ký có thể hợp lệ về mặt mật mã nhưng khóa công khai được tải về có thể không phải khóa của nhà phát hành mà người dùng mong đợi. Tên hiển thị, email trong User ID hoặc kết quả tìm kiếm keyserver không đủ để chứng minh danh tính; bất kỳ ai cũng có thể tạo khóa chứa tên/email giống một tổ chức khác.

Quy trình xác minh nên gồm:

1. Lấy fingerprint đầy đủ của khóa từ một kênh độc lập, ví dụ trang bảo mật chính thức của dự án, tài liệu release đã được xác thực, hoặc kênh liên lạc đã thiết lập trước.
2. Tải khóa công khai từ nguồn phân phối/keyserver mà dự án công bố.
3. Hiển thị fingerprint trên máy của mình và so sánh **toàn bộ fingerprint**, không chỉ 8 hoặc 16 ký tự cuối.
4. Xác nhận khóa chưa hết hạn, chưa bị thu hồi và đúng mục đích ký.
5. Ghi nhận fingerprint đã xác minh vào quy trình quản lý trust của tổ chức.

Ví dụ hiển thị fingerprint:

```bash
gpg --show-keys --with-fingerprint maintainer-public.asc
```

Hoặc nếu khóa đã có trong keyring:

```bash
gpg --fingerprint FULL_FINGERPRINT
gpg --list-keys --with-subkey-fingerprint FULL_FINGERPRINT
```

Không lấy một khóa ngẫu nhiên từ keyserver rồi tự động tin cậy chỉ vì User ID ghi `release@example.org`. Keyserver giúp phân phối khóa công khai; nó không phải cơ quan xác nhận danh tính. GnuPG khuyến nghị lấy certificate từ nguồn tin cậy và so sánh fingerprint với giá trị được chủ sở hữu công bố qua kênh đáng tin cậy. Tham khảo [GnuPG FAQ – validate certificates](https://www.gnupg.org/faq/gnupg-faq.html#8.12).

### “Good signature” và “trusted key” là hai kết luận khác nhau

Thông báo `Good signature` cho biết chữ ký kiểm tra được với khóa đang có. Nếu GnuPG cũng cảnh báo khóa chưa được chứng nhận hoặc chưa được tin cậy, người dùng chưa có đủ cơ sở kết luận khóa đó thuộc người phát hành mà họ kỳ vọng.

Một kết quả cần đọc đủ các thông tin:

- Chữ ký hợp lệ hay không.
- Fingerprint hoặc key ID nào đã tạo chữ ký.
- Khóa còn hiệu lực, có bị revoke hoặc hết hạn không.
- Fingerprint đó có khớp giá trị đã xác minh ngoài kênh phân phối artifact không.

Không bỏ qua cảnh báo trust chỉ vì dòng `Good signature` xuất hiện.

## 5. Xác minh chữ ký tách rời cho artifact Maven

Với artifact `retry-client-1.6.0.jar`, lệnh xác minh rõ ràng là:

```bash
gpg --verify retry-client-1.6.0.jar.asc retry-client-1.6.0.jar
```

Truyền cả hai tên file giúp xác định chính xác chữ ký và dữ liệu được kiểm tra. Không dựa vào cách GPG tự suy đoán tên file khi chỉ truyền một đối số.

Thực hiện tương tự với POM và các artifact đính kèm:

```bash
gpg --verify retry-client-1.6.0.pom.asc retry-client-1.6.0.pom
gpg --verify retry-client-1.6.0-sources.jar.asc retry-client-1.6.0-sources.jar
gpg --verify retry-client-1.6.0-javadoc.jar.asc retry-client-1.6.0-javadoc.jar
```

Nếu bundle có nhiều artifact khác (ví dụ shaded JAR, ZIP hoặc module metadata được triển khai như một tệp), phải xác định chính sách ký áp dụng và kiểm tra chữ ký cho từng file cần ký. Không xác minh chữ ký của JAR chính rồi suy ra POM, sources và Javadoc cũng hợp lệ.

Khi cần so sánh checksum SHA-256 trên Linux/macOS:

```bash
sha256sum retry-client-1.6.0.jar
```

Trên Windows PowerShell:

```powershell
Get-FileHash .\retry-client-1.6.0.jar -Algorithm SHA256
```

So sánh kết quả với SHA-256 được công bố qua nguồn tin cậy. Nếu chỉ tải artifact và checksum từ cùng một endpoint không xác thực độc lập, checksum không ngăn được kịch bản endpoint bị thay thế cả hai tệp.

### Cách diễn giải kết quả

| Kết quả xác minh | Ý nghĩa và hành động |
| --- | --- |
| Good signature, fingerprint đã được xác minh, khóa hợp lệ | Nội dung khớp chữ ký của khóa mà tổ chức đã gắn với publisher. Tiếp tục kiểm tra provenance, source và chất lượng phần mềm. |
| Good signature, nhưng fingerprint chưa được xác minh | Chỉ biết chữ ký hợp lệ với khóa đang có. Chưa đủ cơ sở tin danh tính publisher. |
| BAD signature hoặc verification failed | Nội dung không khớp chữ ký, chữ ký sai file hoặc dữ liệu bị thay đổi. Dừng tiêu thụ và điều tra. |
| No public key | Chưa có khóa công khai để xác minh. Lấy khóa từ nguồn tin cậy rồi kiểm tra fingerprint; không bỏ qua xác minh. |
| Key expired/revoked | Cần đánh giá trạng thái khóa, thời điểm ký, thông tin thu hồi và chính sách trust. Không tự động coi artifact cũ an toàn hoặc độc hại chỉ từ một dòng trạng thái. |
| Signature file missing | Bundle không đáp ứng yêu cầu ký tương ứng của Central hoặc thiếu tệp; kiểm tra lại bộ phát hành. |

## 6. Chữ ký không chứng minh source code hoặc build pipeline đáng tin

Hãy xem xét đường đi của một artifact:

```mermaid
flowchart LR
    A[Source repository] --> B[Build dependencies]
    B --> C[CI runner và build scripts]
    C --> D[Binary artifact]
    D --> E[Signing key / signing service]
    E --> F[Artifact + .asc]
    F --> G[Repository và consumer]
```

Chữ ký gắn ở bước E với byte của artifact tại bước D. Nó không tự kiểm tra các bước A, B hoặc C.

Một số tình huống:

- **Source bị chèn mã độc:** maintainer có quyền hợp lệ merge thay đổi độc hại; pipeline build và ký đúng nội dung đó. Chữ ký vẫn hợp lệ.
- **Dependency bị xâm nhập:** build tải một dependency độc hại nhưng có version hợp lệ; JAR cuối cùng được ký bình thường.
- **CI runner bị chiếm quyền:** attacker sửa output trước khi bước ký chạy. Signing job ký binary đã bị thay đổi.
- **Signing key bị đánh cắp:** attacker tạo artifact mới và chữ ký hợp lệ bằng khóa riêng bị lộ.
- **Build script bị thay đổi:** script có thể thêm lớp, resource hoặc mã tải payload vào artifact sau khi test.
- **Artifact bị thay đổi sau ký:** chữ ký của bản cũ sẽ không còn xác minh với byte mới; nếu attacker thay cả file `.asc`, người dùng còn phải dựa vào fingerprint tin cậy để phát hiện khóa ký không đúng.

Do đó, chữ ký có giá trị nhất khi khóa ký được bảo vệ, bước ký gắn với build đã được kiểm soát và consumer có cách liên hệ artifact với source/revision đã duyệt.

## 7. Các kiểm soát bổ sung để tăng độ tin cậy

Không có một phép kiểm tra đơn lẻ chứng minh phần mềm an toàn. Nên xây dựng nhiều lớp kiểm soát độc lập:

| Kiểm soát | Câu hỏi được hỗ trợ | Giới hạn |
| --- | --- | --- |
| Code review và branch protection | Thay đổi source có được người có trách nhiệm xem xét không? | Reviewer vẫn có thể bỏ sót lỗi hoặc mã độc. |
| Unit/integration/compatibility tests | Hành vi đã định có chạy đúng trong các trường hợp được kiểm tra không? | Test chỉ bao phủ những tình huống được thiết kế. |
| Static analysis và security scanning | Có pattern lỗi hoặc điểm yếu đã biết trong source/binary không? | Công cụ có false positive/negative và không hiểu hết ngữ cảnh. |
| Dependency/SCA scan | Dependency có lỗ hổng hoặc license/risk đã biết không? | Cơ sở dữ liệu có độ trễ; chưa phát hiện không có nghĩa không tồn tại lỗ hổng. |
| SBOM | Artifact khai báo gồm thành phần nào và version nào? | SBOM có thể thiếu, sai hoặc không được ràng buộc với đúng binary. |
| Build provenance/attestation | Artifact được tạo bởi workflow, source revision và builder nào? | Attestation chỉ đáng tin khi issuer, builder và chuỗi tạo attestation đáng tin. |
| Reproducible build | Build độc lập có tạo ra cùng binary không? | Không chứng minh source đầu vào không độc hại. |
| Artifact scanning và smoke test | Gói cuối có secret, file thừa hoặc lỗi runtime cơ bản không? | Không chứng minh mọi path hoặc mọi môi trường đều an toàn. |
| Chữ ký OpenPGP | Byte của artifact có khớp dữ liệu được ký bởi khóa đã xác minh không? | Không chứng minh chất lượng hoặc an toàn nội tại. |

### Provenance và reproducible build bổ sung gì?

**Provenance** ghi lại artifact được tạo từ source revision nào, bởi workflow/builder nào, với tham số và dependency đầu vào nào. Nó giúp điều tra nguồn gốc và phát hiện sự không nhất quán giữa commit dự kiến với build thực tế. Nhưng nếu hệ thống tạo provenance đã bị xâm nhập hoặc không được tin cậy, attestation cũng có thể ghi nhận thông tin sai.

**Reproducible build** cho phép một bên độc lập build lại cùng source và so sánh digest của output. Nếu kết quả giống nhau, đó là bằng chứng mạnh hơn về khả năng tái tạo artifact từ source và môi trường đã mô tả. Nhưng source có thể chứa hành vi độc hại có chủ đích; hai build độc lập vẫn tái tạo cùng mã độc.

Hai kiểm soát này trả lời câu hỏi khác với chữ ký: chữ ký ràng buộc file với khóa ký, provenance liên kết file với quy trình tạo, reproducible build kiểm tra khả năng tái tạo. Cần kết hợp chúng với review, test và phân tích bảo mật.

## 8. Bảo vệ khóa ký và tách quyền khỏi build thông thường

Khóa riêng là căn cứ để tạo chữ ký. Nếu khóa bị lộ, người khác có thể ký dữ liệu mà chữ ký vẫn kiểm tra hợp lệ với public key cũ. Một passphrase mạnh giúp bảo vệ khóa khi lưu trữ nhưng không ngăn được mọi trường hợp key bị lạm dụng khi đã được nạp vào một tiến trình hoặc runner bị xâm nhập.

Các thực hành nên có:

- Giữ primary private key ở nơi được kiểm soát; giới hạn số người có quyền sử dụng và quyền xuất khóa.
- Không commit private key, keyring bí mật, passphrase hoặc file export secret key vào Git.
- Cân nhắc signing subkey, hardware token/HSM hoặc signing service biệt lập theo chính sách tổ chức và khả năng tương thích của công cụ phát hành.
- Hạn chế job có thể gọi bước ký; tách test/build job với release signing job.
- Chỉ ký artifact sau khi source, dependency, test và bundle review đạt điều kiện.
- Bảo vệ runner, pin phiên bản action/plugin, giới hạn quyền token và không cho pull request không tin cậy truy cập signing secret.
- Ghi lại fingerprint, người/role ký, thời điểm, version và checksum trong hồ sơ release.
- Chuẩn bị revocation certificate và quy trình thay khóa; cập nhật public key ở nguồn phân phối đã công bố.

Không nên để mọi build nhánh hoặc mọi pull request đều có quyền truy cập khóa ký release. Nếu một workflow không tin cậy có thể gọi khóa riêng, chữ ký chỉ chứng minh workflow đó đã sử dụng khóa, không chứng minh artifact đã qua phê duyệt.

### Khi khóa hết hạn hoặc bị lộ

Khóa hết hạn và khóa bị xâm nhập là hai tình huống khác nhau. Khóa hết hạn có thể được gia hạn bởi chủ sở hữu theo quy trình OpenPGP nếu còn quyền kiểm soát khóa. Nếu khóa riêng bị lộ, cần thu hồi khóa hoặc signing subkey liên quan, công bố fingerprint mới qua kênh đáng tin cậy, thay secret trong CI và kiểm tra lịch sử các release/deployment bị ảnh hưởng.

Với một release đã công bố, chữ ký cũ vẫn là dữ liệu lịch sử; trạng thái thu hồi khiến người tiêu thụ phải đánh giá lại mức tin cậy đối với khóa và thời điểm ký. Timestamp trong chữ ký OpenPGP do hệ thống ký ghi không tương đương dấu thời gian độc lập từ một timestamp authority. Khi không xác định được thời điểm khóa bị xâm nhập, không nên tự suy đoán rằng mọi chữ ký cũ đều an toàn.

Maven Central không cho phép thay nội dung một release đã công bố theo cách ghi đè thông thường. Nếu cần sửa artifact bị lỗi hoặc nghi bị xâm phạm, phát hành version mới theo quy trình phù hợp, thông báo rõ version bị ảnh hưởng và hướng dẫn người dùng nâng cấp. Không ký lại một file khác rồi phát hành dưới cùng tọa độ/version như thể nội dung không đổi.

## 9. Chữ ký trong bundle Maven Central

Theo tài liệu requirements hiện hành của Sonatype, mọi file triển khai (ví dụ POM, JAR, sources JAR, Javadoc JAR) cần có chữ ký GPG/PGP riêng với đuôi `.asc`. Các file chữ ký `.asc` không cần checksum, và các file checksum không cần chữ ký. Tài liệu Maven Central cũng yêu cầu checksum `.md5` và `.sha1`, đồng thời chấp nhận thêm `.sha256` và `.sha512`.

Ví dụ:

```text
retry-client-1.6.0.pom
retry-client-1.6.0.pom.asc
retry-client-1.6.0.pom.md5
retry-client-1.6.0.pom.sha1
retry-client-1.6.0.pom.sha256

retry-client-1.6.0.jar
retry-client-1.6.0.jar.asc
retry-client-1.6.0.jar.md5
retry-client-1.6.0.jar.sha1
retry-client-1.6.0.jar.sha256

retry-client-1.6.0-sources.jar
retry-client-1.6.0-sources.jar.asc

retry-client-1.6.0-javadoc.jar
retry-client-1.6.0-javadoc.jar.asc
```

Đây là cấu trúc minh họa; các checksum của sources/Javadoc và SHA-512 có thể được thêm theo chính sách bundle. Không được giả định plugin xuất bản tự tạo đầy đủ chữ ký: tài liệu `central-publishing-maven-plugin` nêu rõ plugin hỗ trợ tạo checksum nhưng các prerequisite như GPG signature cần được cấu hình riêng.

Xem tài liệu [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) và [Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/) để kiểm tra quy tắc và cấu hình mới nhất.

## 10. Kiểm chứng phát hành theo nhiều lớp

Một quy trình consumer/release có thể tách thành các bước:

```mermaid
flowchart TD
    A[Tải artifact và metadata] --> B[So sánh checksum mạnh nếu có]
    B --> C[Nhận public key từ nguồn tin cậy]
    C --> D[So sánh fingerprint đã xác minh]
    D --> E[Kiểm tra trạng thái khóa]
    E --> F[Xác minh từng chữ ký .asc]
    F --> G[Đối chiếu provenance và source revision]
    G --> H[Kiểm tra SBOM và dependency]
    H --> I[Chạy test và policy bảo mật]
    I --> J[Đánh giá tương thích trong ứng dụng tiêu thụ]
```

Trình tự trên không biến chữ ký thành chứng nhận an toàn; nó giúp không dừng lại ở một phép xác minh duy nhất. Với một release quan trọng, lưu bằng chứng đủ để người khác có thể lặp lại việc kiểm tra:

- GAV và URL nguồn tải.
- SHA-256/SHA-512 đã tính từ file nhận được.
- Fingerprint public key đã xác minh và nguồn dùng để xác nhận fingerprint.
- Kết quả xác minh từng file và trạng thái key.
- Source commit, build workflow/run ID, provenance và SBOM nếu có.
- Test, scanner, code review và quyết định chấp nhận rủi ro.
- Người chịu trách nhiệm và thời điểm kiểm chứng.

## 11. Bài thực hành: chữ ký hợp lệ nhưng artifact có lỗi

Một nhóm phát hành `com.acme:payment-client:3.1.0`. Consumer tải được các tệp:

```text
payment-client-3.1.0.jar
payment-client-3.1.0.jar.asc
payment-client-3.1.0.pom
payment-client-3.1.0.pom.asc
```

GPG trả về `Good signature` cho JAR. Fingerprint được so sánh với fingerprint trên trang bảo mật chính thức của dự án và khớp. Tuy nhiên, một cuộc rà soát sau phát hành phát hiện:

- JAR chứa một endpoint staging bị hard-code.
- Dependency runtime có một CVE đã được công bố.
- CI runner release đã dùng một dependency cache không được kiểm soát.
- Test của dự án chỉ chạy unit test, chưa có consumer smoke test.

**Câu hỏi:**

1. Những điều gì đã được xác minh bởi chữ ký hợp lệ và fingerprint khớp?
2. Chữ ký có chứng minh endpoint staging và dependency runtime an toàn không?
3. Việc CI dùng dependency cache không kiểm soát ảnh hưởng thế nào đến độ tin cậy của build?
4. Những bằng chứng nào cần thu thập để điều tra?
5. Nếu cần sửa nội dung JAR đã phát hành, nhóm nên làm gì?

**Hướng giải:**

1. Có bằng chứng JAR khớp với nội dung được ký bởi khóa có fingerprint đã gắn với dự án qua kênh tin cậy. Điều đó hỗ trợ xác nhận nguồn ký và toàn vẹn byte theo khóa.
2. Không. Chữ ký không đánh giá endpoint, lỗ hổng dependency hoặc tính phù hợp của cấu hình.
3. Cache không kiểm soát có thể đưa dependency ngoài dự kiến vào build. Chữ ký chỉ ràng buộc binary cuối với khóa, không chứng minh dependency được lấy từ nguồn mong muốn.
4. Thu thập source commit, dependency tree/SBOM, digest các dependency, build log, runner image, workflow revision, cache provenance, kết quả test và deployment history.
5. Sửa source/configuration, cập nhật dependency, chạy kiểm tra và phát hành version mới. Không ghi đè release `3.1.0`; thông báo rõ vấn đề và version cần nâng cấp.

Tình huống này cho thấy một chữ ký có thể hoàn toàn hợp lệ trong khi phần mềm vẫn có lỗi hoặc rủi ro bảo mật. Kết luận đúng là “binary này khớp với binary được ký bởi khóa đã xác minh”, không phải “binary này an toàn”.

## 12. Tiêu chí chấp nhận chữ ký và toàn vẹn

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Chữ ký cho từng tệp | Mỗi file cần ký trong bundle có `.asc` tương ứng; không suy từ chữ ký JAR chính sang các file khác. |
| Checksum | Có checksum theo yêu cầu Central; ưu tiên SHA-256/SHA-512 cho đối chiếu bảo mật khi được cung cấp. |
| Public key | Lấy từ nguồn đã công bố và fingerprint được xác minh độc lập. |
| Trạng thái key | Kiểm tra thời hạn, thu hồi và key/subkey thực tế tạo chữ ký. |
| Nội dung ký | Xác minh đúng file, đúng chữ ký, đúng GAV và version. |
| Signing key protection | Private key và passphrase không nằm trong source repo, artifact hoặc log; quyền ký bị giới hạn. |
| Build provenance | Ghi source revision, workflow/builder và tham số build; có thể tái lập/đối chiếu khi cần. |
| Chất lượng phần mềm | Có review, test, SCA/SAST và kiểm tra runtime phù hợp với mức rủi ro. |
| Dependency | Có dependency inventory/SBOM và quy trình xử lý lỗ hổng. |
| Consumer validation | Dự án độc lập tải đúng artifact và kiểm tra API/runtime trên môi trường mục tiêu. |
| Incident readiness | Có quy trình revoke/rotate key, thông báo người dùng và phát hành version sửa lỗi. |
| Release evidence | Lưu fingerprint, checksum, chữ ký, provenance, kết quả kiểm tra và người phê duyệt. |

Chữ ký OpenPGP là một lớp quan trọng để bảo vệ nguồn gốc theo khóa và phát hiện thay đổi byte sau khi ký. Nhưng mức tin cậy thực tế phụ thuộc vào việc khóa thuộc ai, được bảo vệ ra sao và artifact được tạo như thế nào. Để đánh giá một thư viện JVM, cần kết hợp xác minh chữ ký với kiểm soát source, build pipeline, dependency, provenance, test và quy trình xử lý lỗ hổng.

## Tài liệu chính thức

- [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) — yêu cầu checksum, chữ ký GPG/PGP và POM cho bundle Maven Central.
- [Sonatype – Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/) — tạo khóa, ký file, phân phối public key và xử lý khóa hết hạn.
- [Sonatype – Maven Publishing Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — cấu hình plugin và vai trò của checksum/signature trong bundle.
- [GnuPG FAQ – Verifying downloaded files](https://www.gnupg.org/faq/gnupg-faq.html#8.19) — cách lấy khóa từ nguồn tin cậy và giới hạn của thông báo Good signature.
- [GnuPG Manual – gpg](https://www.gnupg.org/documentation/manuals/gnupg24/gpg.1.html) — lệnh ký tách rời, xác minh chữ ký và fingerprint.
- [Apache Maven – Guide to uploading artifacts to the Central Repository](https://maven.apache.org/repository/guide-central-repository-upload.html) — yêu cầu PGP signature và quy tắc release bất biến.
