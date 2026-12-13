# Phát hiện, chỉ số, quy tắc, báo cáo và cổng chất lượng trong cùng mô hình

Trong module **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, mục tiêu là tích hợp đánh giá chất lượng mã vào commit, pull request (PR) và CI. Để làm được điều đó, nhóm cần hiểu các thành phần rule, quality profile, quality gate và các chỉ số coverage, duplication, complexity như những phần liên kết của một quy trình. Quy trình này giúp phát hiện vấn đề sớm, phân loại cảnh báo, theo dõi chất lượng phần mã mới và chọn cải tiến dựa trên bằng chứng.

Một lần phân tích mã thường tạo ra hai loại kết quả bổ sung cho nhau:

- **Kết quả định tính:** các vấn đề cụ thể được phát hiện tại một vị trí trong mã, kèm quy tắc, mức độ ảnh hưởng và hướng xử lý.
- **Kết quả định lượng:** các chỉ số mô tả độ bao phủ kiểm thử, mức trùng lặp, độ phức tạp và những thuộc tính chất lượng khác.

Báo cáo tập hợp hai loại kết quả này để người phát triển và người review hiểu tình trạng mã. Quality gate áp dụng chính sách của nhóm lên kết quả phân tích để đưa ra trạng thái đạt hoặc không đạt.

## 1. Vì sao cần đặt các thành phần trong cùng một mô hình?

Một công cụ phân tích tĩnh có thể tìm ra một đoạn mã đáng ngờ, nhưng phát hiện riêng lẻ chưa đủ để quyết định PR có thể được hợp nhất hay không. Nhóm còn cần biết quy tắc nào đã phát hiện vấn đề, quy tắc đó có được bật cho dự án hay không, vấn đề nghiêm trọng đến mức nào, các chỉ số của phần mã mới đang thay đổi ra sao và chính sách chất lượng yêu cầu điều gì.

Ví dụ, một PR bổ sung nhánh xử lý hoàn tiền có thể đồng thời:

- Vi phạm rule vì bắt ngoại lệ quá rộng và bỏ qua trường hợp lỗi.
- Làm tăng complexity do thêm nhiều nhánh điều kiện lồng nhau.
- Có coverage thấp vì chưa có kiểm thử cho một số nhánh mới.
- Làm tăng duplication vì sao chép logic kiểm tra dữ liệu từ một luồng khác.

Nếu chỉ nhìn một con số coverage, reviewer có thể bỏ qua lỗi xử lý ngoại lệ. Nếu chỉ đọc danh sách issue, reviewer có thể không nhận ra xu hướng trùng lặp đang tăng. Nếu chỉ xem trạng thái quality gate, nhóm biết PR đạt hay không đạt nhưng chưa biết nguyên nhân. Vì vậy, cần đọc phát hiện, chỉ số, báo cáo và gate cùng nhau.

Mô hình này trả lời bốn câu hỏi khác nhau:

1. **Điều gì cần được kiểm tra?** Rule mô tả điều kiện hoặc mẫu mã cần phát hiện.
2. **Những kiểm tra nào được áp dụng cho dự án?** Quality profile tập hợp các rule đang hoạt động và cấu hình liên quan.
3. **Chất lượng mã đang thể hiện như thế nào?** Các chỉ số và báo cáo mô tả vấn đề cụ thể cùng xu hướng chất lượng.
4. **Kết quả có đáp ứng chính sách của nhóm không?** Quality gate đánh giá các điều kiện đã định nghĩa và trả về trạng thái.

Không nên coi bốn khái niệm này là những tên gọi khác nhau cho cùng một chức năng. Chúng giải quyết các bước khác nhau trong quy trình.

## 2. Các thành phần và mối quan hệ

| Thành phần | Vai trò | Câu hỏi nó trả lời |
|---|---|---|
| Rule (quy tắc) | Mô tả một mẫu hoặc điều kiện cần kiểm tra trong mã | Có dấu hiệu lỗi hay cách viết không phù hợp nào ở đây? |
| Quality profile | Chọn và cấu hình các rule áp dụng cho một ngôn ngữ hoặc phạm vi dự án | Dự án đang kiểm tra theo bộ quy tắc nào? |
| Issue/finding (phát hiện) | Kết quả cụ thể khi một rule nhận diện vấn đề | Vấn đề nằm ở đâu và cần xử lý gì? |
| Metric (chỉ số) | Đo một thuộc tính hoặc xu hướng của mã | Chất lượng đang thay đổi theo hướng nào? |
| Report (báo cáo) | Tập hợp issue, metric, trạng thái và thông tin phân tích | Reviewer cần biết những gì để ra quyết định? |
| Quality gate | Đánh giá kết quả theo các điều kiện chất lượng | Phân tích có đạt chính sách để tiếp tục quy trình không? |
| CI/PR integration | Chạy phân tích và chuyển kết quả đến nơi ra quyết định | Kết quả có được kiểm tra nhất quán trước khi hợp nhất không? |

