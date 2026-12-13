# Quan sát xu hướng độ bao phủ, trùng lặp và điểm nóng thay đổi

Continuous Inspection tạo ra nhiều chỉ số ở từng lần phân tích. Một snapshot cho biết trạng thái tại một commit; chuỗi snapshot giúp nhóm nhận ra chất lượng đang cải thiện, suy giảm hay chỉ dao động theo thay đổi của phạm vi đo. Để đánh giá cải tiến có ý nghĩa, cần quan sát ít nhất ba nhóm tín hiệu: **độ bao phủ kiểm thử (coverage)**, **mức độ trùng lặp mã (duplication)** và **điểm nóng thay đổi (change hotspots)**.

Ba nhóm tín hiệu bổ trợ nhau. Coverage cho biết phần mã có thể đo đã được test thực thi tới đâu. Duplication cho biết các đoạn mã lặp có đang tích lũy hay được giảm bớt. Change hotspots kết hợp tần suất thay đổi, lượng churn và các dấu hiệu rủi ro như complexity, lỗi hoặc thiếu test để tìm vùng mã cần được chú ý. Không một chỉ số riêng lẻ nào chứng minh mã tốt hay xấu; giá trị nằm ở xu hướng, phạm vi và bằng chứng đi kèm.

Báo cáo xu hướng chỉ đáng tin khi các lần đo có thể so sánh: cùng định nghĩa metric, scope, baseline, quy tắc loại trừ và cách thu thập dữ liệu. Nếu một trong các yếu tố đó thay đổi, dashboard phải đánh dấu mốc thay đổi và giải thích tác động, thay vì nối các con số thành một đường xu hướng tưởng như liên tục.

## 1. Mục đích của việc quan sát xu hướng

Quan sát xu hướng giúp nhóm trả lời những câu hỏi quản lý và kỹ thuật:

- Coverage của mã mới có duy trì ở mức mong muốn qua các pull request không?
- Coverage tổng thể đang cải thiện nhờ test bổ sung hay thay đổi mẫu số?
- Duplication mới có tăng ở những module thường xuyên được sửa không?
- Những file nào vừa phức tạp vừa thay đổi thường xuyên?
- Khu vực nào có churn cao và thường xuyên phát sinh defect hoặc finding?
- Refactor vừa thực hiện có giảm rủi ro hay chỉ làm thay đổi số liệu?
- Nhóm nên đầu tư viết test, giảm duplication hay tách module ở đâu trước?

Xu hướng có thể hỗ trợ nhiều quyết định:

| Quyết định | Tín hiệu cần quan sát |
|---|---|
| Cải thiện test | Coverage mã mới, nhánh chưa được thực thi, test failure |
| Giảm duplication | Tỷ lệ và số block trùng, vị trí lặp mới, module sở hữu |
| Refactor hotspot | Change frequency, churn, complexity, defect history |
| Chọn backlog | Rủi ro, độ thường xuyên thay đổi, chi phí remediation |
| Đánh giá Quality Gate | Metric của đúng New Code scope và commit |
| Đánh giá hiệu quả cải tiến | Trend trước/sau cùng định nghĩa và cùng phạm vi |

Mục tiêu không phải tạo dashboard có nhiều đường biểu đồ. Mục tiêu là nhận ra nơi cần điều tra, xác định hành động có thể kiểm chứng và theo dõi xem hành động đó có cải thiện kết quả hay không.

## 2. Phân biệt snapshot, trend và scope

Ba khái niệm này phải được đọc cùng nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Snapshot | Kết quả ở một lần phân tích | Coverage của commit A là 78% |
| Trend | Chuỗi kết quả qua nhiều lần phân tích | Coverage mã mới tăng từ 72% lên 84% trong sáu tuần |
| Scope | Tập mã và điều kiện được đưa vào phép đo | Branch main, New Code từ release 2.4, source Java |

Một snapshot không thể tự chứng minh cải thiện. Một trend không có scope sẽ dễ gây hiểu lầm. Một scope thay đổi có thể khiến metric tăng hoặc giảm mà không có thay đổi tương ứng trong chất lượng mã.

Mỗi điểm dữ liệu nên được gắn với:

