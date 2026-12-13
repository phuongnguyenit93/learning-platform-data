# Chỉ số toàn dự án và chỉ số trên mã mới

Khi đánh giá chất lượng mã liên tục, nhóm cần nhìn hai phạm vi song song: **toàn bộ dự án** và **phần mã mới hoặc được thay đổi**. Chỉ số toàn dự án cho biết codebase đang ở trạng thái nào sau nhiều năm phát triển; chỉ số trên mã mới cho biết thay đổi hiện tại có làm chất lượng tốt hơn hay tạo thêm vấn đề. Hai phạm vi trả lời những câu hỏi khác nhau và không nên được dùng thay thế cho nhau.

Ở một repository lâu năm, coverage toàn dự án có thể thấp do nhiều module cũ chưa có kiểm thử, duplication có thể phản ánh các đoạn mã tích lũy từ trước, và complexity có thể tập trung ở một số thành phần lịch sử. Nếu mọi pull request (PR) đều phải giải quyết toàn bộ những vấn đề đó, việc cải thiện từng thay đổi nhỏ sẽ rất khó. Ngược lại, chỉ nhìn mã mới có thể che khuất một xu hướng suy giảm kéo dài ở toàn hệ thống. Vì vậy, quy trình hiệu quả theo dõi cả hai phạm vi, đặt điều kiện rõ ràng cho mã mới và dùng chỉ số toàn dự án để định hướng cải tiến dài hạn.

## 1. Hai phạm vi, hai mục đích

**Chỉ số toàn dự án (overall/project metrics)** được tính trên toàn bộ mã nguồn nằm trong phạm vi phân tích của một lần chạy. Nó phản ánh trạng thái tích lũy của codebase tại commit được kiểm tra. Phạm vi này hữu ích khi theo dõi xu hướng qua các phiên bản, xác định module có nhiều nợ kỹ thuật và đánh giá tác động của chương trình cải tiến dài hạn.

**Chỉ số trên mã mới (new-code metrics)** được tính trên phần mã được xác định là mới hoặc được thay đổi so với một mốc tham chiếu (baseline). Phạm vi này giúp đánh giá đóng góp của một PR hoặc một giai đoạn phát triển gần đây. Nhóm có thể đặt yêu cầu rằng thay đổi mới cần được kiểm thử và tuân thủ các rule đã thống nhất, dù codebase cũ vẫn còn vấn đề.

| Khía cạnh | Toàn dự án | Mã mới/thay đổi |
|---|---|---|
| Phạm vi | Toàn bộ mã được phân tích sau khi áp dụng exclusions | Phần được xác định là mới/thay đổi so với baseline |
| Câu hỏi | Codebase hiện có chất lượng và xu hướng ra sao? | Thay đổi hiện tại có giữ hoặc cải thiện chất lượng không? |
| Đối tượng sử dụng | Nhóm kỹ thuật, người phụ trách kiến trúc và kế hoạch cải tiến | Lập trình viên, reviewer và người quyết định merge PR |
| Thời điểm | Theo commit trên nhánh chính, phiên bản phát hành hoặc lịch định kỳ | Mỗi commit/PR hoặc trong một khoảng thời gian được cấu hình |
| Điểm mạnh | Cho thấy nợ kỹ thuật và xu hướng tích lũy | Gắn trách nhiệm và phản hồi gần với thay đổi tạo ra vấn đề |
| Giới hạn | Vấn đề cũ có thể chi phối kết quả của PR nhỏ | Phạm vi nhỏ có thể dao động mạnh và không thể đại diện toàn hệ thống |

Ví dụ, một hệ thống có coverage toàn dự án 68% nhưng phần mã mới của PR đạt 92%. Hai con số không mâu thuẫn: phần mã mới có thể được kiểm thử tốt trong khi nhiều module cũ chưa có test. Nhóm cần giữ yêu cầu đối với mã mới và lập kế hoạch tăng coverage ở những vùng cũ có rủi ro cao.

