# Thử nghiệm trên mã đại diện trước khi áp dụng diện rộng

Lựa chọn công cụ Continuous Inspection không nên chỉ dựa trên danh sách tính năng, điểm benchmark hoặc bản demo của nhà cung cấp. Một công cụ có thể hoạt động tốt trên ví dụ nhỏ nhưng tạo quá nhiều cảnh báo nhiễu trong repository thật, không hiểu framework mà nhóm sử dụng, chạy quá lâu trong CI hoặc không đưa kết quả tới đúng nơi lập trình viên làm việc.

Cách giảm rủi ro là thực hiện một **proof of concept (POC)** trên tập mã đại diện trước khi triển khai diện rộng. POC cần trả lời được công cụ có phân tích đúng loại mã của tổ chức, phát hiện vấn đề có giá trị, hỗ trợ các chỉ số cần theo dõi, tích hợp được vào commit/pull request/CI và vận hành với chi phí chấp nhận được hay không.

Với Continuous Inspection, mục tiêu không phải tìm công cụ có nhiều rule nhất. Mục tiêu là chọn được công cụ hoặc bộ công cụ giúp nhóm nhận diện vấn đề đáng tin cậy, phản hồi đúng lúc và cải thiện chất lượng mã dựa trên bằng chứng.

## 1. Vì sao cần thử nghiệm trên mã đại diện?

Một bản demo thường dùng repository nhỏ, cấu trúc đơn giản và mã được chuẩn bị sẵn. Môi trường thực tế có thể khác nhiều:

- Nhiều ngôn ngữ, framework, phiên bản runtime và hệ thống build.
- Monorepo hoặc nhiều repository có cách tổ chức khác nhau.
- Mã cũ, mã mới, generated code, vendor code và thư mục test.
- Quy tắc nghiệp vụ phức tạp, nhiều abstraction và dependency nội bộ.
- Pipeline có giới hạn thời gian, tài nguyên, quyền truy cập và concurrency.
- Pull request từ fork, branch dài ngày hoặc nhiều lần cập nhật target.
- Yêu cầu bảo mật, quyền riêng tư, lưu trữ dữ liệu và audit.
- Nhiều nhóm phát triển với thói quen review và mức độ quen thuộc công cụ khác nhau.

POC trên mã đại diện cho phép phát hiện các vấn đề này trước khi cấu hình công cụ trở thành tiêu chuẩn cho toàn tổ chức.

### POC cần giảm những rủi ro nào?

| Rủi ro | Câu hỏi cần trả lời trong POC |
|---|---|
| Không tương thích | Công cụ có phân tích được ngôn ngữ, framework và build thực tế không? |
| Finding nhiễu | Tỷ lệ false positive có khiến lập trình viên mất niềm tin không? |
| Bỏ sót vấn đề | Công cụ có phát hiện được các trường hợp quan trọng đã biết không? |
| Không phù hợp workflow | Kết quả có xuất hiện trong IDE, PR và CI đúng lúc không? |
| Chạy chậm | Thời gian phân tích có đáp ứng nhịp commit và pull request không? |
| Metrics không nhất quán | Coverage, duplication, complexity và findings có định nghĩa, phạm vi rõ không? |
| Khó vận hành | Cấu hình, nâng cấp, license, quyền và lưu trữ có thể quản lý không? |
| Chi phí vượt dự kiến | Tổng chi phí triển khai và duy trì có phù hợp giá trị thu được không? |

POC không cần chứng minh mọi khả năng của công cụ. Nó cần xác minh những yêu cầu quan trọng nhất trong bối cảnh hệ thống và đội ngũ sẽ sử dụng công cụ đó.

## 2. Xác định quyết định cần đưa ra trước khi thử nghiệm

Trước khi chọn repository, hãy xác định quyết định mà POC cần hỗ trợ. Ví dụ:

- Chọn một nền tảng phân tích tĩnh làm công cụ chính.
- Chọn bộ công cụ kết hợp: static analysis, coverage, duplication và CI reporting.
- Xác định có thể thay thế công cụ hiện tại hay cần chạy song song.
- Xác định rule nào nên áp dụng cho mọi repository và rule nào cần profile riêng.
- Xác định công cụ có đủ khả năng kiểm soát mã mới qua Quality Gate hay không.
- Xác định mô hình self-hosted hoặc SaaS phù hợp yêu cầu bảo mật và vận hành.

Nên chia yêu cầu thành ba nhóm:

1. **Điều kiện bắt buộc:** thiếu một điều kiện thì công cụ không được chọn, ví dụ hỗ trợ ngôn ngữ chính, chạy trong môi trường được phép hoặc có khả năng tích hợp CI.
2. **Tiêu chí so sánh:** dùng để đánh giá các ứng viên đạt điều kiện bắt buộc, ví dụ độ chính xác, tốc độ, trải nghiệm developer và khả năng báo cáo.
3. **Điều kiện triển khai:** những việc cần hoàn thành trước rollout, ví dụ SSO, backup, quyền truy cập, quy trình nâng cấp và owner vận hành.

Phân loại trước giúp tránh tình huống công cụ có điểm tổng cao nhưng thiếu một năng lực thiết yếu.

## 3. Chọn tập mã đại diện

Tập mã thử nghiệm phải phản ánh những đặc điểm ảnh hưởng tới kết quả phân tích và trải nghiệm sử dụng. Không nên chỉ chọn một thư viện nhỏ, ít dependency hoặc một module có cấu trúc sạch nhất.

Một cách chọn mẫu là phân tầng theo các chiều sau:

| Chiều chọn mẫu | Nên bao gồm | Vì sao cần |
|---|---|---|
| Ngôn ngữ | Các ngôn ngữ chính và phiên bản đang dùng | Xác minh parser, rule và mức hỗ trợ |
| Framework | Framework web, ORM, messaging, UI hoặc framework nội bộ | Kiểm tra hiểu biết về ngữ cảnh và API |
| Kiến trúc | Monolith, service, thư viện dùng chung, module phụ thuộc nhau | Đánh giá phạm vi và dependency |
| Tuổi mã | Legacy code và code mới | Xem khả năng phân biệt nợ cũ với vấn đề mới |
| Độ phức tạp | Hàm nhiều nhánh, luồng dữ liệu, xử lý lỗi và async | Kiểm tra findings có giá trị |
| Test | Unit, integration và test fixture | Xác minh coverage và tích hợp test report |
| Duplication | Đoạn lặp thực tế và đoạn giống cú pháp nhưng khác nghiệp vụ | Kiểm tra nhận diện và chất lượng quyết định |
| CI | Pipeline ngắn, pipeline dài và job chạy song song | Đánh giá thời gian và độ ổn định |
| Bảo mật | Luồng xử lý input, quyền, dữ liệu và dependency | Kiểm tra khả năng phát hiện rủi ro phù hợp |
| Quy mô | Repository nhỏ, vừa và lớn nếu có | Đánh giá hiệu năng và khả năng mở rộng |

### Chọn mẫu theo rủi ro và mức độ đại diện

Một POC có thể bắt đầu với:

- Một repository hoặc module có ngôn ngữ chính.
- Một thành phần có nhiều logic nghiệp vụ và test.
- Một khu vực legacy có findings tồn đọng.
- Một pull request đang hoạt động để thử phản hồi trong review.
- Một pipeline có thời gian chạy và dependency gần với thực tế.

Nếu tổ chức có nhiều ngôn ngữ hoặc loại dự án, hãy thêm ít nhất một mẫu cho mỗi nhóm quan trọng. Không nhất thiết lấy toàn bộ hệ thống ngay từ đầu; nhưng phải ghi rõ phần nào chưa được thử nghiệm để tránh khái quát quá mức.

### Tránh hai kiểu chọn mẫu sai

- **Chỉ chọn mã sạch:** công cụ có thể trông rất tốt vì không phải xử lý các tình huống khó và không có đủ finding để đánh giá.
- **Chỉ chọn mã tệ nhất:** công cụ có thể bị đánh giá thấp bởi một module bất thường không đại diện cho phần lớn hệ thống.

Tập mẫu nên có cả trường hợp phổ biến và trường hợp khó, có cả mã tốt lẫn mã có vấn đề, có cả mã mới và legacy. Mỗi phần được chọn cần có lý do và người hiểu rõ bối cảnh để xác minh kết quả.

## 4. Tạo bộ dữ liệu tham chiếu để kiểm tra findings

Chỉ đếm số finding mà công cụ tạo ra không đủ để đánh giá chất lượng. Một công cụ báo 500 finding chưa chắc tốt hơn công cụ báo 100 finding. Điều quan trọng là bao nhiêu phát hiện đúng, bao nhiêu cảnh báo sai và công cụ có bỏ sót những vấn đề quan trọng đã biết không.

Nên tạo một tập trường hợp tham chiếu đã được người có chuyên môn xem xét:

- Findings đã xác nhận từ các lần review hoặc incident trước.
- Một số code smell có thể kiểm chứng bằng cấu trúc mã.
- Các trường hợp dữ liệu đi từ source tới sink.
- Các trường hợp null, điều kiện biên hoặc xử lý lỗi đã biết.
- Các đoạn duplication đã được xác minh.
- Các hàm có complexity cao và trường hợp complexity thấp làm đối chứng.
- Các trường hợp an toàn nhưng dễ bị rule đơn giản báo nhầm.

Mỗi trường hợp nên có mã định danh, vị trí hoặc commit, mô tả điều kiện, kết luận của reviewer và bằng chứng. Không nên tạo bộ dữ liệu chỉ gồm các ví dụ được viết riêng để khớp rule của một nhà cung cấp.

### Dùng nhãn đã xác minh

Một finding tham chiếu có thể được phân loại:

- True positive: vấn đề thực sự tồn tại trong ngữ cảnh đã xác minh.
- False positive: điều kiện rule mô tả không xảy ra hoặc finding không phản ánh vấn đề trong ngữ cảnh đó.
- Needs review: chưa đủ bằng chứng để kết luận.
- Not applicable: rule không áp dụng cho thành phần hoặc loại mã đó.

Nhãn nên được thống nhất bởi người hiểu nghiệp vụ và kỹ thuật. Nếu các reviewer không đồng thuận, cần ghi lại điểm chưa thống nhất thay vì ép thành một ground truth giả tạo.

### Đánh giá Precision và Recall

Khi có tập tham chiếu đủ tin cậy, có thể dùng:

- Precision = True Positives / (True Positives + False Positives)
- Recall = True Positives / (True Positives + False Negatives)

Ví dụ minh họa:

- Bộ tham chiếu có 40 vấn đề đã được xác nhận.
- Công cụ phát hiện 32 trong số đó.
- Công cụ báo thêm 8 finding bị reviewer xác định là false positive.

Khi đó:

- True Positives = 32.
- False Positives = 8.
- False Negatives = 8.
- Precision = 32 / (32 + 8) = 80%.
- Recall = 32 / (32 + 8) = 80%.

Các con số chỉ có ý nghĩa khi tập tham chiếu được chọn và gán nhãn cẩn thận. Recall đo trên một tập mẫu hữu hạn không chứng minh công cụ phát hiện được mọi vấn đề trong toàn hệ thống. Cũng không nên gộp các rule khác loại vào một tỷ lệ duy nhất nếu mức độ quan trọng và khả năng xác minh của chúng khác nhau.

## 5. Cố định baseline và điều kiện thử nghiệm

Để so sánh công bằng, cần giữ ổn định đầu vào hoặc ghi lại rõ khác biệt giữa các lần chạy.

Nên ghi nhận:

- Commit SHA của repository được phân tích.
- Source và target SHA nếu là PR.
- Merge-base hoặc New Code Definition.
- Scanner và plugin version.
- Quality Profile và tham số rule.
- Quality Gate và threshold.
- Exclusions, inclusions và phạm vi file.
- Phiên bản runtime, compiler và build tool.
- Dependency lockfile hoặc digest.
- Test report và coverage report thuộc cùng commit.
- Runner image, CPU/memory và điều kiện mạng.
- Thời điểm chạy và pipeline run ID.

Nếu so sánh hai công cụ, hãy chạy trên cùng snapshot mã và đầu vào test. Nếu một công cụ dùng cấu hình khác hoặc một công cụ bỏ qua framework, hãy ghi rõ vì kết quả không còn là phép so sánh ngang bằng.

### Tách kết quả mặc định và kết quả đã hiệu chỉnh

Có thể đánh giá theo hai vòng:

1. **Default configuration:** xem trải nghiệm ban đầu, độ phù hợp mặc định và công sức cần để đạt kết quả có ích.
2. **Calibrated configuration:** cho phép nhóm điều chỉnh rule, exclusion, severity mapping và profile theo chính sách đã thống nhất.

Không nên chỉ so sánh cấu hình mặc định nếu tổ chức sẽ phải tùy chỉnh khi triển khai thật. Cũng không nên cho một ứng viên nhiều tuần tinh chỉnh trong khi ứng viên khác chỉ được chạy một lần. Ghi lại thời gian và công sức hiệu chỉnh như một tiêu chí chi phí.

## 6. Xây dựng kịch bản POC có thể lặp lại

Một POC tốt có kịch bản rõ, đầu vào được cố định và kết quả có thể tái kiểm tra.

Ví dụ kịch bản:

| Kịch bản | Cách thử | Điều cần quan sát |
|---|---|---|
| Full branch analysis | Phân tích một commit đã cố định | Độ bao phủ file, findings và thời gian |
| Pull request analysis | Tạo PR có thay đổi đại diện | Finding gắn đúng diff, phản hồi và gate |
| New Code baseline | Dùng baseline đã chọn | Công cụ xác định mã mới đúng theo cấu hình không |
| Coverage import | Nhập report từ test runner | Metric đúng commit, scope và mẫu số |
| Duplication | Phân tích module có đoạn lặp đã biết | Block, dòng trùng và phạm vi mẫu số |
| Complexity | Phân tích hàm có độ phức tạp khác nhau | Metric, vị trí và khả năng giải thích |
| Rule tuning | Điều chỉnh một số rule đã chọn | Số false positive và nguy cơ bỏ sót |
| Rerun/retry | Chạy lại cùng evaluation | Không tạo finding hoặc comment trùng |
| Concurrent PR runs | Chạy hai commit hoặc hai PR đồng thời | Không gắn kết quả sai commit |
| Failure recovery | Ngắt một bước hoặc làm report thiếu | Trạng thái lỗi rõ và retry đúng bước |
| Dashboard/report | Mở báo cáo theo scope | Có thể drill-down tới finding và evidence |

Kịch bản cần phản ánh cách nhóm thực sự làm việc. Nếu developer thường dùng IDE, hãy thử tích hợp IDE. Nếu quyết định merge dựa trên PR check, phải kiểm tra trạng thái check và hành vi khi source/target thay đổi.

## 7. Tiêu chí đánh giá công cụ

Không nên chỉ đánh giá số lượng rule. Một bộ tiêu chí có thể chia thành các nhóm:

### Khả năng phân tích

- Hỗ trợ ngôn ngữ và phiên bản đang dùng.
- Hiểu framework, build system và cấu trúc repository.
- Phân tích tĩnh, dataflow, dependency hoặc các loại finding cần thiết.
- Nhận diện bug, vulnerability, code smell và pattern cấu hình.
- Có rule profile, custom rule hoặc cách mở rộng phù hợp.
- Xử lý được monorepo, generated code và exclusion.

### Chất lượng findings

- Precision và recall trên tập tham chiếu.
- Tỷ lệ false positive theo rule và ngôn ngữ.
- Mức độ giải thích được source, sink, vị trí và điều kiện.
- Khả năng phân loại severity và confidence.
- Khả năng gộp finding trùng và giữ lịch sử.
- Hành động gợi ý có chính xác và khả thi không.

### Metrics và báo cáo

- Coverage import hoặc tích hợp với công cụ coverage phù hợp.
- Duplication và cách hiển thị duplicated blocks/lines.
- Complexity và định nghĩa metric.
- Phân biệt New Code với Overall.
- Baseline, trend và lịch sử phân tích.
- Export/API và khả năng drill-down.
- Ghi rõ commit, branch, scope và thời điểm.

Một nền tảng không nhất thiết tự thực hiện mọi metric. Coverage thường đến từ test runner hoặc coverage collector; nền tảng inspection có thể nhập và hiển thị báo cáo đó. Hãy đánh giá toàn bộ toolchain và hợp đồng dữ liệu giữa các thành phần, không giả định một sản phẩm phải làm mọi việc.

### Developer workflow

- Phản hồi trong IDE hoặc local workflow.
- Finding inline trong pull request.
- Summary và check trong CI.
- Liên kết tới rule description và hướng dẫn sửa.
- Khả năng phân công, triage, suppress và theo dõi trạng thái.
- Chất lượng thông báo, mức độ nhiễu và thời gian phản hồi.
- Khả năng dùng cho developer mới mà không cần đào tạo quá nhiều.

### Hiệu năng và vận hành

- Thời gian full analysis và PR analysis.
- CPU, memory, storage và network.
- Khả năng chạy song song.
- Độ ổn định khi retry hoặc service gián đoạn.
- Khả năng cache và cập nhật scanner.
- Backup, restore, retention và audit.
- Quản trị quyền, SSO và phân tách dự án.
- Khả năng mở rộng khi số repository và developer tăng.

### Bảo mật, quyền riêng tư và tuân thủ

- Mã nguồn được xử lý và lưu ở đâu.
- Có gửi source hoặc metadata ra dịch vụ bên ngoài không.
- Cách quản lý token, credential và secrets.
- Quyền truy cập report và finding.
- Mã hóa khi truyền và khi lưu.
- Retention, deletion và audit log.
- Điều khoản sử dụng, license và yêu cầu tổ chức.
- Cách chạy an toàn với PR từ fork hoặc mã không đáng tin cậy.