- Repository/project và module.
- Branch hoặc pull request.
- Commit SHA đã phân tích.
- Source/target SHA và merge-base nếu là PR.
- Analysis ID và thời điểm.
- Metric definition và đơn vị.
- New Code Definition hoặc baseline.
- Scanner, plugin và Quality Profile version.
- Exclusions/inclusions.
- Report đầu vào và trạng thái đầy đủ của dữ liệu.

Nếu dashboard chỉ lưu ngày và giá trị metric, nhóm sẽ khó giải thích tại sao con số thay đổi hoặc tái tạo kết quả cũ.

## 3. Đo coverage đúng phạm vi

Coverage là tỷ lệ phần mã có thể đo được mà test đã thực thi. Tùy công cụ và ngôn ngữ, metric có thể là line coverage, statement coverage, branch coverage hoặc condition coverage. Không được coi các loại này là cùng một chỉ số.

Một cách biểu diễn đơn giản của line coverage:

~~~text
Line coverage =
  Executable lines covered by tests
  / Executable lines eligible for coverage
  * 100%
~~~

Ví dụ: 760 dòng thực thi được cover trên 1.000 dòng đủ điều kiện thì line coverage là 76%.

Branch coverage trả lời câu hỏi khác: các nhánh quyết định có được thực thi hay không. Một dòng có thể được thực thi nhưng chỉ một nhánh của điều kiện được kiểm tra. Vì vậy, line coverage cao không nhất thiết có nghĩa các trường hợp logic quan trọng đã được test.

### Những loại coverage thường gặp

| Metric | Câu hỏi |
|---|---|
| Line coverage | Dòng mã thực thi nào đã được chạy? |
| Statement coverage | Câu lệnh nào đã được thực thi? |
| Branch coverage | Các nhánh điều kiện đã được đi qua chưa? |
| Condition coverage | Các biểu thức điều kiện con đã nhận giá trị cần thiết chưa? |
| New Code coverage | Mã được coi là mới trong baseline có được test không? |
| Overall coverage | Toàn bộ mã đủ điều kiện trong scope có được test không? |

Tên gọi và cách tính có thể khác giữa công cụ. Báo cáo cần ghi rõ loại coverage được dùng và nguồn tạo report.

### New Code và Overall cần được hiển thị riêng

- **New Code coverage** tập trung vào phần mã mới theo New Code Definition hoặc phạm vi PR mà công cụ hỗ trợ.
- **Overall coverage** tính trên toàn bộ mã đủ điều kiện của project hoặc branch.

Ví dụ, Overall coverage có thể là 68% vì dự án có nhiều mã cũ chưa được test, trong khi New Code coverage đạt 90%. Đây có thể là dấu hiệu nhóm đang ngăn nợ test mới tích lũy. Ngược lại, Overall coverage 90% nhưng New Code coverage chỉ 55% cho thấy các thay đổi gần đây có thể đang làm giảm kỷ luật kiểm thử.

Không nên gộp hai metric thành một con số duy nhất. Mỗi metric trả lời một câu hỏi khác nhau.

## 4. Đọc xu hướng coverage theo thời gian

Coverage trend nên được quan sát ở nhiều mức:

- Theo từng commit hoặc pull request để phản hồi thay đổi.
- Theo tuần hoặc sprint để xem kỷ luật test của nhóm.
- Theo release để so sánh các mốc phát hành.
- Theo module để tìm khu vực có coverage thấp.
- Theo loại coverage để biết line coverage tăng nhưng branch coverage có cải thiện hay không.

Ví dụ:

| Tuần | New Code coverage | Overall coverage | Ghi chú |
|---|---:|---:|---|
| W1 | 72% | 64% | Baseline pilot |
| W2 | 76% | 65% | Thêm test cho luồng mới |
| W3 | 81% | 66% | Bổ sung test ở module Order |
| W4 | 84% | 67% | Refactor và test regression |
| W5 | 79% | 67% | Một PR lớn thiếu test cho nhánh lỗi |
| W6 | 86% | 68% | Bổ sung test theo finding của W5 |

Bảng minh họa cho thấy New Code coverage có thể dao động theo từng thay đổi. Overall coverage thường tăng chậm hơn vì mẫu số lớn và mã cũ vẫn nằm trong scope.

Khi thấy coverage giảm, đừng vội yêu cầu nhóm thêm test chỉ để khôi phục phần trăm. Hãy xem:

1. Số dòng coverable tăng bao nhiêu?
2. Report có thuộc đúng commit và test run không?
3. File hoặc thư mục nào mới được đưa vào scope?
4. Có thay đổi exclusion hoặc source mapping không?
5. Nhánh chưa được test có đại diện cho hành vi quan trọng không?
6. Test mới có assertion kiểm tra hành vi hay chỉ chạy qua dòng mã?

Coverage tăng do test thực chất là tín hiệu tốt hơn coverage tăng do loại bỏ file khỏi mẫu số.

## 5. Tránh diễn giải sai coverage

Coverage là bằng chứng về việc test đã thực thi mã; nó không tự đo chất lượng assertion hoặc mức độ kiểm tra mọi hành vi.

Các trường hợp dễ gây hiểu nhầm:

- Test chạy qua dòng mã nhưng không kiểm tra kết quả.
- Test chỉ bao phủ happy path, bỏ qua nhánh lỗi.
- Mock quá nhiều khiến test không xác minh tích hợp thật.
- Report bị thiếu file hoặc không khớp commit.
- Source mapping sai làm dòng mã không được tính.
- Generated code hoặc test code bị đưa nhầm vào scope.
- Exclusion làm mẫu số giảm đột ngột.
- Chỉ số line coverage được so với branch coverage.

Nên đọc coverage cùng với test quality, branch coverage, defect escape, mutation testing nếu có, và các luồng nghiệp vụ quan trọng. Không dùng một ngưỡng phần trăm làm bằng chứng duy nhất rằng module an toàn.

### Ví dụ về coverage tăng nhưng test chưa tốt

Một test gọi hàm calculateDiscount() và chạy qua tất cả dòng mã, nhưng không có assertion về giá trị giảm giá. Line coverage có thể tăng, song test không phát hiện được khi công thức bị đổi sai.

Do đó, khi review cải thiện coverage, hãy lấy mẫu test mới và kiểm tra:

- Test có assertion rõ ràng không?
- Có kiểm tra kết quả hoặc side effect quan trọng không?
- Có bao phủ điều kiện biên và nhánh lỗi không?
- Test có ổn định, độc lập và tái lập được không?

## 6. Đo duplication nhất quán

Duplication đo mức độ các đoạn mã bị lặp theo thuật toán của công cụ. Công cụ có thể xác định duplicate blocks hoặc duplicated lines dựa trên token, cấu trúc hoặc quy tắc riêng.

Một mô hình tỷ lệ khái quát:

~~~text
Duplication density =
  Duplicated lines
  / Eligible lines in scope
  * 100%
~~~

Đây là cách giải thích trực quan; công cụ có thể dùng cách tính, ngưỡng block và mẫu số khác. Khi so sánh trend, phải dùng cùng định nghĩa và phiên bản hoặc ghi rõ thay đổi.

### Các metric duplication cần phân biệt

| Metric | Ý nghĩa |
|---|---|
| Duplicated lines | Số dòng thuộc các block trùng theo định nghĩa công cụ |
| Duplicated blocks | Số nhóm/block được xác định là trùng |
| Duplication density | Tỷ lệ dòng trùng trên số dòng đủ điều kiện |
| New Code duplication | Duplication thuộc phần mã mới |
| Overall duplication | Duplication trong toàn bộ scope |

Một tỷ lệ thấp không luôn có nghĩa không có vấn đề. Một đoạn lặp nhỏ nhưng nằm trong logic bảo mật hoặc tính phí có thể đáng chú ý hơn nhiều đoạn lặp ở mã hiển thị tĩnh.

### Không phải mọi đoạn giống nhau đều nên hợp nhất

Hai đoạn mã có cú pháp giống nhau có thể biểu diễn hai quy tắc nghiệp vụ khác nhau. Trước khi refactor, hãy xác minh:

- Chúng có cùng ý nghĩa và cùng lý do thay đổi không?
- Chúng có cùng invariants và điều kiện lỗi không?
- Có khả năng một đoạn sẽ thay đổi độc lập không?
- Abstraction chung có làm tăng coupling không?
- Có thể viết test để giữ hành vi của từng trường hợp không?

Mục tiêu là giảm duplication có ý nghĩa, không phải giảm phần trăm bằng mọi cách.

## 7. Quan sát duplication trend

Theo dõi cả New Code và Overall duplication:

| Release | New Code duplication | Overall duplication | Sự kiện |
|---|---:|---:|---|
| R1 | 4,8% | 8,2% | Baseline |
| R2 | 3,9% | 8,0% | Refactor module Invoice |
| R3 | 2,7% | 7,9% | Thêm rule review duplication cho PR |
| R4 | 4,1% | 7,9% | PR mới copy logic validation |
| R5 | 2,4% | 7,6% | Trích xuất logic dùng chung có test |

Overall duplication thay đổi chậm vì chứa nhiều mã tích lũy. New Code duplication phản ứng nhanh hơn với thói quen viết mã gần đây.

Khi duplication tăng, cần drill down tới block và commit tạo ra nó. Xác minh scope, loại file, generated code và thuật toán phát hiện trước khi yêu cầu refactor. Khi duplication giảm, kiểm tra có phải code được trích xuất hợp lý hay chỉ bị loại khỏi phân tích.

### Phân biệt giảm duplication thực chất và giảm do thay đổi scope

Duplication có thể giảm khi:

- Các block lặp được hợp nhất hoặc loại bỏ.
- File bị xóa khỏi repository.
- File bị loại khỏi scope bằng exclusion.
- Mẫu số eligible lines tăng.
- Scanner hoặc thuật toán phát hiện thay đổi.
- Module được tách khỏi project đang báo cáo.

Chỉ trường hợp đầu tiên chắc chắn thể hiện việc loại bỏ lặp trong mã. Các trường hợp còn lại cần ghi chú để trend không tạo ấn tượng cải thiện sai.

## 8. Điểm nóng thay đổi là gì?

Change hotspot là file, module hoặc vùng mã thường xuyên thay đổi và có thể tích tụ rủi ro. Một hotspot không nhất thiết là mã xấu; nó là nơi đáng điều tra vì thay đổi thường xuyên, phạm vi ảnh hưởng hoặc chi phí sửa cao.

Các tín hiệu thường dùng:

- **Change frequency:** số lần file/module được thay đổi trong khoảng thời gian.
- **Churn:** tổng số dòng được thêm, sửa hoặc xóa.
- **Complexity:** độ phức tạp của hàm hoặc module.
- **Defect history:** số bug hoặc incident liên quan.
- **Test coverage:** mức độ test của vùng mã.
- **Dependency centrality:** số thành phần phụ thuộc vào vùng mã.
- **Ownership concentration:** mức độ phụ thuộc vào một nhóm hoặc một số ít maintainer, nếu dùng ở mức nhóm và không để xếp hạng cá nhân.

Không có một công thức hotspot chung cho mọi tổ chức. Có thể bắt đầu bằng việc kết hợp change frequency/churn với complexity và defect history, sau đó hiệu chỉnh theo đặc thù hệ thống.

### Vì sao chỉ dùng churn là chưa đủ?

Một file có thể thay đổi nhiều vì được bảo trì thường xuyên và có test tốt. Một file ít thay đổi có thể rất quan trọng nhưng ổn định. Vì vậy:

- Churn cao không tự chứng minh code smell.
- Complexity cao không tự chứng minh module thường lỗi.
- Coverage thấp không tự chứng minh có defect.
- Một bug đơn lẻ không tự chứng minh file là hotspot lâu dài.

Hotspot có giá trị khi nhiều tín hiệu cùng chỉ tới một vùng mã và có bối cảnh xác minh.

## 9. Tính change frequency và churn

Một cách đơn giản để đo change frequency là đếm số commit có thay đổi file trong một cửa sổ thời gian. Churn có thể lấy tổng dòng thêm và xóa theo cùng cửa sổ.

Ví dụ với Git:

~~~bash
# Đếm số commit có thay đổi file trong khoảng thời gian
git log --since="90 days ago" --format="%H" -- path/to/OrderService.java

# Xem thống kê dòng thêm/xóa theo file
git log --since="90 days ago" --numstat -- path/to/OrderService.java
~~~

Các lệnh này chỉ là điểm bắt đầu. Cần lưu ý:

- Merge commit có thể làm số lần thay đổi bị đếm khác nhau tùy cách thống kê.
- Rename detection ảnh hưởng việc gắn lịch sử với file.
- Force push hoặc shallow clone có thể làm thiếu lịch sử.
- Churn không phân biệt thay đổi tốt, xấu hay chỉ formatting.
- Một commit lớn có thể tạo churn cao dù chỉ là generated code.
- Cửa sổ 30, 90 hay 180 ngày tạo ra góc nhìn khác nhau.

Hãy chọn cửa sổ thời gian phù hợp với nhịp release và dùng nhất quán. Có thể tính theo tuần hoặc sprint, đồng thời đánh dấu các đợt migration hoặc formatting lớn.

## 10. Kết hợp hotspot với complexity và defect history

Một bảng phân tích có thể xếp hạng vùng mã theo nhiều chiều:

| Module/file | Change frequency | Churn | Complexity | Coverage | Defect history |
|---|---:|---:|---:|---:|---:|
| OrderService | Cao | Cao | Cao | 58% | Nhiều |
| TaxPolicy | Trung bình | Thấp | Cao | 82% | Ít |
| ReportFormatter | Cao | Trung bình | Thấp | 91% | Ít |
| LegacyImporter | Thấp | Cao theo đợt | Cao | 35% | Trung bình |

Bảng minh họa gợi ý:

- OrderService là ứng viên hotspot rõ vì nhiều thay đổi, churn cao, complexity cao, coverage thấp và có defect history.
- TaxPolicy phức tạp nhưng thay đổi ít và ít lỗi; cần theo dõi, có thể chưa ưu tiên refactor ngay.
- ReportFormatter thay đổi thường xuyên nhưng complexity thấp, coverage cao; có thể chỉ cần duy trì test.
- LegacyImporter có coverage thấp và complexity cao nhưng thay đổi theo đợt; ưu tiên phụ thuộc vào mức độ quan trọng và kế hoạch migration.

Không nên dùng một tổng điểm duy nhất mà không xem thành phần. Nếu cần score, hãy công bố cách chuẩn hóa, trọng số và giới hạn; cho phép reviewer drill down tới từng tín hiệu.

## 11. Xác định hotspot theo cửa sổ thời gian

Hotspot thay đổi theo thời gian. Một file có thể là hotspot trong giai đoạn release lớn nhưng trở lại ổn định sau đó. Vì vậy, dashboard nên cho phép quan sát nhiều cửa sổ:

- 30 ngày: phản ánh thay đổi gần đây.
- 90 ngày: cân bằng giữa thay đổi ngắn hạn và xu hướng.
- 180 ngày hoặc một năm: cho góc nhìn dài hơn về module ổn định hoặc legacy.

Không nên so sánh số churn tuyệt đối giữa các cửa sổ có độ dài khác nhau. Có thể chuẩn hóa theo số ngày, số commit hoặc số lần thay đổi, nhưng phải ghi rõ công thức.

Ngoài ra, nên xem cả xu hướng hotspot:

- Hotspot mới xuất hiện.
- Hotspot tồn tại nhiều kỳ.
- Hotspot giảm sau remediation.
- Hotspot chuyển sang module khác.
- Hotspot tăng sau một đợt thay đổi kiến trúc hoặc release.

Một hotspot giảm churn không nhất thiết đã được cải thiện. Có thể nhóm ngừng thay đổi module vì né tránh vùng mã khó. Cần xem thêm defect, incident và kế hoạch phát triển.

## 12. Xây dựng dashboard ba nhóm tín hiệu

Một dashboard hữu ích có thể có ba khu vực:

### Coverage

- New Code coverage theo tuần/release.
- Overall coverage theo tháng/release.
- Branch coverage cho module quan trọng.
- Danh sách module có coverage thấp hoặc giảm nhanh.
- Report freshness và trạng thái dữ liệu.

### Duplication

- New Code duplication trend.
- Overall duplication trend.
- Block mới phát sinh theo PR.
- Module có duplicated lines cao.
- Các block đã được xử lý và trạng thái sau remediation.

### Change hotspots

- Top module/file theo change frequency và churn.
- Complexity của vùng thay đổi nhiều.
- Coverage và defect history tại các hotspot.
- Hotspot mới hoặc kéo dài nhiều kỳ.
- Owner/module và ticket remediation liên quan.

Dashboard cần có filter theo repository, branch, module, ngôn ngữ, release và thời gian. Khi người xem nhấn vào một điểm bất thường, họ nên đi được tới commit, PR, finding hoặc report gốc.

