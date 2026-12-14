# Tính toàn vẹn khác với sự an toàn của nội dung phần mềm

Trong pipeline CI/CD, digest, chữ ký số và provenance giúp chứng minh artifact có đúng là dữ liệu đã được tạo, lưu hoặc phê duyệt ở một bước trước hay không. Đây là các kiểm soát quan trọng để ngăn thay thế artifact, giả mạo nguồn và làm sai lệch chuỗi phát hành. Tuy nhiên, một artifact có chữ ký hợp lệ và không bị thay đổi vẫn có thể chứa lỗ hổng, mã độc, cấu hình không an toàn hoặc hành vi vượt quá mục đích sử dụng.

Tính toàn vẹn (integrity) trả lời câu hỏi nội dung có bị thay đổi so với một giá trị tham chiếu đáng tin cậy hay không. Sự an toàn (security) đánh giá nội dung và hành vi đó có gây rủi ro hay vi phạm chính sách hay không. Nguồn gốc (provenance) cung cấp bằng chứng về cách artifact được tạo ra, từ source revision, workflow và builder nào. Ba khái niệm bổ sung cho nhau nhưng không thể thay thế nhau.

Với `DEVSECOPS_PIPELINE_SECURITY`, cần kết hợp kiểm chứng digest, chữ ký và provenance với kiểm tra mã nguồn, dependency, secret, cấu hình, kiểm thử, phân tích lỗ hổng và security gate. Chỉ phát hành artifact khi cả bằng chứng về nguồn/tính toàn vẹn lẫn các kiểm tra an toàn theo chính sách đều đạt.

## 1. Phân biệt ba câu hỏi: có bị đổi, do ai tạo và có an toàn không

Khi nhận một artifact, pipeline cần trả lời ít nhất ba câu hỏi độc lập:

1. **Tính toàn vẹn:** các byte hiện tại có khớp với digest hoặc nội dung đã được xác định trước đó không?
2. **Tính xác thực và nguồn gốc:** ai hoặc workload nào đã tạo/ký artifact, từ source revision và quy trình build nào?
3. **Sự an toàn:** mã, dependency, cấu hình và hành vi của artifact có đáp ứng yêu cầu bảo mật và chính sách phát hành không?

Ví dụ, một container image có digest trùng với digest trong release manifest. Điều đó cho thấy image được tải về khớp với nội dung được manifest tham chiếu, nếu manifest đến từ nguồn tin cậy. Nếu manifest được ký bởi release signer đã được xác minh, ta có thêm bằng chứng về bên phê duyệt hoặc phát hành. Nếu provenance cho biết image được build từ commit và workflow cụ thể, ta có thể truy nguyên quá trình tạo. Nhưng image vẫn có thể chứa một thư viện dễ bị khai thác hoặc mã độc đã có sẵn trong source. Các bước xác minh không tự động phát hiện hay loại bỏ những vấn đề đó.

| Khái niệm | Điều được chứng minh | Điều không tự chứng minh |
|---|---|---|
| Digest/hash | Nội dung khớp với digest tham chiếu | Digest thuộc về nguồn đáng tin hoặc nội dung an toàn |
| Chữ ký số | Nội dung hoặc metadata được ký bởi khóa/danh tính tương ứng và chưa bị thay đổi kể từ khi ký, theo cơ chế xác minh | Người ký không bị xâm nhập, quy trình ký đúng hoặc nội dung không có lỗ hổng |
| Provenance/attestation | Các claim về nguồn, builder và quy trình tạo artifact có chữ ký/nguồn xác thực phù hợp | Build process không bị xâm nhập hoặc source an toàn |
| Security scan/test | Các kiểm tra cụ thể đã chạy và kết quả trong phạm vi công cụ | Không tồn tại lỗi chưa được công cụ phát hiện hoặc hành vi độc hại khác |
| Policy gate | Artifact đáp ứng tập quy tắc và dữ liệu được đánh giá tại thời điểm kiểm tra | Artifact sẽ an toàn trong mọi môi trường và mọi thời điểm sau đó |

Không nên dùng từ “verified” mà không nói rõ đã xác minh điều gì. Một trạng thái “signature verified” khác với “security approved”. Báo cáo và UI pipeline cần giữ riêng các kết quả để người review không hiểu nhầm.

## 2. Tính toàn vẹn chỉ có ý nghĩa khi giá trị tham chiếu đáng tin

