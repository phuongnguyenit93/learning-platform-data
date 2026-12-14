# Đánh đổi hiệu năng với mức cách ly và khả năng kiểm chứng

Cache và workspace giúp rút ngắn thời gian build bằng cách giữ lại dependency đã tải, kết quả biên dịch, file trung gian hoặc trạng thái làm việc giữa các bước và các lần chạy. Tuy nhiên, mỗi dữ liệu được giữ lại cũng tạo ra một đường truyền trạng thái giữa những lần thực thi. Nếu job không tin cậy có thể ghi dữ liệu mà job phát hành tin cậy khôi phục và sử dụng, cache trở thành kênh đầu độc. Nếu workspace được tái sử dụng, process, file cấu hình hoặc credential của lần chạy trước có thể ảnh hưởng lần chạy sau. Nếu xóa sạch mọi thứ sau mỗi job, pipeline an toàn và dễ kiểm chứng hơn nhưng có thể tốn thời gian tải dependency và biên dịch lại.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, thiết kế cache/workspace cần cân bằng ba mục tiêu: hiệu năng, cách ly theo mức độ tin cậy và khả năng chứng minh nguồn gốc dữ liệu được khôi phục. Không có một chính sách cache phù hợp cho mọi loại dữ liệu. Dependency archive bất biến có thể được chia sẻ theo trust domain với kiểm tra integrity; workspace chứa source và file thực thi thường cần cô lập theo run; artifact phát hành cần lưu trong kho riêng với digest, provenance và quyền ghi được kiểm soát. Tối ưu đúng là tái sử dụng dữ liệu có thể xác minh trong ranh giới phù hợp, đồng thời giữ cho job đặc quyền chỉ tiêu thụ đầu vào đã được chấp nhận.

## 1. Phân biệt cache, workspace và artifact

Ba khái niệm này thường bị gộp thành một thư mục hoặc một cơ chế lưu trữ, nhưng có mục đích và mức độ tin cậy khác nhau.

| Loại dữ liệu | Mục đích | Ví dụ | Cách quản lý phù hợp |
|---|---|---|---|
| Cache dependency | Tránh tải lại dữ liệu đầu vào | Package archive, module download, compiler package cache | Có key theo nguồn/phiên bản/toolchain, integrity và trust domain |
| Cache build | Tái sử dụng kết quả trung gian | Object file, incremental compilation, generated code | Gắn với source, compiler, flags, platform và builder context |
| Workspace | Cung cấp vùng làm việc cho một job | Source checkout, file tạm, output trung gian | Tách theo run/job, quyền truy cập riêng và cleanup rõ ràng |
| Artifact | Trao đổi hoặc phát hành đầu ra đã tạo | Binary, package, container image, installer | Lưu bất biến theo digest, provenance, chữ ký và retention |
| Evidence | Chứng minh quy trình và kết quả | SBOM, attestation, scan result, test report | Lưu tập trung, liên kết digest và quyền sửa/xóa tách biệt |

Cache là tối ưu hiệu năng, không phải nguồn sự thật về một bản dựng. Workspace là trạng thái thực thi, không phải nơi lưu bằng chứng phát hành lâu dài. Artifact là đầu ra cần được xác minh trước khi promote. Evidence mô tả artifact hoặc quy trình tạo artifact và cần được bảo vệ khỏi việc sửa đổi trái phép.

Không dùng cache để thay thế artifact registry. Không dùng workspace dùng chung để chuyển output giữa job có mức tin cậy khác nhau. Không coi việc khôi phục cache thành công là bằng chứng package trong cache an toàn.

## 2. Ba mục tiêu cần cân bằng

### 2.1. Hiệu năng

Cache có thể giảm thời gian:

- Tải dependency từ registry hoặc mirror.
- Cài package và tạo môi trường công cụ.
- Biên dịch các module không thay đổi.
- Chạy bước phân tích tĩnh cần dữ liệu trung gian.
- Tạo image layer hoặc bundle có thể tái sử dụng.

