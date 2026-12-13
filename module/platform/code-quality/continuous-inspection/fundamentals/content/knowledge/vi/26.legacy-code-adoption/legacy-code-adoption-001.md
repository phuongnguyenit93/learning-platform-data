# Khảo sát chất lượng hiện tại và khả năng tạo bằng chứng

Khi đưa kiểm tra chất lượng liên tục vào một codebase đã tồn tại lâu năm, nhóm cần hiểu hiện trạng trước khi chọn rule, đặt quality gate hoặc yêu cầu tăng coverage. Mã cũ thường có lịch sử thay đổi dài, nhiều module với mức độ quan trọng khác nhau, test chưa đồng đều và quy trình build phụ thuộc vào môi trường đặc thù. Nếu bắt đầu bằng một ngưỡng chất lượng áp dụng cho toàn repository mà chưa hiểu dữ liệu đầu vào, nhóm có thể tạo ra hàng loạt cảnh báo khó xử lý hoặc đưa ra quyết định dựa trên báo cáo thiếu tin cậy.

Khảo sát hiện trạng nhằm trả lời hai câu hỏi: **chất lượng của hệ thống đang ở mức nào theo bằng chứng hiện có, và nhóm có thể tạo ra bằng chứng mới một cách ổn định đến đâu?** Câu hỏi thứ nhất xem xét mã nguồn, test, finding, coverage, duplication, complexity, dependency và rủi ro vận hành. Câu hỏi thứ hai xem xét khả năng build lại, chạy test, thu báo cáo, phân tích đúng commit và truy vết kết quả trong CI.

Kết quả khảo sát là baseline có phạm vi, nguồn dữ liệu và giới hạn rõ ràng. Baseline giúp nhóm ưu tiên cải tiến trên mã cũ, theo dõi xu hướng và áp dụng nguyên tắc không làm xấu thêm chất lượng khi thay đổi mã.

## 1. Mục tiêu và phạm vi khảo sát

Khảo sát không nhằm chứng minh toàn bộ hệ thống không có lỗi. Nó tạo một bức tranh có thể kiểm chứng về những gì đã biết, những gì chưa biết và những gì cần đo thêm.

Các mục tiêu chính:

- Xác định repository, module, service và luồng nghiệp vụ thuộc phạm vi.
- Xác định mã nào đang được sử dụng, mã nào ít thay đổi, mã nào có rủi ro cao.
- Đánh giá khả năng build và chạy test một cách lặp lại.
- Thu thập báo cáo coverage, phân tích tĩnh, duplication và complexity nếu công cụ hỗ trợ.
- Kiểm kê finding hiện có, phân biệt vấn đề cũ, vấn đề mới và cảnh báo chưa xác minh.
- Đánh giá chất lượng của bằng chứng: nguồn, thời điểm, commit, cấu hình và khả năng tái tạo.
- Nhận diện khoảng trống trong công cụ, test, dữ liệu và quy trình CI.
- Tạo baseline để lập kế hoạch áp dụng dần trên mã cũ.

Phạm vi cần được ghi rõ trước khi thu thập dữ liệu. Một khảo sát có thể bao gồm toàn bộ repository, một service, một nhóm module hoặc một luồng nghiệp vụ. Không nên suy rộng kết quả của một module đã được kiểm tra sang những module chưa được build hoặc scan.

### Đơn vị khảo sát

Tùy hệ thống, đơn vị khảo sát có thể là repository/project, module hoặc package, service được triển khai độc lập, thành phần dùng chung hoặc một luồng nghiệp vụ quan trọng như thanh toán, phân quyền và xử lý dữ liệu.

Nên chọn đơn vị vừa đủ nhỏ để xác định chủ sở hữu và hành động cải tiến, nhưng đủ lớn để nhìn thấy dependency và ảnh hưởng liên module. Với monorepo, một báo cáo tổng hợp có thể che giấu module yếu; cần có phân rã theo thành phần.

## 2. Lập bản đồ codebase trước khi đo

Trước khi chạy analyzer, hãy hiểu cấu trúc repository và cách mã được xây dựng. Cần xác định ngôn ngữ, build tool, runtime, module, entry point, generated code, thư viện nội bộ và dependency quan trọng.

Một inventory ban đầu có thể gồm:

| Hạng mục | Thông tin cần ghi | Vì sao cần |
|---|---|---|
| Repository | URL nội bộ, default branch, owner | Xác định nguồn và người chịu trách nhiệm |
| Module/service | Tên, đường dẫn, ranh giới triển khai | Chia phạm vi báo cáo |
| Ngôn ngữ/runtime | Ngôn ngữ, phiên bản JDK/runtime | Chọn analyzer và môi trường build |
| Build system | Gradle, Maven, npm, Make hoặc công cụ khác | Xác định cách tái tạo build |
| Entry point | Ứng dụng, job, function hoặc thư viện | Hiểu mã được thực thi |
| Dependency | Thư viện nội bộ và bên ngoài quan trọng | Xác định rủi ro và ảnh hưởng thay đổi |
| Test | Unit, integration, contract, end-to-end | Hiểu bằng chứng hành vi hiện có |
| Generated code | Thư mục và cách sinh mã | Tránh tính sai metric hoặc sửa nhầm |
| CI workflow | Job, trigger, runner và artifact | Đánh giá khả năng tự động hóa |
| Chủ sở hữu | Team hoặc người phụ trách | Gắn finding với hành động |

