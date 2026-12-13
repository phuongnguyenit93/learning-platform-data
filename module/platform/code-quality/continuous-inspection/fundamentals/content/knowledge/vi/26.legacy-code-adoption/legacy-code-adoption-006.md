# Nâng dần điều kiện cổng khi nhóm có khả năng đáp ứng

Khi đưa Quality Gate vào một codebase legacy, việc bật ngay nhiều điều kiện chặn merge có thể tạo ra lượng công việc vượt quá khả năng xử lý của nhóm. Mã cũ thường có finding tích lũy, coverage thấp ở một số module, duplication và complexity cao. Nếu gate đánh giá toàn bộ codebase mà không có baseline hoặc lộ trình phù hợp, một thay đổi nhỏ cũng có thể bị chặn bởi vấn đề tồn tại từ lâu.

Một cách triển khai bền vững là **nâng dần điều kiện cổng theo mức độ sẵn sàng của nhóm**. Nhóm bắt đầu bằng việc đo hiện trạng, chọn một số điều kiện có độ tin cậy cao, áp dụng trước cho mã mới, theo dõi khả năng xử lý và chỉ tăng mức kiểm soát khi có đủ bằng chứng. Mỗi bước cần gắn với năng lực thực tế: công cụ có tạo kết quả ổn định không, developer có hiểu finding không, reviewer có thể xác minh không, và nhóm có đủ thời gian xử lý vấn đề phát sinh không.

Mục tiêu không phải làm gate nghiêm nhất có thể trong thời gian ngắn. Mục tiêu là xây dựng một cổng chất lượng mà nhóm hiểu, có thể đáp ứng và duy trì qua nhiều chu kỳ phát triển, đồng thời ngăn chất lượng mã mới suy giảm.

## 1. Quality Gate trong bối cảnh codebase legacy

Quality Gate là tập hợp điều kiện dùng để đánh giá kết quả phân tích chất lượng mã. Điều kiện có thể dựa trên finding, coverage, duplication, security, reliability hoặc các measures khác mà nền tảng hỗ trợ.

Trong một codebase mới, nhóm có thể thiết lập tiêu chuẩn từ đầu và yêu cầu mọi thay đổi tuân thủ. Với codebase legacy, tình hình khác hơn:

- Nhiều vấn đề đã tồn tại trước khi hệ thống kiểm tra được triển khai.
- Một số module có test tốt, trong khi module khác gần như không có test tự động.
- Quy ước code có thể khác nhau giữa các giai đoạn phát triển.
- Một số rule mới có thể phát hiện hàng loạt issue lịch sử.
- Nhóm có năng lực xử lý và mức độ hiểu biết không đồng đều giữa các module.
- Thời gian sửa nợ kỹ thuật phải cạnh tranh với công việc tính năng và vận hành.

Vì vậy, điều kiện gate cần phân biệt rõ **chất lượng của toàn bộ codebase** và **chất lượng của phần thay đổi mới**. Một cách phổ biến là giữ baseline cho mã cũ, sau đó yêu cầu mã mới đáp ứng tiêu chuẩn ngày càng cao. Các finding legacy vẫn được ghi nhận, phân loại và quản lý qua backlog hoặc kế hoạch cải tiến.

## 2. Vì sao cần nâng điều kiện theo từng bước?

Nếu đưa nhiều điều kiện blocking cùng lúc, nhóm có thể gặp:

- PR bị chặn bởi hàng loạt finding không liên quan tới phần đang sửa.
- Developer tạo suppression hoặc ngoại lệ vội vàng để hoàn thành công việc.
- Reviewer phải xử lý quá nhiều cảnh báo trong mỗi lần review.
- Thời gian chờ merge tăng mà chất lượng thực tế chưa cải thiện tương ứng.
- Rule có false positive làm giảm niềm tin vào toàn bộ hệ thống.
- Nhóm tắt gate hoặc bỏ qua check khi áp lực giao hàng tăng.

Nâng dần điều kiện giúp nhóm kiểm chứng từng lớp kiểm soát, học cách xử lý finding và điều chỉnh quy trình trước khi mở rộng. Đây cũng là cách giới hạn phạm vi ảnh hưởng nếu một rule, baseline hoặc cấu hình gate chưa chính xác.

