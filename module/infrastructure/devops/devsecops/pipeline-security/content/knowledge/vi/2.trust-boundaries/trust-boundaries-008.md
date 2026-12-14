# Thay đổi mức tin cậy khi chuyển artifact hoặc thông tin giữa các job

Trong pipeline CI/CD, các job thường trao đổi dữ liệu để phối hợp kiểm thử, xây dựng, đóng gói và triển khai. Dữ liệu có thể là file artifact, báo cáo quét, giá trị đầu ra, manifest, image, cache hoặc thông tin commit. Việc một job tạo ra dữ liệu không có nghĩa job tiếp theo có thể tin dữ liệu đó vô điều kiện. Khi dữ liệu đi qua ranh giới giữa hai job, mức tin cậy phải được đánh giá lại theo nguồn tạo, quyền của job tạo, cách dữ liệu được lưu chuyển và mục đích sử dụng ở job nhận.

Điểm cần bảo vệ là mối quan hệ giữa dữ liệu và quyền thực thi. Một job kiểm thử pull request có thể chạy mã do người ngoài đóng góp kiểm soát. Nếu job phát hành lấy artifact, cache hoặc giá trị đầu ra do job đó tạo rồi dùng chúng trong ngữ cảnh có secret hay quyền ghi production, dữ liệu chưa tin cậy đã vượt qua ranh giới và có thể điều khiển một thao tác đặc quyền. Vì vậy, pipeline phải xác minh dữ liệu ở mỗi lần chuyển giao, giới hạn cách job nhận sử dụng dữ liệu và giữ lại bằng chứng để truy nguyên.

## 1. Chuyển dữ liệu giữa job là một lần chuyển ranh giới tin cậy

Không nên xem các job trong cùng một workflow là một miền tin cậy đồng nhất. Mỗi job có thể chạy trên runner khác, với danh tính, quyền, secret, network và đầu vào khác nhau. Một job đọc mã nguồn công khai có mức rủi ro khác job ký artifact hoặc triển khai production. Ranh giới tin cậy xuất hiện khi job sau nhận dữ liệu từ job trước, đặc biệt khi mức quyền của job nhận cao hơn.

Ví dụ, job A chạy kiểm thử trên pull request từ fork. Job này có thể đọc nội dung do người đóng góp kiểm soát, tạo báo cáo và file build. Job B chạy sau khi mã được hợp nhất, có quyền ghi registry. Nếu B tải file từ A chỉ dựa trên tên artifact hoặc ID run do dữ liệu đầu vào cung cấp, B có thể nhận nhầm dữ liệu của một lần chạy không đáng tin. Nếu B thực thi script, plugin hoặc binary bên trong file đó, rủi ro còn tăng lên vì dữ liệu đã trở thành mã thực thi trong job có quyền cao.

Một lần chuyển giao cần được xem xét theo ít nhất sáu thuộc tính:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Nguồn gốc | Job, workflow, repository, commit và sự kiện nào đã tạo dữ liệu? |
| Tính toàn vẹn | Dữ liệu có bị thay đổi, ghi đè hoặc tráo đổi trong quá trình lưu chuyển không? |
| Tính xác thực | Có bằng chứng đáng tin rằng đúng producer đã tạo dữ liệu này không? |
| Phạm vi và quyền | Job nhận được phép đọc, phân tích, thực thi hay triển khai dữ liệu đến mức nào? |
| Tính mới | Dữ liệu thuộc lần chạy hiện tại hay có thể là dữ liệu cũ được phát lại? |
| Cấu trúc và ngữ nghĩa | Dữ liệu có đúng định dạng, schema và ý nghĩa mà job nhận mong đợi không? |

Một digest đúng chỉ hỗ trợ kiểm tra tính toàn vẹn. Nó không chứng minh ai tạo dữ liệu hoặc dữ liệu có an toàn. Tương tự, một chữ ký hợp lệ chỉ có giá trị khi danh tính ký và điều kiện cấp quyền ký được tin cậy. Các thuộc tính này phải được đánh giá cùng nhau.

## 2. Nhận diện các loại dữ liệu đi qua ranh giới job

Các cơ chế truyền dữ liệu có đặc tính bảo mật khác nhau. Phân biệt chúng giúp chọn cách kiểm soát phù hợp.

