# Thiết lập ngưỡng dựa trên rủi ro và dữ liệu thực tế

Quality Gate là tập hợp điều kiện dùng để quyết định một thay đổi có đủ tiêu chuẩn đi tiếp trong quy trình phát triển hay không. Gate thường kết hợp cảnh báo theo mức độ nghiêm trọng, coverage, duplication, complexity và các điều kiện khác của dự án. Khi gate được gắn với pull request (PR) hoặc pipeline CI, kết quả phân tích trở thành một phần của quyết định hợp nhất.

Một Quality Gate hữu ích cần phản ánh rủi ro mà sản phẩm phải kiểm soát và năng lực kiểm tra thực tế của nhóm. Ngưỡng đặt quá thấp có thể chặn liên tục bởi những vấn đề ít ảnh hưởng; ngưỡng đặt quá cao có thể để lọt lỗi hoặc tạo cảm giác an toàn giả. Vì vậy, hãy dùng lịch sử phân tích, quy mô mã, loại dữ liệu, mức độ phơi bày và các lỗi từng xảy ra để chọn ngưỡng. Không có một bộ số áp dụng tốt cho mọi repository.

## Quality Gate quyết định điều gì?

Quality Profile xác định rule và cách scanner phát hiện vấn đề. Quality Gate đọc kết quả phân tích cùng các chỉ số liên quan rồi đánh giá một tập điều kiện. Một gate có thể gồm nhiều điều kiện đồng thời; chỉ cần một điều kiện bắt buộc không đạt thì toàn gate có thể thất bại.

Ví dụ về các điều kiện thường gặp:

- Không có vulnerability hoặc bug mới ở mức nghiêm trọng đã quy định.
- Coverage của mã mới đạt mức tối thiểu.
- Duplication trên mã mới không vượt giới hạn.
- Không có hàm mới vượt ngưỡng complexity cần review.
- Báo cáo phân tích, test và SCM bắt buộc phải có dữ liệu hợp lệ.

Gate là chính sách chấp nhận thay đổi, không phải chứng nhận rằng toàn bộ phần mềm không có lỗi. Gate chỉ đánh giá các điều kiện đã cấu hình, trên phạm vi và dữ liệu mà công cụ thực sự nhận được. Một gate đạt không chứng minh mọi yêu cầu nghiệp vụ đã được kiểm thử hoặc mọi rủi ro đã được xem xét; review của con người, kiểm thử và kiểm tra bảo mật vẫn cần thiết.

| Thành phần | Vai trò | Câu hỏi cần trả lời |
|---|---|---|
| Rule | Phát hiện một mẫu vấn đề trong mã. | Có dấu hiệu lỗi, lỗ hổng hay code smell nào? |
| Quality Profile | Chọn rule, mức độ và tham số áp dụng. | Những tiêu chuẩn phân tích nào đang được dùng? |
| Metric | Đo một thuộc tính của phạm vi mã. | Coverage, duplication hoặc complexity đang ở mức nào? |
| Quality Gate | Đưa kết quả thành điều kiện đạt/trượt. | Thay đổi có đủ điều kiện hợp nhất hoặc phát hành? |

## Bắt đầu từ rủi ro của sản phẩm

Trước khi chọn ngưỡng, hãy xác định điều gì sẽ xảy ra nếu một vấn đề lọt qua. Một lỗi ở chức năng đăng nhập, phân quyền, thanh toán hoặc xử lý dữ liệu cá nhân thường có tác động lớn hơn một lỗi định dạng ở công cụ nội bộ. Mức độ quan trọng cũng phụ thuộc vào số người dùng, khả năng truy cập từ bên ngoài, loại dữ liệu và vai trò của module trong hệ thống.

Khi phân loại rủi ro, xem xét ít nhất các yếu tố sau:

- **Tác động:** nếu lỗi xảy ra, có thể làm sai dữ liệu, gián đoạn dịch vụ, mất quyền truy cập, lộ thông tin hoặc gây tổn thất cho người dùng ở mức nào?
- **Khả năng xảy ra:** có đường thực thi thực tế không, điều kiện kích hoạt phổ biến hay hiếm, và đầu vào có thể bị tác động từ bên ngoài không?
- **Mức phơi bày:** thành phần có được truy cập công khai, nhận dữ liệu không tin cậy hay chạy trong vùng mạng hạn chế?
- **Độ nhạy dữ liệu:** module có xử lý thông tin cá nhân, bí mật, thông tin xác thực hoặc giao dịch quan trọng không?
- **Khả năng phát hiện và phục hồi:** test, giám sát và cơ chế rollback có thể phát hiện hoặc giới hạn hậu quả nhanh đến đâu?
- **Phạm vi thay đổi:** PR thay đổi một hàm nhỏ hay tác động đến nhiều module, API và luồng dữ liệu?

