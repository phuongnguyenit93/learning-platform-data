# Quan hệ giữa kiểm thử chấp nhận và mục tiêu validation

## 1. Một sản phẩm đạt test vẫn có thể chưa được người dùng chấp nhận

Một nhóm xây dựng ứng dụng đặt lịch sửa xe máy. Theo yêu cầu đã ghi, người dùng có thể chọn dịch vụ, chọn một khung giờ còn trống, nhập thông tin liên hệ và bấm **Xác nhận đặt lịch**. Nhóm viết các bài kiểm thử cho từng bước và mọi ca đều đạt. Tuy vậy, khi đưa ứng dụng cho những khách thực sự sử dụng, nhiều người bỏ cuộc vì không biết lịch đã được xác nhận hay chỉ đang chờ cửa hàng gọi lại; một số khác không nhìn thấy thông tin địa chỉ trên điện thoại.

Hệ thống có thể đáp ứng những điều **đã đặc tả**, nhưng vẫn không giúp người dùng hoàn thành công việc theo cách họ mong đợi. Đây là lý do cần phân biệt:

- **Verification (xác minh):** sản phẩm hoặc một đầu ra công việc có đáp ứng các yêu cầu/đặc tả áp dụng cho nó hay không?
- **Validation (xác nhận giá trị và sự phù hợp):** sản phẩm có phù hợp với mục đích sử dụng, nhu cầu của người dùng và bên liên quan trong bối cảnh dự kiến hay không?
- **Acceptance testing (kiểm thử chấp nhận):** hoạt động kiểm thử được tiến hành để cung cấp bằng chứng cho một bên có thẩm quyền đánh giá có chấp nhận sản phẩm, tính năng hoặc một phần hệ thống theo tiêu chí đã thống nhất hay không.

**Kiểm thử chấp nhận là một nguồn bằng chứng quan trọng cho validation, nhưng không phải toàn bộ validation.** Một tập kiểm thử chấp nhận chỉ xác nhận được những điều kiện và tiêu chí nó thực sự kiểm tra. Ngược lại, validation còn có thể sử dụng nghiên cứu nhu cầu, quan sát người dùng, thử nghiệm nguyên mẫu, đánh giá trải nghiệm trong bối cảnh sử dụng, phản hồi sau triển khai và các phương pháp khác.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học đã xây dựng nền tảng về error, defect, failure, verification/validation, cấp độ và loại kiểm thử, thiết kế test case, dữ liệu/môi trường, kiểm thử thủ công hoặc tự động và mức bao phủ theo rủi ro. Bài này thuộc chương **Xác minh và xác nhận**, tập trung vào việc **chuyển mục tiêu validation thành các tiêu chí chấp nhận, hoạt động kiểm thử và bằng chứng đủ ý nghĩa để ra quyết định**.

Sau bài học, bạn có thể:

1. Phân biệt rõ verification, validation, acceptance testing và user acceptance testing (UAT).
2. Giải thích khi nào kiểm thử chấp nhận cung cấp bằng chứng hữu ích cho mục tiêu validation và khi nào chưa đủ.
3. Viết tiêu chí chấp nhận kiểm chứng được, đồng thời chỉ ra giả định về nhu cầu người dùng và bối cảnh sử dụng.
4. Thiết kế một kế hoạch UAT có người tham gia, nhiệm vụ, dữ liệu, môi trường, oracle và tiêu chí đánh giá phù hợp.
5. Truy vết từ mục tiêu người dùng đến yêu cầu, test case, kết quả và rủi ro còn lại.
6. Đọc đúng báo cáo PASS/FAIL, phản hồi người dùng, chỉ số khả năng sử dụng và quyết định chấp nhận phát hành.

## 2. Verification, validation và acceptance testing liên hệ ra sao?

### 2.1. Ba câu hỏi khác nhau

| Khía cạnh | Câu hỏi cốt lõi | Nguồn căn cứ | Ví dụ trong ứng dụng đặt lịch |
| --- | --- | --- | --- |
| **Verification** | Đã xây dựng đúng theo yêu cầu được quy định chưa? | Đặc tả, hợp đồng API, thiết kế, quy tắc nghiệp vụ, tiêu chí kỹ thuật | API từ chối khung giờ đã có người đặt theo quy tắc hệ thống. |
| **Validation** | Người dùng có hoàn thành được mục đích trong bối cảnh thực không? | Nhu cầu, mục tiêu người dùng, nghiệp vụ, bối cảnh sử dụng, kết quả quan sát | Khách hiểu cách đặt lịch và biết chắc phải đến đâu, lúc nào. |
| **Acceptance testing** | Có bằng chứng rằng giải pháp đáp ứng điều kiện được bên chấp nhận thỏa thuận không? | Acceptance criteria, hành trình nghiệp vụ, kịch bản thực tế, tiêu chí vận hành hoặc hợp đồng | Chủ cửa hàng kiểm tra đặt lịch, đổi lịch, thông báo, tránh đặt trùng trước khi đồng ý triển khai. |

Việc thực hiện acceptance test **có thể** hỗ trợ cả verification lẫn validation. Nếu test chỉ chạy đúng từng điều kiện trong tài liệu yêu cầu, nó chủ yếu cho thấy mức phù hợp với tài liệu. Nếu các tiêu chí chấp nhận phản ánh đúng nhiệm vụ thực tế, người dùng đại diện tham gia trong bối cảnh phù hợp và kết quả bao gồm cả mức hoàn thành nhiệm vụ, test có giá trị validation rõ rệt hơn.

Không nên hiểu verification là “chỉ developer làm”, validation là “chỉ khách hàng làm”. Cả kỹ thuật, QA, nghiệp vụ và người dùng đều có thể tham gia ở các thời điểm khác nhau. Điểm phân biệt chính nằm ở **mục đích và loại bằng chứng**, không phải tên chức danh.

### 2.2. Cấu trúc quan hệ bằng sơ đồ

~~~mermaid
flowchart TD
    A["Nhu cầu và mục tiêu người dùng"] --> B["Mục tiêu validation"]
    B --> C["Tiêu chí thành công trong bối cảnh sử dụng"]
    C --> D["Yêu cầu và acceptance criteria"]
    D --> E["Thiết kế kiểm thử chấp nhận"]
    E --> F["Thực thi: UAT, nghiệp vụ, vận hành, hợp đồng..."]
    F --> G["Bằng chứng: kết quả, quan sát, chỉ số, phản hồi"]
    G --> H{"Đủ cơ sở để chấp nhận?"}
    H -->|Chưa| I["Làm rõ nhu cầu, sửa sản phẩm hoặc kiểm thử bổ sung"]
    I --> B
    H -->|Có điều kiện hoặc có| J["Quyết định chấp nhận, hạn chế, rủi ro còn lại"]
    K["Verification kỹ thuật: unit, integration, system, review..."] --> G
~~~

Các mũi tên mô tả vòng phản hồi, không có nghĩa mọi dự án bắt buộc đi qua tuần tự đúng các bước này. Nhu cầu có thể được khám phá và điều chỉnh liên tục. Quan trọng nhất là **đừng tách acceptance criteria khỏi lý do người dùng cần chức năng**.

### 2.3. Bài học từ một tiêu chí được viết đúng nhưng không đủ

Giả sử yêu cầu ban đầu là:

> "Sau khi nhấn nút đặt lịch, API trả về mã đặt lịch và trạng thái \`PENDING\`."

