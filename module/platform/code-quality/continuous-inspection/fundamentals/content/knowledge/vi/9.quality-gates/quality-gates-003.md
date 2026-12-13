# Chọn điều kiện trên mã mới hoặc toàn bộ mã

## 1. Vì sao phạm vi đánh giá của quality gate quan trọng?

Quality gate (cổng chất lượng) là tập điều kiện dùng để đánh giá kết quả phân tích mã theo một chính sách đã thống nhất. Khi cấu hình gate, nhóm không chỉ chọn measure và ngưỡng mà còn phải xác định **phần mã nào được đưa vào phép đánh giá**.

Hai phạm vi thường gặp là:

- **Mã mới (new code):** phần mã được xem là mới so với một mốc tham chiếu hoặc theo quy tắc xác định thay đổi của nền tảng.
- **Toàn bộ mã (overall code):** toàn bộ mã thuộc phạm vi phân tích của project hoặc branch trong lần chạy hiện tại.

Lựa chọn này ảnh hưởng trực tiếp đến ý nghĩa của kết quả. Một repository lâu năm có thể đang chứa nhiều vấn đề lịch sử. Nếu gate áp dụng ngưỡng nghiêm cho toàn bộ mã ngay lập tức, hầu hết PR có thể bị chặn dù thay đổi mới không làm chất lượng xấu đi. Nếu chỉ đánh giá mã mới, nhóm có thể ngăn nợ chất lượng tăng thêm nhưng vẫn còn các vấn đề cũ cần quản lý.

Vì vậy, câu hỏi không đơn giản là phạm vi nào tốt hơn. Nhóm cần chọn phạm vi phù hợp với tuổi đời repository, baseline hiện tại, mức rủi ro của sản phẩm và khả năng cải thiện của đội ngũ. Cũng cần nhớ rằng định nghĩa new code và các measure có thể khác nhau giữa các nền tảng phân tích.

## 2. Hiểu đúng mã mới và toàn bộ mã

### 2.1. Mã mới không chỉ là file mới

Mã mới thường là phần source được thêm hoặc thay đổi sau một mốc tham chiếu. Nó có thể bao gồm:

- File mới được thêm vào repository.
- Dòng mã mới được chèn vào file hiện có.
- Dòng mã đã sửa hoặc thay thế theo cách nền tảng nhận diện.
- Một số thay đổi được tính vào phạm vi PR khi so sánh với nhánh đích.

Do đó, sửa một file cũ vẫn có thể tạo ra new code. Ngược lại, một file mới nhưng không thuộc phạm vi phân tích hoặc bị loại trừ theo cấu hình có thể không xuất hiện trong measure.

Các công cụ có cách xác định dòng mới khác nhau. Có công cụ dựa trên diff với nhánh đích; có công cụ dùng mốc ngày, phiên bản hoặc nhánh tham chiếu. Một số công cụ phân loại dòng mới, dòng đã sửa và dòng di chuyển theo thuật toán riêng. Cần đọc tài liệu của nền tảng để biết chính xác.

### 2.2. Toàn bộ mã là phạm vi tổng thể của lần phân tích

Overall code thường bao gồm mã đang nằm trong phạm vi phân tích của project hoặc branch, bao gồm cả phần được viết từ trước và phần mới thêm. Nó phản ánh trạng thái tổng thể theo dữ liệu mà scanner thu thập được.

Phạm vi này hữu ích để theo dõi sức khỏe của toàn repository hoặc một thành phần quan trọng. Tuy nhiên, chỉ số tổng thể có thể bị chi phối bởi nợ kỹ thuật tồn tại lâu năm, khiến nhóm khó nhận ra tác động của một PR nhỏ.

### 2.3. Mã mới và toàn bộ mã trả lời hai câu hỏi khác nhau

| Phạm vi | Câu hỏi chính | Giá trị quản lý |
|---|---|---|
| Mã mới | Thay đổi hiện tại có đưa thêm vấn đề vào hệ thống không? | Ngăn nợ chất lượng tăng và tạo tiêu chuẩn cho PR |
| Toàn bộ mã | Trạng thái chất lượng hiện tại của toàn bộ phạm vi là gì? | Theo dõi nợ hiện hữu và mức rủi ro tổng thể |

