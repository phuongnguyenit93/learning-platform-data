# Phân biệt mã thay đổi trong pull request và kỳ mã mới của một nhánh

Continuous Inspection thường đánh giá chất lượng trên phần mã mới để nhóm có thể ngăn vấn đề phát sinh mà không phải giải quyết toàn bộ nợ kỹ thuật cũ trong một lần. Tuy nhiên, “mã thay đổi trong pull request” và “mã mới trong kỳ mã mới của một nhánh” là hai cách xác định phạm vi khác nhau.

**Mã thay đổi trong pull request** được xác định từ phần chênh lệch giữa nhánh nguồn và nhánh đích của pull request. Phạm vi này phục vụ việc review và đưa ra quyết định cho chính pull request đó.

**Kỳ mã mới của một nhánh (New Code Period)** được xác định theo một mốc so sánh hoặc khoảng thời gian đã cấu hình cho nhánh. Phạm vi này phục vụ theo dõi chất lượng của những thay đổi tích lũy trên nhánh trong kỳ đó.

Hai phạm vi có thể chứa nhiều phần mã giống nhau, nhưng không nên mặc định chúng đồng nhất. Hiểu đúng khác biệt giúp nhóm đọc kết quả phân tích, đặt Quality Gate và giải thích vì sao một pull request đạt trong khi báo cáo nhánh có thể hiển thị kết quả khác.

## 1. Hai khái niệm và mục đích sử dụng

### Mã thay đổi trong pull request

Pull request (PR) đề xuất hợp nhất thay đổi từ nhánh nguồn vào nhánh đích. Khi phân tích PR, công cụ thường xác định phần mã mới hoặc bị thay đổi bằng cách so sánh nội dung của nhánh nguồn với nhánh đích tại thời điểm phân tích.

Phạm vi này thường gồm các dòng được thêm hoặc sửa trong diff. Các dòng bị xóa không còn tồn tại để đo coverage hoặc phân tích mã theo cách giống dòng mới; cách xử lý cụ thể phụ thuộc công cụ. Một PR có nhiều commit vẫn được xem xét theo tổng thể phần chênh lệch mà PR đề xuất, không chỉ commit cuối cùng.

Mục tiêu là trả lời: **Thay đổi đang đề xuất có đáp ứng tiêu chuẩn chất lượng để được review và merge không?**

### Kỳ mã mới của một nhánh (New Code Period)

New Code Period là kỳ thời gian hoặc phạm vi so sánh dùng để xác định đâu là mã mới trên một nhánh. Nhóm cấu hình mốc này trong công cụ phân tích. Khi chạy phân tích nhánh, công cụ đánh giá những thay đổi được coi là mới so với mốc đã chọn.

Tùy công cụ, kỳ mã mới có thể được xác định theo phiên bản trước, một lần phân tích cụ thể, số ngày gần đây hoặc một nhánh tham chiếu. Kỳ này có thể bao gồm nhiều commit và nhiều pull request đã được hợp nhất vào nhánh.

Mục tiêu là trả lời: **Chất lượng của những thay đổi tích lũy trên nhánh kể từ mốc so sánh có đang đáp ứng tiêu chuẩn của nhóm không?**

## 2. So sánh trực tiếp

| Tiêu chí | Mã thay đổi trong pull request | Kỳ mã mới của một nhánh |
|---|---|---|
| Cách xác định | So sánh nhánh nguồn với nhánh đích của PR | So sánh với baseline hoặc khoảng thời gian được cấu hình |
| Phạm vi | Diff mà PR đề xuất hợp nhất | Các thay đổi được xác định là mới trong kỳ của nhánh |
| Mục đích | Phản hồi cho tác giả và reviewer trước khi merge | Theo dõi xu hướng và chất lượng thay đổi trên nhánh |
| Đơn vị công việc | Một pull request | Một nhánh trong một kỳ mã mới |
| Mốc so sánh | Nhánh đích tại lần phân tích PR | Previous version, specific analysis, number of days hoặc reference branch tùy công cụ |
| Tính tích lũy | Bao gồm toàn bộ diff hiện tại của PR | Có thể tích lũy thay đổi từ nhiều commit hoặc PR |
| Quyết định thường gặp | Cho phép hoặc chặn merge theo chính sách PR | Đánh giá trạng thái chất lượng của nhánh và khả năng phát hành |
| Khi phạm vi thay đổi | Khi diff PR thay đổi hoặc nhánh đích cập nhật | Khi baseline, kỳ thời gian hoặc cấu hình nhánh thay đổi |

