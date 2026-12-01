# Quản lý hành động khắc phục với người sở hữu và thời hạn

Operational Readiness Review (ORR) chỉ tạo ra giá trị khi các phát hiện được chuyển thành hành động cụ thể và có người chịu trách nhiệm đến khi kết quả được xác minh. Một mục như “cải thiện cảnh báo”, “kiểm tra backup” hoặc “bổ sung runbook” chưa đủ để điều phối công việc. Nhóm cần mô tả vấn đề, mức độ rủi ro, kết quả cần đạt, một người sở hữu, thời hạn, bằng chứng hoàn thành và cách xác nhận biện pháp đã có hiệu lực.

Quản lý hành động khắc phục là quy trình ghi nhận, ưu tiên, giao trách nhiệm, theo dõi, xác minh và đóng các phát hiện từ ORR, kiểm thử, sự cố, diễn tập hoặc đánh giá định kỳ. Quy trình này thuộc hoạt động vận hành của dịch vụ, vì vậy phải gắn với service owner, nhóm phát triển, SRE/operations, security và các bên phụ thuộc có liên quan. Với module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, đây là cơ chế bảo đảm những thiếu sót ảnh hưởng đến quyền sở hữu, SLI/SLO, năng lực, cảnh báo, runbook và ứng phó sự cố được xử lý có kiểm soát.

## Phân biệt phát hiện, hành động khắc phục và rủi ro được chấp nhận

Một phát hiện (finding) là điều được quan sát hoặc kết luận trong quá trình đánh giá. Hành động khắc phục (corrective action) là công việc nhằm loại bỏ nguyên nhân hoặc sửa kiểm soát chưa hiệu quả. Biện pháp giảm thiểu (mitigation) làm giảm khả năng xảy ra hoặc mức độ ảnh hưởng trong khi giải pháp đầy đủ chưa hoàn tất. Chấp nhận rủi ro (risk acceptance) là quyết định có thẩm quyền cho phép tiếp tục trong điều kiện đã nêu, kèm người chịu trách nhiệm và thời điểm xem xét lại.

| Khái niệm | Mục đích | Ví dụ trong Operational Readiness |
|---|---|---|
| Phát hiện | Ghi lại khoảng trống hoặc bằng chứng không đạt | Cảnh báo lỗi cơ sở dữ liệu chưa được định tuyến đến ca trực |
| Hành động khắc phục | Sửa nguyên nhân hoặc đưa kiểm soát về trạng thái mong muốn | Cấu hình lại tuyến cảnh báo, kiểm thử gửi nhận và cập nhật hướng dẫn trực |
| Biện pháp giảm thiểu | Hạn chế rủi ro trong thời gian chờ khắc phục | Tạm giới hạn rollout, tăng tần suất kiểm tra dashboard và bố trí người theo dõi |
| Hành động phòng ngừa | Giảm khả năng vấn đề tương tự xuất hiện ở nơi khác | Thêm kiểm tra tự động xác nhận tuyến cảnh báo trong pipeline triển khai |
| Chấp nhận rủi ro | Ghi nhận quyết định tiếp tục với rủi ro còn lại | Người có thẩm quyền chấp nhận một giới hạn năng lực trong phạm vi rollout nhỏ, có ngưỡng dừng và ngày hết hạn |

Các loại hành động có thể được kết hợp. Một phát hiện nghiêm trọng thường cần biện pháp giảm thiểu ngay, sau đó là hành động khắc phục nguyên nhân và hành động phòng ngừa để tránh tái diễn. Việc chấp nhận rủi ro không được dùng như một trạng thái “đã khắc phục”; nó là một quyết định riêng có phạm vi, thời hạn và người phê duyệt.

## Những nguyên tắc quản lý trách nhiệm

### Mỗi hành động có một người sở hữu chịu trách nhiệm cuối cùng

Mỗi mục cần một cá nhân làm owner. Người này chịu trách nhiệm làm rõ kết quả cần đạt, phối hợp người thực hiện, báo tiến độ, nêu trở ngại và cung cấp bằng chứng để đóng mục. Một nhóm hoặc một phòng ban có thể là đơn vị thực hiện, nhưng không nên thay thế tên một người chịu trách nhiệm cuối cùng.

Owner không nhất thiết tự làm mọi công việc. Ví dụ, service owner có thể sở hữu hành động cải thiện quy trình bàn giao, còn kỹ sư nền tảng thực hiện thay đổi cấu hình. Người thực hiện và người sở hữu có thể khác nhau, nhưng phải biết ai điều phối và ai xác nhận kết quả. Nếu cần nhiều nhóm cùng làm, chỉ định một owner chính và ghi rõ các bên phối hợp, đầu ra của từng bên và điểm phụ thuộc.