Từ đó, nhóm có thể xác định các vùng cần gate nghiêm ngặt hơn. Chẳng hạn, module xác thực và phân quyền có thể yêu cầu không có vulnerability nghiêm trọng mới, có test cho các nhánh từ chối truy cập và bắt buộc reviewer chuyên môn. Một công cụ nội bộ ít phơi bày có thể tập trung vào việc không tạo thêm lỗi nghiêm trọng và giữ khả năng bảo trì ổn định.

Không nên biến đánh giá rủi ro thành một điểm số duy nhất nếu không có mô hình được thống nhất. Ma trận tác động và khả năng xảy ra thường đủ để xác định nhóm điều kiện bắt buộc, ngưỡng cần theo dõi và người có quyền chấp nhận ngoại lệ.

## Dùng dữ liệu thực tế để chọn ngưỡng

Ngưỡng cần có căn cứ. Trước khi đặt giá trị, hãy thu thập dữ liệu từ nhiều PR và snapshot đại diện cho hoạt động bình thường của dự án. Một lần chạy hoặc một module nhỏ có thể không phản ánh được quy mô và biến động thực tế.

Nguồn dữ liệu hữu ích gồm:

- Phân bố coverage, duplication và complexity theo module, ngôn ngữ và loại mã.
- Số lượng bug, vulnerability và code smell mới theo severity.
- Tỷ lệ cảnh báo được xác nhận, false positive và accepted risk.
- Các lỗi được phát hiện sau khi hợp nhất hoặc sau phát hành, cùng nguyên nhân gốc.
- Thời gian xử lý findings và khả năng review của nhóm.
- Tỷ lệ pipeline thất bại do lỗi sản phẩm, dữ liệu thiếu hoặc hạ tầng.
- Quy mô PR, số file thay đổi và mức độ biến động của từng module.

Hãy kiểm tra chất lượng dữ liệu trước khi dùng để hiệu chỉnh ngưỡng. Coverage cần báo cáo test khớp commit; duplication cần phạm vi file ổn định; complexity phải dùng cùng loại đo; findings cần cùng rule profile hoặc phải đánh dấu thời điểm cấu hình thay đổi. Nếu dữ liệu đầu vào thiếu hoặc không cùng định nghĩa, phép tính thống kê sẽ dẫn tới ngưỡng không đáng tin.

### Dùng baseline để hiểu mức hiện tại

Baseline là mốc mô tả trạng thái hiện tại của mã và quy trình đo. Nó giúp nhóm biết mức coverage, duplication, complexity và findings đang ở đâu trước khi áp dụng gate. Baseline không phải mục tiêu cuối cùng và cũng không phải lý do để chấp nhận mã mới tiếp tục làm xấu chất lượng.

Với repository có nhiều nợ kỹ thuật, hãy tách mã cũ và mã mới. Đặt gate chủ yếu lên phần mã mới giúp nhóm ngăn nợ kỹ thuật tăng thêm mà không buộc một PR nhỏ phải sửa toàn bộ vấn đề lịch sử. Các vấn đề cũ có rủi ro cao vẫn cần được quản lý trong backlog và xử lý theo chính sách bảo mật hoặc vận hành.

Khi xác định new code, cần biết công cụ đang dùng nhánh đích, merge base, lần phát hành trước hay khoảng thời gian nào làm mốc. Nếu phạm vi mã mới tính sai, gate có thể đánh giá thiếu hoặc thừa. Ghi lại commit và định nghĩa baseline cho mỗi kết quả.

## Chọn ngưỡng theo từng loại chỉ số

Không nên dùng cùng một kiểu ngưỡng cho mọi metric. Mỗi chỉ số có đơn vị, mẫu số và cách diễn giải riêng.

### Bug và vulnerability

