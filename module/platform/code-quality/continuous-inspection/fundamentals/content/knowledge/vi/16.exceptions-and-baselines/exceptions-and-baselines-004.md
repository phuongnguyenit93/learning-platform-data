# Chấp nhận rủi ro khác với xác nhận công cụ báo sai

## 1. Hai quyết định có ý nghĩa hoàn toàn khác nhau

Trong continuous inspection, scanner có thể tạo finding khi phát hiện một mẫu mã, dependency hoặc cấu hình có dấu hiệu vi phạm rule. Sau khi review, nhóm phải quyết định cách xử lý finding đó. Hai kết luận thường dễ bị nhầm lẫn là:

- **False positive (cảnh báo sai):** finding không phản ánh vấn đề mà rule mô tả trong ngữ cảnh mã và cấu hình đang xét. Có bằng chứng cho thấy điều kiện của rule không được đáp ứng, hoặc scanner đã hiểu sai đường dữ liệu, framework hay cấu trúc triển khai.
- **Accepted risk (chấp nhận rủi ro):** vấn đề hoặc rủi ro là có thật, hoặc có đủ cơ sở để xem là đáng tin cậy, nhưng người có thẩm quyền quyết định tạm thời hoặc có điều kiện không khắc phục ngay. Quyết định này dựa trên bối cảnh, lợi ích, chi phí, biện pháp giảm thiểu và mức rủi ro còn lại.

Điểm khác biệt quan trọng là **false positive nói về tính đúng đắn của phát hiện; accepted risk nói về quyết định quản lý đối với một rủi ro đã được nhận diện**.

Nếu một vulnerability thực sự tồn tại nhưng nhóm chưa thể nâng dependency vì rủi ro tương thích, đó không phải false positive. Nếu scanner báo một đường dữ liệu nguy hiểm nhưng review chứng minh dữ liệu đã được kiểm soát bằng API an toàn đúng cách và rule không hiểu wrapper nội bộ, finding có thể là false positive. Hai trường hợp cần bằng chứng, trạng thái và quy trình phê duyệt khác nhau.

Việc phân loại sai gây hậu quả trực tiếp. Đánh dấu accepted risk thành false positive có thể làm mất dấu một vấn đề thật. Đánh dấu false positive thành accepted risk có thể khiến tổ chức giữ lại một cảnh báo không cần thiết, tạo nhiễu trong dashboard và backlog.

## 2. Hiểu finding trước khi chọn trạng thái

Không nên chọn false positive hoặc accepted risk chỉ dựa trên severity hay mong muốn làm pipeline xanh. Trước hết, cần hiểu finding được tạo ra từ đâu và scanner đang khẳng định điều gì.

Thu thập các thông tin sau:

| Thông tin | Câu hỏi cần trả lời |
|---|---|
| Finding ID | Mã định danh để theo dõi qua các lần phân tích là gì? |
| Rule ID và mô tả | Rule đang tìm lỗi hoặc điều kiện rủi ro nào? |
| Project, branch, commit | Finding thuộc đúng project và phiên bản mã nào? |
| File, vị trí, dependency | Thành phần hoặc đoạn mã nào bị ảnh hưởng? |
| Data flow / trace | Scanner suy luận đường dữ liệu hoặc thao tác như thế nào? |
| Severity và confidence | Công cụ đánh giá mức nghiêm trọng và độ tin cậy ra sao? |
| Profile và scanner version | Rule nào đang bật và phiên bản phân tích nào đã tạo finding? |
| Baseline | Finding là mới, cũ hay mới được phát hiện do thay đổi rule? |
| Môi trường và cấu hình | Điều kiện nào khiến vấn đề có thể xuất hiện? |
| Remediation guidance | Biện pháp khắc phục được đề xuất là gì? |

Một finding có thể đã lỗi thời nếu source được sửa, dependency được nâng cấp hoặc rule/profile thay đổi. Trước khi phân loại, xác nhận finding vẫn tồn tại trong kết quả phân tích mới nhất và đúng phạm vi.

## 3. False positive: công cụ báo sai trong ngữ cảnh cụ thể

### 3.1. Khi nào có thể kết luận false positive?

False positive phù hợp khi có bằng chứng cụ thể cho thấy finding không áp dụng. Ví dụ:

- Rule cho rằng dữ liệu không tin cậy đi vào SQL sink, nhưng đường dữ liệu thực tế dùng parameterized query và scanner không nhận diện wrapper an toàn.
- Scanner báo một secret, nhưng chuỗi được xác minh là placeholder không thể dùng để xác thực và không có credential thật tương ứng.
- Rule nhận diện một API nguy hiểm, nhưng trong phiên bản framework đang dùng, API đó được bao bọc bởi một cơ chế an toàn đã được xác minh.
- Finding chỉ ra file hoặc đoạn mã không nằm trong artifact hay luồng thực thi liên quan, và chính sách phân tích xác định phạm vi đó không thuộc đối tượng kiểm tra.
- Scanner hiểu nhầm mã sinh tự động hoặc cấu trúc đặc thù của ngôn ngữ thành một mẫu vi phạm.

Điều kiện cốt lõi là phải chứng minh **lý do finding không đúng trong phạm vi được đánh giá**. Cảm giác “không có vẻ nguy hiểm”, việc test chưa tái hiện được hoặc việc severity thấp không đủ để kết luận false positive.

### 3.2. Bằng chứng cho false positive

Bằng chứng có thể bao gồm:

- Source và call path đầy đủ cho thấy dữ liệu được xử lý an toàn.
- Test chứng minh invariant hoặc hành vi bảo vệ.
- Cấu hình runtime xác nhận một điều kiện mà rule giả định không xảy ra.
- Tài liệu framework hoặc API mô tả hợp đồng an toàn, kết hợp với cách sử dụng thực tế trong mã.
- Xác minh secret là dữ liệu giả, không có giá trị xác thực và không xuất hiện dưới dạng credential thật ở phạm vi liên quan.
- Bằng chứng build/artifact xác nhận thành phần được scanner nhận diện không nằm trong sản phẩm phát hành, khi điều đó thực sự làm finding không áp dụng theo rule và chính sách.

Chỉ ghi “false positive” mà không có giải thích sẽ không giúp reviewer sau này hiểu vì sao cảnh báo được đóng. Hãy lưu lý do có thể kiểm tra lại và chỉ rõ phạm vi kết luận.

### 3.3. False positive không phải là miễn trừ vì bất tiện

Một finding không trở thành false positive chỉ vì:

- Sửa lỗi tốn thời gian.
- Không có người phụ trách.
- Pipeline thường xuyên fail.
- Team không muốn nâng dependency.
- Test hiện tại không tái hiện được.
- Finding đã tồn tại lâu.
- Ngưỡng gate quá nghiêm.

Đó là các vấn đề về nguồn lực, khả năng tái hiện hoặc chính sách. Nếu rủi ro vẫn có thật, cần quản lý như accepted risk hoặc needs investigation theo đúng bằng chứng.

## 4. Accepted risk: vấn đề được hiểu nhưng chưa xử lý ngay

### 4.1. Khi nào nên chấp nhận rủi ro?

Accepted risk phù hợp khi nhóm đã hiểu vấn đề và có người đủ thẩm quyền quyết định không khắc phục ngay. Một số tình huống:

- Dependency có vulnerability đã xác nhận nhưng chưa có phiên bản tương thích để nâng cấp.
- Thay đổi cần refactor lớn và có nguy cơ gây gián đoạn, nên được lên lịch theo đợt phát hành phù hợp.
- Một finding tồn tại trong thành phần nội bộ có exposure hạn chế và đã có biện pháp giảm thiểu được kiểm chứng.
- Việc khắc phục ngay có thể tạo rủi ro vận hành lớn hơn trong thời điểm hiện tại, và quyết định trì hoãn có kế hoạch.
- Một yêu cầu nghiệp vụ hoặc ràng buộc kỹ thuật khiến tổ chức tạm thời phải giữ hành vi có rủi ro, trong khi đang chuẩn bị phương án thay thế.

Chấp nhận rủi ro không làm finding biến mất và không chứng minh mã an toàn. Nó ghi nhận rằng tổ chức hiểu rủi ro còn lại và đã quyết định xử lý theo một thời hạn hoặc điều kiện cụ thể.

### 4.2. Accepted risk cần có người chịu trách nhiệm

Quyết định chấp nhận rủi ro phải được đưa ra bởi owner hoặc người có thẩm quyền theo chính sách của tổ chức. Developer phát hiện vấn đề không nhất thiết là người có quyền chấp nhận rủi ro cho toàn bộ dịch vụ hoặc dữ liệu.

