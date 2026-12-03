# Quy trình thay đổi policy

Quy trình thay đổi policy (chính sách) là cơ chế có kiểm soát để đề xuất, đánh giá, phê duyệt, ban hành, triển khai và theo dõi những thay đổi đối với chính sách an toàn thông tin của doanh nghiệp. Quy trình bảo đảm mỗi thay đổi có căn cứ, đúng thẩm quyền, phù hợp với mục tiêu và khẩu vị rủi ro, đồng thời được truyền đạt đến đúng đối tượng và có bằng chứng để kiểm tra.

Chính sách an toàn thông tin định hướng cách doanh nghiệp bảo vệ thông tin, phân định trách nhiệm và quản trị rủi ro. Khi chính sách lỗi thời, không còn phù hợp với công nghệ, quy trình, nghĩa vụ hoặc mô hình kinh doanh, tổ chức cần cập nhật. Tuy nhiên, thay đổi một câu trong tài liệu có thể kéo theo việc sửa tiêu chuẩn, quy trình, cấu hình, hợp đồng, đào tạo và cách kiểm tra tuân thủ. Vì vậy, thay đổi policy cần được quản trị như một thay đổi có tác động đến tổ chức.

Trong module **SECURITY_GOVERNANCE_RISK**, quy trình này giúp chính sách tiếp tục hỗ trợ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại. Một thay đổi tốt phải làm rõ lý do, phạm vi, người chịu trách nhiệm, quyết định cần phê duyệt, thời điểm có hiệu lực và cách xác minh kết quả.

## 1. Vì sao cần quy trình thay đổi policy?

Chính sách có thể mất tính phù hợp khi doanh nghiệp thay đổi. Một yêu cầu từng hợp lý có thể trở nên thiếu hoặc không khả thi khi tổ chức triển khai nền tảng mới, mở rộng dịch vụ, thay nhà cung cấp, thay đổi cách xử lý dữ liệu hoặc phát hiện rủi ro mới. Nếu các đơn vị tự sửa tài liệu theo cách riêng, doanh nghiệp có thể xuất hiện nhiều phiên bản mâu thuẫn, yêu cầu không nhất quán và khoảng trống trách nhiệm.

Quy trình thay đổi policy giúp:

- **Duy trì tính phù hợp:** cập nhật chính sách theo mục tiêu, rủi ro, công nghệ, nghĩa vụ và cách vận hành hiện tại.
- **Kiểm soát tác động:** nhận diện các tiêu chuẩn, quy trình, hệ thống, hợp đồng và vai trò bị ảnh hưởng trước khi thay đổi có hiệu lực.
- **Bảo đảm đúng thẩm quyền:** phân biệt người đề xuất, người rà soát, người phê duyệt và người triển khai.
- **Giảm gián đoạn:** lập kế hoạch chuyển tiếp, đào tạo, hỗ trợ và xử lý các hệ thống chưa thể đáp ứng ngay.
- **Giữ tính nhất quán:** quản lý phiên bản, ngày hiệu lực, tài liệu liên quan và việc thu hồi bản cũ.
- **Tạo bằng chứng:** lưu căn cứ, ý kiến tham vấn, quyết định, truyền thông và kết quả triển khai.
- **Đo lường hiệu quả:** xác minh thay đổi có cải thiện kiểm soát hoặc giảm rủi ro như dự kiến hay không.

Quy trình không nhằm tạo thêm thủ tục cho mọi chỉnh sửa nhỏ. Mức độ rà soát và phê duyệt cần tương xứng với loại thay đổi, phạm vi ảnh hưởng và rủi ro. Sửa lỗi chính tả không cần quy trình như thay đổi nguyên tắc chấp nhận rủi ro hoặc nghĩa vụ bảo vệ dữ liệu.

## 2. Phân biệt thay đổi policy với thay đổi tiêu chuẩn, quy trình và thay đổi kỹ thuật

Trước khi mở yêu cầu, cần xác định chính xác đối tượng cần thay đổi. Một vấn đề có thể được xử lý ở nhiều lớp tài liệu khác nhau.

| Loại thay đổi | Đối tượng thay đổi | Ví dụ |
|---|---|---|
| Thay đổi policy | Cam kết, nguyên tắc, phạm vi, trách nhiệm hoặc thẩm quyền cấp tổ chức | Bổ sung nguyên tắc quản trị rủi ro từ nhà cung cấp vào chính sách an toàn thông tin |
| Thay đổi standard | Yêu cầu tối thiểu, tiêu chí kỹ thuật hoặc điều kiện bắt buộc | Cập nhật yêu cầu xác thực cho tài khoản đặc quyền |
| Thay đổi procedure | Trình tự công việc, vai trò, điểm kiểm soát hoặc hồ sơ | Bổ sung bước xác nhận chủ sở hữu trước khi cấp quyền |
| Thay đổi guideline/work instruction | Cách làm khuyến nghị hoặc hướng dẫn thao tác | Bổ sung hướng dẫn cấu hình xác thực mạnh trên nền tảng mới |
| Thay đổi kỹ thuật/vận hành | Cấu hình, ứng dụng, hạ tầng, quyền hoặc quy trình vận hành | Bật xác thực đa yếu tố trên hệ thống định danh |

Một thay đổi kỹ thuật có thể cần sửa policy nếu nó làm thay đổi nguyên tắc hoặc trách nhiệm. Ngược lại, nếu policy đã quy định đủ rõ và chỉ cần cập nhật một cấu hình, có thể không cần sửa policy. Quyết định phải dựa trên khoảng trống thực tế và thẩm quyền của tài liệu, không chỉ dựa trên tên gọi.