### Mô tả kết quả có thể kiểm chứng

Hành động nên diễn đạt bằng kết quả quan sát được. “Cải thiện monitoring” quá rộng. “Tạo cảnh báo khi tỷ lệ lỗi của hành trình đăng nhập vượt ngưỡng đã phê duyệt, định tuyến đến ca trực và xác minh bằng một lần kiểm thử thông báo” cho biết rõ điều gì cần hoàn thành và cách kiểm tra.

Một mô tả tốt thường trả lời được:

- Vấn đề hoặc rủi ro nào đang được xử lý?
- Thay đổi cụ thể nào cần thực hiện?
- Kết quả hoặc tiêu chí chấp nhận là gì?
- Bằng chứng nào sẽ chứng minh kết quả?
- Ai sở hữu, ai thực hiện và ai cần phối hợp?

### Thời hạn dựa trên rủi ro và khả năng thực hiện

Thời hạn không nên được chọn chỉ vì tiện cho lịch họp. Hãy xem xét mức độ ảnh hưởng, khả năng xảy ra, phạm vi người dùng, thời gian phơi nhiễm, khả năng phát hiện, biện pháp giảm thiểu hiện có, độ phức tạp và phụ thuộc. Hành động liên quan đến dữ liệu, bảo mật, khôi phục hoặc khả năng phát hiện sự cố nghiêm trọng thường cần xử lý sớm hơn một cải tiến tài liệu ít tác động.

Nếu chưa thể hoàn tất ngay, cần có biện pháp tạm thời và mốc thời gian cụ thể. Một mục không thể hoàn thành trong thời hạn dự kiến cần được báo sớm để điều chỉnh nguồn lực hoặc quyết định rủi ro; không chờ đến ngày quá hạn mới thông báo.

### Đóng bằng bằng chứng và xác minh hiệu lực

Owner không tự đóng một hành động chỉ bằng cách ghi “done”. Bằng chứng phải phù hợp với kết quả yêu cầu: cấu hình đã triển khai, báo cáo kiểm thử, liên kết dashboard, bản ghi diễn tập, phiên bản runbook, xác nhận của nhóm tiếp nhận hoặc kết quả đo sau phát hành. Với hành động có rủi ro cao, một người phù hợp khác nên xác minh độc lập.

Hoàn thành thay đổi không đồng nghĩa kiểm soát đã hiệu quả. Ví dụ, cấu hình cảnh báo đã được merge chưa chứng minh ca trực nhận được cảnh báo. Hãy kích hoạt tình huống thử nghiệm, xác nhận định tuyến và kiểm tra người nhận có thể thực hiện bước đầu trong runbook. Khi cần, theo dõi một khoảng thời gian đủ đại diện để xác nhận kết quả trong vận hành thật.

## Quy trình quản lý hành động từ phát hiện đến đóng

```mermaid
flowchart TD
    A[Phát hiện từ ORR, kiểm thử hoặc sự cố] --> B[Ghi nhận và đánh giá rủi ro]
    B --> C[Chỉ định owner và thời hạn]
    C --> D[Phê duyệt ưu tiên và biện pháp tạm thời]
    D --> E[Thực hiện hành động]
    E --> F[Đính kèm bằng chứng]
    F --> G{Xác minh đạt tiêu chí?}
    G -- Chưa đạt --> E
    G -- Đạt --> H[Đóng và cập nhật hồ sơ]
    E --> I{Có trở ngại hoặc quá hạn?}
    I -- Có --> J[Escalation và quyết định lại]
    J --> D
```

### 1. Ghi nhận phát hiện ngay khi có bằng chứng

Ghi nhận phát hiện trong ORR, báo cáo kiểm thử, post-incident review, diễn tập hoặc đánh giá định kỳ. Mỗi phát hiện cần một mã định danh ổn định để liên kết với biên bản, quyết định phát hành, ticket và bằng chứng. Tránh tạo nhiều mục trùng nhau cho cùng một nguyên nhân; nếu phát hiện xuất hiện ở nhiều dịch vụ, có thể tạo một vấn đề gốc và các hành động triển khai theo từng dịch vụ.

Mô tả phát hiện bằng sự kiện có thể kiểm tra, gồm điều kiện quan sát, thành phần liên quan, bằng chứng và yêu cầu hoặc kiểm soát chưa đạt. Tách dữ kiện khỏi nhận định. Ví dụ: “Trong thử nghiệm gửi cảnh báo lúc 10:15, webhook trả lỗi và ca trực không nhận được thông báo” là dữ kiện; “có thể bỏ lỡ sự cố ngoài giờ” là đánh giá tác động.