Tùy mức độ ảnh hưởng, người phê duyệt có thể là:

- Owner của ứng dụng hoặc module.
- Engineering lead hoặc service owner.
- Security owner hoặc người phụ trách rủi ro.
- Product/risk owner đối với quyết định có tác động nghiệp vụ.
- Người có thẩm quyền khác được quy định trong quy trình nội bộ.

Người tạo ticket hoặc người vận hành scanner không nên tự chấp nhận rủi ro vượt quá thẩm quyền của mình.

### 4.3. Accepted risk phải có thời hạn hoặc điều kiện xem xét

Một ngoại lệ không có ngày xem xét dễ trở thành miễn trừ vĩnh viễn. Hồ sơ accepted risk nên có:

- Lý do chưa khắc phục.
- Tác động và khả năng xảy ra đã đánh giá.
- Phạm vi hệ thống, phiên bản hoặc môi trường được chấp nhận.
- Biện pháp giảm thiểu đang áp dụng.
- Rủi ro còn lại sau giảm thiểu.
- Người chịu trách nhiệm và người phê duyệt.
- Ngày hết hạn hoặc ngày xem xét lại.
- Điều kiện làm quyết định hết hiệu lực, ví dụ thay đổi exposure, có bản vá mới hoặc chuyển sang môi trường khác.
- Kế hoạch khắc phục nếu việc chấp nhận chỉ là tạm thời.

Nếu tổ chức quyết định chấp nhận lâu dài, vẫn cần ghi rõ căn cứ, người phê duyệt và điều kiện phải đánh giá lại khi bối cảnh thay đổi.

## 5. Bảng so sánh false positive và accepted risk

| Tiêu chí | False positive | Accepted risk |
|---|---|---|
| Bản chất | Finding không đúng hoặc không áp dụng trong ngữ cảnh đã xác minh | Rủi ro có thật hoặc đủ cơ sở để xem là có thật |
| Câu hỏi chính | Scanner có nhận diện đúng vấn đề không? | Tổ chức có chấp nhận rủi ro còn lại không? |
| Bằng chứng | Chứng minh điều kiện của rule không tồn tại hoặc đã được bảo vệ | Chứng minh rủi ro, exposure, tác động và biện pháp giảm thiểu |
| Quyết định | Xác nhận finding không áp dụng | Người có thẩm quyền chấp nhận rủi ro |
| Trạng thái vấn đề | Không phải vấn đề trong phạm vi kết luận | Vấn đề vẫn tồn tại hoặc chưa được loại bỏ |
| Kế hoạch khắc phục | Không cần cho finding đã xác minh sai; có thể cần sửa rule/config nếu gây nhiễu | Thường có kế hoạch hoặc điều kiện xem xét; ngoại lệ dài hạn vẫn phải rà soát |
| Thời hạn | Có thể xem xét lại khi code, cấu hình hoặc rule thay đổi | Cần ngày hết hạn hoặc lịch đánh giá lại |
| Tác động đến báo cáo | Có thể loại khỏi tập finding hợp lệ theo cơ chế của công cụ | Vẫn cần theo dõi như rủi ro được chấp nhận |
| Điều gì làm quyết định mất hiệu lực? | Ngữ cảnh, code hoặc bằng chứng thay đổi khiến finding trở nên đúng | Exposure, tác động, biện pháp giảm thiểu hoặc chính sách thay đổi |

Cả hai có thể được thể hiện bằng trạng thái riêng trong công cụ hoặc quy trình ticket. Nếu nền tảng chỉ hỗ trợ một kiểu suppression, nhóm vẫn cần lưu loại quyết định và lý do trong hệ thống quản lý phù hợp.

## 6. Các trạng thái trung gian không nên nhầm với hai quyết định trên

Trong quá trình triage, có thể cần những trạng thái khác:

| Trạng thái | Ý nghĩa | Có phải false positive hoặc accepted risk không? |
|---|---|---|
| New | Finding vừa được tạo | Chưa |
| Needs investigation | Chưa đủ bằng chứng để kết luận | Không |
| Confirmed | Có bằng chứng vấn đề tồn tại | Chưa; cần quyết định xử lý |
| Fixed, pending verification | Đã sửa nhưng chưa kiểm tra lại | Không |
| Verified fixed | Đã xác minh nguyên nhân được xử lý | Không |
| Accepted risk | Rủi ro được chấp nhận theo thẩm quyền và điều kiện | Có, là quyết định chấp nhận |
| False positive | Finding đã được chứng minh không áp dụng | Có, là kết luận về độ đúng của finding |
| Won't fix | Tổ chức quyết định không sửa theo một chính sách hoặc lý do cụ thể | Không tự động đồng nghĩa accepted risk; cần ghi rõ rủi ro và phê duyệt |
| Suppressed / ignored | Công cụ hoặc pipeline không tiếp tục hiển thị/chặn finding | Không phải kết luận về tính đúng hoặc mức rủi ro |

Tên trạng thái tùy công cụ. Điều quan trọng là không để trạng thái kỹ thuật như suppressed hoặc ignored thay thế quyết định quản lý. Một finding bị ẩn khỏi dashboard vẫn có thể là rủi ro thật.

## 7. Suppression là cơ chế kỹ thuật, không phải bằng chứng

Suppression có thể là annotation trong source, cấu hình loại trừ, rule exception hoặc thao tác trong giao diện scanner. Nó điều khiển việc finding có được hiển thị hoặc ảnh hưởng đến gate hay không.

Suppression tự nó không trả lời:

- Finding có đúng không?
- Rủi ro đã được đánh giá chưa?
- Ai phê duyệt?
- Ngoại lệ áp dụng ở đâu?
- Khi nào cần xem xét lại?

Có thể có hai trường hợp:

1. **Suppression cho false positive:** dùng để tránh cảnh báo lặp lại sau khi đã chứng minh rule không áp dụng trong một vị trí hoặc mẫu mã cụ thể.
2. **Suppression cho accepted risk:** dùng để vận hành theo chính sách đã phê duyệt trong khi finding vẫn là rủi ro cần theo dõi.

Hai trường hợp cần được phân biệt trong metadata hoặc ticket. Không nên dùng cùng một ghi chú chung như “ignored” cho mọi ngoại lệ.

### 7.1. Giới hạn phạm vi suppression

Nên giới hạn suppression ở finding, rule, file hoặc vùng mã nhỏ nhất mà nền tảng hỗ trợ. Ngoại lệ rộng cho cả module hoặc toàn bộ rule có thể che những finding mới không liên quan.

Nếu suppression được đặt trong source, hãy:

- Ghi lý do ngay cạnh vị trí cần thiết.
- Tham chiếu ticket hoặc quyết định phê duyệt.
- Dùng cơ chế hết hạn nếu công cụ hỗ trợ.
- Đặt owner rà soát.
- Kiểm tra ngoại lệ khi code được di chuyển hoặc tái cấu trúc.

Nếu suppression được đặt ở cấu hình trung tâm, cần lưu lịch sử thay đổi và quyền chỉnh sửa để tránh ngoại lệ không rõ chủ sở hữu.

## 8. Baseline và mã cũ không đồng nghĩa với accepted risk

Baseline thường xác định trạng thái tham chiếu hoặc tập finding đã tồn tại trước một mốc. Nó giúp phân biệt vấn đề mới và vấn đề lịch sử, đặc biệt khi áp dụng quality gate cho mã mới.

Baseline có thể giúp:

- Không chặn mọi PR vì toàn bộ nợ kỹ thuật cũ.
- Theo dõi finding mới do thay đổi hiện tại tạo ra.
- Lập kế hoạch xử lý finding cũ theo module và mức rủi ro.
- Đo xu hướng giảm nợ kỹ thuật.

Nhưng baseline không phải quyết định rằng các finding cũ an toàn hoặc được chấp nhận. Một vulnerability đã tồn tại trước baseline vẫn có thể cần xử lý khẩn cấp. Việc finding nằm trong mã cũ chỉ nói về thời điểm hoặc cách phân loại, không nói về tính đúng hay mức rủi ro.

Cần giữ riêng ba khái niệm:

- **Legacy/baseline finding:** vấn đề đã tồn tại trước mốc tham chiếu.
- **Accepted risk:** vấn đề được người có thẩm quyền chấp nhận với điều kiện rõ ràng.
- **False positive:** finding không đúng trong ngữ cảnh đã xác minh.