Điểm phân biệt quan trọng là PR có một nhánh đích cụ thể để so sánh, còn New Code Period của nhánh phụ thuộc định nghĩa baseline đã cấu hình. Một nhánh dài ngày có thể chứa nhiều thay đổi trong kỳ; một PR mới có thể chỉ chứa phần diff nhỏ hơn nhiều.

## 3. Cách xác định mã thay đổi trong pull request

Một PR có nhánh nguồn (source branch) và nhánh đích (target branch). Công cụ phân tích cần biết hai phía này để xác định phần thay đổi.

Ví dụ:

- Nhánh đích là main.
- Nhánh nguồn là feature/order-search.
- PR đề xuất thêm endpoint tra cứu đơn hàng và sửa một số hàm dùng chung.
- Công cụ so sánh nội dung nhánh nguồn với nhánh đích để tìm phần mã được thêm hoặc sửa trong PR.

Kết quả phân tích PR thường gắn với:

- Repository và pull request ID.
- Nhánh nguồn và nhánh đích.
- Commit SHA của nhánh nguồn được phân tích.
- Phiên bản hoặc commit của nhánh đích dùng làm mốc so sánh.
- Các dòng hoặc issue được xác định thuộc phần thay đổi.

Nếu tác giả push thêm commit, diff của PR có thể thay đổi và kết quả phân tích phải gắn với commit mới. Nếu nhánh đích có thay đổi, hệ thống có thể yêu cầu cập nhật nhánh nguồn hoặc phân tích lại theo cơ chế của nền tảng.

### Diff PR không chỉ là commit cuối

Giả sử PR có ba commit:

1. Thêm endpoint tra cứu.
2. Bổ sung kiểm tra quyền truy cập.
3. Sửa test và xử lý trường hợp không tìm thấy dữ liệu.

Khi xem PR, reviewer cần đánh giá kết quả tổng thể sau cả ba commit. Phần diff được so sánh với nhánh đích phản ánh trạng thái mà PR đề xuất hợp nhất. Nếu chỉ nhìn commit thứ ba, có thể bỏ sót phần mã được thêm ở hai commit trước.

### Các giới hạn cần biết

- Kết quả phụ thuộc vào nhánh đích và commit đích được dùng khi phân tích.
- Cách nhận diện dòng mới, dòng sửa, file đổi tên hoặc file sinh tự động có thể khác giữa các công cụ.
- Một số chỉ số chỉ áp dụng cho mã mới hoặc dòng mới; không phải mọi metric đều có thể tính trực tiếp từ diff.
- Nếu phân tích PR thiếu thông tin SCM hoặc không xác định đúng nhánh đích, phạm vi thay đổi có thể không chính xác.

Vì vậy, khi PR report bất thường, hãy kiểm tra đúng source branch, target branch, commit SHA và cấu hình SCM trước khi kết luận chất lượng mã đã thay đổi.

## 4. Cách xác định kỳ mã mới của một nhánh

New Code Period cần một mốc để trả lời câu hỏi “mới so với thời điểm nào?”. Một số cách xác định phổ biến gồm:

| Cách xác định | Mốc so sánh | Ý nghĩa |
|---|---|---|
| Previous version | Phiên bản trước của dự án | Theo dõi thay đổi kể từ phiên bản được đánh dấu trước đó |
| Specific analysis | Một lần phân tích cụ thể | Xem những thay đổi kể từ lần phân tích được chọn là mới |
| Number of days | Một số ngày gần đây | Xem thay đổi thuộc khoảng thời gian gần nhất theo cấu hình |
| Reference branch | Một nhánh tham chiếu, thường là nhánh chính | So sánh nhánh đang phân tích với trạng thái của nhánh tham chiếu |

Tên gọi, khả năng hỗ trợ và chi tiết cách tính phụ thuộc sản phẩm. Cần xem tài liệu công cụ đang sử dụng để biết baseline áp dụng ở cấp dự án hay có thể cấu hình riêng cho từng nhánh.

