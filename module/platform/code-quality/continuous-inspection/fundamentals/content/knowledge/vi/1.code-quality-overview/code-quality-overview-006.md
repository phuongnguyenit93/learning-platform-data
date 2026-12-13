# Vì sao một lần quét mã không tạo thành quy trình kiểm tra liên tục

Một lần quét mã nguồn có thể phát hiện nhiều vấn đề tại thời điểm chạy, nhưng kết quả đó chỉ phản ánh một trạng thái cụ thể của mã, cấu hình và phạm vi được quét. Ngay sau lần quét, nhóm có thể thêm commit mới, sửa một pull request (PR), thay đổi thư viện hoặc vô tình đưa lỗi khác vào nhánh chính. Nếu không có cơ chế kiểm tra lặp lại và xử lý kết quả, những thay đổi ấy có thể đi qua quy trình phát triển mà không được đánh giá.

Kiểm tra chất lượng mã liên tục (continuous code inspection) là việc tích hợp đánh giá chất lượng vào các hoạt động phát triển thường xuyên như commit, PR và pipeline tích hợp liên tục (CI). Quy trình này sử dụng rule, quality profile, quality gate và các chỉ số như coverage, duplication, complexity để cung cấp phản hồi có thể hành động ở đúng thời điểm. Mục tiêu là phát hiện sớm vấn đề, kiểm soát chất lượng mã mới và cải tiến chất lượng dựa trên bằng chứng.

## Một lần quét mã cho biết điều gì?

Một lần quét là một phép đánh giá tại một thời điểm. Công cụ phân tích nhận mã nguồn cùng cấu hình hiện tại, áp dụng các rule đã bật và tạo báo cáo về những vấn đề tìm thấy. Báo cáo có giá trị vì nó giúp nhóm hiểu trạng thái của phần mã nằm trong phạm vi phân tích ở lần chạy đó.

Tuy nhiên, kết quả này có một số giới hạn:

- **Có tính thời điểm:** báo cáo không tự cập nhật khi mã nguồn thay đổi sau lần quét.
- **Phụ thuộc phạm vi:** kết quả chỉ phản ánh nhánh, commit, thư mục, ngôn ngữ và loại phân tích đã được cấu hình cho lần chạy.
- **Không tự bảo đảm lần sau sẽ được kiểm tra:** nếu không có trigger trong quy trình phát triển, commit tiếp theo có thể không được quét.
- **Không tự quyết định có được tích hợp hay không:** một danh sách cảnh báo không nhất thiết làm PR thất bại hoặc ngăn mã được hợp nhất.
- **Không bảo đảm vấn đề được xử lý:** nếu không có người phụ trách, phân loại, thời hạn và bước xác minh, cảnh báo có thể bị bỏ quên.

Ví dụ, nhóm quét nhánh `main` vào sáng thứ Hai và nhận được báo cáo không có lỗi nghiêm trọng. Buổi chiều, một commit mới thêm hàm xử lý dữ liệu có độ phức tạp cao. Báo cáo buổi sáng vẫn không thay đổi và không thể cho biết commit mới có làm chất lượng giảm hay không. Muốn biết điều đó, nhóm phải chạy phân tích lại sau thay đổi hoặc tự động hóa việc phân tích trong pipeline.

## Kiểm tra liên tục khác với quét định kỳ như thế nào?

Kiểm tra liên tục tạo thành một vòng lặp gắn với hoạt động thay đổi mã. Mỗi lần có sự kiện phù hợp, hệ thống phân tích đúng phiên bản mã, trả kết quả, đánh giá theo ngưỡng đã thống nhất và chuyển vấn đề đến người có thể xử lý.

| Khía cạnh | Một lần quét đơn lẻ | Quy trình kiểm tra liên tục |
|---|---|---|
| Thời điểm | Chạy theo yêu cầu hoặc tại một thời điểm | Tự chạy theo commit, PR hoặc lịch CI đã định nghĩa |
| Phạm vi | Phạm vi được chọn cho lần chạy đó | Phạm vi nhất quán, có thể kiểm tra mã mới và nhánh tích hợp |
| Kết quả | Báo cáo trạng thái tại thời điểm quét | Kết quả gắn với từng thay đổi và có lịch sử theo dõi |
| Quyết định | Người đọc báo cáo tự quyết định | Quality gate đưa ra kết quả đạt hoặc không đạt theo tiêu chí |
| Xử lý | Có thể dừng ở việc ghi nhận cảnh báo | Có phân loại, người phụ trách, sửa lỗi và quét xác minh |
| Cải tiến | Khó nhận ra xu hướng nếu chỉ có một ảnh chụp | Có dữ liệu để theo dõi xu hướng và đánh giá hiệu quả |