## 2. Xác định chính xác mã mới

Chỉ số trên mã mới chỉ đáng tin khi hệ thống xác định đúng baseline. Baseline là mốc dùng để so sánh mã hiện tại với trạng thái trước đó. Tùy nền tảng và quy trình, có thể sử dụng:

- **Nhánh đích của PR:** so sánh nhánh PR với nhánh mà PR sẽ hợp nhất vào. Đây là cách thường dùng để đánh giá phần thay đổi của một PR.
- **Phiên bản hoặc tag trước đó:** xác định thay đổi kể từ lần phát hành hoặc phiên bản được chọn làm mốc.
- **Mốc thời gian cố định:** xem mã được thêm hoặc thay đổi kể từ một ngày cụ thể. Cách này phù hợp với chương trình cải tiến theo chu kỳ, nhưng cần quản lý ngày bắt đầu rõ ràng.
- **Mốc tham chiếu do dự án cấu hình:** một commit hoặc reference được lưu trong cấu hình để các lần chạy có thể dùng cùng quy tắc xác định new code.

Không phải công cụ nào cũng xác định mã mới theo cùng một thuật toán. Có công cụ xem dòng được thêm và dòng được sửa trong diff; có công cụ dùng khoảng thời gian, phiên bản trước hoặc nhánh tham chiếu. Một số metric được tính trên dòng mới, trong khi một số finding được nhận diện theo issue mới xuất hiện. Cần đọc định nghĩa của công cụ đang sử dụng và lưu lại baseline của từng lần phân tích.

### Những thay đổi cần lưu ý

- **Thêm dòng:** thường thuộc phạm vi mã mới vì chưa có trong baseline.
- **Sửa dòng:** có thể được tính là mã mới/thay đổi theo cách công cụ xác định diff.
- **Xóa dòng:** không còn được tính như mã tồn tại trong phiên bản hiện tại, nhưng có thể ảnh hưởng mẫu số hoặc lịch sử; cần hiểu cách công cụ xử lý.
- **Đổi tên hoặc di chuyển file:** công cụ có thể nhận diện là rename hoặc coi như xóa và thêm mới, tùy khả năng theo dõi nội dung.
- **Rebase hoặc cập nhật nhánh đích:** có thể làm thay đổi diff và baseline được dùng để đánh giá PR.
- **Generated code và file loại trừ:** cần áp dụng nhất quán giữa hai phạm vi để tránh metric thay đổi do khác phạm vi phân tích.

Ví dụ, PR ban đầu thêm 100 dòng. Sau khi nhánh đích có commit mới, PR được cập nhật và một số dòng không còn khác biệt với baseline. Phạm vi new code có thể giảm. Khi đó, nhóm cần xem lại commit base và diff mà CI dùng trước khi so sánh metric giữa hai lần chạy.

## 3. Coverage ở hai phạm vi

Coverage cho biết phần mã có thể được thực thi đã được thực thi trong quá trình kiểm thử, theo loại coverage mà công cụ hỗ trợ. Các dạng phổ biến gồm line coverage và branch coverage. Coverage toàn dự án thường phản ánh tất cả mã nằm trong phạm vi đo; coverage mã mới chỉ xét phần mã mới/thay đổi theo baseline.

Một cách biểu diễn line coverage đơn giản:

\[
\text{Line Coverage} = \frac{\text{Số dòng có thể phủ đã được thực thi}}{\text{Tổng số dòng có thể phủ}} \times 100\%
\]

Ví dụ minh họa:

| Phạm vi | Dòng được phủ | Tổng dòng có thể phủ | Coverage |
|---|---:|---:|---:|
| Toàn dự án | 6.800 | 10.000 | 68% |
| Mã mới của PR | 92 | 100 | 92% |

