# Giữ quá trình cải tiến minh bạch thay vì làm đẹp số liệu

Khi áp dụng continuous inspection vào một codebase lâu năm, nhóm thường bắt đầu với nhiều issue tồn đọng, coverage thấp, duplication cao hoặc module có complexity lớn. Sau vài sprint, dashboard có thể trông tốt hơn: số finding giảm, tỷ lệ coverage tăng và quality gate xanh hơn. Nhưng các con số đó chỉ có ý nghĩa khi chúng phản ánh thay đổi thực trong mã và trong khả năng kiểm soát rủi ro.

Một nhóm có thể vô tình hoặc cố ý làm đẹp báo cáo bằng cách mở rộng exclusions, tắt rule, suppress finding hàng loạt, thay baseline, loại file khỏi phạm vi đo, viết test chỉ để chạm dòng lệnh hoặc chuyển logic phức tạp sang module khác. Dashboard cải thiện nhưng chất lượng thực tế không tăng, thậm chí rủi ro bị che khuất. Vì vậy, khi cải tiến mã cũ, cần bảo vệ tính toàn vẹn của metric và ghi lại mọi thay đổi về phạm vi, cách đo, policy và quyết định chấp nhận rủi ro.

Bài học này thuộc phạm vi **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**. Nội dung tập trung vào cách giữ quá trình cải tiến minh bạch: phân biệt tiến bộ thật với thay đổi cách đo, quản lý baseline và ngoại lệ, công bố giới hạn dữ liệu, lưu bằng chứng remediation và xây dựng báo cáo có thể kiểm chứng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao metric có thể cải thiện mà chất lượng thực tế không đổi.
- Nhận diện các hành vi làm đẹp số liệu như thay scope, exclusions, suppression hoặc baseline.
- Phân biệt remediation thật, accepted risk, false positive và finding chưa xác minh.
- Giữ định nghĩa metric và phạm vi so sánh nhất quán qua các kỳ.
- Quản lý thay đổi quality profile, rule, threshold và quality gate có audit.
- Đo riêng chất lượng mã mới và nợ kỹ thuật tích lũy.
- Đánh giá coverage, duplication, complexity và issue count cùng bằng chứng liên quan.
- Ghi nhận owner, lý do, thời hạn và bằng chứng cho mọi ngoại lệ.
- Thiết kế báo cáo phản ánh cả tiến bộ, rủi ro còn lại và giới hạn dữ liệu.
- Tạo thói quen cải tiến liên tục mà không biến metric thành mục tiêu để thao túng.

## 2. Minh bạch nghĩa là gì trong cải tiến mã cũ?

Một quá trình minh bạch cho phép người đọc trả lời được:

1. **Đã thay đổi điều gì trong mã?** Module, file, hành vi hoặc kiến trúc nào đã được sửa?
2. **Đã thay đổi điều gì trong cách đo?** Analyzer, rule, profile, baseline, threshold hoặc exclusions có đổi không?
3. **Metric được tính trên phạm vi nào?** Mã mới, toàn codebase, một module hay một nhóm file?
4. **Kết quả có bằng chứng gì?** Test, report, commit, review, incident hoặc dữ liệu vận hành nào hỗ trợ kết luận?
5. **Rủi ro nào vẫn còn?** Finding chưa xử lý, ngoại lệ, dữ liệu thiếu hoặc giới hạn phân tích nào cần được công bố?
6. **Ai chịu trách nhiệm cho bước tiếp theo?** Owner, thời hạn và tiêu chí hoàn tất là gì?

Minh bạch không đòi hỏi mọi metric phải tăng hoặc mọi finding phải được đóng. Một báo cáo trung thực có thể cho thấy coverage chưa cải thiện, nợ cũ tăng hoặc một ngoại lệ vẫn còn hiệu lực. Điều quan trọng là số liệu phản ánh đúng trạng thái và giúp nhóm quyết định hành động tiếp theo.

### Phân biệt tiến bộ thật với thay đổi cách đo

| Tình huống | Có thể là tiến bộ thật khi… | Có thể chỉ là thay đổi cách đo khi… |
|---|---|---|
| Coverage tăng | Test mới kiểm tra hành vi và nhánh quan trọng, report đầy đủ. | Exclusion tăng hoặc source scope bị thu hẹp. |
| Finding giảm | Nguyên nhân đã được sửa và analyzer xác nhận không còn issue. | Rule bị tắt, profile đổi hoặc finding bị suppress hàng loạt. |
| Duplication giảm | Clone được hợp nhất hoặc thiết kế dùng chung được cải thiện mà contract vẫn đúng. | Generated/legacy code bị loại khỏi phạm vi hoặc scanner thay cách nhận diện. |
| Complexity giảm | Luồng điều khiển được đơn giản hóa và test bảo vệ hành vi. | Logic chỉ được chuyển sang hàm/module khác mà tổng độ phức tạp không giảm. |
| Quality gate pass | Các điều kiện bắt buộc đạt trên đúng commit và report đầy đủ. | Threshold bị hạ, baseline bị dịch hoặc check bị bỏ qua. |
| Technical debt giảm | Debt item được xử lý, xác minh và rủi ro còn lại giảm. | Ticket được đóng hoặc đổi trạng thái mà code và nguyên nhân không thay đổi. |