## 3. Các sự kiện kích hoạt thay đổi policy

Yêu cầu thay đổi có thể đến từ nhiều nguồn. Doanh nghiệp nên quy định cách tiếp nhận và đánh giá các trigger sau:

- **Thay đổi chiến lược hoặc mô hình kinh doanh:** mở thị trường, ra mắt dịch vụ mới, sáp nhập, tái cấu trúc hoặc thay đổi mức độ phụ thuộc công nghệ.
- **Thay đổi pháp lý và hợp đồng:** xuất hiện nghĩa vụ mới, điều khoản khách hàng thay đổi hoặc cam kết hiện tại không còn đáp ứng.
- **Thay đổi công nghệ:** triển khai đám mây, AI, thiết bị mới, kiến trúc định danh, phương thức lưu trữ hoặc kênh truy cập mới.
- **Thay đổi bối cảnh rủi ro:** mối đe dọa, kỹ thuật tấn công, lỗ hổng hoặc mức phơi nhiễm của tài sản thay đổi đáng kể.
- **Sự cố an toàn thông tin:** điều tra cho thấy chính sách thiếu yêu cầu, trách nhiệm không rõ hoặc cơ chế phê duyệt không hiệu quả.
- **Phát hiện kiểm toán/đánh giá:** phát hiện chính sách lỗi thời, mâu thuẫn, không được triển khai hoặc không có bằng chứng.
- **Đo lường tuân thủ:** nhiều đơn vị gặp cùng một sai lệch, ngoại lệ lặp lại hoặc yêu cầu không thể đo lường.
- **Phản hồi từ người thực hiện:** yêu cầu mơ hồ, khó áp dụng, trùng lặp hoặc gây cản trở không cần thiết cho công việc.
- **Rà soát định kỳ:** đến chu kỳ xem xét đã quy định, kể cả khi chưa có sự kiện cụ thể.

Một trigger không đồng nghĩa phải sửa policy ngay. Đầu mối tiếp nhận cần đánh giá xem vấn đề có thể giải quyết bằng đào tạo, quy trình, tiêu chuẩn, công cụ hoặc kiểm soát vận hành hay thực sự cần thay đổi chính sách.

## 4. Phân loại và ưu tiên yêu cầu thay đổi

Phân loại giúp xác định mức độ phân tích, người cần tham vấn, thẩm quyền phê duyệt và thời gian xử lý. Có thể sử dụng ba chiều phân loại.

### 4.1. Theo bản chất thay đổi

| Loại | Mô tả | Cách xử lý thường gặp |
|---|---|---|
| Hành chính | Sửa lỗi chính tả, định dạng, liên kết hoặc thông tin liên hệ mà không đổi nghĩa | Rà soát nhanh theo quy định quản lý tài liệu |
| Làm rõ | Viết lại câu hoặc định nghĩa để giảm mơ hồ, không thay đổi ý định quản trị | Chủ sở hữu chính sách xác nhận không đổi nghĩa; lưu lịch sử |
| Nội dung | Thay đổi nguyên tắc, yêu cầu, phạm vi, trách nhiệm hoặc thẩm quyền | Đánh giá tác động và phê duyệt theo cấp của policy |
| Khẩn cấp | Cần cập nhật nhanh để xử lý rủi ro đang diễn biến hoặc nghĩa vụ có thời hạn ngắn | Dùng quy trình khẩn cấp, có phê duyệt và rà soát sau thay đổi |

### 4.2. Theo mức độ tác động

- **Thấp:** ảnh hưởng giới hạn, không thay đổi mức rủi ro, nghĩa vụ hoặc trách nhiệm đáng kể.
- **Trung bình:** ảnh hưởng một số đơn vị, hệ thống hoặc quy trình; cần cập nhật tài liệu liên quan và truyền thông có mục tiêu.
- **Cao:** thay đổi phạm vi toàn doanh nghiệp, yêu cầu trọng yếu, nghĩa vụ, khẩu vị rủi ro hoặc trách nhiệm cấp cao; cần rà soát liên chức năng và phê duyệt ở cấp có thẩm quyền tương ứng.

Mức phân loại cần dựa trên tiêu chí đã được phê duyệt. Không nên tự gắn mức thấp chỉ vì số từ thay đổi ít; một câu thay đổi về người có quyền chấp nhận rủi ro có thể tác động lớn hơn nhiều trang mô tả.

### 4.3. Theo mức khẩn cấp

Yêu cầu có thể được xếp lịch thường lệ, ưu tiên hoặc khẩn cấp. Khẩn cấp cần có lý do cụ thể như nguy cơ gây thiệt hại đang diễn biến, thay đổi nghĩa vụ có thời hạn hoặc biện pháp tạm thời không đủ kiểm soát rủi ro. Cần tránh lạm dụng nhãn khẩn cấp để bỏ qua tham vấn và kiểm tra cần thiết.

## 5. Quy trình thay đổi policy từ đầu đến cuối

Quy trình dưới đây mô tả một vòng đời đầy đủ. Tổ chức có thể điều chỉnh số bước, nhưng cần giữ các điểm kiểm soát về căn cứ, tác động, thẩm quyền, triển khai và xác minh.