### 2. Đánh giá mức độ rủi ro và ưu tiên

Không phải mọi phát hiện đều có cùng mức khẩn cấp. Nhóm nên đánh giá tối thiểu mức độ nghiêm trọng của tác động, phạm vi bị ảnh hưởng, khả năng xảy ra, thời gian phơi nhiễm và hiệu lực của biện pháp kiểm soát hiện tại. Có thể sử dụng ma trận rủi ro của tổ chức; điều quan trọng là tiêu chí phải nhất quán và có thể giải thích.

Ví dụ về cách phân loại ưu tiên:

| Mức ưu tiên | Dấu hiệu thường gặp | Cách xử lý |
|---|---|---|
| P0 – Khẩn cấp | Có nguy cơ trực tiếp gây mất dữ liệu, xâm phạm bảo mật nghiêm trọng, gián đoạn diện rộng hoặc không thể phát hiện/ứng phó một sự cố nghiêm trọng | Kích hoạt quy trình xử lý khẩn cấp; chỉ định owner ngay; áp dụng biện pháp giảm thiểu tức thời; quyết định phát hành theo tiêu chí chặn |
| P1 – Cao | Có thể làm vi phạm SLO quan trọng, không đáp ứng yêu cầu phục hồi, thiếu cảnh báo hoặc runbook cho sự cố có ảnh hưởng lớn | Ưu tiên nguồn lực; đặt thời hạn gần; theo dõi thường xuyên và báo cáo cấp quản lý nếu có nguy cơ trễ |
| P2 – Trung bình | Có khoảng trống vận hành đáng kể nhưng đã có biện pháp kiểm soát tạm thời và phạm vi ảnh hưởng hạn chế | Đưa vào kế hoạch cải tiến có owner và hạn; xem lại trong các buổi theo dõi định kỳ |
| P3 – Thấp | Cải tiến chất lượng, tính nhất quán hoặc tài liệu chưa tạo rủi ro đáng kể trước mắt | Xếp vào backlog có ưu tiên và thời điểm xem xét; không để mất owner |

Các nhãn P0–P3 chỉ là ví dụ. Tổ chức cần ánh xạ chúng với chính sách nội bộ và ngưỡng phản hồi thực tế. Không gán P0 chỉ để tạo áp lực hoặc hạ mức ưu tiên để đạt chỉ tiêu. Nếu hậu quả tiềm tàng rất lớn nhưng xác suất chưa rõ, cần ghi nhận độ bất định và xem xét biện pháp phòng ngừa.

### 3. Chỉ định owner, người thực hiện và thời hạn

Service owner thường chịu trách nhiệm bảo đảm các phát hiện liên quan đến dịch vụ có người xử lý và không bị bỏ quên. Người quản lý hành động hoặc điều phối ORR có thể duy trì sổ theo dõi, nhắc hạn và báo cáo. Technical lead phân công người thực hiện kỹ thuật; SRE/operations, security, support hoặc nhóm nền tảng tham gia theo lĩnh vực.

Khi giao việc, xác nhận owner đã hiểu vấn đề, tiêu chí chấp nhận, quyền cần có và nguồn lực được phân bổ. Thời hạn phải là ngày cụ thể, có múi giờ hoặc quy ước ngày rõ ràng khi nhiều nhóm ở các khu vực khác nhau. Nếu hành động gồm nhiều giai đoạn, ghi mốc trung gian và ngày hoàn tất cuối cùng.

Không đặt hạn chỉ dựa trên ước lượng kỹ thuật. Hãy tính đến thời gian duyệt thay đổi, cửa sổ triển khai, phụ thuộc nhà cung cấp, kiểm thử hồi quy, yêu cầu bảo mật và thời gian xác minh. Nếu hành động cần thay đổi production, thời hạn hoàn tất nên bao gồm cả triển khai và kiểm tra sau triển khai.

### 4. Xác định biện pháp tạm thời và điều kiện tiếp tục

Với rủi ro chưa thể khắc phục ngay, xác định biện pháp giảm thiểu trong thời gian chờ. Biện pháp có thể là giới hạn phạm vi rollout, giảm tải, tắt một tính năng, tăng giám sát, bổ sung người trực, chuyển sang phương án dự phòng hoặc yêu cầu phê duyệt thủ công cho thao tác quan trọng.