### Nguyên tắc triển khai

1. **Bắt đầu từ dữ liệu đáng tin cậy:** xác nhận scanner, report, Git metadata và baseline hoạt động đúng.
2. **Ưu tiên mã mới:** không để vấn đề lịch sử làm mọi PR bị chặn.
3. **Chọn điều kiện có giá trị cao:** bắt đầu với rủi ro nghiêm trọng và rule có độ chính xác tốt.
4. **Phù hợp năng lực xử lý:** số finding mới không vượt quá khả năng triage và khắc phục.
5. **Tăng mức kiểm soát có tiêu chí:** chỉ chuyển bước khi có bằng chứng đáp ứng.
6. **Giữ ngoại lệ có trách nhiệm:** mọi ngoại lệ cần phạm vi, owner, lý do và thời hạn xem lại.
7. **Đo tác động sau thay đổi:** theo dõi cả chất lượng và thời gian phản hồi của pipeline/PR.

## 3. Xác định mức độ sẵn sàng của nhóm

Không nên quyết định nâng gate chỉ dựa vào thời gian đã chạy pilot. Nhóm cần đánh giá cả độ tin cậy của công cụ, quy trình triage, khả năng khắc phục và mức độ ổn định của CI.

### Các chiều sẵn sàng

| Chiều đánh giá | Câu hỏi cần trả lời | Bằng chứng cần có |
|---|---|---|
| Độ tin cậy phân tích | Finding có đúng revision, đúng file và đúng baseline không? | Kết quả phân tích lặp lại, Git metadata, report validation |
| Độ hữu ích của rule | Finding có phản ánh vấn đề và có hành động cụ thể không? | Triage, true/false positive, actionability |
| Năng lực xử lý | Nhóm có thể xử lý số finding mới trong thời gian hợp lý không? | Backlog, owner, thời gian remediation, workload |
| Năng lực kiểm thử | Nhóm có thể bổ sung test khi gate yêu cầu coverage không? | Test strategy, thời gian test, độ ổn định test |
| Quy trình review | Reviewer hiểu điều kiện gate và cách xử lý ngoại lệ không? | Review checklist, decision record, phản hồi nhóm |
| Tích hợp CI | Gate có cập nhật ổn định và đúng commit không? | Pipeline success, ingestion status, webhook/API logs |
| Quản trị | Có người sở hữu profile, gate và ngoại lệ không? | Owner, phê duyệt, lịch xem xét |

### Maturity checklist

Trước khi chuyển một điều kiện từ advisory sang blocking, nhóm nên xác nhận:

- Finding được liên kết với đúng project, commit, branch và PR.
- Baseline/New Code definition đã được kiểm chứng.
- Rule có precision và actionability phù hợp với mức rủi ro.
- Nhóm biết cách xác minh false positive và finding không áp dụng.
- Có owner chịu trách nhiệm xử lý finding.
- Khối lượng finding mới có thể được xử lý trong năng lực hiện tại.
- CI không báo pass khi thiếu report hoặc analysis chưa hoàn tất.
- Có quy trình ngoại lệ và cách khôi phục khi gate cấu hình sai.

Một nhóm có thể sẵn sàng enforce điều kiện security nghiêm trọng nhưng chưa sẵn sàng enforce coverage cho mọi module. Mức sẵn sàng cần được đánh giá theo từng điều kiện và phạm vi, không nhất thiết là một trạng thái chung cho toàn dự án.

## 4. Thiết kế lộ trình từ quan sát tới blocking

Một lộ trình tham khảo gồm bốn giai đoạn. Tên gọi và cách cấu hình có thể khác giữa các nền tảng, nhưng logic triển khai vẫn tương tự.