Đo hiệu năng bằng thời gian thực tế của từng giai đoạn, tỷ lệ cache hit, dung lượng cache, thời gian khôi phục, thời gian xác minh và chi phí lưu trữ/network. Một cache có tỷ lệ hit cao chưa chắc có lợi nếu restore chậm, chứa nhiều file không dùng hoặc làm tăng thời gian kiểm tra.

### 2.2. Cách ly

Cách ly ngăn dữ liệu hoặc hành động của một job ảnh hưởng đến job khác. Các ranh giới thường cần tách:

- Pull request từ fork và mã chưa được review.
- Branch phát triển và branch được bảo vệ.
- Build/test và publish/sign/deploy.
- Repository hoặc dự án thuộc các nhóm khác nhau.
- Môi trường staging và production.
- Runner ephemeral và runner có quyền truy cập mạng nội bộ.

Một job có quyền ghi cache không nên có khả năng thay dữ liệu mà job đặc quyền sẽ thực thi. Một workspace chứa secret hoặc source riêng tư không nên được mount cho job không liên quan.

### 2.3. Khả năng kiểm chứng

Khả năng kiểm chứng trả lời các câu hỏi:

- Dữ liệu cache được tạo bởi repository, run và builder nào?
- Key cache đại diện cho những đầu vào nào?
- Nội dung khôi phục có khớp digest hoặc manifest được ghi nhận không?
- Cache có bị ghi bởi một trust domain thấp hơn không?
- Artifact cuối có được tạo từ dependency và build output đã xác minh không?
- Kết quả scan, SBOM và provenance có tham chiếu đúng digest không?

Nếu không thể chứng minh nguồn gốc cache hoặc tính toàn vẹn của nội dung khôi phục, coi cache đó là dữ liệu không tin cậy và tạo lại từ nguồn đã được phê duyệt.

## 3. Phân loại dữ liệu theo khả năng tái tạo và mức độ nhạy cảm

Không phải dữ liệu nào cũng cần giữ lâu hoặc được chia sẻ rộng. Phân loại trước khi chọn cache strategy.

| Dữ liệu | Khả năng tái tạo | Rủi ro khi bị thay đổi | Chính sách gợi ý |
|---|---|---|---|
| Package archive có digest từ registry tin cậy | Cao | Cài mã độc hoặc dependency sai | Cache theo digest/lockfile và nguồn; xác minh integrity khi khôi phục |
| Compiler/toolchain đã pin | Cao | Thay công cụ build và kết quả | Dùng image/toolchain chuẩn có digest; quyền ghi hạn chế |
| Object file/incremental build | Cao | Làm sai đầu ra hoặc thực thi mã trung gian | Cache riêng theo builder context; xác minh key và chỉ nhận từ nguồn phù hợp |
| Source checkout | Cao từ commit | Thay source được build | Checkout theo commit SHA; workspace riêng theo job |
| File tạm hoặc credential | Thường có thể tạo lại | Lộ secret hoặc chiếm quyền | Không cache; xóa sau job và revoke nếu cần |
| Artifact phát hành | Không nên tái tạo ngầm | Phát hành sai binary/package | Lưu bất biến theo digest và provenance |
| SBOM/provenance/scan evidence | Có thể tạo lại nhưng cần lưu lịch sử | Mất khả năng kiểm toán hoặc gắn nhầm artifact | Lưu tập trung, bất biến và gắn subject digest |

Một số cache build có thể chứa binary thực thi. Khi đó, nó có rủi ro gần với artifact hơn cache dependency thuần túy. Phân loại theo nội dung thực tế, không chỉ theo tên thư mục hoặc tên tính năng của công cụ.

## 4. Chia cache theo trust domain

Trust domain là nhóm job có mức tin cậy và quyền tương đương, có thể chia sẻ dữ liệu mà không làm giảm ranh giới bảo mật. Tối thiểu nên phân biệt:

1. **Untrusted:** pull request từ fork, branch chưa review, mã contributor chưa được chấp nhận.
2. **Reviewed development:** mã đã qua review nhưng chưa đủ điều kiện phát hành.
3. **Protected build:** source từ branch/tag được bảo vệ, builder được quản lý và workflow đã phê duyệt.
4. **Release/sign/deploy:** job có quyền ghi registry, ký hoặc cập nhật môi trường.