Quét theo lịch có thể là một phần của kiểm tra liên tục, nhưng chỉ đặt lịch chạy chưa đủ. Quy trình cần liên kết kết quả với thay đổi, có tiêu chí đánh giá, có người tiếp nhận và có cách theo dõi việc khắc phục. Ngược lại, chạy phân tích trong CI nhưng bỏ qua kết quả hoặc luôn cho phép hợp nhất cũng chưa tạo ra một cơ chế kiểm soát hữu hiệu.

## Những thành phần tạo nên quy trình kiểm tra liên tục

### Rule: xác định điều gì cần kiểm tra

Rule là quy tắc nhận diện một mẫu mã có khả năng gây lỗi hoặc làm giảm chất lượng. Tùy công cụ và ngôn ngữ, rule có thể phát hiện lỗi logic phổ biến, cách dùng API không an toàn, cấu trúc khó bảo trì, đoạn mã trùng lặp hoặc độ phức tạp vượt ngưỡng.

Một rule tốt cần mô tả rõ điều kiện phát hiện, lý do vấn đề đáng quan tâm và hướng xử lý. Nhóm nên hiểu ý nghĩa của rule trước khi đưa nó vào quality gate. Nếu bật quá nhiều rule không phù hợp với ngôn ngữ, kiến trúc hoặc mức trưởng thành của dự án, nhóm có thể nhận quá nhiều cảnh báo ít giá trị và dần mất niềm tin vào kết quả.

### Quality profile: thống nhất bộ rule được áp dụng

Quality profile là tập hợp rule được cấu hình cho một ngôn ngữ hoặc phạm vi phân tích. Profile giúp các lần quét áp dụng cùng một chuẩn, thay vì mỗi lập trình viên tự chọn rule hoặc mỗi pipeline dùng một cấu hình khác nhau.

Nhóm cần quản lý thay đổi profile có chủ đích. Khi thêm rule, thay đổi mức độ nghiêm trọng hoặc điều chỉnh tham số, cần hiểu tác động đến số lượng cảnh báo và khả năng đạt quality gate. Nếu profile thay đổi liên tục mà không có ghi nhận, việc so sánh kết quả giữa các lần quét có thể thiếu ý nghĩa.

### Quality gate: biến kết quả phân tích thành quyết định

Quality gate là tập hợp điều kiện dùng để đánh giá một phiên bản mã có đáp ứng chuẩn chất lượng đã thống nhất hay không. Gate có thể xét số lỗi mới theo mức độ nghiêm trọng, tỷ lệ coverage trên mã mới, tỷ lệ duplication hoặc những điều kiện khác mà công cụ hỗ trợ.

Ví dụ, nhóm có thể quy định mã mới không được thêm lỗi mức nghiêm trọng cao, coverage của mã mới phải đạt ngưỡng nội bộ và duplication mới phải nằm trong giới hạn đã thống nhất. Nếu một điều kiện không đạt, pipeline báo trạng thái thất bại để người tạo PR xem xét trước khi hợp nhất.

Ngưỡng phải phù hợp với bối cảnh dự án và khả năng đo lường. Một gate quá lỏng không ngăn được suy giảm chất lượng; gate quá chặt hoặc dựa trên dữ liệu không đáng tin cậy có thể chặn cả những thay đổi hợp lệ. Nhóm nên giải thích rõ từng điều kiện, thống nhất cách xử lý ngoại lệ và định kỳ xem lại ngưỡng bằng dữ liệu thực tế.

### Các chỉ số: cung cấp bằng chứng về chất lượng

Chỉ số giúp nhóm quan sát các khía cạnh khác nhau của mã. Không một chỉ số riêng lẻ nào đại diện đầy đủ cho chất lượng phần mềm.

