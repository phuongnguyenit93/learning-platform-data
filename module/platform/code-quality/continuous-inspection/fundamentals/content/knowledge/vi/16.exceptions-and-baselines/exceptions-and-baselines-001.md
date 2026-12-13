# Đường cơ sở là gì và cách ghi nhận vấn đề tồn tại trước khi áp dụng

Khi bắt đầu áp dụng phân tích chất lượng mã liên tục cho một repository đã phát triển lâu năm, scanner có thể phát hiện hàng trăm hoặc hàng nghìn vấn đề đã tồn tại từ trước. Nếu ngay lập tức dùng toàn bộ findings lịch sử làm điều kiện chặn mọi commit và pull request (PR), nhóm có thể không hợp nhất được những thay đổi mới dù chúng không tạo thêm vấn đề. Ngược lại, nếu bỏ qua toàn bộ findings cũ, các lỗi nghiêm trọng và rủi ro bảo mật vẫn có thể tiếp tục tồn tại mà không có người chịu trách nhiệm.

Đường cơ sở (baseline) giúp mô tả trạng thái chất lượng tại một mốc xác định. Nhờ baseline, nhóm có thể phân biệt vấn đề đã tồn tại trước khi áp dụng chính sách mới với vấn đề phát sinh từ thay đổi sau đó. Để baseline có giá trị, nhóm phải ghi lại snapshot, phạm vi phân tích, cấu hình công cụ và danh mục vấn đề hiện hữu. Baseline là mốc để đo và quản lý tiến độ; nó không phải giấy phép bỏ qua rủi ro.

## Đường cơ sở trong kiểm tra chất lượng mã

Baseline là tập thông tin tham chiếu được chốt tại một thời điểm hoặc phiên bản mã cụ thể. Nó có thể bao gồm:

- Commit hoặc tag làm mốc, branch và thời điểm phân tích.
- Danh sách file, module và ngôn ngữ nằm trong phạm vi.
- Phiên bản scanner, rule, Quality Profile và tham số phân tích.
- Kết quả metric ban đầu như coverage, duplication và complexity.
- Danh mục findings đã tồn tại, loại, severity, vị trí và trạng thái xác minh.
- Các ngoại lệ đã được phê duyệt, owner, lý do và thời điểm xem xét lại.

Baseline trả lời câu hỏi: “Tại mốc này, hệ thống đã có những vấn đề nào và chất lượng đang ở trạng thái nào?” Khi có thay đổi mới, nhóm có thể so sánh kết quả với baseline để biết điều gì đã được xử lý, điều gì còn tồn tại và điều gì mới xuất hiện.

Không nên dùng từ baseline cho mọi loại mốc mà không nêu rõ ý nghĩa. Trong thực tế có thể có nhiều mốc tham chiếu:

| Loại baseline | Mục đích | Ví dụ |
|---|---|---|
| **Code baseline** | Xác định phiên bản mã làm mốc phân tích. | Commit SHA của nhánh chính tại thời điểm bắt đầu áp dụng scanner. |
| **Quality baseline** | Ghi nhận trạng thái metric và findings tại mốc đó. | Coverage 62%, duplication 8%, danh sách issue đang mở. |
| **New-code reference** | Xác định thay đổi nào được xem là mã mới. | Merge base của PR, lần phát hành trước hoặc một mốc thời gian được chọn. |
| **Exception baseline/register** | Ghi nhận các vấn đề được tạm chấp nhận hoặc loại khỏi điều kiện gate theo chính sách. | Danh sách finding legacy có owner, lý do và hạn xem xét. |

Các mốc này liên quan nhưng không thay thế nhau. Commit baseline cho biết mã nào được đo; quality baseline ghi lại kết quả đo; new-code reference xác định phạm vi thay đổi; exception register ghi nhận quyết định quản trị đối với một vấn đề cụ thể.

## Vì sao cần ghi nhận vấn đề tồn tại trước khi áp dụng?

### Tránh quy nhầm vấn đề cũ cho thay đổi mới

