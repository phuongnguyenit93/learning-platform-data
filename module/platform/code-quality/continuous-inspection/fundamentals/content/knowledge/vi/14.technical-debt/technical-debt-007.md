# Đặt kế hoạch trả nợ từng phần trong công việc thường xuyên

Nợ kỹ thuật hiếm khi được giải quyết hết bằng một dự án refactor lớn. Trong hệ thống đang vận hành, nhóm vẫn phải phát triển tính năng, sửa lỗi, đáp ứng yêu cầu bảo mật và duy trì dịch vụ. Nếu chỉ xử lý nợ kỹ thuật khi có thời gian rảnh, công việc đó thường bị lùi lại; nếu dừng mọi phát triển để viết lại hệ thống, rủi ro và chi phí chuyển đổi có thể quá cao.

Cách làm bền vững là **đưa việc trả nợ kỹ thuật vào dòng công việc thường xuyên, chia thành lát cắt nhỏ, ưu tiên theo tác động và xác minh sau từng bước**. Mỗi lần chạm vào một module có thể là cơ hội giảm một phần nợ có liên quan, miễn là phạm vi rõ, có test bảo vệ và không làm thay đổi hành vi ngoài ý muốn.

Trong module **Continuous Inspection Fundamentals**, nhóm có thể dùng findings từ rule, quality profile, quality gate và các chỉ số coverage, duplication, complexity để phát hiện vùng cần cải thiện. Những dữ liệu này giúp nhận diện và theo dõi vấn đề; kế hoạch trả nợ còn cần thêm bối cảnh về tần suất thay đổi, sự cố, rủi ro nghiệp vụ, chi phí trì hoãn và năng lực của nhóm.

## 1. Hiểu trả nợ kỹ thuật theo từng phần

Nợ kỹ thuật là hệ quả của những lựa chọn thiết kế, triển khai hoặc vận hành khiến công việc tương lai tốn kém hơn. Một quyết định có thể hợp lý trong thời điểm cần giao hàng nhanh, nhưng nếu không được xem xét lại, chi phí duy trì và thay đổi sẽ tăng dần.

Ví dụ về nợ kỹ thuật:

- Một module chứa nhiều trách nhiệm và có coupling cao.
- Một hàm phức tạp khó kiểm thử, thường gây lỗi khi sửa.
- Nhiều đoạn logic nghiệp vụ bị lặp và có nguy cơ lệch nhau.
- Test thiếu ở vùng quan trọng khiến mỗi thay đổi cần kiểm tra thủ công.
- Dependency đã cũ, khó nâng cấp và có rủi ro bảo mật.
- Pipeline không ổn định, mỗi lần phát hành phải xử lý thủ công.
- Cấu hình môi trường không nhất quán khiến build khó tái lập.

Trả nợ kỹ thuật là làm giảm chi phí, rủi ro hoặc độ khó trong những lần thay đổi tiếp theo. Việc này không nhất thiết là viết lại toàn bộ module. Có thể bắt đầu bằng một test characterization, tách một hàm, loại bỏ một nhánh không còn dùng, cập nhật một dependency hoặc tự động hóa một bước triển khai.

### 1.1. Phân biệt phần gốc và phần lãi của nợ

Có thể dùng phép ẩn dụ tài chính để suy nghĩ:

- **Principal (phần gốc):** công sức cần bỏ ra để sửa vấn đề hiện tại.
- **Interest (phần lãi):** chi phí lặp lại do vấn đề gây ra mỗi lần phát triển, kiểm thử, vận hành hoặc xử lý sự cố.

Ví dụ, một module có test yếu cần 2 ngày để bổ sung test và tách một dependency. Nếu mỗi thay đổi sau đó đang mất thêm nửa ngày kiểm tra thủ công và thường xuyên gây regression, phần lãi tích lũy có thể nhanh chóng lớn hơn chi phí sửa.

Đây là cách tư duy để so sánh, không phải phép tính chính xác cho mọi loại nợ. Không phải issue nào cũng có thể quy đổi thành giờ; rủi ro bảo mật, khả năng khôi phục và tác động khách hàng cần được đánh giá riêng.

### 1.2. Không phải mọi lựa chọn đơn giản đều là nợ xấu

Một giải pháp nhỏ, dễ hiểu và đáp ứng nhu cầu hiện tại có thể là lựa chọn tốt. Không cần tạo abstraction hoặc tối ưu mọi metric chỉ để code trông hoàn hảo. Chỉ nên ghi nhận nợ khi có bằng chứng về chi phí, rủi ro hoặc giới hạn cụ thể và có lý do để xử lý trong tương lai.

## 2. Tại sao cần trả nợ trong công việc thường xuyên?