Một finding cũ có thể đồng thời là rủi ro đã xác nhận, đang chờ xử lý, được chấp nhận có thời hạn hoặc được chứng minh là false positive. Baseline không tự quyết định trạng thái nào trong số đó.

## 9. Quy trình ra quyết định

Một quy trình triage có thể tổ chức như sau:

~~~mermaid
flowchart TD
    A[Scanner tạo finding] --> B[Xác định commit, rule và phạm vi]
    B --> C[Review source, config, data flow và evidence]
    C --> D{Đủ bằng chứng?}
    D -->|Chưa| E[Needs investigation]
    E --> C
    D -->|Đủ| F{Finding có áp dụng?}
    F -->|Không| G[False positive có bằng chứng]
    F -->|Có| H[Confirmed risk]
    H --> I{Có thể khắc phục trong thời hạn?}
    I -->|Có| J[Assign owner và remediation]
    I -->|Chưa| K[Đánh giá residual risk]
    K --> L{Có thẩm quyền chấp nhận?}
    L -->|Không| M[Escalate hoặc tiếp tục remediation]
    L -->|Có| N[Accepted risk có điều kiện]
    J --> O[Fix và chạy lại test/scanner]
    O --> P[Verified fixed]
    G --> Q[Suppression hẹp nếu cần]
    N --> R[Theo dõi, rà soát và hết hạn]
~~~

Luồng này là mô hình tham khảo. Quy trình tổ chức có thể có thêm bước security review, risk committee hoặc phê duyệt release.

### 9.1. Không đủ bằng chứng thì chưa phân loại

Nếu chưa biết dependency có được đóng gói hay không, chưa xác định được data flow hoặc không thể mô phỏng cấu hình runtime, hãy giữ trạng thái needs investigation. Không ép finding vào false positive chỉ để đóng ticket.

### 9.2. Finding được xác nhận thì ưu tiên khắc phục

Nếu vấn đề là có thật và có thể sửa trong thời hạn phù hợp, gán owner và remediation. Không cần tạo accepted risk chỉ để hợp thức hóa việc chưa có người làm; nếu chưa thể sửa ngay, cần có quyết định và thời hạn.

### 9.3. Chấp nhận rủi ro phải đánh giá residual risk

Residual risk là phần rủi ro còn lại sau các biện pháp giảm thiểu. Ví dụ, một endpoint có finding về quyền truy cập có thể được giới hạn tạm thời bằng network policy, nhưng cần đánh giá liệu biện pháp đó có thực sự ngăn mọi đường truy cập liên quan hay không.

Không nên chấp nhận rủi ro chỉ vì có một biện pháp giảm thiểu trên giấy. Cần bằng chứng rằng biện pháp đang hoạt động, có người giám sát và có cách phát hiện khi nó không còn hiệu lực.

## 10. Hồ sơ accepted risk cần những gì?

Một bản ghi chấp nhận rủi ro nên trả lời được các câu hỏi sau:

| Trường | Nội dung cần ghi |
|---|---|
| Finding reference | Finding ID, rule, project, commit hoặc dependency liên quan |
| Risk statement | Mô tả ngắn gọn điều gì có thể xảy ra và điều kiện kích hoạt |
| Evidence | Bằng chứng xác nhận vấn đề và phạm vi ảnh hưởng |
| Impact | Dữ liệu, người dùng, dịch vụ hoặc hoạt động nghiệp vụ có thể bị ảnh hưởng |
| Likelihood / exposure | Khả năng xảy ra, bề mặt tiếp xúc và điều kiện khai thác |
| Existing controls | Các biện pháp kiểm soát đang có |
| Residual risk | Rủi ro còn lại sau khi tính đến biện pháp giảm thiểu |
| Rationale | Vì sao chưa khắc phục ngay hoặc vì sao chấp nhận |
| Scope | Môi trường, phiên bản, module và thời gian áp dụng |
| Owner | Người chịu trách nhiệm theo dõi |
| Approver | Người có thẩm quyền phê duyệt |
| Expiry / review date | Ngày hết hạn hoặc ngày đánh giá lại |
| Remediation plan | Hành động dự kiến, nếu ngoại lệ là tạm thời |
| Trigger for reassessment | Sự kiện làm cần xem xét lại sớm hơn |

