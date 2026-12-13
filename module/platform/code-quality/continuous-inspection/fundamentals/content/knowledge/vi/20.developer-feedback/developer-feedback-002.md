# Chọn bộ kiểm tra nhanh trước khi gửi thay đổi

Trước khi gửi một thay đổi lên repository, lập trình viên nên chạy một bộ kiểm tra ngắn để phát hiện lỗi có thể sửa ngay khi ngữ cảnh còn rõ. Bộ kiểm tra này thường gồm xem lại diff, kiểm tra định dạng, lint hoặc phân tích tĩnh nhanh và các test trực tiếp liên quan đến phần mã vừa sửa. Những kiểm tra tốn thời gian hơn có thể chạy ở bước tiếp theo hoặc trong CI, tùy mức độ rủi ro của thay đổi.

Một bộ kiểm tra nhanh hữu ích cần cân bằng ba yếu tố: phản hồi đủ sớm, phát hiện được vấn đề có ý nghĩa và không tạo chi phí chờ đợi quá lớn. Chạy thật nhiều lệnh không tự động làm thay đổi an toàn hơn nếu kết quả khó hiểu, trùng lặp hoặc thường xuyên báo sai. Ngược lại, chỉ chạy formatter cũng chưa đủ với thay đổi liên quan đến logic nghiệp vụ, dữ liệu hoặc phân quyền.

Trong quy trình đánh giá chất lượng mã liên tục, các kiểm tra tại máy phát triển bổ sung cho rule, quality profile, quality gate và pipeline CI. Chúng giúp xử lý vấn đề sớm; CI cung cấp lần kiểm tra nhất quán trên môi trường chung. Bộ kiểm tra nhanh nên được lựa chọn theo loại thay đổi, phạm vi ảnh hưởng và rủi ro, sau đó được điều chỉnh dựa trên bằng chứng từ lỗi thực tế và thời gian phản hồi.

## 1. Mục tiêu của bộ kiểm tra nhanh

Một quick check suite là tập hợp nhỏ các bước có thể chạy thường xuyên trước khi commit, push hoặc mở PR. Mục tiêu chính là trả lời sớm những câu hỏi:

- Diff có chứa đúng những thay đổi dự kiến không?
- Mã có tuân theo định dạng và quy ước cơ bản không?
- Có lỗi rõ ràng nào mà formatter, linter hoặc analyzer có thể phát hiện không?
- Test gần nhất với hành vi vừa thay đổi có đạt không?
- Thay đổi có vô tình đưa secret, file sinh tự động hoặc dữ liệu không nên commit vào diff không?
- Có đủ bằng chứng ban đầu để tự tin gửi thay đổi cho người khác review không?

Bộ kiểm tra nhanh không cần chứng minh toàn bộ hệ thống hoàn toàn đúng. Nó giúp giảm các lỗi dễ phát hiện trước khi thay đổi đi xa hơn trong quy trình. Những kiểm tra cần môi trường tích hợp, dữ liệu lớn hoặc thời gian chạy dài vẫn có thể được thực hiện ở CI hoặc stage chuyên sâu.

### Vì sao phản hồi sớm có giá trị?

Khi một test thất bại ngay sau khi sửa một phương thức, người viết thường nhớ rõ điều kiện và ý định vừa thay đổi. Nếu lỗi chỉ được phát hiện sau nhiều commit hoặc trong một pipeline dài, việc tìm nguyên nhân có thể mất thêm thời gian. Phản hồi nhanh cũng giảm số vòng review dành cho lỗi định dạng, import thừa, test hiển nhiên bị hỏng hoặc cảnh báo đã có thể xử lý tại máy.

Tuy nhiên, tốc độ chỉ có ý nghĩa khi kết quả đủ đáng tin cậy. Một test flaky chạy trong quick check có thể làm người phát triển mất niềm tin vào toàn bộ quy trình. Một rule quá ồn có thể khiến cảnh báo quan trọng bị bỏ qua. Do đó, cần chọn kiểm tra có tín hiệu tốt và có hướng xử lý rõ ràng.