Một PR sửa một dòng trong file có sẵn 20 findings. Nếu không có baseline, người viết có thể bị yêu cầu xử lý toàn bộ vấn đề dù phần lớn không liên quan đến thay đổi. Việc ghi nhận trạng thái trước đó giúp reviewer xác định finding nào đã tồn tại, finding nào mới xuất hiện và finding cũ nào bị ảnh hưởng bởi thay đổi hiện tại.

### Áp dụng Quality Gate theo từng bước

Nhóm có thể bắt đầu bằng gate nghiêm ngặt cho mã mới: không tạo thêm bug hoặc vulnerability nghiêm trọng, bổ sung test cho logic thay đổi và kiểm soát duplication/complexity mới. Những findings cũ được theo dõi trong backlog riêng với mức ưu tiên và owner. Cách này cho phép tiêu chuẩn mới có hiệu lực ngay mà không buộc mọi PR phải giải quyết toàn bộ nợ kỹ thuật lịch sử.

### Đo được tiến độ cải thiện

Nếu chỉ xem tổng số findings ở mỗi lần quét, nhóm khó biết số lượng thay đổi do sửa mã, do rule/profile thay đổi hay do phạm vi phân tích khác đi. Baseline và snapshot nhất quán giúp đo số vấn đề đã đóng, số vấn đề mới phát sinh, xu hướng metric và mức độ hoàn thành kế hoạch legacy.

### Tạo căn cứ cho ngoại lệ có kiểm soát

Một số findings có thể chưa sửa ngay vì chi phí refactor lớn, thiếu khả năng tái hiện hoặc phụ thuộc hệ thống khác. Baseline giúp ghi nhận vấn đề đã tồn tại, nhưng quyết định chấp nhận rủi ro vẫn cần đánh giá, người phê duyệt, phạm vi, biện pháp giảm thiểu và thời hạn xem xét. Chỉ có mặt trong baseline không đồng nghĩa finding đã được miễn trừ.

## Chọn mốc baseline phù hợp

Mốc baseline cần ổn định, có thể tái tạo và phù hợp với cách nhóm phát triển. Một số lựa chọn thường gặp:

### Commit hoặc tag cố định

Chọn một commit trên nhánh chính hoặc tag phát hành làm mốc. Cách này dễ truy vết vì Git commit có định danh cụ thể. Phù hợp khi nhóm bắt đầu áp dụng scanner hoặc Quality Gate từ một phiên bản đã thống nhất.

Ưu điểm là kết quả có thể gắn với đúng source SHA. Hạn chế là khi nhánh chính tiếp tục phát triển, nhóm cần phân biệt baseline ban đầu với snapshot mới nhất. Không nên di chuyển commit baseline chỉ để thay đổi số findings được xem là mới.

### Lần phát hành gần nhất

Chọn tag hoặc release trước làm mốc để theo dõi thay đổi kể từ lần phát hành. Cách này phù hợp với nhóm có nhịp release rõ ràng và muốn xem chất lượng của phần mã phát triển giữa hai lần phát hành.

Cần xác định rõ tag nào được dùng, cách xử lý hotfix và nhánh phát hành song song. Nếu tag bị thay đổi hoặc thiếu lịch sử, kết quả so sánh có thể không còn tái lập được.

### Merge base của PR

Khi kiểm tra PR, merge base giữa nhánh nguồn và nhánh đích thường được dùng để xác định diff. Đây là mốc so sánh động theo quan hệ giữa hai nhánh, không phải baseline cố định cho toàn dự án.

CI cần fetch đủ lịch sử và đúng target branch. Khi PR được rebase hoặc nhánh đích thay đổi, merge base có thể thay đổi; vì vậy kết quả phân tích cần gắn với source SHA và base SHA của lần chạy.

### Mốc thời gian

Một số công cụ cho phép xác định mã mới theo ngày hoặc khoảng thời gian. Cách này có thể hữu ích khi nhóm không có release đều đặn, nhưng cần hiểu cách công cụ gán thời gian cho commit và xử lý nhánh được hợp nhất. Mốc thời gian đơn lẻ có thể khó tái tạo hơn commit SHA nếu lịch sử Git bị viết lại.