```mermaid
flowchart TD
    A[Tiếp nhận trigger hoặc đề xuất] --> B[Đăng ký và phân loại yêu cầu]
    B --> C[Đánh giá nhu cầu và phạm vi]
    C --> D[Phân tích tác động và rủi ro]
    D --> E[Soạn dự thảo và phương án chuyển tiếp]
    E --> F[Tham vấn và rà soát liên chức năng]
    F --> G[Hoàn thiện và trình phê duyệt]
    G --> H{Được phê duyệt?}
    H -- Không --> I[Trả lại, sửa đổi hoặc đóng yêu cầu]
    I --> E
    H -- Có --> J[Ban hành và đặt ngày hiệu lực]
    J --> K[Truyền thông, đào tạo và triển khai]
    K --> L[Giám sát tuân thủ và hiệu quả]
    L --> M[Đánh giá sau thay đổi]
    M --> N[Cập nhật, duy trì hoặc thay thế]
```

### Bước 1. Tiếp nhận trigger hoặc đề xuất

Người đề xuất ghi nhận nguồn phát sinh, vấn đề cần giải quyết, mục tiêu bị ảnh hưởng, bằng chứng ban đầu và thời hạn mong muốn. Đề xuất có thể đến từ CISO, chủ sở hữu chính sách, đơn vị nghiệp vụ, quản trị rủi ro, pháp chế, tuân thủ, kiểm toán hoặc lãnh đạo.

Không nên bắt đầu bằng cách sửa trực tiếp bản đang có hiệu lực. Cần tạo yêu cầu thay đổi để có mã theo dõi, người chịu trách nhiệm và lịch sử quyết định.

### Bước 2. Đăng ký và phân loại yêu cầu

Đầu mối quản lý chính sách ghi nhận yêu cầu vào sổ theo dõi, kiểm tra tài liệu đang có hiệu lực và xác định loại thay đổi, mức tác động, mức khẩn cấp, chủ sở hữu và cấp phê duyệt dự kiến.

Nếu yêu cầu trùng với một thay đổi đang xử lý, có thể hợp nhất hồ sơ nhưng phải giữ được nguồn và lý do của từng đề xuất. Nếu vấn đề không cần sửa policy, ghi rõ hướng xử lý thay thế và người phê duyệt quyết định đó.

### Bước 3. Xác định nhu cầu, mục tiêu và phạm vi

Mô tả khoảng trống hiện tại và kết quả mong đợi. Xác định phần chính sách cần thay đổi, đối tượng áp dụng, đơn vị, dữ liệu, hệ thống, nhà cung cấp và quy trình bị ảnh hưởng. Làm rõ thay đổi chỉ áp dụng cho hệ thống mới hay toàn bộ tổ chức.

Đầu ra là bản mô tả yêu cầu và phạm vi đủ rõ để phân tích tác động. Nếu phạm vi chưa xác định, không nên viết điều khoản theo cách có thể vô tình mở rộng hoặc thu hẹp nghĩa vụ.

### Bước 4. Phân tích tác động và rủi ro

Đánh giá tác động đối với:

- mục tiêu kinh doanh và dịch vụ trọng yếu;
- tài sản, loại dữ liệu và luồng thông tin;
- khẩu vị rủi ro, rủi ro vốn có và rủi ro còn lại;
- yêu cầu pháp lý, hợp đồng, khách hàng và tiêu chuẩn áp dụng;
- trách nhiệm, thẩm quyền, cơ cấu và nguồn lực;
- tiêu chuẩn, quy trình, hướng dẫn, biểu mẫu và hồ sơ liên quan;
- hệ thống, công cụ, nhà cung cấp và kiểm soát kỹ thuật;
- đào tạo, truyền thông, khả năng vận hành và chi phí chuyển đổi.

Phân tích cần xác định cả rủi ro do không thay đổi và rủi ro phát sinh từ chính thay đổi. Ví dụ, siết chặt yêu cầu xác thực có thể giảm rủi ro chiếm tài khoản nhưng tạo nguy cơ gián đoạn nếu không có phương án khôi phục hoặc hỗ trợ người dùng.

### Bước 5. Soạn dự thảo và phương án chuyển tiếp

Chủ sở hữu chính sách soạn phần nội dung thay đổi, lý do, phạm vi, trách nhiệm và ngày hiệu lực dự kiến. Đồng thời, lập danh sách tài liệu cần cập nhật, nhóm chịu ảnh hưởng, hành động chuyển đổi, yêu cầu đào tạo và biện pháp tạm thời.

Nên phân biệt rõ nội dung mới, nội dung bị sửa, nội dung bị loại bỏ và lý do. Với thay đổi lớn, có thể cung cấp bản so sánh trước/sau để người rà soát nhanh chóng nhận diện tác động.

### Bước 6. Tham vấn và rà soát liên chức năng

Gửi dự thảo cho các bên có trách nhiệm hoặc bị ảnh hưởng. Tùy nội dung, có thể gồm CISO, chủ sở hữu nghiệp vụ, chủ sở hữu dữ liệu, CIO/đội công nghệ, quản trị rủi ro, pháp chế, tuân thủ, nhân sự, mua sắm, vận hành và đại diện nhà cung cấp.

Người rà soát cần đánh giá tính rõ ràng, nhất quán, khả thi, tác động chi phí, nghĩa vụ, quyền hạn, khả năng đo lường và bằng chứng. Ý kiến cần được ghi nhận, phân loại đã chấp thuận, chấp thuận một phần hoặc chưa chấp thuận, kèm lý do và người xử lý.

### Bước 7. Hoàn thiện và trình phê duyệt

Chủ sở hữu chính sách cập nhật dự thảo và chuẩn bị hồ sơ trình. Người phê duyệt cần có đủ thông tin về lý do, thay đổi, rủi ro, tác động, ý kiến còn khác biệt, nguồn lực, ngày hiệu lực và phương án triển khai.

Nếu thay đổi vượt thẩm quyền của chủ sở hữu hoặc có ảnh hưởng đến khẩu vị rủi ro, nghĩa vụ hay chiến lược, phải trình cấp cao hơn theo quy chế. Không coi việc một nhóm chuyên môn đồng ý là phê duyệt chính thức nếu nhóm đó không có thẩm quyền.