## 3. Vì sao metric dễ bị làm đẹp?

Metric thường được dùng để theo dõi mục tiêu, so sánh theo thời gian và báo cáo tiến độ. Khi một con số trở thành mục tiêu duy nhất, nhóm có thể tối ưu cách tính hoặc cách ghi nhận thay vì cải thiện điều mà metric đại diện.

Các nguyên nhân phổ biến:

- **Áp lực đạt ngưỡng:** nhóm muốn dashboard xanh trước release hoặc review quản trị.
- **Mẫu số không rõ:** tỷ lệ dễ thay đổi khi phạm vi file hoặc loại code bị điều chỉnh.
- **Định nghĩa thay đổi âm thầm:** rule, analyzer hoặc baseline được cập nhật nhưng báo cáo vẫn so sánh như cũ.
- **Đếm trạng thái thay vì kết quả:** đóng ticket hoặc suppress issue được tính như đã remediation.
- **Thiếu bằng chứng:** không có test, commit hoặc report xác nhận hành động đã giải quyết nguyên nhân.
- **So sánh thiếu công bằng:** module lớn, legacy và module mới bị xếp hạng bằng số tuyệt đối.
- **Khuyến khích sai:** cá nhân hoặc team bị đánh giá trực tiếp bằng một chỉ số đơn lẻ.

Để giảm rủi ro này, cần coi metric là tín hiệu cần diễn giải, không phải mục tiêu tự thân. Kết hợp nhiều nguồn bằng chứng và công bố rõ cách đo.

## 4. Quản lý định nghĩa metric và phạm vi đo

Trước khi so sánh kết quả giữa hai thời điểm, hãy xác minh rằng metric có cùng định nghĩa, đơn vị, source scope và baseline.

Mỗi metric nên có một data contract gồm:

- Tên và mục đích sử dụng.
- Công thức hoặc định nghĩa do công cụ cung cấp.
- Đơn vị đo và mẫu số nếu là tỷ lệ.
- Phạm vi repository/module/file.
- Loại code được tính: production, test, generated, vendor hoặc migration.
- Baseline và khoảng thời gian.
- Analyzer, plugin, rule/profile version.
- Exclusions và suppression policy.
- Thời điểm cập nhật và nguồn dữ liệu.
- Owner chịu trách nhiệm cho định nghĩa.

### Ví dụ: coverage

Không nên báo cáo đơn giản “coverage tăng từ 60% lên 75%” nếu chưa biết hai lần đo dùng cùng loại metric và source scope hay không.

Hãy kiểm tra:

- Line coverage hay branch coverage?
- Report đến từ cùng bộ test hay số test đã thay đổi?
- Main source và generated source có được tính giống nhau không?
- Có file nào được thêm vào hoặc loại khỏi mẫu số?
- Coverage được tính cho toàn codebase hay mã mới?
- Commit và class files có thuộc cùng một build không?

Nếu thay đổi scope, hãy ghi kết quả cũ và mới riêng, kèm giải thích. Không trình bày chúng như một xu hướng liên tục nếu mẫu số không còn tương đương.

### Ví dụ: duplication

Duplication có thể thay đổi theo ngưỡng số dòng, token, ngôn ngữ, file exclusions và cách analyzer nhận diện clone. Khi nâng công cụ hoặc thay cấu hình, số liệu có thể thay đổi dù source không đổi. Lưu tool/profile version và clone report để xác minh các đoạn trùng đã được xử lý thật.

### Ví dụ: complexity

Complexity có nhiều định nghĩa, chẳng hạn cyclomatic complexity hoặc cognitive complexity. Không so sánh hai giá trị nếu công cụ, đơn vị hoặc phạm vi tính khác nhau. Ngoài metric theo function, cần xem module/hotspot và lịch sử thay đổi để biết complexity có thực sự được giảm hay chỉ chuyển vị trí.

## 5. Giữ baseline ổn định và có lịch sử

Baseline xác định mốc dùng để tính thay đổi. Trong continuous inspection, baseline có thể là merge base của PR, phiên bản phát hành, nhánh tham chiếu hoặc thời điểm đã chọn.

Baseline cần được:

- Xác định rõ và lưu cùng report.
- Thay đổi có lý do, người phê duyệt và ngày hiệu lực.
- Giữ lại lịch sử baseline cũ để so sánh.
- Áp dụng nhất quán trong cùng chu kỳ báo cáo.
- Kiểm tra tác động khi rebase, đổi target branch hoặc thay cách xác định new code.