## 2. Nguyên tắc chọn kiểm tra

Không nên sao chép toàn bộ pipeline CI về máy cá nhân. Hãy chọn bước kiểm tra theo các tiêu chí sau:

1. **Liên quan đến thay đổi:** bước kiểm tra có thể phát hiện lỗi trong file, module hoặc hành vi vừa sửa không?
2. **Tốc độ phản hồi:** kết quả có đủ nhanh để chạy thường xuyên không?
3. **Độ tin cậy:** cùng đầu vào có cho kết quả ổn định không, hay thường xuyên thất bại ngẫu nhiên?
4. **Khả năng hành động:** thông báo có chỉ rõ rule, file, dòng hoặc test cần xem không?
5. **Mức độ rủi ro:** thay đổi có ảnh hưởng đến dữ liệu, bảo mật, hợp đồng API hoặc luồng nghiệp vụ quan trọng không?
6. **Chi phí môi trường:** kiểm tra có cần database, dịch vụ ngoài, credential hoặc tài nguyên lớn không?
7. **Không trùng lặp quá mức:** bước này có bổ sung tín hiệu khác với các bước đã chạy không?

Một formatter nhanh và ổn định phù hợp để chạy thường xuyên. Một bộ integration test cần khởi động nhiều dịch vụ có thể phù hợp hơn với CI hoặc một lệnh chủ động khi thay đổi liên quan. Với mã xác thực hoặc phân quyền, chi phí kiểm tra cao hơn có thể hợp lý vì hậu quả của lỗi lớn.

### Phân biệt thời gian chạy và giá trị phát hiện

| Loại kiểm tra | Tín hiệu thường cung cấp | Chi phí tương đối | Cách sử dụng thường gặp |
|---|---|---|---|
| Xem diff và trạng thái Git | File ngoài dự kiến, thay đổi thiếu hoặc thừa | Rất thấp | Trước mọi lần commit |
| Formatter | Định dạng và quy ước trình bày | Rất thấp | Chạy tự động hoặc trước commit |
| Linter và kiểm tra import | Một số lỗi cú pháp, quy ước và mẫu mã đáng ngờ | Thấp | Chạy thường xuyên trên file thay đổi |
| Phân tích tĩnh nhanh | Lỗi tiềm ẩn hoặc vi phạm rule | Thấp đến trung bình | Chạy theo module hoặc tập file phù hợp |
| Unit test liên quan | Hành vi của hàm, lớp hoặc thành phần nhỏ | Thấp đến trung bình | Chạy sau khi sửa logic |
| Test module hoặc integration test | Tương tác giữa các thành phần | Trung bình đến cao | Khi thay đổi có phạm vi liên thành phần |
| Full test suite và full analysis | Hồi quy rộng và xu hướng chất lượng toàn dự án | Cao | CI, trước merge hoặc trước phát hành |

Thời gian thực tế phụ thuộc ngôn ngữ, quy mô repository, cache, máy phát triển và cách cấu hình. Hãy đo trong dự án thay vì coi bảng này là cam kết thời gian cố định.

## 3. Tổ chức phản hồi thành nhiều tầng

Một cách tổ chức thực tế là tăng dần phạm vi kiểm tra khi thay đổi tiến gần đến bước chia sẻ và hợp nhất.

1. **Trong lúc chỉnh sửa — phản hồi tức thời:** IDE hoặc editor hiển thị lỗi cú pháp, formatter, import, kiểu dữ liệu và một số rule có thể chạy ngay khi lưu file.
2. **Trước commit — kiểm tra nhanh tại máy:** xem staged diff, chạy lint, phân tích tĩnh nhanh và test liên quan. Mục tiêu là gửi một commit có phạm vi rõ và không chứa lỗi dễ phát hiện.
3. **Trước push hoặc mở PR — xác minh theo phạm vi:** chạy thêm test module, kiểm tra dependency hoặc build cần thiết nếu thay đổi chạm đến nhiều thành phần.
4. **Trong CI — kiểm tra chuẩn hóa:** chạy bộ kiểm tra bắt buộc, thu coverage và báo cáo phân tích, đánh giá quality gate trên đúng commit và cấu hình chung.