```mermaid
flowchart TD
    A[Đo baseline và xác minh dữ liệu] --> B[Observe-only: thu thập và triage]
    B --> C[Advisory: cảnh báo và khuyến nghị]
    C --> D[Blocking có chọn lọc trên New Code]
    D --> E[Mở rộng điều kiện và phạm vi]
    E --> F[Theo dõi, hiệu chỉnh và duy trì]
    B --> G{Chưa đủ độ tin cậy?}
    G -- Có --> B
    G -- Không --> C
    C --> H{Nhóm đủ khả năng đáp ứng?}
    H -- Chưa --> C
    H -- Đủ --> D
```

### Giai đoạn 1: Observe-only

- Chạy analyzer và thu thập report trên phạm vi đã chọn.
- Lưu baseline và phân biệt finding legacy với finding mới.
- Chưa dùng Quality Gate làm required check chặn merge trong phạm vi thử nghiệm.
- Triage mẫu finding, đo precision và actionability.
- Xác minh pipeline, Git metadata, coverage report và kết quả server.

Kết quả mong đợi là nhóm hiểu độ tin cậy của dữ liệu và biết rule nào hữu ích. Lỗi kỹ thuật như scanner crash hoặc upload thất bại vẫn cần được báo riêng; observe-only không đồng nghĩa bỏ qua lỗi pipeline.

### Giai đoạn 2: Advisory

- Hiển thị trạng thái gate và finding trong PR.
- Yêu cầu reviewer xem các vấn đề quan trọng.
- Khuyến nghị sửa finding mới nhưng chưa chặn merge theo mọi điều kiện.
- Theo dõi số finding được sửa, chấp nhận ngoại lệ hoặc để lại backlog.
- Đo thời gian triage và tác động tới PR throughput.

Kết quả mong đợi là nhóm đã quen với phản hồi và có quy trình xử lý lặp lại được. Advisory cũng giúp phát hiện điều kiện gate quá nghiêm hoặc quá dễ mà không gây gián đoạn lớn.

### Giai đoạn 3: Blocking có chọn lọc

- Bắt đầu với điều kiện rủi ro cao, có độ tin cậy tốt.
- Áp dụng trên New Code hoặc một nhóm/module đã sẵn sàng.
- Chỉ bật required check sau khi owner và reviewer hiểu quy tắc.
- Có quy trình xử lý ngoại lệ khẩn cấp và audit trail.
- Theo dõi false positive, thời gian sửa và tác động tới merge.

Kết quả mong đợi là gate bắt đầu bảo vệ thay đổi mới mà không buộc nhóm xử lý toàn bộ nợ kỹ thuật lịch sử cùng lúc.

### Giai đoạn 4: Mở rộng và duy trì

- Mở rộng điều kiện sang module khác sau khi đánh giá readiness.
- Tăng dần ngưỡng coverage hoặc giảm ngưỡng duplication theo lộ trình.
- Thêm rule mới khi độ chính xác đã được kiểm chứng.
- Định kỳ xem lại exception, profile, baseline và gate.
- Theo dõi metric dài hạn và điều chỉnh khi kiến trúc hoặc năng lực nhóm thay đổi.

## 5. Bắt đầu với New Code để không bị nợ kỹ thuật lịch sử chặn lại

Với codebase legacy, một chiến lược hữu ích là tập trung gate vào mã mới. Điều này giúp ngăn PR thêm vấn đề mà không yêu cầu giải quyết ngay mọi finding cũ.

Ví dụ các điều kiện có thể áp dụng cho New Code:

- Không thêm vulnerability mới ở mức nghiêm trọng theo chính sách.
- Không thêm bug/reliability issue có mức rủi ro cao.
- Coverage của mã mới đạt ngưỡng được nhóm thống nhất.
- Duplication trên mã mới nằm trong giới hạn.
- Finding mới của một số rule maintainability không vượt ngưỡng.

Các điều kiện và measures cụ thể phụ thuộc công cụ, analyzer và cấu hình dự án. Không nên mặc định mọi metric đều có thể áp dụng giống nhau cho New Code; cần xác minh định nghĩa và cách tính trong nền tảng đang dùng.

### Baseline phải ổn định

Để New Code gate có ý nghĩa, cần xác định:

- Reference/target branch đúng của PR.
- Commit SHA được phân tích.
- Merge base hoặc baseline theo cấu hình nền tảng.
- Cách xử lý merge commit, rebase và branch release.
- Thời điểm thay đổi New Code definition.