| Chỉ số | Nó phản ánh điều gì? | Cách diễn giải và giới hạn |
|---|---|---|
| Coverage | Phần mã được thực thi bởi các bài kiểm thử trong phạm vi đo | Coverage cao không chứng minh kiểm thử có assertion tốt hoặc bao phủ đầy đủ tình huống quan trọng. Cần đọc cùng chất lượng và phạm vi của test. |
| Duplication | Mức độ lặp lại của đoạn mã theo cách công cụ xác định | Trùng lặp làm tăng chi phí sửa đổi vì một thay đổi có thể phải lặp lại ở nhiều nơi. Một số đoạn lặp có chủ đích vẫn có thể hợp lý. |
| Complexity | Mức độ phức tạp của cấu trúc điều khiển hoặc hàm theo thước đo của công cụ | Độ phức tạp cao thường khiến mã khó hiểu, kiểm thử và thay đổi. Cần xem cấu trúc thực tế thay vì chỉ tối ưu một con số. |

Khi theo dõi các chỉ số, hãy giữ nhất quán phạm vi đo và cấu hình. So sánh coverage của toàn bộ dự án ở lần này với coverage của mã mới ở lần khác sẽ dẫn đến kết luận sai. Nên đọc số liệu cùng commit hoặc PR cụ thể, đồng thời quan sát xu hướng qua nhiều lần chạy.

## Vòng lặp kiểm tra trong commit, PR và CI

Một quy trình thường có thể vận hành theo chuỗi sau:

```mermaid
flowchart TD
    A[Developer thay đổi mã và tạo commit] --> B[CI nhận sự kiện commit hoặc PR]
    B --> C[Chạy kiểm thử và phân tích chất lượng mã]
    C --> D[Áp dụng rule và quality profile]
    D --> E[Đánh giá chỉ số và quality gate]
    E --> F{Gate đạt?}
    F -->|Có| G[Hiển thị kết quả đạt cho PR]
    F -->|Không| H[Trả cảnh báo và điều kiện chưa đạt]
    H --> I[Phân loại, giao người xử lý và sửa mã]
    I --> B
    G --> J[Hợp nhất theo chính sách của dự án]
    J --> K[Theo dõi kết quả trên nhánh tích hợp]
```

Trong vòng lặp này, mỗi thành phần có một vai trò:

1. **Commit:** ghi nhận một thay đổi có thể truy vết. Tùy thời gian chạy và chi phí, nhóm có thể thực hiện kiểm tra nhanh tại máy lập trình viên và để CI chạy bộ kiểm tra chuẩn.
2. **Pull request:** tạo điểm kiểm tra trước khi hợp nhất. Kết quả nên liên kết với commit hoặc phiên bản PR cụ thể để người review biết cảnh báo xuất hiện từ thay đổi nào.
3. **CI:** tự động thực hiện các bước phân tích theo cấu hình dùng chung. Pipeline cần báo rõ trạng thái, liên kết đến báo cáo và giữ đủ thông tin để điều tra khi chạy thất bại.
4. **Quality gate:** đánh giá kết quả theo ngưỡng. Chính sách nhánh có thể dùng trạng thái gate để quyết định có cho phép hợp nhất hay cần sửa trước.
5. **Theo dõi sau hợp nhất:** tiếp tục phân tích nhánh tích hợp để nhận biết vấn đề phát sinh từ tương tác giữa các thay đổi và theo dõi xu hướng chất lượng.

Không phải dự án nào cũng cần chạy toàn bộ loại phân tích ở mọi commit. Nhóm có thể chọn kiểm tra nhanh cho phản hồi sớm và kiểm tra đầy đủ ở PR hoặc nhánh chính. Điều quan trọng là xác định rõ sự kiện nào kích hoạt bước nào, phạm vi nào được kiểm tra và kết quả nào có ảnh hưởng đến quyết định hợp nhất.

## Tập trung vào mã mới để cải thiện từng bước

Trong một hệ thống lâu năm, lần quét đầu tiên có thể phát hiện rất nhiều vấn đề tồn tại từ trước. Nếu buộc mọi thay đổi phải sửa toàn bộ cảnh báo cũ ngay lập tức, nhóm có thể tạo ra một khối lượng công việc quá lớn và làm chậm các thay đổi có giá trị.

Một cách triển khai thực tế là thiết lập đường cơ sở (baseline) cho mã hiện có, sau đó áp dụng quality gate chặt chẽ hơn với mã mới hoặc phần mã thay đổi. Nhóm tiếp tục xử lý nợ chất lượng cũ theo kế hoạch riêng, trong khi các commit mới không được làm tình trạng xấu thêm.