Mỗi biện pháp tạm thời cần có owner, cách xác nhận đang hoạt động, thời điểm hết hiệu lực hoặc điều kiện gỡ bỏ. Nêu rõ ngưỡng buộc phải dừng phát hành hoặc rollback. Nếu biện pháp tạm thời không đủ giảm rủi ro về mức chấp nhận được, phải hoãn phát hành hoặc chuyển quyết định đến người có thẩm quyền.

### 5. Theo dõi tiến độ và xử lý trở ngại

Owner cập nhật trạng thái theo nhịp phù hợp với mức ưu tiên. Một bản cập nhật hữu ích nêu phần đã hoàn thành, bằng chứng mới, phần còn lại, trở ngại, ảnh hưởng đến thời hạn và quyết định cần hỗ trợ. “Đang làm” trong nhiều tuần không cho biết hành động có tiến triển hay không.

Nếu phát hiện phụ thuộc mới, thay đổi phạm vi hoặc cần thêm nguồn lực, owner cập nhật kế hoạch và báo người quản lý hành động. Không tự kéo dài thời hạn mà không ghi lý do và người phê duyệt. Nếu rủi ro tăng trong lúc xử lý, phải đánh giá lại mức ưu tiên và biện pháp tạm thời ngay.

### 6. Xác minh kết quả và đóng hành động

Trước khi đóng, kiểm tra tiêu chí chấp nhận đã được đáp ứng và bằng chứng có thể truy cập. Người xác minh nên hiểu lĩnh vực liên quan và đủ độc lập với người thực hiện khi mức rủi ro yêu cầu. Nếu kết quả chỉ mới triển khai nhưng chưa có thử nghiệm hiệu lực, trạng thái nên là “đã thực hiện, chờ xác minh” thay vì “đã đóng”.

Khi xác minh không đạt, mở lại hành động hoặc tạo hành động tiếp theo có liên kết với mục gốc. Ghi rõ điều gì chưa đạt, bằng chứng mới, owner và thời hạn cập nhật. Nếu hành động không còn cần thiết, chỉ đóng sau khi có lý do và người có thẩm quyền chấp thuận; không xóa lịch sử phát hiện.

## Xác định owner và vai trò phối hợp

Vai trò cụ thể phụ thuộc mô hình tổ chức. Bảng dưới đây là một cách phân chia trách nhiệm tham khảo; cần điều chỉnh theo cơ cấu thực tế.

| Vai trò | Trách nhiệm trong quản lý hành động |
|---|---|
| Service owner | Chịu trách nhiệm tổng thể về rủi ro và readiness của dịch vụ; bảo đảm mỗi phát hiện có owner, nguồn lực và quyết định phù hợp |
| Action owner | Chịu trách nhiệm cuối cùng cho một hành động; điều phối thực hiện, cập nhật tiến độ, quản lý phụ thuộc và cung cấp bằng chứng |
| Người thực hiện | Thực hiện thay đổi kỹ thuật hoặc quy trình theo phạm vi được giao; ghi lại kết quả và bằng chứng |
| ORR facilitator / action coordinator | Duy trì sổ hành động, nhắc mốc, tổ chức xem xét, phát hiện mục trùng lặp hoặc quá hạn và tổng hợp báo cáo |
| Technical lead | Xem xét phương án kỹ thuật, tính khả thi, tác động phụ và tiêu chí kiểm thử; hỗ trợ phân bổ người thực hiện |
| SRE / Operations | Đánh giá khả năng vận hành, telemetry, cảnh báo, runbook, trực, năng lực và phục hồi; xác minh các kiểm soát thuộc phạm vi |
| Security / Risk | Đánh giá rủi ro bảo mật, yêu cầu kiểm soát và thẩm quyền chấp nhận ngoại lệ thuộc lĩnh vực của mình |
| Release manager | Liên kết trạng thái hành động với kế hoạch phát hành, điều kiện go/no-go và quyết định dừng hoặc rollback |
| Người phê duyệt rủi ro | Chấp nhận ngoại lệ trong phạm vi thẩm quyền, nêu điều kiện, thời hạn và thời điểm xem xét lại |

Một người có thể giữ nhiều vai trò trong nhóm nhỏ, nhưng các quyết định có rủi ro cao nên có bước rà soát độc lập. Người sở hữu hành động cần có đủ quyền để điều phối công việc hoặc biết cách escalation khi quyền quyết định nằm ở nhóm khác.

## Thiết kế thời hạn và cơ chế escalation

### Đặt thời hạn có cơ sở