### Tiêu chí chọn baseline

Hãy cân nhắc các câu hỏi:

- Nhóm cần đánh giá chất lượng tại thời điểm bắt đầu áp dụng hay thay đổi kể từ release trước?
- PR có luôn biết chính xác nhánh đích và merge base không?
- Repository có nhiều nhánh release hoặc hotfix song song không?
- Lịch sử Git có đầy đủ trong CI không?
- Có thể tái tạo lại kết quả bằng cùng commit, scanner và cấu hình không?
- Khi thay đổi baseline, ai phê duyệt và cần ghi lại tác động nào?

Một repository có thể dùng code baseline cố định để quản lý nợ kỹ thuật và merge-base reference để kiểm tra PR. Hãy đặt tên rõ cho từng loại mốc để tránh dùng lẫn.

## Quy trình tạo quality baseline ban đầu

Một baseline đáng tin cần được tạo từ dữ liệu hợp lệ, không chỉ từ trang tổng quan của scanner. Có thể thực hiện theo các bước sau:

1. **Chọn snapshot:** xác định repository, branch, commit SHA hoặc tag và thời điểm bắt đầu.
2. **Chốt phạm vi:** xác định module, thư mục, ngôn ngữ, mã sản phẩm, mã test, generated code và vendor có được tính hay không.
3. **Chốt công cụ và cấu hình:** ghi phiên bản scanner, plugin, rule, Quality Profile, tham số và chính sách include/exclude.
4. **Xác nhận dữ liệu đầu vào:** bảo đảm scanner đọc đúng file, nhận được metadata SCM, test report và coverage report cần thiết.
5. **Chạy phân tích đầy đủ:** lưu log, kết quả metric, findings và trạng thái Quality Gate tại snapshot.
6. **Kiểm tra tính hợp lệ:** xác minh không có lỗi phân tích, thiếu report hoặc nhầm project/branch/commit; phân biệt dữ liệu thiếu với giá trị bằng không.
7. **Rà soát findings:** phân loại loại vấn đề, xác nhận sơ bộ, phát hiện trùng lặp và xác định vấn đề cần chuyên gia đánh giá.
8. **Ghi danh mục legacy:** lưu các findings tồn tại trước khi chính sách mới có hiệu lực, cùng owner, priority và trạng thái.
9. **Phê duyệt và công bố baseline:** người phụ trách chất lượng, owner module và chuyên gia cần thiết xác nhận phạm vi và giới hạn.
10. **Bắt đầu áp dụng gate:** đặt điều kiện cho mã mới, đồng thời quản lý findings cũ theo kế hoạch riêng.

Không nên tạo baseline từ một lần phân tích có dữ liệu thiếu rồi dùng nó làm mốc chính thức. Nếu coverage report chưa được nhập hoặc scanner bỏ sót một thư mục nguồn, baseline phải được sửa hoặc đánh dấu chưa đầy đủ trước khi áp dụng gate phụ thuộc vào metric đó.

## Ghi nhận danh mục vấn đề đã tồn tại

Một danh mục legacy hữu ích cần đủ thông tin để người khác hiểu finding và theo dõi tới khi xử lý. Tùy hệ thống, dữ liệu có thể nằm trong issue tracker, dashboard phân tích hoặc một bản ghi quản lý nợ kỹ thuật.

Thông tin nên ghi lại:

- **Định danh:** issue key hoặc fingerprint ổn định của scanner.
- **Nguồn:** repository/project, rule ID, loại finding và phiên bản profile.
- **Vị trí:** file, symbol/hàm, dòng hoặc vùng mã tại baseline.
- **Phiên bản:** baseline SHA, branch, snapshot và ngày phân tích.
- **Phân loại:** bug, vulnerability, code smell, security hotspot hoặc nhóm phù hợp.
- **Severity và priority:** mức độ do công cụ đánh giá và mức ưu tiên nội bộ sau khi xem rủi ro.
- **Bằng chứng:** mô tả điều kiện, đường đi dữ liệu, test, log hoặc lý do cần xác minh.
- **Trạng thái xác minh:** confirmed, needs review, false positive hoặc chưa đủ dữ liệu.
- **Owner:** team/module owner và cá nhân theo dõi.
- **Kế hoạch:** ticket, hạn xử lý, biện pháp giảm thiểu và lần xem xét tiếp theo.
- **Ngoại lệ:** quyết định chấp nhận hoặc hoãn, người phê duyệt, phạm vi và ngày hết hạn nếu có.