Ví dụ, dự án đã có nhiều đoạn mã trùng lặp. Nhóm có thể ghi nhận trạng thái hiện tại làm baseline, đặt điều kiện không tăng duplication trên mã mới và dành thời gian refactor các khu vực có rủi ro cao. Sau mỗi lần thay đổi, báo cáo mới cho biết phần mã vừa thêm có tuân thủ tiêu chí hay không. Cách làm này biến cải tiến thành tiến trình đo được thay vì một đợt dọn dẹp không có điểm kết thúc.

Baseline phải được quản lý rõ ràng. Nếu thay đổi mốc so sánh hoặc phạm vi phân tích mà không ghi nhận, xu hướng có thể trông tốt lên hoặc xấu đi chỉ vì cách đo thay đổi. Nhóm cần lưu lại thời điểm, commit, profile và phạm vi gắn với baseline.

## Phân loại cảnh báo để xử lý đúng cách

Kết quả phân tích thường có nhiều loại vấn đề. Tên gọi và phân loại cụ thể phụ thuộc công cụ, nhưng có thể dùng cách hiểu chung sau:

- **Bug:** dấu hiệu cho thấy mã có thể hoạt động sai hoặc gây hành vi ngoài dự kiến. Cần tái hiện hoặc kiểm tra logic liên quan và đánh giá ảnh hưởng đến người dùng.
- **Vulnerability:** dấu hiệu của điểm yếu bảo mật có thể bị khai thác. Cần đánh giá đường dữ liệu, quyền truy cập, mức phơi nhiễm và khả năng khai thác; ưu tiên xử lý theo rủi ro.
- **Code smell:** cấu trúc mã có thể làm tăng chi phí bảo trì hoặc khiến lỗi dễ xuất hiện hơn, dù chưa chắc là lỗi chức năng trực tiếp. Cần cân nhắc mức ảnh hưởng và lợi ích refactor.
- **False positive:** cảnh báo không đúng với trường hợp thực tế vì công cụ hiểu sai ngữ cảnh hoặc giới hạn phân tích. Cần xác minh bằng bằng chứng và dùng cơ chế đánh dấu của công cụ theo quy định nhóm.
- **Chấp nhận rủi ro có kiểm soát:** có trường hợp cảnh báo là đúng nhưng nhóm quyết định chưa xử lý ngay. Quyết định này cần có lý do, người chịu trách nhiệm, phạm vi ảnh hưởng và thời điểm xem xét lại.

Không nên coi mọi cảnh báo có cùng mức ưu tiên. Khi triage, hãy xem xét mức độ nghiêm trọng, khả năng khai thác hoặc tái hiện, phạm vi ảnh hưởng, độ tin cậy của cảnh báo và chi phí sửa. Mỗi vấn đề cần có trạng thái rõ ràng, người phụ trách và cách xác minh sau khi sửa. Với cảnh báo được miễn trừ, cần ghi lại lý do và thời hạn xem xét nếu công cụ hỗ trợ.

## Ví dụ: một PR làm tăng độ phức tạp

Giả sử một PR bổ sung chức năng tính phí. Phân tích tự động phát hiện hàm mới có complexity vượt ngưỡng của nhóm, trong khi coverage của mã mới thấp hơn mục tiêu đã đặt.

Nếu nhóm chỉ quét mã theo yêu cầu, kết quả có thể nằm trong một báo cáo mà người tạo PR không nhìn thấy hoặc không biết cần làm gì. Khi kiểm tra liên tục được tích hợp vào PR, hệ thống gắn cảnh báo với thay đổi cụ thể và quality gate chuyển sang trạng thái không đạt theo tiêu chí đã cấu hình.

Người tạo PR có thể tách hàm thành các phần nhỏ có trách nhiệm rõ ràng, bổ sung test cho các nhánh điều kiện quan trọng rồi đẩy commit mới. CI chạy lại phân tích trên phiên bản mới. Nếu complexity và coverage đáp ứng ngưỡng, gate chuyển sang đạt; nếu chưa, kết quả mới chỉ ra điều kiện còn thiếu. Nhóm review cả tính đúng đắn của giải pháp, vì việc giảm một con số complexity tự nó không bảo đảm mã dễ hiểu hơn.

Ví dụ này cho thấy giá trị của vòng lặp: phát hiện gắn với thay đổi, phản hồi xuất hiện trước khi hợp nhất, người xử lý biết việc cần làm và lần chạy tiếp theo xác minh kết quả sửa.

## Những cách triển khai dễ làm quy trình mất tác dụng