Không để job untrusted ghi cache được job release khôi phục. Việc cho phép đọc cache giữa các trust domain cũng cần đánh giá: nội dung cache có thể chứa source riêng tư, binary nội bộ hoặc metadata tiết lộ thông tin. Nếu chia sẻ read-only, cần bảo đảm dữ liệu không chứa secret và được xác minh trước khi sử dụng.

Mỗi trust domain nên có namespace hoặc storage boundary riêng, quyền ghi được cấp cho producer tương ứng và chính sách retention độc lập. Không dựa duy nhất vào tên branch trong cache key để tạo cách ly nếu hệ thống lưu trữ không thực thi quyền truy cập theo namespace.

## 5. Thiết kế cache key có thể giải thích và tái lập

Cache key cần đại diện cho những yếu tố có thể làm thay đổi nội dung cache. Key quá rộng tạo cache hit sai ngữ cảnh; key quá hẹp làm giảm hiệu quả tái sử dụng.

Các thành phần thường cần cân nhắc:

- Trust domain và repository/project ID.
- Hệ điều hành, kiến trúc CPU và phiên bản runtime.
- Phiên bản compiler, package manager và build tool.
- Lockfile hash hoặc dependency manifest hash.
- Build flags, target platform và cấu hình có ảnh hưởng đầu ra.
- Phiên bản base image hoặc toolchain image digest.
- Schema/version của định dạng cache.

Ví dụ key minh họa:

~~~text
protected-build/
  repository-id/
  linux-amd64/
  toolchain-image-digest/
  package-manager-version/
  lockfile-sha256/
  cache-schema-v3
~~~

Không đưa secret, token hoặc dữ liệu nhạy cảm vào cache key. Key có thể xuất hiện trong log, UI hoặc metadata lưu trữ. Nếu cần phân tách theo môi trường, dùng nhãn hoặc namespace không tiết lộ thông tin nhạy cảm.

### 5.1. Restore prefix và fallback

Một số hệ thống cho phép restore theo prefix khi không tìm thấy key chính xác. Cơ chế này tăng cache hit nhưng có thể khôi phục dữ liệu từ một phiên bản hoặc trust domain khác nếu prefix quá rộng.

Quy tắc:

- Giữ trust domain trong mọi key và restore prefix.
- Không fallback từ untrusted sang protected hoặc từ repository khác.
- Không dùng một prefix chung cho nhiều phiên bản compiler hoặc package manager có định dạng cache không tương thích.
- Khi fallback, xác minh lại manifest, digest và version trước khi dùng nội dung.
- Nếu không xác minh được nguồn cache, bỏ cache và tạo lại.

Fallback chỉ là tối ưu tìm dữ liệu gần đúng; không phải cơ chế quyết định dữ liệu nào đáng tin.

## 6. Quyền đọc và ghi cache phải được thiết kế riêng

Cache poisoning thường xảy ra khi một producer có quyền ghi dữ liệu mà consumer có quyền cao hơn tin tưởng. Vì vậy, cần xác định ai có thể tạo cache, ai có thể thay thế cache, ai có thể xóa cache và ai được phép khôi phục.

| Vai trò | Quyền phù hợp |
|---|---|
| Job untrusted | Không ghi cache dùng chung với job tin cậy; nếu cần cache riêng, namespace độc lập và không promote tự động |
| Job development đã review | Ghi cache development trong phạm vi repository/trust domain |
| Protected builder | Ghi cache protected theo key và policy đã xác minh |
| Release job | Đọc đầu vào đã xác minh; không cần quyền sửa cache build chung |
| Cache administrator | Quản lý retention, purge và policy; hoạt động được audit |

Nếu nền tảng không hỗ trợ quyền read-only hoặc ACL chi tiết cho cache, không giả định rằng workflow YAML có thể tạo được ranh giới đó. Hãy dùng namespace/storage khác, cache service riêng hoặc tắt chia sẻ cache giữa các trust domain.

