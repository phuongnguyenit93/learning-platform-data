# Phân biệt kiểm tra nhanh cục bộ và xác minh đầy đủ trong CI

Trong quy trình đánh giá chất lượng mã liên tục, kiểm tra cục bộ và xác minh trên hệ thống tích hợp liên tục (CI) cùng phục vụ một mục tiêu: phát hiện vấn đề sớm và giữ chất lượng mã ổn định qua từng commit, pull request (PR) và lần phát hành. Hai lớp kiểm tra có phạm vi và vai trò khác nhau. Kiểm tra cục bộ giúp lập trình viên nhận phản hồi nhanh trong lúc viết mã; CI cung cấp kết quả có thể lặp lại, nhất quán và làm căn cứ chung để quyết định có cho phép hợp nhất thay đổi hay không.

Một quy trình tốt kết hợp cả hai lớp. Các lỗi rẻ và dễ phát hiện nên được xử lý ngay trên máy lập trình viên. Những kiểm tra cần môi trường sạch, toàn bộ cấu hình dự án, báo cáo kiểm thử hoặc sự phối hợp của nhiều thành phần nên được xác minh trong CI. Cả hai cần dùng chung rule, quality profile và cách tính chỉ số để kết quả không mâu thuẫn.

## 1. Hai lớp kiểm tra giải quyết hai nhu cầu khác nhau

**Kiểm tra nhanh cục bộ** là nhóm bước mà lập trình viên chủ động chạy trên máy của mình trước khi commit hoặc trong lúc sửa lỗi. Phạm vi thường tập trung vào file vừa thay đổi, thành phần bị ảnh hưởng và các kiểm thử liên quan. Mục tiêu là rút ngắn vòng phản hồi: sửa một lỗi định dạng, một vi phạm rule hoặc một kiểm thử thất bại ngay khi ngữ cảnh thay đổi còn rõ ràng.

**Xác minh đầy đủ trong CI** chạy tự động khi có sự kiện như push commit, mở hoặc cập nhật PR, hay hợp nhất vào nhánh chính. CI lấy mã nguồn trong một môi trường được kiểm soát, cài đặt phụ thuộc theo cấu hình đã khóa, thực hiện các bước build và test theo chính sách của dự án, thu thập báo cáo chất lượng rồi đánh giá quality gate. Kết quả được công bố tại commit hoặc PR để cả nhóm dùng cùng một nguồn thông tin.

| Khía cạnh | Kiểm tra nhanh cục bộ | Xác minh đầy đủ trong CI |
|---|---|---|
| Thời điểm | Trong lúc phát triển, trước commit hoặc trước khi push | Sau push, khi PR được tạo/cập nhật và tại các mốc tích hợp |
| Phạm vi | File thay đổi, kiểm thử liên quan, một phần phân tích | Phạm vi mà pipeline quy định: build, test, phân tích và báo cáo của dự án hoặc thành phần bị ảnh hưởng |
| Môi trường | Máy và cấu hình của từng lập trình viên | Môi trường tự động, được chuẩn hóa và ghi nhận |
| Tốc độ phản hồi | Nhanh, thường chỉ chạy các bước cần thiết | Có thể lâu hơn vì cần nhiều bước và phạm vi rộng hơn |
| Tính lặp lại | Có thể khác nhau do phiên bản công cụ, phụ thuộc hoặc cấu hình máy | Cao hơn khi pipeline khóa phiên bản và cấu hình đầu vào |
| Vai trò | Giúp người viết mã tự sửa sớm | Xác minh theo chính sách chung và cung cấp căn cứ cho quyết định tích hợp |
| Kết quả | Thông tin hỗ trợ lập trình viên | Trạng thái kiểm tra được lưu và hiển thị trên PR/commit; có thể là điều kiện bắt buộc để merge |

Kiểm tra cục bộ không thay thế CI vì máy cá nhân có thể thiếu biến môi trường, dịch vụ phụ trợ, dữ liệu kiểm thử hoặc đúng phiên bản công cụ. CI cũng không nên là nơi đầu tiên lập trình viên biết một lỗi đơn giản: nếu lỗi định dạng hoặc lỗi cú pháp có thể phát hiện trong vài giây, hãy đưa bước đó về gần nơi viết mã.