Coverage mã mới 92% cho thấy phần thay đổi có mức thực thi cao theo report. Nó không chứng minh toàn bộ hành vi đã được kiểm thử đúng: test có thể chạy qua dòng nhưng thiếu assertion, bỏ sót trường hợp nghiệp vụ hoặc không kiểm tra kết quả lỗi. Reviewer vẫn cần xem test case và chất lượng assertion.

### Vì sao hai coverage có thể khác xa?

Coverage toàn dự án là kết quả tổng hợp của cả mã cũ và mã mới. Khi codebase có nhiều vùng cũ thiếu test, coverage mới tốt vẫn chỉ cải thiện tổng thể một lượng nhỏ. Ngược lại, một PR chỉ thay đổi vài dòng có thể có coverage thấp nếu phần logic quan trọng chưa được test, dù coverage toàn dự án cao.

Không nên lấy trung bình cộng coverage của các PR để suy ra coverage toàn dự án. Mẫu số của mỗi PR có thể khác nhau, các PR có thể thay đổi cùng một file, và phạm vi đo có thể thay đổi. Muốn tính tỷ lệ tổng hợp, cần có tổng số dòng/nhánh được phủ và tổng số dòng/nhánh có thể phủ trên cùng một phạm vi tại cùng một snapshot.

### Điều kiện chất lượng phù hợp

- Với PR, cân nhắc đặt ngưỡng tối thiểu cho coverage mã mới hoặc yêu cầu test cho các nhánh quan trọng.
- Với nhánh chính, theo dõi coverage toàn dự án và xu hướng theo module để lập kế hoạch cải tiến.
- Khi thiếu coverage report, đánh dấu trạng thái chưa đánh giá được hoặc thất bại theo chính sách; không tự coi dữ liệu thiếu là 0% hay 100%.
- Ghi rõ line hay branch coverage, baseline, exclusions, bộ test và công cụ tạo report.

## 4. Duplication ở hai phạm vi

Duplication phản ánh các khối mã lặp theo thuật toán nhận diện của công cụ. Công cụ có thể so sánh chuỗi token, cấu trúc hoặc các đoạn mã theo ngưỡng kích thước và quy tắc riêng. Do đó, tỷ lệ duplication cần được diễn giải cùng định nghĩa của scanner.

**Duplication toàn dự án** cho biết mức lặp trên phạm vi codebase được phân tích. Chỉ số này hỗ trợ tìm module tích lũy nhiều đoạn mã tương tự và đánh giá hiệu quả của chương trình tái cấu trúc.

**Duplication trên mã mới** tập trung vào các đoạn trùng lặp có liên quan đến phần thay đổi. Nó giúp ngăn PR thêm nhiều bản sao của logic đã có, hoặc nhân bản cùng một khối xử lý ở nhiều nơi.

Ví dụ, toàn dự án có tỷ lệ duplication 9,5%, trong khi mã mới của PR có 0,8%. Điều này cho thấy PR hiện tại ít tạo thêm đoạn lặp theo cách công cụ đo, nhưng không có nghĩa nợ duplication cũ đã được giải quyết. Nhóm vẫn cần ưu tiên những vùng lặp thường xuyên thay đổi hoặc gây lỗi không nhất quán.

Khi xử lý duplication, reviewer cần xem ý nghĩa của các đoạn tương đồng. Hai đoạn mã có thể giống cú pháp nhưng đại diện cho hai chính sách nghiệp vụ khác nhau; trích xuất chúng thành một hàm dùng chung có thể làm tăng coupling. Ngược lại, một đoạn xác thực hoặc chuyển đổi dữ liệu bị sao chép nhiều lần có thể là ứng viên tốt để dùng chung.

Khi so sánh duplication giữa hai lần chạy, kiểm tra các yếu tố:

- Phạm vi file và exclusions có giống nhau không?
- Công cụ có thay đổi phiên bản hoặc thuật toán nhận diện không?
- Mẫu số là số dòng có thể phân tích, số dòng mã hay một đại lượng khác?
- Kết quả là tỷ lệ toàn dự án, số khối lặp, hay số dòng lặp trên mã mới?
- File sinh tự động, vendor hoặc mã được di chuyển có được xử lý nhất quán không?