Nếu nhóm chỉ có một backlog nợ kỹ thuật tách biệt, các mục trong đó phải cạnh tranh với feature và bugfix ở mọi kỳ lập kế hoạch. Khi deadline đến, nợ thường bị hoãn vì lợi ích của nó khó nhìn thấy ngay.

Đưa trả nợ vào công việc thường xuyên có một số lợi ích:

- Giảm chi phí tại đúng nơi nhóm đang thay đổi.
- Hạn chế phạm vi mỗi lần refactor, nên dễ review và rollback.
- Tạo test và bằng chứng trước khi thay đổi vùng legacy.
- Tránh để nợ tích lũy đến khi phải dừng phát triển để xử lý khẩn cấp.
- Giúp developer nhìn thấy lợi ích của cải tiến qua công việc hàng ngày.
- Cho phép đo tiến triển theo module và loại rủi ro.

### 2.1. Nguyên tắc “đụng tới đâu, cải thiện hợp lý tới đó”

Khi một task cần sửa module cũ, hãy xem xét một cải thiện nhỏ có liên quan trực tiếp. Ví dụ:

- Sửa bug trong một hàm phức tạp: thêm test cho hành vi hiện tại, sau đó tách một nhánh khó hiểu nếu việc đó giúp sửa bug an toàn.
- Thêm field vào API cũ: cập nhật contract test và loại bỏ một đoạn mapping trùng nếu cùng phạm vi thay đổi.
- Sửa truy vấn chậm: bổ sung benchmark/metric và tách truy vấn khỏi logic nghiệp vụ nếu điều đó làm thay đổi dễ kiểm soát hơn.
- Nâng cấp dependency: thêm kiểm tra tương thích và xóa workaround không còn cần thiết.

Không biến mọi task thành một đợt refactor lớn. Cải thiện cần liên quan đến mục tiêu, có thể kiểm thử và nằm trong phạm vi review được.

### 2.2. Trả nợ theo từng phần khác với sửa chắp vá

Chia nhỏ không có nghĩa là sửa tùy tiện từng dòng. Các lát cắt phải hướng đến một mục tiêu kỹ thuật nhất quán, có thứ tự phụ thuộc và tiêu chí hoàn thành. Một chuỗi thay đổi nhỏ được thiết kế tốt có thể tạo ra kết quả lớn mà mỗi bước vẫn an toàn.

## 3. Tạo danh mục nợ kỹ thuật có thể hành động

Không cần ghi mọi code smell vào một danh sách khổng lồ. Danh mục nợ kỹ thuật (technical debt register) nên chứa những mục có tác động đủ rõ để nhóm cân nhắc và lập kế hoạch.

Một bản ghi tối thiểu có thể gồm:

| Trường | Nội dung |
|---|---|
| ID | Mã duy nhất hoặc liên kết issue |
| Vùng mã | Service, module, package hoặc quy trình liên quan |
| Mô tả | Vấn đề kỹ thuật quan sát được |
| Bằng chứng | Finding, metric, incident, test gap hoặc thời gian xử lý |
| Tác động | Rủi ro, chi phí thay đổi, lỗi lặp lại hoặc ảnh hưởng vận hành |
| Tần suất | Mức độ thường xuyên nhóm phải làm việc với vùng này |
| Ước lượng xử lý | Khoảng effort và các phụ thuộc chính |
| Owner | Nhóm hoặc người chịu trách nhiệm theo dõi |
| Ưu tiên | Thứ tự xử lý và lý do |
| Lát cắt đầu tiên | Bước nhỏ có thể đưa vào một task/PR |
| Điều kiện hoàn thành | Test, metric, hành vi hoặc rủi ro cần xác minh |

### 3.1. Ghi vấn đề, không chỉ ghi metric

Một bản ghi như “complexity = 35” chưa đủ để lập kế hoạch. Cần mô tả hàm nào phức tạp, thay đổi gì thường xuyên, test khó ở đâu và hệ quả là gì.

Tương tự, “coverage = 20%” không tự động cho biết cần tăng coverage toàn module. Có thể vùng chưa cover là code sinh tự động hoặc adapter ít rủi ro; cũng có thể đó là logic tính tiền quan trọng. Bối cảnh quyết định ưu tiên.

### 3.2. Liên kết findings với debt item

Scanner có thể tạo nhiều issue cho cùng một nguyên nhân. Nhóm nên gom các finding liên quan thành một debt item có mục tiêu xử lý rõ, đồng thời giữ liên kết đến issue/rule gốc để truy vết.

Ví dụ, nhiều finding về duplication trong một nhóm mapper có thể cùng bắt nguồn từ việc thiếu một quy ước chuyển đổi dữ liệu. Debt item nên mô tả vấn đề cấu trúc chung, không chỉ là danh sách file cần chỉnh.

### 3.3. Phân biệt debt item với bug và feature

