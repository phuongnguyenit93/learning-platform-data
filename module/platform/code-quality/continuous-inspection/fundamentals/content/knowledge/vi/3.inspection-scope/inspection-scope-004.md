# Phân biệt quét toàn bộ mã và đánh giá phần thay đổi

Một dự án có thể đã tích lũy nhiều vấn đề chất lượng qua nhiều năm. Nếu mỗi pull request (PR) đều phải xử lý toàn bộ vấn đề cũ, nhóm khó duy trì nhịp phát triển. Nếu chỉ kiểm tra những dòng vừa sửa, nhóm lại có thể bỏ qua rủi ro nằm ở các phần mã liên quan hoặc không nhận ra chất lượng tổng thể đang suy giảm. Vì vậy, continuous inspection cần phối hợp hai phạm vi: quét toàn bộ mã để hiểu sức khỏe của codebase và đánh giá phần thay đổi để ngăn vấn đề mới đi vào nhánh chính.

Trong phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, bài học này giải thích cách chọn phạm vi phân tích, xác định baseline, áp dụng rule và quality profile nhất quán, đặt quality gate cho mã mới và đọc các chỉ số coverage, duplication, complexity theo đúng phạm vi. Mục tiêu là giúp nhóm phát hiện nợ kỹ thuật hiện có, kiểm soát rủi ro của từng thay đổi và cải tiến chất lượng dựa trên bằng chứng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt quét toàn bộ codebase với phân tích phần mã được thay đổi.
- Giải thích lợi ích và giới hạn của từng phạm vi kiểm tra.
- Phân biệt phạm vi chạy phân tích với phạm vi dùng để đánh giá quality gate.
- Chọn baseline phù hợp cho PR và giữ baseline nhất quán giữa các lần chạy.
- Đọc coverage, duplication, complexity và issue theo phạm vi tổng thể hoặc mã mới.
- Thiết kế quy trình kết hợp kiểm tra trong PR với quét định kỳ trên nhánh chính.

## 2. Hai phạm vi kiểm tra

### Quét toàn bộ mã (full-code scan)

Quét toàn bộ mã là chạy phân tích trên tất cả tệp thuộc phạm vi dự án đã cấu hình. Phạm vi thường gồm mã nguồn do nhóm duy trì; có thể bao gồm mã kiểm thử tùy chính sách và khả năng của công cụ. Những thư mục như mã sinh tự động, thư viện bên thứ ba hoặc đầu ra build thường được xử lý theo quy tắc riêng để tránh báo cáo nhiễu.

Quét toàn bộ giúp trả lời câu hỏi: **Codebase hiện có sức khỏe như thế nào?** Kết quả có thể cho thấy các issue đã tồn tại từ trước, khu vực có duplication cao, thành phần có complexity lớn hoặc mức coverage tổng thể thấp.

### Đánh giá phần thay đổi (changed-code analysis)

Đánh giá phần thay đổi tập trung vào tệp hoặc dòng mã được thêm, sửa trong một thay đổi cụ thể, chẳng hạn commit, PR hoặc nhóm commit kể từ một mốc tham chiếu. Công cụ có thể chỉ phân tích phần thay đổi, hoặc vẫn phân tích đủ ngữ cảnh dự án nhưng chỉ tính một số điều kiện chất lượng trên mã mới. Cách triển khai phụ thuộc công cụ và cấu hình.

Phạm vi này trả lời câu hỏi: **Thay đổi hiện tại có đưa thêm vấn đề vào dự án không?** Nhóm có thể kiểm tra issue mới, coverage của mã mới, duplication mới và độ phức tạp phát sinh từ thay đổi.

### So sánh nhanh

| Khía cạnh | Quét toàn bộ mã | Đánh giá phần thay đổi |
|---|---|---|
| Phạm vi | Toàn bộ tệp thuộc phạm vi dự án đã cấu hình. | Tệp hoặc dòng mã liên quan đến commit/PR so với baseline. |
| Mục đích | Đo sức khỏe hiện tại và phát hiện nợ kỹ thuật tích lũy. | Ngăn thay đổi mới làm chất lượng xấu đi. |
| Thời điểm phù hợp | Lần đầu thiết lập, trên nhánh chính, theo lịch hoặc trước mốc phát hành. | Trong IDE, trước commit, trong PR và khi kiểm tra một commit. |
| Kết quả nổi bật | Chỉ số tổng thể và danh sách vấn đề trên toàn codebase. | Vấn đề và chỉ số gắn với phần mã mới hoặc phần thay đổi. |
| Ưu điểm | Có góc nhìn rộng; tìm được vấn đề nằm ngoài diff hiện tại. | Phản hồi tập trung, thường ít nhiễu hơn khi dự án có nhiều nợ kỹ thuật cũ. |
| Giới hạn | Có thể tốn thời gian và tạo nhiều cảnh báo cũ cần phân loại. | Phụ thuộc baseline và dữ liệu SCM; có thể bỏ sót vấn đề cũ hoặc tác động rộng hơn diff. |