Không so sánh trực tiếp một tỷ lệ duplication của toàn dự án với số khối trùng trong mã mới. Đây là các đại lượng và phạm vi khác nhau.

## 5. Complexity ở hai phạm vi

Complexity là nhóm chỉ số phản ánh cấu trúc điều khiển hoặc mức khó theo dõi của mã. Các công cụ có thể cung cấp cyclomatic complexity, cognitive complexity hoặc các biến thể khác. Không có một định nghĩa duy nhất cho mọi công cụ.

Cyclomatic complexity thường ước lượng số đường đi độc lập trong luồng điều khiển; cognitive complexity cố gắng phản ánh mức khó hiểu khi đọc logic, ví dụ do lồng nhau và cấu trúc điều khiển. Đây là các chỉ số khác nhau, không nên gộp hoặc so sánh như thể cùng đơn vị.

Ở phạm vi toàn dự án, nhóm có thể theo dõi:

- Tổng complexity theo module hoặc thành phần, nếu công cụ định nghĩa phép tổng hợp đó.
- Phân bố complexity theo hàm hoặc phương thức để tìm các điểm nóng.
- Số hàm vượt ngưỡng do dự án đặt ra.
- Xu hướng complexity của các module thường xuyên thay đổi.

Ở phạm vi mã mới, nhóm tập trung vào complexity phát sinh từ các hàm mới hoặc hàm được sửa. Có thể xem giá trị của từng hàm sau thay đổi, mức tăng so với baseline và số hàm mới vượt ngưỡng. Cách đo cụ thể phụ thuộc khả năng của công cụ; có công cụ tính chỉ số trên hàm được thay đổi, có công cụ báo issue khi một hàm vượt ngưỡng.

Ví dụ, một module cũ có nhiều hàm complexity cao. PR mới chỉ thêm một hàm với cyclomatic complexity thấp và không tạo issue mới. Gate theo mã mới có thể đạt trong khi dashboard toàn dự án vẫn hiển thị các điểm nóng cũ. Nhóm nên lập kế hoạch tách các hàm cũ có rủi ro cao thay vì quy trách nhiệm cho PR không liên quan.

Complexity tăng không tự động có nghĩa thay đổi sai. Một thuật toán nghiệp vụ thực sự có nhiều trường hợp có thể cần nhiều nhánh. Tuy nhiên, khi complexity tăng nhanh, hãy xem lại trách nhiệm hàm, điều kiện lồng nhau, logic lặp và khả năng chia thành các bước có tên rõ. Không tách hàm chỉ để giảm con số nếu luồng xử lý trở nên khó hiểu hơn.

## 6. Đặt quality gate theo mã mới và theo toàn dự án

Quality gate là tập điều kiện để đánh giá kết quả phân tích. Gate có thể kiểm tra issue mới, coverage, duplication, complexity hoặc các metric khác tùy công cụ. Cách đặt điều kiện cần phản ánh mục tiêu và mức độ kiểm soát mà nhóm mong muốn.

### Gate trên mã mới

Gate trên mã mới phù hợp với quyết định PR vì nó gắn kết quả với thay đổi hiện tại. Ví dụ, nhóm có thể yêu cầu:

- Không có issue mới thuộc mức nghiêm trọng đã quy định.
- Coverage của mã mới đạt ngưỡng do dự án lựa chọn.
- Duplication mới không vượt giới hạn chính sách.
- Không vi phạm các rule kiến trúc bắt buộc.
- Các kiểm tra và báo cáo bắt buộc đã chạy, dữ liệu đầu vào đầy đủ.

Những ngưỡng này là ví dụ về loại điều kiện, không phải giá trị chuẩn áp dụng cho mọi dự án. Nhóm cần xác định ngưỡng từ baseline, ngôn ngữ, loại hệ thống và rủi ro nghiệp vụ.