Ví dụ một bản ghi rút gọn:

| Trường | Giá trị minh họa |
|---|---|
| Finding | `ISSUE-482` / rule `complex-condition` |
| Project/module | `order-service` |
| Baseline | `main` tại commit `a1b2c3d` |
| Vị trí | `src/order/RefundService.java`, hàm `calculateRefund` |
| Loại / severity | Code smell / Major |
| Trạng thái | Confirmed, tồn tại trước ngày áp dụng gate |
| Owner | Team Order Platform |
| Priority | P2 - xử lý khi thay đổi luồng refund |
| Kế hoạch | Bổ sung test characterization, sau đó tách chính sách tính hoàn tiền |
| Ngoại lệ | Không có; vẫn nằm trong backlog legacy |

Các giá trị trên chỉ minh họa cấu trúc. Không cần sao chép mọi trường vào nhiều hệ thống nếu đã có một nguồn dữ liệu chính thức; quan trọng là có thể truy vết từ finding tới snapshot, owner và quyết định xử lý.

### Phân biệt finding cũ với finding mới

Khi có snapshot mới, việc phân loại cần dựa trên cùng định nghĩa baseline và khả năng đối chiếu finding. Có thể gặp các trường hợp:

- **Existing:** finding đã có trong baseline và vẫn còn tồn tại.
- **New:** finding không có trong baseline nhưng xuất hiện trong phạm vi mới được phân tích.
- **Fixed/Resolved:** finding có trong baseline nhưng không còn xuất hiện sau thay đổi; cần xác nhận trên commit mới.
- **Reopened/Regression:** finding đã được đóng nhưng xuất hiện lại hoặc cùng nguyên nhân tái phát.
- **Changed/Relocated:** finding có thể đã di chuyển do refactor, đổi tên file hoặc thay đổi cách scanner định danh.
- **Unknown:** không đủ dữ liệu để đối chiếu do thiếu lịch sử, thay đổi rule hoặc phạm vi không tương đương.

Không nên coi mọi finding biến mất là đã sửa. Nó có thể biến mất vì file bị loại trừ, rule bị tắt, severity thay đổi hoặc scanner không phân tích được file. Tương tự, finding mới xuất hiện có thể do rule/profile mới được bật chứ không phải mã vừa tạo ra vấn đề. Khi cấu hình thay đổi, cần đánh dấu nguyên nhân để báo cáo không quy nhầm thay đổi kết quả cho code change.

## Baseline không phải là danh sách miễn trừ

Đây là điểm quản trị quan trọng nhất. Một finding nằm trong baseline chỉ có nghĩa là nó đã tồn tại ở mốc được ghi nhận. Nó không tự động có nghĩa:

- Finding đã được xác minh là false positive.
- Finding không còn rủi ro hoặc không cần sửa.
- Người quản lý đã chấp nhận rủi ro.
- Finding được miễn khỏi mọi Quality Gate trong tương lai.
- Finding có thể tiếp tục tồn tại vô thời hạn mà không cần owner.

Baseline giúp phân biệt thời điểm phát sinh; exception là quyết định có chủ đích về cách xử lý một vấn đề cụ thể. Hai khái niệm cần được lưu riêng.

Ví dụ, một vulnerability đã tồn tại trước khi áp dụng scanner vẫn là vulnerability cần xử lý. Nó có thể không được tính là finding mới trong gate của PR, nhưng phải có owner, priority và kế hoạch khắc phục theo chính sách bảo mật. Nếu tổ chức chấp nhận tạm thời, quyết định đó cần được phê duyệt và rà soát lại.