Hash function như SHA-256 tạo digest từ nội dung. Nếu chỉ một byte thay đổi, digest đầu ra thường thay đổi đáng kể. Digest hữu ích để phát hiện lỗi truyền tải, thay thế file hoặc nội dung không khớp với bản đã công bố.

Tuy nhiên, digest không chứa thông tin về nguồn. Nếu kẻ tấn công có thể thay cả artifact lẫn file chứa digest, họ có thể tạo một cặp mới khớp nhau. Vì vậy, pipeline cần lấy digest từ một kênh đáng tin cậy: metadata được ký, registry bất biến, release manifest đã xác minh hoặc attestation được ràng buộc với producer tin cậy.

Ví dụ kiểm tra digest:

```sh
# Ví dụ minh họa: file manifest phải đến từ nguồn đã được xác thực.
sha256sum --check release-artifact.sha256
```

Lệnh trên chỉ kiểm tra file hiện tại khớp với digest ghi trong file checksum. Nếu cả artifact và `release-artifact.sha256` đều được tải từ một nguồn có thể bị thay đổi, kết quả thành công không chứng minh tính xác thực. Hãy xác minh chữ ký hoặc nguồn tin cậy của manifest trước, sau đó mới dùng digest trong manifest để kiểm tra artifact.

Với container image, nên tham chiếu theo digest thay vì tag mutable khi phê duyệt và triển khai. Tag như `latest` hoặc `stable` có thể được trỏ sang nội dung khác; digest cố định giúp consumer xác định chính xác nội dung. Dù vậy, digest cố định vẫn không chứng minh image an toàn.

## 3. Chữ ký số chứng minh điều gì

Chữ ký số liên kết nội dung được ký với một khóa hoặc danh tính ký. Khi xác minh, consumer kiểm tra chữ ký theo public key hoặc trust root đã cấu hình và xác nhận nội dung hiện tại tương ứng với nội dung đã ký. Điều này giúp phát hiện thay đổi sau ký và xác định danh tính ký theo mô hình tin cậy đã thiết lập.

Chữ ký chỉ có giá trị khi consumer tin đúng khóa/danh tính và hiểu chính xác đối tượng được ký. Một chữ ký hợp lệ có thể đến từ:

- Khóa hợp lệ nhưng bị đánh cắp.
- Tài khoản ký hợp lệ nhưng workflow bị sửa.
- Builder được tin cậy nhưng đã nhận source độc hại.
- Quy trình phát hành tự động ký mọi artifact mà không kiểm tra nội dung.
- Người có quyền ký đã phê duyệt nhầm artifact.

Do đó, xác minh chữ ký cần kiểm tra cả danh tính signer, issuer hoặc trust root, thời hạn/chính sách chứng thư nếu có, đối tượng được ký và ngữ cảnh phát hành. Không chỉ kiểm tra “có chữ ký” hoặc “chữ ký toán học hợp lệ”.

Chữ ký của artifact cũng khác chữ ký của provenance. Artifact signature xác thực nội dung artifact; provenance signature xác thực attestation mô tả cách artifact được tạo. Có thể cần xác minh cả hai để liên kết nội dung với quy trình tạo đáng tin.

## 4. Provenance mô tả quy trình tạo, không phải chứng nhận chất lượng

Provenance là tập metadata có cấu trúc về nguồn và quá trình tạo artifact. Tùy định dạng, nó có thể mô tả source repository, commit, builder identity, build invocation, tham số, dependency, thời điểm và subject digest. Attestation là bằng chứng được đóng gói và thường được ký để consumer xác minh các claim đó.

Provenance giúp trả lời:

- Artifact được tạo từ repository và revision nào?
- Workflow/build definition và builder nào đã thực thi?
- Các tham số hoặc dependency đầu vào quan trọng là gì?
- Artifact đầu ra có digest nào?
- Attestation do danh tính nào phát hành?
- Các yêu cầu về build isolation hoặc quy trình đã được đáp ứng đến mức nào?

Provenance không tự chứng minh source không có lỗ hổng, dependency không độc hại hoặc builder không bị xâm nhập. Nếu builder bị kiểm soát, nó có thể tạo provenance có chữ ký nhưng khai báo sai hoặc phản ánh một quy trình không đáng tin. Nếu source revision chứa mã độc, provenance chính xác chỉ giúp truy nguyên mã độc đến source đó.