## 2. Nên đưa những kiểm tra nào về máy cục bộ?

Ưu tiên các bước có chi phí thấp, kết quả rõ ràng và có thể chạy độc lập. Một vòng kiểm tra cục bộ thường gồm:

1. **Định dạng mã:** chạy formatter hoặc chế độ kiểm tra định dạng để phát hiện khác biệt về khoảng trắng, cách xuống dòng và quy ước trình bày.
2. **Lint và rule cơ bản:** kiểm tra cú pháp, quy ước ngôn ngữ, import không dùng, lỗi dễ nhận biết và các rule tĩnh có thời gian chạy ngắn.
3. **Phân tích phần mã thay đổi:** nếu công cụ hỗ trợ, chỉ phân tích file hoặc module bị tác động để tìm code smell, nhánh điều kiện phức tạp hoặc đoạn mã trùng lặp mới.
4. **Kiểm thử mục tiêu:** chạy unit test và các kiểm thử gần với hành vi vừa sửa. Khi thay đổi ảnh hưởng đến nhiều module, cần mở rộng tập kiểm thử tương ứng.
5. **Đọc lại diff:** xem lại phần thêm, sửa và xóa; kiểm tra mã thừa, log tạm, cấu hình ngoài ý muốn và cách xử lý lỗi.

Không phải dự án nào cũng có thể chạy phân tích chất lượng hoàn chỉnh trên máy cá nhân. Nếu công cụ yêu cầu máy chủ phân tích, token, dữ liệu coverage hoặc cấu hình dùng chung, có thể cung cấp lệnh wrapper để lập trình viên gửi phân tích cục bộ với cùng quality profile. Nếu bước đó quá nặng, giữ nó trong CI và ghi rõ cách xem kết quả.

Ví dụ, trước khi commit một thay đổi nhỏ, lập trình viên có thể chạy formatter ở chế độ kiểm tra, lint trên các file đã sửa và unit test của module liên quan. Nếu một rule báo hàm có quá nhiều nhánh điều kiện, nên xử lý ngay khi vừa viết hàm đó thay vì chờ PR bị chặn.

## 3. CI xác minh điều gì?

Pipeline CI cần phản ánh chính sách chất lượng mà nhóm đã thống nhất. Tùy kiến trúc dự án, một pipeline PR có thể thực hiện các bước sau:

1. Lấy đúng commit và cấu hình của PR.
2. Cài đặt toolchain và phụ thuộc theo phiên bản đã khai báo; build trong môi trường sạch.
3. Chạy bộ kiểm thử bắt buộc, có thể gồm unit test, integration test và các kiểm thử khác phù hợp với thay đổi.
4. Thu thập báo cáo coverage từ kiểm thử và báo cáo cần thiết cho công cụ phân tích.
5. Chạy phân tích tĩnh theo rule và quality profile đã cấu hình; tính hoặc nhập các chỉ số như duplication và complexity.
6. Đánh giá quality gate trên phạm vi được chọn, đặc biệt là mã mới.
7. Đưa kết quả, liên kết đến từng issue và trạng thái gate lên PR hoặc hệ thống quản lý mã nguồn.

CI phải kiểm tra được đầu vào và đầu ra của từng bước. Chẳng hạn, một job báo thành công nhưng không tạo được báo cáo coverage không chứng minh rằng coverage đạt yêu cầu. Pipeline cần phân biệt rõ kiểm tra đã chạy và đạt, kiểm tra thất bại, kiểm tra bị bỏ qua, hoặc thiếu dữ liệu để đánh giá.

```mermaid
flowchart TD
    A[Thay đổi mã nguồn] --> B[Kiểm tra nhanh cục bộ]
    B --> C{Các kiểm tra cục bộ đạt?}
    C -- Chưa --> D[Sửa lỗi và chạy lại]
    D --> B
    C -- Đạt --> E[Commit và push / mở PR]
    E --> F[CI: build và chạy test]
    F --> G[Thu thập coverage và phân tích mã]
    G --> H[Đánh giá quality gate]
    H --> I{Gate đạt?}
    I -- Không --> J[Đọc issue, sửa và cập nhật PR]
    J --> F
    I -- Có --> K[Đủ điều kiện theo chính sách để merge]
```