Không ghi secret, token hoặc dữ liệu nhạy cảm trực tiếp trong ticket. Dùng mã tham chiếu an toàn và lưu bằng chứng trong hệ thống được phép.

## 11. Ví dụ: vulnerability thật nhưng chưa thể nâng dependency

Giả sử SCA phát hiện một dependency trong dịch vụ đang dùng phiên bản thuộc affected range của một advisory. Team xác minh package nằm trong artifact phát hành và có thể được gọi qua một tính năng đang bật. Nhà cung cấp đã có bản sửa nhưng phiên bản mới chưa tương thích với framework hiện tại.

Đây không phải false positive vì:

- Dependency thực sự có trong artifact.
- Phiên bản thuộc phạm vi bị ảnh hưởng.
- Điều kiện liên quan đến tính năng có thể xảy ra trong môi trường triển khai.
- Có bằng chứng từ lockfile, SBOM hoặc artifact và advisory.

Team cần:

1. Ghi nhận finding là confirmed.
2. Đánh giá exposure, tác động và khả năng khai thác trong cấu hình đang dùng.
3. Xác định các biện pháp giảm thiểu có thể áp dụng tạm thời, ví dụ tắt tính năng bị ảnh hưởng hoặc giới hạn đường truy cập nếu phù hợp.
4. Kiểm tra biện pháp giảm thiểu thực sự có hiệu lực bằng test hoặc cấu hình.
5. Ghi residual risk, owner, người phê duyệt và ngày xem xét.
6. Lập kế hoạch nâng framework/dependency và test tương thích.
7. Quét lại artifact sau khi nâng cấp và xác minh finding được xử lý.

Nếu người có thẩm quyền chấp nhận rủi ro còn lại trong thời gian chờ nâng cấp, trạng thái phù hợp là accepted risk có thời hạn. Không được đánh dấu false positive chỉ để loại vulnerability khỏi báo cáo.

## 12. Ví dụ: scanner hiểu nhầm wrapper an toàn

Giả sử SAST báo dữ liệu request được truyền đến một hàm thực thi truy vấn. Trong dự án, hàm đó là wrapper nội bộ luôn dùng parameter binding và không ghép dữ liệu người dùng vào cú pháp SQL.

Để xác minh:

1. Đọc finding và data flow đến sink.
2. Mở implementation của wrapper và kiểm tra cách tạo query.
3. Xác nhận mọi đường gọi liên quan đều dùng parameter binding.
4. Kiểm tra không có overload hoặc nhánh khác thực hiện string concatenation.
5. Viết hoặc xem test chứng minh dữ liệu đặc biệt được xử lý như giá trị.
6. Kiểm tra scanner có cơ chế nhận diện sanitizer hoặc custom safe method không.

Nếu bằng chứng xác nhận wrapper bảo vệ đúng trong mọi đường gọi thuộc phạm vi, finding có thể được phân loại false positive. Nếu wrapper chỉ an toàn với một overload nhưng finding đi qua overload khác, rủi ro vẫn có thể tồn tại. Cần kết luận theo đúng đường gọi, không theo tên hàm.

Sau khi xác minh false positive, có thể cấu hình rule hiểu wrapper hoặc suppression hẹp cho finding. Lý do cần được ghi lại để khi wrapper thay đổi, nhóm có thể đánh giá lại.

## 13. Ví dụ: finding cũ trong baseline nhưng vẫn là rủi ro

Một repository đã đặt baseline từ đầu năm. Trong full scan, nhóm phát hiện một issue bảo mật trong module xử lý file đã tồn tại từ trước baseline. Issue không xuất hiện trong new-code gate của PR vì nó thuộc mã cũ.

Điều này không làm issue trở thành false positive hoặc accepted risk. Nhóm cần:

- Xác minh finding còn đúng trên source hiện tại.
- Đánh giá module có được sử dụng và tiếp xúc với dữ liệu không tin cậy không.
- Gán owner và thời hạn khắc phục theo mức rủi ro.
- Nếu chưa thể sửa ngay, thực hiện quy trình accepted risk.
- Giữ finding trong báo cáo overall và backlog cho đến khi được xác minh đóng.

Baseline chỉ giúp gate tập trung vào thay đổi mới. Nó không phải cơ chế miễn trừ vấn đề cũ.

## 14. Hết hạn và rà soát ngoại lệ