### Những cách dịch baseline gây hiểu nhầm

- Chọn mốc mới gần hiện tại để bỏ qua nợ cũ mà không ghi nhận.
- Thay target branch khiến tập mã mới nhỏ hơn nhưng vẫn so sánh với kỳ trước.
- Đặt lại baseline ngay trước báo cáo để metric trông tốt hơn.
- Dùng baseline khác nhau giữa module nhưng không công bố.

Thay baseline đôi khi là quyết định hợp lệ, ví dụ sau một đợt migration hoặc khi chuyển sang chính sách new-code mới. Nhưng cần ghi lý do, phạm vi, thời điểm và tác động lên tính so sánh. Nên duy trì một chuỗi số liệu lịch sử theo baseline cũ và bắt đầu chuỗi mới khi định nghĩa thay đổi đáng kể.

## 6. Exclusions phải có lý do và giới hạn

Exclusion là phạm vi file hoặc code analyzer không kiểm tra hay không tính vào metric. Một số exclusion hợp lý, ví dụ binary, vendor code không thuộc quyền kiểm soát, generated output hoặc thư mục build. Tuy nhiên, exclusions có thể làm số liệu đẹp lên nếu được mở rộng không kiểm soát.

### Quy trình quản lý exclusion

1. Xác định file/path và lý do kỹ thuật.
2. Xác định loại dữ liệu bị loại khỏi metric hoặc scan.
3. Ước lượng tác động đến coverage, issue count, duplication và gate.
4. Ghi người đề xuất, người phê duyệt và ngày hiệu lực.
5. Giới hạn pattern ở phạm vi nhỏ nhất.
6. Có ngày xem xét lại nếu exclusion là tạm thời.
7. Báo cáo số file/LOC bị loại và tỷ lệ trên tổng scope khi có thể.

### Ví dụ exclusion hợp lý

- Thư mục `build/` chứa compiled output không phải source cần phân tích.
- Code vendor được quản lý từ bên thứ ba và không được sửa trực tiếp; dependency vẫn cần được kiểm tra bằng công cụ phù hợp.
- Generated source có quy trình kiểm soát riêng, trong khi template/generator vẫn được review và test.

### Ví dụ exclusion đáng nghi

- Loại toàn bộ package có nhiều finding mà không có lý do kỹ thuật.
- Loại test source để coverage tăng nhưng không công bố mẫu số.
- Loại module có complexity cao khỏi dashboard.
- Thêm pattern quá rộng khiến file mới vô tình nằm ngoài scan.

Exclusion không xóa rủi ro. Nếu code bị loại vẫn ảnh hưởng production, cần ghi rõ cách kiểm soát thay thế và ai chịu trách nhiệm.

## 7. Suppression và false positive không phải remediation

Suppression ẩn hoặc bỏ qua một finding theo cơ chế của analyzer. False positive là kết quả được xác minh không phản ánh vấn đề thật. Cả hai khác với remediation.

| Trạng thái | Ý nghĩa | Có thể tính là đã sửa? |
|---|---|---|
| **Remediated** | Nguyên nhân được sửa và có bằng chứng xác minh. | Có. |
| **False positive** | Finding được xác minh là không đúng trong ngữ cảnh thực tế. | Không phải sửa code; cần lưu lý do và bằng chứng. |
| **Accepted risk** | Vấn đề là thật nhưng được người có thẩm quyền chấp nhận trong phạm vi/thời hạn. | Không. Rủi ro vẫn tồn tại. |
| **Suppressed** | Analyzer không hiển thị finding theo một ngoại lệ hoặc annotation. | Không. Cần liên kết đến lý do và trạng thái rủi ro. |
| **Won't fix/deferred** | Nhóm quyết định chưa xử lý hoặc không xử lý theo một quyết định được ghi nhận. | Không. Cần nêu rõ lý do và rủi ro còn lại. |
| **Unverified** | Chưa đủ bằng chứng để kết luận. | Không. |

### Quy tắc suppression minh bạch

- Chỉ suppress finding đã được review.
- Giới hạn phạm vi ở dòng, method hoặc class cần thiết.
- Ghi rationale, rule ID và liên kết issue/decision nếu phù hợp.
- Có owner và thời hạn review cho ngoại lệ tạm thời.
- Theo dõi số lượng, tuổi và phân bố suppression.
- Không suppress toàn bộ rule để đạt gate xanh.
- Xác minh CI và IDE áp dụng suppression theo cùng semantics hoặc ghi rõ khác biệt.

Nếu một finding là false positive, hãy lưu bằng chứng để tránh triage lặp lại. Không dùng trạng thái false positive như cách đóng nhanh finding khó sửa.

## 8. Không đánh đồng đóng ticket với cải thiện chất lượng