| Loại dữ liệu | Công dụng thường gặp | Rủi ro khi chuyển giữa job |
|---|---|---|
| Artifact dạng file | Binary, package, báo cáo, bundle hoặc file cấu hình | File bị tráo, bị ghi đè, có nội dung độc hại hoặc đến từ run khác |
| Job output | Trạng thái, version, đường dẫn, digest, tên image hoặc giá trị điều khiển | Giá trị do đầu vào không tin cậy điều khiển có thể gây injection hoặc đổi luồng triển khai |
| Cache | Dependency đã tải, kết quả build, thư mục trung gian | Cache poisoning, phục hồi file cũ hoặc chia sẻ dữ liệu giữa miền tin cậy |
| Workspace hoặc volume dùng chung | Chia sẻ file trực tiếp giữa các bước/job | Job sau đọc dữ liệu còn sót, file bị thay thế hoặc quyền truy cập quá rộng |
| Báo cáo kiểm tra | Kết quả SAST, SCA, test, scan container hoặc policy | Báo cáo giả, thiếu, cũ hoặc không gắn với artifact đang phát hành |
| Manifest và metadata | Danh sách file, version, commit, digest, dependency | Metadata bị giả mạo hoặc không khớp với nội dung thực tế |
| Container image | Môi trường chạy hoặc artifact đóng gói | Image tag bị thay đổi, image đến từ registry không tin cậy hoặc chứa mã không được kiểm tra |

Artifact thường được lưu trữ và tải xuống như một đơn vị. Job output thường là dữ liệu nhỏ dùng để điều phối. Cache được tối ưu cho hiệu năng và có thể được tái sử dụng giữa nhiều lần chạy. Không nên dùng cache như kênh phát hành artifact có tính xác thực; cũng không nên xem job output là bằng chứng nguồn gốc chỉ vì nền tảng CI truyền giá trị đó tự động.

## 3. Phân loại mức tin cậy của producer và consumer

Trước khi thiết kế cơ chế truyền dữ liệu, hãy xác định ai kiểm soát đầu vào của producer và quyền của consumer. Có thể phân nhóm tham khảo như sau:

| Nhóm producer | Đặc điểm | Mức tin cậy cần áp dụng cho dữ liệu đầu ra |
|---|---|---|
| Job từ pull request ngoài hoặc fork | Mã, test, script và một phần cấu hình có thể do người ngoài kiểm soát | Không tin cậy; chỉ dùng cho phân tích hoặc kiểm thử trong môi trường cô lập |
| Job từ nhánh nội bộ chưa được bảo vệ | Người có quyền ghi nhánh có thể thay đổi đầu vào hoặc workflow | Tin cậy có điều kiện theo quyền thành viên, review và chính sách nhánh |
| Job từ nhánh được bảo vệ | Commit và workflow đã qua các điều kiện review được quy định | Có thể tin cậy hơn nếu xác minh đúng commit, workflow và danh tính chạy |
| Job phát hành có danh tính ký hoặc xuất bản được kiểm soát | Được phép tạo bằng chứng hoặc ghi registry theo chính sách | Chỉ tin cậy trong phạm vi quyền và điều kiện đã xác minh |

Mức tin cậy của dữ liệu không tự tăng chỉ vì nó được chuyển qua một artifact store nội bộ. Nơi lưu trữ có thể bảo vệ dữ liệu khỏi sửa đổi ngoài ý muốn, nhưng không tự biến dữ liệu do producer không đáng tin tạo ra thành dữ liệu đáng tin. Consumer cần biết nguồn thực sự của dữ liệu, không chỉ vị trí tải xuống.

Một quy tắc thực tế là không để job có quyền cao hơn thực thi nội dung được tạo từ job có mức tin cậy thấp hơn. Nếu cần dùng kết quả từ job không tin cậy, consumer nên coi nó là dữ liệu thụ động: phân tích bằng parser an toàn, giới hạn kích thước và định dạng, không chạy script đi kèm, không nạp plugin từ file và không dùng nội dung đó để quyết định cấp secret hoặc quyền triển khai.

## 4. Luồng chuyển giao an toàn

Quy trình chuyển giao cần xác minh danh tính producer, gắn dữ liệu với một lần chạy cụ thể, kiểm tra nội dung và giới hạn thao tác của consumer. Sơ đồ dưới đây mô tả một luồng tổng quát:

```mermaid
flowchart TD
    A[Job producer] --> B[Tạo artifact và metadata]
    B --> C[Lưu artifact bất biến]
    C --> D[Consumer xác định đúng run và producer]
    D --> E{Nguồn và quyền hợp lệ?}
    E -- Không --> X[Từ chối và ghi log]
    E -- Có --> F[Kiểm tra digest, chữ ký và provenance]
    F --> G{Nội dung đúng schema và chính sách?}
    G -- Không --> X
    G -- Có --> H[Consumer dùng dữ liệu trong phạm vi cho phép]
    H --> I[Ghi bằng chứng tiếp nhận và xử lý]
```

Trình tự cụ thể có thể khác theo nền tảng, nhưng cần giữ các nguyên tắc sau:

1. Producer tạo dữ liệu từ đầu vào đã xác định và ghi metadata về nguồn.
2. Hệ thống lưu trữ cấp định danh cho artifact, giới hạn quyền ghi và tránh ghi đè.
3. Consumer chọn đúng run, repository, workflow và producer theo chính sách đã định.
4. Consumer xác minh tính toàn vẹn, chữ ký hoặc provenance khi mức rủi ro yêu cầu.
5. Consumer kiểm tra cấu trúc, kích thước, loại file và các trường dữ liệu trước khi sử dụng.
6. Consumer chỉ thực hiện thao tác đã được cấp quyền; mọi quyết định nhạy cảm đều được kiểm tra độc lập.
7. Kết quả xác minh và quyết định chấp nhận hoặc từ chối được ghi vào log kiểm toán.

Nếu một bước xác minh không có kết quả, trạng thái phải được coi là chưa xác định. Không chuyển trạng thái đó thành thành công mặc định chỉ để pipeline tiếp tục.

## 5. Gắn artifact với đúng lần chạy và nguồn tạo

Tên artifact thường do workflow đặt và có thể lặp lại qua nhiều lần chạy. Một tên như `release-package` không đủ để xác định artifact nào được tải. Consumer phải ràng buộc việc tải với định danh của lần chạy đã được xác minh, repository, workflow, job producer và commit nguồn. Cần tính đến lần chạy lại (rerun), vì cùng một run có thể có nhiều attempt hoặc tạo ra dữ liệu ở những thời điểm khác nhau.

Metadata tối thiểu nên bao gồm:

- Repository hoặc project định danh producer.
- Commit SHA và ref nguồn; với pull request cần ghi nhận cả ref nguồn và commit được kiểm tra.
- Loại sự kiện kích hoạt, chẳng hạn pull request, push trên nhánh được bảo vệ hay tag phát hành.
- Workflow ID hoặc revision, job producer, run ID và run attempt.
- Tên artifact, loại nội dung, kích thước và digest của file.
- Thời điểm tạo, phiên bản công cụ build và thông tin builder nếu có.
- Danh tính hoặc attestation xác nhận nguồn tạo theo chính sách của hệ thống.

Consumer cần lấy các thuộc tính dùng để quyết định quyền từ nguồn có thể xác minh, ví dụ metadata do nền tảng CI cung cấp hoặc attestation được kiểm chứng. Không lấy commit, run ID hay tên workflow từ một file JSON do chính artifact không tin cậy cung cấp rồi dùng chúng làm căn cứ xác thực. Metadata bên trong artifact hữu ích để mô tả, nhưng phải được đối chiếu với nguồn độc lập.

Nếu nền tảng cho phép tải artifact theo run ID, hãy ràng buộc run ID với sự kiện, repository và workflow được chấp nhận. Không tải “artifact mới nhất” từ một nhánh chung khi pipeline phát hành cần một artifact gắn với commit cụ thể. Không để đầu vào của pull request tùy ý chọn run hoặc artifact sẽ được job có quyền cao sử dụng.

## 6. Kiểm tra tính toàn vẹn, chữ ký và provenance

Digest mật mã giúp phát hiện nội dung thay đổi. Producer hoặc hệ thống lưu trữ có thể ghi digest, còn consumer tính lại digest từ file tải về rồi so sánh. Digest phải gắn với đúng định danh artifact; nếu digest và file cùng đến từ một nguồn không đáng tin, kẻ tấn công có thể thay cả hai. Vì vậy, với artifact có thể đi vào phát hành, cần lấy digest từ metadata hoặc attestation được xác thực theo một kênh tin cậy.