Luồng quan hệ điển hình:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["CI chạy build, test và tạo báo cáo coverage"]
    B --> C["Scanner thu thập mã và dữ liệu kiểm thử"]
    C --> D["Analyzer áp dụng Quality Profile"]
    D --> E["Rules phát hiện issue"]
    C --> F["Tính toán hoặc nhập các metric"]
    E --> G["Analysis Report"]
    F --> G
    G --> H["Quality Gate đánh giá điều kiện"]
    H --> I{"Gate status"}
    I -->|Passed| J["Tiếp tục review / merge theo chính sách"]
    I -->|Failed| K["Phân loại, sửa lỗi và phân tích lại"]
    K --> C
~~~

Tên gọi và cách triển khai có thể khác nhau giữa các nền tảng, nhưng trách nhiệm của từng thành phần trong mô hình vẫn tương tự.

## 3. Rule và Quality Profile: xác định điều gì được kiểm tra

### 3.1. Rule là gì?

Rule là một quy tắc kiểm tra mã nguồn. Rule có thể nhận diện một cấu trúc thường gây lỗi, một cách sử dụng API không an toàn, một mẫu làm giảm khả năng bảo trì hoặc một điều kiện bảo mật cần xem xét.

Một rule thường có các thông tin:

- **Định danh và tên:** giúp tra cứu và tham chiếu nhất quán.
- **Phạm vi áp dụng:** ngôn ngữ, loại tệp hoặc cấu trúc mã có thể được kiểm tra.
- **Điều kiện phát hiện:** mẫu mã hoặc điều kiện khiến rule tạo ra kết quả.
- **Loại vấn đề:** chẳng hạn bug, vulnerability hoặc code smell.
- **Mức độ ảnh hưởng:** giúp sắp xếp thứ tự xử lý.
- **Giải thích và hướng khắc phục:** cho biết vì sao mẫu mã có vấn đề và cách cải thiện.

Ví dụ về các rule thường gặp:

| Ví dụ rule | Dấu hiệu được phát hiện | Rủi ro có thể gặp |
|---|---|---|
| Không sử dụng biến đã khai báo | Biến không được đọc hoặc không có tác dụng | Mã thừa, khó hiểu |
| Không bắt ngoại lệ quá rộng rồi bỏ qua | Khối xử lý ngoại lệ nuốt lỗi mà không ghi nhận hoặc xử lý phù hợp | Lỗi bị che giấu, hành vi khó dự đoán |
| Tránh truy vấn SQL bằng cách ghép chuỗi dữ liệu đầu vào | Giá trị đầu vào được ghép trực tiếp vào câu truy vấn | Nguy cơ SQL injection |
| Giới hạn độ phức tạp của hàm | Hàm có quá nhiều nhánh hoặc cấu trúc điều khiển khó theo dõi | Khó kiểm thử và bảo trì |

Rule chỉ phát hiện theo điều kiện đã định nghĩa. Một kết quả phân tích cần được xem xét trong ngữ cảnh thực tế: có thể là lỗi thật, cảnh báo cần điều tra hoặc trường hợp ngoại lệ hợp lệ. Không nên mặc định mọi cảnh báo đều có mức rủi ro như nhau.

### 3.2. Quality Profile là gì?

Quality profile là bộ rule được chọn để áp dụng cho một ngôn ngữ hoặc phạm vi mã. Một dự án có thể sử dụng profile khác nhau cho Java, TypeScript, Python hoặc các ngôn ngữ khác. Profile thường cho phép nhóm bật/tắt rule và cấu hình tham số theo khả năng của nền tảng.

Ví dụ, một profile cho mã backend có thể ưu tiên:

- Các rule phát hiện lỗi logic và xử lý ngoại lệ.
- Các rule liên quan đến truy cập dữ liệu và bảo mật.
- Các rule kiểm soát độ phức tạp và khả năng bảo trì.
- Các rule về quy ước mã để giữ cách viết nhất quán.