Các tầng này có thể được điều chỉnh theo quy mô dự án. Với thư viện nhỏ, một lệnh `check` có thể chạy nhanh và đủ dùng. Với monorepo lớn, nên có lệnh kiểm tra theo module và một pipeline đầy đủ cho toàn repository.

## 4. Bắt đầu bằng việc xem lại diff

Trước khi chạy test, hãy xác nhận Git đang theo dõi đúng những file dự kiến. Việc này giúp phát hiện sớm file cấu hình cá nhân, log, artifact, secret hoặc thay đổi ngoài phạm vi.

Các lệnh Git cơ bản:

```bash
# Xem trạng thái file
git status --short

# Xem thay đổi chưa stage
git diff

# Xem thay đổi đã stage
git diff --cached

# Xem danh sách file đã thay đổi
git diff --name-only

# Kiểm tra whitespace errors trong thay đổi đã stage
git diff --cached --check
```

Nếu chưa stage file nào, `git diff --cached` có thể không hiển thị thay đổi; khi đó xem `git diff` và quyết định rõ file nào cần đưa vào commit. Nếu có cả staged và unstaged changes, hãy xem riêng hai nhóm để tránh vô tình commit phần chưa hoàn tất.

### Những điều cần xem trong diff

- Có file sinh tự động, file build hoặc log không nên commit không?
- Có thay đổi cấu hình, dependency hoặc migration ngoài dự kiến không?
- Có thông tin xác thực, token, khóa riêng hoặc dữ liệu nhạy cảm không?
- Có xóa hoặc đổi tên file làm ảnh hưởng import, package hay cấu hình build không?
- Test có được cập nhật cùng với hành vi mới không?
- Comment, tên biến và tài liệu còn phản ánh đúng hành vi sau sửa không?

Kiểm tra secret bằng công cụ chuyên dụng nếu dự án có cấu hình. Việc tìm kiếm chuỗi thủ công không bảo đảm phát hiện mọi loại credential. Nếu nghi ngờ secret đã được đưa vào lịch sử Git, cần xử lý theo quy trình ứng phó của tổ chức thay vì chỉ xóa dòng khỏi working tree.

## 5. Chọn kiểm tra theo loại thay đổi

Loại thay đổi là cơ sở thực tế để quyết định quick checks. Một thay đổi chỉ sửa comment có thể cần formatter và diff review. Một thay đổi sửa điều kiện tính tiền cần test nhánh và trường hợp biên. Một thay đổi cập nhật dependency cần thêm kiểm tra build và tương thích.

| Loại thay đổi | Bộ kiểm tra nhanh nên cân nhắc | Khi nào cần mở rộng |
|---|---|---|
| Định dạng, comment, tên biến không đổi hành vi | Formatter, lint, diff review | Khi rename ảnh hưởng API hoặc reflection |
| Sửa logic trong một hàm | Unit test liên quan, lint, phân tích tĩnh | Khi hàm được dùng rộng hoặc có nhiều nhánh |
| Thay đổi quy tắc nghiệp vụ | Test trường hợp chuẩn, biên và lỗi | Khi quy tắc ảnh hưởng nhiều module hoặc dữ liệu cũ |
| Sửa API hoặc DTO | Compile, unit test, contract test nếu có | Khi có consumer khác hoặc thay đổi tương thích ngược |
| Thay đổi database hoặc migration | Kiểm tra migration, test repository và schema | Khi cần nâng cấp dữ liệu hoặc rollback |
| Thay đổi phân quyền hoặc xác thực | Test quyền cho phép/từ chối, phân tích bảo mật | Khi ảnh hưởng nhiều vai trò hoặc dữ liệu nhạy cảm |
| Thay dependency hoặc build config | Resolve dependency, compile và test liên quan | Khi đổi major version hoặc runtime/JDK |
| Refactor nhiều module | Unit test vùng sửa, compile module phụ thuộc | Khi thay đổi ranh giới hoặc luồng xuyên hệ thống |