Chữ ký xác nhận một danh tính đã ký dữ liệu hoặc digest. Consumer cần xác minh chuỗi tin cậy, danh tính ký, phạm vi quyền và điều kiện phát hành khóa. Không chỉ kiểm tra rằng “chữ ký hợp lệ”; cần kiểm tra signer có phải workflow hoặc builder được phép tạo loại artifact này hay không. Nếu khóa ký dùng chung quá rộng hoặc runner có thể yêu cầu ký tùy ý, chữ ký hợp lệ vẫn có thể che giấu nguồn tạo không đáng tin.

Provenance mô tả cách artifact được tạo, bao gồm nguồn, builder, quy trình và các tham số quan trọng. Attestation có thể đóng gói provenance cùng chữ ký để consumer xác minh. Chính sách có thể yêu cầu artifact được tạo từ commit đã hợp nhất, workflow revision được phê duyệt, builder được quản lý và dependency có nguồn xác định. Các thuộc tính cần kiểm tra phải phù hợp với mức rủi ro; một trường provenance hiện diện nhưng không được xác minh không phải bằng chứng.

Một chuỗi kiểm chứng hợp lý là:

1. Xác minh danh tính bên phát hành attestation hoặc chữ ký.
2. Kiểm tra subject digest trong attestation khớp với artifact đang nhận.
3. Kiểm tra repository, commit, workflow và builder thuộc danh sách được phép.
4. Kiểm tra điều kiện phát hành, chẳng hạn nhánh được bảo vệ hoặc tag đã được xác minh.
5. Kiểm tra các chính sách dependency, SBOM hoặc kết quả kiểm thử cần thiết.
6. Lưu lại kết quả xác minh cùng artifact digest và quyết định của consumer.

## 7. Xử lý job output và metadata như dữ liệu không tin cậy

Job output thường điều khiển các bước sau: chọn ma trận build, tạo tên file, quyết định có chạy job triển khai hay không, xác định image tag hoặc truyền đường dẫn. Nếu output được tạo từ nội dung pull request, tên branch, commit message, file manifest hoặc kết quả của một công cụ chạy trên dữ liệu ngoài, giá trị đó có thể chứa ký tự đặc biệt hoặc dữ liệu được thiết kế để thay đổi cách shell, biểu thức workflow hay parser xử lý.

Không ghép trực tiếp output vào lệnh shell hoặc đoạn mã được thực thi. Ví dụ, cách làm sau rất nguy hiểm nếu `PACKAGE_NAME` có thể bị đầu vào không tin cậy kiểm soát:

```sh
# Không an toàn: dữ liệu được chèn vào mã shell
eval "deploy-tool --package $PACKAGE_NAME"
```

Hãy truyền giá trị như một tham số dữ liệu, kiểm tra kiểu và định dạng trước khi dùng. Với tên package, có thể giới hạn vào tập ký tự cho phép và kiểm tra tên thuộc danh sách đã cấu hình. Với đường dẫn, chuẩn hóa đường dẫn, từ chối đường dẫn tuyệt đối hoặc thành phần `..` khi không cần thiết, rồi xác nhận kết quả vẫn nằm trong thư mục dự kiến. Với URL, chỉ cho phép scheme và host theo danh sách chính sách.

Ưu tiên định dạng dữ liệu có cấu trúc như JSON với schema rõ ràng thay cho chuỗi lệnh hoặc dữ liệu phân tách tùy tiện. Parser phải giới hạn kích thước, số phần tử, độ sâu và kiểu dữ liệu; từ chối trường bắt buộc bị thiếu hoặc trường có kiểu bất ngờ. Không dùng `eval`, `source`, shell expansion hoặc template expression để biến metadata thành mã. Khi cần hiển thị giá trị trong log, encode theo ngữ cảnh để ký tự điều khiển không giả mạo dòng log hoặc che giấu thông tin.

Một output như `deploy=true` cũng không nên tự nó cấp quyền triển khai. Quyết định triển khai cần được tính từ trạng thái tin cậy của commit, gate bảo mật, phê duyệt môi trường và chính sách của hệ thống. Output từ producer chỉ có thể là tín hiệu đầu vào cho quyết định đó.

## 8. Kiểm soát cache và dữ liệu dùng lại

Cache không phải kho artifact phát hành. Cache có thể được tái sử dụng giữa các run để giảm thời gian tải dependency hoặc biên dịch, nên một nội dung độc hại được ghi vào cache có thể ảnh hưởng đến job chạy sau. Rủi ro tăng khi cache key quá rộng hoặc job từ nhánh không tin cậy có thể ghi cache được job phát hành tin cậy phục hồi.