Hai phạm vi bổ sung cho nhau. Mã mới giúp kiểm soát dòng thay đổi; toàn bộ mã giúp nhìn thấy tình trạng tài sản phần mềm đang được duy trì.

## 3. Baseline quyết định phần nào được coi là mã mới

Để đánh giá new code, nền tảng cần một mốc tham chiếu (baseline). Baseline xác định điểm bắt đầu để so sánh và phân loại phần mã mới.

Các cách xác định phổ biến gồm:

| Cách xác định baseline | Cách hoạt động | Trường hợp thường gặp |
|---|---|---|
| Nhánh tham chiếu (reference branch) | So sánh branch đang phân tích với một branch nền, thường là nhánh chính | PR và các branch tính năng |
| Phiên bản trước (previous version) | So sánh với mốc phát hành hoặc phiên bản đã ghi nhận trước đó | Dự án phát hành theo phiên bản |
| Ngày cố định (specific date) | Xem các thay đổi sau một ngày được chọn là mã mới | Bắt đầu áp dụng chính sách từ một thời điểm |
| Mốc thủ công hoặc cấu hình riêng | Dùng commit hoặc mốc do nhóm thiết lập nếu nền tảng hỗ trợ | Chuyển đổi baseline có kiểm soát |

Tên gọi và khả năng hỗ trợ phụ thuộc công cụ. Không nên giả định tất cả nền tảng đều có cùng lựa chọn.

### 3.1. Baseline theo nhánh tham chiếu

Với PR, công cụ có thể so sánh branch hiện tại với nhánh đích. Phần chênh lệch được dùng để nhận diện thay đổi của PR. Cách này phù hợp với quy trình review vì phạm vi đánh giá gắn với nội dung đang đề nghị merge.

Cần xác nhận:

- Nhánh đích được cấu hình đúng.
- CI có đủ lịch sử Git để xác định merge base.
- Scanner phân tích đúng commit của PR.
- Branch được cập nhật hoặc rebase không làm sai lệch phạm vi so sánh.
- Kết quả của pipeline không bị lẫn với một commit khác chạy đồng thời.

Nếu CI checkout nông (shallow clone) và thiếu lịch sử cần thiết, một số công cụ có thể không xác định đúng thay đổi. Khi đó, new-code measure hoặc PR decoration có thể thiếu hoặc không chính xác.

### 3.2. Baseline theo phiên bản

Nếu nhóm phát hành theo phiên bản, có thể chọn phiên bản trước làm mốc. Cách này giúp đánh giá phần thay đổi từ lần phát hành trước đến lần hiện tại.

Cần duy trì quy ước version nhất quán. Nếu mốc phiên bản bị thay đổi hoặc không tồn tại trong lịch sử, phạm vi new code có thể biến động bất ngờ. Nhóm cũng cần phân biệt mã thay đổi sau lần phát hành với mã chỉ được đưa vào một branch nhưng chưa phát hành.

### 3.3. Baseline theo ngày

Baseline theo ngày xác định một thời điểm bắt đầu chính sách. Các thay đổi sau ngày đó được xem là mới theo quy tắc của công cụ.

Cách này có thể hữu ích khi nhóm bắt đầu áp dụng quality gate cho một repository cũ. Tuy nhiên, ngày tham chiếu cần được ghi nhận và giữ ổn định. Nếu thay đổi ngày tùy tiện, số liệu new code có thể tăng hoặc giảm dù source không đổi.

### 3.4. Khi nào baseline bị sai?

Một số dấu hiệu cho thấy baseline cần được kiểm tra:

- PR hiển thị quá nhiều mã cũ như mã mới.
- Dòng vừa thêm không xuất hiện trong new-code measures.
- Kết quả thay đổi mạnh sau khi rebase hoặc đổi nhánh đích.
- Các branch khác nhau dùng baseline không nhất quán.
- CI không tải đủ lịch sử hoặc scanner phân tích sai commit.
- Mốc phiên bản hoặc ngày tham chiếu vừa được điều chỉnh.

Trước khi sửa code để đáp ứng gate, hãy xác minh baseline và commit được phân tích. Nếu baseline sai, mọi quyết định dựa trên new-code gate đều có thể sai theo.

## 4. Chọn phạm vi cho từng loại measure