- **Bug:** hành vi hiện tại sai so với yêu cầu.
- **Feature:** năng lực mới cần được phát triển.
- **Technical debt:** chi phí/rủi ro do cấu trúc hoặc quyết định kỹ thuật đang tạo ra.

Một debt item có thể được phát hiện khi sửa bug hoặc làm feature, nhưng không nên dùng nhãn nợ kỹ thuật để trì hoãn một lỗi đang gây tác động trực tiếp cho người dùng.

## 4. Ưu tiên theo tác động và chi phí trì hoãn

Không thể xử lý mọi nợ cùng lúc. Nhóm cần chọn mục có lợi ích lớn nhất so với effort và rủi ro.

Các yếu tố nên xem xét:

1. **Tác động nếu không xử lý:** lỗi, mất dữ liệu, lỗ hổng, downtime hoặc khó đáp ứng yêu cầu.
2. **Tần suất thay đổi:** module được chạm đến bao nhiêu lần trong mỗi sprint/release.
3. **Chi phí phát sinh:** thời gian review, test, debug, triển khai và hỗ trợ.
4. **Xu hướng:** số incident, regression hoặc finding có tăng không.
5. **Phụ thuộc:** bao nhiêu module/team bị ảnh hưởng.
6. **Chi phí sửa:** effort, độ khó migration và rủi ro thay đổi.
7. **Thời điểm:** có feature, release hoặc yêu cầu compliance sắp tới cần xử lý không.

### 4.1. Dùng ma trận tác động và effort

| Tác động/rủi ro | Effort thấp | Effort trung bình | Effort cao |
|---|---|---|---|
| Cao | Làm sớm, có thể đưa vào sprint hiện tại | Lập kế hoạch gần và chia lát cắt | Tạo roadmap, giảm rủi ro theo từng bước |
| Trung bình | Ghép với công việc liên quan | Xếp theo tần suất thay đổi | Chờ điều kiện phù hợp hoặc chia nhỏ |
| Thấp | Làm khi có cơ hội hợp lý | Đưa vào backlog có owner | Chưa ưu tiên nếu chưa có bằng chứng mới |

Ma trận này hỗ trợ thảo luận, không thay thế phán đoán. Một nợ kỹ thuật có effort cao nhưng liên quan trực tiếp đến lỗ hổng hoặc khả năng mất dữ liệu vẫn có thể cần ưu tiên cao.

### 4.2. Xem xét chi phí trì hoãn

Một module ít thay đổi có thể có complexity cao nhưng chưa gây chi phí đáng kể. Ngược lại, một module có complexity vừa phải nhưng được sửa mỗi tuần và thường xuyên gây regression có thể cần xử lý trước.

Hãy hỏi: nếu để thêm một quý, nhóm sẽ phải trả thêm chi phí gì? Có feature nào sắp tới làm vùng này thay đổi nhiều không? Rủi ro vận hành có tăng không? Câu trả lời giúp phân biệt nợ cần xử lý sớm với cải thiện có thể để sau.

### 4.3. Tránh điểm số giả chính xác

Có thể dùng thang điểm 1–5 cho impact, frequency, urgency và effort để hỗ trợ xếp hạng. Nhưng không nên coi kết quả như phép đo khoa học nếu đầu vào chủ yếu là đánh giá định tính. Ghi rõ giả định và lý do ưu tiên để nhóm có thể điều chỉnh khi có dữ liệu mới.

## 5. Chọn lát cắt trả nợ nhỏ và có thể kiểm chứng

Một debt item lớn nên được chia thành các lát cắt độc lập hoặc theo thứ tự có thể xác minh. Mỗi lát cắt nên:

- Có phạm vi file/module rõ.
- Giải quyết một nguyên nhân hoặc giảm một rủi ro cụ thể.
- Có cách kiểm tra hành vi trước và sau.
- Có thể review trong một PR hợp lý.
- Có thể rollback hoặc tiếp tục mà không để hệ thống ở trạng thái nửa vời nguy hiểm.
- Tạo ra giá trị dù chưa hoàn thành toàn bộ roadmap.

### 5.1. Bắt đầu bằng khả năng quan sát và test

Với vùng legacy khó hiểu, lát cắt đầu tiên có thể không phải refactor. Có thể là:

1. Thu thập log/metric để hiểu hành vi hiện tại.
2. Viết characterization test cho hành vi đang tồn tại.
3. Xác định contract và các consumer.
4. Thêm test cho trường hợp biên quan trọng.
5. Sau đó mới tách cấu trúc hoặc thay đổi implementation.

Test characterization ghi lại hành vi hiện tại để bảo vệ quá trình chuyển đổi. Nếu hành vi hiện tại có bug đã biết, cần ghi rõ test đang bảo vệ hành vi hợp lệ nào và bug nào sẽ được sửa riêng; không đóng băng bug thành contract ngoài ý muốn.