Profile cần phù hợp với công nghệ, mức độ rủi ro và năng lực xử lý của nhóm. Bật quá nhiều rule mà không có người phân loại kết quả sẽ tạo ra nhiễu. Bật quá ít rule có thể khiến những vấn đề quan trọng không được phát hiện.

Khi điều chỉnh profile, nên ghi lại lý do thay đổi, phạm vi ảnh hưởng và người chịu trách nhiệm. Nếu tắt một rule vì kết quả không phù hợp với dự án, hãy ghi nhận quyết định để nhóm có thể xem xét lại khi kiến trúc hoặc yêu cầu thay đổi.

### 3.3. Phân loại phát hiện

Các nền tảng có thể dùng tên gọi và thang mức độ khác nhau. Một cách phân loại phổ biến gồm:

- **Bug:** dấu hiệu có thể làm chương trình hoạt động sai, gây kết quả không mong muốn hoặc phát sinh lỗi khi chạy.
- **Vulnerability:** điểm yếu có khả năng bị khai thác và ảnh hưởng đến bảo mật.
- **Code smell:** cách tổ chức hoặc viết mã làm tăng chi phí đọc hiểu, thay đổi và bảo trì, dù chưa chắc gây lỗi khi chạy.
- **Security hotspot:** đoạn mã liên quan đến bảo mật cần con người đánh giá để xác định có thực sự tạo ra rủi ro hay không. Hotspot không đồng nghĩa với một vulnerability đã được xác nhận.

Loại vấn đề và mức độ nghiêm trọng là hai khía cạnh khác nhau. Loại vấn đề cho biết bản chất của phát hiện; mức độ nghiêm trọng cho biết tác động hoặc mức ưu tiên xử lý. Ví dụ, một code smell có thể ít khẩn cấp hơn một vulnerability có khả năng bị khai thác, nhưng code smell xuất hiện trong một hàm quan trọng vẫn có thể cần ưu tiên refactor.

Khi triage, nhóm nên xác minh tính đúng đắn của cảnh báo, đánh giá tác động, xác định chủ sở hữu và thống nhất hành động. Nếu nền tảng hỗ trợ đánh dấu false positive hoặc chấp nhận rủi ro, cần dùng đúng quy trình, nêu lý do và lưu dấu vết. Không nên âm thầm bỏ qua cảnh báo chỉ để làm cho báo cáo sạch hơn.

## 4. Các chỉ số quan trọng: Coverage, Duplication và Complexity

Chỉ số giúp nhóm nhìn thấy xu hướng và so sánh kết quả giữa các lần phân tích. Mỗi chỉ số phản ánh một khía cạnh riêng; không chỉ số đơn lẻ nào chứng minh toàn bộ mã là tốt.

### 4.1. Coverage — độ bao phủ kiểm thử

Coverage cho biết phần mã được thực thi trong quá trình chạy kiểm thử. Tùy công cụ và cấu hình, coverage có thể được đo theo dòng lệnh, câu lệnh, nhánh hoặc điều kiện.

Công thức minh họa cho line coverage:

\[
\text{Line Coverage} =
\frac{\text{Số dòng có thể thực thi đã được chạy}}
{\text{Tổng số dòng có thể thực thi}}
\times 100\%
\]

Ví dụ: nếu có 200 dòng có thể thực thi và kiểm thử đã chạy qua 170 dòng, line coverage là 85%.

Coverage cao cho biết nhiều phần mã đã được thực thi, nhưng không chứng minh kiểm thử đã xác minh đúng hành vi. Một test có thể chạy qua dòng mã mà không kiểm tra kết quả mong đợi. Vì vậy, nhóm cần xem cả chất lượng assertion, trường hợp biên, nhánh lỗi và tính độc lập của kiểm thử.

Branch coverage bổ sung góc nhìn về các nhánh điều kiện. Một hàm có thể đạt line coverage cao nhưng vẫn chưa kiểm tra đủ cả nhánh đúng và nhánh sai của điều kiện. Với logic nghiệp vụ quan trọng, kiểm thử nhánh và trường hợp biên thường có giá trị lớn.