Không phải mọi measure đều có cùng ý nghĩa khi áp dụng cho mã mới và toàn bộ mã. Nhóm cần xem cách nền tảng tính từng measure và dữ liệu đầu vào tương ứng.

### 4.1. Coverage

Coverage phản ánh phần mã được thực thi trong các lần chạy kiểm thử, theo loại coverage mà công cụ hỗ trợ. Khi đặt gate trên mã mới, câu hỏi là phần mã vừa thay đổi đã được test chạy qua và đo lường ra sao.

Ưu điểm của new-code coverage:

- Khuyến khích PR bổ sung test cho logic mới hoặc logic được sửa.
- Không bắt một repository lâu năm phải đạt ngay mức coverage tổng thể cao.
- Tạo cơ hội nâng chất lượng kiểm thử dần qua từng thay đổi.

Giới hạn cần lưu ý:

- Coverage cao không chứng minh assertion kiểm tra đúng kết quả.
- Test report phải thuộc đúng commit và đúng lần chạy.
- Các file test, mã sinh tự động hoặc file bị loại trừ có thể ảnh hưởng mẫu số.
- Một thay đổi nhỏ nhưng rủi ro cao có thể cần test sâu hơn dù coverage đã đạt ngưỡng.
- Cách tính line, branch hoặc condition coverage phụ thuộc công cụ.

Overall coverage hữu ích để theo dõi xu hướng bảo vệ của toàn hệ thống, nhưng có thể bị kéo xuống bởi module cũ ít test. Không nên yêu cầu mọi PR nhỏ phải nâng coverage tổng thể nếu mục tiêu chính là không làm giảm chất lượng mã mới.

### 4.2. Duplication

Duplication đo mức lặp lại theo định nghĩa của scanner, thường dựa trên token hoặc cấu trúc đoạn mã tương tự. Gate trên mã mới giúp tránh thêm đoạn mã trùng khi phát triển tính năng.

New-code duplication có ý nghĩa khi nhóm muốn PR không làm tăng thêm phần lặp. Tuy nhiên:

- Đoạn mã giống nhau không phải lúc nào cũng nên hợp nhất.
- Mã sinh tự động hoặc mã theo khuôn mẫu có thể làm số liệu tăng.
- Hai đoạn mã có cấu trúc khác nhau vẫn có thể lặp logic nghiệp vụ.
- Kết quả phụ thuộc ngưỡng số dòng/token, loại file và phạm vi loại trừ.

Overall duplication giúp nhận diện các vùng lặp lớn trong repository và lập kế hoạch refactor. Đây thường là chỉ số cải tiến dài hạn hơn là điều kiện có thể buộc mọi PR phải sửa toàn bộ nợ cũ.

### 4.3. Issue: bug, vulnerability và code smell

Các finding có thể được phân loại thành bug, vulnerability, security hotspot hoặc code smell tùy nền tảng.

Gate trên mã mới giúp ngăn PR đưa thêm vấn đề thuộc các loại được kiểm soát. Ví dụ, nhóm có thể yêu cầu không có blocker mới hoặc không có vulnerability mới vượt ngưỡng.

Cần chú ý các trường hợp:

- Issue cũ được sửa hoặc mở lại có thể được nền tảng phân loại theo quy tắc riêng.
- Một issue ở dòng cũ nhưng bị ảnh hưởng bởi thay đổi mới có thể cần review.
- Rule mới được bật có thể tạo thêm finding mà source không đổi.
- Severity và trạng thái issue không tự động tương đương với mức rủi ro thực tế.

Overall issue count giúp theo dõi nợ tồn đọng, nhưng một gate tổng thể quá nghiêm có thể khiến nhóm bị chặn bởi những vấn đề không liên quan đến PR hiện tại. Có thể quản lý chúng bằng backlog, SLA hoặc gate riêng cho thành phần quan trọng.

### 4.4. Complexity và maintainability

Complexity thường được đo trên phương thức, hàm hoặc cấu trúc điều khiển theo định nghĩa của công cụ. Gate có thể kiểm soát số phương thức vượt ngưỡng hoặc một rating maintainability.