Ngoại lệ cần được xem xét lại khi có một trong các sự kiện:

- Dependency có bản vá mới hoặc advisory thay đổi.
- Module được đưa ra Internet hoặc mở rộng người dùng.
- Dữ liệu hoặc quyền mà thành phần xử lý thay đổi.
- Biện pháp giảm thiểu bị gỡ bỏ hoặc không còn được kiểm chứng.
- Source, wrapper, framework hoặc cấu hình thay đổi.
- Scanner/rule mới có bằng chứng tốt hơn.
- Hết hạn hoặc đến ngày review định kỳ.
- Có incident hoặc dấu hiệu khai thác liên quan.

Khi đến hạn, owner cần chọn một trong các hướng:

1. Khắc phục và xác minh đóng.
2. Gia hạn có đánh giá lại và phê duyệt mới.
3. Thu hẹp phạm vi ngoại lệ.
4. Chuyển sang phương án thay thế hoặc giảm thiểu khác.
5. Thu hồi ngoại lệ nếu rủi ro không còn được chấp nhận.

Không nên gia hạn tự động chỉ vì ticket vẫn mở. Mỗi lần gia hạn cần cập nhật bằng chứng và xác nhận người phê duyệt vẫn có thẩm quyền.

## 15. Tác động đến quality gate và CI

Cách xử lý finding có thể ảnh hưởng đến quality gate, nhưng cần tách trạng thái finding khỏi trạng thái phân tích và trạng thái gate.

Một số nguyên tắc:

- False positive có thể được loại khỏi đánh giá nếu nền tảng hỗ trợ trạng thái hoặc suppression tương ứng và có bằng chứng.
- Accepted risk có thể được xử lý bằng ngoại lệ gate theo chính sách, nhưng finding vẫn cần được theo dõi ở nơi phù hợp.
- Gate passed không chứng minh mọi finding đã được xử lý.
- Gate failed không có nghĩa scanner báo sai; có thể vấn đề đã được xác nhận và gate đang thực hiện đúng chính sách.
- Suppression không nên tự động làm biến mất hồ sơ rủi ro hoặc lịch sử phê duyệt.

Nếu tổ chức cho phép ngoại lệ gate, cần xác định ngoại lệ áp dụng cho finding cụ thể, điều kiện cụ thể hoặc một lần phát hành cụ thể. Tránh tạo rule exception rộng khiến finding mới cùng loại không còn bị phát hiện.

CI nên lưu task/analysis reference, commit, trạng thái gate và các ngoại lệ có hiệu lực để reviewer biết kết quả được quyết định trên cơ sở nào.

## 16. Theo dõi chất lượng của quy trình ngoại lệ

Ngoại lệ cũng cần được quản lý bằng số liệu. Có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Số accepted risk đang có hiệu lực | Quy mô rủi ro được chấp nhận |
| Accepted risk theo severity và module | Nơi tập trung rủi ro còn lại |
| Ngoại lệ sắp hết hạn/quá hạn | Mức độ tuân thủ lịch rà soát |
| Tuổi trung bình của accepted risk | Rủi ro tồn tại bao lâu |
| Tỷ lệ accepted risk được khắc phục đúng hạn | Hiệu quả của kế hoạch remediation |
| False positive theo rule | Rule nào tạo nhiều nhiễu |
| Tỷ lệ false positive được xác minh lại | Chất lượng của quy trình triage |
| Suppression không có owner hoặc lý do | Khoảng trống quản trị |
| Finding tái xuất hiện sau khi suppression | Ngoại lệ có còn phù hợp không |

Số accepted risk tăng không nhất thiết là xấu nếu tổ chức đang chủ động phát hiện và ghi nhận rủi ro, nhưng số lượng lớn hoặc thời gian tồn tại dài cần được xem xét. Tỷ lệ false positive cao có thể cho thấy rule, profile hoặc mô hình framework cần được tinh chỉnh.