Không cho release job ghi ngược kết quả của một cache dùng chung mà các job ít tin cậy cũng có thể cập nhật. Tách cache producer và consumer; ưu tiên cache bất biến theo key, không overwrite key đã phát hành.

## 7. Workspace nên có vòng đời ngắn và ranh giới theo job

Workspace chứa dữ liệu đang được xử lý, nên thường gắn với một run/job cụ thể:

- Tạo workspace mới từ source commit xác định.
- Dùng quyền file tối thiểu và user không đặc quyền.
- Không mount workspace của job trước vào job sau.
- Không để process nền hoặc daemon của job tồn tại ngoài phạm vi quản lý.
- Chỉ chuyển file cần thiết sang artifact store hoặc output channel có kiểm soát.
- Xóa workspace sau khi evidence/artifact cần giữ đã được chuyển đi.

Nếu cần chia sẻ file giữa các step trong cùng job, dùng workspace của job đó với quyền hạn phù hợp. Nếu cần chuyển giữa job, dùng artifact handoff có digest, manifest và producer identity thay vì dùng một thư mục chung có quyền ghi.

Workspace persistent có thể hữu ích cho tác vụ dài hoặc toolchain nặng, nhưng cần snapshot/reset từ baseline đã xác minh. Không để job không tin cậy sửa workspace persistent mà job phát hành sẽ sử dụng. Khi không thể chứng minh trạng thái sạch, tái tạo workspace hoặc runner từ nguồn chuẩn.

## 8. Cache dependency và cache build có mức rủi ro khác nhau

### 8.1. Cache dependency

Cache dependency thường chứa archive hoặc package đã tải. Có thể tái sử dụng an toàn hơn nếu:

- Package được chọn từ registry/mirror đã phê duyệt.
- Lockfile cố định phiên bản và nguồn.
- Integrity hash được kiểm tra khi fetch hoặc restore.
- Cache key bao gồm lockfile hash, platform và toolchain liên quan.
- Lifecycle script không được chạy trong job có secret hoặc quyền phát hành.
- Cache không bị ghi bởi trust domain thấp hơn.

Integrity hash chứng minh nội dung khớp với giá trị tham chiếu, không chứng minh package vô hại. Dependency mới hoặc thay đổi version vẫn cần review, scan và policy riêng.

### 8.2. Cache build

Cache build có thể chứa object file, generated source, compiler output hoặc metadata mà build tool sẽ tiêu thụ. Rủi ro phụ thuộc việc build tool có xác minh cache entry hay không và liệu đầu vào cache có thể được sửa.

Gắn cache với source revision hoặc input hash, compiler/toolchain digest, flags, target architecture và build schema. Nếu build tool không cung cấp tính toàn vẹn hoặc cache key đủ mạnh, chỉ chia sẻ trong cùng trust domain hoặc tắt cache cho bước nhạy cảm. Với build cần mức đảm bảo cao, thực hiện clean build độc lập để đối chiếu.

## 9. Dùng cache mà vẫn giữ khả năng kiểm chứng

Cache có thể được dùng mà không làm mất khả năng truy vết nếu pipeline lưu metadata của producer và consumer:

- Cache key đầy đủ và namespace.
- Digest hoặc manifest nội dung khi được hỗ trợ.
- Repository, run ID, job ID và trust domain của producer.
- Commit SHA, workflow revision và builder identity.
- Toolchain, package manager, lockfile hash và build flags.
- Thời điểm tạo, thời điểm khôi phục và chính sách expiration.
- Kết quả integrity verification và cache fallback path.

Khi khôi phục cache, ghi nhận key thực tế được tìm thấy, không chỉ key được yêu cầu. Nếu restore fallback sang key cũ, evidence phải cho biết rõ nguồn đó. Khi cache bị purge hoặc invalidated, lưu lý do và actor thực hiện.