Không cần chạy mọi kiểm tra trong bảng cho mọi PR. Chọn các bước có khả năng phát hiện rủi ro cụ thể của thay đổi, sau đó để CI thực hiện phần kiểm tra rộng đã được dự án quy định.

## 6. Bộ kiểm tra nhanh gợi ý cho dự án Java

Với một dự án Java dùng Gradle, một bộ kiểm tra cơ bản có thể bao gồm:

```bash
# Kiểm tra định dạng nếu dự án có task formatter
./gradlew formatCheck

# Chạy kiểm tra chất lượng và test được gắn với lifecycle check
./gradlew check
```

Tên task formatter chỉ là ví dụ; dự án có thể dùng Spotless, ktlint, formatter plugin khác hoặc không có task này. `check` thường tổng hợp các task verification được plugin áp dụng, nhưng nội dung chính xác phụ thuộc cấu hình build. Hãy xem task graph và tài liệu dự án để biết lệnh thực sự chạy gì.

Với Maven, lệnh thường dùng là:

```bash
mvn --batch-mode test
mvn --batch-mode verify
```

`test` chạy đến phase test theo lifecycle Maven; `verify` chạy thêm các bước được gắn ở các phase sau đó. Nếu plugin phân tích được gắn vào `verify`, lệnh này có thể chạy cả phân tích. Không nên giả định lệnh ngắn hơn luôn bao gồm tất cả rule của quality profile.

### Chạy test mục tiêu trước

Khi chỉ sửa một module hoặc một test class, hãy dùng cách chọn test mà build tool hỗ trợ. Ví dụ với Gradle:

```bash
./gradlew test --tests "com.example.order.OrderServiceTest"
```

Với Maven Surefire, có thể chọn test class bằng property phù hợp:

```bash
mvn -Dtest=OrderServiceTest test
```

Tên class và package cần thay bằng test thực tế. Test mục tiêu giúp phản hồi nhanh, nhưng không thay thế kiểm tra các thành phần phụ thuộc hoặc test suite trong CI.

### Không bỏ qua kết quả thất bại

Nếu lệnh trả mã lỗi khác không, hãy đọc test report hoặc log trước khi commit. Không nên dùng `|| true`, tắt `failOnError` hoặc bỏ qua task chỉ để có thể tiếp tục. Nếu dự án có baseline hoặc suppression hợp lệ, ngoại lệ cần được quản lý rõ ràng theo chính sách.

## 7. Chọn lint và phân tích tĩnh phù hợp

Lint và phân tích tĩnh có thể phát hiện nhiều vấn đề trước khi chạy ứng dụng: import không dùng, quy ước đặt tên, null handling đáng ngờ, xử lý exception thiếu, API nguy hiểm hoặc cấu trúc phức tạp.

Khi chọn rule để chạy nhanh, ưu tiên:

- Rule có độ chính xác cao và thông báo dễ hành động.
- Rule liên quan đến loại mã vừa thay đổi.
- Rule có thời gian chạy thấp hoặc hỗ trợ phân tích theo file/module.
- Rule phát hiện vấn đề có tác động lớn như lỗi tiềm ẩn hoặc lỗ hổng.
- Rule được cấu hình giống CI để tránh kết quả local và CI khác nhau không rõ nguyên nhân.

Ví dụ, Checkstyle thường tập trung vào quy ước và cấu trúc trình bày; PMD có thể phát hiện một số mẫu mã đáng ngờ và vấn đề bảo trì; SpotBugs phân tích bytecode để tìm lỗi tiềm ẩn; Error Prone bổ sung kiểm tra trong quá trình biên dịch. Công cụ và rule cụ thể cần được lựa chọn theo ngôn ngữ, phiên bản JDK và cấu hình dự án.

### Tránh cảnh báo gây nhiễu

Nếu một rule thường báo false positive hoặc không phù hợp với codebase, nhóm nên điều tra cấu hình và ngữ cảnh. Có thể điều chỉnh profile hoặc tạo suppression có lý do và phạm vi hẹp. Không nên tắt hàng loạt rule chỉ để quick check chạy nhanh hơn; thay vào đó, phân loại rule theo thời gian chạy và giá trị phát hiện, giữ các kiểm tra quan trọng trong CI.