### Xác định mã thuộc phạm vi phân tích

Không phải mọi file trong repository đều là mã sản phẩm. Có thể có mã sinh tự động, vendor code, fixture, ví dụ, migration, script build và test. Cần xác định rõ include/exclude path và lý do.

Việc loại trừ quá rộng có thể che giấu mã cần kiểm tra; việc đưa toàn bộ file sinh tự động vào metric có thể làm coverage hoặc duplication không phản ánh chất lượng mã do nhóm duy trì. Mỗi quy tắc loại trừ cần có owner, lý do và phạm vi.

| Nhóm file | Cách xử lý dự kiến | Điều cần xác minh |
|---|---|---|
| Source code sản phẩm | Phân tích và theo dõi | Có nằm trong build thực tế không |
| Test code | Chạy test, có thể áp rule riêng | Có được nhận diện đúng là test không |
| Generated source | Xác định có cần scan hay loại trừ metric | Có thể tái sinh từ schema hay không |
| Vendor/third-party code | Thường tách khỏi mã do nhóm sở hữu | Có được đóng gói hoặc chỉnh sửa nội bộ không |
| Migration/configuration | Đánh giá theo rủi ro riêng | Có ảnh hưởng dữ liệu và môi trường không |
| Build scripts | Kiểm tra vì ảnh hưởng pipeline | Có thể chạy từ clean checkout không |

## 3. Đánh giá khả năng build lại

Bằng chứng phân tích chỉ đáng tin nếu nhóm biết chính xác source và môi trường nào đã được build. Với codebase cũ, build có thể phụ thuộc JDK cũ, package registry nội bộ, biến môi trường, file cấu hình ngoài repository hoặc dịch vụ không còn hoạt động.

Hãy thử build từ một checkout sạch trong môi trường gần với CI dự kiến. Ghi lại:

- Commit SHA và branch được build.
- Hệ điều hành, kiến trúc và phiên bản runtime.
- Phiên bản build tool và plugin.
- Dependency được resolve và nguồn repository.
- Các biến môi trường không nhạy cảm có ảnh hưởng đến build.
- Bước nào cần secret hoặc quyền truy cập đặc biệt.
- Bước nào phụ thuộc dịch vụ bên ngoài.
- Thời gian build và lỗi có thể tái hiện.

### Build thành công chưa đồng nghĩa có thể tạo bằng chứng chất lượng

Một lệnh build có thể chỉ biên dịch mà không chạy test, không tạo coverage hoặc không thực thi analyzer. Cần liệt kê rõ task/goal thực tế được chạy và artifact được sinh ra.

Với dự án Java, ví dụ các lệnh có thể được dùng để khảo sát:

~~~bash
./gradlew clean build
./gradlew tasks
./gradlew test
~~~

Hoặc Maven:

~~~bash
mvn --batch-mode clean verify
mvn help:effective-pom
~~~

Đây là lệnh tham khảo; task và plugin thực tế phụ thuộc cấu hình dự án. Không giả định build hoặc verify đã bao gồm mọi kiểm tra chất lượng. Hãy xem task graph, Maven lifecycle và log của job để biết điều gì thực sự được thực thi.

### Phân loại kết quả build

| Trạng thái | Ý nghĩa | Cách ghi nhận |
|---|---|---|
| Build thành công từ clean checkout | Có thể tái tạo build trong môi trường đã thử | Ghi commit, môi trường và lệnh |
| Build thất bại do mã | Có lỗi biên dịch hoặc cấu hình liên quan source | Ghi lỗi và module bị ảnh hưởng |
| Build thất bại do môi trường | Thiếu toolchain, registry, secret hoặc service | Ghi rõ đây chưa phải bằng chứng về chất lượng source |
| Build chỉ chạy một phần | Một số module/task chưa được thực thi | Đánh dấu phạm vi chưa được xác minh |
| Build không tái hiện được | Kết quả phụ thuộc điều kiện không được kiểm soát | Điều tra dependency, generated code và môi trường |

Không gộp lỗi hạ tầng thành lỗi mã nguồn. Ngược lại, cũng không đánh dấu build đạt nếu một số module bị bỏ qua mà không ghi rõ.

## 4. Kiểm kê test và khả năng tạo bằng chứng hành vi

Test cho biết nhóm có thể kiểm tra hành vi nào của hệ thống. Khi khảo sát code cũ, cần hiểu cả số lượng test lẫn chất lượng và độ tin cậy của chúng.

Phân loại test:

- **Unit test:** kiểm tra hàm, lớp hoặc thành phần nhỏ trong điều kiện tương đối cô lập.
- **Integration test:** kiểm tra tương tác giữa các module, database, message broker hoặc service.
- **Contract test:** kiểm tra hợp đồng giữa producer và consumer.
- **End-to-end test:** kiểm tra luồng người dùng hoặc nghiệp vụ xuyên hệ thống.
- **Regression test:** tái hiện một lỗi đã xảy ra để bảo đảm không tái phát.
- **Characterization test:** ghi lại hành vi hiện tại của code cũ khi đặc tả không đầy đủ.