Hai phạm vi phục vụ hai mục đích bổ sung cho nhau. Một nhóm chỉ quét toàn bộ có thể bị quá tải bởi nợ kỹ thuật cũ. Một nhóm chỉ đánh giá phần thay đổi có thể duy trì PR sạch nhưng không biết codebase đang có những khu vực rủi ro nào.

## 3. Phân biệt phạm vi chạy phân tích và phạm vi đánh giá

Đây là điểm dễ gây nhầm lẫn. **Phạm vi chạy phân tích** mô tả công cụ thực sự đọc và phân tích những tệp hoặc dữ liệu nào. **Phạm vi đánh giá** mô tả tập kết quả được dùng để tính chỉ số hoặc quyết định quality gate.

Ví dụ, pipeline PR có thể cần tải và phân tích toàn bộ dự án để hiểu quan hệ giữa các module, resolve kiểu dữ liệu hoặc xây dựng dependency graph. Tuy nhiên, quality gate có thể chỉ áp dụng điều kiện coverage, duplication và issue mới cho phần mã thay đổi. Ngược lại, một công cụ có thể chạy chế độ incremental trên một tập tệp giới hạn và chỉ phát ra kết quả cho những tệp đó.

Vì vậy, khi đọc cấu hình hoặc báo cáo, hãy xác định riêng hai câu hỏi:

1. Công cụ đã phân tích những gì để có đủ ngữ cảnh và tạo ra phát hiện?
2. Những phát hiện hoặc chỉ số nào được tính vào quality gate của lần chạy này?

Không nên kết luận rằng một báo cáo “chỉ kiểm tra mã mới” chỉ vì quality gate chỉ xét mã mới. Tương tự, việc công cụ phân tích toàn dự án không có nghĩa mọi issue cũ đều phải chặn PR. Cần đọc rõ điều kiện gate và cách công cụ xác định mã mới.

```mermaid
flowchart TD
    A[Thay đổi trong PR] --> B[CI lấy mã và cấu hình dự án]
    B --> C[Phạm vi chạy phân tích]
    C --> D[Phát hiện và chỉ số]
    D --> E[Áp dụng baseline để xác định mã mới]
    E --> F[Phạm vi đánh giá của quality gate]
    F --> G{Gate đạt?}
    G -- Có --> H[Tiếp tục review và merge theo quy trình]
    G -- Không --> I[Phân loại và xử lý vấn đề mới]
```

## 4. Khi nào cần quét toàn bộ mã?

Quét toàn bộ đặc biệt hữu ích trong các tình huống sau:

- **Thiết lập continuous inspection lần đầu.** Nhóm cần biết hiện trạng trước khi đặt mục tiêu cải tiến.
- **Đánh giá nhánh chính.** Sau khi nhiều PR được hợp nhất, một lần quét đầy đủ giúp cập nhật bức tranh chất lượng của codebase.
- **Theo dõi theo lịch.** Quét định kỳ có thể phát hiện vấn đề do cấu hình, dependency hoặc phạm vi mã thay đổi mà từng PR riêng lẻ không thể hiện đầy đủ.
- **Trước phát hành hoặc thay đổi lớn.** Nhóm cần xem lại những khu vực có rủi ro, nợ kỹ thuật và các điều kiện chất lượng quan trọng.
- **Điều tra một xu hướng bất thường.** Khi coverage giảm, duplication tăng hoặc complexity tập trung ở một module, quét toàn bộ cung cấp dữ liệu để xác định vùng cần xem xét.

### Thiết lập baseline ban đầu

Khi chạy lần đầu, báo cáo có thể chứa nhiều issue đã tồn tại. Không nên vội đặt quality gate yêu cầu toàn bộ issue cũ phải biến mất trước khi nhóm có thể tiếp tục phát triển. Thay vào đó:

1. Chạy full scan với đúng phạm vi source, test và cấu hình dự án.
2. Kiểm tra các rule đang bật trong quality profile và xác nhận chúng phù hợp với ngôn ngữ, framework và tiêu chuẩn nhóm.
3. Phân loại vấn đề theo loại, mức độ, module và rủi ro.
4. Xác định các vấn đề cần sửa ngay, các vấn đề có thể lên kế hoạch và các phát hiện cần xác minh.
5. Ghi nhận baseline theo cơ chế của công cụ và xác định cách theo dõi nợ kỹ thuật cũ.
6. Đặt gate cho mã mới để ngăn phát sinh thêm vấn đề trong khi nhóm xử lý dần phần còn lại.

Baseline không phải lý do để bỏ qua rủi ro nghiêm trọng. Những vấn đề bảo mật hoặc lỗi có tác động lớn vẫn cần được xử lý theo chính sách của tổ chức, dù chúng nằm trong mã cũ.

## 5. Khi nào cần đánh giá phần thay đổi?

Đánh giá phần thay đổi phù hợp với những điểm phản hồi gần hành động phát triển:

- **Trong IDE:** xem cảnh báo trên tệp hoặc vùng mã đang sửa để khắc phục sớm.
- **Trước commit:** kiểm tra diff đã stage, lint, test và các rule áp dụng cho phần thay đổi.
- **Trong PR:** so sánh nhánh nguồn với nhánh đích, hiển thị phát hiện mới và áp dụng quality gate.
- **Sau khi sửa theo review:** chạy lại phân tích để xác nhận cảnh báo đã được xử lý và không phát sinh vấn đề mới.

Phạm vi thay đổi thường được xác định từ hệ thống quản lý phiên bản (SCM), chẳng hạn Git. Với PR, công cụ cần biết nhánh đích và mốc chung giữa nhánh nguồn với nhánh đích. Nếu thiếu dữ liệu nhánh đích, clone quá nông hoặc metadata SCM không đầy đủ, công cụ có thể không xác định đúng tệp hoặc dòng mới.

Ví dụ minh họa để xem tệp thay đổi so với nhánh `main`:

```sh
git fetch origin
git diff --name-only origin/main...HEAD
git diff --unified=0 origin/main...HEAD
```

Lệnh đầu liệt kê tệp thay đổi; lệnh sau hiển thị diff với ngữ cảnh dòng tối thiểu. Cú pháp ba dấu chấm trong `git diff` so sánh nhánh hiện tại từ điểm chung của hai nhánh. Đây là cách kiểm tra phạm vi bằng Git, không thay thế việc cấu hình hoặc chạy công cụ phân tích chất lượng mã.

## 6. Baseline quyết định điều gì được xem là mã mới

Baseline là mốc tham chiếu để công cụ xác định thay đổi nào thuộc phạm vi mới. Một số công cụ cho phép chọn nhánh tham chiếu, phiên bản trước, mốc phát hành hoặc khoảng thời gian. Tên gọi và cách tính cụ thể khác nhau giữa các sản phẩm.

Với PR, baseline thường cần phản ánh trạng thái nhánh đích mà PR sẽ hợp nhất vào. Khi đó, phần thay đổi được xem xét là chênh lệch giữa nhánh nguồn và điểm chung phù hợp với nhánh đích. Với phân tích trên nhánh chính, nhóm có thể sử dụng một mốc phát hành hoặc cấu hình “new code period” do công cụ hỗ trợ.

Baseline cần ổn định và có thể giải thích. Nếu mỗi lần chạy dùng một mốc khác nhau, một issue có thể lúc được xem là mới, lúc lại thành cũ. Điều đó làm kết quả giữa PR và giữa các thời điểm không còn so sánh được.

### Kiểm tra baseline trước khi tin vào kết quả

- Nhánh tham chiếu có đúng là nhánh đích của PR không?
- CI có lấy đủ lịch sử và ref cần thiết từ SCM không?
- Có commit merge hoặc rebase làm thay đổi điểm chung giữa hai nhánh không?
- Công cụ đang dùng diff của PR, mốc phiên bản hay khoảng thời gian nào?
- Kết quả trên PR và kết quả sau merge có đang sử dụng hai định nghĩa “mã mới” khác nhau không?

Khi baseline không đúng, báo cáo có thể bỏ sót issue mới hoặc gán nhầm issue cũ thành mới. Trước khi sửa rule hay tạo ngoại lệ, hãy xác minh baseline và dữ liệu SCM.