Các biện pháp quan trọng gồm:

- Phân vùng cache theo repository, hệ điều hành, công cụ, lockfile và miền tin cậy; không chia sẻ cache ghi được giữa pull request ngoài và job phát hành.
- Không cho job không tin cậy ghi vào cache mà job có quyền cao sẽ phục hồi.
- Không lưu secret, token, file cấu hình nhạy cảm hoặc credential trong cache.
- Dùng cache chỉ cho dữ liệu có thể tái tạo; xác minh dependency và artifact sau khi phục hồi.
- Xóa hoặc vô hiệu hóa cache khi nghi ngờ bị đầu độc, thay đổi toolchain hoặc xảy ra sự cố bảo mật.
- Ghi nhận cache key và nguồn tạo khi cache ảnh hưởng đến kết quả build.

Cache miss thường chỉ làm build chậm hơn; cache hit từ một miền tin cậy khác có thể làm build sai hoặc nguy hiểm. Nếu không thể chứng minh cache thuộc cùng miền tin cậy và tương thích với đầu vào hiện tại, hãy bỏ cache và tạo lại dữ liệu từ nguồn đã xác minh.

## 9. Tách quyền giữa producer và consumer

Quyền của job phải phù hợp với thao tác mà job thực hiện. Producer tạo artifact không nhất thiết cần quyền triển khai. Consumer kiểm tra artifact không nhất thiết cần quyền ghi registry. Job triển khai chỉ cần đọc đúng artifact và có quyền triển khai giới hạn vào một môi trường đã phê duyệt.

Một mô hình quyền tham khảo:

| Job | Quyền nên có | Quyền cần tránh |
|---|---|---|
| Kiểm tra pull request | Đọc mã, chạy test, tạo báo cáo trong vùng tạm | Secret phát hành, ghi registry production, triển khai |
| Build từ nhánh được bảo vệ | Đọc commit đã review, lấy dependency, tạo artifact và metadata | Quyền quản trị repository hoặc quyền triển khai production nếu không cần |
| Xác minh và phát hành | Đọc artifact, xác minh bằng chứng, ghi registry phát hành theo chính sách | Thực thi tùy ý script lấy từ artifact không tin cậy |
| Triển khai | Đọc digest đã duyệt, lấy danh tính ngắn hạn và triển khai vào môi trường được phép | Ghi đè artifact, thay đổi policy hoặc truy cập môi trường không liên quan |

Nếu nền tảng hỗ trợ OIDC hoặc workload identity, hãy cấp credential ngắn hạn theo danh tính job và điều kiện repository, workflow, ref hoặc môi trường. Không truyền token từ producer sang consumer qua artifact hoặc job output. Consumer nên tự nhận danh tính của mình từ hệ thống cấp quyền. Điều này giúp thu hồi quyền theo job và tránh credential bị lưu lại trong dữ liệu trung gian.

## 10. Ví dụ minh họa: build một lần, xác minh trước khi triển khai

Ví dụ dưới đây là pseudocode độc lập nền tảng. Tên khóa và bước không phải cú pháp cấu hình của một nhà cung cấp cụ thể; mục đích là thể hiện ranh giới và điều kiện kiểm soát.

```yaml
jobs:
  pull_request_checks:
    trust: untrusted_input
    permissions:
      source: read
    secrets: none
    steps:
      - run_tests_in_isolated_runner
      - create_test_report
      - publish_report_for_review_only

  protected_build:
    trust: protected_source
    permissions:
      source: read
      artifact_store: write_scoped
    conditions:
      - event_is_approved_push
      - ref_is_protected
    steps:
      - checkout_verified_commit
      - resolve_locked_dependencies
      - build_artifact_once
      - calculate_artifact_digest
      - generate_sbom_and_provenance
      - publish_immutable_artifact

  release_verification:
    trust: controlled_release
    permissions:
      artifact_store: read_scoped
    steps:
      - select_artifact_from_expected_run
      - verify_producer_identity_and_run
      - verify_digest_signature_and_provenance
      - validate_manifest_schema
      - evaluate_security_gate_results

  production_deploy:
    trust: privileged_environment
    permissions:
      artifact_store: read_scoped
      production_deploy: environment_scoped
    approval: required
    steps:
      - obtain_short_lived_deploy_identity
      - fetch_verified_digest
      - verify_digest_again_before_deploy
      - deploy_exact_approved_artifact
      - record_deployment_evidence
```