Với legacy code, characterization test hữu ích khi nhóm chưa thể xác định ngay hành vi mong muốn nhưng cần refactor an toàn. Test ghi lại hành vi hiện tại không tự chứng minh hành vi đó đúng về nghiệp vụ; cần đánh dấu giả định và xác nhận với owner.

### Kiểm tra chất lượng test

Không chỉ đếm test case. Hãy xem:

- Test có assertion kiểm tra kết quả quan trọng không?
- Test có chạy ổn định nhiều lần không?
- Test có phụ thuộc thứ tự, thời gian hoặc dữ liệu dùng chung không?
- Test có thể chạy từ clean checkout không?
- Test có bao phủ các nhánh lỗi và điều kiện biên quan trọng không?
- Test thất bại có chỉ ra nguyên nhân rõ ràng không?
- Có test bị disable, ignored hoặc quarantine quá lâu không?
- Test có kiểm tra behavior hay chỉ xác nhận phương thức được gọi?

Một bộ test có nhiều test nhưng assertion yếu có thể tạo cảm giác an toàn giả. Ghi nhận các giới hạn này cùng với số liệu coverage.

### Test flaky và test bị bỏ qua

Nếu test không ổn định, kết quả pass của một lần chạy không đủ để kết luận. Ghi nhận tỷ lệ thất bại lặp lại, môi trường, thời gian và các dependency ngoài. Test bị skip cần có lý do, owner và kế hoạch xử lý; không tính nó như bằng chứng test đã chạy.

## 5. Đánh giá coverage hiện có

Coverage cho biết phần mã nào được thực thi trong một lần chạy test theo định nghĩa của công cụ. Các loại thường gặp gồm line coverage, statement coverage, branch coverage và function/method coverage.

Các công cụ khác nhau có thể định nghĩa metric và mẫu số khác nhau. Khi so sánh, phải dùng cùng loại coverage, phạm vi file và cách loại trừ.

### Những điều cần kiểm tra trong báo cáo

- Report được tạo từ test run nào?
- Report thuộc commit SHA nào?
- Có bao gồm đúng module và source set không?
- Generated code và test code có bị tính nhầm không?
- Có file source không được mapping hoặc không được instrument không?
- Branch coverage có được bật và hỗ trợ không?
- Test bị skip hoặc thất bại có ảnh hưởng cách tạo report không?
- Report có được scanner nhập đúng định dạng và đúng thời điểm không?

Coverage tổng thể có thể che giấu module quan trọng có coverage thấp. Nên xem cả tổng thể, theo module và theo vùng mã có rủi ro cao.

### Coverage không chứng minh test có chất lượng

Một dòng mã có thể được chạy nhưng không có assertion kiểm tra kết quả. Một test có thể đi qua nhánh nhưng không xác minh side effect hoặc trạng thái cuối. Vì vậy, coverage cần được đọc cùng test case, assertion và rủi ro nghiệp vụ.

Ví dụ, một phương thức tính phí có thể đạt line coverage cao nhưng thiếu test ở ngưỡng miễn phí, trường hợp hoàn tiền hoặc dữ liệu không hợp lệ. Báo cáo coverage là tín hiệu để tìm khoảng trống, không phải bằng chứng duy nhất về độ đúng.

## 6. Khảo sát finding từ phân tích tĩnh

Static analysis có thể phát hiện lỗi tiềm ẩn, vấn đề bảo mật, vi phạm quy ước và dấu hiệu khó bảo trì mà không cần chạy toàn bộ ứng dụng. Trên codebase cũ, lần scan đầu thường tạo ra nhiều finding đã tồn tại từ trước.

Khi khảo sát, cần ghi nhận:

- Tên công cụ, phiên bản và engine.
- Rule set hoặc quality profile revision.
- Project/module và commit được phân tích.
- Include/exclude path.
- Finding theo rule, loại và mức độ.
- Finding mới so với baseline nếu công cụ hỗ trợ.
- False positive hoặc finding chưa xác minh.
- Suppression và lý do.
- Trạng thái phân tích có hoàn tất hay không.

### Phân loại finding

| Nhóm | Câu hỏi xác minh |
|---|---|
| Bug/error | Có đường thực thi nào tạo hành vi sai hoặc crash không? |
| Security | Có thể khai thác trong ngữ cảnh ứng dụng và quyền thực tế không? |
| Reliability | Có thể gây lỗi vận hành, mất dữ liệu hoặc suy giảm dịch vụ không? |
| Maintainability | Có làm thay đổi khó hiểu, khó kiểm thử hoặc khó sửa không? |
| Style/convention | Có ảnh hưởng readability hoặc chuẩn nhóm không? |
| False positive | Rule có áp dụng sai ngữ cảnh hoặc thiếu thông tin không? |
| Needs review | Chưa đủ bằng chứng để xác định tác động |