## 7. Áp dụng rule, quality profile và quality gate nhất quán

Rule định nghĩa điều kiện cần phát hiện. Quality profile chọn tập rule áp dụng cho ngôn ngữ hoặc phạm vi dự án. Quality gate quyết định kết quả có đạt các điều kiện chất lượng hay không.

Để kết quả full scan và changed-code analysis có thể so sánh:

- Dùng cùng quality profile hoặc có lý do rõ ràng khi profile khác nhau.
- Giữ phiên bản rule và cấu hình quan trọng nhất quán giữa IDE, CI và nhánh chính.
- Quy định rõ thư mục source, test, generated code, vendor và build output.
- Xác định cách xử lý file mới, file đổi tên, file bị xóa và thay đổi cấu hình.
- Ghi lại ngoại lệ cùng lý do, người phê duyệt và thời điểm xem xét lại.

Phạm vi source và test cần được định nghĩa rõ. Mã kiểm thử có thể cần được phân tích để phát hiện lỗi hoặc vấn đề bảo trì, nhưng thường có cách tính coverage khác với mã sản phẩm. Mã sinh tự động và thư viện bên thứ ba có thể tạo nhiều cảnh báo mà nhóm không trực tiếp kiểm soát; nếu loại trừ, hãy ghi rõ tiêu chí và bảo đảm việc loại trừ không che mất mã do nhóm duy trì.

### Quality gate cho mã mới

Một quality gate trên mã mới có thể yêu cầu:

- Không phát sinh issue mới thuộc nhóm hoặc mức độ bị cấm theo chính sách.
- Coverage của mã mới đạt ngưỡng đã thống nhất.
- Duplication mới không vượt giới hạn cho phép.
- Các điều kiện bắt buộc khác về maintainability hoặc security đạt yêu cầu.

Ngưỡng phải phản ánh rủi ro và năng lực của dự án. Chẳng hạn, một nhóm có thể đặt mục tiêu coverage mã mới tối thiểu 80% để bắt đầu, sau đó điều chỉnh dựa trên loại mã và chất lượng test. Con số này chỉ là ví dụ, không phải tiêu chuẩn chung. Một gate tốt cần có điều kiện đo được, giải thích được và dẫn đến hành động cụ thể khi thất bại.

Không nên dùng một gate duy nhất để trả lời mọi câu hỏi. Gate PR tập trung vào rủi ro mới trước merge; báo cáo full scan và dashboard nhánh chính giúp nhóm quản lý sức khỏe tổng thể và nợ kỹ thuật.

## 8. Đọc chỉ số theo phạm vi

Một chỉ số có thể mang ý nghĩa khác nhau tùy được tính trên toàn bộ codebase hay chỉ trên mã mới. Luôn xem tên metric, phạm vi file, baseline và cách công cụ tính trước khi so sánh.

| Chỉ số | Phạm vi toàn bộ mã | Phạm vi mã mới/phần thay đổi |
|---|---|---|
| **Coverage** | Cho biết mức độ mã trong toàn dự án được test thực thi theo cách đo của công cụ. | Cho biết phần mã mới có được test thực thi hay không; hữu ích để ngăn thay đổi mới làm giảm chất lượng test. |
| **Duplication** | Cho thấy khối lượng hoặc tỷ lệ mã trùng lặp đang tồn tại trong codebase. | Phát hiện phần trùng lặp mới được thêm vào hoặc phần thay đổi làm tăng duplication. |
| **Complexity** | Giúp tìm module, lớp hoặc hàm có cấu trúc phức tạp trong toàn dự án. | Giúp reviewer chú ý đến nhánh điều kiện, hàm hoặc cấu trúc phức tạp được đưa vào thay đổi. |
| **Issues** | Thể hiện nợ kỹ thuật và rủi ro được công cụ nhận diện trên toàn bộ phạm vi. | Tập trung vào phát hiện mới hoặc phát hiện gắn với dòng mã thay đổi theo định nghĩa của công cụ. |

### Coverage

Coverage tổng thể có thể thấp vì nhiều module cũ chưa có test. Coverage mã mới giúp nhóm cải thiện dần ở mỗi PR. Tuy vậy, coverage cao không chứng minh test kiểm tra đúng kết quả. Cần xem assertion, trường hợp biên, nhánh quan trọng và khả năng test phát hiện hành vi sai.

### Duplication