Trong mô hình này, báo cáo từ pull request phục vụ review và không được đưa thẳng vào job phát hành. Artifact phát hành được tạo từ commit đã qua điều kiện bảo vệ. Job xác minh chọn artifact theo run đã xác định, kiểm tra danh tính producer, digest, chữ ký, provenance và schema. Job triển khai nhận quyền riêng, yêu cầu phê duyệt và triển khai đúng digest đã xác minh. Việc xác minh lại digest trước triển khai giúp phát hiện thay đổi sau bước kiểm tra.

Nếu quy trình cần lấy kết quả test từ pull request, hãy chỉ nhận báo cáo như dữ liệu thụ động. Kiểm tra định dạng, giới hạn kích thước và không chạy nội dung đính kèm. Khi build phát hành chạy lại test từ commit đã hợp nhất, kết quả test dùng cho gate phát hành phải gắn với chính commit và artifact phát hành đó.

## 11. Tình huống lỗi thường gặp và cách xử lý

### Tải artifact theo tên chung

Một workflow tải artifact có tên cố định từ lần chạy gần nhất. Một run trên nhánh không được bảo vệ đã tạo artifact cùng tên trước run phát hành. Consumer nhận nhầm artifact dù tên hợp lệ.

**Cách xử lý:** ràng buộc artifact với run ID, repository, workflow, producer và commit được phép; xác minh digest và provenance. Không chọn artifact chỉ bằng tên hoặc thời điểm mới nhất.

### Cache từ pull request được job phát hành phục hồi

Job pull request ghi nội dung vào cache key dùng chung. Job phát hành phục hồi cache và vô tình dùng file bị thay đổi trong build.

**Cách xử lý:** tách cache theo miền tin cậy, ngăn job không tin cậy ghi cache dùng cho release, và xác minh dependency hoặc build input sau khi phục hồi. Nếu cache không thể xác minh, tạo lại dữ liệu.

### Output chứa nội dung điều khiển shell

Một tên package hoặc đường dẫn được trích từ commit message hay manifest rồi ghép vào lệnh shell. Ký tự đặc biệt làm thay đổi lệnh được thực thi.

**Cách xử lý:** dùng tham số dữ liệu, xác thực kiểu và allowlist, tránh `eval` hoặc nội suy trực tiếp vào mã. Với dữ liệu có cấu trúc, parse theo schema và từ chối đầu vào sai.

### Báo cáo scan không gắn với artifact được triển khai

Job scan báo thành công cho một file, nhưng job deploy tải một artifact khác cùng tên hoặc được build lại sau đó.

**Cách xử lý:** gắn báo cáo với digest artifact, commit và run; gate chỉ chấp nhận kết quả khớp với digest sẽ triển khai. Nếu artifact thay đổi, phải quét và xác minh lại.

### Consumer tin metadata do producer tự khai báo

Artifact chứa file manifest ghi `trusted=true`, tên workflow hoặc commit SHA. Consumer dựa vào các trường đó để cấp quyền.

**Cách xử lý:** coi metadata trong artifact là dữ liệu mô tả. Lấy danh tính, sự kiện và commit từ nguồn có thể xác minh; đối chiếu manifest với provenance và nội dung thực tế. Không cho dữ liệu tự khai báo nâng mức tin cậy.

## 12. Phản ứng khi xác minh thất bại

Khi digest sai, chữ ký không hợp lệ, provenance không khớp, schema lỗi hoặc nguồn producer không được phép, consumer cần dừng tại ranh giới đó. Không chuyển artifact sang registry phát hành hoặc môi trường triển khai. Ghi nhận run, producer, artifact ID, digest dự kiến và thực tế, bước xác minh thất bại cùng chính sách đã áp dụng.

Tùy sự cố, nhóm vận hành có thể:

- Cách ly artifact và ngăn các job khác sử dụng nó.
- Vô hiệu hóa cache hoặc dữ liệu trung gian liên quan.
- Thu hồi credential nếu nghi ngờ job producer đã truy cập secret.
- Kiểm tra log runner, lịch sử workflow, quyền và các artifact cùng nguồn.
- Xác định những bản phát hành hoặc môi trường đã nhận dữ liệu liên quan.
- Tạo lại artifact từ commit và builder đã xác minh sau khi nguyên nhân được xử lý.