Một số cấu hình trông giống kiểm tra liên tục nhưng không tạo được phản hồi đáng tin cậy:

- **Chỉ quét khi có người nhớ:** khoảng trống giữa các lần quét cho phép vấn đề mới đi vào nhánh chính.
- **CI chạy nhưng không có quality gate:** nhóm có báo cáo nhưng không có tiêu chí chung để quyết định kết quả có chấp nhận được hay không.
- **Quality gate chỉ nhìn toàn bộ mã cũ:** nợ chất lượng tích lũy có thể khiến gate luôn thất bại hoặc che khuất tác động của mã mới. Nên xác định rõ điều kiện áp dụng cho mã mới và cách quản lý baseline.
- **Bỏ qua trạng thái thất bại:** nếu PR vẫn được hợp nhất mà không có quy trình ngoại lệ rõ ràng, gate dần mất ý nghĩa.
- **Profile không nhất quán:** máy lập trình viên và CI dùng các bộ rule khác nhau khiến kết quả khó tái hiện.
- **Không phân công xử lý:** cảnh báo không có người nhận sẽ tồn tại qua nhiều lần quét.
- **Chỉ chạy theo chỉ số:** chạy theo coverage hoặc complexity có thể dẫn đến tối ưu hình thức. Cần kết hợp số liệu với review, test và bối cảnh nghiệp vụ.
- **Không theo dõi thay đổi cấu hình:** thay đổi rule, profile, baseline hoặc phạm vi đo có thể làm số liệu giữa các kỳ không còn so sánh trực tiếp được.

## Cách bắt đầu xây dựng quy trình

Nhóm có thể triển khai theo từng bước để kiểm soát chi phí và tránh làm gián đoạn phát triển:

1. **Thống nhất mục tiêu và phạm vi:** chọn ngôn ngữ, nhánh, loại phân tích và nhóm vấn đề cần ưu tiên. Xác định rõ quy trình cần bảo vệ mã mới, theo dõi mã hiện có hay cả hai.
2. **Chọn rule và quality profile:** bắt đầu với rule có giá trị cao, phù hợp công nghệ và rủi ro của dự án. Ghi nhận phiên bản profile và người chịu trách nhiệm thay đổi.
3. **Chạy baseline:** phân tích mã hiện tại để hiểu số lượng và phân bố vấn đề. Xác định những chỉ số có thể đo ổn định và những vấn đề cần xử lý theo kế hoạch.
4. **Tích hợp vào CI:** chọn trigger cho commit, PR và nhánh chính. Đảm bảo kết quả gắn với đúng commit, có thể truy cập và dễ đọc.
5. **Thiết lập quality gate cho mã mới:** chọn điều kiện có thể giải thích và đo lường. Thử nghiệm trên một số PR trước khi áp dụng thành chính sách bắt buộc cho toàn nhóm.
6. **Tổ chức triage và khắc phục:** phân loại cảnh báo, giao người xử lý, ghi nhận ngoại lệ có kiểm soát và quét lại để xác minh.
7. **Đánh giá định kỳ:** theo dõi xu hướng coverage, duplication, complexity và vấn đề theo mức độ nghiêm trọng. Điều chỉnh profile hoặc ngưỡng khi có lý do và ghi nhận tác động của thay đổi.

Một quy trình có thể xem là vận hành liên tục khi nhóm trả lời được các câu hỏi: thay đổi nào kích hoạt phân tích, phiên bản mã nào đã được kiểm tra, tiêu chí nào quyết định đạt hay không đạt, ai xử lý cảnh báo và bằng chứng nào xác nhận vấn đề đã được khắc phục. Nếu thiếu một mắt xích, nhóm cần hoàn thiện mắt xích đó trước khi tin rằng báo cáo đã kiểm soát được chất lượng.

## Kết luận

Một lần quét mã tạo ra ảnh chụp chất lượng tại một thời điểm. Quy trình kiểm tra liên tục biến việc đánh giá thành vòng lặp gắn với commit, PR và CI: áp dụng rule qua quality profile nhất quán, đo lường bằng các chỉ số phù hợp, đánh giá qua quality gate, phân loại cảnh báo và xác minh việc sửa lỗi. Nhờ vậy, nhóm có thể kiểm soát chất lượng mã mới, quản lý nợ chất lượng hiện có và đưa ra quyết định cải tiến dựa trên bằng chứng qua từng thay đổi.