### Previous version

Khi nhóm đánh dấu một phiên bản mới, các thay đổi sau phiên bản trước có thể được coi là mã mới trong kỳ tiếp theo. Cách này phù hợp với nhóm có chu kỳ phát hành rõ và quản lý version nhất quán.

Ví dụ, dự án phát hành phiên bản 2.4 rồi tiếp tục phát triển. Khi đánh dấu phiên bản 2.5, nhóm có thể dùng mốc phiên bản trước để theo dõi chất lượng các thay đổi giữa hai lần phát hành.

### Specific analysis

Nhóm chọn một lần phân tích làm baseline. Những thay đổi sau lần phân tích đó được xem là mới. Cách này phù hợp khi cần cố định một mốc cụ thể để bắt đầu theo dõi, chẳng hạn sau khi hoàn tất đợt dọn dẹp nợ kỹ thuật.

Cần lưu lại lần phân tích được chọn. Nếu baseline bị thay đổi mà không ghi nhận, cùng một nhánh có thể đột ngột hiển thị phạm vi mã mới khác trước.

### Number of days

Nhóm đặt khoảng thời gian, ví dụ 30 ngày. Phân tích nhánh xem xét những thay đổi thuộc kỳ gần đây theo cách tính của công cụ.

Cách này phù hợp với nhánh phát triển liên tục, nhưng cần lưu ý rằng kỳ thời gian dịch chuyển theo ngày. Một commit có thể được tính là mã mới hôm nay nhưng ra khỏi kỳ mã mới sau khi vượt quá số ngày cấu hình.

### Reference branch

Nhóm chọn một nhánh làm mốc, thường là main hoặc nhánh phát triển chuẩn. Công cụ xác định phần khác biệt giữa nhánh đang phân tích và nhánh tham chiếu theo quy tắc của nó.

Cách này hữu ích với nhánh tính năng hoặc nhánh dài ngày cần so sánh với trạng thái hiện hành của nhánh chính. Cần bảo đảm nhánh tham chiếu được cập nhật và xác định đúng; nếu nhánh tham chiếu thay đổi, phạm vi so sánh cũng có thể thay đổi.

## 5. Ví dụ timeline: PR diff và New Code Period không giống nhau

Giả sử nhánh main có baseline là phiên bản 3.0. Nhánh release/3.1 nhận nhiều pull request trong vài tuần. Nhóm cấu hình New Code Period của nhánh release theo phiên bản trước.

~~~text
Thời gian  ───────────────────────────────────────────────────────────────>

main:       [Version 3.0] ────────●──────────────●──────────────●
                                  │              │              │
release/3.1:                      └─ PR-A ───────┴─ PR-B ───────┴─ PR-C
                                      │              │              │
PR analysis:                      Diff PR-A      Diff PR-B      Diff PR-C

Branch analysis:
New Code Period = kể từ Version 3.0
Phạm vi = thay đổi tích lũy của PR-A + PR-B + PR-C
~~~ 

Trong ví dụ này:

- Khi phân tích PR-A, công cụ tập trung vào phần diff của PR-A so với nhánh đích.
- Khi phân tích PR-B, công cụ tập trung vào phần diff của PR-B so với nhánh đích.
- Khi phân tích nhánh release/3.1, kỳ mã mới có thể bao gồm thay đổi của cả PR-A, PR-B và PR-C kể từ phiên bản 3.0.
- Báo cáo nhánh có thể hiển thị tổng hợp metrics hoặc phát hiện của phạm vi tích lũy, còn mỗi PR có kết quả riêng.

Sơ đồ chỉ minh họa quan hệ giữa hai phạm vi. Thời điểm và cách hệ thống tính toán thực tế phụ thuộc baseline, cấu hình nhánh và cơ chế phân tích của công cụ.

## 6. Vì sao kết quả PR và kết quả nhánh có thể khác nhau?

Có một số nguyên nhân phổ biến:

### Baseline khác nhau

PR thường so sánh với nhánh đích tại thời điểm phân tích. Branch analysis dùng New Code Definition đã cấu hình. Nếu hai mốc khác nhau, tập mã được tính là mới cũng khác nhau.

### Phạm vi tích lũy khác nhau

