# Phân biệt bản dựng có thể truy vết với bản dựng tái lập

Trong module **DEVSECOPS_PIPELINE_SECURITY**, artifact được tạo ra ở cuối quá trình build cần có bằng chứng để trả lời hai nhóm câu hỏi khác nhau: artifact đến từ đâu và một lần build độc lập có thể tạo lại đúng artifact đó hay không. Hai khả năng này thường được gọi là **khả năng truy vết (traceability)** và **khả năng tái lập (reproducibility)**. Chúng hỗ trợ lẫn nhau nhưng không đồng nghĩa.

Một bản dựng có thể truy vết cung cấp thông tin đáng tin cậy về source, commit, builder, workflow, dependency, tham số và digest của đầu ra. Một bản dựng tái lập cho phép một môi trường độc lập, với cùng đầu vào và quy trình được khai báo, tạo ra đầu ra giống hệt ở mức byte. Traceability giúp xác định nguồn gốc và điều tra; reproducibility giúp kiểm tra độc lập rằng đầu ra có thể được tạo lại từ các đầu vào đã khai báo.

Trong CI/CD an toàn, cần kết hợp cả hai với chữ ký, provenance/attestation, kiểm soát dependency, security gate và xác minh artifact trước publish hoặc deploy. Có provenance không tự chứng minh build tái lập; build tái lập cũng không tự chứng minh source hoặc toolchain là an toàn.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt bản dựng có thể truy vết với bản dựng tái lập và hiểu giới hạn của từng thuộc tính.
- Xác định thông tin provenance cần gắn với artifact và cách bảo vệ bằng chứng đó.
- Nhận diện nguồn gây ra khác biệt giữa hai lần build, gồm dependency, toolchain, môi trường, timestamp và thứ tự file.
- Thiết kế quy trình build có đầu vào cố định, môi trường được khai báo và kết quả có thể so sánh độc lập.
- Xác minh digest, chữ ký, builder identity và kết quả rebuild trước khi phát hành.
- Xử lý trường hợp không thể tái lập, sai khác hợp lệ và sai khác không giải thích được.

## 1. Traceability và reproducibility trả lời hai câu hỏi khác nhau

Traceability trả lời: **artifact này được tạo từ đâu, bởi ai hoặc workload nào, bằng quy trình và đầu vào nào?** Reproducibility trả lời: **một builder độc lập có thể dùng cùng các đầu vào được khai báo để tạo ra đúng cùng nội dung hay không?**

| Thuộc tính | Bản dựng có thể truy vết | Bản dựng tái lập |
|---|---|---|
| Mục tiêu | Liên kết artifact với source, builder, dependency, tham số và sự kiện build | Chứng minh đầu ra có thể được tạo lại giống hệt từ đầu vào và quy trình đã xác định |
| Bằng chứng chính | Provenance, attestation, build log có kiểm soát, artifact digest, danh tính builder | Kết quả build độc lập và phép so sánh digest/bytes với artifact tham chiếu |
| Câu hỏi điều tra | “Ai đã build artifact này và build từ revision nào?” | “Một builder khác có tạo được cùng artifact từ các đầu vào đã khai báo không?” |
| Điều kiện quan trọng | Nguồn dữ liệu đáng tin, danh tính builder, metadata đầy đủ và chữ ký/bảo vệ bằng chứng | Đầu vào cố định, quy trình xác định, môi trường kiểm soát và không có nguồn ngẫu nhiên chưa xử lý |
| Giới hạn | Provenance có thể mô tả chính xác một build không tái lập; nếu builder bị xâm nhập, metadata có thể sai | Hai build giống nhau không chứng minh source lành tính hoặc compiler không bị xâm nhập |

Hai thuộc tính tạo thành các lớp kiểm chứng khác nhau. Traceability giúp biết artifact nào liên quan tới commit và workflow nào. Reproducibility tạo cơ hội cho một builder độc lập kiểm tra đầu ra. Khi kết hợp, tổ chức có thể vừa truy nguyên được artifact vừa kiểm tra tính nhất quán của quá trình tạo ra nó.

## 2. Bốn trạng thái có thể gặp

Không nên đánh đồng việc có build log với khả năng tái lập hoặc việc có hai file giống nhau với khả năng truy vết. Có thể phân loại kết quả như sau:

| Traceability | Reproducibility | Diễn giải | Hướng xử lý |
|---|---|---|---|
| Có | Có | Artifact có provenance đáng tin và được builder độc lập tái tạo giống hệt | Mức bằng chứng tốt hơn; tiếp tục xác minh source, signer, policy và security gate. |
| Có | Không | Biết artifact đến từ đâu nhưng build phụ thuộc yếu tố không xác định hoặc chưa chuẩn hóa | Phân tích nguồn không xác định, cải thiện tính xác định; giữ provenance và ghi rõ giới hạn. |
| Không | Có | Hai lần build cho cùng bytes nhưng không đủ bằng chứng về source, builder hoặc quy trình | Không thể xác định nguồn gốc; bổ sung provenance và danh tính builder trước khi phát hành. |
| Không | Không | Không xác định được nguồn gốc và cũng không tái tạo được đầu ra | Bằng chứng yếu; cần dừng promotion theo policy và điều tra đầu vào/build environment. |

Một kết quả reproducible chỉ có ý nghĩa khi hai lần build độc lập thực sự sử dụng cùng đầu vào được xác định, chạy trong môi trường độc lập và không chia sẻ trạng thái có thể làm sai lệch phép so sánh. Nếu cả hai lần build dùng cùng một runner bị xâm nhập hoặc cùng cache bị đầu độc, phép so sánh không tạo được tính độc lập cần thiết.

## 3. Bản dựng có thể truy vết cần ghi nhận điều gì?

Provenance là tập metadata mô tả quan hệ giữa artifact và quá trình tạo ra nó. Để hữu ích trong kiểm toán và điều tra, provenance phải gắn với digest của artifact cụ thể, không chỉ tên file hoặc tag có thể thay đổi.

Một hồ sơ provenance nên ghi nhận tối thiểu:

- **Subject:** tên artifact và digest, ví dụ SHA-256 của package, binary hoặc image.
- **Source:** repository, tổ chức, commit SHA, tag hoặc revision đầu vào.
- **Builder:** hệ thống build, builder identity, runner/image hoặc dịch vụ thực thi được chấp nhận.
- **Build definition:** workflow, pipeline file, reusable workflow và phiên bản cấu hình có liên quan.
- **Invocation:** trigger, tham số, môi trường, ref, run ID và thời điểm thực hiện.
- **Materials:** dependency, base image, compiler, linker, plugin, action và công cụ quan trọng.
- **Environment:** phiên bản OS, kiến trúc, toolchain, biến môi trường ảnh hưởng đến đầu ra và cấu hình build cần thiết.
- **Result:** digest đầu ra, trạng thái build, kết quả kiểm tra và liên kết tới SBOM/attestation khác.
- **Identity/signature:** danh tính tạo attestation, issuer, chữ ký và trust anchor dùng để xác minh.

Không phải mọi trường đều có thể hoặc cần ghi ở cùng mức chi tiết. Cần ưu tiên các trường giúp liên kết chính xác artifact với source, builder và materials; tránh đưa secret, token, private key hoặc dữ liệu nhạy cảm vào provenance. Với tham số có thể chứa bí mật, ghi tên hoặc phân loại tham số thay vì giá trị.

### Ví dụ provenance dạng khái niệm

Đoạn JSON sau minh họa cấu trúc thông tin, không phải schema chuẩn có thể nộp trực tiếp cho mọi công cụ attestation:

```json
{
  "subject": {
    "name": "service-api.tar.gz",
    "digest": {
      "sha256": "<ARTIFACT_DIGEST>"
    }
  },
  "source": {
    "repository": "https://example.com/org/service-api",
    "commit": "<FULL_COMMIT_SHA>"
  },
  "builder": {
    "identity": "ci://trusted-release-builder",
    "workflow": ".github/workflows/release.yml"
  },
  "materials": [
    {
      "name": "toolchain-image",
      "digest": "sha256:<TOOLCHAIN_DIGEST>"
    },
    {
      "name": "dependency-lockfile",
      "digest": "sha256:<LOCKFILE_DIGEST>"
    }
  ],
  "invocation": {
    "ref": "refs/heads/main",
    "run_id": "<RUN_ID>"
  }
}
```

Trong triển khai thực tế, dùng định dạng provenance/attestation được công cụ và tổ chức hỗ trợ, chẳng hạn SLSA provenance hoặc in-toto statement được bảo vệ bằng chữ ký/envelope phù hợp. Tên trường, predicate và schema cần theo phiên bản tiêu chuẩn đang áp dụng. Không tự tạo JSON gần giống chuẩn rồi tuyên bố đó là attestation đã được xác minh.

## 4. Bảo vệ tính tin cậy của provenance

Provenance chỉ hữu ích nếu người tiêu thụ có thể tin rằng bằng chứng được tạo bởi builder phù hợp và không bị thay thế. Nếu một job không tin cậy có thể tự ghi metadata nói rằng nó được build từ commit an toàn, provenance không còn là bằng chứng độc lập.

Các biện pháp bảo vệ:

- Tạo attestation từ builder hoặc dịch vụ build được quản lý, có danh tính riêng.
- Ký attestation bằng khóa được bảo vệ hoặc cơ chế keyless có identity/issuer rõ ràng.
- Liên kết subject digest với đúng artifact được publish hoặc deploy.
- Ràng buộc source repository, commit và workflow identity theo policy.
- Lưu attestation trong kho có kiểm soát truy cập hoặc transparency log phù hợp.
- Không cho job xử lý pull request tự cấp danh tính builder phát hành hoặc tự ký bằng khóa production.
- Tách quyền tạo artifact, tạo attestation, phê duyệt và deploy khi mức rủi ro yêu cầu.
- Ghi nhận phiên bản policy xác minh và kết quả pass/fail.

Chữ ký hợp lệ chứng minh attestation được ký bởi danh tính tương ứng và nội dung không bị thay đổi sau khi ký. Nó không tự chứng minh builder không bị xâm nhập. Vì vậy, cần bảo vệ runner, toolchain, quyền của builder và nguồn cấu hình workflow.

## 5. Bản dựng tái lập là gì?

Một bản dựng được gọi là tái lập khi một quy trình độc lập, sử dụng cùng source revision và các đầu vào được khai báo, tạo ra đầu ra giống hệt ở mức byte. Kết quả được so sánh bằng digest hoặc so sánh byte trực tiếp. Nếu chỉ giống về chức năng hoặc nội dung logic nhưng khác bytes, đó có thể là kết quả tương đương về ngữ nghĩa, nhưng không nên gọi là reproducible theo nghĩa bit-for-bit.

Ví dụ: hai builder lấy cùng commit SHA, cùng dependency đã khóa, cùng compiler/toolchain image và cùng build definition. Nếu cả hai tạo ra file package có SHA-256 giống hệt, đây là bằng chứng đầu ra có thể tái lập trong phạm vi các đầu vào và điều kiện đã kiểm soát.

### Những gì cần giống nhau

- Source commit và submodule revision.
- Dependency version và digest, bao gồm dependency bắc cầu.
- Compiler, linker, runtime, build plugin và công cụ đóng gói.
- Build script, workflow, tham số và cấu hình feature.
- Base image, OS package và toolchain image.
- Kiến trúc CPU, target platform và các tùy chọn ảnh hưởng tới code generation.
- Locale, timezone, umask, biến môi trường và đường dẫn build khi chúng ảnh hưởng output.
- Timestamp, thứ tự file, metadata archive, quyền file và owner/group nếu được đóng gói.
- Random seed, build ID, UUID hoặc dữ liệu sinh tự động.
- Nguồn mạng và nội dung được tải trong lúc build.

Không phải mọi môi trường đều cần giống từng chi tiết. Mục tiêu là xác định tất cả yếu tố ảnh hưởng đến bytes đầu ra và cố định hoặc chuẩn hóa chúng. Nếu một yếu tố không thể cố định, phải có cách loại bỏ nó khỏi artifact hoặc ghi nhận rõ giới hạn.

## 6. Nguồn gây ra build không xác định

Một build có thể cho ra bytes khác nhau dù source không đổi. Đây thường là kết quả của dữ liệu môi trường hoặc metadata ngẫu nhiên lọt vào artifact.

| Nguồn biến động | Ví dụ | Cách kiểm soát |
|---|---|---|
| Timestamp | Archive ghi thời điểm tạo file; binary chứa build date | Dùng timestamp chuẩn hóa như `SOURCE_DATE_EPOCH` khi toolchain hỗ trợ; loại timestamp không cần thiết. |
| Thứ tự file | Archive đóng gói theo thứ tự filesystem không ổn định | Sắp xếp danh sách file theo quy tắc cố định trước khi đóng gói. |
| Đường dẫn tuyệt đối | Debug info chứa workspace path khác nhau giữa runner | Dùng build path chuẩn hoặc compiler option để remap source path. |
| Locale/timezone | Format ngày, số hoặc thứ tự ký tự phụ thuộc máy | Cố định `LC_ALL`, locale và `TZ` theo build policy. |
| Randomness | UUID, random seed hoặc hash map iteration không xác định | Dùng seed cố định khi phù hợp và loại bỏ dữ liệu ngẫu nhiên khỏi artifact. |
| Dependency thay đổi | Version range tải phiên bản mới hoặc registry trả package khác | Lock phiên bản, digest, registry và xác minh checksum/chữ ký. |
| Toolchain thay đổi | `latest` image, compiler hoặc plugin được cập nhật | Pin toolchain bằng version/digest và quản lý cập nhật qua review. |
| Network input | Script tải dữ liệu mới trong lúc build | Dùng dependency mirror, khai báo materials và hạn chế build không hermetic. |
| Metadata hệ thống | UID/GID, permission, umask, hostname hoặc kernel info | Chuẩn hóa metadata liên quan và dùng môi trường build được kiểm soát. |
| Compression | Gzip/zip thêm timestamp hoặc metadata khác nhau | Dùng chế độ deterministic của công cụ đóng gói và kiểm tra archive. |
| Parallel execution | Thứ tự output hoặc file sinh ra phụ thuộc race condition | Làm cho build graph xác định; kiểm tra các bước chạy song song. |

