# Tính bí mật, tính toàn vẹn và tính sẵn sàng trong chuỗi thực thi

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, pipeline CI/CD là một chuỗi thực thi có quyền truy cập vào mã nguồn, cấu hình workflow, runner, dependency, secret, artifact và môi trường triển khai. Mỗi thành phần có thể trở thành điểm xâm nhập hoặc điểm gây gián đoạn nếu không được bảo vệ đúng mức. Vì vậy, an toàn pipeline cần bảo đảm đồng thời ba thuộc tính nền tảng: **tính bí mật (Confidentiality), tính toàn vẹn (Integrity) và tính sẵn sàng (Availability)**, thường được gọi chung là mô hình CIA.

Ba thuộc tính này áp dụng cho toàn bộ đường đi từ thay đổi mã nguồn đến artifact được đưa vào production. Một pipeline có thể quét lỗ hổng rất tốt nhưng vẫn không an toàn nếu token triển khai bị lộ trong log, artifact có thể bị thay thế sau khi kiểm tra, hoặc runner ngừng hoạt động khiến đội ngũ không thể phát hành bản vá khẩn cấp. Đánh giá CIA vì thế phải xem xét cả dữ liệu, danh tính, quyền hạn, quá trình biến đổi và khả năng vận hành của pipeline.

## 1. Ba thuộc tính CIA trong pipeline CI/CD

| Thuộc tính | Mục tiêu trong chuỗi thực thi | Câu hỏi kiểm soát chính |
|---|---|---|
| Tính bí mật | Chỉ danh tính và tiến trình được phép mới đọc được mã nguồn, secret, dữ liệu build và thông tin môi trường. | Ai có thể đọc dữ liệu này, qua runner hoặc log nào, trong khoảng thời gian bao lâu? |
| Tính toàn vẹn | Mã nguồn, cấu hình pipeline, dependency, kết quả build và lệnh triển khai không bị sửa đổi trái phép. | Làm sao chứng minh artifact đang phát hành được tạo từ đúng nguồn và đúng quy trình đã duyệt? |
| Tính sẵn sàng | Pipeline, runner, registry và các dịch vụ phụ thuộc có thể thực hiện công việc cần thiết trong thời gian đáp ứng yêu cầu. | Khi một runner, registry hoặc dịch vụ ngoài gặp sự cố, pipeline phục hồi như thế nào? |

CIA có quan hệ phụ thuộc. Ví dụ, runner bị chiếm quyền có thể làm lộ secret (mất bí mật), sửa artifact (mất toàn vẹn) và xóa workspace hoặc làm cạn tài nguyên (mất sẵn sàng). Một kiểm soát hiệu quả cần hạn chế tác động lan truyền giữa các thuộc tính, thay vì chỉ xử lý một biểu hiện riêng lẻ.

## 2. Xác định tài sản và ranh giới tin cậy

Trước khi chọn công cụ, cần xác định dữ liệu và thành phần nào đang được bảo vệ. Trong một pipeline điển hình, các tài sản quan trọng gồm:

- **Mã nguồn và cấu hình workflow:** mã ứng dụng, script build, file định nghĩa pipeline, policy, cấu hình triển khai và quy tắc phê duyệt.
- **Danh tính và thông tin xác thực:** token của hệ thống quản lý mã nguồn, khóa ký, credential truy cập registry, quyền truy cập cloud và secret của môi trường.
- **Runner và workspace:** máy hoặc container thực thi job, biến môi trường, file tạm, cache, log và dữ liệu còn sót lại sau job.
- **Dependency và công cụ build:** package, image nền, action/plugin, compiler, script cài đặt và nguồn tải xuống.
- **Artifact và bằng chứng build:** binary, image container, package, SBOM, chữ ký, provenance, kết quả kiểm tra và báo cáo phê duyệt.
- **Môi trường triển khai:** tài khoản dịch vụ, cluster, máy chủ, cấu hình runtime và dữ liệu vận hành.

Ranh giới tin cậy xuất hiện mỗi khi dữ liệu hoặc quyền hạn đi từ một miền kiểm soát sang miền khác. Một số ranh giới thường gặp:

| Ranh giới | Rủi ro điển hình | Yêu cầu bảo vệ |
|---|---|---|
| Pull request hoặc mã từ fork đi vào CI | Mã không đáng tin cậy tìm cách đọc secret hoặc sửa workflow. | Coi mã đóng góp là đầu vào không đáng tin; giới hạn quyền và không cấp secret nhạy cảm cho job này. |
| Workflow điều khiển runner | Thay đổi workflow có thể yêu cầu quyền vượt quá nhu cầu của job. | Review thay đổi workflow, bảo vệ nhánh và giới hạn quyền theo từng job. |
| Runner truy cập secret hoặc cloud | Tiến trình build có thể lấy credential rồi gửi ra ngoài. | Cấp danh tính ngắn hạn, phạm vi hẹp; cô lập runner và kiểm soát nơi secret được sử dụng. |
| Dependency đi vào môi trường build | Package hoặc action bị thay thế có thể chạy mã tùy ý. | Khóa phiên bản, xác minh nguồn và digest, quét dependency, hạn chế nguồn tải. |
| Artifact đi vào registry | Artifact bị ghi đè hoặc tráo đổi sau khi kiểm tra. | Lưu trữ bất biến, định danh bằng digest, ký và xác minh artifact. |
| Artifact được đưa vào môi trường triển khai | Artifact chưa được duyệt hoặc sai nguồn có thể chạy trong production. | Xác minh chữ ký, provenance, policy và phê duyệt trước khi triển khai. |

Tại mỗi ranh giới, cần xác thực danh tính, kiểm tra quyền, xác minh dữ liệu đầu vào và lưu lại bằng chứng. Không nên mặc định rằng một job đáng tin chỉ vì nó chạy bên trong hệ thống CI; mức tin cậy phải đến từ nguồn kích hoạt, danh tính thực thi, quyền được cấp và kết quả kiểm chứng.

## 3. Bảo đảm tính bí mật

Tính bí mật bảo vệ dữ liệu khỏi việc đọc hoặc tiết lộ trái phép. Trong pipeline, secret là tài sản dễ bị tổn thương nhưng không phải tài sản duy nhất. Mã nguồn riêng tư, cấu hình nội bộ, log build, tên dịch vụ, thông tin môi trường, artifact chưa phát hành và dữ liệu kiểm thử cũng có thể tiết lộ thông tin có giá trị.

### Các đường rò rỉ thường gặp

1. **Mã không đáng tin chạy trong job có secret.** Một pull request từ fork có thể sửa script build hoặc test để gửi biến môi trường ra mạng. Việc chỉ ẩn secret khỏi giao diện không ngăn được mã đang chạy đọc giá trị đó.
2. **Secret xuất hiện trong log hoặc artifact.** Lệnh debug, exception, dump môi trường, file cấu hình hoặc báo cáo kiểm thử có thể ghi lại credential. Cơ chế che chuỗi trong log chỉ là lớp hỗ trợ và có thể bỏ sót cách mã hóa hoặc biến đổi giá trị.
3. **Credential có phạm vi quá rộng hoặc tồn tại quá lâu.** Token dùng chung cho nhiều repository, quyền quản trị hoặc khóa dài hạn làm tăng thiệt hại khi bị lộ.
4. **Runner dùng lại workspace.** Job sau có thể đọc file tạm, cache hoặc thông tin xác thực còn sót từ job trước, nhất là khi nhiều mức tin cậy dùng chung máy thực thi.
5. **Quyền đọc artifact và log quá rộng.** Người hoặc job không tham gia phát hành vẫn có thể truy cập package riêng tư, log chứa dữ liệu nội bộ hoặc báo cáo nhạy cảm.

### Kiểm soát tính bí mật