Issue tracker phản ánh trạng thái quản lý công việc; scanner phản ánh kết quả phân tích source hoặc artifact. Hai hệ thống cần được liên kết nhưng không thay thế nhau.

Một ticket có thể được đóng vì:

- Code đã được sửa.
- Finding là false positive.
- Rủi ro được chấp nhận.
- Finding được gộp vào ticket khác.
- Ticket bị duplicate hoặc không còn áp dụng.
- Người xử lý không còn theo dõi.

Chỉ trường hợp đầu tiên là remediation theo nghĩa kỹ thuật, và ngay cả khi code đã sửa cũng cần kiểm tra lại. Các trường hợp còn lại cần trạng thái riêng để báo cáo không tính tất cả là “đã xử lý”.

### Bằng chứng tối thiểu khi đóng remediation

- Commit/PR chứa thay đổi.
- Test hoặc regression test liên quan.
- Scan mới trên đúng commit.
- Finding identity hoặc rule/location được đối chiếu.
- Review/approval nếu thay đổi thuộc vùng nhạy cảm.
- Ghi nhận rủi ro còn lại nếu chưa thể giải quyết hoàn toàn.

Nếu scanner không còn finding vì file bị loại khỏi scope, đó không phải bằng chứng remediation. Hãy kiểm tra source scope và report completeness trước khi đóng issue.

## 9. Coverage: đo chất lượng test, không chạy theo phần trăm

Coverage cho biết phần code được thực thi trong quá trình test theo định nghĩa của công cụ. Nó không trực tiếp chứng minh test kiểm tra đúng kết quả hoặc bao phủ mọi trường hợp nghiệp vụ.

### Hành vi làm đẹp coverage

- Viết test chỉ gọi method hoặc thực thi dòng mà không có assertion có ý nghĩa.
- Loại file khó test khỏi source scope.
- Đưa code production vào generated/test folder để thay đổi mẫu số.
- Chạy test rỗng hoặc bỏ qua test failure nhưng vẫn publish report.
- Báo line coverage như thể đó là branch hoặc condition coverage.
- So sánh report từ hai commit/build khác nhau.

### Đánh giá coverage có trách nhiệm

- Báo loại coverage và mẫu số.
- Phân biệt new-code coverage và overall coverage.
- Kiểm tra test có assertion cho hành vi mong đợi.
- Ưu tiên nhánh rủi ro, boundary conditions, error paths và business invariants.
- Xem mutation testing hoặc review chất lượng assertion khi cần đánh giá sâu.
- Lưu report và test result cùng commit SHA.
- Công bố exclusions và report thiếu.

Một coverage thấp có thể chỉ ra vùng chưa được test, nhưng không tự cho biết vùng đó có rủi ro cao hay thấp. Hãy kết hợp với business criticality, change frequency và incident history.

## 10. Duplication: giảm clone mà không che phạm vi

Duplication cao có thể làm tăng chi phí bảo trì vì cùng một logic cần sửa ở nhiều nơi. Nhưng không phải mọi đoạn giống nhau đều nên được trừu tượng hóa thành một abstraction chung.

### Hành vi làm đẹp duplication

- Exclude module có clone nhiều.
- Thay ngưỡng clone hoặc token threshold mà không ghi chú.
- Di chuyển code sang generated source để không được tính.
- Chỉ refactor một bản sao nhưng bỏ các clone khác khỏi scope.
- Tạo abstraction quá tổng quát chỉ để giảm số dòng trùng.

### Đánh giá remediation

- Lưu clone groups trước và sau.
- Xác định các đoạn có cùng ý nghĩa nghiệp vụ hay chỉ giống cú pháp.
- Bảo đảm abstraction mới có contract rõ và không tăng coupling.
- Viết test bảo vệ hành vi trước khi hợp nhất.
- Kiểm tra cả module nguồn và consumer sau refactor.
- Giữ metric definition, threshold và exclusions nhất quán.

Nếu quyết định giữ duplication có chủ đích, ghi rationale và phạm vi. Ví dụ, một số đoạn validation độc lập có thể cần giữ riêng để tránh tạo abstraction sai ranh giới. Báo cáo nên phân biệt duplication đã xác minh là debt với duplication được giữ có lý do.

## 11. Complexity: không chuyển vấn đề sang nơi khác

Complexity metric giúp nhận diện function hoặc module có luồng điều khiển khó hiểu. Khi refactor, metric tại một method có thể giảm nhưng complexity tổng thể hoặc coupling lại tăng.

### Hành vi làm đẹp complexity

- Chia một method thành nhiều method nhỏ nhưng không giảm tổng độ phức tạp.
- Chuyển nhánh logic sang helper, utility hoặc module khác mà không làm rõ trách nhiệm.
- Dùng reflection, callback hoặc dynamic dispatch để metric không nhìn thấy luồng điều khiển.
- Thay đổi threshold hoặc loại metric mà không công bố.
- Chuyển logic ra khỏi source scope được đo.