Nếu baseline sai, finding cũ có thể bị tính là mới hoặc finding mới bị bỏ qua. Khi số liệu gate bất thường, cần kiểm tra SCM metadata và New Code definition trước khi thay đổi ngưỡng.

### Mã mới và mã cũ được quản lý riêng

| Phạm vi | Cách quản lý |
|---|---|
| New Code | Áp dụng gate tăng dần và ưu tiên không tạo thêm nợ kỹ thuật |
| Legacy code | Theo dõi baseline, phân loại và xử lý theo backlog/rủi ro |
| Legacy code được sửa | Xem xét finding liên quan tới phần thay đổi; tránh để sửa nhỏ làm phát sinh thêm vấn đề |
| Module trọng yếu | Có thể áp dụng điều kiện chặt hơn theo rủi ro và năng lực owner |

Không nên coi finding legacy là được miễn xử lý vĩnh viễn. Chúng cần được ưu tiên theo mức rủi ro, tần suất thay đổi, tác động vận hành và chi phí sửa.

## 6. Chọn thứ tự nâng điều kiện Quality Gate

Không có thứ tự bắt buộc cho mọi dự án. Thứ tự cần dựa trên rủi ro, độ tin cậy của rule và khả năng nhóm đáp ứng. Một cách tiếp cận tham khảo:

### Nhóm điều kiện có thể ưu tiên sớm

- Các vulnerability đã được xác nhận và có mức rủi ro nghiêm trọng.
- Các bug mới có khả năng gây lỗi nghiêm trọng, mất dữ liệu hoặc ảnh hưởng luồng chính.
- Các yêu cầu bắt buộc theo chính sách bảo mật hoặc tuân thủ.

Các điều kiện này cần được xác minh tốt và có quy trình xử lý rõ. Nếu scanner có false positive, cần review trước khi tạo ngoại lệ hoặc chặn merge.

### Nhóm điều kiện cần đánh giá năng lực

- Coverage trên mã mới.
- Duplication trên mã mới.
- Maintainability/code smell mới.
- Complexity của phần thay đổi.
- Một số chỉ số về test hoặc maintainability khác.

Những điều kiện này có thể tạo nhiều công việc refactor hoặc bổ sung test. Nên xem phân bố metric hiện tại, thời gian xử lý và khả năng tạo test trước khi đặt ngưỡng blocking.

### Ví dụ lộ trình theo điều kiện

| Điều kiện | Observe | Advisory | Blocking ban đầu | Mở rộng |
|---|---|---|---|---|
| Vulnerability nghiêm trọng mới | Xác minh finding và nguồn dữ liệu | Hiển thị rõ, yêu cầu security review | Chặn theo chính sách đã duyệt | Mở rộng theo category/risk |
| Bug mới mức cao | Đo precision và tác động | Yêu cầu reviewer xem xét | Chặn khi rule đáng tin cậy | Mở rộng rule đã kiểm chứng |
| Coverage New Code | Đo baseline và phân bố | Hiển thị xu hướng, nhắc bổ sung test | Đặt ngưỡng khả thi ban đầu | Tăng dần ngưỡng theo chu kỳ |
| Duplication New Code | Xác định cách đo và nguồn trùng | Cảnh báo block trùng lớn | Chặn khi vượt giới hạn đã thống nhất | Giảm dần ngưỡng nếu nhóm đáp ứng |
| Code smell/complexity | Phân loại finding hữu ích | Đưa vào review checklist | Chọn rule có actionability cao | Bổ sung rule theo bằng chứng |

Đây là cách tổ chức tham khảo, không phải chính sách mặc định. Một dự án có yêu cầu bảo mật cao có thể cần enforce một số điều kiện security ngay từ đầu theo quy trình chuyên trách; dự án khác có thể cần giai đoạn xác minh dữ liệu trước khi gate có hiệu lực.

## 7. Đặt ngưỡng dựa trên dữ liệu và năng lực xử lý

Ngưỡng gate cần đủ rõ để tạo hành vi mong muốn và đủ thực tế để nhóm có thể duy trì.

### Với coverage

