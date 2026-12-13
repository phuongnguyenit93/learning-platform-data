# Phân biệt phép đo, chỉ số, xếp hạng và điều kiện cổng chất lượng

Trong kiểm tra chất lượng mã liên tục, một báo cáo có thể hiển thị hàng trăm con số và trạng thái: số lỗi, coverage, duplication, complexity, xếp hạng độ tin cậy, điểm bảo mật và kết quả quality gate. Những thông tin này có liên quan nhưng không cùng ý nghĩa. Nếu coi một con số là kết luận chất lượng, hoặc coi nhãn xếp hạng là bằng chứng đầy đủ, nhóm có thể đưa ra quyết định sai.

Để đọc báo cáo đúng cách, cần phân biệt bốn lớp thông tin. Phép đo ghi nhận một thuộc tính của mã theo cách xác định; chỉ số (metric) tổ chức một hoặc nhiều kết quả đo để trả lời câu hỏi cụ thể; xếp hạng (rating) quy đổi kết quả thành mức hoặc hạng theo một thang đánh giá; còn quality gate áp dụng các điều kiện đã thống nhất để đưa ra quyết định đạt hay không đạt. Một quy trình tốt giữ được mối liên hệ từ dữ liệu gốc đến quyết định cuối cùng, đồng thời cho biết phạm vi, cách tính và giới hạn của từng thông tin.

## Bốn khái niệm cần tách biệt

### Phép đo: quan sát và lượng hóa một thuộc tính

Phép đo là hoạt động xác định giá trị của một thuộc tính theo quy tắc và đơn vị nhất định. Trong ngữ cảnh chất lượng mã, nhóm có thể đếm số issue, đếm dòng mã thực thi được, xác định số dòng đã được test thực thi hoặc tính số nhánh điều khiển của một hàm.

Kết quả đo chỉ có ý nghĩa khi biết nó được tạo ra như thế nào. Ví dụ, con số 120 dòng được test thực thi cần đi cùng tổng số dòng thực thi được trong phạm vi đo. Con số 120 đứng riêng không cho biết coverage cao hay thấp. Tương tự, số đoạn mã trùng lặp cần đi cùng cách công cụ xác định đoạn trùng và tổng phạm vi đủ điều kiện.

Một phép đo trực tiếp có thể là số issue được tìm thấy hoặc số dòng được bao phủ. Một phép đo dẫn xuất có thể là tỷ lệ coverage hoặc tỷ lệ duplication được tính từ nhiều giá trị cơ sở. Cách phân loại và tên gọi giữa các tài liệu hoặc công cụ có thể khác nhau; điều quan trọng là ghi rõ dữ liệu đầu vào và quy tắc tính.

### Chỉ số: biến dữ liệu đo thành thông tin có thể diễn giải

Chỉ số là đại lượng được định nghĩa để mô tả một khía cạnh của phần mềm hoặc quy trình. Chỉ số có thể là một giá trị đếm, tỷ lệ, phân bố, xu hướng hoặc kết quả tổng hợp. Nó giúp nhóm trả lời một câu hỏi như: phần mã mới được test đến mức nào, mức độ trùng lặp có tăng không, hoặc độ phức tạp tập trung ở khu vực nào?

Một chỉ số tốt cần có định nghĩa, phạm vi, đơn vị, nguồn dữ liệu, cách tính và thời điểm đo. Ví dụ, “coverage mã mới” phải nói rõ mã mới được xác định từ mốc nào, đo line coverage hay branch coverage, và file nào nằm trong mẫu số. Nếu thiếu các thông tin đó, hai con số cùng tên có thể không thể so sánh.

Trong thực tế, một số công cụ dùng từ *measure* và *metric* gần như đồng nghĩa. Trong bài này, quy ước sử dụng là: phép đo nói về hoạt động hoặc dữ liệu quan sát; chỉ số nói về đại lượng đã được định nghĩa để theo dõi và diễn giải. Khi đọc tài liệu của một công cụ cụ thể, hãy ưu tiên định nghĩa của công cụ đó.

### Xếp hạng: quy đổi kết quả thành mức đánh giá