CI có thể chia pipeline thành nhiều giai đoạn để cân bằng tốc độ và độ bao phủ. Ví dụ, PR chạy các kiểm thử và phân tích cần thiết để ra quyết định merge; nhánh chính hoặc lịch chạy định kỳ có thể chạy thêm bộ kiểm thử rộng hơn. Dù chia giai đoạn, nhóm phải ghi rõ bước nào là bắt buộc đối với PR và bước nào là kiểm tra bổ sung.

## 4. Rule, quality profile và quality gate phối hợp ra sao?

Ba khái niệm này có chức năng khác nhau:

- **Rule** mô tả một điều kiện hoặc mẫu mã cần phát hiện. Rule có thể tìm lỗi tiềm ẩn, cách dùng API không an toàn, code smell, cấu trúc khó bảo trì hoặc vi phạm quy ước của dự án.
- **Quality profile** là tập rule được kích hoạt cho một ngôn ngữ hoặc phạm vi phân tích, kèm tham số và mức độ ưu tiên theo cấu hình công cụ. Profile quyết định những vấn đề nào sẽ được phát hiện.
- **Quality gate** là tập điều kiện dùng để đánh giá kết quả phân tích. Gate có thể xét issue mới, coverage, duplication, xếp hạng độ tin cậy hoặc khả năng bảo trì và các chỉ số khác mà công cụ hỗ trợ.

Ví dụ, quality profile có thể bật rule cảnh báo hàm quá phức tạp. Bộ phân tích tìm thấy một issue trong PR. Quality gate sau đó đánh giá các điều kiện đã cấu hình, chẳng hạn không có issue mới ở mức nghiêm trọng và các ngưỡng coverage, duplication của mã mới được đáp ứng. Rule phát hiện vấn đề; profile chọn rule; gate quyết định kết quả có đáp ứng chính sách hay không.

Nên quản lý các cấu hình này tập trung và áp dụng nhất quán giữa local và CI. Nếu máy lập trình viên dùng profile cũ nhưng CI dùng profile mới, cùng một commit có thể cho hai kết quả khác nhau. Hãy ghi nhận phiên bản scanner, profile, gate, runtime và các tham số phân tích; cập nhật chúng có chủ đích và thông báo khi thay đổi ảnh hưởng đến kết quả PR.

## 5. Đọc các chỉ số chất lượng đúng cách

### Coverage

Coverage cho biết phần mã được thực thi trong quá trình kiểm thử, thường được biểu diễn qua line coverage, branch coverage hoặc các thước đo tương tự tùy công cụ. Coverage thấp ở mã mới có thể chỉ ra rằng nhóm chưa kiểm thử đủ các nhánh hành vi vừa thêm. Tuy nhiên, coverage cao không tự chứng minh kiểm thử có assertion tốt hoặc bao quát đúng trường hợp nghiệp vụ.

Nên đọc coverage cùng với thay đổi cụ thể: dòng nào chưa được thực thi, nhánh nào chưa có test, và hành vi quan trọng nào chưa được xác nhận. Ngưỡng coverage là chính sách của dự án; ví dụ một nhóm có thể đặt ngưỡng tối thiểu cho mã mới, nhưng không nên coi một con số mẫu là chuẩn chung cho mọi hệ thống.

### Duplication

Duplication phản ánh phần mã lặp theo cách công cụ phân tích nhận diện. Đoạn lặp có thể làm tăng chi phí sửa đổi: một quy tắc nghiệp vụ thay đổi nhưng phải cập nhật nhiều nơi. Khi xử lý, hãy cân nhắc trích xuất hàm, module hoặc cấu hình dùng chung. Không nên gom các đoạn mã chỉ giống hình thức nhưng khác ý nghĩa nghiệp vụ vào một abstraction khó hiểu. Mã sinh tự động, mã vendor hoặc các vùng đặc thù có thể cần cấu hình loại trừ có phạm vi và lý do rõ ràng.

### Complexity