New-code condition giúp hạn chế việc thêm logic quá phức tạp trong phần đang thay đổi. Tuy nhiên, chỉ số complexity có thể khó so sánh giữa các ngôn ngữ hoặc công cụ. Một hàm có nhiều nhánh có thể biểu diễn quy tắc nghiệp vụ rõ ràng; một hàm ngắn vẫn có thể khó hiểu do phụ thuộc ẩn.

Overall complexity và maintainability giúp tìm vùng cần refactor, nhưng không nên biến một ngưỡng tổng thể thành lý do yêu cầu PR nhỏ sửa các module không liên quan.

### 4.5. Security và dependency

SAST có thể báo finding trên mã mới hoặc toàn bộ source tùy cấu hình. SCA thường cần kiểm tra cây dependency và artifact hiện tại, bởi một dependency cũ có thể vừa được công bố advisory mới dù không có dòng code nào thay đổi.

Vì vậy, cần phân biệt phạm vi của gate với phạm vi của hoạt động quét:

- Gate trên mã mới có thể kiểm soát vulnerability mới do thay đổi hiện tại đưa vào.
- Quét toàn bộ dependency định kỳ có thể phát hiện advisory mới trên package đã tồn tại.
- Secret scanning có thể cần kiểm tra diff, toàn bộ repository hoặc lịch sử Git theo chính sách.
- Artifact scanning cần đánh giá thành phần thực sự được đóng gói và phát hành.

Không nên chỉ dựa vào new-code gate để kết luận các dependency cũ hoặc secret trong lịch sử không còn rủi ro.

## 5. Khi nào nên chọn gate trên mã mới?

New-code gate thường phù hợp khi:

- Repository đã tồn tại lâu và có lượng nợ chất lượng đáng kể.
- Nhóm muốn ngăn thay đổi mới làm tình hình xấu thêm.
- PR là đơn vị review và kiểm soát chính.
- Chưa có nguồn lực để sửa toàn bộ issue lịch sử.
- Nhóm đang triển khai tiêu chuẩn chất lượng theo từng giai đoạn.

Lợi ích:

1. Tập trung trách nhiệm vào phần thay đổi mà tác giả PR có thể kiểm soát.
2. Giảm việc chặn PR vì nợ kỹ thuật không liên quan.
3. Tạo lộ trình cải thiện có thể đo qua từng thay đổi.
4. Dễ kết hợp với review và test của PR.
5. Cho phép nâng dần ngưỡng khi nhóm có dữ liệu và kinh nghiệm.

Tuy nhiên, new-code gate có giới hạn. Nó có thể không ngăn một thay đổi mới tiếp tục phụ thuộc vào module cũ có rủi ro; không tự xử lý vulnerability trong dependency cũ; và không bảo đảm phần mã không được chạm tới là an toàn. Vì vậy, cần có cơ chế quản lý overall risk song song.

## 6. Khi nào nên chọn gate trên toàn bộ mã?

Overall-code gate phù hợp khi:

- Dự án mới, baseline sạch hoặc nợ chất lượng thấp.
- Một thành phần có yêu cầu chất lượng tổng thể nghiêm ngặt.
- Tổ chức có chính sách bắt buộc toàn bộ module phải đáp ứng ngưỡng.
- Nhóm đang thực hiện một đợt nâng chất lượng có phạm vi rõ ràng.
- Gate được dùng tại mốc phát hành hoặc kiểm tra định kỳ thay vì chặn mọi PR.

Lợi ích:

- Cho thấy trạng thái tổng thể của repository.
- Không để vấn đề cũ biến mất khỏi báo cáo.
- Hỗ trợ đặt mục tiêu giảm nợ kỹ thuật.
- Phù hợp với đánh giá readiness trước phát hành.

Rủi ro khi dùng overall gate cho mọi PR:

- Một PR nhỏ có thể fail vì issue lịch sử không liên quan.
- Nhóm có thể phải sửa nhiều phần mã ngoài phạm vi thay đổi.
- Nếu nợ cũ lớn, gate có thể luôn đỏ và mất tác dụng cảnh báo.
- Nhóm dễ tìm cách tắt gate hoặc tạo ngoại lệ rộng để tiếp tục giao hàng.

Nếu muốn dùng overall gate, hãy xác nhận baseline đủ tốt hoặc có kế hoạch xử lý các vi phạm trước khi bật chế độ chặn.