Nếu coverage hiện tại của codebase thấp, đặt ngưỡng overall rất cao có thể làm mọi PR bị chặn. Có thể bắt đầu bằng ngưỡng New Code thấp hơn mục tiêu dài hạn, sau đó nâng dần khi nhóm đã có test strategy và thời gian bổ sung test.

Trước khi đặt ngưỡng, hãy kiểm tra:

- Coverage được đo theo line, branch hay metric nào.
- Report có bao phủ đúng source/module không.
- Generated code, test utility và file không cần đo có được xử lý nhất quán không.
- Unit/integration test có ổn định không.
- Ngưỡng có khuyến khích test có assertion hữu ích hay chỉ tăng số dòng được thực thi.

Coverage cao không tự chứng minh test tốt. Gate coverage nên đi cùng review test và các kiểm tra hành vi quan trọng.

### Với duplication

Duplication có thể xuất hiện do đoạn code được sinh, cấu trúc framework hoặc logic lặp thực sự. Trước khi đặt ngưỡng, cần hiểu cách analyzer xác định duplicated block, số dòng tối thiểu và phạm vi so sánh.

Có thể ưu tiên chặn block trùng mới có kích thước đáng kể, sau đó mở rộng khi nhóm có khả năng refactor. Không nên yêu cầu loại bỏ mọi đoạn lặp nhỏ nếu việc trích xuất abstraction làm mã khó hiểu hơn.

### Với complexity và maintainability

Complexity là tín hiệu để xem xét cấu trúc, không phải mục tiêu tối ưu độc lập. Một ngưỡng cứng trên toàn codebase có thể không phản ánh đúng độ khó nghiệp vụ. Nên tập trung vào phương thức hoặc phần mã mới có nhánh xử lý khó test/review và dùng code review để xác minh giá trị của refactor.

### Với finding bảo mật và reliability

Mức độ rủi ro, khả năng khai thác, exposure và độ tin cậy của rule cần được xem xét. Không nên dùng cùng một cách xử lý cho vulnerability đã xác nhận, security hotspot cần review và code smell thông thường.

## 8. Đánh giá năng lực xử lý của nhóm

Một gate có thể phát hiện vấn đề đúng nhưng vẫn không bền vững nếu nhóm không có thời gian xử lý. Trước khi tăng điều kiện, cần xem lượng công việc phát sinh so với năng lực thực tế.

Các dữ liệu hữu ích:

- Số finding mới mỗi tuần hoặc mỗi sprint.
- Số finding được triage và số finding được xác nhận.
- Số finding được sửa, chấp nhận rủi ro hoặc chuyển backlog.
- Median/p90 thời gian từ phát hiện tới triage.
- Median/p90 thời gian từ xác nhận tới khắc phục.
- Số PR bị chặn và thời gian chờ do gate.
- Số ngoại lệ được tạo và số ngoại lệ quá hạn.
- Số finding bị reopen hoặc tái xuất hiện.

### Ước lượng tải xử lý

Ví dụ, một nhóm có thể triage 20 finding mới mỗi tuần nhưng chỉ khắc phục được 8 finding. Nếu gate tạo 30 finding cần xử lý mỗi tuần, backlog sẽ tăng dù nhóm làm việc liên tục.

Trong trường hợp đó, cần giảm nhiễu, ưu tiên rủi ro, tăng năng lực test/refactor hoặc giới hạn phạm vi enforce. Không nên chỉ tăng ngưỡng hoặc tắt rule để làm dashboard đẹp hơn.

### Theo dõi tải theo nhóm/module

Một nhóm sở hữu nhiều module legacy có thể có workload lớn hơn nhóm sở hữu dịch vụ mới. Nên phân tích theo owner và module để điều chỉnh lộ trình phù hợp. Tuy nhiên, không nên dùng số finding thô để xếp hạng cá nhân hoặc nhóm nếu chưa tính đến quy mô, độ phức tạp và rủi ro của codebase.

## 9. Quản lý ngoại lệ khi gate đã bắt đầu chặn