Các định dạng như in-toto Statement và SLSA provenance cung cấp cấu trúc để biểu diễn subject, predicate và thông tin build. Khi áp dụng, cần kiểm tra schema/version, signer identity, builder identity, source reference và policy yêu cầu. Không chấp nhận một attestation chỉ vì nó hợp lệ về cú pháp.

## 5. Ví dụ: artifact nguyên vẹn nhưng vẫn không an toàn

Giả sử workflow release build một container image từ commit đã được merge. Image được ký bằng khóa phát hành hợp lệ và có provenance trỏ đến repository, commit cùng workflow đúng. Sau đó, một scanner phát hiện dependency runtime trong image có lỗ hổng nghiêm trọng.

Trong trường hợp này:

- Digest có thể hoàn toàn chính xác.
- Chữ ký có thể hợp lệ.
- Provenance có thể phản ánh đúng quy trình build.
- Nội dung vẫn không đạt security policy và không nên triển khai.

Không có mâu thuẫn giữa các kết quả. Các kiểm soát integrity/provenance đã chứng minh artifact đúng là artifact được tạo theo quy trình khai báo; scanner phát hiện nội dung không đáp ứng tiêu chuẩn an toàn. Release gate phải từ chối hoặc yêu cầu xử lý ngoại lệ theo policy.

Một ví dụ khác: dependency bị chiếm quyền upstream và phát hành phiên bản độc hại. Package được tải đúng từ registry, checksum khớp lockfile và build provenance cho biết workflow đã dùng phiên bản đó. Toàn bộ chuỗi có thể nguyên vẹn nhưng dependency đầu vào đã độc hại. Việc xác minh nguồn gốc giúp xác định nguồn và phiên bản bị ảnh hưởng, còn kiểm soát dependency, review và phát hiện hành vi độc hại mới xử lý rủi ro nội dung.

## 6. Ví dụ: artifact an toàn ở thời điểm build nhưng bị thay sau đó

Một build có thể vượt qua unit test, SCA, secret scan và policy gate. Artifact được ký và lưu trong registry. Nếu quyền ghi registry quá rộng hoặc tag có thể bị ghi đè, một actor khác có thể thay artifact sau khi kiểm tra. Nội dung thay thế có thể không có cùng digest hoặc provenance.

Trong trường hợp này, nội dung ban đầu có thể đã an toàn theo các kiểm tra được thực hiện, nhưng chuỗi phân phối đã mất tính toàn vẹn. Consumer cần:

- Xác minh digest từ metadata phát hành tin cậy.
- Xác minh chữ ký của đúng artifact.
- Xác minh provenance và producer identity.
- Dùng digest bất biến khi triển khai, không chỉ dùng tag.
- Kiểm soát quyền ghi/xóa/ghi đè registry và audit các thay đổi.

Đây là lý do integrity và security cần được kết hợp. Security scan không ngăn artifact bị thay sau scan; chữ ký không làm mã ban đầu an toàn hơn. Mỗi lớp giải quyết một kiểu rủi ro riêng.

## 7. Nguồn đáng tin không đồng nghĩa nội dung đáng tin tuyệt đối

Một repository chính thức, registry nội bộ hoặc builder được quản trị tốt có thể là nguồn đáng tin hơn nguồn tùy ý. Tuy nhiên, “nguồn đáng tin” luôn có phạm vi và điều kiện. Repository chính thức có thể nhận pull request chưa review; tài khoản maintainer có thể bị chiếm; registry nội bộ có thể bị ghi nhầm; builder có thể có lỗ hổng.

Khi đánh giá nguồn, cần xem:

- Danh tính repository/project và quyền thay đổi source.
- Branch protection, review requirement và kiểm soát workflow.
- Danh tính người hoặc workload tạo release.
- Quyền ghi registry và khả năng immutable tag/digest.
- Bảo vệ builder, runner và signing service.
- Cơ chế review dependency, update bot và package source.
- Audit log và khả năng truy nguyên thay đổi.

Nguồn tin cậy làm tăng mức tin cậy của bằng chứng nhưng không loại bỏ nhu cầu phân tích nội dung. Mã từ repository chính thức vẫn cần review, test, scan và policy gate như các mã khác.

## 8. Tách kiểm tra nguồn gốc khỏi kiểm tra nội dung