### Timestamp và `SOURCE_DATE_EPOCH`

`SOURCE_DATE_EPOCH` là một quy ước được nhiều công cụ build sử dụng để nhận timestamp ổn định thay cho thời gian hiện tại. Nó chỉ có tác dụng với công cụ hỗ trợ và cần được truyền nhất quán tới mọi bước liên quan. Không phải mọi compiler, archive tool hoặc plugin đều tự động tôn trọng biến này.

Giá trị nên được lấy từ một nguồn ổn định gắn với revision hoặc release metadata đã được xác định, không lấy thời gian hiện tại của runner. Nếu build tool vẫn ghi timestamp hiện tại ở một thành phần khác, đầu ra vẫn có thể khác.

## 7. Hermetic build và quản lý đầu vào

Hermetic build là build có đầu vào được khai báo và kiểm soát, không phụ thuộc ngầm vào môi trường bên ngoài hoặc trạng thái tùy ý của máy chạy. Mức hermetic có thể khác nhau theo hệ thống, nhưng mục tiêu là làm rõ những gì có thể ảnh hưởng tới kết quả.

Một quy trình gần hermetic nên:

- Checkout source theo commit SHA cụ thể, bao gồm submodule và generated source theo policy.
- Khóa dependency trực tiếp và bắc cầu; xác minh digest/checksum và nguồn registry.
- Dùng toolchain image được pin bằng digest hoặc bộ công cụ có phiên bản cố định.
- Khai báo build definition và tham số; không lấy cấu hình ẩn từ tài khoản runner.
- Hạn chế network trong giai đoạn build; tải materials trước từ proxy/mirror đã xác minh.
- Dùng filesystem/workspace sạch và đường dẫn build chuẩn.
- Chuẩn hóa locale, timezone, timestamp, permission và metadata cần thiết.
- Không phụ thuộc file cache không có nguồn gốc; nếu dùng cache, xác minh nội dung và tách trust tier.
- Lưu manifest của mọi input quan trọng cùng provenance.

Hermetic không đồng nghĩa offline tuyệt đối. Có thể có bước fetch dependency trước build, nhưng nội dung fetch phải được xác minh, cố định và trở thành input đã khai báo. Phần build tạo artifact nên không tự tải thêm dữ liệu thay đổi theo thời gian mà không được ghi nhận.

### Pin dependency bằng lockfile và digest

Lockfile giúp cố định phiên bản được giải quyết. Với dependency quan trọng, bổ sung hash/digest để xác minh bytes. Đối với container base image, pin theo digest thay vì chỉ tag. Với action/plugin và toolchain tải trực tiếp, pin commit SHA hoặc digest bất biến.

Không cập nhật lockfile tự động rồi bỏ qua review. Thay đổi dependency là thay đổi đầu vào build; cần review nguồn, phiên bản, checksum, chữ ký/provenance và advisory liên quan.

## 8. Tách build khỏi các yếu tố môi trường không được kiểm soát

Runner dùng một lần giúp giảm trạng thái tồn dư, nhưng không tự bảo đảm reproducibility. Hai runner ephemeral vẫn có thể dùng compiler khác nhau, image tag mutable, timezone khác nhau hoặc dependency tải từ registry thay đổi.

Chuẩn hóa môi trường:

- Dùng image build được version hóa và pin theo digest.
- Cố định phiên bản OS package, compiler, linker, SDK và build plugin.
- Dùng kiến trúc/target platform được khai báo.
- Cố định locale và timezone.
- Chuẩn hóa đường dẫn workspace nếu đường dẫn lọt vào debug info hoặc metadata.
- Đặt biến môi trường cần thiết trong build definition; loại biến không liên quan.
- Dùng user không đặc quyền và umask rõ ràng.
- Bảo đảm không có file hoặc credential từ job trước trong workspace.
- Ghi nhận runner image digest và builder identity trong provenance.

Với build đa nền tảng, không nhất thiết binary của các kiến trúc khác nhau phải có cùng digest. Tính tái lập được đánh giá riêng theo target và tập input tương ứng. Không so sánh artifact Linux với artifact Windows như thể chúng phải giống nhau.

## 9. Thực hiện build độc lập để kiểm tra reproducibility