Không nên đặt mục tiêu giảm số ngoại lệ bằng cách đổi trạng thái tùy tiện. Chỉ số phải phản ánh quyết định và bằng chứng thực tế.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Đánh dấu false positive vì chưa có thời gian sửa | Rủi ro thật biến mất khỏi báo cáo | Xác nhận finding rồi dùng accepted risk nếu đủ thẩm quyền |
| Chấp nhận rủi ro mà không ghi owner | Không ai chịu trách nhiệm theo dõi | Gán owner và người phê duyệt |
| Không đặt ngày review | Ngoại lệ trở thành vĩnh viễn | Ghi expiry hoặc lịch xem xét |
| Suppress cả rule để xử lý một finding | Che cả finding mới không liên quan | Giới hạn suppression nhỏ nhất |
| Dùng baseline để bỏ qua finding cũ | Nợ kỹ thuật và rủi ro bị che giấu | Theo dõi overall findings riêng |
| Ghi “accepted” nhưng không đánh giá residual risk | Không biết tổ chức đang chấp nhận điều gì | Ghi tác động, exposure và biện pháp kiểm soát |
| Coi gate pass là chứng minh an toàn | Bỏ qua rủi ro ngoài điều kiện gate | Đọc finding và ngoại lệ song song |
| Gia hạn ngoại lệ tự động | Rủi ro không được đánh giá lại | Phê duyệt lại dựa trên bằng chứng mới |
| Ghi chi tiết secret trong ticket | Tạo thêm nơi lộ credential | Dùng tham chiếu an toàn, không sao chép giá trị |

## 18. Checklist phân loại và quản lý ngoại lệ

### Trước khi phân loại

- [ ] Finding thuộc đúng project, branch, commit và phiên bản scanner.
- [ ] Đã đọc rule, vị trí, data flow và cấu hình liên quan.
- [ ] Đã xác định finding còn tồn tại trong source hiện tại.
- [ ] Đã kiểm tra baseline và phạm vi phân tích.
- [ ] Đã thu thập bằng chứng đủ để kết luận hoặc ghi rõ phần còn thiếu.

### Khi chọn false positive

- [ ] Có bằng chứng cho thấy rule không áp dụng trong ngữ cảnh cụ thể.
- [ ] Đã kiểm tra toàn bộ đường gọi hoặc cấu hình liên quan.
- [ ] Lý do được ghi rõ và có thể kiểm tra lại.
- [ ] Suppression được giới hạn đúng finding/phạm vi.
- [ ] Có điều kiện xem xét lại khi code, config hoặc rule thay đổi.

### Khi chọn accepted risk

- [ ] Vấn đề hoặc rủi ro đã được xác nhận.
- [ ] Đã đánh giá impact, likelihood, exposure và residual risk.
- [ ] Có biện pháp giảm thiểu đang hoạt động nếu phù hợp.
- [ ] Có owner và người phê duyệt đúng thẩm quyền.
- [ ] Có phạm vi, lý do, ngày hết hạn hoặc ngày review.
- [ ] Có kế hoạch remediation hoặc điều kiện xem xét lại.
- [ ] Finding vẫn được theo dõi trong báo cáo phù hợp.

### Khi vận hành CI

- [ ] Ngoại lệ được áp dụng theo đúng phạm vi và chính sách.
- [ ] Gate và finding status được hiển thị tách biệt.
- [ ] Không dùng baseline để tự động chấp nhận rủi ro.
- [ ] Ngoại lệ sắp hết hạn được thông báo và rà soát.
- [ ] Mọi thay đổi suppression/profile/gate có lịch sử và owner.

## 19. Nguyên tắc cần nhớ

False positive và accepted risk là hai kết luận khác nhau. False positive xác nhận scanner đã báo một finding không đúng hoặc không áp dụng trong ngữ cảnh có bằng chứng. Accepted risk xác nhận tổ chức hiểu một rủi ro còn tồn tại và người có thẩm quyền quyết định chấp nhận nó trong phạm vi, điều kiện và thời hạn xác định.

Baseline chỉ phân biệt mã mới với mã cũ; suppression chỉ điều khiển cách công cụ xử lý hoặc hiển thị finding. Không cơ chế nào trong hai cơ chế đó tự chứng minh vấn đề là false positive hoặc rủi ro đã được chấp nhận.

Khi phân loại đúng, lưu bằng chứng, gán owner, giới hạn ngoại lệ và rà soát đúng hạn, nhóm có thể giữ dashboard trung thực, tránh che giấu rủi ro thật và giảm nhiễu từ cảnh báo sai. Đây là nền tảng để quality gate và continuous inspection hỗ trợ quyết định kỹ thuật có trách nhiệm qua từng commit, PR và chu kỳ CI.
