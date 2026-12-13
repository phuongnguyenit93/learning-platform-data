# Luồng thay đổi mã từ máy lập trình viên đến nhánh chính

Trong một nhóm phát triển phần mềm, thay đổi mã thường bắt đầu trên máy của lập trình viên, đi qua commit và pull request, được kiểm tra trong hệ thống tích hợp liên tục (CI), rồi mới được hợp nhất vào nhánh chính. Mỗi chặng là một cơ hội phát hiện lỗi và phản hồi cho người tạo thay đổi. Khi các bước kiểm tra chất lượng được nối thành một luồng nhất quán, nhóm có thể phát hiện vấn đề sớm, xử lý chúng ngay trên phần mã vừa sửa và giữ cho nhánh chính ở trạng thái có thể tích hợp, kiểm thử và phát hành.

Đó là cách đưa **continuous inspection** vào quy trình làm việc hằng ngày. Hoạt động này sử dụng rule, quality profile và quality gate để đánh giá mã; đồng thời theo dõi các chỉ số như coverage, duplication và complexity. Mục tiêu không phải là thu thập thật nhiều cảnh báo, mà là biến kết quả kiểm tra thành phản hồi cụ thể, có thể hành động và có thể xác minh.

## 1. Mục tiêu của luồng phản hồi

Một thay đổi chỉ thực sự sẵn sàng khi nhóm hiểu được cả tác động chức năng lẫn tác động chất lượng của nó. Kiểm thử xác nhận hành vi dự kiến; phân tích mã tĩnh tìm các mẫu có rủi ro hoặc khó bảo trì; đo coverage cho biết phần mã nào được thực thi bởi kiểm thử; đo duplication chỉ ra phần logic bị lặp; còn complexity giúp nhận diện đoạn mã có nhiều nhánh hoặc khó hiểu.

Luồng phản hồi tốt cần đáp ứng bốn mục tiêu:

- **Phản hồi sớm:** phát hiện lỗi định dạng, lỗi kiểm tra tĩnh và lỗi kiểm thử ngay khi chi phí sửa còn thấp.
- **Phản hồi đúng ngữ cảnh:** gắn cảnh báo với commit, pull request và dòng mã đã thay đổi để người tạo biết cần xem ở đâu.
- **Quyết định nhất quán:** dùng cùng rule, quality profile và quality gate cho các nhánh, tránh tình trạng một máy báo đạt nhưng CI lại báo không đạt do cấu hình khác nhau.
- **Cải thiện có bằng chứng:** theo dõi chất lượng mã mới và xu hướng theo thời gian, sau đó chọn việc cần sửa dựa trên mức độ ảnh hưởng và dữ liệu.

Continuous inspection bổ sung cho code review và kiểm thử. Nó không thay thế việc hiểu yêu cầu, đánh giá thiết kế hay xác nhận hành vi với người dùng.

## 2. Các thành phần tạo nên quyết định chất lượng

Ba khái niệm rule, quality profile và quality gate có vai trò khác nhau, nhưng cần được cấu hình và vận hành đồng bộ.

| Thành phần | Vai trò | Câu hỏi mà thành phần trả lời |
| --- | --- | --- |
| Rule | Mô tả một điều kiện hoặc mẫu mã cần phát hiện, chẳng hạn nhánh điều kiện khó kiểm soát, xử lý lỗi thiếu hoặc cách dùng API có rủi ro. | Mã có dấu hiệu cụ thể nào cần xem xét? |
| Quality profile | Tập hợp rule đang được bật cho một ngôn ngữ hoặc phạm vi dự án, kèm mức độ nghiêm trọng và tham số áp dụng. | Dự án sẽ kiểm tra mã theo những quy tắc nào? |
| Quality gate | Tập hợp điều kiện dùng để kết luận một lần phân tích đạt hay không đạt, thường dựa trên issue mới và các chỉ số chất lượng. | Thay đổi có đủ điều kiện để đi tiếp trong quy trình không? |

Ví dụ, quality profile của dự án có thể bật rule phát hiện nhánh điều kiện quá phức tạp và rule phát hiện cách xử lý ngoại lệ không phù hợp. Khi phân tích pull request, công cụ áp dụng profile đó để tạo issue. Quality gate sau đó kiểm tra liệu thay đổi có tạo issue nghiêm trọng mới hay làm coverage trên mã mới thấp hơn ngưỡng của nhóm hay không.