PR report chỉ phục vụ một PR. New Code Period trên nhánh có thể chứa nhiều PR đã merge và các commit khác trong kỳ. Một lỗi đã xuất hiện ở PR trước có thể vẫn được tính trong kỳ mã mới của nhánh.

### Thời điểm phân tích khác nhau

PR có thể được phân tích trước khi merge. Branch analysis thường chạy sau khi có commit trên nhánh. Giữa hai lần chạy, mã nguồn, nhánh tham chiếu, baseline hoặc cấu hình có thể đã thay đổi.

### Cách tính metric khác nhau

Một số metric được tính trên dòng mới, một số tính trên toàn bộ phạm vi, và một số tổng hợp theo issue hoặc file. Công cụ có thể hiển thị cùng tên metric nhưng áp dụng scope khác nhau cho PR và branch analysis.

### Thiếu dữ liệu hoặc cấu hình SCM

Nếu báo cáo coverage không được tạo, scanner không đọc được báo cáo hoặc thông tin nhánh không chính xác, kết quả có thể thiếu hoặc khác dự kiến. Trạng thái “không có dữ liệu” không nên tự động được hiểu là 0 hoặc là đạt.

Khi so sánh hai báo cáo, hãy kiểm tra commit SHA, nhánh đích/tham chiếu, baseline, thời điểm phân tích, phạm vi metric và dữ liệu đầu vào trước.

## 7. Tác động tới Coverage, Duplication và các phát hiện

Việc chọn đúng phạm vi ảnh hưởng trực tiếp tới cách diễn giải các chỉ số trong Continuous Inspection.

| Chỉ số | Trong phân tích PR | Trong New Code Period của nhánh |
|---|---|---|
| Coverage | Thường phản ánh coverage của phần mã mới thuộc PR, dựa trên báo cáo test được nhập | Phản ánh coverage của mã mới trong kỳ của nhánh theo cách tính của công cụ |
| Duplication | Tìm phần mã lặp thuộc phạm vi thay đổi của PR | Tổng hợp mã lặp trong phạm vi mã mới của kỳ trên nhánh |
| Bug / Vulnerability | Hiển thị phát hiện gắn với phần mã mới hoặc thay đổi của PR | Theo dõi phát hiện thuộc phạm vi mã mới trên nhánh |
| Code smell | Giúp tác giả xử lý vấn đề bảo trì phát sinh từ PR | Theo dõi các vấn đề bảo trì tích lũy trong kỳ |
| Complexity | Có thể tập trung vào hàm hoặc phần mã thay đổi nếu công cụ hỗ trợ | Có thể phản ánh các thành phần mới trong kỳ, tùy metric và scope |

Không phải công cụ nào cũng hỗ trợ mọi metric trên cùng một cách cho PR và branch analysis. Cần đọc định nghĩa metric và tài liệu tích hợp cụ thể.

### Ví dụ coverage

PR thêm một hàm tính phí mới. Unit test chạy và tạo báo cáo coverage cho commit của PR. PR analysis đánh giá coverage trên phần mã mới liên quan. Nếu coverage đạt ngưỡng, điều kiện coverage của PR có thể đạt.

Sau khi nhiều PR được merge vào nhánh release, branch analysis đánh giá coverage của toàn bộ mã mới kể từ baseline. Nếu một PR khác trong cùng kỳ thiếu test, coverage của kỳ trên nhánh có thể thấp hơn dù PR hiện tại đạt.

### Ví dụ duplication

Một PR thêm một đoạn logic lặp. PR analysis có thể báo duplication trong diff. Sau khi merge, branch analysis tiếp tục tính đoạn mã đó trong kỳ mã mới. Nếu nhiều PR cùng thêm logic lặp, báo cáo nhánh cho thấy xu hướng tích lũy rõ hơn.

### Ví dụ phát hiện

Một vulnerability được đưa vào PR và được xử lý trước khi merge. Nếu phân tích lại trên commit mới cho thấy phát hiện đã biến mất, kết quả PR có thể đạt. Nếu một vulnerability khác tồn tại từ PR trước trong cùng kỳ, branch analysis vẫn có thể báo phát hiện đó trong phạm vi New Code Period.

## 8. Liên hệ với Quality Gate