### Bước 8. Ban hành và đặt ngày hiệu lực

Sau khi được phê duyệt, tài liệu được gán phiên bản, ngày phê duyệt, ngày hiệu lực, người phê duyệt và nơi lưu bản chính thức. Cần xác định phiên bản cũ hết hiệu lực khi nào, tài liệu nào thay thế và thời gian chuyển tiếp nếu có.

Ngày phê duyệt và ngày hiệu lực có thể khác nhau. Khoảng thời gian giữa hai ngày cần đủ để cập nhật hệ thống, hướng dẫn và đào tạo, nhưng không được làm chậm nghĩa vụ phải thực hiện ngay. Nếu có yêu cầu khẩn cấp, cần ghi rõ cơ chế áp dụng tạm thời và ngày rà soát.

### Bước 9. Truyền thông, đào tạo và triển khai

Thông báo thay đổi cho đúng đối tượng, giải thích điều gì thay đổi, vì sao, từ khi nào, ai chịu trách nhiệm và nhân viên cần làm gì. Nhóm phải thực hiện kiểm soát có thể cần đào tạo chuyên sâu hoặc hướng dẫn thao tác. Chủ sở hữu hệ thống cần lập kế hoạch đưa yêu cầu vào cấu hình và quy trình.

Việc truyền thông cần có cách xác nhận phù hợp với mức độ quan trọng. Với yêu cầu trọng yếu, có thể cần xác nhận đã đọc và hiểu, kiểm tra kiến thức hoặc xác minh hành vi thực tế. Chỉ gửi email không chứng minh người nhận đã hiểu và áp dụng.

### Bước 10. Giám sát và đánh giá sau thay đổi

Theo dõi mức độ triển khai, sai lệch, ngoại lệ, sự cố, phản hồi và hiệu lực kiểm soát. So sánh kết quả với mục tiêu ban đầu để xác định thay đổi có giảm rủi ro hoặc cải thiện quản trị hay không.

Nếu phát hiện tác động ngoài dự kiến, yêu cầu khó thực hiện hoặc kiểm soát không hoạt động, chủ sở hữu chính sách cần đánh giá việc sửa tiếp, điều chỉnh tiêu chuẩn/quy trình hoặc quay lại phương án trước nếu phù hợp và được phê duyệt.

## 6. Phân tích tác động: nội dung cần kiểm tra

Phân tích tác động là điểm kiểm soát quan trọng trước khi phê duyệt. Một bảng đánh giá có thể sử dụng các câu hỏi sau:

| Chiều đánh giá | Câu hỏi cần trả lời | Bằng chứng hoặc đầu vào |
|---|---|---|
| Mục tiêu và chiến lược | Thay đổi hỗ trợ mục tiêu nào? Có làm thay đổi mức rủi ro được chấp nhận không? | Chiến lược, khẩu vị rủi ro, biên bản quản trị |
| Phạm vi | Những đơn vị, dữ liệu, dịch vụ, hệ thống và bên thứ ba nào bị ảnh hưởng? | Danh mục tài sản, sơ đồ dịch vụ, hợp đồng |
| Rủi ro | Rủi ro nào giảm, tăng hoặc phát sinh? Rủi ro còn lại là gì? | Đánh giá rủi ro trước/sau, kịch bản và kiểm soát |
| Nghĩa vụ | Có yêu cầu pháp lý, hợp đồng hoặc khách hàng nào cần cập nhật không? | Ma trận nghĩa vụ, tư vấn pháp chế, điều khoản |
| Tài liệu liên quan | Tiêu chuẩn, quy trình, hướng dẫn hoặc biểu mẫu nào cần sửa? | Danh mục tài liệu và ma trận truy vết |
| Vai trò và thẩm quyền | Ai sở hữu, ai thực hiện, ai phê duyệt và ai giám sát? | RACI, mô tả vai trò, ma trận thẩm quyền |
| Công nghệ và vận hành | Có cần thay đổi cấu hình, công cụ, tích hợp hoặc quy trình vận hành không? | Kiến trúc, đánh giá kỹ thuật, kế hoạch thay đổi |
| Nguồn lực và chi phí | Cần ngân sách, nhân lực, thời gian và năng lực nào? | Ước tính chi phí, kế hoạch nguồn lực |
| Con người và truyền thông | Nhóm nào cần biết, học hoặc thay đổi hành vi? | Ma trận đối tượng, kế hoạch đào tạo |
| Chuyển tiếp | Có hệ thống chưa thể đáp ứng ngay? Cần kiểm soát tạm thời nào? | Kế hoạch chuyển đổi, ngoại lệ, biện pháp bù đắp |
| Đo lường | Làm thế nào biết thay đổi đã được triển khai và có hiệu quả? | KPI/KRI/KCI, tiêu chí tuân thủ, kế hoạch kiểm tra |

Phân tích nên ghi rõ giả định và điểm chưa biết. Nếu thiếu thông tin có thể ảnh hưởng quyết định, cần yêu cầu bổ sung hoặc đưa ra điều kiện phê duyệt có thời hạn.

## 7. Thẩm quyền phê duyệt và trách nhiệm

Thẩm quyền cần được xác định trong quy chế quản trị tài liệu và ma trận thẩm quyền của doanh nghiệp. Không có một cấp phê duyệt duy nhất phù hợp cho mọi loại chính sách.