### Chi phí toàn phần

- License theo developer, project, LOC, scan hoặc mức sử dụng.
- Hạ tầng và lưu trữ.
- Thời gian cài đặt, cấu hình và bảo trì.
- Công sức hiệu chỉnh rule và xử lý false positive.
- Đào tạo và hỗ trợ developer.
- Chi phí tích hợp với CI, SCM, IDE và hệ thống quản lý công việc.
- Chi phí nâng cấp và chuyển đổi nếu thay công cụ.

## 8. Đánh giá trải nghiệm của developer trong workflow thật

Một công cụ có thể chính xác nhưng không được sử dụng nếu phản hồi chậm, khó hiểu hoặc xuất hiện sai chỗ.

Trong POC, hãy quan sát một số tác vụ thực tế:

1. Developer mở PR và nhận finding mới.
2. Developer mở finding từ comment hoặc check.
3. Developer tìm được rule và hiểu vì sao bị báo.
4. Developer xác minh finding có đúng trong ngữ cảnh không.
5. Developer sửa mã và chạy lại test/analysis.
6. Kết quả mới cập nhật đúng commit.
7. Reviewer xác nhận finding đã được giải quyết.
8. Finding cũ không bị gửi lại không cần thiết.

Thu thập phản hồi từ nhiều vai trò: người viết mã, reviewer, tech lead, security reviewer và người vận hành CI. Không chỉ hỏi “thích công cụ nào”; hãy quan sát thời gian cần để hiểu và xử lý một finding, số lần phải chuyển sang giao diện khác và mức độ cần hỗ trợ.

### Các câu hỏi hữu ích sau mỗi phiên thử

- Finding có chỉ đúng file, dòng và commit không?
- Message có giải thích vấn đề bằng ngôn ngữ dễ hiểu không?
- Có đủ trace hoặc bằng chứng để xác minh không?
- Gợi ý sửa có đúng ngữ cảnh không?
- Người nhận có phân biệt được finding mới và finding cũ không?
- Có thể triage false positive mà không tắt rule quá rộng không?
- Kết quả có cập nhật sau khi push commit mới không?
- Thông báo có bị trùng khi retry không?

## 9. Đánh giá tích hợp CI và khả năng vận hành

POC cần thử từ đầu đến cuối, không chỉ chạy scanner thủ công trên máy cá nhân.

Kiểm tra:

- Pipeline có thể cài đặt và cấu hình theo cách lặp lại không?
- Scanner có checkout hoặc nhận đúng commit SHA không?
- Report có được lưu với đúng run ID và commit không?
- PR check có cập nhật đúng source/target SHA không?
- Quality Gate có phản ánh đúng metric và threshold không?
- Pipeline có phân biệt lỗi scanner với gate failure không?
- Retry có an toàn, không tạo artifact/comment trùng không?
- Run cũ có thể ghi đè trạng thái của commit mới không?
- Thời gian chạy có nằm trong giới hạn của nhóm không?
- Job có chạy an toàn khi PR đến từ fork không?

Một thử nghiệm hữu ích là chạy hai commit liên tiếp của cùng PR, để pipeline đầu hoàn tất sau pipeline thứ hai. Kết quả cũ phải được giữ trong lịch sử nhưng không được ghi đè trạng thái hiện hành của PR.

### Đo thời gian theo từng bước

Không chỉ ghi tổng thời gian pipeline. Nên tách:

- Checkout và chuẩn bị build.
- Compile/build.
- Test.
- Thu thập và import coverage.
- Static analysis.
- Upload và xử lý report.
- Quality Gate evaluation.
- Publish trạng thái về PR.

Nhờ đó, nhóm biết bước nào tạo độ trễ và có thể xác định tối ưu bằng cache, incremental analysis hoặc thay đổi cấu hình.

## 10. So sánh công bằng giữa các ứng viên

Khi so sánh nhiều công cụ, cần dùng cùng tập mã và cùng kịch bản. Tuy nhiên, cũng cần hiểu rằng các công cụ có thể có mô hình phân tích và bộ rule khác nhau. Không nên ép mọi ứng viên phải tạo ra số finding giống nhau.

Một cách so sánh:

1. Chọn cùng commit và cùng scope.
2. Chọn các rule hoặc nhóm vấn đề tương đương về mục tiêu.
3. Ghi rõ rule nào không có đối tác tương đương.
4. Dùng tập tham chiếu đã gán nhãn để kiểm tra findings.
5. Nhờ reviewer xác minh một mẫu finding theo cùng hướng dẫn.
6. So sánh thời gian, tài nguyên và trải nghiệm workflow.
7. Ghi riêng khác biệt do cấu hình hoặc tính năng không hỗ trợ.
8. Đánh giá kết quả mặc định và sau hiệu chỉnh.

Không so sánh trực tiếp “số findings tổng” giữa hai công cụ như một chỉ số chất lượng. Một công cụ có thể chia một vấn đề thành nhiều finding, công cụ khác có thể gộp chúng; rule và phạm vi phát hiện cũng khác nhau.

### Khử trùng lặp khi nhiều công cụ cùng báo

Nếu kết hợp static analyzer, SAST, SCA và coverage tools, một vấn đề có thể được báo nhiều lần. Khi tổng hợp, cần xác định:

- Finding nào cùng một nguyên nhân?
- Finding nào cùng rule nhưng khác vị trí?
- Finding nào là dependency issue, finding nào là source code issue?
- Có thể dùng định danh hoặc mapping chung không?
- Báo cáo tổng hợp có tránh đếm trùng không?

Không xóa một finding chỉ vì công cụ khác cũng báo. Hãy giữ nguồn gốc và trạng thái riêng, rồi liên kết các phát hiện cùng nguyên nhân nếu hệ thống hỗ trợ.

## 11. Scorecard và cách đưa ra quyết định

Một scorecard giúp nhóm ghi lại quyết định có cấu trúc. Ví dụ trọng số minh họa:

| Tiêu chí | Trọng số |
|---|---:|
| Khả năng phân tích ngôn ngữ/framework | 15 |
| Độ chính xác và tính hành động của findings | 20 |
| Tích hợp PR/CI/IDE | 15 |
| Trải nghiệm developer | 10 |
| Metrics, baseline và reporting | 10 |
| Hiệu năng và khả năng mở rộng | 10 |
| Bảo mật, quyền riêng tư và governance | 10 |
| Tổng chi phí sở hữu | 10 |
| **Tổng** | **100** |

Có thể chấm mỗi tiêu chí từ 1 đến 5:

- 1: Không đáp ứng.
- 2: Đáp ứng một phần, cần workaround đáng kể.
- 3: Đáp ứng yêu cầu cơ bản.
- 4: Đáp ứng tốt, chỉ cần điều chỉnh nhỏ.
- 5: Đáp ứng rất tốt và có bằng chứng từ POC.

Điểm có trọng số có thể tính:

`Weighted score = Σ(weight × score / 5)`

Ví dụ minh họa:

| Tiêu chí | Trọng số | Công cụ A | Công cụ B |
|---|---:|---:|---:|
| Language/framework | 15 | 4 | 5 |
| Findings | 20 | 4 | 3 |
| PR/CI/IDE | 15 | 5 | 4 |
| Developer experience | 10 | 3 | 4 |
| Metrics/reporting | 10 | 4 | 3 |
| Performance/scale | 10 | 3 | 5 |
| Security/governance | 10 | 4 | 3 |
| Total cost | 10 | 4 | 3 |
| **Weighted score** | **100** | **79** | **75** |

Điểm trong bảng chỉ là ví dụ về cách tính, không phải đánh giá sản phẩm thực tế. Scorecard cần kèm ghi chú và bằng chứng, không chỉ có con số.

### Điều kiện bắt buộc không nên bị bù bằng điểm tổng

Nếu công cụ không hỗ trợ ngôn ngữ quan trọng, vi phạm yêu cầu dữ liệu hoặc không thể tích hợp với hệ thống CI bắt buộc, điểm cao ở các tiêu chí khác không làm mất rủi ro đó. Hãy đặt các điều kiện pass/fail trước khi tính weighted score.

## 12. Đặt ngưỡng chấp nhận cho POC

Trước khi chạy, nhóm nên thống nhất ngưỡng chấp nhận. Không nên đợi thấy kết quả rồi mới thay đổi tiêu chí để công cụ ưa thích đạt điểm.

Ví dụ về nhóm tiêu chí:

| Nhóm | Ví dụ điều kiện chấp nhận |
|---|---|
| Compatibility | Phân tích được các ngôn ngữ và build quan trọng |
| Accuracy | Precision/recall đạt mức nhóm thống nhất trên tập tham chiếu |
| Actionability | Reviewer xác minh được finding từ vị trí và bằng chứng |
| CI integration | Kết quả gắn đúng commit và Quality Gate được publish chính xác |
| Performance | Thời gian PR analysis nằm trong giới hạn workflow |
| Reliability | Retry không tạo trạng thái hoặc thông báo trùng |
| Governance | Đáp ứng yêu cầu lưu trữ, quyền và audit |
| Operations | Có owner, backup, nâng cấp và hướng xử lý sự cố |
| Cost | Tổng chi phí nằm trong ngân sách và có mô hình tăng trưởng rõ |

Ngưỡng cụ thể phải được chọn theo mức rủi ro và nhu cầu tổ chức. Không có một con số precision, recall hoặc thời gian chạy phù hợp cho mọi dự án.

## 13. Ví dụ POC cho một hệ thống backend

Giả sử nhóm muốn chọn công cụ cho một hệ thống backend có Java, một số service cũ, REST API, database và CI chạy trên pull request.

### Phạm vi mẫu

- Một service có nhiều logic nghiệp vụ và test.
- Một module legacy có complexity và duplication cao.
- Một endpoint nhận input từ request và truy cập database.
- Một thư viện dùng chung được nhiều service gọi.
- Một PR đại diện có thay đổi mới.
- Một pipeline có test report và coverage report.

### Kịch bản

1. Pin commit SHA và cấu hình build.
2. Chạy công cụ A và B trên cùng snapshot.
3. Thu thập findings và thời gian từng bước.
4. Reviewer phân loại một mẫu finding theo rule và mức độ.
5. So sánh với tập tham chiếu đã xác minh.
6. Chạy PR analysis và kiểm tra inline feedback.
7. Thêm test để xác minh coverage report được nhập đúng.
8. Kiểm tra duplication và complexity ở module legacy.
9. Retry upload report để kiểm tra idempotency.
10. Chạy hai PR/commit liên tiếp để kiểm tra stale result.
11. Thu thập phản hồi developer và reviewer.
12. Tổng hợp scorecard, rủi ro còn lại và chi phí vận hành.

### Báo cáo kết quả POC nên có

- Mục tiêu và phạm vi.
- Repository, commit SHA và môi trường.
- Phiên bản công cụ, profile và gate.
- Kịch bản đã chạy và kịch bản chưa chạy.
- Findings đã xác minh, false positives và missed cases trên tập tham chiếu.
- Coverage/duplication/complexity và định nghĩa scope.
- Thời gian, tài nguyên và độ ổn định.
- Phản hồi developer và reviewer.
- Rủi ro bảo mật, governance và license.
- Scorecard và các điều kiện bắt buộc.
- Đề xuất chọn, thử thêm hoặc loại ứng viên.
- Kế hoạch pilot và rollout.

## 14. Từ POC tới pilot và rollout

POC thành công không có nghĩa phải bật ngay cho mọi repository. Nên chuyển qua pilot có kiểm soát:

1. Chọn một hoặc vài nhóm đại diện.
2. Chạy ở chế độ quan sát (report-only) trong thời gian đầu nếu phù hợp.
3. Hiệu chỉnh profile, exclusion và severity mapping dựa trên bằng chứng.
4. Đào tạo developer cách đọc finding và triage.
5. Theo dõi false-positive feedback, thời gian phản hồi và CI duration.
6. Chỉ bật Quality Gate blocking cho các điều kiện đã được kiểm chứng.
7. Đặt quy trình exception có owner, reason và review date.
8. Mở rộng theo nhóm repository hoặc ngôn ngữ.
9. Theo dõi hiệu năng, chi phí và adoption sau mỗi giai đoạn.
10. Giữ phương án rollback hoặc chạy song song trong giai đoạn chuyển đổi nếu cần.

### Rollout theo mức độ kiểm soát

| Giai đoạn | Cách áp dụng | Mục tiêu |
|---|---|---|
| POC | Tập mã giới hạn, không ảnh hưởng merge | Xác minh năng lực và rủi ro |
| Pilot | Một số nhóm, report-only hoặc gate mềm | Hiệu chỉnh workflow và rule |
| Controlled blocking | Chặn các điều kiện đã xác nhận trên mã mới | Ngăn vấn đề mới tích lũy |
| Wider rollout | Mở rộng repository và nhóm | Chuẩn hóa thực hành |
| Continuous tuning | Review rule, metrics và chi phí định kỳ | Duy trì giá trị lâu dài |