Quality Gate có thể được áp dụng cho kết quả phân tích PR hoặc branch, nhưng điều kiện và scope phải khớp mục tiêu của từng luồng.

### Gate trên pull request

Mục tiêu là phản hồi cho thay đổi đang chờ merge. Điều kiện có thể tập trung vào:

- Không thêm vulnerability mới ở mức nghiêm trọng bị chặn.
- Không thêm bug quan trọng mới.
- Coverage của mã mới trong PR đạt mục tiêu.
- Duplication mới nằm trong giới hạn.
- Các kiểm tra bắt buộc khác của repository đều đạt.

Gate PR giúp tác giả biết cần sửa gì trước khi hợp nhất. Điều kiện nên tập trung vào thay đổi mà PR có thể chịu trách nhiệm.

### Gate trên nhánh

Mục tiêu là theo dõi chất lượng của các thay đổi tích lũy trên nhánh. Điều kiện có thể áp dụng cho New Code Period đã cấu hình, chẳng hạn:

- Coverage mã mới kể từ baseline đạt mục tiêu.
- Không có vulnerability nghiêm trọng mới trong kỳ.
- Duplication trên mã mới không vượt ngưỡng.
- Không phát sinh thêm bug ở mức bị chặn.

Gate trên nhánh giúp nhóm theo dõi trạng thái của nhánh phát triển hoặc release. Nó có thể chạy sau merge hoặc theo lịch tùy pipeline.

### Tránh dùng nhầm kết quả gate

Một PR đạt không có nghĩa toàn bộ nhánh đạt. Ngược lại, branch gate thất bại không nhất thiết có nghĩa PR mới nhất gây ra toàn bộ vấn đề. Hãy xem danh sách phát hiện, phạm vi mã mới và commit liên quan trước khi giao trách nhiệm.

## 9. Chọn New Code Definition phù hợp

Không có một baseline duy nhất phù hợp với mọi nhánh. Có thể lựa chọn theo cách nhóm phát triển và phát hành:

| Bối cảnh | Cách xác định có thể phù hợp | Lý do |
|---|---|---|
| Dự án có release version rõ ràng | Previous version | Theo dõi thay đổi giữa các phiên bản |
| Bắt đầu áp dụng Quality Gate sau đợt cải thiện lớn | Specific analysis | Cố định mốc mới để đo thay đổi từ thời điểm đó |
| Nhánh phát triển liên tục, phát hành thường xuyên | Number of days | Tập trung vào thay đổi trong khoảng thời gian gần đây |
| Nhánh tính năng hoặc nhánh dài ngày cần so sánh với main | Reference branch | Đo phần khác biệt so với nhánh chuẩn |

Khi chọn baseline, cần trả lời:

1. Nhánh nào là nhánh chuẩn?
2. Ai có quyền thay đổi baseline?
3. Khi nào baseline được cập nhật?
4. Các nhánh release có dùng cùng quy tắc với main không?
5. Nếu nhánh tham chiếu bị đổi tên hoặc không tồn tại, công cụ xử lý ra sao?
6. Làm sao để reviewer biết báo cáo đang dùng baseline nào?

Baseline nên được quản lý như một phần cấu hình chất lượng. Thay đổi baseline có thể làm số lượng mã mới, metrics và phát hiện thay đổi dù không có dòng mã mới nào được sửa trong commit hiện tại.

## 10. Quy trình làm việc kết hợp PR analysis và branch analysis

Một luồng triển khai điển hình:

1. Lập trình viên tạo nhánh và thực hiện thay đổi.
2. Khi mở hoặc cập nhật PR, CI chạy build, test và phân tích PR so với nhánh đích.
3. Kết quả PR hiển thị các phát hiện và điều kiện Quality Gate trên phần thay đổi.
4. Tác giả sửa vấn đề, push commit mới và pipeline chạy lại.
5. Khi PR đạt điều kiện và được merge, nhánh đích nhận commit mới.
6. Branch analysis chạy trên nhánh đích theo New Code Period đã cấu hình.
7. Nhóm theo dõi metrics và phát hiện tích lũy trong kỳ; các vấn đề còn tồn tại được giao xử lý.
8. Khi phát hành hoặc đến mốc baseline, nhóm cập nhật phiên bản hoặc mốc theo chính sách.