Không nên nhầm quality profile với quality gate. Profile quyết định **điều gì được kiểm tra**; gate quyết định **kết quả nào được chấp nhận**. Một profile có thể phát hiện nhiều loại issue, trong khi gate chỉ chặn một số điều kiện có ý nghĩa đối với quy trình tích hợp.

### Chỉ số chất lượng thường gặp

**Coverage** cho biết tỷ lệ mã có thể được kiểm thử đã được thực thi trong lần chạy kiểm thử. Tùy công cụ và cấu hình, báo cáo có thể gồm line coverage, condition coverage hoặc branch coverage. Coverage cao không chứng minh chương trình đúng: một dòng lệnh có thể được chạy mà kết quả của nó chưa được xác minh bằng assertion. Vì vậy, cần xem coverage cùng chất lượng của ca kiểm thử và các nhánh nghiệp vụ quan trọng.

**Duplication** phản ánh các đoạn mã trùng lặp theo cách nhận diện của công cụ. Mã lặp khiến một thay đổi nghiệp vụ có thể phải sửa ở nhiều nơi; nếu bỏ sót một nơi, hành vi giữa các phần của hệ thống dễ lệch nhau. Tuy nhiên, không phải mọi đoạn giống nhau đều nên gom thành một abstraction. Chỉ nên trích xuất dùng chung khi các đoạn thực sự có cùng ý nghĩa và có khả năng thay đổi cùng nhau.

**Complexity** mô tả độ phức tạp của mã. Cyclomatic complexity thường liên quan đến số đường đi độc lập qua các nhánh điều khiển; cognitive complexity cố gắng phản ánh mức độ khó theo dõi luồng suy nghĩ của người đọc. Hai phép đo có cách tính khác nhau và ngưỡng cụ thể phụ thuộc công cụ. Hàm có complexity cao thường cần được xem xét để chia nhỏ trách nhiệm, giảm lồng điều kiện hoặc làm rõ quy tắc nghiệp vụ.

Các chỉ số là tín hiệu để điều tra, không phải mục tiêu độc lập. Chẳng hạn, chia một hàm thành nhiều hàm nhỏ nhưng đặt tên mơ hồ có thể làm giảm một con số complexity mà không giúp mã dễ hiểu hơn.

## 3. Toàn cảnh từ máy lập trình viên đến nhánh chính

```mermaid
flowchart TD
    A[Thay đổi mã trên máy lập trình viên] --> B[Kiểm tra nhanh tại máy: format, lint, test]
    B --> C[Commit và push nhánh làm việc]
    C --> D[CI: build, test, thu thập coverage]
    D --> E[Phân tích mã và tạo báo cáo issue]
    E --> F[Quality gate đánh giá thay đổi]
    F -->|Đạt| G[Review pull request và xác nhận các điều kiện]
    F -->|Không đạt| H[Đọc cảnh báo, sửa mã hoặc kiểm thử]
    H --> B
    G -->|Được chấp thuận| I[Merge vào nhánh chính]
    G -->|Cần sửa| H
    I --> J[CI trên nhánh chính và theo dõi xu hướng]
    J --> K[Phản hồi cho backlog cải tiến]
    K --> A
```

Sơ đồ thể hiện một vòng lặp, không phải một chuỗi chỉ chạy một lần. Nếu CI phát hiện vấn đề, lập trình viên sửa trên nhánh làm việc, tạo commit mới và chạy lại các bước liên quan. Sau khi merge, kết quả trên nhánh chính tiếp tục cung cấp dữ liệu để nhóm cải thiện rule, kiểm thử và thiết kế.

## 4. Các chặng kiểm tra trong thực tế

### 4.1. Làm việc trên máy lập trình viên

Lập trình viên bắt đầu bằng việc hiểu yêu cầu, thay đổi mã và bổ sung hoặc điều chỉnh kiểm thử. Trước khi commit, nên chạy các kiểm tra nhanh có thể thực hiện ổn định tại máy:

- Formatter để giữ cách trình bày nhất quán.
- Linter hoặc kiểm tra tĩnh cục bộ để phát hiện lỗi phổ biến.
- Unit test và các kiểm thử phù hợp với phần hành vi vừa thay đổi.
- Kiểm tra build hoặc type check nếu dự án có sử dụng.