### Đánh giá cải thiện thực

- So sánh complexity trước/sau trên cùng metric definition.
- Xem cả function, class và module liên quan.
- Kiểm tra cohesion, coupling và dependency direction.
- Đọc diff để xác nhận logic được đơn giản hóa chứ không chỉ di chuyển.
- Chạy test bảo vệ hành vi và kiểm tra edge cases.
- Theo dõi bug/change history của hotspot sau refactor.

Mục tiêu là làm cho thay đổi dễ hiểu, dễ kiểm tra và ít rủi ro hơn, không chỉ làm giảm một con số tại một vị trí.

## 12. Quality gate: không thay đổi luật giữa cuộc chơi

Quality gate biến metric và finding thành điều kiện pass/fail. Nếu nhóm thay threshold hoặc bỏ required check để đạt trạng thái xanh, kết quả không còn phản ánh cùng một mức bảo đảm.

### Quản lý thay đổi gate

Mỗi thay đổi cần có:

- Lý do và mục tiêu.
- Policy/profile revision trước và sau.
- Điều kiện bị thêm, sửa hoặc bỏ.
- Phạm vi repository/module bị ảnh hưởng.
- Kết quả thử nghiệm trên commit hoặc corpus đại diện.
- Người phê duyệt và ngày hiệu lực.
- Kế hoạch thông báo và rollback.

### Phân biệt fail, error và accepted risk

- **Fail:** dữ liệu đầy đủ và một điều kiện bắt buộc không đạt.
- **Error:** không thể đánh giá vì scanner, runner hoặc dịch vụ gặp lỗi.
- **Unknown/incomplete:** thiếu report hoặc scope chưa được xác minh.
- **Accepted risk:** người có thẩm quyền chấp nhận rủi ro có thật theo phạm vi và thời hạn.
- **Pass:** tất cả điều kiện bắt buộc được đánh giá và đạt.

Không biến error thành pass bằng cách bỏ check. Không coi accepted risk là finding đã được sửa. Nếu cần ngoại lệ khẩn cấp, lưu người phê duyệt, lý do, biện pháp giảm thiểu và thời hạn xem xét lại.

## 13. Đo riêng new code và overall code

Trong legacy adoption, hai phạm vi trả lời hai câu hỏi khác nhau:

- **New code:** thay đổi mới có đang tạo thêm nợ hoặc rủi ro không?
- **Overall code:** codebase tích lũy còn những vấn đề nào và chúng đang thay đổi ra sao?

Không nên dùng việc cải thiện new-code metrics để kết luận toàn bộ nợ cũ đã giảm. Cũng không nên bắt mọi PR phải giải quyết hết legacy debt trước khi được merge nếu policy không đặt yêu cầu đó.

Một báo cáo minh bạch có thể trình bày:

| Phạm vi | Metric | Kết quả | Diễn giải |
|---|---|---|---|
| New code | Coverage | 86% | Đạt mục tiêu mới; report thuộc PR hiện tại. |
| Overall | Coverage | 58% | Nợ test cũ vẫn còn, cần kế hoạch theo module. |
| New code | Blocking findings | 0 | Không có finding mới thuộc nhóm blocking đã xác minh. |
| Overall | Open high findings | 24 | Có 24 finding high còn tồn tại; cần triage và owner. |

Các số trong bảng chỉ minh họa cách trình bày. Báo cáo thật phải dùng dữ liệu của đúng revision, profile và baseline.

## 14. Báo cáo thay đổi cách đo một cách công khai

Khi analyzer, rule profile, baseline hoặc exclusions thay đổi, báo cáo cần ghi lại để người đọc biết chuỗi metric có bị đứt hay không.

Một change note nên có:

- Ngày hiệu lực.
- Công cụ/plugin/profile version trước và sau.
- Rule/parameter/exclusion/baseline nào thay đổi.
- Lý do thay đổi.
- Scope bị ảnh hưởng.
- Kết quả so sánh trên cùng commit nếu có.
- Ảnh hưởng đến metric, findings và quality gate.
- Người phê duyệt và link đến PR/configuration change.

### Ví dụ change note

```text
Measurement change — 2026-12-13
- Analyzer: version A -> version B
- Rule profile: unchanged
- Source scope: unchanged
- Baseline: unchanged
- Observed: 7 additional findings on the same commit
- Validation: 5 confirmed, 2 false positives
- Reporting: start a new analyzer-version comparison segment
- Owner: code-quality maintainers
```

Các version và số liệu trên chỉ minh họa. Trong hệ thống thật, change note cần lấy từ report và quyết định triage đã được xác minh.

## 15. Lưu bằng chứng trước/sau remediation

Một remediation item nên có đủ thông tin để người khác kiểm tra lại quyết định.