Khi chuyển sang blocking, sẽ có trường hợp cần ngoại lệ: sự cố production, thay đổi khẩn cấp, false positive chưa kịp sửa hoặc dependency bên ngoài chưa thể nâng cấp.

Một ngoại lệ có trách nhiệm cần:

- Finding/condition hoặc PR được áp dụng ngoại lệ.
- Phạm vi hẹp và thời gian hiệu lực.
- Lý do và bằng chứng.
- Rủi ro được chấp nhận.
- Biện pháp giảm thiểu tạm thời.
- Owner chịu trách nhiệm xử lý.
- Người có thẩm quyền phê duyệt.
- Ngày xem xét lại hoặc hết hạn.

Không nên dùng một token hoặc quyền admin chung để bỏ qua gate mà không lưu lý do. Nếu nền tảng hỗ trợ bypass, cần kiểm soát quyền và audit trail. Ngoại lệ khẩn cấp cần được xem lại sau khi tình huống ổn định.

### Phân biệt ngoại lệ với false positive

- **False positive:** analyzer báo sai; cần bằng chứng và có thể điều chỉnh rule.
- **Accepted risk:** vấn đề có thật nhưng được phê duyệt không sửa hoặc hoãn.
- **Emergency bypass:** bỏ qua gate tạm thời vì tình huống khẩn cấp, cần lý do và review sau đó.
- **Technical failure:** scanner/CI/report không hoạt động; đây không phải lý do để coi gate passed.

## 10. Rollout gate theo module và nhóm

Không nhất thiết bật cùng một điều kiện trên toàn repository trong cùng một ngày. Có thể triển khai theo nhóm/module dựa trên mức sẵn sàng.

### Chọn module thí điểm

Ưu tiên module có:

- Owner rõ ràng và reviewer có khả năng hỗ trợ.
- CI ổn định và test đủ tin cậy.
- Phạm vi source tương đối rõ.
- Một số finding đại diện để kiểm chứng rule.
- Mức rủi ro đủ quan trọng để tạo giá trị học hỏi.

Không chỉ chọn module sạch nhất. Cần thử nghiệm trên module có điều kiện thực tế khác nhau trước khi mở rộng.

### Mở rộng theo wave

| Wave | Phạm vi | Điều kiện chuyển tiếp |
|---|---|---|
| Pilot | Một vài module đại diện | Dữ liệu đúng, rule được triage, owner hiểu workflow |
| Wave 1 | Các module có CI/test ổn định | Tỷ lệ finding hữu ích và tải xử lý nằm trong khả năng |
| Wave 2 | Module legacy phức tạp hơn | Có kế hoạch backlog, ngoại lệ và hỗ trợ owner |
| Broad adoption | Phần lớn repository | Gate được quản trị, dashboard và quy trình vận hành ổn định |

Các wave có thể chồng lấn. Nếu một module chưa sẵn sàng, có thể giữ advisory trong khi module khác đã enforce. Cần ghi rõ phạm vi gate để developer không bị bất ngờ.

## 11. Quản lý thay đổi điều kiện gate

Mỗi lần tăng hoặc thay đổi gate nên được xem là một thay đổi quy trình có ảnh hưởng tới toàn nhóm.

Quy trình đề xuất:

1. Nêu lý do và bằng chứng cho điều kiện mới.
2. Xác định module, branch, loại PR và ngày hiệu lực.
3. Chạy thử ở chế độ advisory để đo số PR có thể bị chặn.
4. Đánh giá finding mẫu, false positive và workload dự kiến.
5. Thông báo developer/reviewer và cập nhật tài liệu.
6. Xin phê duyệt từ owner phù hợp.
7. Bật required check hoặc ngưỡng mới.
8. Theo dõi sự cố và phản hồi trong giai đoạn đầu.
9. Điều chỉnh hoặc rollback nếu có bằng chứng gate sai hoặc tạo tác động không chấp nhận được.

### Version hóa cấu hình

Nên lưu hoặc ghi nhận:

- Quality Gate name/ID và version nếu nền tảng hỗ trợ.
- Điều kiện cũ và mới.
- Ngưỡng cũ và mới.
- Quality Profile/analyzer version liên quan.
- New Code definition và baseline.
- Người đề xuất, người phê duyệt và ngày hiệu lực.
- Kết quả thử nghiệm trước khi áp dụng.