## 8. Đặt test liên quan vào bộ kiểm tra

Test nên được chọn theo hành vi mà thay đổi có thể ảnh hưởng. Một bộ quick checks tốt thường chạy test mục tiêu trước, rồi mở rộng đến test module khi cần.

### Các nhóm test thường hữu ích

- **Happy path:** luồng hợp lệ phổ biến có tiếp tục hoạt động không?
- **Boundary cases:** giá trị ngay dưới, đúng bằng và ngay trên ngưỡng có được xử lý đúng không?
- **Invalid input:** dữ liệu thiếu, sai định dạng hoặc không hợp lệ được xử lý thế nào?
- **Error path:** timeout, exception hoặc dependency không sẵn sàng có hành vi phù hợp không?
- **Authorization:** người dùng có quyền được phép, người không có quyền bị từ chối không?
- **Regression:** test cho lỗi cũ có tái hiện được trước sửa và đạt sau sửa không?

Không nên chọn test chỉ vì nó chạy nhanh nếu test không liên quan đến thay đổi. Với thay đổi logic, một unit test trực tiếp kiểm tra quy tắc mới thường có giá trị hơn một bộ test rộng nhưng không có assertion liên quan.

### Coverage hỗ trợ lựa chọn test như thế nào?

Coverage có thể cho biết phần mã được thực thi khi test chạy. Line coverage và branch coverage giúp nhận ra dòng hoặc nhánh chưa được chạy. Tuy nhiên, coverage không chứng minh test kiểm tra đúng kết quả. Khi xem quick report, hãy đọc test case và assertion để xác nhận hành vi.

Nếu sửa phương thức có nhiều điều kiện, hãy xem nhánh nào chưa được thực thi và bổ sung test cho các trường hợp nghiệp vụ quan trọng. Không cần đặt mục tiêu phần trăm cao bằng mọi giá; cần ưu tiên các hành vi có rủi ro và hậu quả lớn.

## 9. Dùng hook và IDE để giảm thao tác lặp lại

IDE có thể chạy formatter, inspection và test khi lưu hoặc khi người phát triển yêu cầu. Git hook có thể tự chạy một số kiểm tra tại các thời điểm như `pre-commit` hoặc `pre-push`.

### Pre-commit hook

Pre-commit thường phù hợp với kiểm tra nhanh, xác định và ít tốn thời gian như:

- Kiểm tra whitespace và định dạng file staged.
- Chạy formatter trên file liên quan.
- Phát hiện secret hoặc file không được phép commit.
- Chạy lint theo file hoặc một nhóm test rất nhỏ.

Ví dụ hook khái niệm:

```bash
#!/bin/sh
set -eu

git diff --cached --check
./gradlew formatCheck
```

Đây chỉ là ví dụ; `formatCheck` phải tồn tại trong build của dự án. Nếu formatter sửa file thay vì chỉ kiểm tra, hook cần thông báo người dùng stage lại những file đã thay đổi trước khi commit để nội dung staged khớp working tree.

### Pre-push hook

Pre-push có thể chạy test module hoặc kiểm tra rộng hơn trước khi gửi commit lên remote. Vì hook có thể làm chậm thao tác push, hãy giữ phạm vi hợp lý và công bố rõ lệnh được thực thi. Nếu người phát triển cần push một nhánh thử nghiệm hoặc đang điều tra lỗi, chính sách bỏ qua hook phải được xác định và có thể truy vết.

### Hook không thay thế CI

Git hook có thể bị bỏ qua, không được cài đặt hoặc khác nhau giữa máy cá nhân. CI vẫn cần chạy bộ kiểm tra bắt buộc trên môi trường chung. Hook là cách đưa phản hồi gần hơn với thời điểm viết mã; quality gate và branch protection mới là cơ chế thống nhất kết quả chấp nhận theo chính sách repository.

## 10. Phản hồi cần rõ ràng và có thể hành động