| Vai trò | Trách nhiệm trong thay đổi policy |
|---|---|
| Người đề xuất | Nêu trigger, vấn đề, mục tiêu, bằng chứng và nhu cầu thay đổi |
| Chủ sở hữu chính sách | Điều phối yêu cầu, soạn dự thảo, đánh giá tác động, tổng hợp ý kiến và duy trì tài liệu |
| CISO | Tư vấn rủi ro an toàn thông tin, tính nhất quán, kiểm soát và tác động đến chương trình |
| Chủ sở hữu nghiệp vụ/dữ liệu/hệ thống | Xác nhận phạm vi, tác động, khả năng thực hiện và nguồn lực liên quan |
| Quản trị rủi ro | Kiểm tra phương pháp đánh giá, khẩu vị, ngưỡng và rủi ro còn lại |
| Pháp chế và tuân thủ | Rà soát nghĩa vụ, hợp đồng và yêu cầu có tính bắt buộc |
| Nhân sự và truyền thông | Hỗ trợ thay đổi vai trò, đào tạo, truyền thông và xác nhận nhận thức |
| Cấp phê duyệt | Quyết định ban hành, điều kiện, nguồn lực hoặc ngoại lệ trong thẩm quyền |
| Đầu mối quản lý tài liệu | Quản lý phiên bản, kho chính thức, phân phối và lưu trữ |
| Kiểm toán nội bộ | Đánh giá độc lập cơ chế quản lý thay đổi và bằng chứng khi được giao |

### 7.1. Ma trận RACI tham khảo

RACI giúp phân biệt người thực hiện (R), người chịu trách nhiệm cuối cùng (A), người được tham vấn (C) và người được thông báo (I). Bảng sau là ví dụ để tổ chức điều chỉnh:

| Hoạt động | Người đề xuất | Chủ sở hữu policy | CISO/chức năng GRC | Pháp chế/tuân thủ | Chủ sở hữu nghiệp vụ | Cấp phê duyệt |
|---|---|---|---|---|---|---|
| Đăng ký yêu cầu | R | A | C | I | C | I |
| Phân loại và xác định phạm vi | C | A/R | C | C | C | I |
| Phân tích rủi ro và tác động | C | A | R | C | R | I |
| Soạn dự thảo | C | A/R | C | C | C | I |
| Rà soát nghĩa vụ | I | C | C | A/R | C | I |
| Phê duyệt policy | I | R | C | C | C | A |
| Ban hành và quản lý phiên bản | I | A | C | I | I | I |
| Truyền thông và triển khai | I | A | R | C | R | I |
| Đo lường và rà soát sau thay đổi | I | A | R | C | R | I |

Với mỗi hoạt động, cần xác định một vai trò A phù hợp. Cấp phê duyệt trong bảng chỉ là vai trò có thẩm quyền theo quy chế; một số thay đổi có thể do ban điều hành phê duyệt, trong khi chính sách cấp doanh nghiệp hoặc thay đổi khẩu vị rủi ro có thể cần hội đồng quản trị hoặc ủy ban được ủy quyền.

## 8. Quản lý phiên bản và ngày hiệu lực

Mỗi phiên bản chính sách cần có định danh và thông tin đủ để xác định trạng thái có hiệu lực. Thông tin thường gồm:

- mã và tên chính sách;
- số phiên bản;
- chủ sở hữu;
- người soạn, người rà soát và người phê duyệt;
- ngày phê duyệt và ngày hiệu lực;
- phạm vi áp dụng;
- tóm tắt thay đổi;
- phiên bản hoặc tài liệu bị thay thế;
- ngày rà soát tiếp theo;
- liên kết đến tiêu chuẩn, quy trình và hướng dẫn liên quan.

Quy tắc đánh số phiên bản cần nhất quán. Ví dụ, doanh nghiệp có thể dùng phiên bản chính khi thay đổi đáng kể về nguyên tắc hoặc phạm vi, và phiên bản phụ khi cập nhật nội dung ít ảnh hưởng hơn. Quy tắc cụ thể do tổ chức quy định; không nên tự suy ra mức độ thay đổi chỉ từ số phiên bản.

Kho tài liệu cần phân biệt bản nháp, bản đang rà soát, bản được phê duyệt, bản có hiệu lực và bản đã thay thế. Chỉ bản chính thức được công bố tại kho được kiểm soát mới được dùng làm căn cứ tuân thủ. Bản cũ cần được lưu để truy vết nhưng đánh dấu rõ đã hết hiệu lực, tránh việc người dùng tiếp tục áp dụng nhầm.

Ngày phê duyệt xác nhận cấp có thẩm quyền đã đồng ý nội dung; ngày hiệu lực xác định từ thời điểm đối tượng phải áp dụng. Nếu có thời gian chuyển tiếp, cần ghi rõ phần yêu cầu nào áp dụng ngay, phần nào áp dụng sau và cách kiểm soát rủi ro trong thời gian chuyển tiếp.

## 9. Truyền thông, đào tạo và quản lý chuyển tiếp

Một thay đổi policy chỉ tạo giá trị khi người chịu ảnh hưởng biết và có khả năng thực hiện. Kế hoạch truyền thông cần phân nhóm đối tượng:

- **Lãnh đạo:** cần hiểu mục tiêu, rủi ro, trách nhiệm và quyết định đã phê duyệt.
- **Quản lý đơn vị:** cần biết phạm vi, yêu cầu mới, nguồn lực và cách theo dõi tuân thủ.
- **Nhân viên:** cần hiểu hành vi hoặc trách nhiệm thay đổi, nơi tìm hướng dẫn và cách hỏi khi gặp vướng mắc.
- **Đội kỹ thuật/vận hành:** cần biết tiêu chuẩn, cấu hình, quy trình, thời hạn và bằng chứng cần lưu.
- **Nhà cung cấp/đối tác:** cần được thông báo hoặc cập nhật hợp đồng nếu thay đổi ảnh hưởng đến nghĩa vụ của họ.