Pre-commit hook có thể tự chạy một tập kiểm tra ngắn khi tạo commit. Hook giúp nhắc người viết trước khi thay đổi rời khỏi máy, nhưng không phải ranh giới bảo đảm chất lượng: người dùng có thể có môi trường khác nhau và hook có thể bị bỏ qua. CI vẫn phải chạy lại những kiểm tra quan trọng trong môi trường dùng chung.

Ở chặng này, phản hồi nên nhanh và dễ hiểu. Nếu formatter tìm thấy lỗi, công cụ nên chỉ ra file cần định dạng. Nếu unit test thất bại, kết quả cần chỉ rõ ca kiểm thử và thông tin giúp tái hiện lỗi. Một thông báo chung như “quality check failed” không đủ để người viết sửa hiệu quả.

### 4.2. Commit và push lên nhánh làm việc

Commit tạo ra một mốc thay đổi có thể truy vết. Commit message nên mô tả mục đích của thay đổi; mỗi commit nên đủ tập trung để người review hiểu được quan hệ giữa mã, kiểm thử và yêu cầu. Khi push nhánh lên remote, CI có thể nhận sự kiện và chạy các bước kiểm tra tự động.

Nhánh làm việc giúp cô lập thay đổi cho đến khi chúng được review và tích hợp. Nếu nhóm phân tích pull request, hệ thống cần biết nhánh đích và phần chênh lệch giữa nhánh làm việc với nhánh đích. Thông tin lịch sử Git cũng có thể cần thiết để gắn issue với tác giả và dòng mã. Một số công cụ phân tích hoạt động kém chính xác khi checkout quá nông hoặc thiếu metadata của pull request; cấu hình CI cần cung cấp đủ lịch sử và thông tin nhánh theo yêu cầu của công cụ đang dùng.

### 4.3. CI build và chạy kiểm thử

CI kiểm tra thay đổi trong môi trường dùng chung, có thể tái lập. Một pipeline cơ bản thường thực hiện theo thứ tự:

1. Checkout đúng commit và lấy metadata cần cho phân tích nhánh hoặc pull request.
2. Cài đặt dependency theo lockfile và cấu hình phiên bản công cụ đã thống nhất.
3. Chạy formatter check, lint, type check và build.
4. Chạy unit test, integration test hoặc các nhóm kiểm thử được yêu cầu.
5. Xuất báo cáo coverage ở định dạng mà công cụ phân tích có thể đọc.
6. Chạy phân tích mã, công bố issue và kết quả quality gate.

Thứ tự có thể thay đổi theo công nghệ. Điểm quan trọng là báo cáo coverage phải được tạo từ đúng phiên bản mã đang phân tích và được truyền tới công cụ chất lượng. Nếu báo cáo bị thiếu, sai đường dẫn hoặc thuộc một commit khác, coverage hiển thị có thể không phản ánh thay đổi hiện tại.

Ví dụ dưới đây mô tả các bước ở mức khái niệm; tên job, lệnh và định dạng cấu hình cần được thay bằng cách triển khai của hệ thống CI trong dự án:

```yaml
pipeline:
  checkout:
    revision: current_commit
    include_branch_history: true
  validate:
    - format_check
    - lint
    - build
    - tests_with_coverage_report
  inspect:
    - static_analysis_with_pull_request_metadata
    - publish_issues_and_metrics
    - evaluate_quality_gate
  result:
    - report_status_to_pull_request
```

CI cần lưu lại log, báo cáo kiểm thử và kết quả phân tích đủ lâu để người phát triển có thể điều tra. Khi một job thất bại do hạ tầng, chẳng hạn dependency registry không truy cập được, cần phân biệt lỗi môi trường với lỗi chất lượng của thay đổi. Hai loại lỗi này cần cách xử lý khác nhau.

### 4.4. Phân tích pull request và phản hồi theo phần mã mới

Khi pull request được tạo hoặc cập nhật, hệ thống phân tích có thể so sánh nhánh làm việc với nhánh đích. Kết quả thường được gắn vào pull request dưới dạng trạng thái kiểm tra, tổng quan chỉ số hoặc nhận xét tại dòng mã liên quan.

Phân tích theo phần mã mới giúp nhóm tập trung vào tác động của thay đổi hiện tại. Nếu dự án đã có một lượng lớn mã cũ cần cải thiện, dùng toàn bộ nợ kỹ thuật làm điều kiện chặn mọi pull request có thể khiến nhóm khó tiến lên. Một cách vận hành thực tế là đặt điều kiện nghiêm cho mã mới, đồng thời theo dõi chất lượng tổng thể bằng mục tiêu cải tiến riêng.