Một pipeline tốt có các nhóm kiểm tra riêng và liên kết kết quả theo cùng artifact digest:

| Nhóm kiểm tra | Ví dụ | Câu hỏi được trả lời |
|---|---|---|
| Source integrity | Commit SHA, protected ref, signed commit/tag khi policy yêu cầu | Source revision có đúng với revision được phê duyệt không? |
| Build provenance | Builder identity, workflow revision, source URI, invocation | Artifact được tạo từ nguồn và quy trình nào? |
| Artifact integrity | Digest, chữ ký, registry immutability | Artifact tải về có đúng nội dung đã phát hành không? |
| Code security | SAST, review, test, secret scan | Source có vấn đề bảo mật đã biết trong phạm vi công cụ không? |
| Dependency security | SCA, advisory matching, SBOM | Thành phần nào được dùng và có rủi ro nào được phát hiện? |
| Artifact security | Container/package scan, malware scan, configuration checks | Nội dung đóng gói có đáp ứng policy không? |
| Runtime/deployment security | Admission policy, runtime configuration, environment control | Artifact có được triển khai vào môi trường phù hợp với policy không? |

Không gộp các nhóm thành một dấu tick duy nhất nếu hệ thống không lưu được bằng chứng chi tiết. Release decision có thể là tổng hợp, nhưng báo cáo cần giữ trạng thái, thời điểm, công cụ, policy version và lý do của từng nhóm.

## 9. Mô hình pipeline: xác minh bằng chứng rồi đánh giá nội dung

Một luồng phát hành tham khảo:

```mermaid
flowchart TD
    A[Commit và workflow revision] --> B[Review, branch policy và source checks]
    B --> C[Build trong runner/builder cô lập]
    C --> D[Tạo artifact, digest, SBOM và provenance]
    D --> E[Ký artifact và attestation]
    E --> F[Consumer xác minh signer, digest và provenance]
    F --> G[Scan nội dung và đánh giá security policy]
    G --> H{Tất cả gate bắt buộc đạt?}
    H -- Không --> I[Chặn, điều tra hoặc xử lý ngoại lệ]
    H -- Có --> J[Phê duyệt release và promotion]
    J --> K[Deploy đúng digest đã xác minh]
    K --> L[Audit và giám sát sau triển khai]
```

Thứ tự cụ thể có thể thay đổi theo nền tảng. Một số scan chạy trước ký; một số attestation được tạo sau khi scan. Điều quan trọng là mỗi kết quả phải gắn với đúng subject digest và consumer phải kiểm tra bằng chứng trước khi sử dụng artifact. Nếu artifact bị rebuild hoặc thay đổi, các bằng chứng gắn với digest cũ không tự áp dụng cho digest mới.

## 10. Xác minh chữ ký đúng danh tính và đúng mục đích

Chữ ký chỉ đáng tin khi verifier biết signer nào được phép ký loại artifact nào. Một public key hợp lệ nhưng thuộc developer cá nhân không nhất thiết được phép ký production release. Một workload identity được phép ký artifact staging không tự động có quyền ký artifact production.

Policy xác minh nên ràng buộc:

- Trust root, certificate authority hoặc key identity được chấp nhận.
- Issuer và subject/workload identity của signer.
- Repository, workflow, ref hoặc environment nếu claim có sẵn và đáng tin.
- Loại artifact và registry/repository đích.
- Thời điểm ký và trạng thái thu hồi/rotation theo cơ chế được sử dụng.
- Digest của đúng artifact cần xác minh.
- Mục đích chữ ký: artifact, provenance, release manifest hay approval record.

Không chấp nhận bất kỳ chữ ký nào từ bất kỳ khóa nào chỉ vì chữ ký toán học hợp lệ. Không dùng cùng một khóa có quyền ký mọi loại artifact nếu có thể tách theo môi trường hoặc chức năng. Bảo vệ private key trong KMS/HSM hoặc signing service, và kiểm soát danh tính workload được phép yêu cầu ký.

## 11. Xác minh provenance theo policy, không chỉ kiểm tra chữ ký

Attestation có chữ ký hợp lệ vẫn cần kiểm tra claim. Consumer nên xác minh subject digest, source repository, source revision, builder identity, build type và các điều kiện policy bắt buộc. Nếu một attestation trỏ đến commit không được phê duyệt hoặc builder không nằm trong allowlist, từ chối dù chữ ký hợp lệ.