### Bảng điều khiển không thay thế điều tra

Dashboard giúp tìm nơi cần xem, không đưa ra nguyên nhân tự động. Ví dụ coverage giảm có thể do thiếu test, scope thay đổi hoặc report lỗi. Duplication tăng có thể do code copy hoặc mẫu số giảm. Hotspot tăng có thể do migration lớn hoặc defect lặp lại. Luôn kiểm tra evidence trước khi chọn hành động.

## 13. Giữ tính so sánh giữa các lần đo

Một trend có ý nghĩa khi các điểm dữ liệu dùng cơ sở tương thích. Hãy ghi nhận các thay đổi sau:

- Scanner hoặc plugin version.
- Quality Profile và rule parameters.
- Metric definition.
- Baseline/New Code Definition.
- Include/exclude patterns.
- Branch hoặc project scope.
- Source mapping và coverage collector.
- Cách tính duplication và file eligibility.
- Git history depth và rename detection.
- Cửa sổ thời gian dùng cho change frequency/churn.

Nếu thay đổi một trong các yếu tố này, hãy đánh dấu mốc trên dashboard. Khi ảnh hưởng lớn, có thể tạo một chuỗi baseline mới hoặc chạy đối chứng trên cùng commit bằng cấu hình cũ và mới.

### Không nối các điểm không cùng scope

Ví dụ, coverage của PR không thể nối trực tiếp với Overall coverage của branch như một chuỗi duy nhất. Tương tự, duplication của New Code không thể so với Overall duplication mà không phân biệt scope. Change frequency theo file không thể so trực tiếp với churn theo module nếu không có phép tổng hợp phù hợp.

## 14. Kiểm tra độ đầy đủ và freshness của dữ liệu

Một điểm dữ liệu chỉ nên được đưa vào trend khi biết nó có đầy đủ hay không.

Nên phân biệt:

| Trạng thái | Ý nghĩa |
|---|---|
| Complete | Các bước và report bắt buộc đã có |
| Partial | Một phần dữ liệu có nhưng thiếu thành phần |
| Pending | Analysis hoặc report ingestion chưa hoàn tất |
| Failed | Bước thu thập hoặc phân tích lỗi |
| Stale | Kết quả thuộc commit hoặc cấu hình cũ |
| No data | Không có dữ liệu để tính |
| Not applicable | Metric không áp dụng cho scope đó |

Không hiển thị No data thành 0%. Coverage report không có không có nghĩa coverage bằng 0. Scanner không chạy không có nghĩa không có finding. Một kết quả stale không đại diện cho HEAD hiện tại.

Với coverage, xác minh report thuộc đúng commit và test run. Với duplication, xác minh analysis scope và file exclusions. Với hotspots, xác minh Git history đủ sâu và dữ liệu file rename không bị mất.

## 15. Đọc mối quan hệ giữa ba tín hiệu

Ba metric thường có giá trị nhất khi được đọc kết hợp.

| Coverage | Duplication | Hotspot | Cách diễn giải ban đầu |
|---|---|---|---|
| Giảm | Tăng | Tăng | Vùng mã thay đổi nhiều đang thiếu test và có thể copy logic; cần điều tra sớm |
| Tăng | Giảm | Giảm | Có thể là cải thiện thực chất nếu scope và test quality ổn định |
| Cao | Cao | Cao | Test có thể bao phủ code nhưng duplication và rủi ro thay đổi vẫn tồn tại |
| Thấp | Thấp | Thấp | Có thể là mã ít thay đổi; ưu tiên phụ thuộc mức độ quan trọng |
| Cao | Thấp | Cao | Mã được test nhưng thay đổi liên tục; xem defect và complexity |
| Thấp | Cao | Trung bình | Có thể cần bổ sung test trước khi refactor các block lặp |

Đây chỉ là gợi ý điều tra, không phải kết luận tự động. Ví dụ coverage cao và duplication thấp nhưng hotspot cao có thể phản ánh module được phát triển tích cực và có kiểm soát tốt. Cần xem defect history, complexity, kiến trúc và mục tiêu nghiệp vụ.

## 16. Ví dụ điều tra một hotspot thực tế

Giả sử OrderService có các tín hiệu trong 90 ngày:

- 42 commit thay đổi.
- 1.200 dòng thêm và 900 dòng xóa.
- Cognitive complexity của một số hàm ở mức cao.
- New Code coverage giảm từ 84% xuống 61%.
- Duplication mới tăng từ 2,2% lên 5,1%.
- Nhiều defect được báo trong luồng tính phí.

Cách điều tra:

1. Xác định file/hàm có churn và complexity cao nhất.
2. Nhóm các commit theo thay đổi nghiệp vụ, không chỉ theo số dòng.
3. Đọc defect và incident để tìm nguyên nhân lặp.
4. Kiểm tra test hiện có và các nhánh chưa được cover.
5. Xác minh duplicate blocks có cùng quy tắc nghiệp vụ không.
6. Lập dependency map cho các caller và module liên quan.
7. Chọn một thay đổi nhỏ có thể giảm rủi ro mà không cần refactor toàn bộ.
8. Bổ sung characterization tests trước khi thay cấu trúc.
9. Theo dõi coverage, duplication và defect sau remediation.
10. Đánh giá lại hotspot sau một số chu kỳ thay đổi.

Không nên lập kế hoạch chỉ để giảm churn hoặc complexity. Hành động cần gắn với một vấn đề cụ thể như thiếu test ở nhánh tính phí, logic validation bị copy hoặc hàm có quá nhiều trách nhiệm.

## 17. Chọn hành động cải tiến từ xu hướng

Một tín hiệu nên dẫn tới một hành động có thể kiểm chứng:

| Quan sát | Hành động có thể thử | Bằng chứng sau hành động |
|---|---|---|
| New Code coverage giảm | Bổ sung test cho nhánh mới và điều kiện biên | Coverage report và assertion review |
| Overall coverage thấp nhưng New Code ổn định | Lập backlog test cho module cũ có rủi ro cao | Coverage trend theo module |
| New Code duplication tăng | Review duplicate blocks trong PR và trích xuất logic khi thực sự cùng nghĩa | Duplication trend và regression tests |
| Hotspot có complexity cao và defect lặp | Refactor có test bảo vệ, chia nhỏ trách nhiệm | Complexity, defect recurrence và cycle time |
| Hotspot có churn cao nhưng ít lỗi, coverage tốt | Duy trì quan sát, không refactor chỉ vì churn | Trend ổn định qua các kỳ |
| Metric thay đổi bất thường sau config update | Kiểm tra scope, baseline và report trước khi hành động vào mã | Đối chứng cùng commit/cấu hình |

Mỗi hành động nên có owner, phạm vi, thời hạn review và tiêu chí xác minh. Nếu chỉ tạo ticket “tăng coverage” mà không chỉ ra module hoặc hành vi cần test, nhóm khó biết đã giải quyết vấn đề nào.

## 18. Đo hiệu quả remediation

Sau khi xử lý hotspot hoặc duplication, cần xem cả kết quả kỹ thuật và tác động vận hành.

Các chỉ số có thể theo dõi:

- Coverage của mã mới trước và sau.
- Duplication density trong đúng scope.
- Complexity của các function đã refactor.
- Defect recurrence trong vùng mã.
- Change frequency và churn sau một số chu kỳ.
- Thời gian review và cycle time.
- Regression test failures.
- Số finding mới và trạng thái finding cũ.

Không yêu cầu tất cả chỉ số phải cải thiện ngay. Refactor có thể làm churn tăng tạm thời vì nhiều file được thay đổi. Coverage có thể giảm ngắn hạn khi thêm mã mới trước khi test hoàn tất. Duplication có thể tăng khi migration tạm thời giữ cả implementation cũ và mới. Hãy ghi sự kiện và đánh giá theo thời điểm phù hợp.

### Dùng before/after có kiểm soát

Khi so sánh trước và sau remediation:

1. Dùng cùng scope/module hoặc ghi rõ phần scope thay đổi.
2. Ghi commit trước và commit sau.
3. Giữ metric definition và scanner version nhất quán.
4. Xác minh report đầu vào.
5. Ghi thay đổi baseline hoặc exclusions.
6. Chờ đủ một khoảng hoạt động để quan sát defect và change pattern.
7. Đọc cả kết quả định lượng và review định tính.

## 19. Tránh biến metrics thành mục tiêu gây méo hành vi