Không nên chỉ chạy lại job consumer mà không điều tra producer nếu lỗi có thể xuất phát từ nguồn dữ liệu. Rerun với cùng đầu vào không tin cậy có thể tái tạo lỗi hoặc tiếp tục sử dụng dữ liệu đã bị đầu độc. Quy trình khẩn cấp nếu cần tiếp tục phải có người có thẩm quyền, lý do, phạm vi, biện pháp bù trừ và bằng chứng được lưu.

## 13. Bằng chứng kiểm toán cho mỗi lần chuyển giao

Để điều tra sự cố và chứng minh kiểm soát hoạt động, cần lưu mối liên hệ giữa producer, dữ liệu và consumer. Một bản ghi tiếp nhận có thể gồm:

| Nhóm thông tin | Trường nên ghi |
|---|---|
| Producer | Repository, workflow revision, job, run ID, attempt, sự kiện và commit |
| Dữ liệu | Artifact ID, tên, loại, kích thước, digest và thời điểm tạo |
| Bằng chứng | Signer, attestation/provenance, kết quả xác minh và phiên bản policy |
| Consumer | Repository, workflow, job, run ID và danh tính thực thi |
| Quyết định | Chấp nhận/từ chối, lý do, gate đã áp dụng và ngoại lệ nếu có |
| Hành động tiếp theo | Artifact digest được dùng, registry hoặc môi trường đích, kết quả triển khai |

Log không nên chứa secret hoặc dữ liệu cá nhân không cần thiết. Cần bảo vệ log khỏi sửa đổi bởi danh tính của producer và consumer; phân quyền đọc theo nhu cầu và lưu trong thời hạn phù hợp. Khi một artifact đi qua nhiều job, mỗi lần tiếp nhận nên tạo dấu vết để có thể dựng lại chuỗi chuyển giao từ nguồn đến bản phát hành.

## 14. Danh sách rà soát khi thiết kế ranh giới job

Trước khi cho phép consumer sử dụng dữ liệu từ producer, hãy kiểm tra:

- [ ] Đã phân loại mức tin cậy của producer theo sự kiện, nguồn mã và quyền kiểm soát.
- [ ] Consumer xác định đúng repository, workflow, job, run ID, attempt và commit.
- [ ] Artifact được lưu với định danh ổn định, quyền ghi giới hạn và chính sách chống ghi đè.
- [ ] Digest được tính lại và đối chiếu với metadata hoặc bằng chứng có thể xác minh.
- [ ] Chữ ký và provenance được kiểm tra theo danh tính và chính sách được phép.
- [ ] Manifest, báo cáo và job output được kiểm tra schema, kiểu, kích thước và giá trị.
- [ ] Dữ liệu không tin cậy không được thực thi hoặc dùng để cấp quyền hay chọn môi trường đích.
- [ ] Cache được phân vùng theo miền tin cậy và không thể bị job không tin cậy đầu độc cho job phát hành.
- [ ] Secret và credential không được truyền qua artifact, cache hoặc output.
- [ ] Consumer chỉ có quyền cần thiết và ghi lại quyết định tiếp nhận.
- [ ] Nếu xác minh thất bại hoặc không có kết quả, pipeline dừng theo chính sách và giữ bằng chứng.

## 15. Nguyên tắc áp dụng

Mỗi lần chuyển artifact hoặc thông tin giữa các job là một lần đánh giá lại ranh giới tin cậy. Hãy xác minh nguồn producer và lần chạy cụ thể, kiểm tra tính toàn vẹn cùng bằng chứng nguồn gốc, xác thực cấu trúc dữ liệu và giới hạn cách consumer sử dụng đầu vào. Đặc biệt, không để dữ liệu từ job có đầu vào chưa tin cậy điều khiển shell, cấp secret, lựa chọn artifact phát hành hoặc kích hoạt triển khai có đặc quyền.

Pipeline an toàn cần duy trì chuỗi bằng chứng liên tục từ commit đến artifact và từ artifact đến môi trường đích. Khi quyền của consumer cao hơn mức tin cậy của producer, việc xác minh và giới hạn sử dụng dữ liệu phải được thực hiện trước khi consumer thực hiện bất kỳ thao tác đặc quyền nào.