Không đánh đồng mức severity của công cụ với mức rủi ro nghiệp vụ. Finding nghiêm trọng cần được xác minh theo đường dữ liệu, khả năng khai thác, exposure và tác động thực tế. Finding style có thể ít rủi ro nhưng vẫn hữu ích để chuẩn hóa mã mới.

### Phân biệt finding cũ và finding mới

Nếu scanner hỗ trợ new code definition hoặc baseline, hãy ghi rõ mốc được sử dụng. Không thể gọi một finding là cũ chỉ vì nó nằm trong file lâu năm; nó có thể vừa được kích hoạt bởi thay đổi mới. Cần xem thời điểm, phạm vi diff, baseline và cách công cụ đối chiếu finding.

Nếu chưa có lịch sử phân tích đáng tin, lần scan đầu nên được ghi là baseline scan. Không tuyên bố toàn bộ finding là nợ cũ đã xác nhận nếu chưa có dữ liệu lịch sử.

## 7. Khảo sát duplication và complexity

Duplication và complexity cung cấp góc nhìn về khả năng bảo trì. Chúng hữu ích để tìm vùng mã lặp lại hoặc có cấu trúc điều khiển khó hiểu, nhưng cần hiểu định nghĩa của công cụ.

### Duplication

Kiểm tra:

- Công cụ phát hiện trùng lặp theo token, dòng hay cấu trúc.
- Ngưỡng đoạn mã tối thiểu.
- Có chuẩn hóa tên biến, whitespace hoặc literal không.
- File generated, test, migration hoặc vendor có được loại trừ không.
- Metric là số block, số dòng trùng hay tỷ lệ trên phạm vi nào.
- Các đoạn trùng có cùng ý nghĩa nghiệp vụ hay chỉ giống cú pháp.

Duplication không phải lúc nào cũng cần loại bỏ. Một số đoạn giống nhau có thể đại diện cho quy tắc nghiệp vụ khác nhau hoặc cần tách biệt để tránh coupling. Hãy ưu tiên duplication có cùng ý nghĩa và thường thay đổi cùng nhau.

### Complexity

Có nhiều metric khác nhau:

- Cyclomatic complexity ước lượng số đường đi độc lập qua cấu trúc điều khiển.
- Cognitive complexity ước lượng mức khó hiểu khi đọc logic lồng nhau và luồng điều khiển.
- Một số công cụ tính complexity ở cấp phương thức, file hoặc module.

Không so sánh trực tiếp số complexity từ hai công cụ nếu định nghĩa và phạm vi khác nhau. Hãy xem các phương thức vượt ngưỡng, nhánh điều kiện, độ lồng nhau và khả năng viết test. Complexity cao là tín hiệu cần review, không tự động chứng minh có bug.

### Dùng metric để tìm vùng ưu tiên

Kết hợp duplication, complexity với tần suất thay đổi và mức độ quan trọng nghiệp vụ. Một module có complexity cao nhưng ít thay đổi và ít ảnh hưởng có thể chưa phải ưu tiên trước một module có complexity vừa phải nhưng liên tục gây incident.

## 8. Kết hợp lịch sử thay đổi và dữ liệu vận hành

Metric tĩnh chỉ cho biết một phần của rủi ro. Lịch sử thay đổi và bằng chứng vận hành giúp hiểu vùng nào thường xuyên gặp vấn đề.

Có thể thu thập:

- Tần suất commit và số người thường sửa module.
- File hoặc module có nhiều lần sửa nóng.
- Bug được ghi nhận và lỗi hồi quy.
- Incident, rollback hoặc hotfix liên quan.
- Thời gian khôi phục và mức độ ảnh hưởng dịch vụ.
- Dependency có lịch sử nâng cấp khó khăn hoặc rủi ro bảo mật.
- Module ít owner hoặc kiến thức tập trung ở một người.

Git history có thể hỗ trợ xác định vùng thay đổi thường xuyên:

~~~bash
git log --oneline --decorate -n 30
git log --format='%H %ad %s' --date=short -- path/to/module
git shortlog -sne
~~~

Các lệnh này chỉ cung cấp dấu vết commit và tác giả theo dữ liệu Git. Chúng không chứng minh chất lượng hay trách nhiệm cá nhân. Dùng lịch sử để tìm vùng cần hỗ trợ, hiểu dependency và phân bổ review; không dùng số commit để xếp hạng lập trình viên.

### Hotspot: kết hợp độ phức tạp và tần suất thay đổi

Một hotspot có thể được xác định bằng cách kết hợp mức complexity hoặc số finding đáng chú ý, tần suất file/module thay đổi, tác động nghiệp vụ, lịch sử lỗi hoặc incident, khả năng kiểm thử và độ rõ của ownership.

Đây là cách ưu tiên tương đối. Không nên gán một điểm rủi ro chính xác nếu chưa có mô hình và dữ liệu đủ tốt. Có thể phân loại High/Medium/Low kèm lý do và người xác nhận.

## 9. Đánh giá khả năng tạo bằng chứng trong CI

Sau khi hiểu codebase, cần xác minh pipeline có thể tạo báo cáo nhất quán cho mỗi commit hoặc PR.

Một luồng bằng chứng thường gồm:

1. Checkout đúng source commit và lấy đủ Git history cần thiết.
2. Chuẩn bị runtime, build tool, dependency và cấu hình.
3. Build các module thuộc phạm vi.
4. Chạy test theo nhóm và tạo test report.
5. Tạo coverage report từ chính test run đó.
6. Chạy analyzer với rule/profile đã xác định.
7. Gửi báo cáo lên nền tảng phân tích hoặc lưu artifact.
8. Đánh giá quality gate và công bố trạng thái CI/PR.
9. Lưu metadata để truy vết và tái hiện.

Không phải mọi job đều phải chạy tất cả bước. Nhưng nếu một báo cáo được dùng làm điều kiện merge, cần xác minh nó đã được tạo, upload và đánh giá thành công trên đúng commit.

### Kiểm tra metadata tối thiểu

| Metadata | Vai trò |
|---|---|
| Repository/project | Xác định codebase |
| Commit SHA | Xác định chính xác source |
| Branch/PR key | Xác định đối tượng đánh giá |
| Base SHA/baseline | Xác định phạm vi mã mới |
| Build tool và runtime version | Tái hiện môi trường |
| Analyzer/scanner version | Tái hiện phương pháp phân tích |
| Rule/profile revision | Tái hiện tiêu chí |
| Test selection và test status | Biết test nào đã chạy |
| Report path/format | Truy cập dữ liệu gốc |
| CI run ID và timestamp | Truy vết lần chạy |
| Analysis status | Phân biệt complete, failed hoặc incomplete |

Nếu scanner chạy trên commit khác với commit tạo coverage report, không nên ghép hai dữ liệu như thể chúng cùng mô tả một phiên bản.

## 10. Đánh giá độ tin cậy của bằng chứng

Một báo cáo có nhiều số liệu chưa chắc là bằng chứng tốt. Bằng chứng cần đủ nguồn gốc, phạm vi và khả năng tái tạo để người khác kiểm tra.

Có thể đánh giá theo sáu tiêu chí:

1. **Nguồn gốc (provenance):** biết công cụ, phiên bản, pipeline và commit tạo ra dữ liệu.
2. **Phạm vi (scope):** biết module, file, loại mã và phần nào bị loại trừ.
3. **Tính mới (freshness):** biết thời điểm tạo và dữ liệu còn phù hợp với source hiện tại không.
4. **Tính lặp lại (reproducibility):** có thể chạy lại với cùng đầu vào và giải thích khác biệt không.
5. **Tính toàn vẹn (integrity):** artifact không bị thay thế, trộn từ run khác hoặc sửa sau khi tạo.
6. **Tính liên quan (relevance):** metric và finding có trả lời câu hỏi chất lượng cần đánh giá không.

Ví dụ, coverage report không có commit SHA và không rõ test run là bằng chứng yếu. Báo cáo static analysis có scanner version, profile revision, source SHA, project scope và trạng thái hoàn tất là bằng chứng có thể truy vết tốt hơn.

### Phân cấp độ tin cậy

| Mức | Đặc điểm | Cách sử dụng |
|---|---|---|
| Đã xác minh | Nguồn, commit, cấu hình, phạm vi và trạng thái đầy đủ; có thể tái tạo | Có thể dùng làm baseline hoặc điều kiện gate phù hợp |
| Có điều kiện | Có báo cáo nhưng thiếu một số metadata hoặc phạm vi chưa đầy đủ | Dùng để định hướng khảo sát; cần xác minh trước khi chặn merge |
| Tham khảo | Dữ liệu thủ công, cũ hoặc chưa rõ nguồn | Chỉ dùng để tạo giả thuyết và kế hoạch thu thập lại |
| Không hợp lệ | Sai commit, sai project, report lỗi hoặc bị trộn nguồn | Không dùng để kết luận chất lượng |

Không nên biến phân cấp này thành một điểm số giả chính xác. Hãy ghi rõ lý do gán mức và bằng chứng còn thiếu.

## 11. Tạo baseline hiện trạng

Baseline là ảnh chụp có kiểm soát của trạng thái chất lượng tại một mốc cụ thể. Nó giúp phân biệt vấn đề đã tồn tại với thay đổi mới và theo dõi cải tiến theo thời gian.

Một baseline nên ghi:

- Commit SHA và ngày tạo.
- Repository, project và module trong phạm vi.
- Build/test status.
- Coverage theo loại metric và phạm vi.
- Finding theo loại, severity và rule.
- Duplication và complexity theo định nghĩa công cụ.
- Rule/profile revision.
- Scanner/analyzer version.
- File/path bị loại trừ.
- Các lỗi hoặc giới hạn khiến dữ liệu chưa đầy đủ.
- Người xác nhận và nơi lưu báo cáo gốc.

### Không coi lần scan đầu là sự thật tuyệt đối

Lần phân tích đầu tiên có thể bị ảnh hưởng bởi thiếu Git history, profile chưa chuẩn hóa, file mapping sai hoặc report coverage chưa được nhập. Trước khi khóa baseline, cần kiểm tra log và một số finding mẫu để xác nhận kết quả có ý nghĩa.