Nhóm cần thống nhất cách xác định “mã mới”. Tùy công cụ, mốc so sánh có thể là nhánh đích, phiên bản phát hành trước đó hoặc một khoảng thời gian được cấu hình. Nếu các thành viên dùng mốc khác nhau, cùng một thay đổi có thể cho ra chỉ số khác nhau. Mốc này nên được ghi nhận và giữ nhất quán giữa local analysis, pull request analysis và CI.

### 4.5. Đánh giá quality gate

Quality gate chuyển các kết quả phân tích thành quyết định có thể dùng trong quy trình. Gate thường gồm các điều kiện như không có issue mới ở mức nghiêm trọng đã quy định, coverage trên mã mới đạt ngưỡng, duplication trên mã mới nằm trong giới hạn hoặc một chỉ số maintainability không vượt ngưỡng.

Ví dụ minh họa một chính sách cho mã mới:

| Điều kiện | Ngưỡng minh họa | Ý nghĩa khi không đạt |
| --- | --- | --- |
| Issue mới mức Blocker/Critical | Không có | Điều tra và xử lý rủi ro trước khi merge. |
| Coverage trên mã mới | Từ 80% trở lên | Bổ sung kiểm thử cho hành vi và nhánh quan trọng chưa được bao phủ. |
| Duplication trên mã mới | Không quá 3% | Xem lại phần logic lặp và cách tổ chức trách nhiệm. |
| Complexity của hàm mới | Theo ngưỡng dự án | Xem xét tách nhánh, giảm lồng điều kiện hoặc làm rõ logic. |

Các con số trên chỉ là ví dụ để giải thích cách gate hoạt động, không phải chuẩn chung cho mọi dự án. Nhóm cần chọn ngưỡng dựa trên ngôn ngữ, kiến trúc, rủi ro nghiệp vụ, chất lượng kiểm thử hiện tại và khả năng duy trì. Ngưỡng quá dễ sẽ không tạo ra phản hồi hữu ích; ngưỡng quá chặt nhưng thiếu lộ trình có thể khiến thành viên tìm cách né kiểm tra.

Kết quả gate nên được hiển thị rõ ràng trong pull request. Khi gate không đạt, người tạo thay đổi cần xem điều kiện nào thất bại, issue nào liên quan và báo cáo nào cung cấp bằng chứng. Sau khi sửa, push commit mới để CI chạy lại. Không nên đánh dấu đạt thủ công nếu chưa có lý do ngoại lệ được ghi nhận và người có trách nhiệm chấp thuận.

### 4.6. Review và merge vào nhánh chính

Quality gate là một điều kiện kỹ thuật, còn code review đánh giá những khía cạnh cần phán đoán của con người: yêu cầu có được hiểu đúng không, thiết kế có phù hợp không, tên gọi có rõ ràng không, kiểm thử có xác nhận đúng hành vi không và thay đổi có ảnh hưởng tới các thành phần khác không.

Trước khi merge, nhóm thường xác nhận:

- Các kiểm tra CI bắt buộc đã hoàn tất thành công.
- Quality gate đạt hoặc ngoại lệ đã được phê duyệt theo quy trình.
- Reviewer đã xem xét thay đổi và các nhận xét còn mở đã được xử lý.
- Nhánh làm việc đã cập nhật với nhánh đích theo chính sách của nhóm.
- Không còn xung đột hoặc thay đổi chưa được đưa vào commit cần merge.

Sau khi merge, CI trên nhánh chính nên tiếp tục build và chạy các kiểm tra phù hợp. Việc này xác nhận trạng thái tích hợp thực tế, đặc biệt khi nhiều thay đổi được hợp nhất gần nhau hoặc pipeline có khác biệt giữa pull request và nhánh chính.

## 5. Phân loại cảnh báo để chọn cách xử lý

Không phải mọi cảnh báo đều có cùng mức độ ưu tiên. Khi nhận kết quả phân tích, hãy phân loại theo loại vấn đề, mức độ ảnh hưởng, độ tin cậy của phát hiện và phạm vi mã bị tác động.