Thời hạn nên xuất phát từ mức rủi ro và thời gian cần thiết để hoàn thành toàn bộ chu trình. Ví dụ, sửa một cấu hình cảnh báo có thể nhanh về mặt kỹ thuật nhưng vẫn cần thời gian để kiểm thử định tuyến, cập nhật runbook và xác nhận người trực nhận được thông báo. Một thay đổi backup có thể cần cửa sổ vận hành và một lần restore có giám sát.

Khi ước lượng thời hạn, hãy tính:

- Mức độ rủi ro nếu vấn đề tiếp tục tồn tại và thời gian phơi nhiễm.
- Thời gian thiết kế, triển khai, duyệt thay đổi và kiểm thử.
- Lịch trực, cửa sổ bảo trì và năng lực của người thực hiện.
- Phụ thuộc vào nhóm khác, nhà cung cấp, hợp đồng hoặc quyền truy cập.
- Thời gian quan sát sau triển khai để chứng minh kiểm soát hoạt động.
- Các mốc phát hành, kiểm toán hoặc cam kết với bên liên quan.

Nếu chưa thể ấn định ngày hoàn tất đáng tin cậy, đặt ngày cho bước kế tiếp có thể kiểm chứng, chẳng hạn ngày hoàn tất phân tích nguyên nhân hoặc ngày nhận xác nhận từ nhà cung cấp. Sau bước đó, cập nhật ngày hoàn tất cuối cùng. Không dùng ngày “TBD” vô thời hạn cho một hành động đã được chấp nhận là cần thiết.

### Escalation khi có nguy cơ trễ hoặc rủi ro tăng

Escalation cần dựa trên sự kiện rõ ràng, không phụ thuộc vào việc người điều phối nhớ nhắc. Các điều kiện thường kích hoạt escalation gồm:

- Owner chưa được chỉ định hoặc từ chối nhận trách nhiệm.
- Không có nguồn lực, quyền truy cập hoặc phê duyệt cần thiết.
- Phụ thuộc bên ngoài không đáp ứng mốc đã thống nhất.
- Hành động có nguy cơ quá hạn hoặc đã quá hạn.
- Biện pháp tạm thời không còn hiệu lực hoặc rủi ro tăng.
- Bằng chứng không đạt tiêu chí hoặc phát hiện cho thấy vấn đề lan sang dịch vụ khác.

Khi escalation, gửi thông tin ngắn gọn gồm mã hành động, rủi ro hiện tại, owner, hạn cũ, nguyên nhân trở ngại, biện pháp đang áp dụng và quyết định cần cấp quản lý. Kết quả escalation phải được ghi lại: bổ sung nguồn lực, thay đổi thứ tự ưu tiên, chấp nhận rủi ro có thời hạn, giới hạn rollout hay dừng phát hành.

### Quản lý hành động quá hạn

Một hành động quá hạn không tự động có nghĩa dịch vụ phải dừng, nhưng là dấu hiệu cần đánh giá lại. Xác định liệu rủi ro có thay đổi, biện pháp tạm thời còn hoạt động, thời hạn mới có khả thi và ai có thẩm quyền chấp nhận phần rủi ro còn lại. Hành động có rủi ro cao không được tự động gia hạn chỉ vì đã có ticket.

Nếu cần gia hạn, ghi ngày cũ, ngày mới, lý do, tác động, biện pháp giảm thiểu, người phê duyệt và thời điểm xem xét tiếp. Nếu hành động là điều kiện chặn phát hành, chỉ người hoặc vai trò có thẩm quyền theo chính sách mới được thay đổi điều kiện đó.

## Sổ theo dõi hành động khắc phục

Một action register tập trung giúp nhóm biết phát hiện nào còn mở, ai đang xử lý, khi nào phải hoàn tất và bằng chứng nào còn thiếu. Công cụ có thể là hệ thống ticket, bảng theo dõi hoặc nền tảng GRC; điều quan trọng là có một nguồn thông tin chuẩn và liên kết được với ORR.

Các trường nên có:

| Trường | Mục đích |
|---|---|
| Action ID | Định danh duy nhất để liên kết với finding, ORR và ticket |
| Finding / nguồn | Mô tả phát hiện, ngày ghi nhận, nguồn bằng chứng và dịch vụ liên quan |
| Rủi ro và tác động | Điều gì có thể xảy ra, phạm vi ảnh hưởng và mức độ nghiêm trọng |
| Ưu tiên | P0–P3 hoặc phân loại theo chính sách nội bộ |
| Hành động và tiêu chí chấp nhận | Công việc cụ thể và điều kiện có thể kiểm chứng để hoàn tất |
| Owner | Một cá nhân chịu trách nhiệm cuối cùng |
| Người thực hiện / phối hợp | Người hoặc nhóm làm việc và các phụ thuộc |
| Due date và mốc trung gian | Ngày hoàn tất, ngày kiểm tra tiến độ và các mốc quan trọng |
| Mitigation | Biện pháp tạm thời, owner và thời điểm hết hiệu lực |
| Trạng thái | Trạng thái hiện tại trong vòng đời xử lý |
| Bằng chứng | Liên kết kết quả triển khai, kiểm thử, dashboard, runbook hoặc diễn tập |
| Người xác minh | Người kiểm tra tiêu chí và hiệu lực của hành động |
| Escalation / quyết định | Lịch sử quá hạn, gia hạn, chấp nhận rủi ro hoặc quyết định phát hành |
| Ngày đóng | Ngày xác minh và đóng chính thức |