Nếu dữ liệu chưa đầy đủ, có thể tạo baseline tạm thời với trạng thái và giới hạn rõ. Không dùng baseline tạm để tuyên bố mọi module đã được kiểm tra.

### Ví dụ bảng baseline

| Module | Build | Test | Coverage | Finding nghiêm trọng | Duplication | Complexity | Độ tin cậy |
|---|---|---|---|---|---|---|---|
| order-service | Đã xác minh | Unit test đạt | Có report | Cần triage | Có report | Có report | Đã xác minh |
| payment-adapter | Build một phần | Integration test chưa chạy | Chưa có | Chưa đủ dữ liệu | Có report | Có report | Có điều kiện |
| legacy-import | Build thất bại do môi trường | Chưa chạy | Chưa có | Chưa scan | Chưa có | Chưa có | Không đủ bằng chứng |

Các trạng thái trong bảng là ví dụ minh họa, không phải số liệu của một dự án thực tế. Khi khảo sát thật, điền dữ liệu đo được và giữ nguyên trạng thái chưa biết thay vì ước lượng.

## 12. Xác định khoảng trống bằng chứng

Một kết quả khảo sát hữu ích cần chỉ ra dữ liệu còn thiếu và cách tạo dữ liệu đó.

| Khoảng trống | Hệ quả | Hành động thu thập bằng chứng |
|---|---|---|
| Không build được từ clean checkout | Không biết source hiện tại có tái tạo được không | Khôi phục toolchain, dependency và cấu hình môi trường |
| Không có test cho module quan trọng | Khó xác minh hành vi khi sửa | Viết characterization test hoặc test theo rủi ro |
| Coverage report không được tạo | Không biết test thực thi phần mã nào | Cấu hình coverage tool và xác minh mapping |
| Scanner không nhận diện PR | Không xác định được finding mới | Sửa Git metadata, merge base và tích hợp PR |
| Rule/profile không được quản lý phiên bản | Kết quả giữa các lần chạy khó so sánh | Lưu profile revision và cấu hình cùng báo cáo |
| Finding không có owner | Không có người xác minh và xử lý | Gán ownership theo module hoặc domain |
| Report không gắn commit | Không truy vết được source được phân tích | Lưu SHA và CI run metadata |
| Test flaky hoặc bị skip | Pass/fail không ổn định | Phân loại, cách ly có thời hạn và khắc phục |
| Mã sinh tự động bị tính nhầm | Metric không phản ánh mã nhóm duy trì | Xác định include/exclude và xác minh mẫu |

Khoảng trống không phải lúc nào cũng là lỗi. Có thể dự án chưa có nhu cầu đo một metric cụ thể hoặc công cụ không hỗ trợ loại mã đó. Điều quan trọng là ghi rõ chưa đo, không hỗ trợ hay đã đo và kết quả bằng không.

## 13. Ưu tiên module cần cải tiến

Không nên ưu tiên chỉ dựa trên số finding hoặc phần trăm coverage. Một module có nhiều cảnh báo nhưng ít ảnh hưởng có thể ít rủi ro hơn một module nhỏ xử lý dữ liệu nhạy cảm.

Có thể đánh giá mỗi module theo các chiều:

- **Tác động nghiệp vụ:** lỗi ảnh hưởng người dùng, tiền, dữ liệu hoặc quy trình quan trọng đến đâu?
- **Exposure:** module có được gọi từ bên ngoài hoặc xử lý dữ liệu không tin cậy không?
- **Tần suất thay đổi:** module có thường xuyên được sửa không?
- **Lịch sử lỗi:** có bug, incident hoặc rollback lặp lại không?
- **Khả năng kiểm thử:** nhóm có test đủ tin cậy để sửa an toàn không?
- **Độ phức tạp và finding:** có vùng mã khó hiểu, lặp lại hoặc cảnh báo nghiêm trọng không?
- **Ownership:** có người hiểu hệ thống và chịu trách nhiệm không?

### Ma trận ưu tiên định tính

| Mức ưu tiên | Dấu hiệu | Hướng hành động |
|---|---|---|
| Cao | Tác động lớn, exposure cao, có lỗi nghiêm trọng hoặc thay đổi thường xuyên | Bổ sung test quan trọng, triage finding và bảo vệ thay đổi mới trước |
| Trung bình | Có nợ kỹ thuật đáng kể nhưng tác động hoặc tần suất thấp hơn | Lập kế hoạch cải tiến theo module và theo dõi xu hướng |
| Thấp | Ít thay đổi, tác động hạn chế và chưa có bằng chứng về lỗi đáng kể | Giữ baseline, xử lý khi có thay đổi hoặc nhu cầu phù hợp |
| Chưa xác định | Thiếu owner, build hoặc bằng chứng cơ bản | Ưu tiên tạo khả năng quan sát và xác minh trước |

Đây là ma trận hỗ trợ thảo luận, không phải phép tính rủi ro chuẩn hóa. Mỗi quyết định nên ghi lý do và người chịu trách nhiệm.

## 14. Ví dụ khảo sát một module legacy