| Nhóm cảnh báo | Cách hiểu | Hành động phù hợp |
| --- | --- | --- |
| Bug hoặc lỗi tiềm ẩn | Mẫu mã có thể dẫn tới hành vi sai, lỗi runtime hoặc dữ liệu không nhất quán. | Tái hiện hoặc phân tích đường đi liên quan; ưu tiên sửa nếu ảnh hưởng tới hành vi quan trọng. |
| Vulnerability | Phát hiện liên quan đến điểm yếu bảo mật có thể bị khai thác. | Đánh giá đường khai thác và dữ liệu liên quan; xử lý theo mức độ rủi ro bảo mật. |
| Code smell | Dấu hiệu mã khó hiểu, khó bảo trì hoặc dễ phát sinh lỗi khi thay đổi. | Xem xét ngữ cảnh; sửa ngay nếu nằm trong phần mã mới và có lợi ích rõ ràng. |
| Security hotspot | Vị trí cần người có chuyên môn xem xét để xác định có rủi ro bảo mật thực sự hay không. | Thực hiện review bảo mật và ghi lại kết luận có căn cứ. Hotspot không tự động đồng nghĩa với vulnerability. |
| Cảnh báo có thể sai | Kết quả không phản ánh đúng ngữ cảnh hoặc không thể tái hiện theo điều kiện của rule. | Kiểm tra rule và bằng chứng; chỉ đánh dấu false positive khi có lý do kỹ thuật rõ ràng. |

Khi xử lý issue, hãy đọc mô tả rule, xem đoạn mã và luồng dữ liệu liên quan, rồi xác định tác động thực tế. Có thể ưu tiên theo thứ tự: rủi ro bảo mật hoặc lỗi nghiêm trọng; lỗi ảnh hưởng hành vi; vấn đề maintainability trên mã mới; cuối cùng là các cảnh báo ít ảnh hưởng hoặc thuộc nợ kỹ thuật cũ. Thứ tự thực tế phải xét tới mức độ phơi nhiễm và hậu quả nghiệp vụ.

Nếu nhóm quyết định chấp nhận một issue, cần ghi rõ lý do, người chịu trách nhiệm, phạm vi chấp nhận và thời điểm xem xét lại khi phù hợp. Tránh đóng hàng loạt cảnh báo chỉ để làm cho dashboard sạch. Việc bỏ qua không có bằng chứng làm mất giá trị của hệ thống phản hồi và khiến người review khó phân biệt rủi ro thật với nhiễu.

## 6. Ví dụ: một pull request không đạt gate

Giả sử một pull request bổ sung quy tắc tính phí cho đơn hàng. CI build thành công và các kiểm thử hiện có đều chạy, nhưng báo cáo cho thấy coverage của mã mới là 62%, duplication là 5,2% và một hàm mới có complexity vượt ngưỡng nội bộ. Không có issue mới ở mức Blocker hoặc Critical.

Quality gate vẫn có thể không đạt vì coverage và duplication vượt chính sách của nhóm. Kết quả này không có nghĩa toàn bộ thay đổi sai; nó cho biết thay đổi chưa đáp ứng các điều kiện chất lượng đã thống nhất. Lập trình viên nên:

1. Mở báo cáo coverage để xác định nhánh tính phí hoặc trường hợp biên nào chưa có kiểm thử.
2. Bổ sung kiểm thử xác nhận kết quả tính phí cho các trường hợp nghiệp vụ quan trọng, gồm cả đầu vào hợp lệ và không hợp lệ.
3. Kiểm tra các đoạn mã trùng lặp để xác định liệu chúng có cùng ý nghĩa và nên dùng chung một hàm hay không.
4. Xem lại hàm có complexity cao; tách phần xử lý theo trách nhiệm nghiệp vụ nếu điều đó giúp luồng điều khiển dễ hiểu hơn.
5. Push thay đổi và để CI tạo báo cáo mới. Reviewer kiểm tra cả phần sửa lẫn kết quả gate mới.

Sau khi sửa, coverage có thể tăng và duplication giảm. Tuy vậy, mục tiêu không phải làm đẹp chỉ số bằng cách thêm assertion không có ý nghĩa hoặc tạo abstraction gượng ép. Reviewer vẫn cần xác nhận kiểm thử phản ánh đúng yêu cầu tính phí và cấu trúc mới dễ hiểu hơn.

## 7. Duy trì vòng phản hồi sau khi merge

Vòng phản hồi không kết thúc khi pull request được merge. Nhóm cần theo dõi chất lượng trên nhánh chính để biết thay đổi đã tích hợp có giữ được trạng thái mong muốn hay không. Các báo cáo theo thời gian có thể giúp phát hiện coverage giảm dần, duplication tăng lên hoặc complexity tập trung ở một số thành phần.