### Trước khi sửa

- Finding/rule ID và vị trí.
- Commit SHA và analysis ID.
- Severity, confidence, impact và phạm vi.
- Metric hoặc hành vi hiện tại.
- Reproduction/test/incident evidence nếu có.
- Baseline và tool/profile version.

### Sau khi sửa

- PR/commit chứa remediation.
- Mô tả nguyên nhân gốc và cách sửa.
- Regression tests hoặc test bổ sung.
- Report mới từ đúng commit.
- Metric trước/sau cùng định nghĩa.
- Finding đã biến mất, được chuyển trạng thái hay còn rủi ro gì.
- Review/approval và follow-up cần thiết.

Không chỉ lưu ảnh chụp dashboard. Giữ link đến report gốc, diff và test result để có thể xác minh bằng dữ liệu chi tiết.

## 16. Dùng nhiều bằng chứng thay vì một con số

Để đánh giá một cải tiến có thực chất hay không, hãy kết hợp các loại bằng chứng.

| Bằng chứng | Nó giúp xác minh điều gì? | Giới hạn |
|---|---|---|
| **Source diff** | Logic, cấu trúc hoặc dependency đã thay đổi ra sao. | Không tự chứng minh hành vi đúng. |
| **Unit/integration tests** | Hành vi quan trọng và regression được kiểm tra. | Test có thể thiếu assertion hoặc thiếu case. |
| **Static analysis report** | Rule/finding trước và sau trên cùng scope. | Phụ thuộc analyzer/profile và false positive. |
| **Coverage report** | Mã/nhánh được thực thi trong test. | Không đo trực tiếp chất lượng assertion. |
| **Duplication/complexity report** | Thay đổi metric cấu trúc. | Có thể bị ảnh hưởng bởi scope và cách đo. |
| **Code review** | Lý do thiết kế, readability và trade-off. | Chủ quan và cần reviewer có ngữ cảnh. |
| **Production/incident data** | Tác động thực tế đến lỗi, latency hoặc vận hành. | Không phải mọi vấn đề đều biểu hiện ngay. |
| **Change/bug history** | Hotspot và xu hướng vấn đề lặp lại. | Dữ liệu phụ thuộc cách ghi nhận và thời gian quan sát. |

Không cần mọi remediation đều có tất cả bằng chứng. Hãy chọn bằng chứng tương xứng với rủi ro và ghi rõ phần nào chưa thể xác minh.

## 17. Chọn chỉ số cân bằng để tránh tối ưu sai

Một metric dễ bị thao túng khi đứng riêng lẻ. Kết hợp chỉ số đối trọng giúp phát hiện dấu hiệu bất thường.

| Metric mục tiêu | Metric/bằng chứng đối chiếu |
|---|---|
| Coverage tăng | Test assertion quality, branch coverage, mutation evidence hoặc review test. |
| Finding count giảm | Rule/profile revision, exclusions, suppressions và confirmed remediation count. |
| Duplication giảm | Source scope, clone report, module boundaries và change history. |
| Complexity giảm | Module-level complexity, coupling, cohesion, testability và diff review. |
| Gate pass rate tăng | Required checks coverage, error/skip rate và override history. |
| Debt estimate giảm | Debt items resolved with evidence, accepted risk và scope changes. |
| Time to remediate giảm | Reopen/regression rate và mức độ nghiêm trọng của issue đã đóng. |

Ví dụ, nếu finding count giảm 30% nhưng số rule bật giảm 20% và exclusions tăng gấp đôi, không thể kết luận chất lượng tăng 30%. Báo cáo cần tách phần thay đổi do remediation khỏi phần thay đổi do cách đo.

## 18. Quản lý accepted risk và ngoại lệ có thời hạn

Legacy code có thể chứa vấn đề khó sửa ngay vì phụ thuộc hệ thống cũ, contract bên ngoài hoặc nguy cơ regression. Trong một số trường hợp, nhóm cần chấp nhận rủi ro tạm thời.

Accepted risk cần ghi:

- Finding và phạm vi chính xác.
- Impact, likelihood, confidence và rủi ro còn lại.
- Lý do chưa sửa.
- Biện pháp giảm thiểu hiện có.
- Owner kỹ thuật.
- Người có thẩm quyền chấp nhận.
- Ngày phê duyệt, ngày hết hạn hoặc ngày review.
- Điều kiện khiến phải xử lý sớm hơn.
- Link đến issue, incident hoặc decision record.

Không để accepted risk trở thành trạng thái vĩnh viễn. Khi đến hạn, cần review lại bối cảnh, kiểm tra biện pháp giảm thiểu và quyết định remediation, gia hạn có lý do hoặc thu hồi chấp nhận.

## 19. Tổ chức review metric và quyết định định kỳ