Ví dụ dưới đây minh họa một số hành động phát sinh từ ORR của một API. Các ngày và tình huống chỉ mang tính giả định.

| ID | Phát hiện | Ưu tiên | Hành động cần đạt | Owner | Hạn | Tiêu chí đóng |
|---|---|---|---|---|---|---|
| ORR-014 | Cảnh báo lỗi phụ thuộc chưa đến ca trực | P1 | Sửa tuyến thông báo, thử cảnh báo và cập nhật runbook | Linh – SRE | 2026-12-08 | Ca trực xác nhận nhận được cảnh báo thử; runbook được rà soát |
| ORR-015 | Chưa có bằng chứng restore trong RPO yêu cầu | P1 | Thực hiện restore có giám sát, đo RPO/RTO và lưu kết quả | Minh – Database | 2026-12-12 | Bản ghi diễn tập xác nhận dữ liệu và thời gian phục hồi đạt mục tiêu |
| ORR-016 | Hướng dẫn rollback thiếu bước xác minh migration | P2 | Bổ sung quy trình tương thích schema và thử rollback trên môi trường tiền production | An – Technical lead | 2026-12-18 | Kịch bản triển khai và rollback chạy đạt; runbook được cập nhật |

Tên người, ngày và mã trong bảng chỉ là dữ liệu minh họa, không phải phân công thực tế. Khi sử dụng, cần thay bằng owner, hạn và liên kết bằng chứng đã được xác nhận.

## Trạng thái và quy tắc chuyển trạng thái

Định nghĩa trạng thái rõ ràng giúp báo cáo không đánh đồng “đã bắt đầu” với “đã hoàn tất”. Có thể sử dụng vòng đời sau:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Open | Phát hiện đã ghi nhận, chưa có kế hoạch được thống nhất | Owner, ưu tiên và hành động được xác định |
| Assigned | Đã có owner, người thực hiện và hạn | Owner xác nhận nhận việc và tiêu chí chấp nhận |
| In progress | Công việc đang được thực hiện | Có kết quả triển khai hoặc bằng chứng để gửi xác minh |
| Blocked | Không thể tiếp tục do phụ thuộc, quyền, nguồn lực hoặc quyết định | Trở ngại có owner xử lý và có ngày xem xét lại |
| Implemented | Thay đổi đã thực hiện, đang chờ xác minh | Người xác minh kiểm tra tiêu chí và hiệu lực |
| Verified | Bằng chứng đáp ứng tiêu chí chấp nhận | Owner hoặc coordinator ghi nhận đóng |
| Closed | Hành động đã được xác minh và đóng | Chỉ mở lại khi có bằng chứng mới cho thấy kiểm soát không hiệu quả hoặc vấn đề tái diễn |
| Risk accepted | Người có thẩm quyền chấp nhận rủi ro còn lại trong phạm vi và thời hạn cụ thể | Đánh giá lại khi hết hạn, thay đổi điều kiện hoặc xuất hiện bằng chứng mới |

`Risk accepted` nên được quản lý như một quyết định riêng, có liên kết với finding và hành động chưa hoàn tất. Khi hết hạn, mục phải được xem xét lại; không tự chuyển thành `Closed`. Nếu biện pháp tạm thời cần duy trì, ghi owner và lịch xác nhận nó còn hiệu lực.

## Ví dụ: theo dõi một phát hiện về khôi phục dữ liệu

Trong ORR, nhóm nhận thấy job backup chạy hàng ngày nhưng chưa có bằng chứng restore. Phát hiện này liên quan đến khả năng khôi phục dữ liệu quan trọng. Việc chỉ xác nhận job backup thành công không chứng minh dữ liệu có thể phục hồi trong RTO/RPO đã thống nhất.