Với lỗi có tác động lớn, nhóm thường đặt điều kiện không có finding mới ở mức nghiêm trọng đã xác định. Đây là điều kiện chặn có căn cứ khi rule và profile đủ tin cậy, dữ liệu phân tích đầy đủ và có quy trình xử lý ngoại lệ rõ ràng.

Không nên đặt điều kiện “không có bất kỳ cảnh báo nào” nếu profile còn nhiều rule tạo nhiễu hoặc nếu mọi code smell đều bị coi là lỗi nghiêm trọng. Hãy phân loại theo loại finding và severity, xác minh false positive, đồng thời quy định ai có quyền chấp nhận rủi ro. Một vulnerability đã xác nhận cần được xử lý theo chính sách bảo mật ngay cả khi nó nằm trong mã cũ.

### Coverage

Coverage có thể đo theo dòng, nhánh hoặc điều kiện. Hãy chọn đúng loại metric phù hợp với mục tiêu và giữ nguyên định nghĩa giữa các snapshot. Với gate cho mã mới, công thức line coverage có thể là:

\[
Coverage_{new}=\frac{CoveredLines_{new}}{ExecutableLines_{new}}\times100\%
\]

Ngưỡng tối thiểu nên được xác định từ mức coverage hiện có, loại module, rủi ro của logic mới và khả năng viết test có ý nghĩa. Một module xử lý quyền truy cập hoặc giao dịch có thể cần kiểm thử nhánh và trường hợp lỗi sâu hơn một module chuyển đổi dữ liệu đơn giản.

Coverage cao không tự chứng minh test tốt. Gate về coverage nên đi kèm yêu cầu test xác nhận hành vi, dữ liệu biên và nhánh lỗi. Không nên tăng phần trăm bằng cách thêm test chỉ chạy qua dòng mã mà không kiểm tra kết quả.

### Duplication

Duplication thường được đo bằng số dòng hoặc tỷ lệ mã trùng lặp trong phạm vi. Ngưỡng tối đa nên xét cấu trúc dự án, mã sinh tự động, file cấu hình và cách công cụ nhận diện khối trùng lặp. Với mã mới, gate có thể ngăn duplication tăng quá mức đã thống nhất.

Không nên áp một tỷ lệ duy nhất cho mọi loại repository nếu cách đo hoặc loại mã khác nhau. Một đoạn giống nhau giữa hai miền nghiệp vụ độc lập có thể được giữ riêng; mã sinh tự động có thể được loại trừ theo chính sách. Hãy xem findings cụ thể trước khi quyết định refactor.

### Complexity

Complexity thường được đo theo hàm hoặc phương thức. Có thể đặt ngưỡng tối đa cho từng hàm mới, hoặc yêu cầu review khi hàm vượt mức nhất định. Cần phân biệt cyclomatic complexity với cognitive complexity vì chúng đo những khía cạnh khác nhau.

Trung bình complexity toàn module không nên là điều kiện duy nhất. Nhiều hàm đơn giản có thể che giấu một hàm rất phức tạp. Hãy xem số hàm vượt ngưỡng, giá trị lớn nhất và phân bố. Ngưỡng nên được hiệu chỉnh theo ngôn ngữ, framework và dữ liệu của dự án.

### Dữ liệu phân tích và test bắt buộc

Gate chỉ có ý nghĩa khi dữ liệu đầu vào hợp lệ. Nếu báo cáo coverage bắt buộc không tồn tại, scanner không đọc được mã nguồn hoặc kết quả gắn với commit cũ, không thể coi metric là đạt chỉ vì không có cảnh báo. Hãy phân biệt trạng thái đạt, không đạt và chưa đủ dữ liệu.

Với điều kiện bắt buộc, nhóm cần quy định cách xử lý trạng thái chưa đủ dữ liệu: pipeline có thể thất bại hoặc giữ trạng thái chờ để không cho hợp nhất cho đến khi có báo cáo hợp lệ. Không tự động thay giá trị thiếu bằng 0 hoặc 100%. Với bước không áp dụng, phải có quy tắc rõ ràng và bằng chứng phạm vi không cần metric đó.

## Ví dụ minh họa một bộ ngưỡng theo rủi ro

Giả sử một dịch vụ xử lý đơn hàng có endpoint công khai và lưu dữ liệu khách hàng. Nhóm xem lịch sử PR, test và sự cố, sau đó đề xuất bộ điều kiện dưới đây cho mã mới. Các con số chỉ là ví dụ để minh họa cách ra quyết định; mỗi nhóm cần hiệu chỉnh từ dữ liệu của chính mình.