Một bộ kiểm tra nhanh chỉ hữu ích khi người phát triển hiểu phải làm gì tiếp theo. Thông báo nên chỉ ra:

- Công cụ và rule nào phát hiện vấn đề.
- File, dòng hoặc test liên quan.
- Vì sao vấn đề quan trọng hoặc có thể gây hậu quả gì.
- Lệnh hoặc tài liệu để kiểm tra thêm.
- Mức độ chặn: bắt buộc sửa trước commit hay cần thảo luận/review.

Ví dụ thông báo tốt: “`OrderService.java:84` — nhánh miễn phí giao hàng chưa có test cho trường hợp tổng đơn đúng bằng ngưỡng; bổ sung test boundary trước khi gửi PR.” Thông báo này cho biết vị trí, hành vi cần xác minh và bước tiếp theo.

Thông báo kém hữu ích thường chỉ nói “quality check failed” hoặc đưa ra hàng trăm warning không được phân loại. Nếu công cụ tạo nhiều kết quả, hãy ưu tiên lỗi nghiêm trọng, finding mới và khu vực thuộc diff; cung cấp liên kết tới báo cáo chi tiết cho phần còn lại.

### Phân loại kết quả nhanh

| Kết quả | Hành động đề xuất |
|---|---|
| Formatter hoặc lint thất bại do lỗi rõ ràng | Sửa tại máy rồi chạy lại bước đó |
| Unit test liên quan thất bại | Xác định lỗi trong mã hay test; không commit khi chưa hiểu nguyên nhân |
| Rule báo lỗi tiềm ẩn nghiêm trọng | Đọc finding và xác minh trước khi gửi thay đổi |
| Finding có thể là false positive | Thu thập ngữ cảnh, trao đổi với reviewer và ghi nhận ngoại lệ nếu được chấp thuận |
| Test mục tiêu đạt nhưng test module chưa chạy | Ghi nhận phạm vi đã kiểm tra và chạy bước mở rộng khi rủi ro yêu cầu |
| Quick checks đạt nhưng CI thất bại | Dùng log CI để xác định khác biệt môi trường, cấu hình hoặc phạm vi kiểm tra |

## 11. Điều chỉnh bộ kiểm tra theo rủi ro và thời gian phản hồi

Không có một bộ quick checks tối ưu cho mọi repository. Nhóm nên bắt đầu với những bước có tín hiệu tốt, đo thời gian và điều chỉnh dựa trên dữ liệu thực tế.

### Tách lệnh theo mục đích

Có thể cung cấp các lệnh dễ nhớ, chẳng hạn:

```text
check:fast       Kiểm tra định dạng, lint và test mục tiêu
check:module     Kiểm tra module bị ảnh hưởng và các dependency gần
check:full       Chạy test suite và phân tích đầy đủ
```

Tên lệnh trên là quy ước minh họa, không phải chuẩn bắt buộc. Điều quan trọng là người phát triển biết mỗi lệnh chạy gì, mất khoảng bao lâu trong điều kiện thông thường và điều gì vẫn chưa được kiểm tra.

### Theo dõi chỉ số vận hành

Nhóm có thể theo dõi:

- Thời gian trung vị và thời gian ở phân vị cao của quick checks.
- Tỷ lệ thất bại thực sự so với lỗi môi trường hoặc test flaky.
- Số finding được phát hiện trước PR thay vì lần đầu ở CI.
- Số lần CI phát hiện lỗi mà bộ kiểm tra nhanh có thể phát hiện sớm.
- Tỷ lệ false positive hoặc suppression theo từng rule.
- Thời gian từ khi phát hiện đến khi người phát triển hiểu và xử lý xong.

Các chỉ số này giúp tìm bước quá chậm, rule gây nhiễu hoặc khoảng trống kiểm tra. Không nên dùng số lần chạy hoặc tỷ lệ pass làm mục tiêu cá nhân; điều đó có thể khuyến khích bỏ qua kiểm tra hoặc tối ưu con số thay vì cải thiện chất lượng.

### Cập nhật khi dự án thay đổi