Duplication tổng thể giúp tìm khu vực có nhiều logic lặp để lên kế hoạch refactor. Duplication trên mã mới cho biết PR có tiếp tục sao chép logic hay không. Hai đoạn mã giống nhau chưa chắc phải gộp; hãy đánh giá liệu chúng có cùng trách nhiệm nghiệp vụ và có cần thay đổi cùng nhau không.

### Complexity

Complexity tổng thể cho biết nơi cần xem xét thiết kế ở cấp hệ thống. Complexity trên phần thay đổi giúp reviewer nhận ra hàm mới có quá nhiều nhánh hoặc trách nhiệm. Chỉ số complexity phụ thuộc phương pháp đo của công cụ; cần đọc định nghĩa metric thay vì so sánh trực tiếp các giá trị từ công cụ khác nhau.

### Issues

Issue cũ cần được phân loại và quản lý theo mức độ rủi ro. Issue mới cần được xem xét trong PR để quyết định sửa, bổ sung test, chuyển thành công việc theo dõi hoặc đề xuất ngoại lệ có căn cứ. Phân biệt severity của công cụ với priority của nhóm: mức độ nghiêm trọng kỹ thuật là một yếu tố, còn ưu tiên xử lý còn phụ thuộc ảnh hưởng sản phẩm và bối cảnh vận hành.

## 9. Quy trình kết hợp hai phạm vi

Một quy trình thực tế có thể tổ chức như sau:

1. **Thiết lập hiện trạng:** chạy full scan, kiểm tra cấu hình và tạo baseline ban đầu.
2. **Phân loại nợ kỹ thuật:** xác minh issue, ưu tiên rủi ro cao và lập kế hoạch cho phần còn lại.
3. **Kiểm tra thay đổi:** chạy phân tích phù hợp trên IDE hoặc trước commit để người viết nhận phản hồi sớm.
4. **Đánh giá PR:** xác định đúng baseline, chạy CI và áp dụng quality gate trên mã mới.
5. **Xử lý kết quả:** sửa issue mới, bổ sung test hoặc ghi nhận ngoại lệ theo quy trình.
6. **Sau merge:** chạy kiểm tra trên nhánh chính và cập nhật báo cáo tổng thể.
7. **Theo dõi định kỳ:** so sánh xu hướng, xem lại baseline và điều chỉnh profile hoặc gate khi có bằng chứng.

```mermaid
flowchart TD
    A[Full scan ban đầu] --> B[Phân loại nợ kỹ thuật và tạo baseline]
    B --> C[Phát triển thay đổi]
    C --> D[Kiểm tra cục bộ]
    D --> E[PR và changed-code analysis]
    E --> F{Quality gate mã mới đạt?}
    F -- Chưa --> G[Sửa issue mới và chạy lại]
    G --> E
    F -- Đạt --> H[Review và merge]
    H --> I[Full scan hoặc phân tích nhánh chính]
    I --> J[Cập nhật xu hướng và kế hoạch cải tiến]
    J --> C
```

Không nhất thiết mọi dự án phải chạy full scan sau từng merge. Tần suất phụ thuộc kích thước repository, thời gian pipeline, năng lực hạ tầng và rủi ro. Một lựa chọn phổ biến là chạy changed-code analysis trên mỗi PR, chạy full scan trên nhánh chính theo lịch hoặc sau thay đổi lớn, và chạy thêm trước các mốc phát hành quan trọng.

## 10. Ví dụ: dự án có nhiều issue cũ

Giả sử một repository đã hoạt động lâu năm và lần full scan đầu tiên phát hiện nhiều issue ở các module khác nhau. Nhóm phân loại chúng, xử lý ngay các vấn đề nghiêm trọng và tạo baseline cho phần nợ kỹ thuật còn lại. Nhóm cũng thống nhất quality profile và quality gate áp dụng cho mã mới.

Một PR tiếp theo bổ sung chức năng tính phí. Changed-code analysis phát hiện một nhánh điều kiện mới chưa có test, một đoạn logic bị lặp và một hàm có complexity tăng đáng kể. Người viết bổ sung test cho trường hợp biên, tái sử dụng logic phù hợp và tách trách nhiệm của hàm. Quality gate trên mã mới đạt, reviewer tiếp tục đánh giá nghiệp vụ rồi merge.