| Điều kiện | Ngưỡng minh họa | Căn cứ cần xác nhận |
|---|---|---|
| Bug mới nghiêm trọng | Không có finding mới ở mức blocker/critical theo phân loại của công cụ. | Rule được kiểm tra, cảnh báo sai có quy trình xác minh và dữ liệu phân tích đầy đủ. |
| Vulnerability mới nghiêm trọng | Không có finding mới đã xác nhận ở mức high/critical. | Đánh giá mức phơi bày và luồng dữ liệu; ngoại lệ do người có thẩm quyền bảo mật phê duyệt. |
| Line coverage mã mới | Tối thiểu 80%. | Baseline test hiện có và khả năng bao phủ các nhánh nghiệp vụ của module. |
| Duplication mã mới | Không vượt 3%. | Phạm vi file, cách công cụ đếm khối trùng lặp và mã được loại trừ. |
| Complexity mỗi hàm mới | Hàm vượt 15 điểm cần review và giải trình hoặc refactor. | Phân bố complexity lịch sử và khả năng kiểm thử của các hàm trong module. |
| Báo cáo bắt buộc | Phải có test và coverage report khớp commit. | Log CI xác nhận report được tạo và nhập thành công. |

Với module phân quyền hoặc thanh toán, nhóm có thể thêm điều kiện test cho nhánh từ chối truy cập và review bắt buộc bởi owner chuyên môn. Với module ít rủi ro hơn, một số ngưỡng có thể khác, nhưng mọi khác biệt cần được ghi rõ.

Giả sử một PR đạt coverage 84%, duplication 2%, không có vulnerability mới và tất cả báo cáo hợp lệ. Tuy nhiên, một hàm mới có complexity 19. Gate có thể đánh dấu điều kiện complexity cần review thay vì tự động bỏ qua. Reviewer kiểm tra hàm đó có quá nhiều trách nhiệm hay nhánh khó hiểu không; nếu có thể tách an toàn, yêu cầu sửa. Nếu có lý do kỹ thuật giữ nguyên, cần ghi nhận giải trình theo chính sách. Cách này biến ngưỡng thành điểm kiểm soát có ý nghĩa thay vì chỉ một con số trên dashboard.

## Hiệu chỉnh ngưỡng bằng lịch sử và kết quả

Một quy trình hiệu chỉnh thực tế có thể gồm các bước:

1. **Thu thập snapshot đại diện:** lấy dữ liệu từ nhiều PR, nhiều module và một số lần phát hành. Loại bỏ hoặc đánh dấu các lần chạy thiếu dữ liệu và các thay đổi cấu hình lớn.
2. **Phân tích phân bố:** xem coverage, duplication, complexity và findings theo module, ngôn ngữ, loại mã và rủi ro. Xác định các giá trị điển hình, phần đuôi và các ngoại lệ.
3. **Đối chiếu sự cố:** xem những lỗi lọt qua có liên quan đến metric hoặc rule nào không. Kiểm tra xem ngưỡng hiện tại có thể phát hiện sớm hơn hay không.
4. **Đề xuất điều kiện:** chọn các điều kiện bắt buộc có tác động cao và các ngưỡng cải thiện dần cho metric bảo trì.
5. **Mô phỏng trên dữ liệu cũ:** chạy gate mới trên các PR hoặc snapshot trước đó để biết tỷ lệ chặn, nguyên nhân và khối lượng xử lý dự kiến.
6. **Thử nghiệm có kiểm soát:** bật chế độ cảnh báo hoặc áp dụng cho một số repository/nhóm trước khi chặn toàn bộ.
7. **Đánh giá kết quả:** theo dõi số lỗi mới, cảnh báo sai, thời gian xử lý, thời gian CI và số PR bị chặn không hợp lý.
8. **Phê duyệt và ghi phiên bản:** lưu ngưỡng, lý do, dữ liệu tham chiếu, phạm vi áp dụng, người phê duyệt và ngày hiệu lực.
9. **Xem lại định kỳ:** cập nhật khi kiến trúc, mức rủi ro, công cụ, baseline hoặc năng lực kiểm thử thay đổi.