### Gate hoặc mục tiêu theo toàn dự án

Chỉ số toàn dự án hữu ích cho mục tiêu theo quý, phiên bản hoặc chương trình giảm nợ kỹ thuật. Ví dụ, nhóm có thể đặt mục tiêu tăng coverage ở module quan trọng, giảm duplication ở một thành phần thường xuyên thay đổi, hoặc giảm số hàm vượt ngưỡng complexity.

Không nhất thiết biến mọi mục tiêu dài hạn thành điều kiện chặn tất cả PR. Nếu một gate toàn dự án được áp dụng mà không có baseline hoặc kế hoạch xử lý nợ cũ, một PR nhỏ có thể bị chặn bởi vấn đề tồn tại từ lâu ở nơi khác. Với rủi ro nghiêm trọng hoặc chính sách bắt buộc, gate toàn cục vẫn có thể cần thiết; điều quan trọng là xác định rõ phạm vi và lý do.

### Kết hợp hai phạm vi

| Mục tiêu | Phạm vi nên dùng | Cách áp dụng |
|---|---|---|
| Ngăn thay đổi mới tạo issue nghiêm trọng | Mã mới | Điều kiện bắt buộc trong PR gate |
| Bảo đảm test cho logic vừa thêm | Mã mới | Coverage và test mục tiêu theo baseline PR |
| Giảm nợ kỹ thuật tích lũy | Toàn dự án hoặc module | Theo dõi xu hướng và kế hoạch cải tiến có owner |
| Phát hiện module có duplication cao | Toàn dự án | Dashboard, review kiến trúc và backlog tái cấu trúc |
| Ngăn hàm mới quá phức tạp | Mã mới | Rule theo hàm hoặc ngưỡng complexity phù hợp |
| Theo dõi chất lượng sau phát hành | Toàn dự án | Snapshot trên nhánh chính hoặc tag phát hành |

## 7. Baseline và tính công bằng của phép so sánh

Baseline cần được quản lý như một phần cấu hình phân tích. Nếu baseline thay đổi nhưng dashboard vẫn nối các điểm dữ liệu thành một đường xu hướng duy nhất, người xem có thể kết luận sai rằng metric đã cải thiện hoặc suy giảm.

Đối với PR, lưu commit của nhánh đích được dùng để so sánh, commit của nhánh nguồn, thời điểm tạo report và cách xác định mã mới. Khi nhánh đích cập nhật, CI nên chạy lại trên diff mới và ghi nhận baseline mới. Đối với khoảng thời gian cố định, lưu ngày bắt đầu và quy tắc xác định thay đổi.

Để so sánh có ý nghĩa, giữ nhất quán:

1. Cùng loại metric và định nghĩa (line coverage với line coverage, không trộn branch coverage).
2. Cùng phạm vi hoặc có chú thích khi phạm vi thay đổi.
3. Cùng cách xử lý generated code, vendor và exclusions.
4. Cùng cách xác định new code hoặc ghi nhận rõ baseline mới.
5. Phiên bản scanner và cấu hình tương thích, hoặc đánh dấu mốc nâng cấp.
6. Cùng đơn vị và quy tắc tổng hợp.

Nếu không thể bảo đảm các điều kiện này, hãy trình bày hai giai đoạn dữ liệu riêng hoặc ghi chú thay đổi phương pháp. Không nối các giá trị không tương thích thành một xu hướng liên tục.

## 8. Theo dõi nợ kỹ thuật mà không bỏ qua mã cũ

Tập trung vào mã mới giúp ngăn chất lượng suy giảm thêm, nhưng không có nghĩa bỏ qua vấn đề cũ. Nhóm cần một cơ chế để ưu tiên nợ kỹ thuật theo rủi ro và giá trị sửa chữa.

Có thể kết hợp các tín hiệu:

- Mức độ nghiêm trọng của issue và hậu quả nếu lỗi xảy ra.
- Tần suất module được thay đổi và số PR chạm vào vùng mã đó.
- Mức độ quan trọng của luồng nghiệp vụ hoặc dữ liệu được xử lý.
- Complexity, duplication và coverage trong phạm vi module.
- Sự cố, lỗi production hoặc chi phí bảo trì đã quan sát.
- Khả năng xử lý cùng một thay đổi mà không làm tăng phạm vi PR quá mức.

Một vùng mã complexity cao nhưng ít được chạm tới có thể được ưu tiên thấp hơn một hàm complexity vừa phải nằm trong luồng thanh toán thay đổi mỗi tuần và thường gây lỗi. Chỉ số giúp xác định nơi cần xem xét; lịch sử thay đổi và bằng chứng vận hành giúp quyết định thứ tự.

Khi lập kế hoạch, ghi rõ module, vấn đề, người phụ trách, tiêu chí hoàn tất và thời điểm xem lại. Khi PR chạm vào một vùng mã cũ, nhóm có thể xử lý thêm vấn đề gần với thay đổi nếu phạm vi hợp lý. Không yêu cầu một PR nhỏ phải tái cấu trúc toàn bộ module chỉ vì dashboard hiển thị nợ cũ.

## 9. Ví dụ tổng hợp trên một PR

Giả sử nhánh chính có 10.000 dòng có thể phủ, trong đó 6.800 dòng đã được thực thi, tương ứng line coverage toàn dự án 68%. Duplication toàn dự án là 9,5%. Một số module cũ có nhiều hàm complexity cao.

Một PR thêm chức năng tính phí giao hàng, với 100 dòng mới có thể phủ. Báo cáo test cho thấy 92 dòng được thực thi, nên coverage mã mới là 92%. Duplication mới là 0,8%. Hàm tính phí mới có complexity dưới ngưỡng mà nhóm đã thiết lập. Gate của PR kiểm tra issue mới, coverage mã mới, duplication mới và các rule kiến trúc bắt buộc; các điều kiện đều đạt.

Kết quả này có nghĩa PR đáp ứng chính sách dành cho thay đổi mới. Nó không có nghĩa toàn bộ dự án đã đạt chất lượng mục tiêu: coverage tổng thể vẫn là 68%, duplication tổng thể vẫn là 9,5%, và các hàm cũ phức tạp vẫn tồn tại. Dashboard toàn dự án tiếp tục phản ánh những vấn đề đó để nhóm lập kế hoạch cải tiến.

Ở PR tiếp theo, nếu một hàm mới chỉ có coverage 40%, duplication cao và complexity vượt ngưỡng, gate có thể thất bại dù coverage toàn dự án vẫn 68%. Lập trình viên cần bổ sung test và xem lại thiết kế phần mới. Hai phạm vi giúp nhóm phân biệt chất lượng tích lũy với chất lượng của đóng góp hiện tại.

## 10. Thiết kế dashboard và báo cáo

Dashboard nên hiển thị hai phạm vi riêng và cho phép đi từ chỉ số tổng hợp đến module, file hoặc PR cụ thể.

### Góc nhìn toàn dự án

- Coverage line/branch theo repository và module.
- Duplication theo module hoặc thành phần.
- Phân bố complexity và số hàm vượt ngưỡng.
- Số issue theo loại, severity và trạng thái.
- Xu hướng theo commit trên nhánh chính hoặc theo phiên bản phát hành.
- Các mốc thay đổi baseline, scanner, rule, profile và exclusions.

### Góc nhìn mã mới

- Coverage và duplication của mã mới trong từng PR.
- Issue mới theo rule và severity.
- Complexity của hàm mới hoặc hàm được sửa.
- Trạng thái từng điều kiện quality gate.
- Liên kết tới diff, test report và finding chi tiết.
- Baseline, commit SHA và phiên bản cấu hình dùng trong lần chạy.