Service owner ghi nhận finding và cùng database owner đánh giá tác động. Nhóm xác định hành động gồm: chọn bản backup đại diện, chuẩn bị môi trường phục hồi, thực hiện restore theo runbook, đo thời gian, kiểm tra tính toàn vẹn và lưu bằng chứng. Database owner là action owner; kỹ sư cơ sở dữ liệu thực hiện; SRE tham gia quan sát; service owner xác nhận rủi ro và kết quả liên quan đến readiness.

Trong thời gian chờ diễn tập, nhóm đánh giá có thể áp dụng biện pháp giảm thiểu phù hợp, chẳng hạn giữ lại bản sao bổ sung đã được kiểm tra hoặc giới hạn phạm vi rollout. Biện pháp cụ thể phải dựa trên kiến trúc thực tế và được người có thẩm quyền chấp nhận. Nếu không có biện pháp nào đủ giảm rủi ro mất dữ liệu, phát hành phải bị chặn theo tiêu chí của tổ chức.

Sau diễn tập, nhóm đính kèm log, thời gian bắt đầu và kết thúc, phiên bản backup, kết quả kiểm tra dữ liệu và các sai khác. Người xác minh so sánh với mục tiêu RTO/RPO. Nếu restore mất nhiều thời gian hơn mục tiêu, hành động chưa được đóng; owner phân tích nguyên nhân, cập nhật kế hoạch và thực hiện lại. Nếu kết quả đạt, người xác minh ghi nhận bằng chứng, service owner cập nhật hồ sơ và action coordinator đóng mục.

Ví dụ này cho thấy trách nhiệm không kết thúc khi ticket được chuyển sang “đã triển khai”. Nó kết thúc khi kiểm soát vận hành đã được chứng minh đạt yêu cầu và hồ sơ liên quan được cập nhật.

## Mẫu bản ghi hành động

Đoạn YAML dưới đây minh họa cấu trúc một hành động. Các trường có thể được ánh xạ sang ticket hoặc công cụ quản lý hiện có.

```yaml
id: ORR-017
service: example-api
finding:
  source: "Operational Readiness Review"
  date: "YYYY-MM-DD"
  description: "Cảnh báo lỗi phụ thuộc chưa được xác minh đến ca trực"
risk:
  priority: P1
  impact: "Sự cố phụ thuộc có thể không được phát hiện kịp thời"
action:
  description: "Cấu hình tuyến cảnh báo, kiểm thử thông báo và cập nhật runbook"
  acceptance_criteria:
    - "Ca trực nhận được cảnh báo thử nghiệm"
    - "Runbook có bước chẩn đoán và escalation tương ứng"
owner: "person-or-accountable-role"
assignees:
  - "implementation-team"
due_date: "YYYY-MM-DD"
mitigation:
  description: "Tăng cường theo dõi dashboard trong thời gian chờ"
  owner: "service-owner"
  review_date: "YYYY-MM-DD"
status: assigned
evidence: []
verification:
  verifier: "independent-reviewer"
  result: pending
closed_at: null
```

Ví dụ sử dụng giá trị thay thế cho ngày, người và dịch vụ. Trong hệ thống thật, owner phải là cá nhân có thể liên hệ; bằng chứng phải là liên kết hoặc định danh truy xuất được; ngày phải được thay bằng mốc cụ thể.

## Báo cáo và xem xét định kỳ

Action coordinator nên tổng hợp trạng thái theo nhịp phù hợp với mức rủi ro và tốc độ thay đổi. Báo cáo không chỉ đếm số mục đã đóng. Nó cần cho thấy những rủi ro nào còn mở, mục nào quá hạn, hành động nào bị chặn, biện pháp tạm thời nào sắp hết hiệu lực và quyết định nào cần cấp quản lý.

Các chỉ số hữu ích có thể gồm:

- Số hành động mở theo mức ưu tiên và dịch vụ.
- Số mục chưa có owner hoặc chưa có thời hạn.
- Tỷ lệ hành động hoàn tất đúng hạn, phân tách theo mức ưu tiên.
- Số ngày quá hạn và tuổi của các mục rủi ro cao.
- Số hành động đang bị chặn và nguyên nhân phổ biến.
- Số ngoại lệ được chấp nhận, ngày hết hạn và tình trạng xem xét lại.
- Tỷ lệ hành động phải mở lại hoặc vấn đề tái diễn sau khi đóng.
- Thời gian từ phát hiện đến xác minh hiệu lực.

Không nên tối ưu một chỉ số đơn lẻ. Tỷ lệ đóng cao có thể phản ánh việc hạ mức ưu tiên hoặc đóng sớm khi chưa xác minh. Cần xem cả chất lượng bằng chứng, mức rủi ro còn lại và tỷ lệ tái diễn. Với các phát hiện liên quan đến nhiều dịch vụ, phân tích nguyên nhân chung để tạo hành động phòng ngừa ở cấp nền tảng hoặc quy trình.