Nếu gate chặn quá nhiều PR vì một điều kiện không có ý nghĩa, hãy tìm nguyên nhân từ dữ liệu và rule. Có thể ngưỡng chưa phù hợp, báo cáo bị thiếu, module bị phân loại sai hoặc rule tạo quá nhiều false positive. Điều chỉnh phải dựa trên phân tích nguyên nhân; không nên hạ ngưỡng ngay chỉ để giải phóng hàng đợi PR.

## Phân biệt điều kiện bắt buộc và mục tiêu cải thiện

Không phải metric nào cũng cần trở thành điều kiện chặn. Có thể chia thành ba nhóm:

| Nhóm | Mục đích | Cách áp dụng |
|---|---|---|
| **Bắt buộc (blocking)** | Kiểm soát rủi ro không thể chấp nhận hoặc dữ liệu bắt buộc. | Không đạt thì PR không được hợp nhất, trừ ngoại lệ theo thẩm quyền. |
| **Cảnh báo (advisory)** | Cho nhóm biết xu hướng hoặc vấn đề cần review nhưng chưa đủ căn cứ chặn tự động. | Hiển thị cảnh báo, gắn owner hoặc tạo ticket. |
| **Mục tiêu cải thiện (target)** | Nâng chất lượng dần theo kế hoạch. | Theo dõi theo kỳ, đặt mục tiêu theo module hoặc milestone. |

Ví dụ, không có vulnerability nghiêm trọng mới có thể là điều kiện bắt buộc; complexity tăng nhẹ có thể là cảnh báo cần reviewer xem; giảm duplication của module cũ có thể là mục tiêu theo quý. Phân loại này giúp gate tập trung vào rủi ro và tránh biến mọi chỉ số thành rào cản.

## Thiết kế Quality Gate cho mã mới và mã cũ

Với repository có lịch sử lâu năm, áp gate nghiêm ngặt lên toàn bộ mã có thể khiến hầu hết PR đều thất bại vì nợ kỹ thuật cũ. Một cách tiếp cận thực tế là:

- Đặt điều kiện chính lên mã mới hoặc mã được thay đổi trong PR.
- Giữ baseline để theo dõi toàn bộ mã và xác định khu vực cần cải thiện.
- Lập kế hoạch riêng cho findings cũ có severity cao, đặc biệt là vấn đề bảo mật.
- Khi một module cũ được sửa, tránh làm tăng thêm nợ kỹ thuật và xem xét cải thiện phần liên quan.
- Đặt ngưỡng bổ sung cho module quan trọng theo mức rủi ro.

Không nên dùng “new code only” để trì hoãn vô thời hạn một lỗ hổng đã biết. Gate cho PR và quy trình quản lý lỗ hổng tồn đọng là hai cơ chế bổ sung nhau. Vấn đề cũ nghiêm trọng cần owner, thời hạn và biện pháp giảm thiểu rõ ràng.

## Đưa Quality Gate vào CI và pull request

Pipeline cần chạy kiểm thử, thu thập báo cáo, phân tích mã và chờ kết quả gate trước khi báo trạng thái cuối. Pseudocode minh họa:

```yaml
pull_request:
  steps:
    - run: checkout-source-and-target-history
    - run: run-tests-and-export-coverage
    - run: verify-required-reports
    - run: run-code-quality-analysis
    - run: verify-analysis-commit-and-scope
    - run: wait-for-quality-gate
```

Các lệnh trên chỉ mô tả thứ tự logic, không phải cú pháp dùng trực tiếp cho một nền tảng CI cụ thể. Bước `wait-for-quality-gate` cần trả trạng thái thất bại khi điều kiện bắt buộc không đạt hoặc dữ liệu bắt buộc chưa hợp lệ. Kết quả cần gắn với đúng source SHA và PR; nếu có commit mới, trạng thái cũ phải được xem là hết hiệu lực hoặc cần phân tích lại.

Trong giao diện PR, nên hiển thị lý do gate thất bại, metric thực tế, ngưỡng yêu cầu và liên kết tới finding. Thông báo “Quality Gate failed” mà không có điều kiện cụ thể khiến người viết mất thời gian tìm nguyên nhân. Với gate đạt, vẫn cần reviewer xác nhận những vấn đề cần đánh giá thủ công.

## Ngoại lệ và quyền phê duyệt