Xếp hạng là cách gán một mức, nhãn hoặc bậc cho kết quả theo thang quy ước. Ví dụ, một công cụ có thể dùng các mức A đến E để biểu thị trạng thái maintainability, reliability hoặc security. Một hệ thống khác có thể dùng mức thấp, trung bình, cao hoặc điểm số tổng hợp.

Xếp hạng giúp người đọc nhận biết nhanh tình trạng, nhưng nó làm mất một phần chi tiết của dữ liệu gốc. Hai module cùng nhận hạng B có thể có số issue, quy mô mã, xu hướng và loại rủi ro khác nhau. Một thay đổi nhỏ quanh ranh giới giữa hai mức cũng có thể khiến hạng đổi, dù giá trị thực chỉ thay đổi rất ít.

Thang xếp hạng thường phụ thuộc công cụ, phiên bản, loại vấn đề và ngưỡng cấu hình. Vì vậy, không nên mặc định hạng A của công cụ này tương đương hạng A của công cụ khác. Khi cần điều tra hoặc lập kế hoạch, hãy xem chỉ số và issue tạo nên xếp hạng đó.

### Quality gate: áp dụng chính sách để đưa ra quyết định

Quality gate là tập hợp điều kiện được cấu hình để đánh giá một lần phân tích có đáp ứng chuẩn chất lượng của nhóm hay không. Gate có thể xét trực tiếp metric, số issue theo mức độ nghiêm trọng, tỷ lệ coverage trên mã mới, duplication, rating hoặc các điều kiện khác mà công cụ hỗ trợ.

Gate trả lời câu hỏi vận hành: thay đổi này có đáp ứng điều kiện để tiếp tục quy trình, chẳng hạn được phép hợp nhất PR, hay cần được xem xét và sửa trước? Kết quả gate thường là đạt hoặc không đạt; một số hệ thống còn có trạng thái chờ, lỗi phân tích hoặc không đủ dữ liệu.

Quality gate không phải là một phép đo và cũng không phải tên khác của rating. Nó là chính sách được áp dụng lên dữ liệu. Gate có thể dùng rating làm một điều kiện, nhưng cũng có thể kiểm tra trực tiếp coverage hoặc số lỗi mới. Một gate đạt chỉ cho biết những điều kiện đã cấu hình được thỏa mãn trên phạm vi mà công cụ đã phân tích.

## Mối quan hệ giữa bốn lớp thông tin

Có thể hình dung quá trình từ quan sát đến quyết định theo chuỗi sau:

```mermaid
flowchart TD
    A[Source, bytecode, test report và cấu hình] --> B[Phép đo]
    B --> C[Chỉ số có định nghĩa và phạm vi]
    C --> D[Xếp hạng theo thang đánh giá]
    C --> E[Quality gate kiểm tra điều kiện]
    D --> E
    E --> F{Gate đạt?}
    F -->|Có| G[Tiếp tục theo chính sách dự án]
    F -->|Không| H[Điều tra và xử lý điều kiện chưa đạt]
```

Không phải hệ thống nào cũng tạo rating trước gate hoặc dùng rating làm đầu vào. Sơ đồ thể hiện quan hệ khái niệm: dữ liệu đo được tổng hợp thành chỉ số; rating và gate có thể sử dụng dữ liệu đó theo hai mục đích khác nhau. Rating tóm tắt mức đánh giá, còn gate thực thi chính sách của dự án.

| Khái niệm | Câu hỏi chính | Ví dụ | Cách sử dụng |
|---|---|---|---|
| Phép đo | Đã quan sát hoặc đếm được điều gì? | 84 dòng được test thực thi; 12 issue mới | Kiểm tra dữ liệu gốc, log và phạm vi |
| Chỉ số | Đại lượng này mô tả khía cạnh nào? | Coverage 84%; duplication 3,1%; complexity theo hàm | Theo dõi, phân tích và so sánh có kiểm soát |
| Xếp hạng | Kết quả nằm ở mức nào theo thang đã định nghĩa? | Maintainability rating B | Tóm tắt nhanh và định hướng điều tra |
| Quality gate | Có đáp ứng chính sách đã thống nhất không? | Coverage mã mới đạt ngưỡng và không có issue blocker mới | Quyết định trạng thái PR hoặc pipeline |

## Đọc các chỉ số chất lượng mã thường gặp