Trong buổi theo dõi, tập trung vào các câu hỏi: rủi ro có thay đổi không; owner có còn phù hợp; thời hạn có thực tế; biện pháp tạm thời có hoạt động; có cần quyết định hoặc nguồn lực từ cấp cao hơn; và bằng chứng đóng có đủ độc lập không. Ghi lại quyết định, người phê duyệt và ngày xem xét tiếp theo.

## Liên kết hành động với quyết định phát hành và bàn giao

Trước go/no-go, action register phải cho thấy các hành động nào là điều kiện chặn, hành động nào được phép tiếp tục với điều kiện và hành động nào là cải tiến sau phát hành. Release manager và service owner cần kiểm tra rằng không có phát hiện nghiêm trọng bị bỏ khỏi quyết định chỉ vì nó nằm trong backlog riêng.

Nếu cho phép phát hành có điều kiện, quyết định phải nêu rõ:

- Hành động còn mở và rủi ro tương ứng.
- Người chấp nhận rủi ro và phạm vi thẩm quyền.
- Owner thực hiện, thời hạn và mốc trung gian.
- Biện pháp giảm thiểu và cách xác nhận nó còn hiệu lực.
- Phạm vi phát hành được phép, ngưỡng dừng và điều kiện rollback.
- Ngày hoặc sự kiện kích hoạt đánh giá lại.

Khi bàn giao, bên nhận cần tiếp nhận danh sách hành động còn mở, hiểu mức độ ưu tiên, biết owner và đường escalation. Các mục liên quan đến trực, cảnh báo, runbook, backup/restore và năng lực phải được phản ánh trong tài liệu vận hành. Không chuyển trách nhiệm một cách ngầm định; người nhận cần xác nhận đã hiểu và đồng ý với phần việc thuộc phạm vi của mình.

Sau bàn giao, service owner tiếp tục theo dõi cho đến khi hành động được xác minh hoặc rủi ro được xem xét lại đúng hạn. Nếu một hành động đã đóng nhưng sự cố tương tự tái diễn, cần mở lại hoặc tạo finding mới có liên kết, kiểm tra giả định ban đầu và đánh giá vì sao kiểm soát không ngăn được vấn đề.

## Những sai lầm thường gặp

- **Giao việc cho cả nhóm mà không có cá nhân owner:** không ai chịu trách nhiệm theo dõi đến cùng. Chỉ định một người sở hữu, ghi các bên phối hợp riêng.
- **Mô tả hành động quá chung:** không thể xác định thế nào là hoàn tất. Viết kết quả cụ thể và tiêu chí chấp nhận có thể kiểm tra.
- **Đặt hạn tùy tiện:** thời hạn không tính đến duyệt thay đổi, kiểm thử, phụ thuộc và xác minh. Lập kế hoạch từ toàn bộ chu trình và rủi ro.
- **Chờ quá hạn mới escalation:** thời gian phơi nhiễm kéo dài và không có cơ hội điều chỉnh nguồn lực sớm. Báo ngay khi có nguy cơ trễ hoặc rủi ro tăng.
- **Đóng ticket khi thay đổi vừa được triển khai:** không chứng minh kiểm soát hoạt động. Yêu cầu bằng chứng và xác minh hiệu lực.
- **Dùng chấp nhận rủi ro để thay cho khắc phục:** ngoại lệ không có thời hạn dễ trở thành vĩnh viễn. Ghi người phê duyệt, điều kiện, biện pháp giảm thiểu và ngày xem xét lại.
- **Không liên kết với phát hành và bàn giao:** nhóm vận hành không biết rủi ro còn lại hoặc điều kiện dừng. Đưa action register vào quyết định go/no-go và xác nhận tiếp nhận.
- **Chỉ báo cáo số lượng mục đã đóng:** che khuất các mục rủi ro cao, quá hạn hoặc tái diễn. Theo dõi chất lượng bằng chứng và hiệu lực kiểm soát.

Quản lý hành động khắc phục tốt biến phát hiện thành thay đổi có thể kiểm chứng: một người chịu trách nhiệm, một thời hạn có cơ sở, biện pháp giảm thiểu khi cần và bằng chứng xác nhận kết quả. Khi action register được duy trì xuyên suốt ORR, phát hành và bàn giao, các khoảng trống vận hành có thể được theo dõi đến khi rủi ro thực sự được xử lý hoặc được chấp nhận đúng thẩm quyền.