- Không cấp secret production cho job xử lý mã từ fork hoặc nguồn chưa được tin cậy. Chia tách job kiểm tra mã đóng góp khỏi job cần quyền phát hành.
- Dùng secret manager hoặc cơ chế cấp credential theo danh tính workload. Ưu tiên token ngắn hạn, tự hết hạn và chỉ có quyền cần thiết cho một repository, một artifact hoặc một môi trường.
- Tách quyền đọc mã, ghi artifact, ký artifact và triển khai. Job build thông thường không cần quyền triển khai production; job triển khai thường chỉ cần đọc artifact đã được duyệt và quyền cập nhật đúng môi trường đích.
- Chỉ đưa secret vào bước thực sự cần nó, giới hạn thời gian tồn tại trong tiến trình, không in biến môi trường hoặc bật debug có thể làm lộ dữ liệu.
- Dùng runner dùng một lần hoặc workspace được làm sạch có thể kiểm chứng. Không chia sẻ runner có quyền cao giữa job đáng tin và job không đáng tin.
- Quét secret trong lịch sử mã, thay đổi mới, log và artifact. Khi phát hiện lộ secret, thu hồi hoặc xoay vòng credential, xác định phạm vi truy cập và kiểm tra log sử dụng.
- Giới hạn quyền đọc log và artifact theo vai trò. Áp dụng thời hạn lưu giữ phù hợp và loại bỏ dữ liệu nhạy cảm trước khi xuất bản báo cáo.

Che secret trong log không thay thế cho việc ngăn mã độc đọc secret. Biện pháp quan trọng nhất là không cấp dữ liệu nhạy cảm cho tiến trình không cần hoặc không đủ tin cậy để sử dụng dữ liệu đó.

## 4. Bảo đảm tính toàn vẹn

Tính toàn vẹn bảo đảm rằng mỗi đầu vào, bước biến đổi và đầu ra đều đúng với quy trình đã được phê duyệt. Trong CI/CD, cần bảo vệ cả **định nghĩa pipeline** lẫn **sản phẩm do pipeline tạo ra**. Một lần build thành công không tự chứng minh rằng mã nguồn, dependency, runner hay artifact đều đáng tin cậy.

### Những điểm có thể làm thay đổi kết quả

- **Nguồn mã và workflow:** người không có thẩm quyền sửa mã, script build, điều kiện chạy hoặc bước kiểm tra; workflow bị thay đổi để bỏ qua security gate.
- **Dependency và công cụ:** phiên bản package bị trôi theo tag có thể thay đổi, dependency bị chiếm quyền phát hành, hoặc action/plugin bên thứ ba bị thay thế.
- **Runner và cache:** tiến trình khác sửa file trong workspace, runner đã bị xâm nhập can thiệp vào kết quả build, hoặc cache chứa dữ liệu cũ hay độc hại.
- **Artifact:** package hoặc image bị ghi đè trong registry, tải nhầm phiên bản, hoặc artifact được kiểm tra khác với artifact cuối cùng đem triển khai.
- **Quy trình triển khai:** người dùng bỏ qua phê duyệt, thay đổi tham số triển khai, hoặc pipeline dùng credential có quyền vượt quá phạm vi công việc.

### Chuỗi kiểm soát toàn vẹn

**Bảo vệ nguồn và workflow.** Dùng nhánh được bảo vệ, review bắt buộc, quy tắc phê duyệt độc lập và quyền ghi tối thiểu. Thay đổi file workflow, script build, policy hoặc cấu hình phát hành cần được xem là thay đổi có ảnh hưởng đến chuỗi cung ứng phần mềm. Có thể yêu cầu chủ sở hữu phù hợp review các file nhạy cảm và lưu lịch sử thay đổi.

**Khóa và xác minh dependency.** Dùng lockfile, phiên bản cụ thể và checksum hoặc digest khi hệ sinh thái hỗ trợ. Với action, plugin và image build, ưu tiên tham chiếu bất biến như commit SHA hoặc digest thay vì tag có thể bị di chuyển. Quét lỗ hổng, kiểm tra license và tạo SBOM để ghi nhận thành phần được đưa vào sản phẩm. SBOM giúp mô tả thành phần; tự nó không chứng minh artifact chưa bị sửa đổi.

**Cô lập môi trường build.** Dùng runner tạm thời, giới hạn mạng và quyền hệ thống, tách workspace giữa các job có mức tin cậy khác nhau. Hạn chế cache dùng chung có quyền ghi; nếu sử dụng cache, cần xác định nguồn tạo, phạm vi chia sẻ và cách kiểm tra nội dung. Runner có quyền cao cần được quản lý như một thành phần hạ tầng quan trọng.

**Định danh artifact bằng digest.** Sau khi build, ghi nhận digest của artifact và lưu artifact trong registry có kiểm soát quyền ghi, chính sách bất biến hoặc cơ chế versioning chống ghi đè. Các bước kiểm tra và triển khai phải tham chiếu cùng digest. Không chỉ dựa vào tên tag như `latest` vì tag có thể trỏ sang nội dung khác theo thời gian.