Cache service nên cung cấp immutable object hoặc version ID nếu có. Nếu object có thể bị ghi đè mà không có lịch sử, khả năng điều tra và chứng minh nguồn gốc giảm đáng kể. Với dữ liệu quan trọng, dùng content-addressed storage hoặc manifest có chữ ký/digest.

## 10. Ví dụ cấu hình cache theo trust domain

Ví dụ YAML dưới đây là pseudocode để minh họa các thuộc tính cần có. Tên action và input không đại diện cho một provider cụ thể. Cần ánh xạ sang cơ chế cache thật của nền tảng và xác nhận quyền đọc/ghi ở storage layer.

~~~yaml
cache:
  namespace: protected-build/repository-123
  trust_domain: protected
  key:
    - linux-amd64
    - toolchain-image-sha256
    - package-manager-v5
    - lockfile-sha256
    - cache-schema-v3
  restore_prefixes:
    - protected-build/repository-123/linux-amd64/toolchain-image-sha256/
  writer_policy:
    allowed_workflows:
      - protected-build
    require_protected_ref: true
  consumer_policy:
    allowed_trust_domains:
      - protected
  verify:
    manifest: required
    integrity: required
    producer_metadata: required
~~~

Pseudocode này mô tả ý định policy, không tự thực thi ACL. Nếu cache provider không thể xác minh producer metadata hoặc enforce writer policy, cần đặt boundary ở storage account/project riêng hoặc không chia sẻ cache với job đặc quyền.

Một job untrusted nên dùng namespace riêng hoặc chạy không cache. Không đưa cache do job đó tạo vào namespace protected chỉ vì pipeline đã chạy xong hoặc test pass.

## 11. Quyết định khi nào nên dùng cache và khi nào nên clean build

Không cần tắt mọi cache để đạt mức bảo mật tốt. Cần đánh giá rủi ro của từng loại dữ liệu và giá trị hiệu năng thực tế.

| Tình huống | Lựa chọn gợi ý | Lý do |
|---|---|---|
| Dependency archive có lockfile và integrity hash | Dùng cache trong cùng trust domain | Nội dung có thể xác minh và tái tạo |
| Compiler cache từ protected builder có key đầy đủ | Dùng có kiểm soát, theo dõi producer | Tăng tốc nhưng vẫn gắn với toolchain và đầu vào |
| Cache được ghi bởi pull request/fork | Không dùng trong release path | Producer chưa được tin cậy |
| Workspace chứa secret hoặc file tạm | Không chia sẻ giữa job; xóa sau run | Tránh rò rỉ và trạng thái tồn dư |
| Build có yêu cầu reproducibility cao | Thực hiện clean build độc lập hoặc so sánh | Phát hiện cache ảnh hưởng kết quả |
| Cache không có metadata hoặc không xác minh được | Bỏ cache và tạo lại | Không đủ bằng chứng về nguồn gốc |
| Cache restore chậm hơn tải lại | Không dùng cache đó | Không mang lại lợi ích hiệu năng |
| Artifact đã được phát hành | Dùng artifact store bất biến | Cần digest, provenance và retention |

Với bước ký, release hoặc deploy, ưu tiên artifact bất biến đã được xác minh thay vì khôi phục build cache rồi tiếp tục tạo output trong job đặc quyền. Nếu phải dùng cache để tạo artifact, builder và cache phải nằm trong cùng trust domain, có metadata và có bước kiểm tra đầu ra độc lập.

## 12. Đo hiệu quả mà không bỏ qua chi phí bảo mật

Theo dõi ít nhất các chỉ số:

- Cache hit/miss theo loại cache và trust domain.
- Thời gian resolve, fetch, restore, install, compile và verify.
- Dung lượng cache, số object hết hạn và chi phí lưu trữ.
- Tỷ lệ cache bị từ chối do sai digest, sai producer hoặc key không tương thích.
- Số lần fallback và nguồn cache fallback thực tế.
- Tỷ lệ build phải clean lại do cache không hợp lệ.
- Thời gian cleanup workspace và runner.
- Số lần job untrusted cố ghi hoặc đọc namespace không được phép.
- Tỷ lệ artifact có provenance/SBOM và digest cuối được xác minh.