Mức truyền thông và đào tạo phải tương xứng với thay đổi. Với một điều chỉnh hành chính, thông báo cập nhật có thể đủ. Với thay đổi cách cấp quyền, xử lý dữ liệu hoặc báo cáo sự cố, cần hướng dẫn, đào tạo theo vai trò và kiểm tra khả năng thực hiện.

### 9.1. Kế hoạch chuyển tiếp

Kế hoạch chuyển tiếp nên nêu:

1. Nhóm và hệ thống cần chuyển đổi.
2. Yêu cầu mới và thời hạn đáp ứng.
3. Công việc, chủ sở hữu và nguồn lực.
4. Phụ thuộc kỹ thuật, hợp đồng và nhà cung cấp.
5. Biện pháp bù đắp trong thời gian chưa đáp ứng.
6. Tiêu chí hoàn thành và bằng chứng.
7. Cách xử lý hệ thống cũ hoặc trường hợp không thể chuyển đổi.
8. Cơ chế escalation nếu tiến độ hoặc mức rủi ro vượt giới hạn.

Không nên để thời gian chuyển tiếp trở thành ngoại lệ không có ngày kết thúc. Nếu một hệ thống chưa thể đáp ứng, cần hồ sơ ngoại lệ riêng với đánh giá rủi ro, người phê duyệt, biện pháp bù đắp và ngày xem xét lại.

## 10. Ngoại lệ, thay đổi khẩn cấp và quay lui

### 10.1. Quản lý ngoại lệ

Trong giai đoạn chuyển đổi, một số đơn vị có thể chưa đáp ứng ngay yêu cầu mới. Ngoại lệ cần xác định chính sách và điều khoản liên quan, phạm vi, lý do, kịch bản rủi ro, biện pháp bù đắp, chủ sở hữu, người phê duyệt và ngày hết hạn.

Ngoại lệ phải được phê duyệt theo thẩm quyền và không được dùng để miễn trừ nghĩa vụ pháp lý hoặc hợp đồng bắt buộc. Ngoại lệ hết hạn cần được đóng, gia hạn có căn cứ hoặc chuyển sang phương án xử lý khác.

### 10.2. Thay đổi khẩn cấp

Thay đổi khẩn cấp có thể cần thiết khi một lỗ hổng hoặc sự cố đang diễn biến, có nguy cơ gây thiệt hại lớn hoặc tổ chức phải đáp ứng một nghĩa vụ trong thời gian rất ngắn. Quy trình khẩn cấp có thể rút ngắn thời gian tham vấn nhưng vẫn cần:

- lý do và tiêu chí kích hoạt khẩn cấp;
- người có thẩm quyền phê duyệt tạm thời;
- phạm vi và nội dung áp dụng ngay;
- biện pháp giảm thiểu rủi ro phát sinh;
- kênh thông báo cho các bên bị ảnh hưởng;
- hồ sơ quyết định và bằng chứng triển khai;
- thời hạn rà soát lại và hoàn thiện phê duyệt chính thức.

Không nên dùng quy trình khẩn cấp để bỏ qua trách nhiệm hoặc duy trì thay đổi tạm thời vô thời hạn. Sau khi tình huống ổn định, cần đánh giá lại tính phù hợp, tham vấn đầy đủ và phê duyệt theo quy trình chính thức.

### 10.3. Quay lui hoặc điều chỉnh

Nếu thay đổi gây tác động ngoài dự kiến, tổ chức cần có phương án điều chỉnh hoặc quay lui khi khả thi. Quay lui chính sách không đơn giản là khôi phục file cũ; cần xem xét các thay đổi kỹ thuật, quy trình, hợp đồng và hành vi đã triển khai theo phiên bản mới.

Phương án quay lui cần được đánh giá rủi ro, phê duyệt, thông báo và lưu bằng chứng. Nếu không thể quay lại phiên bản cũ, có thể cần một bản sửa đổi tiếp theo hoặc biện pháp tạm thời để kiểm soát rủi ro.

## 11. Hồ sơ và bằng chứng cần lưu

Hồ sơ thay đổi policy cần cho phép người khác tái dựng lý do, quá trình và kết quả. Các bằng chứng thường gồm:

- yêu cầu thay đổi, mã theo dõi, nguồn trigger và người đề xuất;
- phân loại thay đổi, phạm vi và mức độ ưu tiên;
- đánh giá tác động, rủi ro trước/sau và các giả định;
- dự thảo, bản so sánh trước/sau và lịch sử chỉnh sửa;
- ý kiến tham vấn, phản hồi và cách xử lý bất đồng;
- biên bản rà soát pháp lý, tuân thủ và kỹ thuật;
- quyết định phê duyệt, điều kiện, người phê duyệt và ngày hiệu lực;
- phiên bản chính thức, lịch sử thay đổi và tài liệu bị thay thế;
- kế hoạch truyền thông, đào tạo, chuyển tiếp và bằng chứng hoàn thành;
- hồ sơ ngoại lệ, biện pháp bù đắp và ngày rà soát;
- kết quả đo lường tuân thủ, phát hiện và hành động khắc phục sau thay đổi.

Hồ sơ cần có chủ sở hữu, thời điểm, phiên bản và quyền truy cập phù hợp. Bằng chứng nên được tạo trong quá trình thực hiện thay vì tổng hợp lại khi có yêu cầu kiểm toán. Thông tin nhạy cảm trong hồ sơ phải được bảo vệ theo chính sách phân loại và lưu giữ của doanh nghiệp.