Các chỉ số coverage, duplication và complexity thường được dùng trong quy trình kiểm tra liên tục. Mỗi chỉ số phản ánh một khía cạnh khác nhau, vì vậy không nên gộp chúng thành một nhận định duy nhất.

### Coverage: mức thực thi mã qua kiểm thử

Coverage cho biết phần mã đủ điều kiện nào đã được thực thi trong các lần chạy test được đo. Một cách tính line coverage phổ biến là:

\[
\text{Line coverage} = \frac{\text{Số dòng thực thi được đã được bao phủ}}{\text{Tổng số dòng thực thi được trong phạm vi}} \times 100\%
\]

Ví dụ, nếu có 800 dòng thực thi được và test đã bao phủ 640 dòng, line coverage là 80%. Con số này không cho biết các assertion có kiểm tra kết quả đúng hay không, test có bao gồm trường hợp biên hay không, hoặc các nhánh quan trọng có được thực thi hay không.

Branch coverage đo tỷ lệ nhánh điều khiển đã được thực thi theo định nghĩa của công cụ. Một dự án có line coverage cao vẫn có thể có branch coverage thấp nếu các điều kiện chỉ được chạy theo một hướng. Khi đặt mục tiêu, cần nói rõ đang xét loại coverage nào.

Coverage cũng phụ thuộc mẫu số. Nếu loại trừ nhiều file khỏi phạm vi, tỷ lệ có thể tăng dù không có test mới. Vì vậy, cần xem coverage cùng danh sách file, số dòng đủ điều kiện và thay đổi cấu hình.

### Duplication: mức độ lặp lại của mã

Duplication phản ánh phần mã được công cụ nhận diện là lặp lại. Tùy công cụ, hệ thống có thể so sánh token, khối lệnh, số dòng liên tiếp hoặc quy tắc riêng theo ngôn ngữ. Một tỷ lệ duplication minh họa có thể được diễn đạt như sau:

\[
\text{Duplication ratio} = \frac{\text{Số dòng được tính là trùng lặp}}{\text{Tổng số dòng đủ điều kiện}} \times 100\%
\]

Đây là cách mô tả khái quát; công cụ có thể dùng mẫu số và thuật toán khác. Khi đọc báo cáo, hãy xem định nghĩa metric của sản phẩm đang dùng.

Duplication cao có thể khiến nhóm phải sửa cùng một logic ở nhiều nơi và làm tăng nguy cơ các bản sao lệch nhau. Tuy nhiên, không phải mọi đoạn giống nhau đều nên được hợp nhất. Một số cấu trúc lặp có chủ đích giúp mã rõ ràng hoặc tránh tạo abstraction không phù hợp. Chỉ số nên giúp tìm khu vực đáng xem xét, không tự động quyết định refactor.

### Complexity: độ phức tạp của cấu trúc mã

Complexity thường đo số đường đi hoặc mức độ phân nhánh trong cấu trúc điều khiển. Cyclomatic complexity là một cách đo phổ biến, nhưng công cụ có thể báo complexity ở cấp hàm, lớp, file hoặc toàn dự án theo những cách khác nhau.

Một hàm có nhiều nhánh điều kiện, vòng lặp và điểm quyết định thường khó hiểu, khó kiểm thử và khó thay đổi hơn. Tuy vậy, tổng complexity của dự án không cho biết vấn đề tập trung ở đâu. Nhóm nên xem phân bố theo hàm hoặc module, các hàm vượt ngưỡng và bối cảnh nghiệp vụ trước khi quyết định tách hàm hay thay đổi thiết kế.

Complexity không trực tiếp đo chất lượng thiết kế, hiệu năng hoặc số lượng lỗi. Một hàm có complexity thấp vẫn có thể sai; một thuật toán phức tạp có thể là cần thiết cho bài toán. Metric là tín hiệu để điều tra, không phải kết luận tự động.

### Issue và mức độ nghiêm trọng

Số issue cho biết lượng vấn đề mà các rule phát hiện trong phạm vi phân tích. Cần xem thêm loại issue, severity, trạng thái mới/cũ, vị trí và độ tin cậy. Mười issue nhỏ không nhất thiết có rủi ro cao hơn một lỗ hổng nghiêm trọng có thể khai thác.