Đánh giá lợi ích theo tổng thời gian pipeline và chi phí vận hành, không chỉ theo phần trăm hit. Một cache có hit rate cao nhưng làm tăng thời gian xác minh hoặc gây nhiều lần build lại có thể không đáng giữ. Một cache nhanh nhưng không có ranh giới writer/consumer rõ ràng có thể tạo ra rủi ro lớn hơn phần thời gian tiết kiệm.

## 13. Xử lý cache không đáng tin hoặc có dấu hiệu bị đầu độc

Khi cache có nội dung sai digest, producer bất thường hoặc hành vi build không giải thích được:

1. Ngừng khôi phục cache liên quan và chặn writer có thể đã tạo object.
2. Ghi lại namespace, key, object/version ID, producer run/job, commit và thời điểm.
3. Quarantine object để điều tra; không overwrite hoặc xóa trước khi bảo toàn evidence cần thiết.
4. Kiểm tra các job đã khôi phục cache và artifact được tạo từ cache đó.
5. Thu hồi credential nếu producer job có thể đã đọc secret hoặc token.
6. Purge object bị ảnh hưởng và các derived cache có liên quan sau khi evidence được bảo toàn.
7. Tạo lại cache từ registry/source đã xác minh hoặc thực hiện clean build trên runner sạch.
8. Xác minh artifact bằng digest, scan, SBOM và provenance trước khi publish/deploy.
9. Sửa ACL, key design, trust domain hoặc fallback policy gây ra vấn đề.

Nếu cache chứa binary hoặc generated source đã được job đặc quyền thực thi, đánh giá các hành động của job đó như một sự cố có thể ảnh hưởng đến credential và tài nguyên mà job truy cập được.

## 14. Checklist đánh đổi hiệu năng, cách ly và khả năng kiểm chứng

- [ ] Cache, workspace, artifact và evidence được phân loại riêng.
- [ ] Trust domain của producer và consumer được xác định.
- [ ] Job untrusted không ghi cache mà job protected/release khôi phục.
- [ ] Cache key bao gồm trust domain, repository, platform, toolchain và input hash phù hợp.
- [ ] Restore prefix không vượt qua ranh giới trust domain hoặc repository.
- [ ] Cache object có digest/manifest hoặc cơ chế integrity phù hợp.
- [ ] Producer metadata, run ID, commit SHA và builder identity được ghi nhận.
- [ ] Cache dependency và cache build có policy riêng theo rủi ro.
- [ ] Workspace được tách theo job/run; không chia sẻ file tạm hoặc secret.
- [ ] Artifact được chuyển qua store bất biến theo digest, không dùng cache làm kênh phát hành.
- [ ] Release job chỉ dùng cache/đầu vào từ nguồn đã xác minh và không có quyền ghi cache chung không cần thiết.
- [ ] Có clean-build hoặc kiểm tra đối chiếu cho bước nhạy cảm.
- [ ] Có quy trình quarantine, purge, rebuild và điều tra cache poisoning.
- [ ] Đo cache hit, thời gian restore/verify và chi phí tổng thể để xác nhận lợi ích thực tế.

## Kết luận

Cache và workspace có thể tăng tốc pipeline mà vẫn giữ được ranh giới tin cậy nếu dữ liệu được phân loại, phân vùng và xác minh theo nguồn tạo. Dependency archive có integrity và nguồn tin cậy thường phù hợp để cache trong cùng trust domain; workspace chứa source, file tạm hoặc secret cần gắn với từng job; cache build cần key phản ánh toolchain và đầu vào; artifact phát hành phải được lưu riêng theo digest cùng provenance. Không để job untrusted ghi dữ liệu mà job đặc quyền sẽ thực thi. Khi không thể xác minh producer, nội dung hoặc quyền ghi, bỏ cache và tạo lại từ nguồn sạch. Hiệu năng chỉ là lợi ích khi pipeline vẫn chứng minh được dữ liệu được khôi phục thuộc đúng lần chạy, builder và mức tin cậy.