## 7. Chiến lược kết hợp hai phạm vi

Trong nhiều repository, cách thực tế là dùng new-code gate làm điều kiện bắt buộc cho PR, đồng thời theo dõi overall measures như mục tiêu quản lý chất lượng.

Ví dụ:

| Lớp kiểm soát | Phạm vi | Cách dùng |
|---|---|---|
| PR quality gate | Mã mới | Điều kiện bắt buộc trước khi merge |
| Security/dependency review | Mã mới và thành phần liên quan | Kiểm tra rủi ro mới do thay đổi đưa vào |
| Scheduled full scan | Toàn bộ mã và dependency | Tìm vấn đề cũ và advisory mới |
| Overall quality dashboard | Toàn bộ mã | Theo dõi xu hướng, nợ kỹ thuật và module rủi ro |
| Release readiness | Toàn bộ artifact hoặc phạm vi phát hành | Xác nhận điều kiện phát hành theo chính sách |

Cách kết hợp này tránh việc một PR nhỏ phải gánh toàn bộ nợ lịch sử, đồng thời giữ cho vấn đề cũ luôn được nhìn thấy và có kế hoạch xử lý.

Có thể áp dụng một số điều kiện tổng thể riêng cho thành phần quan trọng. Ví dụ, một dịch vụ xử lý thanh toán có thể phải duy trì không có vulnerability nghiêm trọng đã xác nhận trên toàn bộ artifact, trong khi coverage và duplication của PR vẫn được đánh giá trên mã mới. Điều kiện cụ thể phải dựa trên rủi ro và khả năng đo của công cụ.

## 8. Cách đặt ngưỡng và chuyển đổi từ overall sang new code

Không nên thay đổi phạm vi gate một cách đột ngột. Một quá trình chuyển đổi có kiểm soát có thể gồm:

### Bước 1: Đo hiện trạng

Chạy phân tích đầy đủ trên nhánh chính và ghi nhận:

- Overall coverage, duplication và các measure liên quan.
- Số issue theo loại và severity.
- Các module có nợ kỹ thuật hoặc rủi ro cao.
- Phạm vi file được phân tích và những vùng bị loại trừ.
- Baseline hiện tại và chất lượng dữ liệu test.

### Bước 2: Xác định mục tiêu cho mã mới

Chọn các điều kiện mà nhóm có thể kiểm soát trong mỗi PR. Ví dụ:

- Không thêm blocker hoặc vulnerability mới thuộc nhóm cần chặn.
- Coverage trên mã mới đạt ngưỡng có thể thực thi.
- Duplication trên mã mới không vượt giới hạn.
- Các ngoại lệ phải có owner và thời hạn.

Các con số cần dựa trên dữ liệu thực tế, không sao chép máy móc từ dự án khác.

### Bước 3: Chạy thử và quan sát

Trong giai đoạn đầu, có thể hiển thị kết quả gate nhưng chưa dùng để chặn merge, nếu nền tảng hỗ trợ chế độ quan sát. Theo dõi:

- Bao nhiêu PR fail và vì sao.
- Có cảnh báo sai hoặc thiếu dữ liệu không.
- Baseline có ổn định giữa các branch không.
- Thời gian CI có tăng đáng kể không.
- Nhóm có thể xử lý các finding mới trong nhịp phát triển hiện tại không.

### Bước 4: Bật gate cho PR

Khi kết quả đã đáng tin cậy, bật điều kiện new-code gate theo chính sách. Công bố ngưỡng, định nghĩa new code và quy trình ngoại lệ cho các nhóm liên quan.

### Bước 5: Lập kế hoạch cho nợ tổng thể

Dùng overall report để chia nợ cũ thành các nhóm theo rủi ro, module và chi phí sửa. Ưu tiên những vùng thường xuyên thay đổi, có ảnh hưởng nghiệp vụ lớn hoặc có finding bảo mật đáng kể.

### Bước 6: Nâng dần mục tiêu

Khi nhóm cải thiện test và giảm finding mới, có thể tăng ngưỡng coverage hoặc siết điều kiện duplication. Mọi thay đổi cần có ngày hiệu lực và so sánh kết quả trước/sau trên cùng baseline nếu có thể.

## 9. Ví dụ tính và diễn giải điều kiện