Giả sử nhóm cần thay đổi module legacy-import, module này đọc file từ đối tác, chuẩn hóa dữ liệu và ghi vào hệ thống chính. Tài liệu nghiệp vụ chưa đầy đủ, test chỉ kiểm tra một vài trường hợp hợp lệ và module ít người hiểu.

Một khảo sát có thể tiến hành như sau:

1. Xác định owner, input file, output, dependency và nơi module được gọi.
2. Build module từ clean checkout và ghi lại JDK, dependency cùng các bước thủ công.
3. Kiểm kê unit/integration test, test bị skip và dữ liệu fixture.
4. Chạy test hiện có nhiều lần để xem độ ổn định.
5. Tạo coverage report và xác nhận report map đúng source.
6. Chạy static analysis với profile được ghi phiên bản; triage finding liên quan parsing, xử lý exception và dữ liệu không hợp lệ.
7. Xem duplication/complexity ở các bước parse, mapping và validation.
8. Đối chiếu lịch sử lỗi, hotfix và thay đổi gần đây.
9. Xác định các trường hợp biên cần characterization test: file rỗng, cột thiếu, encoding khác, dữ liệu trùng và bản ghi không hợp lệ.
10. Ghi baseline, giới hạn và hành động ưu tiên.

Ví dụ kết quả khảo sát định tính:

| Quan sát | Bằng chứng | Giới hạn | Hành động tiếp theo |
|---|---|---|---|
| Build chỉ chạy với một JDK cũ | Log build và phiên bản runtime | Chưa thử trên runtime mới | Ghi toolchain hiện tại, lập thử nghiệm nâng cấp riêng |
| Test chỉ bao phủ luồng hợp lệ | Danh sách test và coverage report | Coverage không xác nhận assertion đủ mạnh | Thêm characterization test cho input biên |
| Hàm mapping có complexity cao | Báo cáo analyzer và review code | Metric không chứng minh có bug | Tách logic sau khi có test bảo vệ |
| Có finding về xử lý input | Rule ID, vị trí và mẫu dữ liệu | Chưa xác minh khả năng khai thác | Review đường dữ liệu và mức độ exposure |
| Module ít owner | Ownership map và lịch sử review | Git author không phản ánh đầy đủ hiểu biết | Chỉ định người phụ trách và ghi lại kiến thức |

Bảng không gán phần trăm hoặc số finding giả định. Khi thực hiện khảo sát, chỉ điền giá trị đã đo và gắn link đến báo cáo hoặc log gốc.

## 15. Chuyển baseline thành kế hoạch áp dụng dần

Sau khảo sát, không nên lập một danh sách refactor lớn không có thứ tự. Hãy chuyển phát hiện thành các bước có thể kiểm chứng.

### Giai đoạn 1: khôi phục khả năng tái tạo

- Chuẩn hóa toolchain và lệnh build.
- Ghi nhận dependency và nguồn package.
- Tách lỗi môi trường khỏi lỗi mã.
- Làm cho CI có thể build đúng phạm vi module.

### Giai đoạn 2: tạo bằng chứng hành vi

- Chọn test quan trọng theo rủi ro.
- Bổ sung characterization test khi đặc tả chưa đầy đủ.
- Khắc phục test flaky hoặc test bị bỏ qua.
- Tạo coverage report gắn với commit.

### Giai đoạn 3: thiết lập baseline phân tích

- Chọn scanner và rule/profile phù hợp.
- Xác minh phạm vi source và generated code.
- Triage finding nghiêm trọng và false positive.
- Ghi duplication, complexity và các metric liên quan.
- Lưu metadata, báo cáo gốc và giới hạn.

### Giai đoạn 4: bảo vệ mã mới

- Chạy quick checks và CI trên thay đổi mới.
- Đặt quality gate trước tiên cho mã mới nếu dữ liệu đã đáng tin.
- Yêu cầu finding mới nghiêm trọng được xử lý hoặc có ngoại lệ được duyệt.
- Theo dõi coverage và metric trên phần thay đổi.

### Giai đoạn 5: giảm nợ kỹ thuật cũ theo ưu tiên

- Chọn hotspot có rủi ro và tần suất thay đổi cao.
- Bổ sung test trước khi refactor.
- Xử lý finding có tác động thực tế.
- Theo dõi xu hướng thay vì chỉ so sánh một lần scan.
- Cập nhật baseline có kiểm soát khi phạm vi hoặc công cụ thay đổi.

Không cần áp một ngưỡng coverage hoặc complexity duy nhất cho mọi module. Mục tiêu và điều kiện gate cần phản ánh loại hệ thống, rủi ro và độ tin cậy của bằng chứng.

## 16. Những sai lầm thường gặp khi khảo sát mã cũ