Khi thêm module, đổi JDK, thay build tool hoặc đưa một loại mã mới vào repository, hãy xem lại quick check suite. Kiểm tra từng rule còn phù hợp không, test mục tiêu có bao phủ luồng mới không và CI có dùng cùng cấu hình không. Mỗi thay đổi trong bộ kiểm tra nên được review như một phần của quy trình phát triển vì nó ảnh hưởng trực tiếp đến trải nghiệm và độ tin cậy của phản hồi.

## 12. Ví dụ: thay đổi ngưỡng miễn phí giao hàng

Giả sử một PR thay đổi điều kiện miễn phí giao hàng từ đơn đạt ngưỡng cũ sang ngưỡng mới. Đây là thay đổi nghiệp vụ ảnh hưởng trực tiếp đến số tiền khách hàng phải trả.

Một bộ kiểm tra nhanh phù hợp có thể là:

1. Xem staged diff để xác nhận chỉ thay đổi policy, test và cấu hình liên quan.
2. Chạy formatter và lint trên module đơn hàng.
3. Chạy unit test của policy tính phí.
4. Bổ sung test cho đơn dưới ngưỡng, đúng ngưỡng và trên ngưỡng.
5. Kiểm tra khách hàng thường và khách hàng có ưu đãi nếu chính sách phân biệt hai nhóm.
6. Chạy test module để xác minh các API dùng policy không bị ảnh hưởng.
7. Chạy phân tích tĩnh nhanh và xem cảnh báo mới trên phần mã thay đổi.

Ví dụ test minh họa:

```java
@Test
void appliesFreeShippingAtThreshold() {
    Order order = orderWithSubtotal(Money.of("100.00"));

    ShippingFee fee = policy.calculate(order);

    assertEquals(Money.zero("VND"), fee.amount());
}
```

Test này chỉ minh họa assertion tại ngưỡng; các kiểu `Order`, `Money`, `ShippingFee` và policy cần được định nghĩa theo ứng dụng. Bộ test thực tế cũng cần trường hợp dưới ngưỡng, trên ngưỡng và các điều kiện ngoại lệ.

Nếu quick checks đạt, lập trình viên có thể gửi PR. CI tiếp tục chạy full suite, coverage, duplication, complexity, scanner và quality gate trên commit chính xác. Nếu CI phát hiện lỗi tích hợp hoặc cấu hình khác với máy cá nhân, kết quả đó cần được điều tra và dùng để cải thiện quick checks khi phù hợp.

## 13. Checklist trước khi gửi thay đổi

- [ ] Đã xem `git status` và xác nhận đúng file thuộc thay đổi.
- [ ] Đã đọc staged diff và unstaged diff nếu cả hai cùng tồn tại.
- [ ] Không đưa secret, log, artifact hoặc file cá nhân vào commit.
- [ ] Formatter và lint phù hợp đã chạy.
- [ ] Test mục tiêu cho hành vi vừa sửa đã đạt.
- [ ] Các trường hợp biên và đường lỗi quan trọng đã được xem xét.
- [ ] Phân tích tĩnh nhanh đã chạy nếu dự án có cấu hình.
- [ ] Coverage được đọc cùng test assertion khi thay đổi logic quan trọng.
- [ ] Finding mới đã được phân loại; ngoại lệ có lý do và người chịu trách nhiệm.
- [ ] Đã biết những kiểm tra rộng nào vẫn sẽ do CI thực hiện.
- [ ] Lệnh kiểm tra thất bại đã được điều tra, không bị bỏ qua chỉ để gửi commit.

Chọn bộ kiểm tra nhanh trước khi gửi thay đổi giúp lập trình viên nhận phản hồi gần thời điểm viết mã, giảm lỗi dễ tránh và gửi PR với phạm vi rõ ràng. Khi lựa chọn kiểm tra theo rủi ro, giữ kết quả ổn định và để CI xác minh toàn diện theo cùng rule, profile và quality gate, nhóm có thể cải thiện chất lượng mã mà vẫn duy trì nhịp phát triển hiệu quả.