### 5.2. Chia theo chiều dọc thay vì chỉ theo lớp kỹ thuật

Một lát cắt theo chiều dọc hoàn thành một phần luồng có giá trị, ví dụ tách logic xác thực một loại giao dịch cùng test và telemetry cần thiết. Cách này giúp kiểm tra được tác động từ API đến persistence.

Chia theo chiều ngang như “refactor toàn bộ repository layer” có thể tạo một thay đổi lớn nhưng chưa mang lại giá trị chạy được cho đến khi tất cả phần hoàn tất. Có thể vẫn cần thay đổi ngang trong một số trường hợp, nhưng nên chia thành các bước tương thích và có thể tích hợp dần.

### 5.3. Giữ phạm vi PR có thể review

Một PR trả nợ tốt thường mô tả:

- Nợ nào đang được xử lý và vì sao.
- Phạm vi nào được thay đổi.
- Hành vi nào cần giữ nguyên hoặc thay đổi có chủ đích.
- Test nào chứng minh kết quả.
- Metric/finding nào dự kiến cải thiện.
- Rủi ro và bước tiếp theo nếu debt item còn phần chưa hoàn thành.

Không ghép một refactor rộng không liên quan vào PR feature chỉ vì đã mở nhiều file. Nếu scope bắt đầu lớn, tách thành PR chuẩn bị, PR chuyển đổi và PR dọn dẹp có liên kết rõ ràng.

## 6. Các cách đưa trả nợ vào công việc thường xuyên

Không có một cách phân bổ duy nhất cho mọi nhóm. Có thể kết hợp một số cơ chế dưới đây.

### 6.1. Quy tắc Boy Scout

Khi sửa một vùng mã, để vùng đó tốt hơn một chút nếu cải thiện liên quan và an toàn. Ví dụ, đổi tên biến khó hiểu, xóa code chết đã xác minh, bổ sung test cho bug vừa sửa hoặc tách một điều kiện lặp.

Quy tắc này phù hợp với cải thiện nhỏ. Không dùng nó làm lý do để mở rộng scope vô hạn hoặc thay đổi kiến trúc lớn trong một bugfix nhỏ.

### 6.2. Dành một phần capacity theo sprint

Nhóm có thể dành một phần năng lực sprint cho debt work. Ví dụ, nhóm thử dành khoảng 10–15% capacity trong vài sprint, sau đó xem lại số item hoàn thành, tác động và áp lực delivery. Đây chỉ là điểm bắt đầu để thử nghiệm, không phải tỷ lệ chuẩn.

Ưu điểm là nợ kỹ thuật có chỗ trong kế hoạch. Rủi ro là phần capacity có thể biến thành một hạng mục mơ hồ nếu không có mục tiêu, owner và tiêu chí hoàn thành.

### 6.3. Ghép với feature work

Khi feature bắt buộc thay đổi module có nợ, nhóm có thể đưa một lát cắt trả nợ vào cùng epic/story nếu:

- Cải thiện phục vụ trực tiếp feature.
- Phạm vi và effort được ước lượng riêng.
- Test bao phủ cả hành vi cũ và mới.
- Reviewer có thể phân biệt phần refactor với phần thay đổi behavior.

Nếu cải thiện lớn hơn đáng kể so với feature, tạo debt item riêng và lên kế hoạch thay vì làm PR phình to.

### 6.4. Ghép với bugfix

Bug thường chỉ ra vùng mã dễ sai hoặc khó hiểu. Ngoài sửa lỗi, có thể bổ sung test hồi quy và loại bỏ nguyên nhân cấu trúc trực tiếp gây lỗi. Không cần refactor cả module nếu một lát cắt nhỏ đủ giảm khả năng tái diễn.

### 6.5. Dành một buổi hoặc chu kỳ cải thiện định kỳ

Một nhóm có thể dành thời gian định kỳ để xử lý các debt item nhỏ đã được chuẩn bị. Cách này hữu ích khi có nhiều cải thiện không gắn với feature cụ thể. Cần tránh biến buổi cải thiện thành hoạt động tùy hứng; backlog phải có thứ tự, owner và tiêu chí kiểm tra.

### 6.6. Tự động hóa để giảm nợ của quy trình

Nợ kỹ thuật không chỉ nằm trong source code. Pipeline chậm, test flaky, deploy thủ công hoặc môi trường không tái lập cũng tạo chi phí lặp lại. Có thể đưa cải thiện pipeline vào backlog thường xuyên: rút ngắn một bước build, loại một nguồn flaky test hoặc chuẩn hóa một tác vụ release.

## 7. Xây dựng chính sách capacity phù hợp

Một chính sách hữu ích phải đủ rõ để nợ được xử lý nhưng linh hoạt theo tình hình sản phẩm.

Có thể chọn một trong các mô hình:

| Mô hình | Cách thực hiện | Phù hợp khi |
|---|---|---|
| Capacity cố định | Dành một phần effort mỗi sprint cho debt items | Nhóm có backlog ổn định và cần tiến triển đều |
| Capacity theo ngưỡng | Tăng effort khi incident, risk hoặc debt indicators vượt ngưỡng | Rủi ro biến động theo thời gian |
| Opportunistic | Trả nợ nhỏ khi feature/bug chạm đúng vùng mã | Nhóm nhỏ, nợ phân tán và có thể xử lý an toàn |
| Debt milestone | Chọn một nhóm mục tiêu cho mỗi release/quý | Cần cải thiện một capability hoặc module lớn |
| Kết hợp | Capacity nền cộng với lát cắt gắn vào feature/bug | Hầu hết nhóm có nhiều loại nợ khác nhau |

### 7.1. Ví dụ phân bổ capacity

Một nhóm có 40 ngày công khả dụng trong sprint. Nhóm quyết định thử dành 12% cho debt work, tương đương khoảng 4,8 ngày công. Có thể dùng phần này cho:

- 2 ngày bổ sung characterization test và tách một logic dễ gây regression.
- 1 ngày nâng cấp dependency có rủi ro đã biết.
- 1 ngày loại bỏ một bước pipeline thủ công.
- 0,8 ngày kiểm tra kết quả, cập nhật debt register và xử lý phát sinh.

Đây là ví dụ lập kế hoạch. Effort thực tế cần được ước lượng bởi nhóm dựa trên kỹ năng, phụ thuộc và độ bất định. Nếu có incident nghiêm trọng, nhóm có thể điều chỉnh capacity theo mức rủi ro.

### 7.2. Không biến tỷ lệ capacity thành KPI cứng

Nếu bị ép phải “tiêu hết 15%” bất kể nhu cầu, nhóm có thể tạo refactor không cần thiết. Mục tiêu là giảm chi phí/rủi ro có bằng chứng, không phải đạt một tỷ lệ thời gian đẹp. Review định kỳ xem capacity được dùng vào đâu và kết quả gì đã đạt.

## 8. Gắn kế hoạch trả nợ với continuous inspection

Continuous inspection cung cấp dữ liệu để nhận diện vấn đề và xác minh cải thiện. Nên dùng nó như một phần của vòng lặp:

1. Scanner phát hiện finding hoặc metric bất thường.
2. Nhóm xem bối cảnh, tần suất thay đổi và tác động.
3. Debt item được tạo hoặc liên kết với backlog hiện có.
4. Nhóm chọn lát cắt xử lý và định nghĩa bằng chứng hoàn thành.
5. Developer sửa mã, bổ sung test hoặc cải thiện pipeline.
6. CI chạy lại trên commit mới và cập nhật measures.
7. Nhóm xem liệu chi phí/rủi ro thực tế đã giảm chưa.

### 8.1. Quality gate bảo vệ phần mới trong khi debt backlog được xử lý dần

Một chiến lược phổ biến là không để mã mới làm tăng nợ đáng kể, đồng thời lập kế hoạch xử lý nợ cũ theo ưu tiên. Ví dụ, gate có thể kiểm tra coverage, issue và duplication trên new code; backlog legacy được quản lý riêng theo module và rủi ro.

Điều này tránh yêu cầu một PR nhỏ phải sửa toàn bộ codebase. Tuy nhiên, nếu nợ cũ gây rủi ro nghiêm trọng, nhóm cần xử lý theo quy trình ưu tiên riêng thay vì chờ đến khi có thay đổi mới chạm vào.

### 8.2. Không dùng suppression để giả tạo tiến triển

Suppression, accepted risk hoặc exclusion có thể cần thiết trong một số trường hợp, nhưng chúng không đồng nghĩa nợ đã được trả. Khi theo dõi tiến triển, tách rõ:

- Finding đã được sửa.
- Finding được xác minh là false positive.
- Rủi ro được chấp nhận.
- Mã được loại khỏi scope đo.
- Finding vẫn còn và đang chờ xử lý.

Nếu chỉ nhìn số issue giảm, nhóm có thể nhầm việc che cảnh báo với cải thiện thực tế.

### 8.3. Đặt mục tiêu theo vùng mã

Thay vì đặt mục tiêu “coverage toàn dự án tăng 10%”, có thể chọn một module quan trọng cần đạt test coverage đủ cho các hành vi rủi ro, giảm một số clone có cùng nguyên nhân hoặc đưa một pipeline flaky về mức ổn định. Mục tiêu cụ thể giúp chọn đúng lát cắt và dễ xác minh hơn.

## 9. Lập kế hoạch trả nợ cho module legacy

Với module cũ, không nên bắt đầu bằng việc thay đổi toàn bộ cấu trúc. Hãy tìm hiểu cách module được dùng và chọn vùng có lợi ích cao.