Khi tích hợp coverage vào CI, cần bảo đảm bước test thực sự tạo báo cáo và scanner đọc được đúng đường dẫn, định dạng. Nếu pipeline không xuất hoặc không nhập được báo cáo coverage, số liệu hiển thị có thể trống hoặc không phản ánh lần chạy hiện tại. Không nên diễn giải dữ liệu thiếu thành coverage bằng 0 hoặc mặc định rằng mã đã được kiểm thử.

### 4.2. Duplication — mức độ trùng lặp mã

Duplication phản ánh các đoạn mã giống hoặc gần giống nhau theo cách nhận diện của công cụ. Tùy nền tảng, công cụ có thể dựa vào dòng lệnh, token hoặc cấu trúc mã để tìm các khối trùng lặp.

Một cách biểu diễn phổ biến là tỷ lệ dòng bị trùng:

\[
\text{Duplication Density} =
\frac{\text{Số dòng được tính là trùng lặp}}
{\text{Tổng số dòng được phân tích}}
\times 100\%
\]

Trùng lặp có thể làm tăng chi phí bảo trì. Khi cùng một quy tắc nghiệp vụ xuất hiện ở nhiều nơi, một thay đổi có thể phải cập nhật nhiều bản sao. Nếu bỏ sót một nơi, các luồng xử lý có thể không còn nhất quán.

Tuy nhiên, không phải đoạn mã giống nhau nào cũng nên được gom thành một hàm dùng chung. Việc trừu tượng hóa quá sớm có thể tạo ra phụ thuộc không cần thiết hoặc một hàm tổng quát khó hiểu. Khi xem một cảnh báo duplication, hãy xác định:

- Các đoạn mã có cùng ý nghĩa nghiệp vụ hay chỉ tình cờ có cấu trúc giống nhau?
- Chúng có khả năng thay đổi cùng nhau không?
- Có thể tạo một hàm hoặc thành phần dùng chung với tên gọi rõ nghĩa không?
- Việc tái sử dụng có làm tăng coupling hoặc khiến luồng xử lý khó đọc hơn không?

Mục tiêu là giảm sự lặp lại có hại và giữ cho logic có một nơi chịu trách nhiệm rõ ràng.

### 4.3. Complexity — độ phức tạp

Complexity mô tả mức độ phức tạp của cấu trúc điều khiển trong mã. Một chỉ số thường gặp là cyclomatic complexity, ước lượng số đường đi độc lập trong luồng điều khiển. Số nhánh điều kiện, vòng lặp và cấu trúc rẽ nhánh có thể làm chỉ số này tăng.

Độ phức tạp cao thường kéo theo nhiều trường hợp cần kiểm thử và khiến người đọc khó nắm được hành vi của hàm. Ví dụ, một hàm chứa nhiều điều kiện lồng nhau, nhiều nhánh xử lý lỗi và nhiều trường hợp đặc biệt có thể khó sửa mà không gây hồi quy.

Một số công cụ còn cung cấp cognitive complexity, tập trung vào mức độ khó hiểu khi con người đọc luồng điều khiển. Cyclomatic complexity và cognitive complexity có cách tính khác nhau; không nên so sánh trực tiếp giá trị của hai chỉ số như thể chúng cùng một thang đo.

Khi complexity tăng, nhóm có thể:

- Tách các bước có trách nhiệm riêng thành hàm nhỏ với tên mô tả ý nghĩa.
- Thay các điều kiện lồng nhau bằng guard clause khi giúp luồng chính rõ hơn.
- Dùng cấu trúc dữ liệu hoặc chiến lược phù hợp để giảm nhiều nhánh lặp lại.
- Bổ sung kiểm thử cho các đường đi quan trọng trước và sau refactor.

Không nên chỉ tách hàm để hạ con số. Một hàm quá nhỏ, tên không rõ nghĩa hoặc việc truyền quá nhiều tham số có thể làm mã khó hiểu hơn. Cần đọc cấu trúc và trách nhiệm của mã cùng với chỉ số.

### 4.4. Đọc các chỉ số cùng nhau

| Chỉ số | Điều nó cho biết | Điều nó không chứng minh |
|---|---|---|
| Coverage | Mức độ mã được chạy bởi bộ kiểm thử | Test đã kiểm tra đúng kết quả hoặc bao phủ mọi tình huống |
| Duplication | Mức lặp lại của các khối mã theo cách đo của công cụ | Mọi đoạn giống nhau đều cần được trừu tượng hóa |
| Complexity | Mức độ rẽ nhánh hoặc khó theo dõi của cấu trúc mã | Hàm có complexity thấp chắc chắn dễ hiểu hoặc không có lỗi |