Giả sử một PR sửa module tính phí. Nhóm đặt gate trên mã mới:

| Điều kiện | Ngưỡng |
|---|---:|
| New blocker issues | 0 |
| New critical vulnerabilities | 0 |
| New-code coverage | >= 80% |
| New-code duplication | <= 3% |

Kết quả phân tích của PR:

| Measure | Kết quả | Đánh giá |
|---|---:|---|
| New blocker issues | 0 | Đạt |
| New critical vulnerabilities | 0 | Đạt |
| New-code coverage | 84% | Đạt |
| New-code duplication | 2.1% | Đạt |

Gate trên mã mới đạt. Nhưng giả sử overall coverage của repository chỉ là 54% do nhiều module cũ chưa có test. Kết quả này không mâu thuẫn: PR hiện tại đáp ứng điều kiện của phần thay đổi, trong khi toàn hệ thống vẫn còn nợ kiểm thử.

Nhóm cần tiếp tục theo dõi overall coverage và lập kế hoạch bổ sung test cho module cũ. Không nên dùng trạng thái new-code gate passed để tuyên bố toàn bộ repository đã đạt mục tiêu coverage.

Ở PR tiếp theo, nếu new-code coverage là 72%, gate sẽ fail dù overall coverage có thể vẫn giữ nguyên 54%. Khi đó, tác giả cần bổ sung test cho phần thay đổi hoặc xác minh test report có đúng commit và phạm vi không.

## 10. Những rủi ro khi xác định sai phạm vi

### 10.1. Baseline không khớp với branch

Nếu nhánh đích sai hoặc merge base không chính xác, công cụ có thể tính quá nhiều hoặc quá ít dòng là mới. Kết quả gate khi đó không đại diện đúng PR.

### 10.2. Dữ liệu coverage không thuộc commit hiện tại

Một test report từ build trước có thể làm coverage tăng hoặc giảm sai lệch. Cần gắn report với đúng commit, build và lần chạy.

### 10.3. Thay đổi cấu hình loại trừ

Nếu nhóm thêm một thư mục vào exclusions, overall và new-code measures có thể thay đổi vì phạm vi phân tích thay đổi. Cần phân biệt biến động do mã với biến động do cấu hình.

### 10.4. Đổi định nghĩa new code mà không ghi nhận

Thay đổi ngày, phiên bản hoặc reference branch có thể làm một lượng lớn mã được phân loại lại. Điều này có thể làm gate chuyển trạng thái dù không có thay đổi source.

### 10.5. Chỉ nhìn trạng thái gate

Gate passed chỉ phản ánh điều kiện được cấu hình. Gate failed cần được phân tích theo từng điều kiện. Không nên bỏ qua issue ngoài gate hoặc xem gate là chứng nhận đầy đủ về chất lượng.

### 10.6. Không xử lý finding cũ

New-code gate có thể giữ PR xanh trong khi nợ cũ không giảm. Nếu không có owner, kế hoạch và mục tiêu overall, repository có thể tích lũy rủi ro ở những module ít thay đổi.

## 11. Xử lý khi measure thiếu hoặc không áp dụng

Một điều kiện gate có thể không được đánh giá vì thiếu test report, ngôn ngữ không được hỗ trợ, phạm vi mã quá nhỏ hoặc nền tảng không có measure tương ứng.

Nhóm cần xác định rõ trạng thái:

- **Có số liệu và đạt:** điều kiện được đánh giá và thỏa ngưỡng.
- **Có số liệu và không đạt:** điều kiện được đánh giá nhưng vi phạm ngưỡng.
- **Không có số liệu:** không đủ dữ liệu để đánh giá.
- **Không áp dụng:** measure không có ý nghĩa hoặc không được hỗ trợ cho phạm vi đó.

Không nên tự coi thiếu số liệu là 0 hoặc là passed. Ví dụ, không có coverage report không có nghĩa coverage bằng 100%. Chính sách CI cần quy định khi nào thiếu dữ liệu sẽ chặn merge, yêu cầu chạy lại pipeline hoặc được xử lý như ngoại lệ có thời hạn.