Để chứng minh artifact có thể tái lập, cần build lại từ cùng đầu vào trong môi trường độc lập. Một quy trình tham khảo:

1. Chọn artifact tham chiếu và ghi digest.
2. Lấy source commit, build definition, toolchain và materials từ provenance.
3. Tạo môi trường sạch thứ hai, độc lập về runner/host và credential.
4. Nạp cùng các dependency đã khóa và xác minh digest.
5. Chạy cùng build definition với tham số và môi trường đã chuẩn hóa.
6. Tính digest đầu ra của lần build thứ hai.
7. So sánh digest hoặc bytes với artifact tham chiếu.
8. Lưu log, provenance của cả hai lần build và kết quả so sánh.

### Ví dụ so sánh SHA-256

Giả sử artifact phát hành và artifact rebuild độc lập được đặt tại hai đường dẫn:

```bash
sha256sum release/service-api.tar.gz
sha256sum independent-rebuild/service-api.tar.gz
```

Nếu digest khác nhau, phép so sánh không đạt. Nếu digest giống nhau, hai file có cùng bytes theo độ tin cậy của thuật toán hash và cách lấy file. Cần xác nhận cả hai file đại diện cùng artifact target, không phải một file đã được biến đổi hoặc ký ở giai đoạn khác nhau.

Có thể so sánh trực tiếp:

```bash
cmp --silent release/service-api.tar.gz independent-rebuild/service-api.tar.gz
```

Exit code thành công cho biết hai file giống từng byte. Lệnh chỉ so sánh nội dung file; nó không xác minh nguồn gốc, signer hoặc tính an toàn của source.

### Chọn đúng đối tượng so sánh

Một số quy trình ký hoặc publish thêm timestamp, signature envelope, registry metadata hay compression metadata sau build. Nếu những dữ liệu đó được tạo ở giai đoạn khác nhau, so sánh toàn bộ gói phát hành có thể cho kết quả khác dù payload build giống nhau. Khi đó, cần xác định rõ mục tiêu reproducibility:

- So sánh binary/package payload trước khi ký.
- So sánh archive đã chuẩn hóa metadata.
- So sánh filesystem tree hoặc OCI image layers theo digest.
- So sánh toàn bộ artifact cuối cùng nếu quy trình ký/đóng gói cũng deterministic.

Không loại bỏ trường khác biệt khỏi phép so sánh chỉ để đạt PASS mà không có giải thích. Ghi rõ phần nào được so sánh, phần nào được loại trừ và lý do kỹ thuật.

## 10. Độc lập thực sự giữa các builder

Một lần rebuild chỉ tạo thêm bằng chứng nếu builder thứ hai độc lập đủ mức. Hai job chạy trên cùng host, dùng chung Docker daemon, cache ghi được hoặc cùng một credential có thể cùng bị ảnh hưởng bởi một sự cố.

Mức độc lập có thể tăng bằng cách:

- Dùng runner/VM hoặc dịch vụ build khác biệt, được quản trị riêng.
- Tách credential, runner identity và quyền truy cập registry.
- Không chia sẻ writable cache hoặc workspace giữa builder thứ nhất và thứ hai.
- Lấy source và dependency từ digest đã ghi nhận, qua nguồn độc lập có kiểm soát.
- Xác minh toolchain image và build definition bằng digest/chữ ký.
- Giới hạn quyền builder thứ hai chỉ đọc inputs và ghi output vào vùng riêng.
- So sánh output bằng digest độc lập và lưu kết quả ngoài quyền quản trị của builder.

Không nhất thiết hai builder phải dùng hai nhà cung cấp hoàn toàn khác nhau trong mọi trường hợp. Tuy nhiên, cần đánh giá các điểm lỗi chung: cùng control plane, cùng image nguồn, cùng dependency mirror, cùng khóa ký hoặc cùng người có quyền sửa workflow. Nếu mục tiêu là chống xâm nhập builder, hai lần build trên cùng một miền quản trị có thể không đủ.

## 11. Reproducible không đồng nghĩa với an toàn

Tính tái lập chứng minh sự nhất quán của đầu ra đối với các đầu vào đã khai báo. Nó không chứng minh những đầu vào đó đáng tin cậy hoặc không chứa mã độc.

Ví dụ:

- Nếu source commit chứa backdoor, hai builder độc lập có thể tái tạo chính xác binary chứa backdoor.
- Nếu compiler bị xâm nhập và cả hai builder dùng cùng compiler image, cả hai có thể tạo cùng đầu ra độc hại.
- Nếu dependency đã bị đầu độc nhưng lockfile và digest cố định, build vẫn reproducible.
- Nếu build definition bỏ qua test hoặc security scan, tính tái lập không bổ sung những kiểm tra đó.
- Nếu trust anchor hoặc policy verify bị thay đổi, kết quả so sánh có thể được chấp nhận sai.