## Phân loại và ưu tiên vấn đề trong baseline

Không nên xử lý legacy backlog chỉ theo số lượng hoặc thứ tự scanner liệt kê. Hãy ưu tiên dựa trên rủi ro và tác động:

| Nhóm | Ví dụ | Cách quản lý |
|---|---|---|
| Rủi ro bảo mật cao | Quyền truy cập thiếu kiểm soát, luồng dữ liệu nhạy cảm không an toàn. | Chuyển tới security owner, đánh giá khả năng khai thác và thời hạn theo chính sách bảo mật. |
| Bug ảnh hưởng tính đúng đắn | Tính sai tiền, mất dữ liệu, lỗi giao dịch hoặc trạng thái không nhất quán. | Giao module owner, bổ sung test tái hiện và kế hoạch sửa. |
| Nợ kỹ thuật thường xuyên gây lỗi | Hàm phức tạp trong module hay thay đổi, duplication làm lệch chính sách. | Ưu tiên khi có thay đổi liên quan; chia refactor thành bước nhỏ. |
| Vấn đề bảo trì ít rủi ro | Tên chưa rõ, cấu trúc lặp nhỏ ở khu vực ổn định. | Đưa vào backlog hoặc xử lý khi có cơ hội. |
| Finding chưa đủ bằng chứng | Hotspot hoặc cảnh báo phụ thuộc cấu hình chưa được xác minh. | Giao người có chuyên môn triage; không đánh dấu false positive chỉ vì chưa tái hiện. |

Priority cần xét severity, khả năng xảy ra, mức phơi bày, dữ liệu bị ảnh hưởng, tần suất thay đổi và chi phí sửa. Một finding severity trung bình ở luồng giao dịch đang được sửa thường có thể xử lý sớm hơn một code smell thấp ở module ít thay đổi.

## Kết nối baseline với Quality Gate cho mã mới

Khi baseline được chốt, nhóm có thể áp dụng gate theo nguyên tắc không làm chất lượng phần thay đổi xấu đi. Các điều kiện minh họa:

- Không thêm bug hoặc vulnerability mới ở mức nghiêm trọng đã quy định.
- Coverage của mã mới đạt mục tiêu dựa trên dữ liệu và rủi ro.
- Duplication mới không vượt giới hạn hợp lý.
- Hàm mới hoặc hàm bị thay đổi không vượt ngưỡng complexity mà không có review phù hợp.
- Test và báo cáo phân tích bắt buộc phải có dữ liệu hợp lệ.

Gate cần dùng đúng reference để xác định new code. Với PR, đó có thể là merge base với nhánh đích; với theo dõi release, đó có thể là tag phát hành trước. Nếu thiếu SCM history hoặc base SHA, công cụ có thể phân loại sai findings. Khi đó, trạng thái gate chưa có đủ căn cứ.

Mã mới cần được kiểm soát ngay từ đầu, còn findings cũ được xử lý qua backlog và ngoại lệ có quản trị. Nếu một PR sửa trực tiếp khu vực chứa finding cũ, nhóm nên xem xét cải thiện phần liên quan khi phạm vi và rủi ro cho phép. Không nên dùng baseline để bỏ qua lỗi cũ nghiêm trọng chỉ vì PR hiện tại không tạo ra nó.

## Ghi nhận metric baseline đúng cách

Đối với mỗi metric, lưu cả giá trị và thông tin giúp diễn giải:

| Metric | Thông tin nên ghi | Lưu ý khi so sánh |
|---|---|---|
| Coverage | Loại coverage, covered lines/branches, executable lines/branches, report source và commit. | Không so line coverage với branch coverage; phân biệt không có dữ liệu với 0%. |
| Duplication | Dòng/khối trùng lặp, tổng dòng mã, phạm vi ngôn ngữ/file và chính sách generated code. | Thay đổi include/exclude có thể làm tỷ lệ đổi dù mã không đổi. |
| Complexity | Loại metric, phân bố theo hàm, số hàm vượt ngưỡng và phiên bản rule. | Không so cyclomatic với cognitive complexity hoặc chỉ nhìn trung bình. |
| Findings | Số lượng theo loại/severity, định danh, trạng thái và vị trí. | Rule/profile thay đổi có thể tạo hoặc làm biến mất finding. |
| Test | Số test chạy/đạt/trượt/bỏ qua, loại test và report. | Test execution report khác coverage report. |

