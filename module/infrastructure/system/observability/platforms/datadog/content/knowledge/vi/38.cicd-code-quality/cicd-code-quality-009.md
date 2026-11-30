# Quan hệ với Code Security, SAST và SCA khi cần mở rộng

Một pipeline chạy thành công cho biết các bước được cấu hình đã hoàn tất theo điều kiện của pipeline. Nó chưa chứng minh ứng dụng không có lỗ hổng trong mã hoặc dependency. Ngược lại, một phát hiện bảo mật chưa tự chứng minh người dùng đang bị ảnh hưởng hay hệ thống đã bị khai thác.

Khi cần mở rộng từ quan sát CI/CD sang chất lượng và bảo mật mã, cần hiểu mỗi nguồn dữ liệu đang trả lời câu hỏi nào. Datadog Code Security bao gồm các khả năng như SAST, SCA và phân tích runtime, kết nối ngữ cảnh repository với service đang chạy theo phần đã thiết lập. [Code Security](https://docs.datadoghq.com/security/code_security/).

Bài học này trình bày quan hệ giữa CI pipeline data, tests, SAST, SCA và telemetry vận hành. Mục tiêu là chọn phạm vi mở rộng có ích, đọc đúng phát hiện và xác minh việc khắc phục bằng dữ liệu có danh tính rõ ràng. Bài không yêu cầu bật mọi tính năng cho mọi repository.

## 1. Bắt đầu từ câu hỏi đang thiếu bằng chứng

Một số câu hỏi thường xuất hiện sau khi đã quan sát pipeline:

| Câu hỏi | Nguồn cần xem xét thêm |
| --- | --- |
| Mã mới có mẫu xử lý đầu vào đáng ngờ không? | SAST và review phù hợp |
| Dependency có phiên bản nằm trong phạm vi advisory không? | SCA |
| Artifact đã phát hành chứa dependency nào? | Inventory/build metadata phù hợp |
| Service production đang nạp thư viện nào? | Runtime inventory hoặc runtime SCA được hỗ trợ |
| Sửa dependency có làm hỏng hành vi không? | Tests và dữ liệu vận hành |
| PR có nên bị chặn theo chính sách không? | Findings cùng cơ chế gate và quy tắc repository |
| Có dấu hiệu khai thác đang diễn ra không? | Tín hiệu bảo mật runtime liên quan, không chỉ kết quả scan |

Không dùng một biểu đồ để trả lời mọi câu hỏi. CI Visibility có thể cho biết job scan thất bại hoặc mất bao lâu; để hiểu finding cần mở dữ liệu của công cụ scan.

Một cách nêu nhu cầu cụ thể:

> Đội đã theo dõi pipeline build và test. Cần bổ sung phát hiện dependency có advisory, gắn với repository/commit và xác định service nào còn chạy artifact bị ảnh hưởng.

Nhu cầu này có thể dẫn tới static SCA, ngữ cảnh artifact và runtime SCA nếu môi trường hỗ trợ. Nó không mặc nhiên yêu cầu bật thêm mọi loại scanner hoặc automation.

## 2. Tách các loại bằng chứng trong quy trình phát hành

| Lớp | Điều có thể hỗ trợ | Điều chưa tự chứng minh |
| --- | --- | --- |
| Pipeline status | Các bước cấu hình đã hoàn tất hay lỗi | Mọi kiểm tra cần thiết đều tồn tại |
| Functional tests | Hành vi được kiểm tra đạt kỳ vọng | Mã không có mọi loại lỗi bảo mật |
| Coverage | Phần mã được thực thi theo cách đo | Assertion đủ mạnh hoặc không có lỗ hổng |
| SAST | Mẫu vấn đề trong mã theo khả năng phân tích | Mọi finding đều khai thác được trong production |
| SCA | Dependency và advisory theo inventory được nhận diện | Mọi thành phần đã được phát hiện đầy đủ |
| Runtime telemetry | Hành vi quan sát được trong môi trường đang chạy | Mọi đường hiếm hoặc chưa có traffic đều an toàn |
| Tín hiệu tấn công | Hoạt động đáng chú ý theo nguồn phát hiện | Mọi phát hiện scan đã bị khai thác |

Ví dụ, một test xác nhận “đơn hàng được tạo thành công” có thể không kiểm tra cách xử lý một loại đầu vào đặc biệt. SAST có thể tìm một mẫu luồng dữ liệu đáng quan tâm ở mã xử lý đó.

Ngược lại, việc sửa một mẫu code theo finding vẫn cần tests để xác nhận nghiệp vụ không bị thay đổi sai. Các lớp bổ sung nhau vì chúng có phạm vi quan sát khác nhau.

## 3. SAST phân tích điều gì?

SAST là Static Application Security Testing. Datadog Static Code Analysis phân tích mã trước production mà không cần thực thi chương trình, nhằm nhận diện vấn đề bảo mật và chất lượng mã theo khả năng hỗ trợ. Có thể chạy trong CI hoặc dùng Datadog-hosted scanning. [Static Code Analysis](https://docs.datadoghq.com/security/code_security/static_analysis/).

Một finding SAST thường cần được đọc theo các thành phần:

```text
Repository và commit được phân tích.
Rule hoặc loại vấn đề.
File và vị trí.
Luồng dữ liệu hoặc đoạn mã liên quan nếu công cụ cung cấp.
Mức độ và giải thích.
Gợi ý khắc phục.
Giới hạn của phân tích.
```

Danh sách trên là cách đọc hồ sơ, không phải schema API bắt buộc.

Ví dụ giả định: scanner chỉ ra một thao tác tạo query từ chuỗi dữ liệu đầu vào. Người điều tra cần xác định dữ liệu có được ràng buộc đúng trước khi sử dụng không, thư viện hỗ trợ cơ chế nào và đường gọi đó có ý nghĩa gì trong ứng dụng.

Không nên chỉ đổi chuỗi code cho scanner ngừng cảnh báo. Bản sửa cần giải quyết điều kiện gây vấn đề và giữ hành vi đúng.

## 4. SAST có giới hạn gì trong việc kết luận?

OWASP mô tả static analysis như một kỹ thuật có ích trong phát triển và CI, nhưng có thể có false positives và không dễ chứng minh một finding là lỗ hổng thực tế. Các nhóm vấn đề như kiểm soát truy cập hoặc cấu hình cũng có những giới hạn phân tích. [OWASP Source Code Analysis Tools](https://owasp.org/www-community/Source_Code_Analysis_Tools).

Do đó, đọc hai kết quả một cách thận trọng:

| Kết quả | Cách diễn giải phù hợp |
| --- | --- |
| Có finding | Cần đánh giá điều kiện, tác động và cách sửa |
| Không có finding | Không phát hiện theo phạm vi, rule và dữ liệu của scan đó |

“Không có finding” không đồng nghĩa scanner đã phân tích mọi ngôn ngữ, file, framework và luồng nghiệp vụ.

Khi một finding được cho là false positive, ghi bằng chứng: điều kiện nào khiến nhận định không áp dụng, đoạn mã nào thực thi kiểm tra và phiên bản/cấu hình nào đã được xác nhận. Không chỉ ghi “không tái hiện được” nếu môi trường thử khác với nơi có rủi ro.

Cũng không dùng thiếu traffic runtime để xóa một vấn đề mã đã được xác nhận. Một endpoint ít dùng vẫn có thể cần được sửa theo chính sách của sản phẩm.

## 5. SCA phân tích điều gì?

SCA là Software Composition Analysis. Datadog hỗ trợ static detection từ dependency manifests/lockfiles và runtime detection từ thư viện được service nạp qua instrumentation được hỗ trợ. Hai cách có độ bao phủ khác nhau. [Software Composition Analysis](https://docs.datadoghq.com/security/code_security/software_composition_analysis/).

Một finding dependency cần trả lời:

| Thành phần | Câu hỏi |
| --- | --- |
| Package identity | Đúng thư viện và ecosystem nào? |
| Version | Phiên bản cụ thể hay một dải chưa được resolve? |
| Vị trí | Manifest, lockfile, module hay service nào? |
| Dependency path | Trực tiếp hay được kéo vào qua thư viện khác? |
| Advisory | Điều kiện ảnh hưởng và phạm vi phiên bản là gì? |
| Sửa | Có phiên bản hoặc biện pháp xử lý phù hợp nào? |
| Ngữ cảnh | Thành phần nằm trong build, test hay runtime của service nào? |
| Độ mới | Inventory và advisory được biết ở thời điểm nào? |

Không dùng mỗi tên package để kết luận. Hai ecosystem có thể dùng tên giống nhau; cùng thư viện có thể tồn tại nhiều phiên bản ở các module khác nhau.

Với dependency gián tiếp, sửa có thể cần cập nhật thư viện cha hoặc dependency resolution. Chỉ đổi một dòng khai báo trực tiếp chưa chứng minh artifact đã loại phiên bản bị ảnh hưởng.

## 6. Manifest, lockfile, artifact và runtime không phải một danh sách duy nhất

Có thể hình dung bốn lớp:

```mermaid
flowchart LR
    M[Manifest: ý định dependency] --> L[Lockfile hoặc resolution]
    L --> B[Build và artifact]
    B --> D[Deployment]
    D --> R[Runtime quan sát được]
```

Mỗi bước có thể làm thay đổi tập thành phần:

- Một dependency chỉ dùng để build hoặc test.
- Một module không được đóng gói vào artifact đang triển khai.
- Artifact còn chứa phiên bản gián tiếp khác.
- Production vẫn chạy artifact cũ.
- Một thư viện có trong artifact nhưng chưa được nạp ở phạm vi quan sát.

Vì vậy, khi hỏi “chúng ta có bị ảnh hưởng không?”, cần nói rõ đang hỏi repository, artifact hay service.

Datadog static SCA có danh sách ngôn ngữ và file hỗ trợ, chẳng hạn `gradle.lockfile`, `pom.xml` và các lockfile phổ biến khác. Tính năng scan phụ thuộc định dạng đầu vào được hỗ trợ. [Set up Static SCA](https://docs.datadoghq.com/security/code_security/software_composition_analysis/setup_static/).

Không giả định có một file tên “dependencies” là công cụ sẽ hiểu đầy đủ. Kiểm tra support cho package manager, phiên bản file và cách dự án resolve dependency.

## 7. Phân biệt thư viện đã có, đã nạp, có thể gọi và bị khai thác

Bốn phát biểu sau có mức bằng chứng khác nhau:

```text
Thư viện X được khai báo trong repository.
Phiên bản X đã được quan sát trong service.
Hàm bị ảnh hưởng có đường tham chiếu phù hợp.
Có bằng chứng hoạt động khai thác liên quan.
```

Không thay thế chúng cho nhau.

Một thư viện được nạp không tự chứng minh hàm bị ảnh hưởng đã được gọi với đầu vào nguy hiểm. Một kết quả “chưa thấy đường gọi” cũng không tự chứng minh không thể có đường gọi ở cấu hình hoặc traffic khác.

Trong ưu tiên của Datadog SCA, severity có thể kết hợp CVSS với ngữ cảnh runtime và exploitability, gồm các tín hiệu như reachability hoặc exploit availability theo dữ liệu hỗ trợ. [SCA prioritization](https://docs.datadoghq.com/security/code_security/software_composition_analysis/#review-and-prioritize-vulnerabilities).

Khi ghi kết luận, giữ ngữ nghĩa của từng nguồn:

> Inventory repository cho thấy phiên bản bị ảnh hưởng. Runtime đã xác nhận service A nạp phiên bản đó ở production. Chưa có bằng chứng trong hồ sơ này về việc bị khai thác.

Hoặc:

> Chưa thấy thư viện trong runtime inventory của phạm vi đã thu thập. Cần kiểm tra độ bao phủ và artifact trước khi loại service khỏi danh sách.

Không chuyển “chưa có bằng chứng khai thác” thành “không có rủi ro”.

## 8. Ngữ cảnh runtime giúp ưu tiên nhưng không xóa nhu cầu sửa

Observability cung cấp ngữ cảnh hữu ích:

| Ngữ cảnh | Có thể giúp gì? |
| --- | --- |
| Service và environment | Xác định nơi đang vận hành |
| Version/deployment | Tìm artifact và lần phát hành |
| Dependency/runtime inventory | Xác định thành phần quan sát được |
| Traffic | Hiểu đường xử lý đang hoạt động |
| Errors và traces | Xem tác động hoặc hành vi sau thay đổi |
| Chủ sở hữu | Giao việc đúng team |
| Mức độ quan trọng của service | Chọn thứ tự xử lý cùng đội bảo mật |

Các dữ liệu này cần được liên kết đúng danh tính. Một finding ở repository monorepo không tự thuộc về mọi service trong repository đó.

Đội có thể ưu tiên một service internet-facing, chứa thư viện bị ảnh hưởng đã xác nhận ở runtime và có điều kiện phù hợp hơn một công cụ test không được phát hành. Nhưng việc giảm ưu tiên phải có lý do và được ghi theo chính sách, không trở thành bỏ qua vô thời hạn.

Ngữ cảnh còn giúp chọn cách triển khai bản sửa. Một thư viện dùng rộng có thể cần nâng cấp và thử theo từng nhóm service, kèm kiểm tra hành vi và độ trễ. Observability giúp xác nhận hiệu quả vận hành sau thay đổi; scan giúp xác nhận thành phần hoặc mẫu mã đã được xử lý.

## 9. Nối phát hiện với commit, artifact và service

Một chuỗi truy vết cần xây dựng:

```text
Finding
→ repository + commit được scan
→ pipeline run
→ artifact được build
→ deployment
→ service + version + environment
```

Đây là mô hình ngữ cảnh, không phải cam kết mọi liên kết tự có sau một lần bật integration.

Thông tin nên có trong hồ sơ:

| Đối tượng | Định danh phù hợp |
| --- | --- |
| Scan | Scan/run ID và thời điểm |
| Source | Repository, branch, commit |
| Pipeline | URL run và attempt nếu có |
| Artifact | ID, digest hoặc version bất biến phù hợp hệ thống |
| Deployment | Đích và thời gian áp dụng |
| Runtime | Service, env, version, phạm vi instance |
| Finding | Rule/advisory, package/version hoặc vị trí mã |

Nếu chỉ dùng tên branch như “main”, khó biết scan đã đọc commit nào sau khi branch tiếp tục thay đổi.

Nếu artifact được build từ commit A nhưng service đang chạy artifact của commit B, cần ghi cả hai. Kết quả scan sạch ở A không tự chứng minh runtime B đã được sửa.

Sự khác biệt này thường giải thích vì sao finding còn tồn tại sau khi PR đã merge.

## 10. Chọn nơi chạy scan theo nhu cầu

Datadog SAST có đường hosted scanning và CI scanning; setup có hướng dẫn credentials và source-code integration cho tính năng tương ứng. [Set up SAST](https://docs.datadoghq.com/security/code_security/static_analysis/setup/).

Static SCA cũng cho chọn hosted hoặc CI qua Code Security settings và Manage Repositories theo provider. [Set up SCA in repositories](https://docs.datadoghq.com/security/code_security/software_composition_analysis/setup_static/).

So sánh về thiết kế triển khai:

| Lựa chọn | Điều đội cần quyết định |
| --- | --- |
| Hosted scanning | Phạm vi repository được kết nối, dữ liệu và nguồn trigger |
| CI scanning | Công cụ, cấu hình, credentials, thời gian chạy và output |
| Công cụ đã có | Mục tiêu giữ lại, nguồn finding chuẩn và khả năng tích hợp được hỗ trợ |
| Kết hợp nhiều đường | Tránh trùng lặp và hiểu định danh kết quả |

Không nhất thiết thay scanner hiện có nếu nó đang đáp ứng nhu cầu. Trước tiên xác định phần muốn bổ sung: tập trung dữ liệu, runtime context, PR feedback hay loại phát hiện chưa được bao phủ.

Nếu dùng dữ liệu bên thứ ba, đối chiếu định dạng và loại kết quả được Datadog hỗ trợ. Không đổi đuôi file báo cáo rồi mặc định hệ thống sẽ hiểu cùng ngữ nghĩa.

## 11. Xác định quyền theo từng tính năng

Quyền đọc pipeline, quyền đọc mã và quyền viết PR feedback là những mục đích khác nhau.

Với GitHub trong setup SAST, tài liệu nêu `Content: Read` cho code snippets và `Pull Request: Read & Write` cho các khả năng phản hồi hoặc tạo PR tương ứng. [SAST source code integration](https://docs.datadoghq.com/security/code_security/static_analysis/setup/#select-your-source-code-management-provider).

Một bảng quyền thiết kế:

| Tính năng cần dùng | Điều phải xác định |
| --- | --- |
| Chạy scanner trong CI | Credentials của công cụ và quyền đọc source cần thiết |
| Upload kết quả | API/site/scopes theo hướng dẫn chính thức |
| Hosted scan | Repository installation và quyền SCM |
| Hiển thị code snippet | Quyền đọc mã và đối tượng được xem |
| PR comments | Quyền ghi nội dung vào PR và phạm vi repository |
| Gate merge | Quy tắc check và policy của SCM |
| Runtime SCA | Instrumentation, service được bật và quyền cấu hình |

Không dùng một token quyền rộng cho tất cả chỉ vì setup nhanh hơn. Cũng không tự thêm quyền ghi PR khi mục tiêu hiện tại chỉ là xem kết quả scan.

Nếu CI chạy mã từ đóng góp bên ngoài, cách cấp secrets và trigger cần phù hợp chính sách của SCM/CI. Không thay đổi trigger để cấp credentials mạnh hơn mà chưa hiểu ai có thể điều khiển nội dung chạy.

Ở đây, mục tiêu là làm rõ quyền cần thiết cho phần mở rộng, không tạo thêm một quy trình phê duyệt cho mọi thao tác đọc dữ liệu.

## 12. Thiết kế pilot với phạm vi nhỏ và bằng chứng rõ

Một pilot có thể gồm:

```text
Repository: một service có owner rõ.
Ngôn ngữ/package manager: thuộc phạm vi hỗ trợ.
Scan: chọn SAST hoặc static SCA theo câu hỏi ưu tiên.
Output: repository + commit + finding có thể mở lại.
Chế độ ban đầu: quan sát và triage theo phạm vi đã thống nhất.
Runtime: bổ sung khi cần xác định service đang chịu ảnh hưởng.
```

Tiêu chí hoàn tất pilot:

- Scan thật sự chạy trên commit đã biết.
- File/module quan trọng nằm trong scope.
- Kết quả được đưa về đúng organization/site.
- Finding hoặc kết quả không phát hiện được đọc cùng scan status.
- Có owner tiếp nhận.
- Có cách xác nhận bản sửa.
- Biết phần chưa được hỗ trợ hoặc chưa được quét.

Không dùng tổng số findings làm thước đo duy nhất. Một scan quét sai thư mục có thể trả rất ít findings và trông “sạch”, trong khi không bao phủ phần cần kiểm tra.

## 13. Đọc scan status trước khi đọc số findings

Một lần chạy scan cần được đánh giá ở hai cấp:

```text
Cấp thu thập:
Scanner có chạy, đọc đúng scope và gửi kết quả thành công không?

Cấp phân tích:
Trong phạm vi đó, scanner phát hiện điều gì?
```

Bảng ví dụ:

| Kết quả | Cách diễn giải |
| --- | --- |
| Scan thành công, có findings | Đọc và triage findings |
| Scan thành công, không có findings | Không phát hiện theo scope/rules/dữ liệu đó |
| Scan lỗi trước khi phân tích | Chưa có kết luận cho commit này |
| Scan xong nhưng upload lỗi | Kết quả cục bộ và dữ liệu trên nền tảng có thể khác |
| Scan bị skip | Cần hiểu điều kiện skip; không gọi là pass |
| Scan chỉ đọc một module | Kết luận giới hạn ở module đó |

Một job CI xanh có thể do script không làm fail khi scanner lỗi. Cách xử lý lỗi vận hành của scanner cần được thiết kế rõ thay vì suy ra từ màu của toàn pipeline.

Khi báo cáo, ghi:

> Scan SCA của commit được chọn hoàn tất và kết quả đã được nhận. Scope gồm các manifests hỗ trợ trong module A. Module B chưa có dữ liệu phù hợp để kết luận.

Thông tin scope quan trọng hơn một con số tổng đứng riêng.

## 14. Triage một finding SAST

Với một finding mã, người tiếp nhận nên đi qua:

1. Xác nhận đúng repository, commit và vị trí.
2. Đọc rule và loại vấn đề được nêu.
3. Xác định dữ liệu đầu vào hoặc điều kiện liên quan.
4. Đọc các bước kiểm tra/ràng buộc đã có.
5. Xác định hành vi mong muốn của ứng dụng.
6. Đánh giá cách sửa và tests cần giữ.
7. Ghi kết luận cùng bằng chứng.

Một mẫu ghi:

```text
Finding:
Nguồn và thời điểm:
Commit/file:
Loại vấn đề:
Điều kiện được scanner nêu:
Ngữ cảnh mã đã kiểm tra:
Đánh giá: cần sửa / cần thêm bằng chứng / không áp dụng có lý do.
Chủ sở hữu:
Bước tiếp:
Cách xác nhận:
```

Nếu finding là vấn đề maintainability thay vì vulnerability, ghi rõ loại mục tiêu. Không nâng mọi code-quality warning thành sự cố bảo mật production.

Nếu bản sửa thay đổi cách xử lý đầu vào, thêm kiểm tra cho dữ liệu hợp lệ và dữ liệu bị từ chối theo hành vi mong muốn. Một scan không còn cảnh báo chưa đủ nếu bản sửa vô tình từ chối toàn bộ yêu cầu hợp lệ.

## 15. Triage một finding SCA

Với một dependency, bắt đầu từ package và version cụ thể. Ví dụ giả định:

```text
Package: example-parser
Ecosystem: theo ví dụ
Version được phát hiện: 1.4.2
Advisory: ADV-EXAMPLE-001, chỉ dùng để minh họa
Phiên bản xử lý trong ví dụ: 1.4.3
Đường dependency: checkout → report-helper → example-parser
```

Đây là dữ liệu hư cấu để diễn giải phương pháp, không phải một advisory hoặc khuyến nghị nâng cấp có thật.

Các câu hỏi:

| Câu hỏi | Vì sao cần |
| --- | --- |
| Version có được resolve chính xác không? | Dải khai báo và phiên bản thực có thể khác |
| Có nhiều bản cùng package không? | Sửa một đường chưa loại mọi bản |
| Dependency trực tiếp hay gián tiếp? | Chọn vị trí nâng cấp phù hợp |
| Module nào dùng? | Không áp dụng kết luận cho mọi service |
| Có trong artifact/runtime không? | Xác định phạm vi triển khai |
| Điều kiện advisory có liên quan không? | Hiểu tác động và độ ưu tiên |
| Có bản sửa hoặc mitigation phù hợp không? | Lập kế hoạch khắc phục |
| Có yêu cầu compatibility không? | Chuẩn bị kiểm thử thay đổi |

Nếu thư viện cha vẫn kéo phiên bản cũ, chỉ thêm một dependency mới vào manifest có thể chưa đủ. Cần xem kết quả resolution và artifact sau build.

Nếu chưa có bản nâng cấp phù hợp, ghi phương án tiếp theo và owner; không tự đánh dấu fixed vì chưa thể sửa ngay.

## 16. Severity và ưu tiên xử lý là hai việc liên quan

Severity giúp tổ chức findings theo mức độ. Thứ tự xử lý thực tế còn cần ngữ cảnh đã xác nhận.

Một bảng ưu tiên của đội có thể gồm:

| Chiều | Câu hỏi |
| --- | --- |
| Tính đúng của finding | Package, version hoặc luồng mã có khớp không? |
| Phạm vi production | Service nào thực sự bị ảnh hưởng? |
| Điều kiện sử dụng | Tính năng hoặc cấu hình liên quan có hoạt động không? |
| Mức quan trọng | Service bảo vệ dữ liệu hoặc giao dịch gì? |
| Khả năng tác động | Có thông tin exploit hoặc điều kiện liên quan nào? |
| Khả năng khắc phục | Có bản sửa, thời gian kiểm thử và kế hoạch phát hành không? |
| Biện pháp hiện có | Có kiểm soát nào được xác minh, giới hạn ở đâu? |
| Độ mới dữ liệu | Inventory, scan và runtime lần cuối khi nào? |

Bảng này là mô hình ra quyết định gợi ý, không phải công thức của Datadog.

Không dùng “severity thấp hơn” để hiểu là không cần chủ sở hữu. Không dùng “production” để hiểu mọi finding đều phải sửa bằng cùng một hành động tức thời.

Một kết luận có căn cứ:

> Finding được xác nhận ở thư viện runtime của service quan trọng. Đội ưu tiên cập nhật dependency và kiểm thử tương thích. Chưa có dữ liệu trong hồ sơ này chứng minh bị khai thác.

Câu này phân biệt rủi ro cần xử lý với một sự cố tấn công đã được xác nhận.

## 17. Quản lý ngoại lệ có ngữ cảnh

Trong một số trường hợp, đội có thể xác định finding không áp dụng, cần thêm thời gian hoặc được chấp nhận theo chính sách. Cần giữ lý do cụ thể.

Mẫu hồ sơ:

```text
Finding và phạm vi:
Commit/package/version/service:
Quyết định:
Bằng chứng hỗ trợ:
Điều kiện mà quyết định còn hiệu lực:
Chủ sở hữu:
Thời điểm xem lại:
Sự kiện khiến phải đánh giá lại:
```

Ví dụ về điều kiện cần xem lại:

- Dependency được đưa từ test vào runtime.
- Một feature flag làm đường mã liên quan hoạt động.
- Service bắt đầu tiếp nhận loại đầu vào mới.
- Artifact hoặc deployment thay đổi.
- Advisory có thông tin mới.
- Biện pháp kiểm soát trước đó không còn áp dụng.

Không dùng một ngoại lệ cho version A để tự áp dụng cho mọi version tương lai. Không đánh dấu mọi finding của một rule là không liên quan chỉ vì một trường hợp đã có lý do loại trừ.

Với license findings, phối hợp theo chính sách sử dụng dependency của tổ chức. Một tín hiệu license và một lỗ hổng kỹ thuật là hai loại quyết định khác nhau; không quy đổi chúng thành cùng một mức tác động chỉ vì cùng xuất hiện trong SCA.

## 18. PR comments giúp phản hồi, PR Gates thực thi điều kiện

Code Security có PR comments dạng inline hoặc summary; các comments được mô tả là diff-aware, tập trung vào vấn đề mới ở phần thay đổi. Có thể cấu hình theo scan type và severity trong phạm vi được hỗ trợ. [Pull Request Comments](https://docs.datadoghq.com/security/code_security/dev_tool_int/pull_request_comments/).

Comment giúp người sửa mã đọc finding ngay trong review. Nó không tự đồng nghĩa PR đã bị chặn merge.

PR Gates dùng findings từ sản phẩm tương thích để đánh giá điều kiện, tập trung vào violations mới do PR đưa vào thay vì toàn bộ tồn đọng từ trước. Sản phẩm nguồn phải được cấu hình cho repository. [PR Gates](https://docs.datadoghq.com/pr_gates/).

Để chặn merge, cần cấu hình phía SCM theo hướng dẫn của provider, chẳng hạn đặt check thành required ở các nền tảng hỗ trợ cách này. Datadog cũng mô tả non-blocking rules để quan sát hành vi khi triển khai rule mới. [Set up PR Gate Rules](https://docs.datadoghq.com/pr_gates/setup/).

Vì vậy, có ba kết quả cần kiểm tra:

| Phần | Câu hỏi |
| --- | --- |
| Scan | Finding đúng commit đã được tạo chưa? |
| Gate | Rule có đánh giá đúng phạm vi và điều kiện không? |
| SCM policy | Kết quả đó có được yêu cầu trước merge không? |

Một PR có comment cảnh báo nhưng vẫn merge được có thể phù hợp cấu hình quan sát. Một check thất bại nhưng không required cũng chưa tạo ra chính sách chặn mong muốn.

## 19. Triển khai gate theo câu hỏi cụ thể

Một thiết kế pilot:

```text
Repository: một service đã có scan hoạt động.
Nguồn: SAST hoặc SCA.
Điều kiện: loại finding và severity đã được đội xác định.
Phạm vi: PR và branch theo hỗ trợ thực tế.
Giai đoạn đầu: quan sát kết quả.
Khi đủ bằng chứng: cấu hình enforcement theo quy trình của đội.
```

Không đặt một rule chung cho cả tổ chức trước khi biết tỷ lệ findings đúng, độ bao phủ scan và khả năng tiếp nhận của các team.

Cần thử các trường hợp:

| Trường hợp | Điều cần xác minh |
| --- | --- |
| PR không đưa thêm finding | Gate phản ánh đúng dữ liệu mới |
| PR có finding thuộc điều kiện | Rule nhận diện và trả kết quả đúng |
| Finding có sẵn trên baseline | Hiểu cách phân biệt với finding mới |
| Scan chưa có kết quả | Không nhầm thành scan sạch |
| Scope sai repository | Rule không tác động ngoài phạm vi dự kiến |
| Người xem thiếu quyền | Có đường tiếp nhận để đọc finding phù hợp |
| Sửa finding rồi chạy lại | Kết quả gắn với commit cập nhật |

Dùng repository học tập hoặc thay đổi kiểm thử đã được phép. Không đưa một lỗ hổng thật vào luồng production chỉ để kiểm tra gate.

Mô tả hành vi khi scanner hoặc upload lỗi là phần của thiết kế gate. Cách xử lý phụ thuộc yêu cầu của đội; điều quan trọng là không để một lỗi công cụ bị hiểu thành kết luận an toàn.

## 20. Kết quả scan có thể thay đổi khi tri thức thay đổi

Một dependency không đổi vẫn có thể được gắn advisory mới. Trong Datadog SCA, advisory mới được đối chiếu với inventory thư viện đã biết; góc nhìn repository theo commit và góc nhìn vulnerabilities có ngữ cảnh thời gian khác nhau. [SCA detection và advisory matching](https://docs.datadoghq.com/security/code_security/software_composition_analysis/#how-it-works).

Khi thấy “hôm qua scan sạch, hôm nay có finding”, kiểm tra:

- Có đổi commit hoặc scope không?
- Có đổi ruleset hoặc phiên bản scanner không?
- Có advisory hoặc thông tin phiên bản mới không?
- Inventory được quan sát lần cuối khi nào?
- Đang xem repository commit hay service/runtime?
- Finding cũ được cập nhật trạng thái hay finding mới?

Không lập tức kết luận pipeline đã làm sai hoặc ứng dụng mới đưa dependency đó vào.

Ghi hai mốc riêng:

```text
Thời điểm dữ liệu thành phần được thu thập.
Thời điểm thông tin về vấn đề được biết hoặc cập nhật.
```

Độ mới của hai nguồn đều ảnh hưởng kết luận. Inventory cũ có thể không phản ánh service hiện tại; advisory mới có thể làm thay đổi đánh giá đối với inventory chưa đổi.

## 21. Mở rộng runtime SCA khi cần xác định service đang chạy

Runtime SCA cần Agent, SDK phù hợp và application telemetry theo prerequisites. Tài liệu nêu SDK gửi web traces và có compatibility theo ngôn ngữ; có đường bật trong Code Security hoặc cấu hình SDK được hỗ trợ. [Set up Runtime SCA](https://docs.datadoghq.com/security/code_security/software_composition_analysis/setup_runtime/).

Trong ngôn ngữ được hỗ trợ, cấu hình được tài liệu mô tả có thể dùng:

```text
DD_APPSEC_SCA_ENABLED=true
```

Giá trị trên không tự thay thế các prerequisites. Kiểm tra compatibility và cấu hình cụ thể của service trước khi áp dụng trong môi trường học tập.

Một kế hoạch mở rộng có thể là:

1. Chọn service có nhu cầu ưu tiên rõ.
2. Xác định ngôn ngữ/SDK và đường telemetry.
3. Xác nhận service/env/version được gắn đúng.
4. Bật theo cơ chế và quyền của môi trường.
5. Tạo hoặc quan sát traffic hợp lệ cần thiết.
6. Xem dữ liệu inventory và thời điểm quan sát.
7. Đối chiếu với artifact/deployment.

Không dùng “đã đặt biến môi trường” làm bằng chứng runtime detection hoạt động. Kết quả cần là dữ liệu thực tế của đúng service và version.

Không mặc định runtime SCA bao phủ mọi package của hệ điều hành hay mọi binary trong image. Độ bao phủ thư viện và hạ tầng cần được đọc theo loại sản phẩm tương ứng.

## 22. Xác minh bản sửa ở cả source và runtime

Một PR nâng dependency có thể đi qua nhiều mốc:

```mermaid
flowchart TD
    A[Sửa mã hoặc dependency] --> B[Scan lại đúng commit]
    B --> C[Tests xác nhận hành vi]
    C --> D[Build artifact mới]
    D --> E[Triển khai theo quy trình]
    E --> F[Đối chiếu version và inventory runtime]
    F --> G[Quan sát lỗi, độ trễ và kết quả người dùng]
```

Mỗi bước có một kết luận khác nhau:

| Bước | Điều đã xác nhận |
| --- | --- |
| PR merge | Thay đổi đã vào nhánh đích |
| Scan sau sửa | Finding được xử lý theo dữ liệu và scope scan |
| Test pass | Hành vi được kiểm tra đạt kỳ vọng |
| Build | Artifact cụ thể được tạo |
| Deployment | Artifact được áp dụng theo nguồn triển khai |
| Runtime inventory | Thành phần được quan sát ở service tương ứng |
| Observability | Hành vi vận hành sau thay đổi trong phạm vi đo |

Nếu production chưa triển khai artifact mới, finding runtime có thể vẫn đúng. Nếu triển khai mới chỉ ở một phần fleet, cần ghi phạm vi còn chạy phiên bản cũ.

Với SAST, bản sửa có thể làm finding biến mất nhưng gây thay đổi nghiệp vụ ngoài ý định. Với SCA, nâng version có thể thay API, hiệu năng hoặc cấu hình. Dùng tests và telemetry để xác nhận phần hành vi đó.

Không chỉ nhìn tỷ lệ lỗi tổng thể; kiểm tra endpoint hoặc luồng nghiệp vụ liên quan tới thay đổi.

## 23. Tình huống tổng hợp: dependency đã sửa trong repo nhưng còn ở production

Một tình huống giả định:

```text
Repository checkout-service dùng example-parser 1.4.2.
Advisory minh họa xác định 1.4.2 nằm trong phạm vi ảnh hưởng.
PR cập nhật đường dependency để dùng 1.4.3.
Scan commit mới không còn finding minh họa.
Tests của luồng xử lý dữ liệu đạt.
Artifact A được tạo từ commit mới.
Production vẫn có instance chạy artifact cũ B.
```

Tại thời điểm đó, phát biểu đúng là:

> Source của commit mới đã có kết quả scan phù hợp và artifact A đã được tạo. Chưa hoàn tất triển khai thay thế artifact B trên toàn phạm vi cần xử lý.

Không ghi “đã khắc phục production” chỉ vì PR đã merge.

Sau rollout, đối chiếu:

| Câu hỏi | Bằng chứng |
| --- | --- |
| Có đúng artifact A không? | Deployment record và định danh artifact |
| Service/version khớp không? | Telemetry/runtime metadata |
| Còn phiên bản cũ không? | Inventory hoặc nguồn kiểm kê phù hợp |
| Hành vi đúng không? | Tests, lỗi và kết quả người dùng |
| Có regression độ trễ không? | Metrics/traces ở luồng liên quan |
| Phạm vi nào chưa quan sát đủ? | Ghi rõ nhóm instance hoặc traffic |

Nếu chưa đủ runtime telemetry, dùng nguồn kiểm kê khác đã được xác nhận và ghi giới hạn. Không đợi một màn hình “sạch” bằng cách bỏ bộ lọc hoặc đổi tên service.

## 24. Khi mở rộng sang những loại thành phần khác

SAST và SCA không bao phủ mọi vấn đề của một hệ thống.

| Nhu cầu | Loại khả năng cần tìm hiểu |
| --- | --- |
| Bí mật bị đưa vào repository | Secret scanning |
| Cấu hình hạ tầng trong mã | IaC security |
| Package hệ điều hành hoặc image | Vulnerability management phù hợp hạ tầng |
| Đường ứng dụng lúc chạy | Runtime code analysis hoặc khả năng bảo vệ ứng dụng tương ứng |
| Hành vi tấn công | Các nguồn phát hiện runtime phù hợp |
| Quyền cloud hoặc cấu hình triển khai | Sản phẩm/configuration assessment theo phạm vi đó |

Bảng là định hướng chọn câu hỏi, không phải yêu cầu bật tất cả sản phẩm.

Đừng dùng kết quả SCA của thư viện ứng dụng để kết luận image container không còn lỗ hổng. Đừng dùng SAST để kết luận cấu hình cloud đang chạy đã đúng chỉ vì repository chứa một phần mã hạ tầng.

Mỗi lần mở rộng cần xác định lại đối tượng, độ bao phủ, quyền, nguồn dữ liệu và owner. Một chương trình quan sát tốt cho biết phần nào đã có bằng chứng và phần nào chưa có, thay vì dùng một từ “security” cho toàn bộ hệ thống.

## 25. Quản lý dữ liệu và chi phí theo phạm vi có giá trị

Code findings có thể chứa đường dẫn, đoạn mã và ngữ cảnh nhạy cảm. Inventory dependency cũng có thể mô tả kiến trúc ứng dụng.

Khi thiết kế phần mở rộng, quyết định:

- Repository/service nào cần tham gia.
- Ai cần đọc findings và đoạn mã.
- Công cụ chạy ở đâu.
- Dữ liệu nào được gửi hoặc lưu.
- Thời gian scan và ảnh hưởng tới pipeline.
- Chủ sở hữu credentials và integration.
- Ai tiếp nhận findings và xác nhận sửa.
- Usage/billing của sản phẩm theo cấu hình thực tế.

Không suy ra chi phí Code Security từ mô hình tính phí của CI Visibility hoặc Log Management. Đối chiếu thông tin hiện hành và phạm vi của tổ chức trước khi mở rộng hàng loạt.

Một pilot có ích khi có cả dữ liệu và người sử dụng dữ liệu. Nếu chỉ tạo thêm hàng nghìn findings chưa có owner, chưa thể coi đó là cải thiện quy trình xử lý.

Ưu tiên các chỉ số có hành động đi kèm:

| Chỉ số quản lý | Điều giúp quyết định |
| --- | --- |
| Repository có scan hợp lệ | Độ bao phủ thực |
| Findings đã được triage | Khả năng tiếp nhận |
| Findings gắn owner/service | Đường khắc phục |
| Thời gian tới bản sửa được xác nhận | Hiệu quả quy trình |
| Findings tái xuất hiện | Chất lượng khắc phục và triển khai |
| Scan lỗi hoặc thiếu scope | Khoảng trống dữ liệu |
| Runtime còn phiên bản cũ | Phần triển khai chưa hoàn tất |

Tổng số findings tăng có thể do mở rộng độ bao phủ hoặc advisory mới, không tự chứng minh chất lượng mã giảm. Tổng giảm có thể do scan thiếu dữ liệu, không tự chứng minh đã sửa.

## 26. Bài thực hành: chọn một nhu cầu mở rộng có thể kiểm chứng

Dùng repository hoặc dữ liệu học tập đã được phép. Không cần tạo một lỗ hổng thật trong production.

### Bước 1: Viết câu hỏi

Chọn một câu hỏi: mẫu vấn đề trong first-party code, dependency có advisory hoặc service còn chạy phiên bản cũ.

### Bước 2: Chọn nguồn phù hợp

Giải thích vì sao dùng SAST, static SCA hoặc runtime SCA. Ghi nguồn nào không thể trả lời đầy đủ câu hỏi.

### Bước 3: Xác định scope và compatibility

Ghi repository, commit, ngôn ngữ/package manager hoặc service/SDK. Kiểm tra dữ liệu đầu vào được hỗ trợ.

### Bước 4: Lập bảng quyền

Phân biệt đọc source, upload kết quả, PR comments và merge policy. Chỉ đưa tính năng nằm trong phạm vi thực hành vào kế hoạch.

### Bước 5: Đọc một kết quả

Dùng finding có sẵn hoặc kết quả mẫu được công cụ hỗ trợ. Ghi scan status, scope và bằng chứng; không chỉ chép severity.

### Bước 6: Lập chuỗi truy vết

Nối finding tới commit, run và artifact/service khi dữ liệu cho phép. Chỗ chưa nối được phải được đánh dấu.

### Bước 7: Đề xuất khắc phục

Nêu thay đổi dự kiến, test cần kiểm tra và điều kiện xác minh. Với dependency gián tiếp, xem đường resolve; với SAST, giữ hành vi hợp lệ.

### Bước 8: Ghi tiêu chí hoàn tất

Tách “source đã sửa”, “artifact đã build”, “deployment đã áp dụng” và “runtime đã được xác nhận”. Nếu chỉ làm phân tích, ghi rõ phạm vi chưa thực hiện.

Sản phẩm bài thực hành là một hồ sơ quyết định mở rộng và một ví dụ triage có thể được người khác kiểm tra lại.

## 27. Những cách kết luận cần điều chỉnh

| Kết luận quá rộng | Cách diễn đạt phù hợp hơn |
| --- | --- |
| “Pipeline xanh nên mã an toàn” | Các bước đã cấu hình đạt; cần biết có những loại kiểm tra nào |
| “SAST có finding nên đã bị tấn công” | Có vấn đề cần triage; tình trạng khai thác cần bằng chứng khác |
| “Không có finding nghĩa là không có lỗ hổng” | Không phát hiện trong scope/rules/dữ liệu của scan đó |
| “Dependency trong repo chắc chắn đang chạy production” | Cần nối tới artifact và deployment |
| “Runtime chưa thấy nên có thể bỏ qua” | Kiểm tra độ bao phủ và điều kiện nạp trước khi kết luận |
| “Nâng một dòng version là đã loại bản cũ” | Kiểm tra resolution, artifact và runtime |
| “PR comment sẽ tự chặn merge” | Cần gate và SCM policy có hiệu lực |
| “Scan lỗi nhưng pipeline xanh là đã đạt” | Chưa có kết luận scan cho commit |
| “PR merge là remediation production hoàn tất” | Xác minh deployment và phạm vi còn chạy bản cũ |
| “Severity là thứ tự xử lý duy nhất” | Kết hợp finding đúng với ngữ cảnh và chính sách |
| “Ít findings hơn luôn tốt hơn” | Kiểm tra độ bao phủ, tri thức advisory và trạng thái dữ liệu |
| “Bật mọi scanner là hoàn tất mở rộng” | Cần owner, triage và tiêu chí xác nhận kết quả |

Quan hệ giữa observability và Code Security có ích khi mỗi nguồn giữ đúng vai trò: scan tìm vấn đề theo phạm vi phân tích, CI liên kết việc kiểm tra với thay đổi, tests bảo vệ hành vi và runtime giúp xác nhận thành phần cùng kết quả vận hành. Mở rộng theo một câu hỏi rõ và giữ chuỗi bằng chứng đó giúp đội xử lý findings có căn cứ thay vì chỉ tạo thêm một danh sách cảnh báo.