Một policy provenance có thể yêu cầu:

- Subject digest bằng digest artifact đang được tải.
- Source URI thuộc repository/project được phê duyệt.
- Commit/ref thuộc nhánh hoặc tag được bảo vệ.
- Builder identity thuộc pool hoặc service được quản trị.
- Workflow definition/revision nằm trong danh sách được phép.
- Build parameters không chứa tùy chọn làm giảm kiểm soát.
- Build diễn ra trong môi trường đáp ứng mức cách ly yêu cầu.
- Attestation được ký bởi identity phù hợp và không bị thay đổi.

Không phải mọi hệ thống đều phát hành đầy đủ claim này. Nếu thiếu claim quan trọng, hãy xác định cơ chế thay thế hoặc đánh dấu bằng chứng không đầy đủ; không tự suy ra từ tên artifact hay tag.

## 12. Kiểm tra nội dung an toàn theo nhiều lớp

Sau khi xác minh digest, chữ ký và provenance, pipeline vẫn cần kiểm tra nội dung. Các kiểm tra nên bao phủ source, dependency, artifact và cấu hình runtime.

Các lớp thường dùng:

- Code review và branch protection cho thay đổi source/workflow.
- SAST và kiểm tra lỗi coding security.
- Unit/integration test và test bảo mật phù hợp.
- Secret scanning trên source, history, build context và artifact.
- SCA cho dependency trực tiếp/bắc cầu, license và advisory.
- Container/package scanning trên filesystem, layer, metadata và binary.
- Malware hoặc suspicious behavior scanning theo mức rủi ro.
- Kiểm tra cấu hình IaC, Kubernetes manifest và deployment policy.
- SBOM, license obligations và provenance consistency.
- Runtime policy và giám sát sau triển khai.

Không có scanner nào chứng minh tuyệt đối phần mềm an toàn. Mỗi công cụ có phạm vi, false positive và false negative. Chính sách cần quy định mức kiểm tra bắt buộc, cách xử lý kết quả unknown, ngoại lệ có thời hạn và người chịu trách nhiệm.

## 13. Vì sao ký artifact độc hại vẫn có thể hợp lệ về mặt mật mã

Chữ ký số không hiểu ý nghĩa hay chất lượng mã. Nếu một signing service nhận yêu cầu ký từ workflow được xác thực và ký đúng bytes, chữ ký có thể hợp lệ dù bytes chứa mã độc. Ký là thao tác chứng thực nội dung theo danh tính; nó không phải hành động quét, review hoặc bảo đảm an toàn.

Một số tình huống:

- Maintainer hợp lệ merge mã có lỗ hổng.
- Dependency upstream phát hành package độc hại nhưng lockfile và digest vẫn khớp.
- Workflow release bị sửa để build từ source không được review.
- Signing credential bị lạm dụng bởi job có quyền ký quá rộng.
- Scanner bỏ sót một hành vi độc hại hoặc cấu hình nguy hiểm.

Vì vậy, signing policy nên được gọi sau các gate cần thiết và chỉ nhận yêu cầu từ job có danh tính, source revision, artifact digest và approval hợp lệ. Signing service có thể yêu cầu attestation hoặc policy decision làm điều kiện ký. Tuy nhiên, các điều kiện đó cũng cần được xác minh và bảo vệ; không chỉ dựa vào một biến `SCAN_PASSED=true` do job tự khai báo.

## 14. Không để kết quả scan bị tách khỏi artifact được scan

Một kết quả scan chỉ có ý nghĩa đối với nội dung cụ thể đã được kiểm tra. Nếu pipeline quét image tag `release`, rồi tag được cập nhật trước khi deploy, kết quả scan có thể không còn áp dụng. Tương tự, một report gắn với tên file nhưng không có digest có thể bị ghép nhầm với artifact khác.

Để tránh nhầm lẫn:

- Scan artifact sau khi tạo và ghi nhận digest đầu vào.
- Gắn kết quả scan với digest, tool version, database/feed timestamp và policy version.
- Không dùng tag mutable làm định danh duy nhất của đối tượng đã scan.
- Sau promotion/copy giữa registry, xác minh digest không đổi.
- Nếu transform, repackage hoặc rebuild artifact, tạo digest mới và chạy lại kiểm tra cần thiết.
- Release/deploy job xác minh digest trước khi dùng kết quả scan và approval.