### 11.1. Mẫu yêu cầu thay đổi policy

```text
Mã yêu cầu:
Tên policy / phiên bản hiện hành:
Người đề xuất / đơn vị:
Ngày đề xuất:
Nguồn trigger:
Vấn đề hoặc khoảng trống cần xử lý:
Mục tiêu thay đổi:
Phạm vi và đối tượng bị ảnh hưởng:
Loại thay đổi / mức tác động / mức khẩn cấp:
Điều khoản hiện tại:
Nội dung đề xuất:
Lý do và căn cứ:
Rủi ro nếu không thay đổi:
Rủi ro phát sinh từ thay đổi:
Tài liệu, hệ thống và hợp đồng liên quan:
Nguồn lực và chi phí dự kiến:
Các bên cần tham vấn:
Ngày hiệu lực đề xuất:
Kế hoạch truyền thông và chuyển tiếp:
Chủ sở hữu / người rà soát / cấp phê duyệt:
Tiêu chí đo lường sau thay đổi:
Tài liệu và bằng chứng đính kèm:
```

Mẫu này là khung tham khảo. Tổ chức có thể triển khai bằng hệ thống quản lý tài liệu hoặc công cụ workflow, miễn là lưu được lịch sử và các trường thông tin cần thiết.

## 12. Đo lường hiệu quả của quy trình thay đổi policy

Không nên đánh giá quy trình chỉ bằng số lượng chính sách được cập nhật. Cần xem thay đổi có được xử lý đúng hạn, đúng thẩm quyền, triển khai đến đúng đối tượng và cải thiện kết quả quản trị hay không.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Thời gian xử lý yêu cầu | Thời gian từ khi đăng ký đến khi có quyết định hoặc ban hành | Phân đoạn theo mức độ tác động và khẩn cấp |
| Tỷ lệ yêu cầu có đánh giá tác động | Mức độ tuân thủ bước phân tích trước phê duyệt | Xem xét các thay đổi được xử lý khẩn cấp hoặc rút gọn |
| Tỷ lệ phê duyệt đúng thẩm quyền | Mức độ tuân thủ ma trận phê duyệt | Kiểm tra hồ sơ và quyền của người phê duyệt |
| Tỷ lệ tài liệu liên quan được cập nhật | Mức độ đồng bộ giữa policy, standard, procedure và biểu mẫu | Đối chiếu ma trận truy vết |
| Tỷ lệ đối tượng được truyền thông/đào tạo | Mức độ tiếp cận của nhóm chịu ảnh hưởng | Kết hợp với kiểm tra hiểu biết và áp dụng |
| Tỷ lệ ngoại lệ quá hạn | Mức độ tồn đọng do chuyển đổi hoặc thiếu năng lực | Kích hoạt escalation và kế hoạch xử lý |
| Tỷ lệ hành động chuyển tiếp hoàn thành đúng hạn | Khả năng triển khai yêu cầu mới | Theo dõi theo đơn vị và hệ thống trọng yếu |
| Số sai lệch tái diễn | Chất lượng của thay đổi và nguyên nhân gốc | Xem xét chính sách có rõ, khả thi và phù hợp không |
| Kết quả rủi ro sau thay đổi | Mức giảm rủi ro hoặc thay đổi mức phơi nhiễm | So sánh với mục tiêu và giả định ban đầu |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu, tần suất và ngưỡng hành động. Thời gian xử lý ngắn không đồng nghĩa với chất lượng cao nếu bỏ qua đánh giá tác động. Tỷ lệ đào tạo cao không chứng minh chính sách được tuân thủ. Cần kết hợp chỉ số quy trình với bằng chứng vận hành và kết quả rủi ro.

## 13. Ví dụ: thay đổi chính sách xác thực và truy cập

Một doanh nghiệp cung cấp dịch vụ số nhận thấy tài khoản đặc quyền trên một số hệ thống chưa được bảo vệ nhất quán. Một sự cố chiếm tài khoản quản trị tại một nhà cung cấp khác trong ngành khiến lãnh đạo yêu cầu rà soát chính sách xác thực.

**Tiếp nhận yêu cầu:** CISO đề xuất thay đổi chính sách kiểm soát truy cập để quy định rõ yêu cầu xác thực mạnh đối với tài khoản đặc quyền và truy cập từ xa vào hệ thống trọng yếu. Yêu cầu được đăng ký, phân loại là thay đổi nội dung có tác động cao.

**Đánh giá tác động:** nhóm rà soát xác định hệ thống thuộc phạm vi, tài khoản quản trị, người dùng từ xa, nền tảng định danh và nhà cung cấp hỗ trợ. Đánh giá cho thấy thay đổi có thể giảm nguy cơ chiếm tài khoản nhưng một số hệ thống cũ chưa hỗ trợ cơ chế mới; cần đánh giá chi phí nâng cấp, khả năng tích hợp, phương án khôi phục và tác động đến hoạt động hỗ trợ.

**Soạn và tham vấn:** chủ sở hữu policy soạn yêu cầu ở cấp nguyên tắc; tiêu chuẩn xác thực được cập nhật với tiêu chí cụ thể; quy trình cấp và rà soát quyền được điều chỉnh. CIO, chủ sở hữu hệ thống, pháp chế, quản trị rủi ro và đại diện nghiệp vụ rà soát. Các hệ thống cũ được lập danh sách chuyển tiếp.