Trong khi đó, báo cáo full scan vẫn hiển thị các issue cũ ở những module khác. Nhóm không bỏ qua chúng: các issue đã được phân loại vẫn nằm trong backlog và dashboard để theo dõi. Khi full scan tiếp theo chạy trên nhánh chính, nhóm so sánh xu hướng để biết tổng nợ kỹ thuật đang giảm hay tăng.

Ví dụ này thể hiện hai cấp quyết định: PR kiểm soát tác động của thay đổi hiện tại; full scan và kế hoạch nợ kỹ thuật quản lý chất lượng của toàn codebase.

## 11. Lỗi cấu hình và cách xử lý

| Tình huống | Hệ quả | Cách kiểm tra và khắc phục |
|---|---|---|
| Baseline trỏ nhầm nhánh hoặc mốc tham chiếu. | Issue cũ có thể bị tính là mới hoặc issue mới bị bỏ sót. | Xác minh nhánh đích, merge base, ref SCM và định nghĩa new-code period. |
| CI clone thiếu lịch sử hoặc không lấy nhánh đích. | Công cụ không xác định được diff hoặc blame chính xác. | Điều chỉnh cấu hình checkout/fetch theo yêu cầu của công cụ và kiểm tra lại metadata SCM. |
| IDE và CI dùng quality profile khác nhau. | Lập trình viên thấy kết quả khác với PR. | Đồng bộ profile, phiên bản rule và cấu hình phân tích. |
| Loại trừ thư mục quá rộng. | Mã do nhóm duy trì có thể biến mất khỏi báo cáo. | Rà soát pattern loại trừ, xác nhận phạm vi source và kiểm tra các thư mục quan trọng. |
| Chỉ xem issue mới mà không theo dõi issue cũ. | Nợ kỹ thuật tổng thể tiếp tục tăng hoặc rủi ro cũ bị quên. | Duy trì full scan, dashboard và backlog có người phụ trách. |
| Dùng metric tổng thể để đánh giá một PR. | PR có thể bị chặn bởi nợ kỹ thuật không do thay đổi tạo ra. | Tách điều kiện gate mã mới khỏi báo cáo chất lượng tổng thể. |
| So sánh metric từ các công cụ hoặc cấu hình khác nhau. | Xu hướng không còn đáng tin cậy. | Kiểm tra định nghĩa metric, profile, phạm vi và phiên bản công cụ trước khi so sánh. |

Khi kết quả khác kỳ vọng, hãy kiểm tra lần lượt phạm vi tệp, dữ liệu SCM, baseline, quality profile và điều kiện quality gate. Đây là những nguyên nhân thường làm báo cáo toàn bộ và báo cáo mã mới khác nhau.

## 12. Checklist chọn và vận hành phạm vi kiểm tra

### Quét toàn bộ mã

- [ ] Phạm vi source, test và thư mục loại trừ đã được xác định.
- [ ] Quality profile và phiên bản rule đã được xác minh.
- [ ] Báo cáo tổng thể đã được phân loại theo mức độ và khu vực.
- [ ] Nợ kỹ thuật cũ có backlog, người phụ trách hoặc kế hoạch xử lý.
- [ ] Lịch quét trên nhánh chính phù hợp với kích thước và rủi ro dự án.

### Đánh giá phần thay đổi

- [ ] Nhánh đích và baseline của PR chính xác.
- [ ] CI có đủ dữ liệu SCM để xác định tệp và dòng thay đổi.
- [ ] IDE và CI áp dụng cấu hình rule nhất quán.
- [ ] Quality gate xét đúng điều kiện dành cho mã mới.
- [ ] Issue mới và ngoại lệ đều có quyết định rõ ràng.

### Đọc và cải tiến theo kết quả

- [ ] Coverage, duplication và complexity được đọc đúng phạm vi đo.
- [ ] Không dùng một chỉ số đơn lẻ để kết luận chất lượng.
- [ ] Xu hướng tổng thể được so sánh trên cùng định nghĩa và baseline.
- [ ] Những phát hiện nghiêm trọng được xử lý theo chính sách, kể cả khi thuộc mã cũ.
- [ ] Rule, profile và gate được điều chỉnh dựa trên bằng chứng và được thông báo cho nhóm.

Khi kết hợp quét toàn bộ với đánh giá phần thay đổi, nhóm vừa có thể nhìn thấy sức khỏe của codebase, vừa kiểm soát được tác động của từng PR. Baseline rõ ràng, rule nhất quán và quality gate tập trung vào mã mới giúp phản hồi dễ hiểu, công bằng và có thể chuyển thành hành động cải tiến cụ thể.