Vì vậy, reproducibility phải kết hợp với source review, dependency verification, toolchain trust, provenance, chữ ký, SBOM, vulnerability scanning và security gate. Các lớp này trả lời các câu hỏi khác nhau và cùng giảm rủi ro.

## 12. Khi build không tái lập được

Không phải mọi dự án đều có thể đạt bit-for-bit reproducibility ngay. Một số toolchain tạo metadata không ổn định; một số phần mềm phụ thuộc dữ liệu môi trường hoặc build có bước ký không deterministic. Điều quan trọng là ghi nhận khác biệt, xác định nguyên nhân và không tuyên bố reproducible khi chưa chứng minh.

Quy trình điều tra:

1. Xác nhận hai lần build dùng cùng commit SHA và build definition.
2. So sánh manifest dependency, toolchain image digest và base image.
3. So sánh tham số, environment variable, locale, timezone, architecture và filesystem path.
4. Phân tích artifact diff theo file/layer/section thay vì chỉ xem digest cuối.
5. Tìm timestamp, random ID, build path, file order, owner/permission và metadata nén.
6. Kiểm tra dependency hoặc script có tải dữ liệu từ network trong lúc build không.
7. Xác minh cache có bị dùng khác nhau hoặc bị ghi bởi trust tier khác không.
8. Chuẩn hóa yếu tố gây khác biệt và chạy lại hai builder độc lập.
9. Nếu vẫn không thể tái lập, ghi rõ nguyên nhân chưa giải quyết và đánh giá theo policy phát hành.

### Phân loại sai khác

| Loại sai khác | Ví dụ | Xử lý |
|---|---|---|
| Đã giải thích và được chuẩn hóa | Timestamp archive khác nhau do thời gian build | Cấu hình timestamp ổn định và rebuild. |
| Đã giải thích nhưng chưa deterministic | Signature envelope có thời gian ký riêng | So sánh payload trước ký hoặc chuẩn hóa quy trình ký nếu có thể; ghi rõ phạm vi. |
| Khác đầu vào | Dependency hoặc toolchain digest không giống nhau | Không coi là cùng điều kiện; sửa manifest và chạy lại. |
| Không giải thích được | Binary khác bytes dù manifest giống nhau | Dừng promotion theo policy, điều tra runner/toolchain và giữ bằng chứng. |
| Có dấu hiệu bị can thiệp | Một builder có file lạ, network bất thường hoặc provenance không khớp | Cách ly builder, thu hồi credential liên quan và xử lý incident. |

Không tự động cập nhật digest tham chiếu theo lần build thứ hai chỉ để làm cho so sánh thành công. Digest tham chiếu phải đến từ artifact được phê duyệt và có provenance đáng tin.

## 13. Tích hợp traceability và reproducibility vào CI/CD

Hai thuộc tính nên được tích hợp vào các điểm khác nhau của pipeline:

| Giai đoạn | Traceability | Reproducibility |
|---|---|---|
| Source intake | Ghi repository, commit SHA, ref, actor và review state | Pin source revision và submodule; loại nguồn thay đổi ngầm. |
| Dependency resolution | Ghi registry, package/version, digest và nguồn | Lock dependency, checksum và toolchain; không resolve version range tùy ý. |
| Build | Ghi builder identity, workflow, invocation và environment | Chuẩn hóa môi trường, timestamp, path, locale và network input. |
| Artifact creation | Tính digest, tạo SBOM/provenance và ký attestation | Đóng gói deterministic; so sánh output từ builder độc lập. |
| Security gate | Ghi policy version, scan result và quyết định | Kiểm tra digest rebuild và xử lý sai khác không giải thích được. |
| Publish | Liên kết package/version/digest với run và source | Giữ nguyên artifact đã xác minh; không rebuild khác môi trường. |
| Deploy | Ghi actor, approver, environment và digest được triển khai | Triển khai đúng digest đã so sánh; không resolve lại tag mutable. |

### Quy tắc promotion

Một artifact chỉ nên được promote khi:

- Digest khớp với artifact được tạo trong build run đã xác định.
- Provenance được xác minh về signer, builder, repository, commit và workflow.
- Materials quan trọng được ghi nhận và đáp ứng policy nguồn/dependency.
- Security gate đạt và gắn với đúng digest/revision.
- Nếu policy yêu cầu reproducibility, kết quả rebuild độc lập khớp theo phạm vi đã định nghĩa.
- Có approval cần thiết cho môi trường đích.