Không chỉ hiển thị một điểm số tổng hợp. Nếu có score, phải công bố metric thành phần, trọng số, cách chuẩn hóa và phạm vi. Một dashboard hữu ích giúp người xem trả lời “điều gì thay đổi, ở phạm vi nào, bằng chứng nào hỗ trợ kết luận và ai cần hành động tiếp theo?”.

## 11. Các lỗi diễn giải thường gặp

1. **Dùng coverage tổng để đánh giá một PR:** kết quả tổng có thể bị chi phối bởi mã cũ. Hãy xem coverage của mã mới cùng với test và phạm vi report.
2. **Coi coverage mã mới cao là đủ:** test có thể thiếu assertion hoặc bỏ sót trường hợp quan trọng. Kiểm tra chất lượng test và hành vi nghiệp vụ.
3. **So sánh tỷ lệ khác mẫu số:** duplication theo module không thể so trực tiếp với toàn dự án; line coverage không thể so với branch coverage.
4. **Quên baseline:** khi nhánh đích hoặc new-code period thay đổi, phạm vi mã mới có thể đổi theo. Kiểm tra reference trước khi kết luận metric tăng/giảm.
5. **Coi complexity tổng là chất lượng:** tổng complexity có thể tăng đơn giản vì dự án có thêm chức năng. Xem phân bố theo hàm, xu hướng và điểm nóng có rủi ro.
6. **Bỏ qua mã cũ vì gate chỉ xét mã mới:** tiếp tục theo dõi nợ kỹ thuật và lập kế hoạch xử lý theo rủi ro.
7. **Áp dụng một ngưỡng cho mọi dự án:** ngưỡng cần phù hợp với ngôn ngữ, loại hệ thống, baseline và khả năng kiểm thử.
8. **Đánh đồng thay đổi công cụ với thay đổi chất lượng:** scanner hoặc profile mới có thể thay đổi số liệu dù mã không đổi. Ghi nhận phiên bản và mốc nâng cấp.

## 12. Quy trình thực hành

```mermaid
flowchart TD
    A[Commit / Pull Request] --> B[Xác định commit và baseline]
    B --> C[Phân tích mã mới]
    B --> D[Phân tích toàn phạm vi]
    C --> E[Metric và findings của mã mới]
    D --> F[Metric toàn dự án]
    E --> G[Đánh giá PR Quality Gate]
    G --> H{Gate đạt?}
    H -- Không --> I[Sửa phần thay đổi và chạy lại]
    I --> B
    H -- Có --> J[Đủ điều kiện theo chính sách để merge]
    F --> K[Dashboard và backlog cải tiến]
    J --> K
```

Với mỗi lần chạy, nhóm nên:

1. Lưu commit SHA, nhánh, PR, baseline và phạm vi phân tích.
2. Tạo metric toàn dự án và metric mã mới theo định nghĩa của công cụ.
3. Lưu coverage report, duplication findings, complexity và các issue kèm phiên bản scanner/profile.
4. Đánh giá quality gate trên đúng phạm vi và điều kiện đã cấu hình.
5. Hiển thị kết quả PR cùng liên kết đến bằng chứng chi tiết.
6. Cập nhật dashboard toàn dự án và backlog nợ kỹ thuật sau khi kết quả được xác nhận.
7. Khi scanner, rule hoặc baseline thay đổi, ghi nhận mốc để giữ khả năng so sánh lịch sử.

Chỉ số toàn dự án cho biết codebase đang đứng ở đâu và cần cải thiện điều gì trong dài hạn. Chỉ số trên mã mới cho biết thay đổi hiện tại có đáp ứng chính sách chất lượng hay không. Khi xác định đúng baseline, phạm vi và cách tính, nhóm có thể dùng cả hai để bảo vệ chất lượng của từng PR mà vẫn giảm dần nợ kỹ thuật tích lũy.