Một artifact được nén lại có thể có digest khác dù file bên trong giống nhau; một container image được rebuild có thể thay layer hoặc metadata. Cần xác định policy đánh giá ở mức package, file tree hay image digest và lưu quan hệ giữa các đối tượng.

## 15. Bảo vệ quyết định policy và bằng chứng kiểm tra

Nếu job build có thể sửa report scan, thay policy hoặc tự ghi trạng thái pass, toàn bộ gate có thể bị vô hiệu. Policy, kết quả và quyết định cần được quản lý ở nơi có quyền ghi hạn chế.

Các biện pháp:

- Lưu policy trong repository được bảo vệ hoặc dịch vụ policy có kiểm soát thay đổi.
- Ghim phiên bản policy và scanner; ghi timestamp của dữ liệu advisory.
- Tạo report từ scanner/service đáng tin và lưu ngoài workspace có thể bị job sửa.
- Gắn report với digest, run ID, source revision và tool version.
- Chỉ cho release controller hoặc policy engine tổng hợp quyết định gate.
- Không chấp nhận biến môi trường hoặc artifact JSON do job tự tạo làm bằng chứng duy nhất.
- Ghi audit khi policy được sửa, finding được suppress hoặc ngoại lệ được phê duyệt.

Ngoại lệ cần nêu rõ finding, artifact/digest, môi trường, lý do, biện pháp giảm thiểu, approver và thời hạn. Ngoại lệ cho một digest không nên tự áp dụng cho artifact mới chỉ vì cùng tag hoặc version.

## 16. Ví dụ quyết định release khi chữ ký hợp lệ nhưng scan thất bại

Giả sử release controller nhận được image digest `sha256:...`, chữ ký từ signer được phê duyệt và provenance trỏ đến commit protected. SCA phát hiện một dependency runtime có advisory vượt ngưỡng policy.

Quyết định đúng là giữ artifact ở trạng thái không được phát hành/triển khai, dù kiểm tra chữ ký và provenance đều đạt. Nhóm phát triển cần nâng cấp hoặc áp dụng biện pháp giảm thiểu được policy chấp nhận, build artifact mới và chạy lại gate. Nếu tổ chức cho phép ngoại lệ, ngoại lệ phải có phạm vi và thời hạn cụ thể, được người có thẩm quyền phê duyệt.

Pseudocode:

```text
integrity = verify_digest(artifact, trusted_release_manifest)
signature = verify_artifact_signature(artifact, approved_signer_policy)
provenance = verify_provenance(artifact.digest, approved_builder_policy)
security = evaluate_content_scans(artifact.digest, current_security_policy)
approval = verify_release_approval(artifact.digest, target_environment)

if not integrity or not signature or not provenance:
    decision = REJECT
elif security == FAIL or security == UNKNOWN:
    decision = HOLD_FOR_REMEDIATION_OR_VALID_EXCEPTION
elif not approval:
    decision = HOLD_FOR_APPROVAL
else:
    decision = ELIGIBLE_FOR_DEPLOYMENT
```

Đây là logic minh họa. Chính sách thực tế cần định nghĩa cách xử lý scanner unavailable, finding có ngoại lệ, advisory mới và artifact được promote giữa môi trường. Điều quan trọng là chữ ký hợp lệ không được làm mất hiệu lực của security gate.

## 17. Ví dụ artifact không đổi nhưng signer không còn được tin cậy

Giả sử artifact có digest không đổi và chữ ký vẫn xác minh được bằng public key đã lưu. Sau đó tổ chức phát hiện private key tương ứng bị lộ. Chữ ký toán học vẫn có thể kiểm tra thành công, nhưng trust decision đã thay đổi: không thể mặc định chữ ký được tạo bởi chủ sở hữu hợp lệ.

Trong trường hợp này cần:

- Thu hồi hoặc vô hiệu hóa key/certificate/identity theo cơ chế hỗ trợ.
- Cập nhật trust policy để từ chối signer bị ảnh hưởng.
- Xác định khoảng thời gian khóa có thể đã bị lộ.
- Đánh giá artifact được ký trong khoảng thời gian đó và provenance liên quan.
- Tái ký artifact đã được xác minh bằng signer mới nếu policy yêu cầu.
- Kiểm tra verifier, registry và deployment controller đã nhận policy mới.