Nếu reproducibility chưa khả thi, không được giả mạo trạng thái PASS. Có thể dùng ngoại lệ được phê duyệt với lý do, phạm vi, kiểm soát bù trừ và ngày xem xét lại, trong khi vẫn yêu cầu provenance và các gate còn lại.

## 14. Ví dụ quy trình kiểm chứng bản dựng

Một quy trình tham khảo cho artifact phát hành:

```text
source revision + locked materials
          |
          v
trusted builder A --------------------+
          |                            |
          v                            v
artifact A + provenance A        independent builder B
          |                            |
          |                      artifact B + provenance B
          |                            |
          +------------+---------------+
                       v
              compare artifact digest
                       |
             +---------+---------+
             |                   |
          MATCH                MISMATCH
             |                   |
             v                   v
      verify signatures      investigate inputs,
      and policy gates       environment and builder
             |
             v
      approve and publish
      the verified digest
```

Sơ đồ thể hiện logic, không phải một pipeline cụ thể. Builder B phải độc lập đủ mức; cả hai provenance phải liên kết tới đúng source và materials. Khi mismatch, pipeline cần giữ cả hai artifact và metadata để điều tra, không tự chọn một bản làm chuẩn.

### Pseudocode cho bước xác minh

```python
def verify_release(reference_artifact, provenance, rebuild_artifact, policy):
    verify_provenance_signature(provenance, policy.trusted_builders)
    assert provenance.subject_digest == sha256(reference_artifact)
    assert provenance.source_commit in policy.allowed_revisions
    assert provenance.workflow in policy.allowed_workflows
    verify_materials(provenance.materials, policy.allowed_materials)

    reference_digest = sha256(reference_artifact)
    rebuild_digest = sha256(rebuild_artifact)
    if reference_digest != rebuild_digest:
        raise VerificationError("Independent rebuild does not match")

    verify_security_gates(reference_digest, policy.required_gates)
    return "verified"
```

Đây là pseudocode để mô tả thứ tự kiểm tra. Hàm xác minh chữ ký, schema provenance, digest và policy phải được triển khai bằng thư viện/công cụ đã được tổ chức phê duyệt. Không dùng `assert` làm cơ chế kiểm soát duy nhất trong chương trình production vì một số chế độ chạy có thể loại bỏ assertion. Cần xử lý lỗi, log và quyết định fail closed một cách tường minh.

## 15. Quản lý toolchain và builder như một phần của chuỗi tin cậy

Builder có thể tạo provenance chính xác nhưng vẫn bị xâm nhập. Do đó, cần quản lý toolchain và hạ tầng build với mức độ nghiêm ngặt tương đương source repository.

- Dùng runner image được version hóa, vá và pin digest.
- Kiểm soát ai có quyền sửa build image, workflow template và reusable workflow.
- Giới hạn quyền của builder; không cho runner build có quyền deploy production.
- Tách builder untrusted PR khỏi builder release.
- Bảo vệ cache và dependency mirror; không dùng cache ghi bởi PR cho release.
- Theo dõi thay đổi compiler, linker, SDK, plugin và build container.
- Ghi nhận builder version và image digest trong provenance.
- Tạo rebuild độc lập trong miền quản trị khác khi mức assurance yêu cầu.
- Kiểm tra tính toàn vẹn của runner và thu hồi credential khi nghi ngờ bị xâm nhập.

Nếu builder sử dụng một compiler có lỗi hoặc bị cài mã độc, hai lần build bằng cùng compiler có thể vẫn khớp. Đối với artifact có mức rủi ro cao, có thể dùng toolchain được xác minh độc lập, build diversity hoặc kiểm tra binary/source bổ sung. Những biện pháp này giảm một số rủi ro nhưng không thay thế review và security gate.

## 16. Lưu trữ và kiểm toán bằng chứng build

Bằng chứng cần được lưu đủ lâu để hỗ trợ điều tra, tái tạo và xác minh phát hành. Nên liên kết mọi dữ liệu bằng digest, commit SHA, workflow/run ID và builder identity.

Hồ sơ build nên gồm:

- Source repository, commit SHA, ref và review/approval reference.
- Build definition/workflow version và invocation parameters không nhạy cảm.
- Builder identity, runner image digest, toolchain và platform.
- Dependency manifest/lockfile, digest và upstream.
- Artifact digest, SBOM, provenance và chữ ký/attestation.
- Digest của lần rebuild độc lập và kết quả so sánh.
- Các khác biệt được chấp nhận, lý do và người phê duyệt ngoại lệ.
- Security gate result, policy version và scan evidence.
- Package registry, version, promotion và deployment record.

Gửi log và attestation tới kho độc lập với runner tạo artifact. Giới hạn quyền sửa/xóa; không cho workflow đang build tự thay đổi bằng chứng đã được ghi. Không lưu secret hoặc raw token trong provenance và log. Khi artifact được promote qua staging và production, giữ liên kết tới cùng digest đã xác minh.