Một buổi review chất lượng nên tập trung vào câu hỏi và hành động, không phải đọc lần lượt tất cả biểu đồ.

Agenda tham khảo:

1. Xác nhận dữ liệu, baseline, profile và scope của kỳ báo cáo.
2. Xem các rủi ro mới và điều kiện blocking.
3. Kiểm tra thay đổi lớn của metric và lý do.
4. Đối chiếu remediation đã hoàn tất với report/test evidence.
5. Xem exclusions, suppressions, accepted risks và ngoại lệ sắp hết hạn.
6. Xác định hotspot và debt items có impact/interest cao.
7. Chọn hành động, owner, deadline và acceptance criteria.
8. Ghi quyết định và các giới hạn dữ liệu còn tồn tại.

### Câu hỏi kiểm tra tính minh bạch

- Có metric nào cải thiện nhưng source diff không cho thấy remediation tương ứng?
- Có rule, threshold, baseline hoặc exclusions nào thay đổi trong kỳ?
- Có issue nào được đóng mà không có scan/test mới?
- Có module hoặc loại code nào biến mất khỏi dashboard?
- Có accepted risk nào quá hạn hoặc được gia hạn nhiều lần?
- Có test coverage tăng nhưng test quality hoặc bug escape không cải thiện?
- Có finding mới do analyzer upgrade bị nhầm là regression của PR không?

## 20. Phân công trách nhiệm

Minh bạch cần owner rõ cho cả mã nguồn lẫn cách đo.

| Vai trò | Trách nhiệm |
|---|---|
| **Developer** | Sửa finding, bổ sung test, giải thích suppression và cung cấp bằng chứng. |
| **Reviewer** | Kiểm tra chất lượng remediation, test và rationale cho ngoại lệ. |
| **Tech lead/module owner** | Xác nhận scope, ưu tiên debt, chấp nhận trade-off trong thẩm quyền. |
| **Quality/tooling owner** | Quản lý analyzer, profile, threshold, baseline và thay đổi cách đo. |
| **Security/operations** | Đánh giá rủi ro bảo mật/vận hành và biện pháp giảm thiểu. |
| **Engineering management** | Đảm bảo metric được dùng đúng mục đích, phân bổ năng lực và xử lý xung đột ưu tiên. |

Không nên để một người vừa thay đổi metric definition, tự phê duyệt ngoại lệ và báo cáo thành công mà không có review độc lập đối với các thay đổi ảnh hưởng lớn.

## 21. Ví dụ xuyên suốt: dashboard đẹp hơn nhưng rủi ro không giảm

Một nhóm legacy đặt mục tiêu tăng coverage từ 55% lên 75% trong một quý. Sau hai sprint, dashboard báo 73%. Tuy nhiên, khi xem chi tiết:

- Một số package production khó test đã được thêm vào exclusion.
- Test mới chủ yếu gọi method nhưng ít assertion về kết quả.
- Overall coverage được báo chung với coverage mã mới.
- Một số finding high được suppress mà không có thời hạn.
- Quality gate được chuyển sang chỉ kiểm tra một phần module.

Các con số trông tốt hơn nhưng chưa đủ bằng chứng rằng rủi ro đã giảm.

### Cách làm lại minh bạch

1. Khôi phục và version hóa source scope; nếu exclusion có lý do hợp lệ, công bố riêng tác động.
2. Báo cáo new-code coverage và overall coverage thành hai dòng.
3. Bổ sung test có assertion cho business outcomes và các nhánh rủi ro.
4. Review từng suppression, ghi rationale, owner và expiry.
5. Khôi phục required checks cho module bắt buộc; nếu cần phân tầng, ghi rõ điều kiện nào chạy ở PR và điều kiện nào chạy trước release.
6. Chạy lại analyzer trên cùng commit với cấu hình được chốt.
7. So sánh metric và report trước/sau, ghi thay đổi do remediation và thay đổi do scope riêng.

Kết quả có thể là coverage mới tăng ít hơn 73%, nhưng report đáng tin cậy hơn và nhóm biết chính xác phần nào đã được cải thiện, phần nào vẫn còn rủi ro.

## 22. Thiết kế mẫu báo cáo cải tiến minh bạch

Một báo cáo theo sprint hoặc tháng có thể dùng cấu trúc sau:

```markdown
# Legacy Quality Improvement Report — <period>

## 1. Scope and measurement
- Repository/modules:
- Commit range:
- Analyzer/plugin versions:
- Quality profile and gate revision:
- Baseline:
- Source scope and exclusions:

## 2. Actual remediation
- Finding/debt item:
- Root cause:
- PR/commit:
- Tests and verification:
- Before/after report:

## 3. Metrics
- New-code coverage:
- Overall coverage:
- Duplication:
- Complexity:
- Open findings by severity:
- Suppressions and accepted risks:

## 4. Measurement changes
- Rule/profile changes:
- Baseline changes:
- Exclusions/scope changes:
- Toolchain upgrades:
- Impact on comparability:

## 5. Remaining risks and limitations
- Unverified findings:
- Accepted risks and expiry:
- Missing reports or modules:
- Data freshness:

## 6. Next actions
- Action / owner / priority / due date:
- Acceptance criteria:
```