Ví dụ này cho thấy integrity và authenticity phụ thuộc cả dữ liệu lẫn trạng thái trust. Nội dung không đổi không có nghĩa chữ ký vẫn đáng tin sau sự cố khóa.

## 18. Kiểm tra an toàn theo thời điểm và môi trường

Security không phải thuộc tính vĩnh viễn gắn với một digest. Một artifact không có advisory đã biết tại thời điểm build có thể bị ảnh hưởng bởi lỗ hổng được công bố sau đó. Một cấu hình an toàn trong staging có thể không an toàn khi được triển khai với quyền hoặc dữ liệu production.

Pipeline nên xem xét:

- Thời điểm scan và thời điểm cập nhật advisory feed.
- Thời điểm ký và trạng thái trust của signer.
- Policy version áp dụng khi build, release và deploy.
- Môi trường đích, network exposure, secret và quyền runtime.
- Các thay đổi cấu hình ngoài artifact sau khi triển khai.
- Trạng thái hỗ trợ của dependency và image nền.

Với release quan trọng, có thể cần đánh giá lại advisory và policy ngay trước khi deploy. Nếu artifact đã được phê duyệt nhưng dữ liệu bảo mật thay đổi đáng kể, release controller phải có khả năng giữ triển khai để đánh giá lại. Việc đánh giá lại cần tham chiếu cùng digest, không yêu cầu rebuild nếu nội dung không thay đổi và policy cho phép tái sử dụng bằng chứng hiện có.

## 19. Ma trận diễn giải kết quả

Ma trận dưới đây giúp tránh nhầm lẫn khi một lớp kiểm tra đạt còn lớp khác thất bại:

| Integrity/signature/provenance | Security checks | Diễn giải | Quyết định gợi ý |
|---|---|---|---|
| Đạt | Đạt | Artifact đúng nguồn và đáp ứng các gate đã định | Có thể tiếp tục nếu approval/deployment policy cũng đạt |
| Đạt | Thất bại | Artifact nguyên vẹn và truy nguyên được nhưng có vấn đề nội dung | Chặn hoặc giữ để xử lý finding/ngoại lệ |
| Thất bại | Đạt | Scan có thể đã chạy trên một nội dung nhưng không xác minh được artifact sẽ dùng | Từ chối; tải lại hoặc tạo lại rồi xác minh và scan đúng digest |
| Thiếu bằng chứng | Đạt | Scanner không phát hiện vấn đề nhưng nguồn/digest không đủ tin cậy | Từ chối hoặc yêu cầu tạo bằng chứng nguồn gốc hợp lệ |
| Đạt | Thiếu kết quả/unknown | Nguồn và tính toàn vẹn đạt nhưng không đủ dữ liệu an toàn | Giữ theo policy; không tự chuyển unknown thành pass |
| Chữ ký hợp lệ nhưng signer bị thu hồi | Bất kỳ | Chữ ký toán học đúng nhưng trust policy không còn chấp nhận signer | Từ chối hoặc đánh giá lại theo quy trình sự cố |

“Đạt” luôn có nghĩa là đạt các điều kiện cụ thể đã cấu hình, không phải chứng minh an toàn tuyệt đối. Báo cáo cần lưu rõ kiểm tra nào đã chạy và kiểm tra nào chưa có kết quả.

## 20. Truyền bằng chứng qua các bước promotion và deployment

Artifact có thể được promotion từ registry build sang registry release, rồi được triển khai ở staging và production. Mỗi lần copy hoặc promotion cần giữ mối liên kết với digest gốc. Nếu registry chuyển đổi định dạng hoặc công cụ đóng gói lại image, cần ghi nhận digest mới và quan hệ với artifact trước.

Release manifest hoặc deployment record nên chứa:

- Artifact name, immutable digest và loại package/image.
- Source repository, commit và workflow/run ID.
- Signer identity, signature reference và verification result.
- Provenance reference, builder identity và policy result.
- SBOM và scan report reference gắn với digest.
- License decision, vulnerability decision và ngoại lệ có hiệu lực.
- Approval ID, target environment và thời điểm deploy.
- Digest thực tế được runtime kéo hoặc triển khai.

Deployment controller nên kiểm tra digest và policy tại điểm sử dụng, không chỉ tin trạng thái từ job trước. Điều này ngăn tag bị thay hoặc artifact bị đổi sau khi release gate hoàn tất.

## 21. Xử lý khi phát hiện artifact nguyên vẹn nhưng không an toàn