Nhóm nên phân biệt issue mới phát sinh từ thay đổi hiện tại với issue đã tồn tại trong mã cũ. Điều này giúp quality gate bảo vệ mã mới mà không khiến toàn bộ dự án bị chi phối bởi nợ chất lượng lịch sử.

## Xếp hạng giúp đọc nhanh nhưng không thay thế dữ liệu

Một hệ thống xếp hạng có thể tổng hợp issue hoặc metric thành nhãn A, B, C, D, E. Nhãn này giúp dashboard dễ đọc và hỗ trợ ưu tiên ban đầu. Tuy nhiên, khi cần quyết định sửa gì, nhóm phải quay lại dữ liệu chi tiết.

Ví dụ, hai module đều có maintainability rating B. Module thứ nhất có một số code smell nhỏ trong mã cũ và đang cải thiện. Module thứ hai vừa phát sinh một nhóm issue mới trong hàm xử lý thanh toán. Cùng một rating không có nghĩa hai module có cùng mức ưu tiên hoặc cùng nguyên nhân.

Khi diễn giải rating, cần kiểm tra:

- Thang xếp hạng và ngưỡng do công cụ hoặc dự án định nghĩa.
- Loại vấn đề được dùng để tạo rating: reliability, security, maintainability hay tiêu chí khác.
- Phạm vi tính rating: toàn bộ mã, mã mới, một module hay một nhánh.
- Thời điểm và phiên bản phân tích tạo ra rating.
- Các issue hoặc metric cụ thể khiến rating thay đổi.

Rating có thể đổi do ngưỡng, rule hoặc cách phân loại được cập nhật, ngay cả khi mã không thay đổi. Khi so sánh theo thời gian, cần ghi nhận các thay đổi về công cụ và cấu hình.

## Quality gate là chính sách có thể thực thi

Một quality gate tốt chuyển mục tiêu chất lượng thành các điều kiện rõ ràng, đo được và có thể giải thích. Ví dụ minh họa cho mã mới:

| Điều kiện | Ngưỡng giả định | Ý nghĩa |
|---|---:|---|
| Issue blocker mới | 0 | Không thêm vấn đề thuộc mức chặn theo chính sách |
| Coverage trên mã mới | Ít nhất 80% | Mã mới cần có mức kiểm thử tối thiểu đã thống nhất |
| Duplication trên mã mới | Không quá 3% | Hạn chế thêm mã lặp lại |
| Maintainability rating | A hoặc B | Dùng rating làm tín hiệu bổ sung theo thang của công cụ |

Các ngưỡng trên chỉ là ví dụ để giải thích cách gate hoạt động, không phải chuẩn chung cho mọi dự án. Nhóm cần chọn mục tiêu dựa trên ngôn ngữ, rủi ro, kiến trúc, khả năng đo và mức trưởng thành hiện tại.

Nếu gate dùng logic tất cả điều kiện phải đạt, chỉ cần một điều kiện không thỏa là gate không đạt. Ví dụ, PR có coverage 91% nhưng phát sinh một issue blocker mới; gate vẫn không đạt nếu chính sách yêu cầu không có blocker mới. Ngược lại, gate đạt không có nghĩa mã hoàn toàn không có lỗi: có thể còn issue cũ, rủi ro ngoài phạm vi rule hoặc hành vi chưa được test.

### Gate nên ưu tiên mã mới

Trong dự án lâu năm, mã cũ có thể chứa nhiều issue và coverage thấp. Nếu gate áp dụng ngay các ngưỡng chặt cho toàn bộ mã, nhóm có thể bị chặn bởi vấn đề không liên quan đến PR hiện tại.

Một cách triển khai là xác định baseline cho mã hiện có và đặt gate cho mã mới hoặc phần thay đổi. Nhóm không làm tăng nợ chất lượng mới, đồng thời có kế hoạch xử lý nợ cũ theo mức rủi ro. Cần quản lý baseline cẩn thận: thay đổi mốc so sánh hoặc phạm vi có thể làm kết quả mã mới biến động.

### Gate phải xử lý trạng thái thiếu dữ liệu