Cyclomatic complexity thường phản ánh số đường đi độc lập trong luồng điều khiển; cognitive complexity ước lượng mức khó hiểu khi đọc và theo dõi logic. Các công cụ có thể định nghĩa và tính những chỉ số này khác nhau. Complexity tăng ở mã mới là tín hiệu nên xem lại số nhánh, điều kiện lồng nhau và trách nhiệm của hàm. Có thể giảm độ phức tạp bằng cách chia nhỏ hàm theo mục đích, đặt tên rõ cho điều kiện hoặc tách các nhánh nghiệp vụ độc lập. Không nên chỉ tách hàm để làm giảm con số nếu luồng xử lý trở nên khó theo dõi hơn.

Hãy xem coverage, duplication và complexity như bằng chứng để đặt câu hỏi và cải tiến. Không chỉ số riêng lẻ nào đại diện đầy đủ cho chất lượng phần mềm.

## 6. Ưu tiên mã mới để cải thiện liên tục

Ở dự án lâu năm, phân tích toàn bộ mã nguồn có thể phát hiện nhiều vấn đề tồn đọng. Nếu mọi PR đều bị yêu cầu sửa toàn bộ nợ kỹ thuật cũ, nhóm dễ mất khả năng giao thay đổi nhỏ và khó xác định trách nhiệm của từng PR. Một cách tiếp cận thực tế là xác lập baseline cho mã hiện có và đặt điều kiện chặt chẽ hơn lên phần mã mới hoặc phần mã bị thay đổi.

Khi dùng quality gate theo mã mới, cần thống nhất cách xác định baseline, chẳng hạn nhánh đích của PR hoặc mốc tham chiếu mà công cụ hỗ trợ. Sau đó, đọc kết quả theo hai phạm vi:

- **Mã mới/thay đổi:** ưu tiên xử lý issue do PR tạo ra, coverage cho logic mới và duplication hoặc complexity phát sinh.
- **Mã cũ:** ghi nhận và lên kế hoạch xử lý theo mức độ rủi ro, tần suất thay đổi và giá trị nghiệp vụ. Khi chỉnh sửa một vùng mã cũ, tránh làm chất lượng của phần thay đổi xấu thêm.

Baseline không phải lý do để bỏ qua vấn đề nghiêm trọng trong mã cũ. Nếu phát hiện lỗi có tác động lớn, nhóm cần xử lý theo quy trình sự cố hoặc ưu tiên kỹ thuật phù hợp, kể cả khi issue không thuộc phạm vi mã mới của PR.

## 7. Phân loại cảnh báo và xử lý kết quả CI

Khi CI báo issue, hãy xác định phạm vi và bằng chứng trước khi sửa:

1. **Issue mới do thay đổi tạo ra:** mở vị trí mã được chỉ ra, xác nhận ngữ cảnh và sửa trong PR nếu có thể. Chạy lại kiểm tra liên quan để xác nhận issue đã hết.
2. **Issue tồn tại từ trước:** xác định có nằm trong phạm vi thay đổi hay không. Ghi nhận để xử lý theo kế hoạch nợ kỹ thuật; nếu PR đang làm thay đổi chính vùng đó, cân nhắc sửa cùng để tránh phát sinh thêm chi phí.
3. **Cảnh báo không phù hợp hoặc false positive:** kiểm tra rule, dữ liệu và ngữ cảnh thực tế. Chỉ đánh dấu false positive hoặc thêm suppression khi có lý do kỹ thuật có thể kiểm chứng; ghi chú ngắn gọn để người xem sau hiểu quyết định.
4. **Ngoại lệ được chấp nhận:** nếu chưa thể sửa ngay, cần người chịu trách nhiệm, lý do, phạm vi ảnh hưởng và thời điểm xem xét lại theo quy trình của nhóm. Tránh tạo ngoại lệ rộng làm vô hiệu hóa rule cho các vùng mã khác.
5. **Thiếu dữ liệu hoặc bước kiểm tra không chạy:** xử lý nguyên nhân ở pipeline, cấu hình báo cáo hoặc môi trường. Không diễn giải trạng thái thiếu dữ liệu thành kết quả đạt.