### 9.1. Khảo sát trước khi lập kế hoạch

- Ai sở hữu module và ai là consumer?
- Những API/contract nào cần giữ tương thích?
- Vùng nào được thay đổi thường xuyên?
- Incident hoặc regression thường xuất hiện ở đâu?
- Test hiện có bảo vệ được hành vi nào?
- Có dependency, schema hoặc migration liên quan không?
- Có thể tách dần qua adapter, facade hoặc feature flag không?

### 9.2. Tạo baseline hành vi

Nếu test yếu, bắt đầu bằng test characterization cho hành vi hiện tại. Ghi lại trường hợp hợp lệ, trường hợp lỗi và side effect quan trọng. Khi phát hiện bug trong quá trình này, phân biệt bug cần sửa với behavior cần giữ để tương thích.

### 9.3. Chọn điểm cắt theo ranh giới ổn định

Một ranh giới API hoặc module rõ giúp thay thế implementation phía sau mà không phải thay đổi mọi consumer. Có thể dùng adapter để cô lập hệ thống cũ, chuyển từng luồng sang implementation mới và giữ khả năng rollback.

### 9.4. Chuyển đổi từng consumer

Nếu nhiều consumer gọi một service cũ, chuyển từng consumer hoặc nhóm nhỏ, chạy contract/integration tests và quan sát hành vi. Khi không còn consumer, mới xem xét loại bỏ code cũ. Cách này giảm rủi ro so với chuyển đổi đồng loạt.

## 10. Ví dụ: trả nợ từng phần trong một service có complexity cao

Một `OrderService` lâu năm có một hàm xử lý đơn hàng lớn, nhiều nhánh về tồn kho, thanh toán, khuyến mãi và vận chuyển. Scanner báo cognitive complexity cao; test coverage thấp; mỗi lần sửa giá hoặc trạng thái đơn hàng thường gây regression.

Nhóm không lên kế hoạch viết lại toàn service. Thay vào đó, chia thành các lát cắt:

| Lát cắt | Công việc | Bằng chứng hoàn thành |
|---|---|---|
| 1. Hiểu hành vi | Liệt kê các trạng thái đơn hàng và side effect | Bảng trạng thái, test cases và owner xác nhận |
| 2. Bảo vệ luồng hiện tại | Thêm characterization tests cho các nhánh quan trọng | Test chạy ổn định trên implementation cũ |
| 3. Tách kiểm tra tồn kho | Tạo collaborator nhỏ cho quy tắc tồn kho | Test riêng và integration test giữ behavior |
| 4. Tách thanh toán | Đưa logic thanh toán ra ranh giới có contract rõ | Test thành công, từ chối và timeout |
| 5. Tách khuyến mãi | Cô lập quy tắc áp dụng ưu đãi | Test ưu tiên, giới hạn và trường hợp không hợp lệ |
| 6. Dọn phần cũ | Xóa nhánh/adapter không còn consumer | Search references, test suite và scanner xác nhận |

Mỗi lát cắt có thể được ghép với feature hoặc bugfix tương ứng. Sau mỗi PR, CI chạy test và scanner trên commit mới. Nhóm theo dõi complexity của hàm gốc, coverage của các hành vi quan trọng và số regression trong module.

## 11. Ví dụ: trả nợ trong một bugfix

Một bug xảy ra khi hệ thống nhận webhook thanh toán hai lần. Điều tra cho thấy handler xử lý side effect trước khi ghi nhận idempotency key, đồng thời test chỉ cover trường hợp webhook đến một lần.

Nhóm chia công việc:

1. Tạo test tái hiện webhook lặp và xác nhận bug.
2. Sửa thứ tự kiểm tra/ghi nhận idempotency theo contract phù hợp.
3. Thêm test cho request đồng thời và retry.
4. Tách phần kiểm tra idempotency khỏi phần xử lý nghiệp vụ nếu ranh giới đó làm logic dễ hiểu và test hơn.
5. Thêm metric/log không chứa dữ liệu nhạy cảm để theo dõi duplicate delivery.
6. Chạy integration test và scanner, xác nhận không tạo finding mới.

Debt được trả ở đây là thiếu test bảo vệ và coupling giữa delivery handling với business processing. Nhóm không cần refactor toàn bộ webhook subsystem để giải quyết vấn đề.

## 12. Định nghĩa hoàn thành cho một lát cắt trả nợ

Mỗi debt item nên có tiêu chí hoàn thành rõ. Ví dụ:

- Hành vi cần giữ hoặc thay đổi được mô tả.
- Có test trước/sau phù hợp với rủi ro.
- Refactor không tạo regression và các contract cần thiết vẫn được giữ.
- Finding liên quan được xử lý hoặc có quyết định ngoại lệ hợp lệ.
- Coverage/duplication/complexity được xem trong đúng phạm vi và revision.
- Không thêm suppression/exclusion không có lý do.
- Build, tests và scanner hoàn tất trên commit mới.
- Tài liệu, ownership và debt register được cập nhật.
- Phần còn lại được tách thành debt item/lát cắt tiếp theo có owner.

### 12.1. Definition of Done không nên chỉ là metric

Một hàm có complexity dưới ngưỡng vẫn có thể khó hiểu. Coverage có thể tăng nhưng assertion yếu. Duplication có thể giảm nhờ abstraction sai. Vì vậy, metric là một bằng chứng; tiêu chí hoàn thành cần kết hợp correctness, khả năng bảo trì và tác động thực tế.

### 12.2. Không đóng debt item khi chỉ chuyển vị trí vấn đề

Nếu complexity của hàm giảm nhưng logic được dồn vào một helper khó kiểm thử hơn, nợ chưa chắc đã giảm. Nếu duplication giảm nhưng coupling tăng, cần xem lại. Đóng item khi mục tiêu gốc được giải quyết và bằng chứng hỗ trợ kết luận đó.

## 13. Theo dõi tiến triển mà không tạo KPI sai lệch

Theo dõi nợ kỹ thuật cần kết hợp leading indicators và outcome indicators.

| Nhóm chỉ số | Ví dụ | Cách diễn giải |
|---|---|---|
| Backlog | Số debt items theo mức ưu tiên/owner/tuổi | Cho biết lượng việc đã ghi nhận, không tự phản ánh mức rủi ro |
| Change friction | Thời gian review/build/test ở module mục tiêu | Cho biết việc thay đổi có bớt tốn công không |
| Reliability | Regression, incident và rollback liên quan module | Cho biết rủi ro vận hành có giảm không |
| Test confidence | Coverage theo vùng rủi ro, test stability và assertion quality | Cho biết mức bảo vệ hành vi có cải thiện không |
| Code structure | Complexity, duplication và issue trends | Cho biết cấu trúc thay đổi thế nào trong scope đã định nghĩa |
| Delivery | Lead time của task liên quan module | Cho biết thay đổi có được thực hiện thuận lợi hơn không |

### 13.1. Theo dõi xu hướng thay vì một snapshot

Một metric có thể dao động theo kích thước PR, baseline hoặc scope. So sánh theo cùng module, cùng định nghĩa metric và khoảng thời gian phù hợp. Ghi nhận khi quality profile, exclusions hoặc baseline thay đổi.

### 13.2. Đo kết quả mà nhóm quan tâm

Nếu mục tiêu là giảm thời gian sửa bug, đo thời gian từ lúc bắt đầu điều tra đến lúc có fix được xác minh. Nếu mục tiêu là giảm regression, theo dõi số lỗi quay lại. Nếu mục tiêu là rút ngắn CI, đo p50/p95 của build/test/analysis và tỷ lệ flaky.

Không dùng số dòng được refactor, số issue đóng hoặc phần trăm capacity đã tiêu như thước đo duy nhất của thành công.

### 13.3. Không thưởng theo số lượng debt item đóng

KPI theo số item có thể khuyến khích nhóm chia nhỏ quá mức hoặc chọn mục dễ để đạt chỉ tiêu. Nên đánh giá bằng tác động, rủi ro đã giảm, độ ổn định và chi phí thay đổi thực tế.

## 14. Rà soát backlog và điều chỉnh kế hoạch

Backlog nợ kỹ thuật cần được xem lại định kỳ, ví dụ trong buổi planning hoặc review kỹ thuật hàng tháng.

Trong mỗi lần rà soát:

1. Kiểm tra item nào đã được giải quyết qua công việc gần đây.
2. Cập nhật bằng chứng mới từ scanner, incident và thay đổi module.
3. Xem item nào đã lỗi thời hoặc không còn tác động.
4. Xác định nợ nào trở nên cấp bách do feature/release sắp tới.
5. Chọn lát cắt tiếp theo và gán owner.
6. Kiểm tra capacity đã dành có tạo ra kết quả hữu ích không.
7. Ghi lại quyết định hoãn và lý do để tránh lặp lại thảo luận.