Nếu metric thay đổi sau khi nâng analyzer hoặc profile, cần phân biệt ảnh hưởng của rule mới với ảnh hưởng của gate mới. Nếu thay đổi nhiều yếu tố cùng lúc, việc tìm nguyên nhân sẽ khó hơn.

## 12. Theo dõi tác động sau khi nâng gate

Sau khi chuyển một điều kiện sang blocking, cần đánh giá cả hiệu quả chất lượng và ảnh hưởng tới quy trình phát triển.

### Chỉ số chất lượng

- Số bug/vulnerability mới được ngăn trước merge.
- Coverage New Code và xu hướng theo thời gian.
- Duplication/complexity trên phần mã mới.
- Tỷ lệ finding được xác nhận là true positive.
- Số finding tái xuất hiện sau khi sửa.
- Số ngoại lệ và thời gian tồn tại của ngoại lệ.

### Chỉ số luồng phát triển

- Thời gian từ push tới Quality Gate result.
- Thời gian PR chờ do gate.
- Tỷ lệ PR bị chặn và nguyên nhân.
- Thời gian triage và remediation.
- Tỷ lệ retry, lỗi scanner và report ingestion.
- Tỷ lệ bypass hoặc emergency exception.

Nếu số finding giảm nhưng số suppression tăng mạnh, có thể nhóm đang tắt rule thay vì cải thiện mã. Nếu gate fail nhiều nhưng phần lớn là lỗi report hoặc false positive, cần sửa pipeline/rule trước khi tăng độ nghiêm.

### Xem xét định kỳ

Nên có buổi review định kỳ với developer, code owner, quality owner và security owner khi cần. Nội dung gồm:

- Điều kiện nào tạo giá trị?
- Điều kiện nào tạo nhiều nhiễu?
- Nhóm có đáp ứng workload không?
- Có ngoại lệ nào quá hạn?
- Có module nào cần hỗ trợ thêm?
- Có cần tăng ngưỡng hoặc thêm rule không?
- Có cần rollback hoặc chuyển một điều kiện về advisory không?

## 13. Ví dụ lộ trình nâng gate cho một service legacy

Giả sử `order-service` có coverage tổng thể thấp, nhiều code smell lịch sử và một số finding bảo mật. Nhóm muốn cải thiện chất lượng nhưng vẫn phải duy trì nhịp phát hành.

### Bước 1: Baseline

Nhóm chạy phân tích toàn project, ghi commit SHA, profile, rule, finding và measures. Các issue cũ được đưa vào backlog theo module và mức rủi ro. Nhóm xác minh New Code definition và PR analysis.

### Bước 2: Observe

Trong giai đoạn đầu, scanner chạy trên mọi PR. Quality Gate hiển thị kết quả nhưng chưa chặn merge. Nhóm triage finding mới, đo precision, kiểm tra coverage report và xác định rule gây false positive.

### Bước 3: Advisory

Reviewer được yêu cầu xem các bug/vulnerability mới và coverage của phần thay đổi. Nhóm khuyến nghị sửa duplication hoặc complexity mới nhưng chưa áp dụng mọi điều kiện thành blocking. Mỗi finding có owner hoặc quyết định rõ.

### Bước 4: Blocking có chọn lọc

Sau khi rule bảo mật và bug mức cao được xác minh, nhóm áp dụng required check cho các điều kiện này trên New Code. Coverage được đặt ngưỡng ban đầu dựa trên phân bố test hiện tại và khả năng bổ sung test. Duplication/complexity tiếp tục advisory trong module chưa sẵn sàng.

### Bước 5: Nâng dần

Sau vài chu kỳ, nhóm xem tỷ lệ PR bị chặn, thời gian remediation và test stability. Nếu nhóm đáp ứng được ngưỡng coverage hiện tại, có thể nâng mục tiêu cho PR mới. Module khác chỉ chuyển sang blocking sau khi owner và CI của module đó đạt tiêu chí readiness.

### Kết quả cần quan sát