Nếu scanner không chạy, bytecode không có, coverage report thiếu hoặc module bị bỏ qua, hệ thống không có đủ bằng chứng để kết luận chất lượng. Cần phân biệt trạng thái phân tích lỗi hoặc thiếu dữ liệu với trạng thái phân tích hoàn tất nhưng không đạt gate.

Chính sách CI nên xác định cách xử lý từng trạng thái. Với bước kiểm tra bắt buộc, một lần chạy không đầy đủ thường cần được sửa hoặc chạy lại trước khi PR được coi là đã kiểm tra. Không nên chuyển thiếu dữ liệu thành đạt chỉ để pipeline có màu xanh.

## Ví dụ: cùng một báo cáo, bốn cách diễn giải

Giả sử một PR bổ sung chức năng tính phí. Sau phân tích, hệ thống ghi nhận:

- 84% line coverage trên mã mới.
- 2,4% duplication trên mã mới.
- Hàm `calculateFee` có cyclomatic complexity bằng 14.
- Một issue blocker mới liên quan đến xử lý dữ liệu đầu vào.
- Maintainability rating của module là B.
- Quality gate không đạt vì có blocker mới.

Các thông tin này trả lời những câu hỏi khác nhau. Coverage là chỉ số về mức thực thi mã qua test; duplication mô tả mã lặp theo thuật toán của công cụ; complexity chỉ ra hàm có nhiều nhánh cần xem xét; issue blocker là cảnh báo cụ thể; rating B tóm tắt một khía cạnh chất lượng theo thang của công cụ; gate không đạt là quyết định theo chính sách vì blocker mới xuất hiện.

Nhóm không nên kết luận rằng PR tốt vì coverage 84% hoặc rating B. Cần điều tra blocker, kiểm tra test có bao phủ các nhánh quan trọng, xem hàm complexity cao có khó hiểu hay không và xác định duplication có tạo chi phí bảo trì đáng kể không. Sau khi sửa, pipeline chạy lại trên commit mới để xác nhận từng điều kiện.

## Thiết kế chỉ số có thể so sánh và hành động

Một metric chỉ hữu ích lâu dài khi nhóm đo nhất quán và biết phải làm gì khi metric thay đổi. Trước khi đưa metric vào dashboard hoặc gate, hãy xác định các thành phần sau:

| Thành phần định nghĩa | Câu hỏi cần làm rõ |
|---|---|
| Mục tiêu | Metric hỗ trợ quyết định nào: phát hiện suy giảm, ưu tiên sửa hay chặn hợp nhất? |
| Đối tượng | Đo toàn dự án, module, nhánh, PR hay mã mới? |
| Phạm vi | File nào được tính và file nào bị loại? |
| Đơn vị | Đếm issue, dòng, phần trăm, điểm complexity hay thời gian? |
| Phương pháp | Công cụ và thuật toán nào tạo giá trị? |
| Nguồn dữ liệu | Source, bytecode, test report, coverage report hay SCM? |
| Tần suất | Đo theo mỗi commit, PR, nhánh chính hay theo lịch? |
| Ngưỡng | Mức nào cần cảnh báo, cần hành động hoặc làm gate không đạt? |
| Chủ sở hữu | Ai điều tra và cập nhật metric hoặc chính sách khi bối cảnh đổi? |

Khi so sánh metric theo thời gian, phải giữ ổn định phạm vi, cấu hình rule, phiên bản công cụ và phương pháp tính. Nếu một trong các yếu tố thay đổi, hãy ghi nhận mốc thay đổi và cân nhắc tạo baseline mới.

## Những cách dùng metric dễ dẫn đến quyết định sai