Không nên bật hàng loạt gate nghiêm ngặt trên toàn bộ legacy code ngay từ đầu nếu chưa có baseline và kế hoạch xử lý nợ cũ. Có thể tập trung gate vào New Code trong khi theo dõi backlog cũ riêng.

## 15. Những sai lầm thường gặp khi thử nghiệm công cụ

| Sai lầm | Hệ quả | Cách tránh |
|---|---|---|
| Chọn công cụ theo demo | Bỏ qua vấn đề trên repository thật | Dùng mã đại diện và workflow thật |
| Chỉ đo số findings | Khuyến khích công cụ báo nhiều nhưng nhiễu | Dùng precision, recall và review thủ công |
| Chọn mẫu quá sạch | Không thử được legacy, framework và luồng khó | Lấy mẫu theo nhiều chiều |
| Chọn mẫu chỉ có mã tệ | Kết quả không đại diện | Có cả mã mới, legacy và mã sạch |
| So sánh trên commit khác nhau | Kết quả không công bằng | Cố định source snapshot và đầu vào |
| Dùng profile khác nhau nhưng không ghi nhận | Không biết chênh lệch do tool hay rule | Ghi cấu hình và tách default/calibrated |
| Chỉ xem tính năng, bỏ qua CI | Công cụ không phù hợp nhịp phát triển | Đo PR latency và trải nghiệm thực tế |
| Bỏ qua false negatives | Có cảm giác an toàn giả | Dùng tập tham chiếu đã xác minh |
| Chỉ tính license | Đánh giá thiếu chi phí vận hành và hiệu chỉnh | Tính Total Cost of Ownership |
| Chọn theo weighted score bất chấp điều kiện bắt buộc | Rủi ro thiết yếu bị che bởi điểm tổng | Đặt hard gates trước scorecard |
| Rollout ngay sau POC | Phát sinh nhiễu và phản kháng | Có pilot, đào tạo và rollout từng bước |
| Không xác định owner | Công cụ xuống cấp sau khi triển khai | Chỉ định owner vận hành và review định kỳ |

## 16. Checklist POC lựa chọn công cụ

- [ ] Mục tiêu và quyết định cần hỗ trợ được xác định trước.
- [ ] Điều kiện bắt buộc, tiêu chí so sánh và điều kiện triển khai được tách riêng.
- [ ] Tập mã có ngôn ngữ, framework, legacy, code mới và độ phức tạp đại diện.
- [ ] Có bộ trường hợp tham chiếu đã được reviewer gán nhãn.
- [ ] Commit SHA, baseline, scanner, profile, gate và môi trường được ghi nhận.
- [ ] Các ứng viên được chạy trên cùng snapshot và kịch bản tương đương.
- [ ] Precision, recall, false positives và missed cases được đánh giá phù hợp.
- [ ] Coverage, duplication và complexity có định nghĩa và scope rõ.
- [ ] PR/CI/IDE workflow được thử trong điều kiện thực tế.
- [ ] Runtime, CPU, memory, concurrency và retry được đo.
- [ ] Security, privacy, permissions, retention và audit được xem xét.
- [ ] License, hạ tầng, cấu hình, hỗ trợ và vận hành được tính vào tổng chi phí.
- [ ] Scorecard có bằng chứng và hard gates không bị bù bằng điểm tổng.
- [ ] Rủi ro chưa được kiểm tra được ghi rõ.
- [ ] Có kế hoạch pilot, rollout, owner và rollback.
- [ ] Chỉ bật blocking gate khi điều kiện đã được xác minh và có quy trình exception.

## Kết luận

Thử nghiệm trên mã đại diện giúp nhóm đánh giá công cụ Continuous Inspection trong điều kiện gần với công việc thật trước khi áp dụng diện rộng. Một POC đáng tin cậy cần tập mã có tính đại diện, baseline và cấu hình được cố định, bộ finding tham chiếu đã xác minh, kịch bản PR/CI thực tế và tiêu chí đánh giá được thống nhất trước.

Quyết định nên dựa trên độ chính xác và tính hành động của findings, khả năng hỗ trợ metrics, trải nghiệm developer, tích hợp CI, hiệu năng, bảo mật, khả năng vận hành và tổng chi phí sở hữu. Sau POC, hãy pilot theo từng giai đoạn, hiệu chỉnh rule và chỉ áp dụng gate blocking khi có đủ bằng chứng. Cách tiếp cận này giúp chọn công cụ phù hợp với hệ thống, giảm cảnh báo nhiễu và xây dựng quy trình cải thiện chất lượng mã có thể duy trì lâu dài.