| Sai lầm | Vì sao gây hiểu nhầm | Cách tránh |
|---|---|---|
| Dùng một lần scan làm kết luận tuyệt đối | Có thể thiếu Git history, report hoặc cấu hình | Kiểm tra trạng thái hoàn tất và metadata |
| So sánh coverage khác công cụ/khác phạm vi | Mẫu số và định nghĩa khác nhau | Chuẩn hóa loại metric và include/exclude |
| Coi mọi finding là bug | Rule có thể cảnh báo style hoặc false positive | Triage theo ngữ cảnh và tác động |
| Coi finding trong file cũ đều là nợ cũ | Finding có thể được kích hoạt bởi thay đổi mới | Dùng baseline và diff đúng |
| Đặt gate toàn repository ngay lập tức | Nợ cũ có thể chặn mọi PR | Áp dụng gate cho mã mới trước |
| Loại trừ quá nhiều file | Làm metric đẹp nhưng che khuất mã cần kiểm tra | Ghi lý do và review exclusion |
| Chỉ đếm test case | Không biết assertion và độ ổn định | Review chất lượng test và test report |
| Dùng Git author để đánh giá cá nhân | Commit không phản ánh đầy đủ đóng góp hoặc ownership | Dùng lịch sử để tìm module và hỗ trợ tri thức |
| Trộn report từ nhiều commit | Không thể truy vết kết quả | Gắn mọi report với SHA và CI run |
| Coi lỗi CI là lỗi source | Có thể do runner, proxy, registry hoặc credential | Phân loại lỗi theo lớp |

## 17. Mẫu sổ đăng ký bằng chứng

Một evidence register giúp nhóm biết mỗi kết luận dựa trên nguồn nào và còn thiếu điều gì. Có thể quản lý bằng bảng hoặc hệ thống theo dõi nội bộ.

| ID | Thành phần | Câu hỏi | Nguồn bằng chứng | Commit/run | Trạng thái | Owner | Việc tiếp theo |
|---|---|---|---|---|---|---|---|
| EV-001 | Build | Clean build có tái hiện được không? | CI log | SHA/run ID | Đã xác minh / Có điều kiện / Chưa có | Team | Khắc phục hoặc xác nhận |
| EV-002 | Test | Test quan trọng có chạy ổn định không? | Test report | SHA/run ID | ... | ... | ... |
| EV-003 | Coverage | Report có đúng source và test run không? | Coverage XML/HTML | SHA/run ID | ... | ... | ... |
| EV-004 | Static analysis | Finding có truy vết được không? | Scanner report | SHA/run ID | ... | ... | ... |
| EV-005 | Duplication | Metric có cùng phạm vi giữa các lần chạy không? | Analyzer report | SHA/run ID | ... | ... | ... |
| EV-006 | Complexity | Hotspot có cần review không? | Analyzer report và review | SHA/run ID | ... | ... | ... |
| EV-007 | Operations | Module có lỗi/incident lặp lại không? | Incident và issue tracker | ID/thời gian | ... | ... | ... |

Không lưu token, dữ liệu khách hàng hoặc nội dung nhạy cảm vào evidence register. Chỉ lưu đường dẫn, định danh và metadata cần thiết; kiểm soát quyền truy cập báo cáo gốc theo chính sách của tổ chức.

## 18. Checklist khảo sát chất lượng hiện tại và khả năng tạo bằng chứng

- [ ] Phạm vi repository, module và service đã được xác định.
- [ ] Owner và ranh giới thành phần đã được ghi nhận.
- [ ] Ngôn ngữ, runtime, build tool và dependency đã được kiểm kê.
- [ ] Generated code, vendor code, test code và file cấu hình được phân loại.
- [ ] Build đã được thử từ clean checkout và ghi rõ môi trường.
- [ ] Lỗi source được phân biệt với lỗi runner hoặc dependency.
- [ ] Test được phân loại theo unit, integration, contract, end-to-end và regression.
- [ ] Test flaky, ignored và thiếu assertion đã được ghi nhận.
- [ ] Coverage report gắn với đúng commit và test run.
- [ ] Static analysis có phiên bản scanner, profile và trạng thái hoàn tất.
- [ ] Finding được phân loại và có trạng thái xác minh.
- [ ] Duplication và complexity được hiểu theo định nghĩa công cụ.
- [ ] Lịch sử thay đổi và bằng chứng vận hành được xem xét theo module.
- [ ] Mỗi báo cáo có source SHA, CI run và cấu hình tương ứng.
- [ ] Khoảng trống bằng chứng được ghi riêng với lỗi chất lượng đã xác nhận.
- [ ] Baseline có phạm vi, thời điểm, giới hạn và người xác nhận.
- [ ] Module ưu tiên được chọn theo tác động, exposure, thay đổi và khả năng kiểm thử.
- [ ] Có kế hoạch bảo vệ mã mới trước khi xử lý toàn bộ nợ cũ.
- [ ] Evidence register có nguồn, owner và hành động tiếp theo.

Khảo sát chất lượng hiện tại và khả năng tạo bằng chứng là bước mở đầu để áp dụng kiểm tra liên tục trên codebase cũ. Khi nhóm hiểu phạm vi mã, khả năng build/test, metric, finding và độ tin cậy của từng báo cáo, baseline sẽ phản ánh điều đã được xác minh thay vì một tập số liệu rời rạc. Từ baseline đó, nhóm có thể bảo vệ thay đổi mới trước, bổ sung bằng chứng cho vùng rủi ro cao và cải tiến nợ kỹ thuật cũ theo thứ tự có thể giải thích và đo lường.