Hãy xem chỉ số như tín hiệu để điều tra và cải thiện. Chẳng hạn, coverage giảm cùng lúc complexity tăng có thể cho thấy nhóm vừa thêm logic nhiều nhánh nhưng chưa bổ sung kiểm thử tương ứng. Duplication tăng ở một luồng nghiệp vụ có thể là dấu hiệu logic đang được sao chép thay vì chia sẻ có chủ đích.

## 5. Báo cáo chất lượng: biến kết quả phân tích thành thông tin có thể hành động

Báo cáo chất lượng nên giúp người đọc trả lời nhanh: PR đã thay đổi điều gì, vấn đề nào mới xuất hiện, vấn đề nào quan trọng, chỉ số nào thay đổi và bước tiếp theo là gì.

Một báo cáo hữu ích thường có các nhóm thông tin sau:

1. **Thông tin lần phân tích:** dự án, nhánh, commit hoặc PR, thời điểm chạy và phiên bản cấu hình liên quan.
2. **Trạng thái tổng thể:** kết quả phân tích và trạng thái quality gate.
3. **Phát hiện:** rule, vị trí trong tệp, loại vấn đề, mức độ, mô tả và hướng xử lý.
4. **Chỉ số:** coverage, duplication, complexity và các chỉ số khác mà dự án theo dõi.
5. **Phạm vi mã:** kết quả trên mã mới và kết quả trên toàn bộ mã nếu nền tảng cung cấp.
6. **Lịch sử:** xu hướng qua các lần phân tích để nhận ra chất lượng đang cải thiện hay suy giảm.

Ví dụ về một dòng phát hiện trong báo cáo:

| Trường | Giá trị minh họa |
|---|---|
| Vị trí | **src/payment/refund-service.ts**, dòng 84 |
| Rule | Không bỏ qua ngoại lệ |
| Loại | Bug / Reliability |
| Mức độ | Cao |
| Bối cảnh | Lỗi khi gọi dịch vụ hoàn tiền bị bắt nhưng không được ghi nhận |
| Hành động | Ghi nhận lỗi, trả về trạng thái phù hợp và kiểm thử trường hợp dịch vụ thất bại |
| Phạm vi | Mã mới của PR |

Báo cáo có thể được hiển thị trong giao diện phân tích, gắn vào PR hoặc xuất thành artifact của CI. Dù hiển thị ở đâu, thông tin cần đủ để người xử lý mở đúng tệp và hiểu vì sao cần thay đổi.

### 5.1. Phân loại và ưu tiên cảnh báo

Không nên xử lý cảnh báo chỉ theo thứ tự xuất hiện. Một quy trình triage có thể ưu tiên theo các tiêu chí:

- **Tác động:** có thể làm sai dữ liệu, gián đoạn dịch vụ, gây lộ dữ liệu hoặc tăng đáng kể chi phí bảo trì không?
- **Khả năng xảy ra:** điều kiện kích hoạt có thể xuất hiện trong hoạt động bình thường không?
- **Phạm vi ảnh hưởng:** một hàm, một luồng nghiệp vụ hay nhiều thành phần?
- **Mức độ mới:** vấn đề vừa được đưa vào PR hay đã tồn tại từ trước?
- **Khả năng khắc phục:** có thể sửa an toàn trong PR hiện tại hay cần một công việc riêng?

Ví dụ, một phát hiện liên quan đến dữ liệu đầu vào không tin cậy cần được đánh giá kỹ về bảo mật. Một code smell nhỏ trong mã cũ có thể được đưa vào backlog. Một lỗi mới ảnh hưởng đến tính đúng đắn của luồng thanh toán cần được ưu tiên cao hơn một cảnh báo định dạng.

Nhóm nên gắn mỗi phát hiện cần xử lý với người phụ trách hoặc ticket, đồng thời ghi nhận lý do khi chấp nhận một ngoại lệ. Việc này giúp cảnh báo không biến thành danh sách tồn đọng không có chủ sở hữu.

### 5.2. Theo dõi mã mới và mã hiện hữu

Trong dự án lâu năm, toàn bộ mã nguồn có thể đang chứa nhiều issue tích lũy. Nếu quality gate buộc mọi PR phải làm sạch toàn bộ issue cũ, nhóm có thể gặp rào cản lớn và khó phân biệt tác động của thay đổi hiện tại.