**Tạo và xác minh provenance.** Provenance mô tả artifact được tạo từ nguồn nào, revision nào, workflow và builder nào, cùng các thông tin đầu vào liên quan. Attestation có chữ ký gắn bằng chứng đó với artifact. Trước khi phát hành, hệ thống cần xác minh chữ ký, danh tính builder, repository, revision và policy được chấp nhận. Chữ ký chỉ có ý nghĩa khi danh tính ký và quy tắc tin cậy được bảo vệ.

**Triển khai đúng artifact đã kiểm tra.** Thực hiện build một lần rồi promote cùng artifact qua các môi trường. Không build lại riêng cho production sau khi đã kiểm thử ở staging, vì bản build mới có thể có dependency hoặc nội dung khác. Mỗi lần triển khai phải kiểm tra digest, chữ ký, provenance, security gate và phê duyệt tương ứng.

## 5. Bảo đảm tính sẵn sàng

Tính sẵn sàng giúp đội ngũ có thể kiểm tra, build và triển khai khi cần. Pipeline không sẵn sàng có thể trì hoãn bản vá bảo mật, khiến lỗi nghiêm trọng tồn tại lâu hơn hoặc làm gián đoạn hoạt động phát hành. Mục tiêu không phải loại bỏ mọi sự cố, mà là giảm khả năng gián đoạn, giới hạn tác động và phục hồi có kiểm soát.

### Nguyên nhân gián đoạn

- Hàng đợi job tăng đột biến, runner hết dung lượng hoặc bị chiếm tài nguyên bởi job chạy quá lâu.
- Registry, kho package, dịch vụ quản lý mã nguồn, hệ thống xác thực hoặc dịch vụ cloud bên ngoài không khả dụng.
- Pipeline bị cấu hình sai, vòng lặp retry tạo tải lớn, cache lỗi hoặc artifact cần thiết bị xóa nhầm.
- Mã độc hoặc người dùng có quyền cao làm cạn tài nguyên, xóa runner, xóa artifact hoặc thay đổi cấu hình vận hành.
- Một thành phần dùng chung trở thành điểm lỗi duy nhất cho nhiều repository hoặc nhóm phát triển.

### Kiểm soát tính sẵn sàng

- Theo dõi độ dài hàng đợi, thời gian chờ runner, tỷ lệ job thất bại, thời gian build, lỗi truy cập registry và thời gian phục hồi. Đặt ngưỡng cảnh báo gắn với mức ảnh hưởng đến phát hành.
- Phân bổ runner theo mức tin cậy và mức ưu tiên. Giới hạn concurrency, thời gian chạy và tài nguyên cho job không đáng tin để một pull request bất thường không làm nghẽn toàn bộ hệ thống.
- Duy trì năng lực runner dự phòng và quy trình thay thế khi pool chính gặp sự cố. Runner tạm thời cần có khả năng được tạo lại từ cấu hình đã kiểm soát.
- Sử dụng mirror hoặc cache cho dependency phổ biến khi phù hợp, nhưng vẫn xác minh phiên bản và digest. Cache tăng tốc độ không được trở thành nguồn chân lý duy nhất hoặc đường bỏ qua kiểm tra toàn vẹn.
- Thiết kế timeout, retry có giới hạn và backoff cho lỗi tạm thời. Chỉ retry thao tác có thể lặp an toàn; tránh retry vô hạn hoặc lặp một bước triển khai không có tính idempotent.
- Sao lưu cấu hình quan trọng, policy, metadata phát hành và artifact cần giữ. Kiểm tra khả năng khôi phục định kỳ, bao gồm quyền truy cập và tính toàn vẹn của bản sao lưu.
- Chuẩn bị quy trình phát hành khẩn cấp có kiểm soát khi một dịch vụ CI phụ thuộc gặp sự cố. Quy trình dự phòng vẫn cần xác minh nguồn, artifact, phê duyệt và lưu dấu vết.

Định nghĩa mục tiêu phục hồi phù hợp với mức quan trọng của dịch vụ. RTO (Recovery Time Objective) xác định thời gian tối đa mong muốn để khôi phục; RPO (Recovery Point Objective) xác định mức dữ liệu có thể chấp nhận mất. Hai chỉ số này cần được kiểm chứng bằng diễn tập, không chỉ ghi trong tài liệu.