~~~mermaid
flowchart TD
    A["Tạo nhánh và viết mã"] --> B["Mở / cập nhật Pull Request"]
    B --> C["PR analysis: diff so với target branch"]
    C --> D{"PR Quality Gate đạt?"}
    D -->|Chưa| E["Sửa mã và push commit"]
    E --> C
    D -->|Đạt| F["Review và merge"]
    F --> G["Branch analysis trên nhánh đích"]
    G --> H["Đánh giá New Code Period theo baseline"]
    H --> I["Theo dõi metrics và phát hiện tích lũy"]
    I --> J["Cải thiện / cập nhật baseline theo chính sách"]
~~~

Luồng này cho thấy PR analysis và branch analysis bổ sung cho nhau: PR hỗ trợ quyết định merge cho một thay đổi; branch analysis theo dõi trạng thái tích lũy trên nhánh.

## 11. Các lỗi thường gặp khi xác định mã mới

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Nghĩ PR diff và New Code Period là một | Đọc sai phạm vi hoặc giao nhầm trách nhiệm | Kiểm tra target branch của PR và baseline của nhánh |
| Chọn sai nhánh tham chiếu | Phạm vi mã mới quá rộng hoặc quá hẹp | Xác minh branch chính và cấu hình reference branch |
| Thay đổi baseline không ghi nhận | Metrics thay đổi bất ngờ giữa các lần phân tích | Quản lý quyền, lý do và lịch sử cập nhật baseline |
| Không cập nhật PR sau khi target branch thay đổi | Kết quả PR dựa trên mốc cũ | Đồng bộ nhánh và chạy lại phân tích theo chính sách repository |
| So sánh báo cáo thuộc commit khác nhau | Kết luận sai về chất lượng thay đổi | Kiểm tra SHA và thời điểm của mỗi lần chạy |
| Dùng overall metrics để kết luận về PR | Vấn đề mã cũ bị quy cho thay đổi mới | Đọc đúng scope của metric và report |
| Dữ liệu coverage thiếu | Gate có thể không phản ánh chất lượng test | Kiểm tra test job, báo cáo và đường dẫn import |
| Kỳ số ngày trôi qua nhưng không để ý | Một số thay đổi ra khỏi phạm vi new code | Ghi rõ thời gian và chính sách baseline khi đọc xu hướng |

## 12. Checklist review phạm vi mã mới

- [ ] Đã xác định đúng source branch và target branch của pull request.
- [ ] PR analysis được liên kết với đúng commit SHA và pull request ID.
- [ ] Hiểu phần diff nào được công cụ xem là mã mới hoặc mã thay đổi.
- [ ] Đã xác định New Code Definition của nhánh đang phân tích.
- [ ] Biết baseline là previous version, specific analysis, number of days hay reference branch.
- [ ] Hiểu New Code Period có thể chứa thay đổi từ nhiều commit hoặc pull request.
- [ ] Đã phân biệt scope của PR gate và branch gate.
- [ ] Metrics coverage, duplication và findings được đọc đúng phạm vi.
- [ ] Không quy lỗi tích lũy của nhánh cho PR mới nhất khi chưa có bằng chứng.
- [ ] Mọi thay đổi baseline đều có lý do, người chịu trách nhiệm và lịch sử.
- [ ] Khi kết quả bất thường, đã kiểm tra commit, target/reference branch, thời điểm và dữ liệu đầu vào.

## Kết luận

Mã thay đổi trong pull request được xác định từ diff giữa nhánh nguồn và nhánh đích, phục vụ review và quyết định merge cho một thay đổi cụ thể. Kỳ mã mới của một nhánh được xác định theo baseline hoặc khoảng thời gian cấu hình, có thể bao gồm thay đổi tích lũy từ nhiều commit và pull request.

Khi phân biệt rõ hai phạm vi, nhóm có thể đọc đúng báo cáo, đặt Quality Gate phù hợp và tránh quy trách nhiệm sai cho một pull request. PR analysis giúp ngăn vấn đề ngay tại nơi thay đổi được đề xuất; branch analysis giúp theo dõi chất lượng mã mới qua thời gian và hỗ trợ cải tiến liên tục dựa trên bằng chứng.