Khi tổng hợp tỷ lệ, lưu tử số và mẫu số thay vì chỉ giữ phần trăm. Với complexity, lưu dữ liệu ở cấp hàm hoặc phân bố nếu cần phân tích điểm nóng. Với findings, lưu fingerprint hoặc định danh ổn định để đối chiếu giữa snapshot.

## Quản lý thay đổi baseline

Baseline có thể cần cập nhật khi repository thay đổi lớn, chẳng hạn tách module, di chuyển source tree, thay đổi ngôn ngữ, nâng cấp scanner hoặc đổi chính sách phân tích. Việc cập nhật cần được kiểm soát vì nó có thể làm thay đổi cách hệ thống phân loại vấn đề cũ và mới.

Một quy trình thay đổi baseline nên gồm:

1. Nêu lý do: release mới, tái cấu trúc repository, thay đổi phạm vi hoặc thay đổi công cụ/cấu hình.
2. Ghi baseline cũ: commit, metric, danh sách findings và exception register.
3. Chọn snapshot mới và xác nhận phạm vi tương ứng.
4. Chạy phân tích mới với cấu hình được ghi lại.
5. Đối chiếu findings: fixed, existing, new, reopened, relocated và unknown.
6. Giải thích mọi thay đổi do rule, profile, scanner hoặc include/exclude.
7. Xin phê duyệt từ owner chất lượng và các nhóm bị ảnh hưởng.
8. Lưu lịch sử baseline cũ/mới để có thể giải thích xu hướng.

Không nên ghi đè baseline cũ mà không lưu dấu vết. Nếu cần đặt lại mốc do thay đổi công cụ lớn, hãy giữ snapshot trước đó và ghi rõ số liệu giữa hai giai đoạn không hoàn toàn so sánh được.

## Ngoại lệ liên quan đến baseline

Ngoại lệ (exception) là quyết định có phạm vi đối với một finding hoặc điều kiện gate cụ thể. Có thể cần ngoại lệ khi:

- Finding đã được xác minh là false positive nhưng công cụ chưa có cách loại bỏ đúng ở cấp rule.
- Rủi ro được chấp nhận tạm thời theo thẩm quyền.
- Việc sửa ngay có nguy cơ gây regression lớn hơn và có biện pháp giảm thiểu tạm thời.
- Metric không áp dụng cho một loại mã hoặc module cụ thể theo chính sách đã thống nhất.
- Việc xử lý cần chờ phụ thuộc hoặc thay đổi kiến trúc đã có kế hoạch.

Một bản ghi exception nên có:

- Finding/rule/điều kiện gate và phạm vi chính xác.
- Lý do cùng bằng chứng kỹ thuật.
- Tác động và rủi ro còn lại.
- Người phê duyệt có thẩm quyền.
- Owner chịu trách nhiệm theo dõi.
- Biện pháp giảm thiểu và kế hoạch xử lý.
- Ngày hết hạn hoặc thời điểm xem xét lại.

Ngoại lệ nên hẹp và có thời hạn. Không nên miễn toàn bộ module chỉ vì một file có cảnh báo. Không nên dùng trạng thái false positive cho vấn đề có thật nhưng chưa muốn sửa; trường hợp đó cần accepted risk hoặc deferred theo quy trình. Khi ngoại lệ hết hạn, finding cần được xem xét lại và quyết định tiếp tục, sửa hoặc đóng bằng bằng chứng.

## Ví dụ: áp dụng scanner cho repository có nợ kỹ thuật

Giả sử một nhóm bắt đầu áp dụng phân tích liên tục cho repository có ba module: Identity, Orders và Reporting. Lần phân tích đầu tiên trên commit `b7c4e21` cho thấy:

| Module | Bug/vulnerability đã ghi nhận | Coverage | Duplication | Ghi chú |
|---|---:|---:|---:|---|
| Identity | 4 | 68% | 5% | Có một hotspot trong luồng xác thực cần security review. |
| Orders | 7 | 54% | 9% | Một hàm tính hoàn tiền có complexity cao; module thường xuyên thay đổi. |
| Reporting | 2 | 42% | 12% | Nhiều mã sinh từ schema; metric duplication cần xem phạm vi. |

Nhóm xác minh dữ liệu coverage và phạm vi file, sau đó chốt commit làm code baseline. Các findings được đưa vào danh mục legacy với owner và priority. Hotspot ở Identity được chuyển cho security owner để xác minh; bug ảnh hưởng tính tiền trong Orders được ưu tiên cao; code smell ít rủi ro trong Reporting được lên kế hoạch khi module được thay đổi.

Nhóm áp Quality Gate cho mã mới: không thêm vulnerability nghiêm trọng, có test cho logic mới, coverage đạt ngưỡng đã thống nhất và không làm duplication/complexity mới vượt giới hạn. Một PR sau đó thêm API tra cứu đơn hàng. Scanner phát hiện một bug mới trong nhánh xử lý dữ liệu rỗng; finding này không có trong baseline nên được phân loại là new và gate thất bại. Người viết bổ sung xử lý và test, CI chạy lại, finding biến mất trên commit mới.

Trong khi đó, các findings lịch sử của Orders vẫn được theo dõi riêng. Việc PR đạt gate không đóng các vấn đề cũ; việc chúng nằm trong baseline cũng không làm chúng được miễn xử lý. Dashboard có thể báo đồng thời: gate mã mới đạt, legacy backlog còn 13 findings, một hotspot đang chờ xác minh và một vulnerability có kế hoạch khắc phục.

Ví dụ cho thấy baseline và gate trả lời hai câu hỏi khác nhau: baseline cho biết trạng thái đã có; gate kiểm soát chất lượng của thay đổi đang được đưa vào hệ thống.

## Checklist trước khi công bố baseline

- [ ] Repository, branch, commit SHA/tag và thời điểm baseline được ghi rõ.
- [ ] Phạm vi file, module, ngôn ngữ và chính sách include/exclude được chốt.
- [ ] Phiên bản scanner, Quality Profile, rule và tham số được lưu.
- [ ] Test, coverage và SCM metadata được xác minh trên đúng snapshot.
- [ ] Không có lỗi phân tích hoặc dữ liệu thiếu chưa được giải thích.
- [ ] Metric lưu cả tử số, mẫu số, đơn vị và phạm vi đo khi phù hợp.
- [ ] Findings có định danh, loại, severity, vị trí và bằng chứng.
- [ ] Vấn đề cũ được phân biệt với vấn đề mới và finding chưa đủ dữ liệu.
- [ ] Findings nghiêm trọng có owner, priority và kế hoạch xử lý.
- [ ] False positive, accepted risk và deferred được ghi riêng với phê duyệt phù hợp.
- [ ] Baseline cũ được lưu khi có thay đổi mốc hoặc cấu hình.
- [ ] Quality Gate cho mã mới dùng đúng reference và không che giấu rủi ro legacy.

## Kết luận

Đường cơ sở ghi lại trạng thái chất lượng tại một mốc có thể truy vết, giúp nhóm nhận biết vấn đề đã tồn tại trước khi áp dụng chính sách mới và đo được tiến độ cải thiện. Để baseline đáng tin, cần chốt commit, phạm vi, scanner, profile, metric và danh mục findings; đồng thời xác minh dữ liệu đầu vào trước khi công bố. Hãy phân biệt baseline với exception: baseline ghi nhận sự thật tại một thời điểm, còn exception là quyết định có trách nhiệm đối với một rủi ro cụ thể. Khi Quality Gate tập trung vào mã mới và legacy findings có owner, priority cùng kế hoạch, nhóm có thể nâng chuẩn liên tục mà không bỏ quên những vấn đề quan trọng đã tồn tại.