Một cách tiếp cận thực tế là theo dõi **New Code** — phần mã được xem là mới theo một mốc tham chiếu đã thống nhất, chẳng hạn phần thay đổi so với nhánh đích, một phiên bản phát hành hoặc một khoảng thời gian được cấu hình. Phạm vi chính xác phụ thuộc nền tảng và cấu hình dự án.

Khi áp dụng cách này:

- PR chịu trách nhiệm về vấn đề do phần mã mới đưa vào.
- Chất lượng tổng thể vẫn được báo cáo để nhóm nhìn thấy nợ kỹ thuật.
- Các vấn đề cũ được xử lý dần qua backlog hoặc kế hoạch cải tiến.
- Nhóm cần giữ mốc tham chiếu nhất quán để so sánh giữa các lần phân tích.

Không nên thay đổi tùy tiện định nghĩa New Code giữa các lần chạy, vì điều đó làm cho chỉ số và trạng thái gate mất tính so sánh.

## 6. Quality Gate: chuyển chính sách thành điều kiện đạt hoặc không đạt

Quality gate là tập hợp điều kiện được áp dụng lên kết quả phân tích. Gate thường kiểm tra một số chỉ số hoặc loại phát hiện và trả về trạng thái, ví dụ Passed hoặc Failed. Gate giúp nhóm thống nhất tiêu chí tối thiểu trước khi cho phép PR tiếp tục.

Ví dụ, một nhóm có thể đặt chính sách cho mã mới:

- Không có issue mới thuộc mức nghiêm trọng nhất.
- Không có vulnerability mới đã được xác nhận.
- Coverage của mã mới đạt ngưỡng do nhóm thống nhất.
- Tỷ lệ duplication của mã mới không vượt ngưỡng cho phép.

Một cấu hình minh họa ở dạng giả lập:

~~~yaml
quality_gate:
  scope: new_code
  conditions:
    - metric: new_blocker_issues
      operator: equals
      value: 0
    - metric: new_vulnerabilities
      operator: equals
      value: 0
    - metric: new_coverage
      operator: greater_than_or_equal
      value: 80
    - metric: new_duplication_density
      operator: less_than_or_equal
      value: 3
~~~

Đây chỉ là ví dụ để giải thích cách biểu diễn chính sách. Tên metric, toán tử được hỗ trợ và cách cấu hình thực tế phụ thuộc nền tảng. Các giá trị 80% và 3% không phải chuẩn bắt buộc cho mọi dự án. Nhóm cần chọn ngưỡng dựa trên loại hệ thống, rủi ro, chất lượng baseline và khả năng duy trì kiểm thử.

### 6.1. Gate khác gì báo cáo?

Báo cáo cung cấp bối cảnh chi tiết; gate áp dụng chính sách và đưa ra kết quả tổng hợp. Gate Failed không tự giải thích đầy đủ nguyên nhân. Người phát triển phải mở báo cáo để tìm điều kiện không đạt và issue liên quan.

Ngược lại, gate Passed cũng không chứng minh mã không có lỗi. Nó chỉ cho biết các điều kiện đã cấu hình đều đạt theo dữ liệu mà lần phân tích thu thập được. Nếu profile thiếu rule quan trọng, báo cáo coverage không được nhập hoặc điều kiện gate chưa phù hợp, kết quả Passed vẫn có thể bỏ sót rủi ro.

Gate cũng không tự bảo đảm việc merge bị chặn. Nhóm cần cấu hình CI và chính sách bảo vệ nhánh để trạng thái phân tích được dùng như một điều kiện bắt buộc trong quy trình review/merge.

### 6.2. Chọn điều kiện gate có trách nhiệm

Một quality gate hữu ích cần có các đặc điểm:

- **Đo được:** điều kiện gắn với metric hoặc loại phát hiện mà hệ thống thực sự cung cấp.
- **Có thể hành động:** người phát triển biết phải sửa gì khi điều kiện thất bại.
- **Ổn định:** dữ liệu và phạm vi đo nhất quán giữa các lần phân tích.
- **Phù hợp rủi ro:** mã xử lý thanh toán, xác thực hoặc dữ liệu nhạy cảm có thể cần chính sách nghiêm ngặt hơn mã ít rủi ro.
- **Có lộ trình:** khi áp dụng cho codebase cũ, nhóm có thể bắt đầu từ mã mới rồi cải thiện baseline theo từng giai đoạn.