Có trường hợp cần tiếp tục dù một điều kiện chưa đạt, ví dụ sự cố khẩn cấp, giới hạn kỹ thuật tạm thời hoặc finding đã được xác định là false positive. Ngoại lệ phải được kiểm soát:

- Nêu điều kiện gate chưa đạt và bằng chứng liên quan.
- Ghi lý do cần ngoại lệ và tác động nếu tiếp tục.
- Chỉ định người có thẩm quyền phê duyệt theo mức rủi ro.
- Xác định phạm vi và thời hạn ngoại lệ; tránh miễn trừ toàn repository nếu chỉ một module bị ảnh hưởng.
- Ghi biện pháp giảm thiểu, owner và kế hoạch xử lý tiếp theo.
- Lưu dấu vết phê duyệt trong PR hoặc hệ thống quản lý rủi ro.

Không nên cho phép người viết tự bỏ qua mọi gate mà không có kiểm soát. Với vulnerability nghiêm trọng, cần theo quy trình bảo mật và quản lý sự cố của tổ chức. Một ngoại lệ hợp lệ không làm cho metric trở thành đạt; báo cáo cần giữ rõ trạng thái thực và lý do quyết định.

## Những sai lầm thường gặp khi đặt ngưỡng

- **Sao chép ngưỡng từ dự án khác:** khác ngôn ngữ, quy mô và rủi ro nên số liệu không tương đương.
- **Dùng một phần trăm cho mọi module:** module có mẫu số, chức năng và mức độ quan trọng khác nhau.
- **Lấy coverage làm thước đo duy nhất:** test có thể chạy qua mã nhưng không kiểm tra hành vi đúng.
- **Dùng trung bình complexity để che điểm nóng:** một hàm rất phức tạp có thể bị che bởi nhiều hàm đơn giản.
- **Chặn mọi code smell:** nhiều smell cần review và ưu tiên, nhưng không phải tất cả đều có cùng rủi ro.
- **Coi dữ liệu thiếu là đạt:** scanner không đọc mã hoặc không nhập report thì gate chưa có đủ căn cứ.
- **Thay ngưỡng mà không lưu phiên bản:** làm mất khả năng giải thích xu hướng trước/sau.
- **Hạ điều kiện khi pipeline đỏ:** giải quyết triệu chứng mà không điều tra nguyên nhân tạo ra cảnh báo.
- **Không có owner cho ngoại lệ:** rủi ro bị chấp nhận nhưng không ai chịu trách nhiệm xem lại.

## Checklist thiết lập Quality Gate

- [ ] Rủi ro sản phẩm, dữ liệu và mức phơi bày của module đã được xác định.
- [ ] Metric có định nghĩa, đơn vị, phạm vi và nguồn dữ liệu rõ ràng.
- [ ] Baseline được tạo từ snapshot hợp lệ và có thể truy vết.
- [ ] Ngưỡng được chọn dựa trên lịch sử, phân bố và các lỗi từng xảy ra.
- [ ] Mã mới và mã cũ được xử lý theo chính sách phù hợp.
- [ ] Điều kiện bắt buộc được tách khỏi cảnh báo và mục tiêu cải thiện.
- [ ] Quy tắc xử lý dữ liệu thiếu hoặc không áp dụng được xác định.
- [ ] Tác động của gate mới đã được mô phỏng hoặc thử nghiệm trên phạm vi nhỏ.
- [ ] CI gắn kết quả với đúng commit và giải thích rõ điều kiện thất bại.
- [ ] Ngoại lệ có người phê duyệt, phạm vi, thời hạn và owner.
- [ ] Gate được xem lại định kỳ khi rủi ro hoặc dữ liệu thay đổi.

Thiết lập ngưỡng dựa trên rủi ro và dữ liệu thực tế giúp Quality Gate trở thành công cụ ra quyết định đáng tin cậy. Hãy xác định hậu quả cần ngăn chặn, hiểu chất lượng dữ liệu, dùng baseline để đặt mục tiêu cho mã mới và hiệu chỉnh ngưỡng bằng lịch sử cùng kết quả thực tế. Khi phân biệt điều kiện bắt buộc với mục tiêu cải thiện, xử lý rõ trạng thái thiếu dữ liệu và quản lý ngoại lệ có trách nhiệm, nhóm có thể giữ chất lượng ổn định qua từng commit và PR mà vẫn duy trì nhịp phát triển hợp lý.