Nếu artifact đã được ký và provenance hợp lệ nhưng phát hiện lỗ hổng, secret hoặc mã độc, không nên xem chữ ký là lý do để tiếp tục triển khai. Cần giữ artifact ở trạng thái quarantine hoặc revoked theo khả năng registry, đánh giá môi trường đã sử dụng nó và thực hiện khắc phục.

Quy trình tham khảo:

1. Xác định digest, source revision, workflow, signer và builder.
2. Phân loại finding: vulnerability, secret, malware, license, configuration hay behavior.
3. Xác định artifact đã được tải, promotion hoặc deploy ở đâu.
4. Giữ hoặc thu hồi artifact theo mức độ; chặn deployment mới nếu cần.
5. Nếu secret bị lộ, thu hồi credential trước khi làm sạch bản sao.
6. Nếu dependency có lỗ hổng, nâng cấp/thay thế và build artifact mới.
7. Nếu signer hoặc builder bị xâm nhập, thu hồi trust và đánh giá lại artifact trong phạm vi thời gian ảnh hưởng.
8. Build/scan/ký lại artifact đã khắc phục; tạo digest và provenance mới.
9. Cập nhật deployment, audit record và cảnh báo cho consumer bị ảnh hưởng.

Nếu phát hiện lỗ hổng nhưng chưa có bản vá, áp dụng quy trình ngoại lệ có thời hạn và biện pháp giảm thiểu được phê duyệt. Không xóa finding hoặc tạo lại chữ ký để làm cho trạng thái release trông như đã đạt.

## 22. Checklist đánh giá tính toàn vẹn và sự an toàn

Trước khi phê duyệt artifact cho release hoặc deployment, hãy xác nhận:

- [ ] Digest được lấy từ manifest hoặc metadata đã xác thực, không chỉ từ cùng nguồn tải artifact.
- [ ] Artifact được tham chiếu bằng digest bất biến ở các bước promotion/deploy.
- [ ] Chữ ký được xác minh theo signer identity, issuer/trust root và mục đích ký được phê duyệt.
- [ ] Trạng thái thu hồi/rotation của signer được kiểm tra theo cơ chế tổ chức sử dụng.
- [ ] Provenance subject digest khớp artifact; source, commit, workflow và builder đáp ứng policy.
- [ ] Attestation có chữ ký hợp lệ và claim không chỉ được chấp nhận vì hợp lệ về cú pháp.
- [ ] Kết quả SAST, test, secret scan, SCA, artifact/container scan và cấu hình gắn đúng digest/revision.
- [ ] Scanner/feed/policy version và thời điểm đánh giá được lưu.
- [ ] Finding thất bại, unknown và ngoại lệ được xử lý riêng; không bị chuyển thành pass mặc định.
- [ ] SBOM và license obligations được liên kết với artifact cụ thể.
- [ ] Security gate không thể bị job untrusted sửa hoặc tự khai báo trạng thái pass.
- [ ] Release approval gắn với đúng digest và target environment.
- [ ] Deployment controller xác minh lại digest và policy tại thời điểm sử dụng.
- [ ] Audit record giữ liên kết từ source đến build, signature, scan, approval và deployment.

## 23. Nguyên tắc áp dụng

Tính toàn vẹn chứng minh artifact khớp với nội dung tham chiếu; chữ ký liên kết nội dung với signer; provenance mô tả nguồn và quy trình tạo. Không kiểm soát nào trong số đó tự chứng minh phần mềm an toàn. Một artifact độc hại vẫn có thể được build tái lập, ký đúng khóa và có provenance hợp lệ nếu mã nguồn, dependency hoặc quy trình được tin cậy ban đầu đã bị xâm nhập.

Hãy xác minh digest, signer identity và provenance theo policy, sau đó đánh giá nội dung bằng review, test, SAST, SCA, secret scan, artifact scan và kiểm tra cấu hình. Gắn mọi kết quả với cùng artifact digest, giữ riêng trạng thái integrity/provenance và security, rồi yêu cầu approval trước khi promotion hoặc deploy. Khi một lớp thất bại, các lớp còn lại không được dùng để che lấp kết quả đó. Cách tiếp cận này giúp pipeline chứng minh artifact đến từ đâu, có bị thay đổi hay không và đã vượt qua những kiểm tra an toàn nào trước khi phát hành.