Nếu nhóm bị đánh giá chỉ bằng coverage hoặc số finding, họ có thể tối ưu con số thay vì chất lượng thực.

Các hành vi cần tránh:

- Viết test chỉ để chạy qua dòng mã mà không có assertion.
- Exclude file khó test để tăng coverage.
- Tách hoặc di chuyển code chỉ để làm giảm duplication trong một scope.
- Giảm số commit bằng cách gom thay đổi lớn, khiến review khó hơn.
- Tránh sửa hotspot vì sợ churn tăng.
- Tắt rule để giảm số finding.
- Xếp hạng developer theo churn hoặc số defect.

Hãy dùng metrics để tìm câu hỏi và hỗ trợ nhóm cải thiện hệ thống. Không dùng churn hoặc hotspot score để xếp hạng cá nhân. Ownership là để tìm người hiểu module và điều phối xử lý, không phải để quy trách nhiệm chỉ từ biểu đồ.

## 20. Thiết lập nhịp review xu hướng

Một cadence đơn giản:

| Nhịp | Người tham gia | Nội dung |
|---|---|---|
| Mỗi PR | Developer, reviewer | New Code coverage, duplication và findings trong diff |
| Hàng tuần | Tech lead, module owner | Hotspot mới, metric giảm bất thường và backlog remediation |
| Mỗi sprint | Nhóm phát triển | Chọn một vài hành động cải thiện, xem kết quả kỳ trước |
| Mỗi release | Engineering/quality owner | Overall trend, baseline, gate và risk hotspots |
| Hàng quý | Nhóm kiến trúc/chất lượng | Thay đổi dài hạn, module legacy và hiệu quả đầu tư |

Không cần họp riêng cho mọi biểu đồ. Có thể tích hợp vào review kỹ thuật hiện có. Điều quan trọng là một người hoặc nhóm chịu trách nhiệm xem xét bất thường và chuyển chúng thành hành động.

## 21. Checklist quan sát xu hướng coverage, duplication và hotspot

- [ ] Coverage được phân biệt theo line/branch/condition và New Code/Overall.
- [ ] Report coverage thuộc đúng commit và test run.
- [ ] Mẫu số, source mapping và exclusions được kiểm tra.
- [ ] Test mới có assertion và kiểm tra hành vi quan trọng.
- [ ] Duplication dùng cùng thuật toán, scope và định nghĩa qua các kỳ.
- [ ] New Code duplication và Overall duplication được hiển thị riêng.
- [ ] Duplicate blocks được review theo ngữ nghĩa trước khi refactor.
- [ ] Change frequency và churn có cửa sổ thời gian nhất quán.
- [ ] Git history đủ sâu và xử lý rename phù hợp.
- [ ] Hotspot được kết hợp với complexity, coverage và defect history.
- [ ] Không coi churn cao là bằng chứng tự động của code xấu.
- [ ] Baseline, scanner, profile và scope changes được đánh dấu trên trend.
- [ ] Partial, Pending, Failed, Stale và No data được phân biệt.
- [ ] Dashboard cho phép drill-down tới module, file, commit và finding.
- [ ] Mỗi hành động remediation có owner và tiêu chí xác minh.
- [ ] Before/after dùng cùng định nghĩa và phạm vi có thể so sánh.
- [ ] Metrics không được dùng để xếp hạng cá nhân hoặc khuyến khích gaming.

## Kết luận

Quan sát xu hướng coverage, duplication và change hotspots giúp nhóm hiểu chất lượng mã đang thay đổi ở đâu và vì sao cần hành động. Coverage phản ánh mức độ test thực thi trên mã đủ điều kiện; duplication cho thấy mức lặp theo định nghĩa của scanner; change hotspots kết hợp tần suất thay đổi, churn, complexity và lịch sử lỗi để tìm vùng cần điều tra.

Để trend đáng tin cậy, cần giữ scope, baseline, metric definition và dữ liệu đầu vào nhất quán, đồng thời đánh dấu mọi thay đổi cấu hình. Không dùng một tỷ lệ hoặc một điểm hotspot để kết luận chất lượng; hãy drill down tới test, duplicate block, commit và defect evidence. Khi mỗi bất thường dẫn tới hành động có owner và được đo lại sau remediation, metrics trở thành công cụ học hỏi và cải tiến liên tục thay vì chỉ là con số trên dashboard.