**Phê duyệt:** CISO trình hồ sơ nêu rủi ro, phương án, nguồn lực, ngoại lệ dự kiến và ngày hiệu lực. Cấp có thẩm quyền phê duyệt chính sách và kế hoạch triển khai. Rủi ro của hệ thống chưa thể đáp ứng được chuyển thành ngoại lệ riêng, có biện pháp bù đắp và ngày hết hạn.

**Ban hành và triển khai:** phiên bản mới được công bố tại kho chính thức; phiên bản cũ được đánh dấu hết hiệu lực. Nhóm công nghệ cập nhật cấu hình, chủ sở hữu hệ thống rà soát tài khoản, nhân viên và nhà cung cấp được thông báo hoặc đào tạo theo vai trò.

**Đo lường sau thay đổi:** doanh nghiệp theo dõi tỷ lệ tài khoản đặc quyền có xác thực mạnh, số ngoại lệ còn hiệu lực, tỷ lệ hệ thống hoàn thành chuyển đổi và các sự cố liên quan. Nếu một hệ thống không đạt đúng hạn hoặc kiểm soát gây gián đoạn ngoài dự kiến, chủ sở hữu phải báo cáo và đề xuất điều chỉnh.

Ví dụ cho thấy thay đổi policy không chỉ là sửa văn bản. Nó cần liên kết chính sách, tiêu chuẩn, quy trình, công nghệ, trách nhiệm, ngoại lệ và cách đo lường kết quả.

## 14. Những sai lầm thường gặp

- **Sửa trực tiếp bản đang có hiệu lực:** không có yêu cầu, lịch sử hoặc dấu vết phê duyệt. Cần tạo hồ sơ thay đổi và quản lý bản nháp riêng.
- **Chỉ xem xét câu chữ:** bỏ qua tác động đến tiêu chuẩn, quy trình, hệ thống, hợp đồng và đào tạo. Cần có phân tích tác động liên chức năng.
- **Không xác định đúng cấp tài liệu:** đưa chi tiết kỹ thuật vào policy hoặc cố sửa policy để giải quyết vấn đề vận hành. Cần chọn đúng đối tượng thay đổi.
- **Tham vấn hình thức:** gửi dự thảo nhưng không ghi nhận ý kiến hoặc không giải quyết bất đồng. Cần có thời hạn, đầu mối và kết quả rà soát rõ ràng.
- **Phê duyệt sai thẩm quyền:** người soạn hoặc nhóm chuyên môn tự phê duyệt thay đổi vượt quyền. Cần đối chiếu ma trận thẩm quyền.
- **Không có ngày hiệu lực rõ:** các đơn vị không biết khi nào phải áp dụng. Cần phân biệt ngày phê duyệt, ngày hiệu lực và thời gian chuyển tiếp.
- **Ban hành mà không triển khai:** người dùng không biết yêu cầu mới hoặc hệ thống chưa được cập nhật. Cần kế hoạch truyền thông, đào tạo và kiểm tra.
- **Ngoại lệ không có thời hạn:** hệ thống chưa đáp ứng tiếp tục tồn tại mà không được xem xét. Cần chủ sở hữu, biện pháp bù đắp và ngày hết hạn.
- **Quên thu hồi phiên bản cũ:** nhiều bản cùng được lưu hành và áp dụng không nhất quán. Cần một kho chính thức và trạng thái tài liệu rõ ràng.
- **Không đánh giá sau thay đổi:** không biết thay đổi có cải thiện rủi ro hay tạo vấn đề mới. Cần chỉ số và mốc rà soát sau ban hành.

## 15. Câu hỏi kiểm tra trước khi đóng yêu cầu thay đổi

Trước khi đánh dấu một yêu cầu thay đổi policy hoàn tất, chủ sở hữu có thể kiểm tra:

1. Trigger, lý do và mục tiêu thay đổi đã được ghi nhận chưa?
2. Đối tượng, phạm vi và mức tác động đã được xác định chưa?
3. Rủi ro nếu không thay đổi và rủi ro phát sinh từ thay đổi đã được đánh giá chưa?
4. Các nghĩa vụ, tiêu chuẩn, quy trình, hệ thống và hợp đồng liên quan đã được xem xét chưa?
5. Các bên liên quan đã được tham vấn và ý kiến đã được xử lý chưa?
6. Người phê duyệt có đúng thẩm quyền và quyết định đã được lưu chưa?
7. Phiên bản, ngày hiệu lực và tài liệu bị thay thế đã được quản lý chưa?
8. Kế hoạch truyền thông, đào tạo và chuyển tiếp đã được thực hiện chưa?
9. Ngoại lệ còn lại có chủ sở hữu, biện pháp bù đắp và thời hạn không?
10. Có bằng chứng triển khai, chỉ số theo dõi và lịch đánh giá sau thay đổi không?

Nếu còn điều kiện chưa hoàn thành, cần ghi trạng thái, chủ sở hữu và thời hạn. Không nên đóng yêu cầu chỉ vì tài liệu đã được phê duyệt nếu các hành động triển khai quan trọng vẫn chưa được thực hiện.

## Kết luận

Quy trình thay đổi policy giúp doanh nghiệp cập nhật chính sách có căn cứ và kiểm soát xuyên suốt từ lúc phát sinh nhu cầu đến khi triển khai và đánh giá kết quả. Quy trình cần có phân loại thay đổi, phân tích tác động và rủi ro, tham vấn, phê duyệt đúng thẩm quyền, quản lý phiên bản, ngày hiệu lực, truyền thông, chuyển tiếp và theo dõi. Khi mỗi thay đổi được gắn với chủ sở hữu, bằng chứng và tiêu chí đánh giá, chính sách có thể theo kịp môi trường hoạt động và tiếp tục hỗ trợ quản trị rủi ro an toàn thông tin.