Mẫu này giúp người đọc tách remediation thật khỏi thay đổi cách đo. Không nên bỏ phần measurement changes chỉ vì trong kỳ không có thay đổi; ghi “không thay đổi” cũng giúp xác nhận tính so sánh.

## 23. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Tối ưu một metric đơn lẻ. | Hành vi bị lệch khỏi mục tiêu chất lượng. | Kết hợp metric đối trọng và bằng chứng định tính. |
| Thay baseline mà không ghi nhận. | Xu hướng lịch sử mất ý nghĩa. | Version hóa baseline và giữ chuỗi so sánh. |
| Mở rộng exclusions để giảm finding. | Rủi ro biến mất khỏi báo cáo. | Review, giới hạn và công bố tác động exclusion. |
| Coi suppression là remediation. | Finding thật vẫn tồn tại nhưng bị ẩn. | Tách trạng thái và theo dõi expiry/owner. |
| Đóng ticket là tính đã sửa. | Báo cáo tiến độ cao hơn thực tế. | Yêu cầu commit, test và scan xác nhận. |
| Chỉ báo new-code metrics. | Nợ cũ và rủi ro tích lũy bị che. | Báo riêng new code và overall code. |
| Coi coverage cao là test tốt. | Test có thể thiếu assertion và không kiểm tra behavior. | Review test quality, branch cases và mutation evidence khi cần. |
| Giảm complexity bằng cách chuyển logic. | Vấn đề chỉ đổi vị trí. | Xem cả module, coupling, cohesion và dependency graph. |
| Hạ threshold để gate xanh. | Mức bảo đảm bị giảm mà không minh bạch. | Review policy change và công bố ảnh hưởng. |
| Không ghi analyzer/profile version. | Không giải thích được finding drift. | Lưu provenance cùng mỗi report. |
| Dùng metric để xếp hạng cá nhân. | Khuyến khích thao túng và che giấu vấn đề. | Dùng metric cho cải tiến hệ thống, không làm thước đo cá nhân đơn lẻ. |

## 24. Checklist giữ minh bạch trong legacy adoption

### Định nghĩa và dữ liệu

- [ ] Mỗi metric có định nghĩa, đơn vị, scope, baseline và owner.
- [ ] New-code và overall metrics được báo cáo riêng.
- [ ] Analyzer, plugin, profile và gate versions được ghi lại.
- [ ] Report gắn với commit SHA, analysis ID và thời điểm.
- [ ] Missing data, stale report và scan errors được thể hiện rõ.

### Ngoại lệ và thay đổi cách đo

- [ ] Exclusions có lý do, phạm vi hẹp, owner và review date.
- [ ] Suppressions có rationale và không bị tính là remediation.
- [ ] False positive, accepted risk, deferred và remediated có trạng thái riêng.
- [ ] Baseline, threshold, rule/profile và scope changes có audit trail.
- [ ] Gate override có người phê duyệt và thời hạn.

### Bằng chứng cải tiến

- [ ] Remediation liên kết với PR/commit và root cause.
- [ ] Có test hoặc bằng chứng phù hợp với mức rủi ro.
- [ ] Có scan mới trên đúng revision và report đầy đủ.
- [ ] Metric trước/sau dùng cùng định nghĩa hoặc ghi rõ điểm không tương đương.
- [ ] Đã kiểm tra vấn đề không chỉ bị chuyển sang module khác.
- [ ] Accepted risks có mitigation, owner và ngày review.

### Báo cáo và quản trị

- [ ] Báo cáo nêu cả tiến bộ, rủi ro còn lại và giới hạn dữ liệu.
- [ ] Metric được dùng để cải tiến quy trình và hệ thống, không xếp hạng cá nhân đơn lẻ.
- [ ] Có review định kỳ cho exclusions, suppressions và accepted risks.
- [ ] Có owner chịu trách nhiệm cho metric definitions và toolchain.
- [ ] Next actions có priority, deadline và acceptance criteria.

Giữ quá trình cải tiến minh bạch nghĩa là không để một con số đẹp thay thế bằng chứng. Khi nhóm giữ ổn định định nghĩa và baseline, công bố exclusions/suppressions, phân biệt remediation với accepted risk, và xác minh thay đổi bằng commit, test cùng report mới, các metric sẽ phản ánh đúng tiến bộ. Một dashboard trung thực có thể vẫn cho thấy nhiều nợ cũ; đó là thông tin cần thiết để ưu tiên công việc và cải thiện chất lượng một cách bền vững.