Với measure nhỏ hoặc dao động mạnh, nhóm cũng nên tránh đặt ngưỡng quá cứng mà không xem xét cách tính và độ ổn định. Một PR chỉ thêm vài dòng có thể có tỷ lệ coverage thay đổi lớn khi một nhánh chưa được test.

## 12. Checklist lựa chọn phạm vi gate

### Trước khi chọn phạm vi

- [ ] Đã xác định mục tiêu: ngăn vấn đề mới hay kiểm soát trạng thái tổng thể?
- [ ] Đã biết repository có bao nhiêu nợ chất lượng hiện hữu?
- [ ] Đã xác nhận cách nền tảng định nghĩa new code.
- [ ] Đã chọn baseline phù hợp với branch và quy trình phát hành.
- [ ] Đã xác minh phạm vi file, exclusions và dữ liệu build/test.

### Khi dùng new-code gate

- [ ] Các điều kiện liên quan trực tiếp đến phần thay đổi.
- [ ] PR được liên kết với đúng nhánh đích và commit.
- [ ] Finding mới và issue cũ được phân loại đúng.
- [ ] Có cơ chế theo dõi nợ kỹ thuật tổng thể.
- [ ] Dependency, secret và artifact cũ vẫn được kiểm tra theo chính sách riêng.

### Khi dùng overall-code gate

- [ ] Baseline tổng thể đủ tốt hoặc đã có kế hoạch xử lý vi phạm.
- [ ] Nhóm có owner cho các finding lịch sử.
- [ ] Điều kiện gate phù hợp với mức rủi ro của toàn thành phần.
- [ ] Có cách tránh chặn PR vì vấn đề không liên quan khi chính sách cho phép.
- [ ] Ngưỡng và ngoại lệ được rà soát định kỳ.

### Khi vận hành

- [ ] Gate được đánh giá trên đúng analysis và commit.
- [ ] Thiếu dữ liệu được thể hiện là chưa đánh giá, không tự động passed.
- [ ] Mọi thay đổi baseline hoặc threshold đều có ghi nhận.
- [ ] Overall measures được theo dõi song song với new-code measures.
- [ ] Các finding cũ có kế hoạch, người phụ trách và thời hạn phù hợp.

## 13. Nguyên tắc duy trì lâu dài

Phạm vi gate có thể thay đổi khi repository trưởng thành. Một dự án mới có thể bắt đầu bằng điều kiện tổng thể vì baseline còn sạch. Khi hệ thống lớn lên và tích lũy nợ kỹ thuật, nhóm có thể chuyển sang gate trên mã mới để duy trì tiêu chuẩn cho thay đổi. Khi nợ cũ được xử lý và measure tổng thể ổn định, nhóm có thể mở rộng một số điều kiện tổng thể trở lại.

Mọi lần chuyển đổi cần được xem là thay đổi chính sách: xác định mục tiêu, baseline, ngưỡng, người sở hữu, thời điểm áp dụng và cách theo dõi tác động. Nên lưu phiên bản cấu hình hoặc lịch sử thay đổi để giải thích vì sao gate của hai thời điểm khác nhau.

Một chiến lược bền vững thường kết hợp hai góc nhìn: dùng mã mới để kiểm soát chất lượng của từng PR và dùng toàn bộ mã để quản lý sức khỏe dài hạn của repository. Cách kết hợp này giúp nhóm cải tiến liên tục mà vẫn giữ được trách nhiệm với những rủi ro đã tồn tại.

## 14. Kết luận

Chọn điều kiện trên mã mới hay toàn bộ mã là quyết định về phạm vi và mục tiêu kiểm soát của quality gate. Mã mới phù hợp để ngăn nợ chất lượng tăng trong từng thay đổi; toàn bộ mã phù hợp để theo dõi và quản lý trạng thái chung của repository. Baseline chính xác là điều kiện quan trọng để new-code gate đưa ra kết quả đáng tin cậy.

Nhóm nên chọn measure và ngưỡng dựa trên dữ liệu, kiểm tra tính đầy đủ của report, duy trì backlog cho vấn đề cũ và ghi nhận mọi thay đổi chính sách. Khi kết hợp gate trên mã mới với việc theo dõi toàn bộ mã, continuous inspection vừa tạo phản hồi hữu ích ở commit và PR, vừa hỗ trợ cải thiện chất lượng phần mềm theo thời gian.