Đừng chỉ nhìn màu xanh hoặc đỏ của job. Hãy mở chi tiết issue, xem rule nào phát hiện, mức độ ảnh hưởng, dòng mã liên quan và điều kiện gate nào thất bại. Một gate có thể thất bại vì một issue nghiêm trọng, một ngưỡng metric không đạt hoặc báo cáo đầu vào bị thiếu; mỗi nguyên nhân cần cách xử lý khác nhau.

## 8. Thiết kế vòng phản hồi hiệu quả

Nhóm có thể áp dụng các nguyên tắc sau để vòng phản hồi vừa nhanh vừa đáng tin cậy:

- Đưa formatter, lint và unit test mục tiêu vào lệnh dễ nhớ hoặc hook phù hợp để giảm lỗi lặp lại.
- Giữ cấu hình rule và quality profile thống nhất; chia sẻ cách chạy local và cách mở báo cáo CI.
- Chạy kiểm tra nhanh trước, sau đó để CI thực hiện các bước cần môi trường và phạm vi rộng hơn.
- Đặt quality gate rõ ràng, tập trung vào mã mới và các tiêu chí có thể giải thích bằng rủi ro thực tế.
- Đảm bảo báo cáo coverage và dữ liệu phân tích được tạo, lưu và gắn đúng commit; phân biệt rõ trạng thái đạt, thất bại, bỏ qua và thiếu dữ liệu.
- Theo dõi thời gian chạy pipeline. Nếu CI quá chậm, xem lại bước trùng lặp, cache phụ thuộc, phân vùng test và khả năng chạy song song mà vẫn giữ kết quả đáng tin cậy.
- Xem các lần gate thất bại như tín hiệu cải tiến quy trình: rule nào thường gây lỗi, test nào thiếu, metric nào giảm và nguyên nhân nào lặp lại.

Ví dụ về cấu hình pipeline ở mức khái niệm dưới đây chỉ minh họa thứ tự công việc; tên bước và cú pháp thực tế phụ thuộc nền tảng CI của dự án:

```yaml
pull_request:
  steps:
    - checkout_commit
    - install_locked_dependencies
    - format_and_lint_check
    - build_project
    - run_required_tests
    - publish_coverage_report
    - run_static_analysis_with_shared_profile
    - evaluate_quality_gate_for_new_code
```

Một thay đổi được xem là sẵn sàng để merge khi các kiểm tra bắt buộc của PR hoàn tất, dữ liệu cần thiết có mặt và quality gate đạt theo chính sách của nhóm. Nếu thất bại, lập trình viên dùng chi tiết issue để sửa, cập nhật commit và để CI chạy lại trên đúng phiên bản mới. Sau khi merge, nhóm tiếp tục theo dõi xu hướng coverage, duplication, complexity và issue mới để điều chỉnh rule hoặc cải tiến phần mã đang gây nhiều cảnh báo.

## 9. Ví dụ thực tế

Giả sử một PR bổ sung chức năng tính phí giao hàng. Lập trình viên chạy kiểm tra cục bộ và phát hiện formatter chưa được áp dụng, một nhánh điều kiện thiếu unit test. Họ định dạng mã, bổ sung test cho trường hợp miễn phí và trường hợp địa chỉ ngoài vùng phục vụ, rồi commit.

CI build thành công và toàn bộ test bắt buộc đều đạt. Báo cáo phân tích vẫn cho thấy hàm tính phí có complexity cao vì chứa nhiều điều kiện lồng nhau; coverage của mã mới cũng chưa đạt ngưỡng mà nhóm đã đặt. Quality gate vì thế không đạt. Lập trình viên đọc issue, tách phần xác định vùng phục vụ thành hàm có tên rõ ràng, bổ sung test cho nhánh còn thiếu và cập nhật PR. CI chạy lại, tính lại coverage và complexity trên commit mới. Khi các điều kiện gate đều đạt, PR mới đáp ứng yêu cầu chất lượng để được merge.

Ví dụ này cho thấy kiểm tra cục bộ giúp xử lý nhanh các vấn đề gần với thao tác viết mã, còn CI xác minh thay đổi trong cùng môi trường và theo chính sách chung. Vòng phản hồi chỉ có giá trị khi mỗi cảnh báo dẫn đến hành động có căn cứ và kết quả sau sửa được kiểm tra lại.