Một bài kiểm thử có thể PASS khi API trả đúng HTTP 201 và \`PENDING\`. Nhưng khách không biết đã được giữ khung giờ hay chưa. Câu hỏi validation là: **“Sau thao tác này, khách có đủ thông tin để lên đường đến cửa hàng hay quyết định cần chờ xác nhận?”**

Nếu chưa xác định ý nghĩa của \`PENDING\`, thông báo, thời điểm xác nhận và kênh liên lạc, đáp ứng API chưa đủ giải quyết nhu cầu. Cách cải thiện không chỉ là thêm assertion: nhóm phải làm rõ **yêu cầu nghiệp vụ và trải nghiệm**, rồi mới thiết kế các bài kiểm thử chấp nhận tương ứng.

## 3. Kiểm thử chấp nhận là gì, ai tham gia và ở đâu?

**Acceptance testing** là cấp độ kiểm thử hướng tới việc cung cấp thông tin để đánh giá mức sẵn sàng và khả năng chấp nhận hệ thống theo tiêu chí xác định. Nó thường tập trung vào hành vi và kết quả người dùng hoặc tổ chức quan tâm, nhưng có thể bao gồm cả điều kiện vận hành và tuân thủ.

### 3.1. Các hình thức thường gặp

| Hình thức | Bên quan tâm chính | Câu hỏi cần chứng minh | Ví dụ |
| --- | --- | --- | --- |
| **User Acceptance Testing (UAT)** | Người dùng đại diện hoặc đại diện nghiệp vụ của họ | Các nhiệm vụ thực có hoàn thành đúng, dễ hiểu và hữu ích không? | Khách đặt/đổi/hủy lịch trên điện thoại; nhân viên xem và xử lý lịch. |
| **Business acceptance testing** | Chủ sản phẩm, đơn vị kinh doanh, người sở hữu quy trình | Luồng nghiệp vụ có đáp ứng chính sách, mục tiêu và ngoại lệ đã thống nhất không? | Không bán vượt số chỗ dịch vụ; thu đúng tiền giữ chỗ. |
| **Operational acceptance testing (OAT)** | Vận hành, SRE, hỗ trợ, an ninh khi liên quan | Hệ thống có thể vận hành, giám sát, khôi phục, bàn giao và hỗ trợ theo yêu cầu không? | Cảnh báo lỗi gửi SMS, sao lưu, khôi phục, giám sát lịch không được đồng bộ. |
| **Contractual / regulatory acceptance testing** | Bên đặt hàng, kiểm soát tuân thủ và bên có thẩm quyền | Có đáp ứng điều kiện hợp đồng hoặc yêu cầu bắt buộc áp dụng không? | Kiểm tra các điều khoản bàn giao và nghĩa vụ bảo vệ dữ liệu đã được xác định. |
| **Alpha / beta testing** | Nhóm người dùng chọn lọc, có thể gần hoặc ngoài nhóm phát triển | Khi dùng trong điều kiện gần thực, những điểm bất cập nào xuất hiện? | Khách thật thử phiên bản beta; ghi nhận nhầm lẫn và lỗi chưa dự đoán. |

Tên gọi và ranh giới có thể khác nhau giữa tổ chức. **UAT không đồng nghĩa với mọi hình thức acceptance testing**, và **beta test không tự động đủ để ký biên bản nghiệm thu**. Cần xác định đối tượng, trách nhiệm, tiêu chí và quyết định cụ thể.

### 3.2. Acceptance testing không nhất thiết chỉ diễn ra vào cuối dự án

Trong mô hình bàn giao theo giai đoạn, acceptance test có thể chạy trước từng đợt phát hành. Trong phát triển lặp, nhóm có thể thiết kế tiêu chí chấp nhận ngay khi refinement user story, viết ví dụ hành vi trước khi lập trình và xác nhận dần khi từng phần được xây dựng. Acceptance test có thể tự động hóa ở API hoặc UI, chạy thủ công trong buổi UAT, hoặc kết hợp cả hai.

Ví dụ một kịch bản \`Given–When–Then\` được tự động hóa có thể là acceptance test nếu nó xác nhận quy tắc nghiệp vụ được thỏa thuận. Tuy nhiên, nó **không thay thế hoàn toàn** quan sát người dùng thật hoàn thành nhiệm vụ nếu mục tiêu validation có liên quan đến khả năng sử dụng, niềm tin và sự rõ ràng của giao diện.

## 4. Mục tiêu validation phải mô tả giá trị trong bối cảnh sử dụng

Để thiết kế acceptance test đúng hướng, trước hết cần trả lời ba nhóm câu hỏi:

1. **Ai sử dụng?** Người dùng mới, khách quen, nhân viên cửa hàng, quản trị viên, người hỗ trợ; mỗi nhóm có quyền, kỹ năng và mục tiêu khác nhau.
2. **Họ cần hoàn thành việc gì?** Đặt lịch chắc chắn, đổi giờ khi bận, biết cửa hàng nhận xe lúc nào, quản lý công việc theo ca.
3. **Trong điều kiện nào được coi là thành công?** Điện thoại màn hình nhỏ, mạng di động không ổn định, khi chỉ còn một khung giờ, khách đặt vào buổi tối, nhân viên xử lý lịch trong giờ cao điểm.

Một mục tiêu validation thường viết dưới dạng:

> **[Nhóm người dùng]** có thể **[hoàn thành nhiệm vụ có ý nghĩa]** trong **[bối cảnh sử dụng]** với **[tiêu chí thành công có thể quan sát]**.

Ví dụ minh họa:

> “Khách lần đầu đặt lịch sửa xe trên điện thoại có thể chọn dịch vụ và khung giờ, gửi yêu cầu và hiểu trạng thái xác nhận cùng địa chỉ cửa hàng mà không cần nhân viên giải thích.”

Đây là mục tiêu mang ý nghĩa sử dụng thực tế. Nó cần được cụ thể hóa thành tiêu chí có thể đo, chẳng hạn tỷ lệ hoàn thành nhiệm vụ, số lần cần hỗ trợ, khả năng mô tả lại giờ/địa điểm, thời gian hoàn thành hoặc mức độ nhầm lẫn. Ngưỡng cụ thể là **quyết định sản phẩm cần có cơ sở**, không phải một con số “chuẩn” chung.

### 4.1. Phân biệt kết quả kỹ thuật và giá trị người dùng

| Kết quả kỹ thuật đã quan sát | Điều validation còn phải hỏi |
| --- | --- |
| API tạo lịch trả 201 | Khách biết lịch được xác nhận hay còn chờ? |
| Thông báo gửi SMS thành công | Tin nhắn có dễ hiểu, đến đúng người, đúng lúc và giúp họ hành động? |
| Form hợp lệ theo schema | Người mới có hiểu phải nhập gì và xử lý lỗi nhập liệu không? |
| Không có hai đặt lịch trùng slot | Cửa hàng có thực sự điều phối được năng lực phục vụ và thời gian thực? |
| Trang tải trong 2 giây trên môi trường chuẩn | Trên thiết bị và mạng điển hình của người dùng mục tiêu, trải nghiệm có chấp nhận được? |

Một sản phẩm có thể **đạt yêu cầu đã viết nhưng thất bại về giá trị** nếu yêu cầu ban đầu không phản ánh đầy đủ nhu cầu. Khi phát hiện điều này, thay đổi có thể cần ở cấp mục tiêu, thiết kế hoặc quy trình, chứ không nhất thiết là “sửa một bug” theo đặc tả hiện hành.

### 4.2. Xác định test oracle cho validation

**Test oracle** là căn cứ đánh giá kết quả. Với quy tắc “không cho đặt hai lịch cùng suất”, oracle có thể là bất biến dữ liệu và chính sách nghiệp vụ. Với “người dùng hiểu trạng thái lịch”, oracle cần được chuyển thành **phép đo hành vi**: người tham gia chỉ ra được giờ, địa chỉ và trạng thái sau khi hoàn thành, bằng lời của họ, không có gợi ý.

Đối với chỉ số trải nghiệm, cần xác định cách đo trước phiên UAT: nhiệm vụ, thời điểm bắt đầu/kết thúc, định nghĩa hoàn thành, có hay không sự trợ giúp, và dữ liệu định lượng/định tính. Chỉ hỏi “Bạn có thấy dễ dùng không?” thường cho bằng chứng yếu nếu không đi kèm quan sát nhiệm vụ thật.

## 5. Ví dụ xuyên suốt: ứng dụng đặt lịch sửa xe máy

Giả sử một sản phẩm có hai vai trò:

- **Khách hàng:** tìm cửa hàng, chọn dịch vụ và thời gian, đặt lịch, xem trạng thái, đổi hoặc hủy theo chính sách.
- **Nhân viên cửa hàng:** xem lịch trong ngày, xác nhận hoặc đề xuất giờ khác, quản lý số suất còn trống.

Các quy tắc và con số sau là **đặc tả minh họa để học**, không phải tiêu chuẩn áp dụng cho mọi ứng dụng:

1. Mỗi khung giờ có sức chứa là **2 xe**. Không được có hơn 2 lịch được xác nhận cho cùng cửa hàng và khung giờ.
2. Khi khách gửi yêu cầu, hệ thống trả trạng thái \`PENDING\`; chỉ sau khi nhân viên xác nhận mới chuyển thành \`CONFIRMED\`.
3. Khách phải nhìn thấy trạng thái hiện tại, địa chỉ cửa hàng và giờ đã chọn; khi chưa được xác nhận, giao diện phải nói rõ rằng lịch **chưa được bảo đảm**.
4. Có thể hủy lịch trước giờ hẹn tối thiểu **2 giờ**; ở đúng mốc 2 giờ vẫn được hủy. Trễ hơn phải liên hệ cửa hàng.
5. Hệ thống gửi thông báo kết quả xác nhận; thất bại gửi thông báo không được làm sai trạng thái lịch trong DB.
6. Người dùng chưa được xác thực không thể xem thông tin lịch riêng tư của khách khác.
7. Phiên UAT minh họa sử dụng người dùng đại diện, điện thoại và cấu hình hỗ trợ đã xác định; nhóm mong muốn tối thiểu **9 trong 10** người dùng mới tự hoàn thành đặt lịch mà không cần trợ giúp, đồng thời mô tả đúng trạng thái sau khi đặt.

Tiêu chí 9/10 ở đây chỉ giúp minh họa cách đặt ngưỡng. Với mẫu chỉ 10 người, kết quả mang tính đánh giá ban đầu, **không đủ để suy ra chắc chắn tỷ lệ thành công của toàn bộ khách hàng**. Muốn ước lượng quần thể hoặc so sánh phiên bản, cần thiết kế mẫu và phân tích thích hợp hơn.

### 5.1. Từ mục tiêu validation đến tiêu chí chấp nhận

| Mã | Mục tiêu validation / nhu cầu | Acceptance criteria có thể kiểm tra | Loại bằng chứng |
| --- | --- | --- | --- |
| V-01 | Khách đặt lịch trong thời gian phù hợp mà không lo đặt trùng | Khi slot đã có 2 lịch CONFIRMED, hệ thống không xác nhận thêm lịch thứ ba | Quy tắc nghiệp vụ, kiểm thử hệ thống/tích hợp |
| V-02 | Khách hiểu có cần chờ cửa hàng xác nhận hay không | Sau khi gửi lịch PENDING, giao diện mô tả rõ “chưa được xác nhận”, hiển thị địa chỉ, giờ và bước tiếp theo | UAT theo nhiệm vụ; quan sát khả năng giải thích trạng thái |
| V-03 | Khách có thể tự hủy đúng chính sách | Với mốc còn 2 giờ, hủy được; với mốc còn ít hơn 2 giờ, hệ thống hướng dẫn liên hệ cửa hàng | Kiểm thử giá trị biên và UAT |
| V-04 | Nhân viên quản lý công việc không tạo trùng hoặc mất lịch | Sau hai yêu cầu gần đồng thời cho slot chỉ còn một suất, tối đa một lịch mới được xác nhận | Integration test đồng thời, quan sát DB |
| V-05 | Trạng thái lịch vẫn nhất quán khi thông báo lỗi | Khi dịch vụ SMS tạm lỗi, DB giữ trạng thái chính xác; ứng dụng hiển thị trạng thái tra cứu được | Kiểm thử phục hồi lỗi, system test |
| V-06 | Thông tin khách được bảo vệ khi xem lịch | Tài khoản khác không đọc được lịch riêng tư qua sửa mã ID | Security/authorization test |
| V-07 | Khách mới dùng được hành trình trên điện thoại | Trong phiên UAT minh họa, ít nhất 9/10 người mới tự hoàn tất và mô tả đúng trạng thái, không cần hướng dẫn | Quan sát người dùng, checklist hành vi, chỉ số hoàn thành |

Chú ý: V-01, V-04, V-05, V-06 là các điều kiện nền tảng làm sản phẩm **đáng tin và sử dụng được**; V-02, V-03, V-07 đo trực tiếp hơn việc người dùng **hiểu và đạt mục tiêu**. Validation thường cần kết hợp cả hai nhóm.

### 5.2. Từ acceptance criteria đến các test case

| Test ID | Liên kết | Tiền điều kiện và thao tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| AT-01 | V-01 | Slot có 0 lịch xác nhận; khách đặt và nhân viên xác nhận | Có 1 lịch CONFIRMED; số suất trống còn 1 |
| AT-02 | V-01 | Slot có 2 lịch CONFIRMED; khách thứ ba cố đặt/được xác nhận | Không xuất hiện lịch CONFIRMED thứ ba; có phản hồi nghiệp vụ phù hợp |
| AT-03 | V-04 | Slot còn 1 suất; hai nhân viên/luồng xác nhận gần như đồng thời hai lịch chờ | Chỉ 1 lịch mới được CONFIRMED, trạng thái DB nhất quán |
| AT-04 | V-02 | Khách mới gửi yêu cầu hợp lệ, hệ thống trả PENDING | Hiển thị trạng thái chưa xác nhận, giờ, địa chỉ và hướng dẫn tiếp theo |
| AT-05 | V-03 | Lịch hợp lệ còn đúng 2 giờ đến giờ hẹn; khách yêu cầu hủy | Hủy thành công theo đặc tả; trạng thái và thông báo đúng |
| AT-06 | V-03 | Lịch còn 1 giờ 59 phút đến giờ hẹn | Không hủy trực tiếp; có hướng dẫn liên hệ cửa hàng, không đổi DB trái phép |
| AT-07 | V-05 | Nhân viên xác nhận lịch, dịch vụ SMS trả lỗi tạm thời | Trạng thái CONFIRMED trong DB vẫn đúng; có cơ chế báo/điều tra gửi thông báo thất bại theo yêu cầu |
| AT-08 | V-06 | Đăng nhập tài khoản A, yêu cầu API chi tiết lịch của B | Không trả dữ liệu lịch của B; phản hồi theo hợp đồng phân quyền |
| AT-09 | V-07 | Người dùng đại diện lần đầu dùng điện thoại đặt lịch từ đầu đến cuối, không gợi ý | Ghi hoàn thành/không hoàn thành, thời gian, trợ giúp và khả năng giải thích trạng thái |
| AT-10 | V-02, V-07 | Người dùng được hỏi “Lịch của bạn đã chắc chắn chưa, và bạn sẽ làm gì tiếp?” sau khi thấy PENDING | Người dùng giải thích đúng trạng thái và bước tiếp theo, không dựa vào từ khóa của người điều phối |

Các ca AT-01…AT-08 phù hợp để tự động hóa một phần hoặc toàn bộ nếu oracle ổn định. AT-09…AT-10 cần kết hợp quan sát/nghiên cứu người dùng để kiểm tra ý nghĩa của thông điệp và khả năng hoàn thành nhiệm vụ. Không có lý do phải làm mọi acceptance test chỉ bằng tay; cũng không có lý do biến UAT thành bộ script hoàn toàn máy móc khi cần đo khả năng sử dụng.

### 5.3. Ví dụ đặc tả hành vi Given–When–Then

Một tiêu chí nghiệp vụ có thể mô tả dưới dạng BDD/Gherkin:

~~~gherkin
Feature: Không xác nhận quá sức chứa của khung giờ
  Là nhân viên cửa hàng
  Tôi cần hệ thống ngăn xác nhận quá số suất phục vụ
  Để khách không đến khi cửa hàng không thể nhận thêm xe

  Scenario: Từ chối xác nhận lịch thứ ba khi slot có hai lịch đã xác nhận
    Given cửa hàng A có khung giờ 09:00 sức chứa 2 xe
    And đã có 2 lịch ở trạng thái CONFIRMED trong khung giờ đó
    And có 1 lịch mới đang ở trạng thái PENDING
    When nhân viên cố xác nhận lịch PENDING
    Then hệ thống không xác nhận lịch thứ ba
    And số lịch CONFIRMED của khung giờ vẫn là 2
    And nhân viên nhìn thấy lý do không thể xác nhận
~~~

Ví dụ này giúp các bên thống nhất hành vi **trước khi viết mã và test**. Nếu các điều kiện nền như múi giờ, cách đếm lịch bị hủy, thời gian giữ chỗ hoặc quy tắc xử lý cạnh tranh chưa rõ, phải làm rõ thêm. Một scenario viết rõ không mặc nhiên mô tả hết toàn bộ nghiệp vụ.

### 5.4. Validation cần kiểm tra điều nằm ngoài dữ liệu API

Giả sử AT-04 đạt: trên UI đã hiển thị chữ **PENDING** đúng yêu cầu kỹ thuật. Nhưng 6/10 người tham gia UAT tưởng rằng PENDING nghĩa là “đã chắc chắn có chỗ”. Trường hợp này:

- Bài test so khớp văn bản giao diện với đặc tả có thể PASS.
- Mục tiêu validation “khách hiểu trạng thái đặt lịch” có bằng chứng **chưa đạt** trong nghiên cứu minh họa.
- Nhóm cần làm rõ nội dung thông báo, bố cục, thời điểm phản hồi và quy trình xác nhận, sau đó kiểm tra lại với người dùng.

Không nên “giải quyết” bằng cách đổi nhãn báo cáo UAT thành PASS. Đây là thông tin giá trị để cải thiện sản phẩm, ngay cả khi không thể chỉ ra một dòng code vi phạm đặc tả hiện tại.

## 6. Thiết kế UAT phục vụ validation thay vì chỉ demo tính năng

UAT có thể tổ chức thành những phiên có cấu trúc, với nhiệm vụ xuất phát từ mục tiêu sử dụng thực tế. Để tránh chỉ lấy cảm giác chung của một buổi demo, nhóm cần chuẩn bị rõ:

### Bước 1 — Chọn người tham gia phù hợp với mục tiêu

Nếu cần xác nhận khách mới tự đặt lịch, nên mời khách có đặc điểm gần nhóm người dùng mục tiêu, bao gồm người ít quen công nghệ nếu đó là phân khúc quan trọng. Nhân viên nội bộ đã biết sản phẩm có thể kiểm tra nghiệp vụ tốt, nhưng không nhất thiết đại diện cho khách lần đầu.

Cần ghi lại tiêu chí tuyển chọn, số lượng, nhóm vai trò và các hạn chế mẫu. Không suy rộng tự động từ một nhóm nhỏ, thuận tiện sang mọi đối tượng.

### Bước 2 — Đưa nhiệm vụ thực tế, tránh gợi ý đáp án

Ví dụ:

> “Bạn muốn đem xe đi thay dầu vào sáng thứ Bảy tại cửa hàng gần nhà. Hãy dùng ứng dụng để đặt lịch phù hợp. Khi kết thúc, cho biết bạn sẽ đến đâu, lúc nào và có cần làm gì nữa không.”

Người điều phối không nên nói trước: “Hãy nhớ nhìn trạng thái PENDING và đợi xác nhận”, vì như vậy sẽ làm mất cơ hội quan sát liệu giao diện có tự truyền đạt thông tin hay không.

### Bước 3 — Chuẩn bị môi trường và dữ liệu đại diện

Định nghĩa phiên bản ứng dụng, mẫu thiết bị, mạng dự kiến, danh sách khung giờ, tài khoản giả lập, dịch vụ gửi thông báo sandbox và dữ liệu có thể hoàn nguyên. Với kiểm thử nghiệp vụ, dùng cả trạng thái ít suất, hết suất, lịch đã hủy và yêu cầu chờ xác nhận. Tránh sử dụng thông tin cá nhân thật khi không cần thiết.

### Bước 4 — Đặt trước tiêu chí quan sát

Ví dụ cho nhiệm vụ đặt lịch:

| Chỉ số / quan sát | Cách ghi | Ý nghĩa |
| --- | --- | --- |
| Hoàn thành nhiệm vụ | Có/không; định nghĩa hoàn thành trước phiên | Đo khả năng đạt mục tiêu |
| Mức trợ giúp | Không trợ giúp / một số gợi ý / hướng dẫn trực tiếp | Phân biệt tự hoàn thành và hoàn thành nhờ người điều phối |
| Hiểu trạng thái | Người tham gia tự giải thích lịch đã chắc chắn hay chưa | Đo khả năng hiểu thông điệp |
| Thời gian thực hiện | Từ khi bắt đầu nhiệm vụ đến khi hoàn thành/bỏ cuộc | Phát hiện ma sát thao tác, không tự coi “nhanh” là tốt |
| Lỗi/thao tác lùi | Ghi màn hình và nơi mắc kẹt, kèm sự đồng ý phù hợp | Giúp tìm điểm cần cải thiện |
| Ý kiến sau nhiệm vụ | Câu hỏi mở về điều khó hiểu hoặc không tin cậy | Bổ sung lý do định tính, không thay thế quan sát |

Định nghĩa **thành công có trợ giúp** khác **thành công độc lập**. Nếu nhóm đặt mục tiêu “9/10 tự hoàn thành”, người phải nhờ điều phối viên chỉ nút cần bấm không được tính là tự hoàn thành.

### Bước 5 — Điều phối nhất quán và ghi bằng chứng

Giữ thứ tự nhiệm vụ và mức trợ giúp nhất quán giữa người tham gia; ghi những lần mất mạng, test environment lỗi hoặc dữ liệu không như kế hoạch. Có thể thử nghĩ thành lời (think-aloud), phỏng vấn ngắn sau nhiệm vụ và quan sát hành vi; khi phù hợp, cần có thông báo về ghi âm/ghi hình và xử lý dữ liệu.

### Bước 6 — Phân tích kết quả theo nhóm vấn đề

Phân biệt **defect theo yêu cầu đã chốt**, **khoảng trống yêu cầu**, **vấn đề khả năng sử dụng**, **điều kiện môi trường** và **tình huống chưa đủ bằng chứng**. Ví dụ, nếu nút xác nhận không hoạt động do API lỗi, đó có thể là defect chức năng. Nếu nút hoạt động nhưng người dùng không hiểu chữ “Gửi yêu cầu”, đó có thể là vấn đề thiết kế và validation cần xử lý, dù test chức năng đạt.

### Bước 7 — Lặp lại sau thay đổi

Khi điều chỉnh copywriting, luồng, phân quyền, trạng thái hoặc thông báo, hãy retest những trường hợp từng fail, regression những hành vi liên quan và thu thêm bằng chứng validation nếu mục tiêu là cải thiện trải nghiệm. Không nên xem một lần UAT là “nghi thức cuối kỳ” không có vòng phản hồi.

## 7. Acceptance criteria nên viết thế nào để giúp validation?

Một tiêu chí chấp nhận hữu ích cần **rõ ngữ cảnh, quan sát được, kiểm chứng được và liên kết với nhu cầu**. Cần tránh những từ như “nhanh”, “thân thiện”, “dễ dùng”, “an toàn” nếu không có cách đánh giá cụ thể.

| Tiêu chí quá mơ hồ | Cách cụ thể hóa để kiểm thử | Liên kết đến mục tiêu validation |
| --- | --- | --- |
| “Đặt lịch dễ.” | Nhiệm vụ đặt lịch cho người mới; định nghĩa tự hoàn thành, đo số cần trợ giúp và khả năng hiểu trạng thái; đặt ngưỡng dựa trên nghiên cứu | Người mới chủ động đặt được lịch |
| “Hệ thống không trùng lịch.” | Trong cùng cửa hàng/slot có sức chứa 2, không hơn 2 lịch CONFIRMED kể cả khi hai xác nhận đồng thời | Cửa hàng không quá tải, khách không bị nhận nhầm |
| “Thông báo rõ ràng.” | Người dùng phân biệt được PENDING và CONFIRMED; nói đúng bước tiếp theo sau khi đọc thông báo | Khách không đến sai giờ hoặc nghĩ lịch đã chắc chắn |
| “Ứng dụng nhanh.” | Định nghĩa thiết bị/mạng/tải và ngưỡng p95 cho thao tác quan trọng; đo tỷ lệ lỗi | Người dùng không phải chờ đến mức bỏ cuộc |
| “Dữ liệu được bảo mật.” | Ma trận quyền cụ thể; khách A không đọc/sửa lịch của B; kiểm tra API và phản hồi | Khách tin tưởng giao thông tin cho cửa hàng |
| “Cửa hàng xử lý được khi SMS lỗi.” | Khi SMS timeout, trạng thái lịch vẫn nhất quán; có nhật ký/khả năng gửi lại theo quy trình | Nhân viên không mất dấu lịch, khách được thông báo đúng |

Acceptance criteria có thể là **quy tắc chức năng**, **ràng buộc phi chức năng** hoặc **tiêu chí kết quả sử dụng**. Chúng nên được kiểm chứng với người có trách nhiệm. Một tiêu chí chấp nhận duy nhất thường không đủ để kết luận cả mục tiêu validation đã đạt.

### 7.1. Phân biệt acceptance criteria, definition of done và exit criteria

| Thuật ngữ | Áp dụng cho | Ví dụ |
| --- | --- | --- |
| **Acceptance criteria** | Hành vi/điều kiện phải đạt cho một yêu cầu, story hoặc khả năng | Khi slot đầy, không thể xác nhận thêm lịch. |
| **Definition of Done (DoD)** | Chuẩn chất lượng và công việc chung để một hạng mục được coi là hoàn tất | Code review, test phù hợp, tài liệu và các kiểm tra bắt buộc đã xong. |
| **Test exit criteria** | Điều kiện kết thúc một giai đoạn/vòng kiểm thử | Không còn defect mức chặn phát hành; rủi ro chưa kiểm chứng đã được ghi và xử lý. |
| **Acceptance decision** | Quyết định có thẩm quyền nhận bàn giao/cho triển khai hay không | Bên chấp nhận đồng ý phát hành phiên bản X với điều kiện đã ghi nhận. |

Một story đáp ứng acceptance criteria có thể vẫn chưa đáp ứng DoD nếu chưa có review hoặc tài liệu cần thiết. Một vòng UAT đủ exit criteria chưa tự động chứng minh sản phẩm đáp ứng mọi nhu cầu của thị trường. Và quyết định chấp nhận có thể kèm điều kiện hoặc yêu cầu khắc phục trước khi phát hành.

## 8. Thiết kế ma trận truy vết: từ mục tiêu validation đến bằng chứng

Để tránh các ca kiểm thử “đạt” nhưng không trả lời câu hỏi người dùng, nhóm có thể dùng bảng truy vết:

| Mục tiêu | Yêu cầu / tiêu chí | Test / hoạt động | Bằng chứng ví dụ | Giới hạn cần ghi |
| --- | --- | --- | --- | --- |
| V-01: không quá tải khung giờ | Slot tối đa 2 lịch CONFIRMED | AT-01, AT-02, AT-03 | Kết quả API + DB, thử đồng thời trên staging | Chưa thử mọi mô hình tải, DB hoặc lịch thực tế |
| V-02: hiểu trạng thái | PENDING không được hiểu là đã giữ chỗ chắc chắn | AT-04, AT-10; quan sát UAT | Ghi lời giải thích trạng thái của người dùng | Mẫu người dùng nhỏ, khả năng hiểu theo ngữ cảnh khác |
| V-03: tự hủy theo chính sách | Cho hủy khi còn ít nhất 2 giờ | AT-05, AT-06 | PASS/FAIL ở mốc biên, trạng thái DB | Chưa đo trường hợp đồng hồ lệch hoặc nhiều múi giờ |
| V-04: vận hành điều phối suất | Không xác nhận vượt sức chứa khi cạnh tranh | AT-03; nhân viên thử luồng thao tác | Tồn kho suất nhất quán, nhận định nhân viên | Chưa thử mọi thao tác sửa lịch song song |
| V-05: trạng thái bền vững khi SMS lỗi | Gửi thông báo thất bại không làm sai trạng thái | AT-07; kiểm tra logging/monitoring | DB, response, ghi nhận lỗi gửi tin | Sandbox không phản ánh mọi lỗi của nhà cung cấp |
| V-06: quyền riêng tư | Tài khoản khác không xem lịch của B | AT-08; ma trận quyền bổ sung | 403/404 theo hợp đồng, không lộ body dữ liệu | Chưa thay thế kiểm thử bảo mật chuyên sâu |
| V-07: hành trình người mới | Đặt lịch và hiểu trạng thái, tự làm trên điện thoại | AT-09, AT-10; phiên UAT | Tỷ lệ hoàn thành, cần trợ giúp, trích ghi nhận đã đồng ý | Kết luận giới hạn trong nhóm người tham gia |

**Coverage không phải chỉ đếm số test:** V-07 có thể đã được liên kết với AT-09, nhưng nếu UAT chưa diễn ra thì chỉ có **coverage thiết kế**, chưa có bằng chứng thực thi. Nếu có 10 bài test tự động PASS mà người dùng vẫn không hiểu trạng thái, chưa thể báo “validation đã đạt”.

### 8.1. Ví dụ kết quả minh họa

Giả sử nhóm đã thực thi:

- AT-01, AT-02, AT-03, AT-05, AT-06, AT-07, AT-08: **PASS** trong môi trường đã xác định.
- AT-04: **PASS** theo kiểm tra nội dung giao diện.
- AT-09: **8/10** người tham gia tự hoàn thành nhiệm vụ, thấp hơn ngưỡng minh họa **9/10**.
- AT-10: **6/10** người giải thích đúng ý nghĩa PENDING, cho thấy thông điệp có thể đang gây hiểu nhầm.

Kết luận phù hợp là: **các tiêu chí chức năng được thử đã đạt**, nhưng **mục tiêu validation về tự hoàn thành và hiểu trạng thái chưa đạt ngưỡng đã thống nhất trong mẫu UAT này**. Nên rà thiết kế, thông điệp và bối cảnh, rồi kiểm chứng lại; không nên gộp kết quả thành “8/8 test pass, sẵn sàng phát hành”.

Ngược lại, nếu 9/10 người tham gia hoàn thành, không nên tuyên bố “90% toàn bộ khách hàng sẽ hoàn thành” nếu mẫu không đại diện hoặc không có thiết kế thống kê thích hợp. Báo cáo phải nêu **cỡ mẫu, cách chọn người, nhiệm vụ, bối cảnh và điều kiện đo**.

### 8.2. Khi nào không thể kết luận PASS/FAIL?

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **PASS** | Đạt theo oracle và điều kiện đã xác định | API ngăn xác nhận lịch thứ ba trong tình huống đã thử. |
| **FAIL** | Sai lệch có bằng chứng so với tiêu chí đã thống nhất | Vẫn xác nhận lịch thứ ba khi slot có sức chứa 2. |
| **BLOCKED** | Không thực thi được do phụ thuộc hoặc môi trường | Không chạy được thử nghiệm SMS timeout vì sandbox lỗi. |
| **NOT RUN** | Chưa thực thi | Chưa tổ chức phiên UAT với người dùng đại diện. |
| **INCONCLUSIVE** | Có quan sát nhưng oracle/dữ liệu chưa đủ kết luận | Không rõ PENDING theo quy tắc có giữ suất hay không. |

Đừng tính BLOCKED, NOT RUN hay INCONCLUSIVE thành PASS. Cũng không nên đánh đồng **test pass rate** với **mức đạt mục tiêu validation**.

## 9. Rủi ro và giới hạn của acceptance testing đối với validation

### 9.1. Chỉ bám đặc tả hiện tại có thể bỏ sót nhu cầu

Nếu requirement chỉ ghi “trả \`PENDING\`”, acceptance test tự động có thể xác minh hoàn hảo một quy tắc còn thiếu ý nghĩa đối với khách hàng. Cách giảm rủi ro là truy ngược từ mục tiêu sử dụng đến yêu cầu và quan sát người dùng trong bối cảnh thực.

### 9.2. Người chấp nhận không đại diện người dùng đích

Chủ sản phẩm đã quen mọi màn hình có thể đi hết hành trình trong vài giây, nhưng khách mới không hiểu. Nên phân biệt **người có quyền quyết định chấp nhận** với **người có thể cung cấp bằng chứng về trải nghiệm sử dụng**. Hai nhóm có thể trùng nhau, nhưng không phải lúc nào cũng vậy.

### 9.3. Môi trường UAT không phản ánh môi trường sử dụng

Mạng văn phòng ổn định, điện thoại mới, dữ liệu sạch và ít người dùng có thể che lỗi hiệu năng, thời gian, đồng bộ và khả năng tương thích. Nếu mục tiêu cần người dùng đặt lịch qua 4G hoặc máy phổ biến tại thị trường, chọn thiết bị/mạng tương ứng, rồi ghi rõ giới hạn đã thử.

### 9.4. Chỉ có “happy path” sẽ bỏ lỡ hoàn cảnh quan trọng

Các trạng thái PENDING, CONFIRMED, CANCELLED, TIMEOUT, đặt trùng, hủy sát giờ và thông báo đến muộn đều có thể tạo trải nghiệm khác. Kiểm thử chấp nhận cần kết hợp đường đi thành công, giá trị biên, ngoại lệ, phân quyền và điều kiện không thuận lợi theo mức rủi ro.

### 9.5. Bằng chứng hành vi và cảm nhận có độ bất định

Khả năng sử dụng chịu ảnh hưởng bởi cách chọn mẫu, người điều phối, nhiệm vụ, môi trường và thói quen. Cần mô tả phương pháp, ghi cả dữ liệu định lượng lẫn nguyên nhân quan sát, tránh chọn riêng bình luận tích cực để kết luận. Một người nói “tôi thích ứng dụng” nhưng không đặt được lịch vẫn là tín hiệu cần xem xét.

### 9.6. Chấp nhận ở một thời điểm không bảo đảm kết quả mãi mãi

Tải tăng, thay đổi chính sách, bản mới, dữ liệu hoặc nhà cung cấp SMS có thể làm hành vi khác đi. Vì vậy acceptance testing trước phát hành nên kết hợp kiểm thử hồi quy, giám sát, phản hồi và khả năng khắc phục sau phát hành nếu có rủi ro đáng kể.

## 10. Kết hợp thủ công và tự động để phục vụ mục tiêu validation

| Cần có bằng chứng về | Phương pháp thường phù hợp | Vì sao |
| --- | --- | --- |
| Quy tắc sức chứa khung giờ | Unit/integration/API acceptance test tự động | Oracle rõ; nhiều tổ hợp và regression cần lặp |
| Giới hạn hủy ở đúng 2 giờ | Test giá trị biên tự động với đồng hồ kiểm soát | Đo chính xác ranh giới, tái hiện ổn định |
| Phân quyền lịch cá nhân | Test API security và ma trận vai trò | Quan sát được phản hồi và dữ liệu lộ/không lộ |
| Tính dễ hiểu của thông điệp PENDING | UAT có quan sát, câu hỏi sau nhiệm vụ | Máy không tự biết người dùng có hiểu đúng không |
| Khả năng dùng trên màn hình nhỏ | Thử trên thiết bị đại diện, usability và accessibility review | Cần kết hợp hành vi, bố cục và tương tác |
| Khả năng tiếp tục đặt lịch khi mạng yếu | Kiểm thử tích hợp, giả lập sự cố và UAT thực tế khi cần | Cả tính đúng kỹ thuật và trải nghiệm phục hồi đều quan trọng |
| Quy trình ứng phó SMS ngừng hoạt động | OAT, diễn tập quy trình, kiểm tra dashboard/runbook | Chấp nhận vận hành yêu cầu cả hệ thống và con người |

Số lượng automation không phải chỉ tiêu validation. Một bộ test tự động tốt có thể bảo vệ hành vi nghiệp vụ và giảm hồi quy; còn **câu hỏi liệu hành vi đó có giải quyết nhu cầu hay không** vẫn cần người có hiểu biết về bối cảnh và bằng chứng từ sử dụng thực tế.

## 11. Ai quyết định chấp nhận và quyết định dựa trên gì?

**Acceptance decision** là quyết định theo thẩm quyền về việc sản phẩm, tính năng hoặc một phiên bản được nhận bàn giao/cho triển khai theo điều kiện đã xác định. Người đưa ra quyết định có thể là chủ sản phẩm, khách hàng đặt hàng, đại diện nghiệp vụ hoặc hội đồng nghiệm thu, tùy dự án.

| Vai trò | Đóng góp vào validation và acceptance |
| --- | --- |
| **Người dùng đại diện** | Cung cấp bằng chứng về nhiệm vụ, khó khăn, sự hiểu biết và nhu cầu thực. |
| **Product owner / đại diện nghiệp vụ** | Xác định mục tiêu, tiêu chí chấp nhận, mức ảnh hưởng và ưu tiên; phối hợp quyết định chấp nhận. |
| **QA/tester** | Thiết kế và thực thi acceptance test, quản lý dữ liệu, môi trường, oracle, tổng hợp bằng chứng và giới hạn. |
| **Developer/kiến trúc sư** | Giải thích cơ chế kỹ thuật, xử lý defect, kiểm soát tính đúng và độ tin cậy ở các cấp độ. |
| **Vận hành/hỗ trợ** | Đánh giá khả năng giám sát, backup, hồi phục, hỗ trợ người dùng và xử lý sự cố. |
| **Bên có thẩm quyền chấp nhận** | Cân nhắc bằng chứng, rủi ro còn lại và điều kiện bàn giao; quyết định theo quy chế áp dụng. |

**QA không tự động có quyền phê duyệt mọi phát hành**, và một quyết định kinh doanh chấp nhận rủi ro cũng không làm biến mất defect chưa sửa. Thẩm quyền, trách nhiệm và tiêu chí nên thống nhất từ trước.

### 11.1. Báo cáo cho quyết định chấp nhận

Một bản báo cáo UAT/acceptance nên ghi:

1. **Đối tượng:** build/phiên bản, tính năng và các điều kiện được đánh giá.
2. **Mục tiêu validation:** người dùng nào, nhiệm vụ nào, kết quả mong muốn nào.
3. **Acceptance criteria:** quy tắc và ngưỡng cụ thể, người phê duyệt tiêu chí.
4. **Phương pháp:** test case, người tham gia UAT, dữ liệu, môi trường, thiết bị, thời gian và phạm vi.
5. **Kết quả:** PASS, FAIL, NOT RUN, BLOCKED, INCONCLUSIVE; thống kê nhiệm vụ và nhận xét theo bằng chứng.
6. **Defect và khoảng trống:** mức ảnh hưởng, vấn đề trải nghiệm, thiếu oracle, môi trường chưa đại diện.
7. **Rủi ro còn lại:** điều chưa kiểm tra, ảnh hưởng dự kiến, biện pháp giảm thiểu, người chịu trách nhiệm.
8. **Quyết định và điều kiện:** chấp nhận, chấp nhận có điều kiện, chưa chấp nhận hoặc cần thêm bằng chứng.

### 11.2. Ví dụ báo cáo minh họa

~~~text
Phiên bản: Booking App build X, môi trường UAT đã kiểm soát
Mục tiêu: Khách mới đặt lịch, hiểu rõ trạng thái và thông tin cửa hàng

Nghiệp vụ:
  AT-01/02/03/05/06/07/08: PASS trên staging
  Các thử nghiệm đồng thời giới hạn ở cấu hình test đã mô tả

Trải nghiệm:
  AT-04: PASS theo yêu cầu hiển thị chữ PENDING
  UAT: 8/10 người mới tự hoàn thành, dưới tiêu chí minh họa 9/10
  6/10 người giải thích đúng trạng thái PENDING

Kết luận bằng chứng:
  - Quy tắc kỹ thuật đã kiểm tra đạt trong phạm vi được thử
  - Mục tiêu validation về khả năng tự sử dụng/hiểu trạng thái chưa đạt
  - Chưa thể suy rộng tỷ lệ UAT sang mọi khách hàng

Đề xuất:
  - Sửa cách hiển thị và diễn đạt trạng thái đặt lịch
  - Tổ chức UAT lại với nhiệm vụ và tiêu chí đã xác định
  - Ghi rủi ro về thiết bị/mạng chưa đại diện nếu vẫn còn

Quyết định: Chưa kết luận chấp nhận cho mục tiêu V-07;
            bên có thẩm quyền xem xét sau bằng chứng bổ sung
~~~

Việc hiển thị AT-04 PASS nhưng V-07 chưa đạt **không mâu thuẫn**: chúng đo những mục tiêu khác nhau. Chính sự khác nhau này giúp nhóm hiểu vì sao cần cả acceptance test chức năng và validation theo bối cảnh sử dụng.

## 12. Sai lầm thường gặp cần tránh

| Phát biểu dễ nhầm | Điều chưa đúng | Cách hiểu phù hợp |
| --- | --- | --- |
| “Acceptance testing chính là toàn bộ validation.” | Còn nhiều cách đánh giá nhu cầu và trải nghiệm ngoài một tập test. | Acceptance testing là một nguồn bằng chứng cho validation. |
| “UAT là QA chạy lại bộ system test.” | Thiếu vai trò, nhiệm vụ và góc nhìn người dùng/bên chấp nhận. | UAT hướng tới mức đáp ứng nhu cầu, hành trình và tiêu chí người sử dụng. |
| “API trả đúng là khách sẽ thấy dễ dùng.” | Đúng kỹ thuật chưa chứng minh hiểu biết và hoàn thành nhiệm vụ. | Quan sát người dùng trong bối cảnh phù hợp. |
| “Có chữ PENDING đúng đặc tả nên người dùng biết phải làm gì.” | Văn bản có thể khó hiểu hoặc gây kỳ vọng sai. | Kiểm tra người dùng có diễn giải đúng trạng thái và bước tiếp theo. |
| “UAT 9/10 người đạt nghĩa là 90% thị trường đạt.” | Mẫu có thể nhỏ, thiên lệch, chưa được chọn theo phương pháp đại diện. | Ghi cỡ mẫu, phương pháp và giới hạn suy rộng. |
| “Chỉ cần các test case được thực thi hết là nghiệm thu được.” | Có thể thiếu mục tiêu validation, test còn FAIL hoặc rủi ro cao ngoài phạm vi. | Cần tổng hợp bằng chứng, giá trị người dùng và rủi ro còn lại. |
| “Chỉ chạy kiểm thử chấp nhận bằng tay.” | Quy tắc nghiệp vụ ổn định có thể tự động hóa hiệu quả. | Chọn phương pháp theo oracle và mục tiêu. |
| “Acceptance criteria và Definition of Done giống nhau.” | Một cái mô tả hành vi chấp nhận, một cái mô tả chuẩn hoàn tất công việc. | Duy trì và dùng đúng cả hai. |
| “Ký chấp nhận xong là phần mềm không còn defect.” | Quyết định có thể chấp nhận rủi ro và bằng chứng luôn hữu hạn. | Ghi điều kiện, giới hạn, trách nhiệm và giám sát sau phát hành. |

## 13. Bài tập vận dụng

### Bài 1 — Phân loại verification, acceptance và validation

Xét ứng dụng đặt lịch sửa xe. Với mỗi nhận định, hãy cho biết nó chủ yếu hỗ trợ **verification**, **acceptance testing** hay **validation**, và giải thích khi nào chúng có thể giao nhau:

1. Unit test xác minh hàm tính số chỗ còn lại luôn trả về 0 khi slot đã đầy.
2. Chủ cửa hàng chạy một quy trình đặt lịch và xác nhận ứng dụng áp dụng đúng chính sách.
3. Người dùng mới không biết cách hủy lịch dù nút “Hủy” hiện đúng theo thiết kế.
4. Nhân viên vận hành diễn tập phục hồi khi dịch vụ SMS ngừng hoạt động.
5. API test tự động kiểm tra quy tắc “không xác nhận lịch thứ ba”.

**Gợi ý:** (1) chủ yếu verification; (2) business acceptance, cũng cung cấp bằng chứng verification/validation khi phản ánh mục tiêu thực; (3) vấn đề validation về khả năng sử dụng; (4) operational acceptance; (5) acceptance test chức năng nếu xuất phát từ acceptance criteria, đồng thời xác minh quy tắc. Nhãn không loại trừ tuyệt đối nhau.

### Bài 2 — Viết lại một mục tiêu mơ hồ

Yêu cầu nhận được là: **“Ứng dụng đặt lịch phải tiện lợi trên điện thoại.”**

Hãy xác định nhóm người dùng, nhiệm vụ, bối cảnh, hai tiêu chí có thể quan sát và một cách thu thập bằng chứng. Đồng thời nêu một rủi ro có thể vẫn tồn tại ngay cả khi tiêu chí đã đạt.

**Gợi ý:** “Khách mới trên điện thoại Android thuộc danh sách thiết bị hỗ trợ có thể chọn dịch vụ, khung giờ và gửi yêu cầu mà không có trợ giúp”; ghi mức hoàn thành, thời gian và khả năng hiểu trạng thái. Một phép thử trong mạng Wi-Fi ổn định chưa chứng minh trải nghiệm qua mạng yếu hoặc trên thiết bị khác.

### Bài 3 — Phân tích kết quả UAT

Một đợt thử nghiệm có 10 khách, trong đó 9 người bấm gửi yêu cầu thành công, nhưng chỉ 5 người hiểu đúng rằng trạng thái PENDING nghĩa là chưa xác nhận. Mục tiêu là “khách có thể tự đặt và biết rõ có được giữ chỗ hay chưa”.

**Câu hỏi:** Có nên kết luận validation PASS vì 9/10 khách gửi được yêu cầu không? Bạn sẽ điều chỉnh tiêu chí, giao diện hay cách quan sát như thế nào?

**Gợi ý:** Chưa đủ. Thành công gửi request khác với hoàn thành mục tiêu hiểu trạng thái. Nên xem cả hai tiêu chí, cải thiện cách diễn đạt và hiển thị, rồi quan sát lại với người dùng đại diện. Ghi kết quả theo mẫu nhỏ, tránh suy rộng tỷ lệ.

### Bài 4 — Thiết kế acceptance test có giá trị biên

Quy tắc giả định: khách được hủy lịch khi thời gian đến hẹn còn **ít nhất 2 giờ**, tính theo thời gian máy chủ đã chuẩn hóa. Hãy đề xuất tối thiểu ba ca kiểm thử, dữ liệu và expected result.

**Gợi ý:** Hủy lúc còn 2 giờ 1 phút → cho phép; đúng 2 giờ → cho phép; còn 1 giờ 59 phút → từ chối trực tiếp và hướng dẫn liên hệ. Cần kiểm soát đồng hồ, múi giờ và trạng thái lịch để có kết quả tái hiện được. Bổ sung kiểm tra kết quả hủy ở DB và thông báo nếu thuộc mục tiêu.

### Bài 5 — Xử lý xung đột giữa PASS và nhu cầu thực tế

Tất cả acceptance test tự động đều PASS, nhưng trong UAT nhân viên cửa hàng không thể tìm nhanh những lịch chờ xác nhận khi có nhiều lịch. Hãy đề xuất:

1. Phát biểu mục tiêu validation bị ảnh hưởng.
2. Một nhiệm vụ thực tế để quan sát nhân viên.
3. Các chỉ số hoặc bằng chứng cần thu thập.
4. Loại thay đổi cần xem xét và các bài kiểm thử phải chạy lại.

**Gợi ý:** Mục tiêu có thể là “Nhân viên xác định và xử lý lịch chờ trong khối lượng công việc thực”; nhiệm vụ lọc/xử lý 20 lịch theo ưu tiên trong ca bận. Thu thời gian, tỷ lệ bỏ sót, thao tác nhầm và phản hồi. Nếu cần cải thiện bố cục/bộ lọc, cập nhật tiêu chí và regression những luồng xử lý lịch liên quan.

## 14. Checklist khi xây kế hoạch acceptance testing phục vụ validation

- [ ] **Nhu cầu và nhóm người dùng** được mô tả cụ thể, gồm mục tiêu thực tế và bối cảnh sử dụng.
- [ ] **Mục tiêu validation** có phép đo hoặc tiêu chí có thể quan sát.
- [ ] **Acceptance criteria** được xác nhận với người có trách nhiệm, không mơ hồ và có liên kết đến nhu cầu.
- [ ] Phạm vi gồm **luồng chính, ngoại lệ, trạng thái, biên và rủi ro quan trọng**, chứ không chỉ happy path.
- [ ] Đã phân biệt loại acceptance testing: UAT, business, operational, contractual hoặc hình thức khác phù hợp.
- [ ] Có người tham gia đại diện cho **đúng mục tiêu cần đánh giá**, đồng thời nêu hạn chế về mẫu.
- [ ] Mỗi test hoặc nhiệm vụ có tiền điều kiện, dữ liệu, hành động, oracle, môi trường và cách ghi nhận bằng chứng.
- [ ] Kết hợp **tự động và thủ công** theo bản chất điều cần đo; không gộp mọi chỉ số thành pass rate kỹ thuật.
- [ ] Có bảng truy vết **mục tiêu validation → tiêu chí → test/hoạt động → kết quả → rủi ro còn lại**.
- [ ] Báo cáo tách PASS, FAIL, NOT RUN, BLOCKED, INCONCLUSIVE và thiếu sót về môi trường/đối tượng.
- [ ] Khi test đạt nhưng người dùng vẫn thất bại, nhóm xem xét **khoảng trống yêu cầu hoặc thiết kế**, không bỏ qua tín hiệu.
- [ ] Quyết định chấp nhận do **bên có thẩm quyền** đưa ra trên cơ sở bằng chứng và rủi ro còn lại.

## 15. Ghi nhớ

**Validation** hướng tới câu hỏi sản phẩm có thực sự phù hợp với nhu cầu và mục đích sử dụng hay không. **Acceptance testing** là một cách tạo bằng chứng cho câu hỏi đó, khi tiêu chí, người tham gia, nhiệm vụ và điều kiện kiểm thử được thiết kế phù hợp. **Verification** bổ sung bằng chứng rằng các yêu cầu và ràng buộc đã quy định được thực hiện đúng.

Muốn kiểm thử chấp nhận mang giá trị validation, hãy bắt đầu từ **người dùng cần đạt điều gì**, chuyển mục tiêu thành **tiêu chí có thể quan sát**, chọn **các bài thử và bối cảnh đại diện**, rồi báo cáo **kết quả, giới hạn và rủi ro còn lại**. Một sản phẩm có thể đáp ứng hoàn toàn những yêu cầu đã viết mà vẫn cần điều chỉnh để người dùng đạt mục tiêu thực tế; phát hiện sớm khoảng cách đó chính là giá trị lớn của validation.