## 17. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Có build log rồi tuyên bố build có thể truy vết | Thiếu liên kết tin cậy giữa artifact, source và builder | Tạo provenance/attestation gắn subject digest, source và builder identity. |
| Hai build chạy trên cùng runner/cache | Không có độc lập đủ mức; cùng trạng thái bị xâm nhập có thể ảnh hưởng cả hai | Dùng builder độc lập, workspace và credential riêng. |
| Pin source nhưng không pin dependency/toolchain | Đầu vào build vẫn thay đổi | Lock dependency, digest toolchain và base image. |
| Dùng tag `latest` | Nội dung có thể đổi giữa hai lần build | Dùng version cố định và digest bất biến. |
| So sánh artifact sau ký với timestamp ngẫu nhiên | Kết quả khác dù payload giống nhau | Xác định đúng lớp artifact cần so sánh và chuẩn hóa bước ký/đóng gói. |
| Chỉ so sánh checksum | Biết hai file giống nhau nhưng không biết nguồn gốc | Kết hợp provenance, chữ ký và source identity. |
| Có provenance nhưng không xác minh signer | Attestation có thể bị thay thế hoặc tạo bởi builder không được phép | Xác minh chữ ký, issuer, builder và policy. |
| Build reproducible được xem là an toàn tuyệt đối | Mã độc hoặc toolchain độc hại vẫn có thể tái tạo giống nhau | Kết hợp review, scan, dependency policy và trust trong builder. |
| Tự cập nhật digest khi rebuild mismatch | Có thể hợp thức hóa đầu ra sai | Dừng promotion, điều tra khác biệt và chỉ thay reference qua quy trình phê duyệt. |
| Không lưu manifest đầu vào | Không thể biết rebuild đã dùng đúng điều kiện hay chưa | Lưu source, materials, toolchain, environment và invocation. |

## 18. Checklist bản dựng có thể truy vết và tái lập

- [ ] Artifact có digest bất biến và được liên kết với source commit cụ thể.
- [ ] Provenance ghi repository, source revision, builder identity, workflow, materials và invocation cần thiết.
- [ ] Attestation được ký/bảo vệ và signer, issuer, subject digest được xác minh theo policy.
- [ ] Dependency, action, plugin, compiler, linker và base image được pin bằng version/digest phù hợp.
- [ ] Build definition và toolchain image được quản lý bằng review; runner identity và quyền được giới hạn.
- [ ] Môi trường build được chuẩn hóa về locale, timezone, timestamp, path, permission và các biến ảnh hưởng output.
- [ ] Dependency được fetch từ nguồn đã xác minh; build không tự tải đầu vào không khai báo.
- [ ] Có manifest đủ để tái tạo build từ source và materials đã xác định.
- [ ] Rebuild được thực hiện trong môi trường độc lập với workspace, cache và credential riêng.
- [ ] Phép so sánh xác định rõ artifact/payload nào được so sánh và dùng digest hoặc byte comparison.
- [ ] Mismatch được điều tra; không tự cập nhật digest tham chiếu hoặc bỏ qua sai khác không giải thích được.
- [ ] Reproducibility được kết hợp với source review, chữ ký, provenance, SBOM và security gate.
- [ ] Artifact được publish/deploy theo digest đã xác minh; không resolve lại tag mutable.
- [ ] Provenance, kết quả rebuild, policy version và approval được lưu ở kho audit độc lập.
- [ ] Ngoại lệ không tái lập có lý do, owner, kiểm soát bù trừ và thời hạn xem xét lại.

Nếu một mục chưa đạt, ghi rõ artifact, commit, builder, materials, sai khác và mức độ ảnh hưởng. Ưu tiên xử lý artifact phát hành production, toolchain có quyền cao và dependency không xác định nguồn.

## Kết luận

Bản dựng có thể truy vết cho biết artifact đến từ source, builder, workflow và materials nào; bản dựng tái lập chứng minh builder độc lập có thể tạo lại cùng bytes từ các đầu vào đã xác định. Hai thuộc tính bổ sung cho nhau nhưng không thay thế nhau. Hãy gắn provenance có thể xác minh với digest, cố định dependency và toolchain, chuẩn hóa môi trường build, so sánh kết quả từ builder độc lập và điều tra mọi sai khác không giải thích được. Khi kết hợp với chữ ký, SBOM, security gate và audit, tổ chức có cơ sở tốt hơn để xác định nguồn gốc, kiểm tra tính nhất quán và chỉ phát hành artifact đã được xác minh trong toàn bộ pipeline CI/CD.