- PR mới ít tạo thêm issue nghiêm trọng.
- Coverage của phần thay đổi có xu hướng tăng.
- Finding legacy được quản lý trong backlog thay vì làm mọi PR bị chặn.
- Số ngoại lệ không tăng vô kiểm soát.
- Thời gian phản hồi và merge vẫn nằm trong mục tiêu của nhóm.

Các kết quả này cần được đo thực tế; không nên coi là tự động xảy ra chỉ vì đã bật Quality Gate.

## 14. Các sai lầm thường gặp khi nâng điều kiện cổng

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Bật tất cả điều kiện blocking cùng lúc | Khối lượng finding vượt khả năng nhóm | Triển khai theo mức rủi ro và readiness |
| Dùng overall metric để chặn PR mới | Nợ kỹ thuật cũ làm PR nhỏ thất bại | Tách New Code và legacy baseline |
| Nâng ngưỡng theo cảm tính | Gate tạo workload không dự đoán được | Dùng phân bố metric và dữ liệu xử lý |
| Chỉ nhìn số finding giảm | Có thể do tắt rule hoặc tăng suppression | Theo dõi rule/profile và chất lượng xử lý |
| Cho rằng mọi team sẵn sàng như nhau | Module phức tạp bị áp dụng gate quá sớm | Rollout theo module và owner |
| Không có quy trình exception | Developer tìm cách bypass ngoài kiểm soát | Ngoại lệ hẹp, có phê duyệt và thời hạn |
| Không theo dõi PR throughput | Chất lượng tăng nhưng delivery bị nghẽn | Đo cả chất lượng và flow metrics |
| Không thử advisory trước | Phát hiện lỗi cấu hình khi đã chặn merge | Chạy thử và thông báo trước khi enforce |
| Giữ gate sai vì sợ rollback | Tích lũy workaround và mất niềm tin | Có tiêu chí rollback và sửa cấu hình minh bạch |
| Coi gate passed là chất lượng tuyệt đối | Bỏ qua rủi ro ngoài phạm vi rule | Kết hợp test, review và kiểm soát vận hành |

## 15. Checklist trước khi nâng một điều kiện gate

- [ ] Có mục tiêu rõ cho điều kiện muốn nâng.
- [ ] Baseline và New Code definition đã được xác minh.
- [ ] Rule/measure tạo kết quả ổn định và đúng revision.
- [ ] Finding mẫu đã được triage; false positive được ghi nhận.
- [ ] Developer/reviewer hiểu ý nghĩa và hành động khi gate fail.
- [ ] Có owner xử lý và năng lực remediation phù hợp.
- [ ] Ngưỡng được chọn dựa trên dữ liệu, rủi ro và workload.
- [ ] Điều kiện đã chạy advisory trước khi blocking nếu phù hợp.
- [ ] Phạm vi module/branch/PR và ngày hiệu lực được công bố.
- [ ] Ngoại lệ có người phê duyệt, lý do, biện pháp giảm thiểu và hạn xem lại.
- [ ] CI phân biệt gate fail với scanner, upload hoặc server error.
- [ ] Có cách rollback hoặc hạ mức kiểm soát khi cấu hình sai.
- [ ] Có dashboard theo dõi PR blocked, time to remediation và false positive.
- [ ] Có lịch review gate, profile và ngoại lệ sau khi triển khai.

## Kết luận

Nâng dần điều kiện Quality Gate là cách giúp codebase legacy cải thiện mà không biến toàn bộ nợ kỹ thuật lịch sử thành rào cản cho mọi thay đổi. Nhóm cần bắt đầu từ baseline và dữ liệu phân tích đáng tin cậy, áp dụng trước cho New Code, rồi đi từ observe-only sang advisory và blocking có chọn lọc. Mỗi lần tăng điều kiện phải dựa trên độ chính xác của rule, mức độ rủi ro, năng lực triage/remediation và tác động tới PR flow. Khi ngoại lệ có kiểm soát, cấu hình được version hóa và hiệu quả được đo định kỳ, Quality Gate có thể tăng mức bảo vệ theo khả năng thực tế của nhóm và duy trì được trong dài hạn.