## 6. Đặt security gate xuyên suốt chuỗi thực thi

Security gate là điều kiện kiểm tra trước khi pipeline chuyển sang bước có mức rủi ro cao hơn. Gate nên gắn với tài sản và ranh giới tin cậy cụ thể, có kết quả máy đọc được và lưu bằng chứng. Không phải cảnh báo nào cũng cần chặn phát hành; tổ chức cần xác định trước mức độ nghiêm trọng, ngưỡng chấp nhận và người có quyền phê duyệt ngoại lệ. Các điều kiện cốt lõi như danh tính không hợp lệ, chữ ký sai hoặc artifact không khớp digest cần được xử lý theo chính sách từ chối mặc định.

| Giai đoạn | Gate và kiểm soát tiêu biểu | Bằng chứng cần lưu |
|---|---|---|
| Nhận thay đổi mã | Bảo vệ nhánh, review, kiểm tra quyền sửa workflow, quét secret. | Revision, người review, kết quả kiểm tra và trạng thái phê duyệt. |
| Kiểm tra dependency | Xác minh lockfile, nguồn package, digest, lỗ hổng và license. | Danh sách dependency, SBOM, báo cáo quét và ngoại lệ được duyệt. |
| Build | Runner cô lập, quyền tối thiểu, kiểm tra script, tạo artifact và provenance. | Danh tính builder, workflow, revision, tham số build và digest. |
| Đưa artifact vào registry | Kiểm tra digest, ký artifact hoặc attestation, áp dụng quyền ghi và chính sách lưu trữ. | Chữ ký, provenance, vị trí lưu trữ và lịch sử thao tác registry. |
| Triển khai | Xác minh artifact, policy, phê duyệt môi trường và quyền triển khai có phạm vi hẹp. | Người hoặc workload thực hiện, digest, môi trường đích, thời điểm và kết quả. |
| Vận hành sau triển khai | Theo dõi trạng thái, đối chiếu phiên bản thực tế và lưu dấu vết rollback. | Phiên bản đang chạy, sự kiện triển khai, cảnh báo và lịch sử phục hồi. |

Một gate chỉ hữu ích khi có chủ sở hữu, tiêu chí đạt/trượt và quy trình xử lý khi thất bại. Nếu cho phép ngoại lệ, cần ghi rõ lý do, phạm vi, người phê duyệt và thời hạn; ngoại lệ không nên tự động trở thành cấu hình vĩnh viễn.

## 7. Ví dụ luồng thực thi theo đặc quyền tối thiểu

Đoạn cấu hình khái niệm dưới đây minh họa cách tách job kiểm tra mã đóng góp, job build và job triển khai. Đây là YAML mô tả ý tưởng, không phải cấu hình có thể chạy trực tiếp trên một nền tảng CI cụ thể; tên trường và cơ chế cấp quyền cần được ánh xạ theo hệ thống đang sử dụng.

```yaml
pipeline:
  pull_request:
    trust: untrusted
    permissions:
      source: read
      secrets: none
      production: none

  validate:
    runner: ephemeral-isolated
    permissions:
      source: read
      artifact: none
    steps:
      - secret-scan
      - static-analysis
      - dependency-audit
      - test

  build:
    trigger: protected-branch-after-review
    requires: validate
    source-trust: reviewed
    runner: ephemeral-isolated
    permissions:
      source: read
      artifact: write-release-candidate
      production: none
    outputs:
      artifact: immutable-digest
      provenance: signed-attestation

  deploy:
    requires:
      - security-policy-pass
      - environment-approval
    permissions:
      artifact: read
      target-environment: deploy
    inputs:
      artifact: previously-built-digest
    checks:
      - verify-signature
      - verify-provenance
      - verify-policy
    audit:
      - actor
      - source-revision
      - artifact-digest
      - target-environment
      - result
```

Luồng này tạo ra một số ràng buộc rõ ràng:

- Job xử lý pull request không có secret hoặc quyền production, vì mã được kiểm tra có thể do bên ngoài đóng góp.
- Job validate chỉ cần đọc mã và chạy kiểm tra; nó không có quyền ghi artifact hoặc triển khai.
- Job build chỉ chạy từ nhánh đã được bảo vệ sau review, tạo artifact phát hành có digest và provenance nhưng không cần credential production.
- Job deploy chỉ đọc artifact đã tạo, xác minh bằng chứng và cần phê duyệt cho môi trường đích. Nó không tự build lại mã nguồn.
- Nhật ký triển khai ghi lại danh tính, revision, digest, môi trường và kết quả để hỗ trợ kiểm toán và điều tra sự cố.

Trong triển khai thực tế, cần kiểm tra cách nền tảng CI kế thừa quyền giữa workflow và job. Nếu quyền được cấp ở cấp workflow, hãy đặt mặc định ở mức thấp nhất rồi chỉ nâng quyền cho job cần thiết. Danh tính workload ngắn hạn qua OIDC hoặc cơ chế tương đương thường giảm nhu cầu lưu khóa cloud dài hạn trong hệ thống CI.

## 8. Kiểm toán bước triển khai và điều tra sự cố

Log build đơn lẻ chưa đủ để chứng minh một lần phát hành hợp lệ. Hồ sơ triển khai cần liên kết được **ai hoặc workload nào** thực hiện, **mã nguồn nào** được dùng, **artifact nào** được phát hành, **bằng chứng nào** đã được kiểm tra, **ai phê duyệt**, **triển khai vào đâu** và **kết quả ra sao**.

Một bản ghi kiểm toán nên có tối thiểu:

- Mã định danh lần chạy pipeline và workflow đã thực thi.
- Danh tính người khởi tạo, danh tính workload, repository và revision nguồn.
- Digest artifact, vị trí registry, chữ ký, provenance và kết quả xác minh.
- Kết quả security gate, các ngoại lệ được chấp nhận và thông tin phê duyệt.
- Môi trường đích, thời điểm, phiên bản trước/sau và trạng thái triển khai hoặc rollback.

Bản ghi cần có quyền ghi hạn chế, thời hạn lưu giữ phù hợp và khả năng truy vấn khi điều tra. Đồng bộ thời gian giữa các hệ thống giúp đối chiếu sự kiện. Không ghi secret thô vào audit log; hãy lưu danh tính hoặc tham chiếu credential đã được che an toàn. Khi xảy ra nghi vấn, đối chiếu revision, digest và provenance để xác định artifact nào đã được tạo và triển khai, sau đó thu hồi danh tính bị ảnh hưởng, cô lập runner hoặc credential liên quan và phát hành lại từ nguồn đã xác minh.

## 9. Tự kiểm tra mức bảo vệ CIA

Có thể dùng các câu hỏi sau trong review pipeline hoặc đánh giá định kỳ:

1. Job từ pull request hoặc fork có thể đọc secret, token ghi repository hay credential production không?
2. Mỗi job chỉ nhận đúng quyền và danh tính cần thiết cho nhiệm vụ của nó chưa?
3. Runner có được cô lập, làm sạch hoặc thay mới sau job không? Cache có phạm vi chia sẻ và kiểm tra nguồn rõ ràng không?
4. Workflow, script build, dependency và action/plugin có được review, khóa phiên bản và xác minh nguồn không?
5. Artifact có digest bất biến, chữ ký và provenance có thể xác minh không?
6. Artifact được triển khai có đúng digest đã qua kiểm tra và phê duyệt không?
7. Các security gate có tiêu chí đạt/trượt, chủ sở hữu và quy trình ngoại lệ rõ ràng không?
8. Có thể xác định ai hoặc workload nào đã triển khai revision và artifact nào vào từng môi trường không?
9. Runner, registry hoặc dịch vụ phụ thuộc gặp sự cố thì pipeline có phương án phục hồi đã kiểm thử không?
10. Log, artifact, SBOM và bằng chứng triển khai có quyền truy cập và thời hạn lưu giữ phù hợp không?

Nếu chưa trả lời được một câu hỏi, cần ghi nhận tài sản và ranh giới liên quan, xác định tác động đến CIA, rồi ưu tiên biện pháp giảm rủi ro theo mức độ ảnh hưởng. Việc bảo vệ pipeline CI/CD chỉ có hiệu quả khi các kiểm soát về bí mật, toàn vẹn và sẵn sàng được áp dụng xuyên suốt từ nguồn mã đến bước triển khai và có bằng chứng để kiểm toán.