- **Tối ưu một con số riêng lẻ:** tăng coverage bằng test hời hợt hoặc giảm duplication bằng cách tạo abstraction khó hiểu có thể làm mã kém hơn.
- **So sánh khác phạm vi:** so coverage toàn dự án với coverage mã mới hoặc so duplication giữa hai module có chính sách loại trừ khác nhau.
- **Nhầm rating với dữ liệu chi tiết:** cùng một hạng có thể che các loại rủi ro và xu hướng khác nhau.
- **Coi gate đạt là bảo đảm tuyệt đối:** gate chỉ xét điều kiện được cấu hình và dữ liệu mà analyzer thực sự nhận được.
- **Đặt ngưỡng không có cơ sở:** gate quá lỏng không bảo vệ chất lượng; gate quá chặt có thể tạo nhiều ngoại lệ và khiến nhóm bỏ qua kết quả.
- **Bỏ qua thay đổi cấu hình:** rule, baseline hoặc phạm vi đổi khiến metric không còn so sánh trực tiếp được.
- **Đếm issue mà không triage:** số lượng không phản ánh đầy đủ mức nghiêm trọng, khả năng khai thác hoặc tác động nghiệp vụ.
- **Dùng metric để đánh giá cá nhân:** số issue hoặc complexity chịu ảnh hưởng của quy mô, độ khó và ngữ cảnh; dùng chúng làm bảng xếp hạng lập trình viên có thể khuyến khích hành vi tối ưu sai.
- **Không phân biệt thiếu dữ liệu với đạt:** pipeline xanh nhưng thiếu bytecode hoặc report không phải bằng chứng đầy đủ.

Metric nên hỗ trợ cuộc trao đổi về rủi ro và cải tiến, không trở thành mục tiêu hình thức tách khỏi chất lượng thực tế.

## Cách xây dựng bộ chỉ số và quality gate theo từng bước

1. **Bắt đầu từ mục tiêu:** xác định nhóm muốn bảo vệ mã mới, giảm lỗi, tăng khả năng kiểm thử hay kiểm soát rủi ro bảo mật.
2. **Chọn metric phù hợp:** mỗi mục tiêu cần một hoặc vài metric có định nghĩa rõ. Không thêm chỉ số chỉ vì công cụ có sẵn.
3. **Xác minh nguồn dữ liệu:** kiểm tra source, bytecode, classpath, test report, coverage report và phạm vi phân tích.
4. **Đo baseline:** ghi nhận trạng thái hiện tại, cấu hình và thời điểm đo. Phân biệt mã mới với mã cũ.
5. **Theo dõi trước khi chặn:** quan sát kết quả qua các PR để biết phân bố, sai lệch và tác động của ngưỡng dự kiến.
6. **Thiết lập gate:** chọn điều kiện có thể giải thích, ưu tiên vấn đề rủi ro cao và metric có dữ liệu tin cậy.
7. **Quy định cách xử lý:** xác định người nhận cảnh báo, quy trình sửa, xác minh, ngoại lệ và trường hợp thiếu dữ liệu.
8. **Rà soát định kỳ:** xem gate có còn phù hợp, metric có bị tối ưu hình thức và cấu hình có làm thay đổi khả năng so sánh không.

## Checklist đọc một báo cáo chất lượng mã

- [ ] Biết commit, nhánh và thời điểm mà báo cáo đại diện.
- [ ] Biết phạm vi file/module được phân tích và các ngoại lệ đang áp dụng.
- [ ] Phân biệt số liệu đo gốc với metric đã tính.
- [ ] Hiểu đơn vị, mẫu số, cách tính và giới hạn của metric.
- [ ] Biết rating dựa trên loại vấn đề và thang đánh giá nào.
- [ ] Đọc các issue chi tiết thay vì chỉ dựa vào rating tổng hợp.
- [ ] Hiểu từng điều kiện quality gate và lý do đạt/không đạt.
- [ ] Xác minh scanner có đủ bytecode, dependency và report cần thiết.
- [ ] Phân biệt mã mới với mã cũ và kiểm tra baseline.
- [ ] Có người phụ trách và hành động tiếp theo cho điều kiện chưa đạt.

## Kết luận

Phép đo cung cấp dữ liệu quan sát; chỉ số tổ chức dữ liệu thành đại lượng có định nghĩa để theo dõi; xếp hạng tóm tắt kết quả theo một thang đánh giá; quality gate áp dụng chính sách để quyết định một thay đổi có đáp ứng tiêu chí chất lượng hay không. Coverage, duplication, complexity và issue counts chỉ có ý nghĩa khi đi cùng phạm vi, cách tính và nguồn dữ liệu rõ ràng. Khi nhóm giữ được mối liên hệ từ dữ liệu gốc đến metric, rating và gate, báo cáo chất lượng trở thành bằng chứng để ưu tiên sửa lỗi và cải tiến liên tục thay vì chỉ là tập hợp con số hoặc nhãn trạng thái.