Nên dùng dữ liệu để chọn hành động cụ thể:

- Nếu coverage của mã mới thường xuyên thấp, xem lại cách thiết kế kiểm thử và điều kiện bắt buộc trong gate.
- Nếu duplication tăng ở một khu vực, xác định các đoạn lặp có cùng ý nghĩa trước khi lập kế hoạch tái cấu trúc.
- Nếu complexity tập trung ở một số module, xem lại ranh giới trách nhiệm và cách phân chia logic nghiệp vụ.
- Nếu một rule tạo quá nhiều cảnh báo không hữu ích, đánh giá lại tham số hoặc phạm vi áp dụng trong quality profile, sau đó thông báo thay đổi cho nhóm.
- Nếu issue nghiêm trọng liên tục lọt qua, kiểm tra rule, pipeline, chất lượng review và cách gate được gắn vào chính sách merge.

Thay đổi quality profile hoặc quality gate cũng là một thay đổi quy trình. Nên thử trên một phạm vi phù hợp, giải thích lý do, thống nhất thời điểm áp dụng và theo dõi tác động. Nếu chỉ tăng độ nghiêm ngặt mà không giúp nhóm hiểu cách xử lý cảnh báo, hệ thống có thể tạo thêm thời gian chờ mà không cải thiện chất lượng.

## 8. Những lỗi vận hành thường gặp

**Chỉ chạy phân tích sau khi merge:** vấn đề được phát hiện muộn và phải tạo thêm commit sửa trên nhánh chính. Hãy đưa các kiểm tra phù hợp vào pull request để người tạo nhận phản hồi trước khi tích hợp.

**Cấu hình local và CI khác nhau:** lập trình viên thấy kết quả đạt tại máy nhưng CI lại thất bại. Hãy quản lý phiên bản công cụ, rule và tham số tập trung; tài liệu hóa các bước chạy cục bộ tương ứng.

**Thiếu báo cáo coverage hoặc dùng báo cáo cũ:** chỉ số hiển thị không đại diện cho commit đang phân tích. Hãy xác minh bước sinh báo cáo, đường dẫn, định dạng và quan hệ giữa báo cáo với revision hiện tại.

**Dùng ngưỡng của mã cũ để chặn mọi thay đổi:** một dự án có nợ kỹ thuật lớn có thể không thể cải thiện từng bước nếu mọi pull request đều phải sửa toàn bộ lịch sử. Hãy đặt chính sách rõ cho mã mới và theo dõi nợ cũ bằng kế hoạch riêng.

**Coi gate đạt là bằng chứng mã không có lỗi:** gate chỉ kiểm tra những rule và điều kiện đã cấu hình. Code review, kiểm thử theo yêu cầu, kiểm thử tích hợp và các hoạt động bảo mật vẫn cần thiết.

**Bỏ qua cảnh báo không có ghi nhận:** nhóm mất khả năng truy vết lý do chấp nhận rủi ro. Hãy lưu lý do, phạm vi và người chịu trách nhiệm cho ngoại lệ; định kỳ xem lại các ngoại lệ còn hiệu lực.

## 9. Checklist cho một pull request

Trước khi gửi pull request, lập trình viên có thể tự kiểm tra:

- [ ] Thay đổi có phạm vi rõ ràng và commit message mô tả đúng mục đích.
- [ ] Formatter, lint, build và các kiểm thử cục bộ phù hợp đã chạy.
- [ ] Kiểm thử mới xác nhận hành vi chính và các trường hợp biên có rủi ro.
- [ ] Pull request mô tả tác động, cách kiểm thử và các điểm cần reviewer chú ý.
- [ ] CI đã chạy trên đúng commit; báo cáo coverage và phân tích mã được tải thành công.
- [ ] Issue mới đã được phân loại và xử lý hoặc có giải trình ngoại lệ được chấp thuận.
- [ ] Quality gate đạt theo chính sách của dự án.
- [ ] Reviewer đã xem xét thay đổi và các nhận xét cần xử lý đã được giải quyết.

Khi các bước này được thực hiện nhất quán, mỗi commit và pull request trở thành một vòng phản hồi ngắn: thay đổi tạo ra bằng chứng, bằng chứng dẫn tới quyết định, và quyết định chỉ ra việc cần làm tiếp theo. Nhờ vậy, chất lượng mã được cải thiện liên tục ngay trong luồng phát triển từ máy lập trình viên đến nhánh chính.