Không cần giữ một debt register hoàn hảo. Cần giữ nó đủ tin cậy để nhóm biết vấn đề nào quan trọng và bước tiếp theo là gì.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Chờ đến khi có thời gian rảnh mới trả nợ | Debt work liên tục bị lùi | Đưa vào capacity và feature/bug work |
| Lập dự án rewrite quá lớn | Rủi ro, thời gian và chi phí khó kiểm soát | Chia lát cắt tương thích, có thể kiểm chứng |
| Refactor mọi code smell | Tốn effort mà không giảm chi phí/rủi ro | Ưu tiên vùng thường thay đổi và có bằng chứng |
| Chỉ dựa vào complexity/coverage | Metric không phản ánh đầy đủ hành vi và chi phí | Kết hợp test, incident, change frequency và review |
| Đưa mọi finding vào backlog | Backlog phình to và khó ưu tiên | Gom theo nguyên nhân và chọn vấn đề có tác động |
| Gộp refactor lớn vào PR feature nhỏ | Khó review và khó rollback | Tách PR hoặc chia lát cắt độc lập |
| Tăng coverage bằng test không assertion | Có số liệu đẹp nhưng ít bảo vệ | Kiểm tra hành vi và side effect |
| Trích xuất abstraction chỉ để giảm duplication | Coupling và độ phức tạp có thể tăng | Đánh giá ý nghĩa và vòng đời thay đổi |
| Đóng item khi metric giảm | Có thể chỉ chuyển nợ sang vị trí khác | Xác minh mục tiêu và outcome ban đầu |
| Đo thành công bằng số item đóng | Khuyến khích chọn việc dễ | Đo tác động và chi phí trì hoãn đã giảm |

## 16. Checklist đưa trả nợ vào công việc thường xuyên

- [ ] Debt item mô tả vấn đề, vùng mã và bằng chứng cụ thể.
- [ ] Có owner và người liên quan xác nhận tác động.
- [ ] Ưu tiên dựa trên rủi ro, tần suất thay đổi và chi phí trì hoãn.
- [ ] Effort và phụ thuộc được ước lượng ở mức phù hợp.
- [ ] Debt item lớn được chia thành lát cắt nhỏ có giá trị độc lập.
- [ ] Có thể ghép với feature/bugfix khi phạm vi liên quan trực tiếp.
- [ ] Nhóm có capacity hoặc cadence rõ cho debt work.
- [ ] Có test/observability cần thiết trước khi thay đổi vùng legacy.
- [ ] Mỗi PR nêu mục tiêu, phạm vi, hành vi cần giữ và cách xác minh.
- [ ] CI chạy build, test và scanner trên đúng commit mới.
- [ ] Quality gate bảo vệ mã mới theo policy; legacy debt có kế hoạch riêng.
- [ ] Suppression/exclusion được phân biệt với sửa nợ thực tế.
- [ ] Definition of Done bao gồm hành vi, test, metric và rủi ro.
- [ ] Debt register được cập nhật sau mỗi lát cắt.
- [ ] Tiến triển được đo bằng outcome, không chỉ số item hoặc số dòng sửa.
- [ ] Backlog được rà soát định kỳ và điều chỉnh theo bằng chứng mới.

## 17. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Technical debt | Chi phí/rủi ro tương lai do lựa chọn kỹ thuật hiện tại tạo ra |
| Debt principal | Effort cần để xử lý vấn đề kỹ thuật gốc |
| Debt interest | Chi phí lặp lại do nợ gây ra trong công việc tương lai |
| Debt register | Danh mục nợ kỹ thuật có mô tả, bằng chứng, owner và ưu tiên |
| Debt item | Một vấn đề nợ kỹ thuật được quản lý như đơn vị công việc |
| Incremental paydown | Trả nợ từng phần qua các lát cắt nhỏ |
| Characterization test | Test ghi nhận hành vi hiện tại để bảo vệ quá trình thay đổi |
| Change friction | Chi phí và trở ngại khi thực hiện thay đổi trong một vùng mã |
| Capacity allocation | Phần năng lực nhóm dành cho một loại công việc |
| Boy Scout rule | Cải thiện hợp lý vùng mã khi đang chạm tới nó |
| Definition of Done | Tiêu chí xác định một lát cắt công việc đã hoàn thành |
| New-code gate | Điều kiện chất lượng áp dụng cho phần mã mới theo baseline |
| Outcome indicator | Chỉ số phản ánh kết quả thực tế như giảm incident hoặc thời gian thay đổi |

Trả nợ kỹ thuật hiệu quả không đòi hỏi dừng mọi phát triển để viết lại hệ thống. Hãy duy trì một danh mục có bằng chứng, ưu tiên vùng có rủi ro hoặc chi phí trì hoãn cao, chia mục lớn thành lát cắt có thể kiểm chứng và đưa chúng vào capacity, feature hoặc bugfix phù hợp. Dùng CI, rule, quality gate và các metric để bảo vệ mã mới cũng như xác minh từng cải thiện; đồng thời đánh giá kết quả bằng khả năng thay đổi, độ ổn định và rủi ro thực tế. Khi mỗi lần làm việc với legacy code đều có thể tạo ra một cải thiện nhỏ nhưng có mục tiêu, nợ kỹ thuật được kiểm soát liên tục thay vì tích tụ thành một dự án khẩn cấp khó hoàn thành.