Nếu gate quá lỏng, nó không ngăn được vấn đề đáng kể. Nếu gate quá chặt hoặc dựa trên dữ liệu thiếu ổn định, nhóm có thể thường xuyên nhận kết quả thất bại không hữu ích. Hãy theo dõi tỷ lệ gate fail, nguyên nhân phổ biến và thời gian khắc phục để điều chỉnh chính sách bằng bằng chứng.

## 7. Tích hợp vào commit, PR và CI

Đánh giá liên tục hiệu quả khi được đặt tại những điểm mà nhóm có thể phản hồi nhanh.

### 7.1. Ở máy phát triển và commit

Trước khi commit, lập trình viên có thể chạy formatter, linter, unit test và các kiểm tra nhanh phù hợp với dự án. Nếu công cụ hỗ trợ phân tích cục bộ, có thể dùng để phát hiện vấn đề sớm.

Các kiểm tra tại máy phát triển nên đủ nhanh để không làm gián đoạn vòng lặp viết mã. Chúng giúp phản hồi tức thời nhưng vẫn cần CI làm nơi xác nhận kết quả trong môi trường dùng chung.

### 7.2. Khi mở hoặc cập nhật PR

PR là điểm phù hợp để hiển thị các thay đổi về issue và metric của mã mới. Người review có thể xem phát hiện ngay trong ngữ cảnh diff, kiểm tra các vấn đề nghiêm trọng và đánh giá tác động của thay đổi.

Pipeline PR thường thực hiện các bước:

1. Lấy mã nguồn tại commit cần kiểm tra.
2. Cài đặt phụ thuộc và build theo cấu hình dự án.
3. Chạy unit test hoặc các bộ test được yêu cầu.
4. Tạo báo cáo coverage.
5. Chạy scanner hoặc tác vụ phân tích chất lượng.
6. Gửi kết quả và hiển thị báo cáo cùng trạng thái quality gate.
7. Trả trạng thái cho PR để người review và chính sách nhánh sử dụng.

### 7.3. Trong CI

CI giúp kết quả phân tích có thể lặp lại và kiểm tra trên cùng một commit. Pipeline cần bảo đảm scanner phân tích đúng revision, dùng đúng profile và nhập đúng báo cáo kiểm thử.

Một số lỗi tích hợp thường gặp:

| Triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| Coverage trống hoặc không đổi | Test không tạo báo cáo, sai định dạng hoặc scanner không đọc đúng đường dẫn |
| Issue xuất hiện không ổn định | Phiên bản scanner, profile hoặc tham số phân tích thay đổi |
| PR bị đánh giá trên sai phạm vi | Nhánh đích hoặc cấu hình New Code không chính xác |
| Gate thất bại nhưng không rõ lý do | Chưa xem điều kiện cụ thể trong báo cáo hoặc metric cần thiết không có dữ liệu |
| Kết quả cũ vẫn xuất hiện | Pipeline đang đọc phân tích của revision khác hoặc chưa hoàn tất lần phân tích mới |

Nên lưu lại log và artifact cần thiết để điều tra khi pipeline lỗi. Một lần phân tích thất bại do hạ tầng hoặc thiếu dữ liệu cần được phân biệt với trường hợp phân tích thành công nhưng quality gate không đạt.

## 8. Ví dụ xuyên suốt: đánh giá một PR thêm luồng hoàn tiền

Giả sử một PR thêm hàm xử lý hoàn tiền. Pipeline chạy test và phân tích mã mới. Báo cáo minh họa cho thấy:

| Kết quả | Giá trị |
|---|---:|
| Issue nghiêm trọng mới | 0 |
| Vulnerability mới đã xác nhận | 0 |
| Coverage mã mới | 86% |
| Duplication density mã mới | 4,2% |
| Complexity của hàm xử lý chính | Cao hơn ngưỡng cảnh báo của nhóm |

Quality gate của ví dụ yêu cầu không có issue nghiêm trọng mới, coverage mã mới ít nhất 80% và duplication density không quá 3%. Gate thất bại vì duplication vượt ngưỡng. Complexity cao cũng là tín hiệu cần review, dù không phải điều kiện gate trong ví dụ này.

Nhóm mở báo cáo và thấy phần kiểm tra dữ liệu hoàn tiền bị sao chép từ một luồng khác. Sau khi xác minh hai đoạn mã thực hiện cùng một quy tắc nghiệp vụ, lập trình viên tách phần kiểm tra dùng chung thành hàm có tên rõ nghĩa, bổ sung test cho trường hợp hợp lệ và không hợp lệ rồi cập nhật PR.

Lần phân tích tiếp theo cho kết quả coverage 89%, duplication density 1,4%, không có issue nghiêm trọng mới. Quality gate đạt. Reviewer vẫn đọc các phát hiện còn lại và xác minh thay đổi có giữ nguyên hành vi nghiệp vụ hay không trước khi merge.

Ví dụ cho thấy các thành phần phối hợp như thế nào:

- Rule phát hiện mẫu mã cần xem xét.
- Quality profile quyết định rule nào được chạy.
- Metric cho thấy coverage, duplication và complexity thay đổi ra sao.
- Report cung cấp vị trí, giải thích và bằng chứng để sửa.
- Quality gate áp dụng tiêu chí đã thống nhất cho PR.

## 9. Cách cải tiến dựa trên bằng chứng

Sau mỗi lần phân tích, nhóm nên biến kết quả thành hành động có thể theo dõi:

1. **Xác nhận dữ liệu:** kiểm tra commit, nhánh, profile, báo cáo test và phạm vi New Code có đúng không.
2. **Ưu tiên rủi ro:** xử lý vấn đề ảnh hưởng đến tính đúng đắn và bảo mật trước; lên kế hoạch cho vấn đề bảo trì phù hợp.
3. **Tìm nguyên nhân:** xem rule, đoạn mã, metric và bối cảnh thay đổi để xác định nguyên nhân gốc.
4. **Chọn cách sửa:** sửa logic, bổ sung kiểm thử, giảm duplication hoặc tái cấu trúc phần mã có complexity cao.
5. **Chạy lại phân tích:** xác nhận issue đã được xử lý và metric thay đổi đúng dự kiến.
6. **Ghi nhận quyết định:** liên kết phát hiện với PR hoặc ticket; lưu lý do nếu chấp nhận ngoại lệ.
7. **Rà soát xu hướng:** xem các lần phân tích liên tiếp để nhận biết vấn đề lặp lại và điều chỉnh profile hoặc gate khi có bằng chứng.

Không nên tối ưu một chỉ số bằng mọi giá. Chẳng hạn, thêm test chỉ để tăng coverage mà không xác minh hành vi có thể tạo cảm giác an toàn giả. Tách hàm chỉ để giảm complexity có thể khiến thiết kế phân mảnh. Gom mã chỉ để giảm duplication có thể tạo abstraction không phù hợp. Mỗi thay đổi cần được đánh giá bằng cả kết quả đo và chất lượng thiết kế.

## 10. Checklist khi đọc một báo cáo chất lượng

Khi xem kết quả phân tích của commit hoặc PR, hãy tự kiểm tra:

- [ ] Báo cáo thuộc đúng commit và nhánh đang review.
- [ ] Quality profile áp dụng đúng ngôn ngữ và phạm vi dự án.
- [ ] Các issue mới đã được phân loại theo loại, mức độ và tác động.
- [ ] Phát hiện bảo mật cần xem xét đã được người có trách nhiệm đánh giá.
- [ ] Coverage có dữ liệu từ lần chạy test hiện tại và phạm vi đo rõ ràng.
- [ ] Duplication đã được xem trong bối cảnh ý nghĩa nghiệp vụ.
- [ ] Complexity cao đã được kiểm tra cùng cấu trúc và khả năng kiểm thử.
- [ ] Kết quả New Code được so sánh với mốc tham chiếu nhất quán.
- [ ] Các điều kiện quality gate thất bại đã có nguyên nhân và người xử lý.
- [ ] Ngoại lệ hoặc quyết định chấp nhận rủi ro có lý do và dấu vết.

## Kết luận

Đánh giá chất lượng mã liên tục là một vòng phản hồi xuyên suốt từ commit đến PR và CI. Rule xác định điều cần phát hiện; quality profile chọn bộ kiểm tra phù hợp; issue và metric mô tả kết quả; report giúp con người hiểu và ưu tiên hành động; quality gate kiểm tra kết quả theo chính sách của nhóm. Khi theo dõi riêng chất lượng mã mới, duy trì dữ liệu phân tích đáng tin cậy và xử lý cảnh báo dựa trên rủi ro, nhóm có thể cải thiện chất lượng theo từng thay đổi mà vẫn kiểm soát được nợ kỹ thuật tích lũy.
