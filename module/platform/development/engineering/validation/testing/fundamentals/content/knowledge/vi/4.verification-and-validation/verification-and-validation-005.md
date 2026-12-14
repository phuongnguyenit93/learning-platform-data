# Vai trò của các bên liên quan trong xác nhận kết quả

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích vì sao xác nhận kết quả (*validation*) cần sự tham gia của nhiều bên; (2) phân biệt người cung cấp yêu cầu, người kiểm chứng bằng chứng và người có quyền chấp nhận kết quả; (3) xác định trách nhiệm của người dùng, chủ sản phẩm, chuyên gia nghiệp vụ, QA/tester, developer, vận hành và các bên chuyên môn; (4) lập ma trận trách nhiệm phù hợp cho một luồng nghiệp vụ; (5) tổ chức kiểm thử chấp nhận với tiêu chí, dữ liệu và bằng chứng rõ ràng; và (6) ghi nhận quyết định phát hành dựa trên mức đáp ứng nhu cầu và rủi ro còn lại.

Bài thuộc chương **Xác minh và xác nhận** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun cung cấp nền tảng kiểm thử từ phân biệt *error – defect – failure*, *verification – validation*, các cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Khi đã biết cách kiểm tra một hành vi, chúng ta cần trả lời câu hỏi tiếp theo: **Ai xác định hành vi đó thực sự đáp ứng nhu cầu, và dựa trên bằng chứng nào để chấp nhận kết quả?**

## 1. Vì sao kiểm thử đạt vẫn có thể chưa đạt mục tiêu?

Xét một ứng dụng đặt vé xe khách. Đội phát triển nhận đặc tả:

- Người mua chọn chuyến, chọn ghế và thanh toán.
- API tạo đơn trả HTTP 200 khi thành công.
- Giao diện hiển thị thông báo “Đặt vé thành công”.

Các unit test, integration test và end-to-end test đều **pass**. Nhưng khi đưa cho hành khách thử, nhóm phát hiện:

- Hành khách không phân biệt được **giữ ghế tạm thời** với **vé đã được xác nhận**.
- Nhân viên tổng đài không tìm thấy thông tin để hỗ trợ khi thanh toán thành công nhưng mất kết nối.
- Bộ phận đối soát không có cách xác định khoản tiền đã thu thuộc vé nào.
- Người dùng bàn phím không thao tác được bước chọn ghế trên trình duyệt được hỗ trợ.

Hệ thống có thể được xây **đúng theo đặc tả hiện có**, nhưng đặc tả đó **chưa bao quát nhu cầu sử dụng và vận hành**. Chỉ hỏi developer hoặc tester “test có pass không?” sẽ không đủ để biết sản phẩm có thể được chấp nhận hay chưa.

**Xác nhận kết quả là hoạt động có sự tham gia của các bên liên quan**, trong đó mỗi bên cung cấp một phần hiểu biết: mục tiêu, quy tắc, trải nghiệm, ràng buộc, tính khả thi, khả năng vận hành, bằng chứng và quyền quyết định. Một bên hiếm khi hiểu toàn bộ bức tranh.

## 2. Đặt đúng câu hỏi: verification khác validation

| Khía cạnh | Verification – xác minh | Validation – xác nhận |
|---|---|---|
| Câu hỏi trọng tâm | **Chúng ta xây đúng những gì đã quy định chưa?** | **Chúng ta xây thứ phù hợp với nhu cầu và bối cảnh sử dụng chưa?** |
| Mốc tham chiếu | Đặc tả, thiết kế, contract, tiêu chuẩn kỹ thuật đã thống nhất. | Mục tiêu người dùng, quy trình nghiệp vụ, kết quả mong đợi và điều kiện sử dụng thực tế. |
| Bằng chứng thường dùng | Review, static analysis, unit/integration/system test, kiểm tra contract. | Thẩm định nhu cầu, prototype, thử nghiệm với người dùng, UAT, pilot, đo kết quả thực tế. |
| Người tham gia | Developer, QA/tester, kiến trúc sư, reviewer, chủ sở hữu thành phần. | Người dùng đại diện, chủ sản phẩm, chuyên gia nghiệp vụ, QA, developer, vận hành và chuyên gia liên quan. |
| Một rủi ro nếu chỉ tập trung hoạt động này | Có thể đúng đặc tả nhưng đặc tả thiếu hoặc sai nhu cầu. | Có thể hiểu nhu cầu đúng nhưng triển khai không ổn định hoặc sai thiết kế. |

Hai khái niệm **bổ trợ nhau**, không chia cứng rằng “developer chỉ verification, nghiệp vụ chỉ validation” hoặc “verification hoàn thành rồi mới bắt đầu validation”. Chúng có thể diễn ra ở nhiều thời điểm và cấp độ: ngay khi làm rõ yêu cầu, lúc review prototype, khi chạy test, trong UAT và cả sau khi phát hành.

### 2.1. Phân biệt “kết quả test” với “quyết định chấp nhận”

Một bài test có thể trả:

- **Pass:** Kết quả quan sát phù hợp expected trong điều kiện và phạm vi test.
- **Fail:** Kết quả khác expected; cần phân tích nguyên nhân.
- **Blocked/Not run:** Chưa có điều kiện hoặc chưa thực thi được.
- **Inconclusive:** Chưa đủ bằng chứng hoặc oracle chưa rõ để kết luận.

Còn quyết định chấp nhận tính năng có thể là:

- **Accepted:** Đã đáp ứng các tiêu chí đã thống nhất; rủi ro còn lại được đánh giá phù hợp.
- **Accepted with conditions:** Chấp nhận có điều kiện, nêu điều kiện áp dụng, giới hạn, người phụ trách và mốc giải quyết.
- **Rejected/Needs rework:** Chưa đáp ứng yêu cầu quan trọng, cần sửa và kiểm tra lại.
- **Deferred:** Chưa đủ bằng chứng để đưa ra quyết định.

Tên trạng thái có thể khác theo tổ chức. **Test pass không tự động tạo quyết định accepted**. Người có thẩm quyền cần xem phạm vi đã test, tính đại diện của môi trường/dữ liệu, mức nghiêm trọng của tồn tại và nhu cầu thực tế.

## 3. Ai được gọi là bên liên quan?

**Stakeholder – bên liên quan** là cá nhân hoặc nhóm có nhu cầu, trách nhiệm, quyền ra quyết định, hoặc chịu tác động từ sản phẩm/hệ thống. Một người có thể giữ nhiều vai trò; một vai trò có thể được đại diện bởi nhiều người.

Không phải mọi stakeholder đều phải ký duyệt mọi tính năng. Điều cần thiết là xác định **đúng người cung cấp sự thật về nhu cầu**, **đúng người cung cấp bằng chứng** và **đúng người chịu trách nhiệm cho quyết định**.

| Bên liên quan | Họ thường quan tâm điều gì? | Đóng góp cho validation | Ví dụ trong đặt vé |
|---|---|---|---|
| **Người dùng cuối** | Hoàn thành công việc dễ hiểu, an toàn, tin cậy. | Thử hành trình, cung cấp phản hồi về ngữ cảnh và khả năng sử dụng. | Hành khách thử đặt vé khi mạng yếu và xác nhận có hiểu trạng thái đơn không. |
| **Khách hàng/người mua dịch vụ** | Giá trị được nhận, mức dịch vụ và điều kiện hợp đồng. | Xác nhận kết quả theo cam kết thương mại/khách hàng. | Đơn vị vận tải xác nhận tính năng đáp ứng hợp đồng triển khai. |
| **Product Owner (PO)/Product Manager (PM)** | Giá trị sản phẩm, phạm vi, ưu tiên và kết quả kinh doanh. | Tổng hợp nhu cầu, điều phối tiêu chí chấp nhận, thường chịu trách nhiệm quyết định chấp nhận tính năng trong phạm vi được giao. | Chốt hành trình đặt vé nào là bắt buộc cho đợt phát hành. |
| **Business Analyst (BA)/chuyên gia nghiệp vụ** | Quy tắc, ngoại lệ, quy trình, đối soát và dữ liệu. | Làm rõ oracle nghiệp vụ, ví dụ biên, điều kiện ngoại lệ; xác nhận test phản ánh đúng quy trình. | Định nghĩa khi nào ghế được giữ, giải phóng hoặc chuyển thành vé đã thanh toán. |
| **QA/tester** | Khả năng kiểm chứng, rủi ro, độ tin cậy của bằng chứng. | Thiết kế test, chuẩn bị dữ liệu, thực thi, khám phá, ghi defect và báo phạm vi/chất lượng bằng chứng. | Chạy các kịch bản timeout, retry, hai khách cùng chọn một ghế. |
| **Developer/kiến trúc sư** | Hành vi kỹ thuật, ràng buộc triển khai, tích hợp, khả năng sửa đổi. | Đánh giá tính khả thi, giải thích hành vi thật, hỗ trợ môi trường/testability, xác minh cách sửa và rủi ro kỹ thuật. | Làm rõ tính nguyên tử khi đặt ghế và hợp đồng với cổng thanh toán. |
| **Vận hành/SRE/DevOps** | Tính sẵn sàng, quan sát, cảnh báo, phục hồi, triển khai. | Kiểm tra khả năng chạy thực tế, đối phó lỗi, rollback và điều kiện sẵn sàng vận hành. | Xác nhận có thể truy vết giao dịch và phục hồi khi dịch vụ đặt chỗ gặp sự cố. |
| **Hỗ trợ khách hàng/nhân viên tuyến đầu** | Khả năng giải thích, giải quyết yêu cầu và khiếu nại. | Đề xuất ngoại lệ từ thực tế, thử công cụ tra cứu và quy trình hỗ trợ. | Tìm đơn từ mã thanh toán khi khách không nhận được vé. |
| **Bảo mật, riêng tư, tuân thủ/pháp chế (khi có liên quan)** | Kiểm soát quyền, dữ liệu cá nhân, nghĩa vụ bắt buộc. | Xác định tiêu chí và kiểm soát chuyên biệt; đưa ý kiến hoặc phê duyệt theo chính sách. | Kiểm tra quyền xem thông tin hành khách và lưu vết truy cập. |
| **Nhà tài trợ/chủ sở hữu rủi ro** | Mục tiêu chương trình, ngân sách, mức rủi ro tổ chức chấp nhận. | Quyết định các vấn đề vượt quyền nhóm sản phẩm hoặc ngưỡng rủi ro đã phân quyền. | Phê duyệt hoặc dừng triển khai nếu rủi ro kinh doanh chưa xử lý. |
| **Đơn vị tích hợp/đối tác** | Hợp đồng giao tiếp, dữ liệu và trách nhiệm giữa hệ thống. | Xác nhận hành vi qua ranh giới tổ chức theo hợp đồng và thử nghiệm tích hợp. | Đối tác thanh toán xác nhận kết quả giao dịch và cơ chế đối soát. |

Bảng này là **bản đồ gợi ý**, không bắt buộc mọi dự án đều có đầy đủ các chức danh. Ở đội nhỏ, PO và BA có thể là một người; developer có thể phụ trách cả vận hành. Điều quan trọng là **nhiệm vụ và thẩm quyền được phân định**, dù tên chức danh khác nhau.

### 3.1. Người dùng thực khác với người đại diện cho người dùng

PO hay khách hàng mua hệ thống có thể hiểu mục tiêu kinh doanh nhưng **không nhất thiết đại diện đầy đủ** cho người dùng hằng ngày. Người dùng mới, người dùng thường xuyên, nhân viên hỗ trợ, người dùng thiết bị cũ và người có nhu cầu tiếp cận khác nhau có thể gặp vấn đề khác nhau.

Chọn người tham gia dựa trên:

1. **Tác vụ:** Ai trực tiếp làm việc quan trọng đang đánh giá?
2. **Bối cảnh:** Dùng trên thiết bị, mạng, môi trường, thời điểm nào?
3. **Mức tác động:** Ai chịu hậu quả nếu sản phẩm sai?
4. **Nhóm ít được phản ánh:** Nhóm nào có nhu cầu nhưng dễ vắng mặt trong buổi họp thiết kế?
5. **Quyền hạn:** Ai có thể nhận xét trải nghiệm và ai được quyền đưa ra quyết định cuối cùng?

Một buổi UAT với ba người quản lý dùng máy tính văn phòng không chứng minh ứng dụng đặt vé đáp ứng tốt hành khách dùng điện thoại trên mạng di động.

### 3.2. Phân biệt bên ra quyết định và bên cung cấp chuyên môn

Người dùng đại diện có thể nhận xét “Tôi không biết đã mua vé chưa”, nhưng họ không nhất thiết có quyền quyết định lịch phát hành. QA có thể khuyến nghị **không đạt tiêu chí chấp nhận**, nhưng không mặc nhiên là người sở hữu quyết định kinh doanh. Trưởng nhóm kỹ thuật có thể tuyên bố “đã đạt điều kiện vận hành”, nhưng không có nghĩa mọi mục tiêu nghiệp vụ đều đạt.

Khi kết luận, cần thể hiện **ai nhận xét điều gì, trên cơ sở nào và ai quyết định cuối cùng theo quyền được giao**.

## 4. Mỗi bên mang đến một loại bằng chứng khác nhau

Bằng chứng về chất lượng phải tương ứng với câu hỏi cần trả lời.

| Câu hỏi xác nhận | Chủ thể hiểu rõ yêu cầu | Người thu thập/đề xuất bằng chứng | Loại bằng chứng thường phù hợp |
|---|---|---|---|
| Hành khách có hiểu trạng thái vé? | Người dùng, UX, hỗ trợ | UX researcher, QA, PO | Quan sát tác vụ, lỗi thao tác, nhận xét, số lần phải hỏi trợ giúp. |
| Giá vé, khuyến mãi, phí và hoàn tiền đúng? | Nghiệp vụ, tài chính | BA, QA, developer | Bảng quyết định, test biên, đối chiếu số tiền và trạng thái đơn. |
| Không bán trùng ghế khi nhiều khách đặt? | Nghiệp vụ, kỹ thuật | QA, developer | Integration/concurrency test, kiểm tra invariant trong DB, log. |
| Người không có quyền có xem được dữ liệu khách? | Chủ sở hữu dữ liệu, bảo mật | Security, QA, developer | Test phân quyền, review luồng dữ liệu, bằng chứng giới hạn truy cập. |
| Hệ thống phục hồi được khi một dịch vụ lỗi? | Vận hành, kỹ thuật, nghiệp vụ | SRE, developer, QA | Thử lỗi có kiểm soát, metric, runbook, kết quả rollback. |
| Hỗ trợ khách trong tình huống thanh toán mập mờ? | Hỗ trợ, nghiệp vụ | Hỗ trợ, QA, vận hành | Kịch bản tiếp nhận, tìm theo giao dịch, đối soát, mô phỏng xử lý. |
| Có nên phát hành với các tồn tại hiện tại? | Người có thẩm quyền sản phẩm/rủi ro | PO phối hợp QA, kỹ thuật, vận hành và chuyên gia | Báo cáo điều kiện chấp nhận, lỗi còn mở, phạm vi chưa test, phương án giảm thiểu. |

**Không có loại bằng chứng nào thay thế toàn bộ loại còn lại.** Ví dụ: 100% code coverage theo định nghĩa công cụ không cho biết hành khách có hiểu giao diện; quan sát người dùng làm xong một tác vụ cũng không chứng minh hệ thống an toàn trước các hành vi lạm dụng.

## 5. Trách nhiệm từ lúc tìm nhu cầu đến sau khi phát hành

Validation là một quá trình liên tục. Càng để muộn mới mời người liên quan, càng dễ phát hiện rằng nhóm đang kiểm rất kỹ một giải pháp chưa đúng mục tiêu.

~~~mermaid
flowchart LR
  A["Hiểu nhu cầu và bối cảnh"] --> B["Thống nhất tiêu chí chấp nhận"]
  B --> C["Review prototype, thiết kế và ví dụ"]
  C --> D["Kiểm thử và thu thập bằng chứng"]
  D --> E["UAT/pilot và đánh giá rủi ro"]
  E --> F["Quyết định chấp nhận/phát hành"]
  F --> G["Theo dõi kết quả thật và cải tiến"]
  G --> A
~~~

### 5.1. Khi tìm hiểu vấn đề: xác nhận đúng nhu cầu

**Người dùng** trình bày mục tiêu và tình huống khó; **nghiệp vụ** giải thích quy tắc và ngoại lệ; **PO/PM** xác định giá trị và ưu tiên; **QA và developer** đặt câu hỏi để phát hiện giả định, dữ liệu thiếu, tác động kỹ thuật và rủi ro.

Ví dụ yêu cầu “Đặt vé nhanh hơn” còn quá mơ hồ. Cần hỏi:

- “Nhanh hơn” với **ai**, trên luồng nào, hiện tại họ phải đi qua bao nhiêu bước?
- Nút thắt là nhập thông tin, chọn ghế, thanh toán hay chờ phản hồi?
- Khi mạng chậm, khách có biết hệ thống vẫn đang xử lý hay không?
- Mục tiêu là giảm thời gian thao tác hay tăng tỷ lệ hoàn tất đơn, hay cả hai?
- Có quy tắc bắt buộc hoặc điều kiện rủi ro nào không thể đơn giản hóa?

Sản phẩm có thể giải quyết đúng vấn đề khi các câu hỏi này được xác nhận sớm, thay vì chỉ đến ngày UAT mới tranh luận định nghĩa “nhanh”.

### 5.2. Khi viết yêu cầu: thống nhất expected độc lập với implementation

**BA/PO và chuyên gia nghiệp vụ** chủ trì làm rõ các quy tắc. **QA** biến chúng thành test condition và ví dụ có thể kiểm chứng. **Developer** chỉ ra khả năng triển khai, tính nhất quán giữa các trạng thái và giới hạn tích hợp. **Người dùng/UX** kiểm tra ngôn ngữ và hành trình có dễ hiểu không.

Tạo **acceptance criteria (tiêu chí chấp nhận)** trước khi hệ thống được viết giúp giảm rủi ro lấy cách code hiện tại làm đáp án. Các tiêu chí nên bao gồm:

- Luồng chính và những ngoại lệ quan trọng.
- Dữ liệu/điều kiện trước khi thao tác.
- Hành vi và hậu điều kiện có thể quan sát.
- Quy tắc tiền, thời gian, trạng thái, phân quyền hoặc giới hạn liên quan.
- Các yêu cầu phi chức năng thực sự quan trọng trong bối cảnh sử dụng.
- Ai có quyền xác nhận tiêu chí và cơ sở đánh giá.

Một tiêu chí kiểu “đặt vé tốt, dễ dùng, đủ nhanh” không đủ làm test oracle. Phải làm rõ thế nào là hoàn thành, trong điều kiện nào và dùng phép đo nào.

### 5.3. Trong phát triển: kiểm tra sớm và cập nhật hiểu biết

**Developer** có thể tạo unit/integration test và chứng minh hợp đồng kỹ thuật. **QA** thiết kế khám phá, kiểm thử biên, trạng thái sai và rủi ro. **BA/PO** xác nhận những câu hỏi nghiệp vụ phát sinh. **UX/người dùng đại diện** thử prototype hoặc bản chức năng sớm. Các bên điều chỉnh yêu cầu nếu tìm được nhu cầu bị bỏ sót.

Khi thấy một kết quả khác expected, không nên tự động sửa expected để test xanh. Cần xác định: **đặc tả sai, test sai hay sản phẩm sai?** Việc phân định phải có bên chịu trách nhiệm xác nhận tiêu chí.

### 5.4. Trước phát hành: xác nhận sẵn sàng sử dụng và vận hành

**QA/tester** tổng hợp kết quả và mức bao phủ rủi ro; **nghiệp vụ/đại diện người dùng** thực hiện hoặc tham gia UAT; **vận hành** xem xét giám sát, xử lý lỗi và rollback; **bảo mật/tuân thủ** đánh giá các ràng buộc thuộc phạm vi. **PO hoặc người có thẩm quyền** đưa ra quyết định chấp nhận tính năng; quyết định phát hành có thể do một vai trò khác theo quy trình tổ chức.

Hai quyết định cần phân biệt:

- **Chấp nhận kết quả nghiệp vụ:** tính năng có đáp ứng nhu cầu/tiêu chí đã thống nhất không?
- **Cho phép đưa lên môi trường thật:** ngoài tính năng còn phải đủ điều kiện triển khai, an toàn, hỗ trợ, quan sát và phục hồi không?

Một tính năng được PO chấp nhận về nghiệp vụ vẫn có thể chưa được phép phát hành nếu còn thiếu kiểm soát vận hành bắt buộc.

### 5.5. Sau phát hành: kiểm tra tác động thật

**Vận hành** theo dõi reliability và sự cố; **hỗ trợ** ghi vấn đề khách hàng; **PO/PM** xem kết quả sản phẩm; **QA/developer** phân tích failure và bổ sung test; **người dùng** phản hồi trải nghiệm thực tế.

Ví dụ một tính năng giúp giảm số màn hình đặt vé nhưng lại tăng số trường hợp khách phải liên hệ tổng đài để hỏi trạng thái thanh toán. Bằng chứng sau phát hành cho thấy kết quả chưa đạt mục tiêu tổng thể dù test chức năng trước release đều pass.

## 6. Dùng RACI để tránh mơ hồ về quyền và trách nhiệm

**RACI** là một cách mô tả phân công cho một hoạt động hoặc quyết định:

- **R – Responsible:** người/nhóm trực tiếp thực hiện công việc.
- **A – Accountable:** người chịu trách nhiệm cuối cùng đối với đầu ra hoặc quyết định; nên có một đầu mối rõ cho mỗi dòng công việc.
- **C – Consulted:** người cần tham vấn hai chiều trước khi quyết định hoặc hoàn tất.
- **I – Informed:** người cần nhận thông tin, không nhất thiết tham gia quyết định.

RACI là **công cụ tổ chức**, không phải tiêu chuẩn kỹ thuật áp dụng cứng nhắc cho mọi team. Ví dụ đối với một tính năng đặt vé, mỗi dòng nêu **một A** để người học dễ theo dõi:

| Hoạt động/đầu ra | A – chịu trách nhiệm cuối | R – thực hiện | C – tham vấn | I – nhận thông tin |
|---|---|---|---|---|
| Xác định mục tiêu và phạm vi chức năng | PO | PO, BA | Người dùng, vận hành, developer, QA | Nhóm dự án |
| Chốt quy tắc đặt ghế và ngoại lệ | Chủ sở hữu nghiệp vụ | BA | PO, hỗ trợ, developer, QA | Nhóm dự án |
| Tạo acceptance criteria và ví dụ nghiệp vụ | PO | BA, QA | Người dùng đại diện, developer | Nhóm dự án |
| Thiết kế và chạy kiểm thử theo rủi ro | QA lead | QA, developer theo loại test | PO, BA, bảo mật/vận hành khi liên quan | Nhóm dự án |
| Xác nhận kết quả UAT nghiệp vụ | PO | Người dùng/nghiệp vụ đại diện, QA hỗ trợ | BA, developer, hỗ trợ | Nhóm dự án |
| Đánh giá điều kiện vận hành trước release | Người phụ trách vận hành | SRE/DevOps, developer | QA, PO, chuyên gia liên quan | Nhóm dự án |
| Quyết định phát hành theo quy trình tổ chức | Release owner được chỉ định | Nhóm triển khai | PO, QA lead, kỹ thuật, vận hành, chủ sở hữu rủi ro khi cần | Bên liên quan |

Ở tổ chức cụ thể, **A của quy tắc nghiệp vụ có thể là PO**, hoặc Release owner có thể chính là PO; chức danh trong ví dụ chỉ minh họa. Nếu ràng buộc an toàn, bảo mật hoặc hợp đồng yêu cầu phê duyệt riêng, phải bổ sung đúng thẩm quyền và cổng kiểm soát đó.

### 6.1. Các câu hỏi để kiểm tra RACI có hữu dụng

1. Có ai được giao A cho việc **chấp nhận nhu cầu nghiệp vụ** không?
2. QA có được yêu cầu xác nhận một quy tắc mà không ai phía nghiệp vụ từng duyệt không?
3. Có người chịu trách nhiệm về **môi trường, dữ liệu test, quyền truy cập và UAT** không?
4. Nếu test fail nhưng nghiệp vụ muốn phát hành, ai có quyền quyết định? Quyền đó có bị giới hạn bởi chính sách bắt buộc không?
5. Có một con đường rõ để đưa ý kiến phản đối và rủi ro chưa xử lý tới đúng người không?

Nếu không trả lời được, quy trình rất dễ rơi vào tình trạng “mọi người đều nghĩ người khác đã chấp nhận”.

## 7. Ví dụ đầy đủ: xác nhận luồng thanh toán đặt vé

Để thấy rõ trách nhiệm liên kết, xem yêu cầu sau:

> **User story:** Là hành khách, tôi muốn biết chắc giao dịch thanh toán có thành công và vé đã được xác nhận hay chưa, để không thanh toán lại hoặc mất ghế do hiểu sai trạng thái.

Đây là nhu cầu. Nó chưa cho biết chi tiết kỹ thuật hoặc cách kiểm tra. Nhóm cùng làm rõ như sau.

### 7.1. Liệt kê điều kiện nghiệm thu từ nhiều góc nhìn

| Mã | Tiêu chí chấp nhận minh họa | Chủ thể xác nhận ý nghĩa |
|---|---|---|
| **AC-01** | Khi thanh toán thành công và vé được phát hành, khách thấy trạng thái **“Vé đã xác nhận”**, mã vé và cách tra cứu. | Người dùng đại diện, PO và nghiệp vụ. |
| **AC-02** | Khi kết quả thanh toán chưa xác định do timeout, ứng dụng không khẳng định chắc chắn “thất bại” hoặc “thành công” khi chưa có bằng chứng; khách thấy hướng kiểm tra trạng thái. | PO, nghiệp vụ, người dùng, hỗ trợ. |
| **AC-03** | Với cùng một ý định thanh toán được thử lại theo hợp đồng hệ thống, không ghi nhận hai khoản thu thành công cho một đơn. | Nghiệp vụ, tài chính, developer, đối tác thanh toán. |
| **AC-04** | Nhân viên có quyền phù hợp tra cứu trạng thái đơn và mã giao dịch để hỗ trợ; người không có quyền không xem dữ liệu nhạy cảm. | Hỗ trợ, nghiệp vụ, chuyên gia bảo mật. |
| **AC-05** | Hệ thống có log/metric truy vết, phát hiện thất bại quan trọng và quy trình đối soát/khôi phục được kiểm tra trong môi trường thử. | Vận hành, kỹ thuật, nghiệp vụ. |
| **AC-06** | Luồng trạng thái và hướng xử lý có thể sử dụng bằng phương thức nhập và thiết bị trong phạm vi hỗ trợ được xác định trước. | Người dùng đại diện, UX/khả năng tiếp cận, PO. |

Các tiêu chí trên là **ví dụ**, chưa phải yêu cầu đầy đủ của một cổng thanh toán thật. Các khái niệm như “thanh toán thành công”, “cùng một ý định” hay “timeout” cần làm rõ theo hợp đồng API, quy tắc đối soát và ràng buộc tổ chức cụ thể.

### 7.2. Chuyển tiêu chí thành test condition và test case

**Test condition – điều kiện cần kiểm:** một tình huống hoặc thuộc tính mà bằng chứng kiểm thử phải xác nhận. Một acceptance criterion có thể cần nhiều test case.

| Điều kiện cần kiểm | Ví dụ test | Bằng chứng | Ai đọc/diễn giải |
|---|---|---|---|
| Giao dịch thành công | Tạo đơn thử, thực hiện thanh toán sandbox, xác nhận vé được phát hành đúng một lần. | Mã giao dịch thử, trạng thái đơn, mã vé và màn hình xác nhận. | QA, nghiệp vụ, PO. |
| Phản hồi chậm hoặc mất | Mô phỏng timeout, kiểm tra thông báo và khả năng tra cứu lại. | Video thao tác, response/trace, phản hồi người dùng thử. | QA, UX, người dùng, hỗ trợ. |
| Retry cùng ý định | Gửi lại theo chính sách retry, kiểm tra trạng thái và số khoản thu thành công. | API log, idempotency key hoặc mã nhận diện tương ứng, dữ liệu sandbox. | Developer, QA, tài chính/nghiệp vụ. |
| Truy cập từ vai trò khác nhau | Tài khoản được ủy quyền và không được ủy quyền cùng truy vấn một đơn. | HTTP response, dữ liệu hiển thị/ẩn, audit log đã xử lý nhạy cảm. | QA, bảo mật, hỗ trợ. |
| Phục hồi khi thành phần lỗi | Gián đoạn dịch vụ thử, quan sát cảnh báo, đối soát, khôi phục. | Dashboard, runbook kết quả diễn tập, ticket sự cố giả lập. | Vận hành, kỹ thuật, PO. |

Test case thực tế cần nêu cụ thể **tiền điều kiện**, **dữ liệu**, **môi trường**, **bước thao tác**, **expected**, **actual**, **bằng chứng** và **người xử lý sai lệch**. Không dùng khoản thu thật hoặc dữ liệu cá nhân thật cho thử nghiệm khi có thể sử dụng sandbox và dữ liệu tổng hợp.

### 7.3. Ví dụ Given – When – Then do các bên cùng xem

~~~gherkin
Feature: Theo doi trang thai thanh toan ve

  Scenario: Thanh toan thanh cong va ve duoc phat hanh
    Given hanh khach co don ve hop le dang cho thanh toan
      And cong thanh toan sandbox san sang
    When hanh khach thanh toan thanh cong
    Then don duoc cap nhat theo quy tac xac nhan da thong nhat
      And hanh khach thay trang thai "Ve da xac nhan"
      And he thong hien thi ma ve va cach tra cuu

  Scenario: Phan hoi thanh toan bi cham
    Given hanh khach da gui yeu cau thanh toan
      And ket qua giao dich chua duoc xac dinh
    When client het thoi gian cho phan hoi
    Then he thong khong tu y khang dinh giao dich thanh cong hay that bai
      And hanh khach nhan huong dan kiem tra lai trang thai
      And giao dich co the duoc truy vet de doi soat
~~~

Ngôn ngữ trong khối trên được viết không dấu để thuận tiện cho một số công cụ Gherkin; tài liệu nghiệp vụ vẫn nên dùng thuật ngữ tiếng Việt rõ ràng và được người liên quan xác nhận.

**Vai trò của từng bên khi xem scenario:**

- **Người dùng/UX:** “Sau timeout, hướng dẫn có khiến khách bấm trả tiền lần nữa và lo bị thu trùng không?”
- **BA/nghiệp vụ:** “Khi nào đơn được coi là đã thanh toán, khi nào vé thực sự có hiệu lực?”
- **Developer/đối tác:** “API và các trạng thái kỹ thuật có cung cấp đủ thông tin để đáp ứng?”
- **QA:** “Có những đường biên, lỗi mạng hoặc trường hợp đồng thời nào chưa có scenario?”
- **Vận hành/hỗ trợ:** “Nếu trạng thái chưa rõ, ai tra cứu, xử lý và báo lại cho khách?”
- **PO:** “Các tiêu chí này đã đủ để đạt kết quả người dùng cần trong phạm vi phát hành chưa?”

Cùng một kịch bản, mỗi bên có một loại câu hỏi bổ sung. Đó là giá trị của validation liên chức năng.

## 8. Quy trình tổ chức một buổi UAT có giá trị

**User Acceptance Testing (UAT)** là hoạt động đánh giá sản phẩm theo tiêu chí chấp nhận của người dùng/khách hàng/nghiệp vụ trong bối cảnh phù hợp, thường được tổ chức trước một quyết định bàn giao hoặc phát hành. **UAT là một cách thực hiện validation, nhưng validation rộng hơn UAT:** còn có khảo sát nhu cầu, prototype, thử nghiệm sớm và đánh giá kết quả sau phát hành.

### 8.1. Chuẩn bị trước buổi UAT

**Bước 1 – Chốt phạm vi và người có thẩm quyền.** PO xác định tính năng nào đang được xin chấp nhận, ai đại diện nghiệp vụ/người dùng và ai ký nhận kết quả. Nếu quyết định phát hành do bên khác chịu trách nhiệm, cần nói rõ.

**Bước 2 – Chốt tiêu chí chấp nhận.** BA, QA và PO rà soát hành trình chính, ngoại lệ, quy tắc tiền/trạng thái/quyền và tiêu chí phi chức năng liên quan. Ghi nguồn quy tắc và bên xác nhận.

**Bước 3 – Chuẩn bị dữ liệu và môi trường.** QA phối hợp developer/vận hành tạo đơn, tài khoản, quyền, trạng thái, API sandbox và dữ liệu trường hợp biên. Môi trường phải đủ giống bối cảnh mục tiêu cho loại kết luận muốn rút ra; đồng thời bảo đảm không phát sinh giao dịch hoặc thông báo thật ngoài ý định.

**Bước 4 – Chuẩn bị người tham gia.** Chọn đúng nhóm thực sự làm công việc. Giải thích mục tiêu buổi thử, cách ghi kết quả, kênh báo lỗi và ranh giới phạm vi. Không hướng dẫn chi tiết đến mức người dùng không còn phải tự tìm hiểu giao diện nếu mục tiêu là kiểm tính dễ dùng.

**Bước 5 – Chuẩn bị biểu mẫu bằng chứng.** Tối thiểu có ID trường hợp, tiêu chí liên quan, người chạy, phiên bản/môi trường, bước, dữ liệu, expected, actual, kết luận, lỗi liên quan và ghi chú.

### 8.2. Khi thực hiện

- **Người dùng/nghiệp vụ** thực hiện tác vụ, mô tả khó khăn và so sánh kết quả với mục tiêu.
- **QA** hỗ trợ tái hiện, ghi bằng chứng, phân biệt lỗi sản phẩm với dữ liệu hoặc test setup sai.
- **BA/PO** giải đáp quy tắc đang còn tranh cãi và ghi nhận nhu cầu mới.
- **Developer/đối tác** hỗ trợ phân tích lỗi tích hợp hoặc dữ liệu, tránh đổi sản phẩm ngay giữa buổi mà không có lưu vết.
- **Vận hành/hỗ trợ** kiểm trường hợp dịch vụ lỗi, truy vết và quy trình xử lý nếu nằm trong phạm vi.
- **Người phụ trách quyết định** xem kết quả toàn diện và tách lỗi bắt buộc sửa khỏi đề xuất cải tiến.

Một phát hiện như “khách không biết trạng thái sau timeout” có thể là **vấn đề validation** ngay cả khi màn hình đã làm đúng mockup. Cần ghi nhận vấn đề, tác động và hướng xử lý, không ép nó thành “người dùng dùng sai”.

### 8.3. Sau UAT

1. Phân loại kết quả: đạt, không đạt, chưa chạy, không kết luận; gắn với tiêu chí cụ thể.
2. Tách **defect**, **điểm chưa rõ yêu cầu** và **đề xuất cải tiến/phạm vi mới** theo quy ước thống nhất.
3. Đánh giá rủi ro và mức nghiêm trọng với nghiệp vụ, kỹ thuật, hỗ trợ, vận hành khi liên quan.
4. Giao chủ xử lý, xác định cách kiểm chứng lại và thời điểm cần kết quả.
5. Lập **biên bản xác nhận kết quả** có quyết định, căn cứ, tồn tại, rủi ro và người có thẩm quyền.
6. Lưu bằng chứng để khi quy tắc, dữ liệu hoặc phiên bản thay đổi vẫn truy vết được quyết định.

## 9. Mẫu bảng UAT và biên bản chấp nhận

### 9.1. Bảng trường hợp UAT

| ID | Tiêu chí | Dữ liệu/điều kiện | Expected | Actual/Bằng chứng | Trạng thái | Người xác nhận |
|---|---|---|---|---|---|---|
| UAT-01 | AC-01: hiển thị vé xác nhận | Đơn hợp lệ, giao dịch sandbox thành công | Có mã vé, trạng thái đã xác nhận | Mã vé thử T-101, ảnh chụp và bản ghi trạng thái | Pass | Đại diện nghiệp vụ |
| UAT-02 | AC-02: timeout dễ hiểu | Giả lập mất phản hồi thanh toán | Không khẳng định sai trạng thái, có hướng tra cứu | Thông báo “Thanh toán thất bại” dù trạng thái chưa xác định; video đính kèm | Fail | Người dùng đại diện và PO |
| UAT-03 | AC-04: phân quyền tra cứu | Tài khoản tổng đài đúng quyền và khách khác | Chỉ xem dữ liệu được phép | Dữ liệu thử, kết quả API và nhật ký truy cập | Pass | Hỗ trợ và chuyên gia bảo mật |
| UAT-04 | AC-05: phục hồi | Một thành phần thanh toán thử bị ngắt | Đơn không mất, có khả năng đối soát | Chưa chạy vì môi trường thử chưa hỗ trợ giả lập | Blocked | Vận hành |

**Các giá trị, ID và kết quả ở bảng là minh họa**, không mô tả một đợt UAT thực tế. Trong ví dụ này, UAT-02 fail và UAT-04 blocked nên **không thể kết luận mọi tiêu chí đã đạt**.

### 9.2. Bản ghi quyết định chấp nhận có thể kiểm toán

~~~text
Tính năng: Theo dõi trạng thái thanh toán và xác nhận vé
Phiên bản/môi trường: build thử 0.9.4, UAT sandbox
Phạm vi: AC-01 đến AC-06; nêu rõ các trường hợp ngoài phạm vi
Bên tham gia: đại diện hành khách, nghiệp vụ, PO, QA, developer, hỗ trợ, vận hành
Kết quả: 3 tiêu chí đủ bằng chứng đạt; 1 không đạt; 1 bị chặn; 1 chưa đánh giá
Điểm không đạt: thông báo timeout có thể khiến người dùng hiểu sai kết quả
Phạm vi chưa xác nhận: kết quả thử phục hồi khi thành phần tích hợp gặp lỗi
Rủi ro: khách thanh toán lại, tăng yêu cầu hỗ trợ, khó đối soát
Quyết định: CHƯA CHẤP NHẬN cho phát hành rộng
Hành động: sửa thông báo và luồng tra cứu; hoàn thiện môi trường thử phục hồi
Chủ xử lý: trưởng nhóm phát triển / người phụ trách vận hành
Chứng cứ phải bổ sung: kết quả UAT-02 và UAT-04 sau khi làm lại
Người quyết định: PO (theo thẩm quyền của dự án ví dụ)
Ngày, phiên bản tài liệu và đường dẫn chứng cứ: ghi khi thực hiện
~~~

Biên bản là **mẫu**, không phải tuyên bố rằng một vai trò bất kỳ có quyền miễn trừ các kiểm soát an toàn, bảo mật, hợp đồng hoặc pháp lý. Nếu rủi ro vượt quyền PO, cần chuyển đúng chủ sở hữu rủi ro hoặc cơ quan phê duyệt tương ứng.

### 9.3. Phân biệt ba lớp bằng chứng trước khi chấp nhận

- **Bằng chứng thực thi:** test nào được chạy, trên build nào, với dữ liệu và môi trường nào, kết quả ra sao?
- **Bằng chứng đáp ứng nhu cầu:** tác vụ thực tế có hoàn thành, người dùng có hiểu, quy trình nghiệp vụ có vận hành đúng không?
- **Bằng chứng ra quyết định:** rủi ro nào còn lại, tiêu chí nào chưa đạt, ai có quyền phê duyệt và chấp nhận điều kiện gì?

Chỉ có dòng “QA pass” hoặc “PO đồng ý” là **không đủ** để tái hiện hoặc kiểm tra căn cứ của một quyết định quan trọng.

## 10. Khi các bên bất đồng: cách ra quyết định dựa trên bằng chứng

Bất đồng là bình thường vì mỗi bên chịu tác động khác nhau. Chẳng hạn:

- **PO:** muốn mở bán sớm vì đã công bố lịch.
- **QA:** có bug timeout làm khách hiểu nhầm thanh toán thất bại.
- **Developer:** thay đổi câu chữ đơn giản, nhưng cần sửa cả cơ chế tra cứu để không diễn đạt sai trạng thái.
- **Hỗ trợ:** nếu phát hành, tổng đài sẽ phải xử lý nhiều khách thanh toán lại.
- **Vận hành:** chưa có cảnh báo khi trạng thái thanh toán lệch giữa hai dịch vụ.

Cách xử lý:

1. **Chuyển ý kiến thành failure cụ thể:** “Khách bị hiển thị thất bại dù kết quả chưa xác định.”
2. **Đưa bằng chứng:** video, request ID, trạng thái sandbox, test case và tần suất tái hiện trong điều kiện thử.
3. **Đánh giá rủi ro:** khả năng xảy ra, hậu quả tiền bạc, số khách chịu ảnh hưởng, khả năng phát hiện và khôi phục.
4. **Phân biệt giải pháp:** sửa trước release, giảm phạm vi ra mắt, bật feature flag, bổ sung tra cứu và hướng dẫn, hoặc dừng phát hành.
5. **Xác nhận quyền quyết định:** người chịu trách nhiệm chấp nhận rủi ro phải có thẩm quyền; không “bỏ qua” yêu cầu bắt buộc bằng thỏa thuận miệng.
6. **Ghi lại kết luận:** căn cứ, điều kiện, kế hoạch kiểm chứng, chủ phụ trách và thời hạn.

Đối với rủi ro có thể gây thu tiền trùng, mất dữ liệu hoặc lộ dữ liệu cá nhân, một số biện pháp phòng ngừa/kiểm soát có thể là **điều kiện không được bỏ qua** tùy hợp đồng, chính sách và quy định áp dụng. Không nên chỉ dựa vào điểm rủi ro nhân đơn giản để cho phép phát hành.

### 10.1. Khi yêu cầu thay đổi giữa UAT

Ví dụ người dùng đề xuất: “Sau thanh toán phải gửi cả SMS.” Đây có thể là:

- **Defect:** nếu kênh SMS đã nằm trong tiêu chí chấp nhận nhưng không hoạt động.
- **Khoảng trống yêu cầu:** nếu trước đó nhóm hiểu sai một nhu cầu thiết yếu.
- **Yêu cầu mới:** nếu tiêu chí đã được chốt không bao gồm SMS và nhu cầu mới chỉ xuất hiện bây giờ.

BA/PO và người dùng cần làm rõ tác động, chi phí, phạm vi và ưu tiên. QA cập nhật test khi quy tắc được chốt; developer đánh giá tính khả thi. **Không đổi điều kiện pass/fail một cách âm thầm** sau khi test đã chạy, vì sẽ làm mất tính truy vết.

## 11. Stakeholder nào quyết định test oracle?

**Test oracle** là cơ sở xác định hành vi mong đợi của một bài test. Oracle có thể đến từ yêu cầu nghiệp vụ, quy tắc, contract, invariant, tiêu chuẩn áp dụng hoặc ví dụ được xác nhận độc lập.

| Ví dụ oracle | Nguồn xác nhận phù hợp | Người có thể xây test |
|---|---|---|
| Ghế hết chỗ không được xác nhận cho hai đơn khác nhau. | Chủ sở hữu nghiệp vụ, BA; kỹ thuật xác nhận cách lưu trạng thái. | QA, developer. |
| Một trạng thái thanh toán “đang xác minh” phải được giải thích rõ. | PO, người dùng đại diện, UX, hỗ trợ. | QA, UX, tester thủ công. |
| Truy vấn đơn của khách khác phải bị chặn theo chính sách phân quyền. | Chủ sở hữu dữ liệu, bảo mật và yêu cầu hệ thống. | QA, security, developer. |
| Khi timeout, giao dịch có thể tra cứu và đối soát. | Nghiệp vụ/tài chính, vận hành, đối tác thanh toán, kỹ thuật. | QA, developer, SRE. |
| Thời gian phản hồi đạt ngưỡng đã thỏa thuận dưới tải cụ thể. | PO/khách hàng, vận hành, kỹ thuật. | Performance tester, SRE, developer. |

Nếu QA hỏi “API trả 202 hay 200 mới đúng?” mà không có hợp đồng hoặc quy tắc đã xác nhận, QA **không nên tự chọn expected theo cảm giác**. Nếu PO hỏi “API có thể xử lý hàng nghìn request đồng thời không?”, PO cần dữ liệu đo và tư vấn chuyên môn từ kỹ thuật, không tự đoán khả năng hệ thống.

### 11.1. Giữ oracle độc lập với mã sản phẩm

Một anti-pattern là dùng chính hàm cần kiểm thử để tạo expected:

~~~ts
// Ví dụ minh họa: assertion này không chứng minh quy tắc đúng.
const actual = calculateFare(order);
const expected = calculateFare(order);
expect(actual).toBe(expected);
~~~

Nó luôn so sánh một giá trị với chính nó (nếu không có yếu tố bất định). Thay vào đó, BA/nghiệp vụ cung cấp ví dụ đã xác nhận; QA/developer chuyển thành phép kiểm:

~~~ts
// Ví dụ minh họa, quy tắc được thống nhất:
// Giá vé cơ bản 200.000 VND, giảm 10%, không có phí bổ sung.
const order = { baseFareVnd: 200_000, discountRate: 0.10 };

const actual = calculateFare(order);
expect(actual).toBe(180_000);
~~~

Nếu hệ thống thật có thuế, phí, quy tắc làm tròn hoặc điều kiện ưu đãi, phải bổ sung vào expected dựa trên nghiệp vụ. **Không tự sửa expected để khớp actual** khi test fail.

## 12. Liên kết mục tiêu – tiêu chí – test – bằng chứng – quyết định

Một cách giữ sự tham gia của các bên có tính hệ thống là tạo **ma trận truy vết** cho các rủi ro quan trọng.

| Mục tiêu | Tiêu chí được duyệt | Test/bằng chứng | Chủ sở hữu tiêu chí | Trạng thái |
|---|---|---|---|---|
| Hành khách chắc chắn biết vé đã xác nhận | AC-01 | UAT-01, kiểm tra trạng thái vé sau sandbox payment | PO + đại diện người dùng tham vấn | Đủ bằng chứng |
| Khách không hiểu nhầm khi timeout | AC-02 | UAT-02, video quan sát và log giao dịch | PO + nghiệp vụ/hỗ trợ tham vấn | Chưa đạt |
| Không thu trùng cho cùng ý định | AC-03 | INT-PAY-RETRY-01, bản ghi giao dịch sandbox | Chủ sở hữu nghiệp vụ/tài chính | Cần đủ dữ liệu |
| Chỉ người có quyền xem được giao dịch | AC-04 | SEC-AUTH-02, bằng chứng phân quyền | Chủ sở hữu dữ liệu/bảo mật | Đủ bằng chứng |
| Có thể phục hồi và đối soát | AC-05 | OPS-RECOVERY-01, chạy diễn tập và log | Vận hành + nghiệp vụ tham vấn | Chưa chạy |

Lợi ích của truy vết:

- Mỗi test có **lý do tồn tại** gắn với mục tiêu hoặc rủi ro.
- Mỗi tiêu chí quan trọng có **bằng chứng** hoặc ghi rõ vì sao chưa có.
- Khi quy tắc thay đổi, nhóm biết test, tài liệu và vai trò nào cần cập nhật.
- Người ra quyết định nhìn thấy phần chưa được chứng minh, tránh suy diễn từ tỷ lệ pass tổng thể.
- Độ bao phủ được đánh giá theo **rủi ro và hành trình**, không chỉ số dòng code được thực thi.

Một bảng đạt 95% test pass vẫn có thể chưa chấp nhận được nếu 5% fail nằm ở thanh toán, quyền truy cập hoặc dữ liệu trọng yếu.

## 13. Một số sai lầm điển hình khi phối hợp xác nhận

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| “QA đã test nên QA phải ký chấp nhận nghiệp vụ.” | Người không có quyền/không đủ hiểu biết nghiệp vụ chịu quyết định sai phạm vi. | QA cung cấp bằng chứng; chủ sở hữu sản phẩm/nghiệp vụ quyết định theo phân quyền. |
| “PO đã duyệt mockup nên không cần hỏi người dùng.” | Bỏ sót khó khăn trong bối cảnh sử dụng thực. | Cho người dùng đại diện thử tác vụ sớm và theo dõi phản hồi sau release. |
| “Chỉ cần UAT vào cuối sprint/dự án.” | Phát hiện muộn nhu cầu sai, sửa tốn kém. | Validation liên tục từ discovery, ví dụ nghiệp vụ và prototype. |
| “Mỗi bên tự có danh sách tiêu chí riêng.” | Expected mâu thuẫn, lỗi bị tranh cãi, test không nhất quán. | Tập trung acceptance criteria có nguồn và người xác nhận. |
| “Tất cả test xanh nghĩa là sẵn sàng phát hành.” | Bỏ sót test blocked, rủi ro chưa kiểm, phục hồi và hỗ trợ. | Đánh giá kết quả theo rủi ro và điều kiện readiness riêng. |
| “Bản demo với dữ liệu đẹp chứng minh hệ thống phù hợp.” | Bỏ sót trạng thái lỗi, ngoại lệ, phân quyền và tải thực tế. | Dữ liệu/điều kiện đại diện; test biên, ngoại lệ và tình huống rủi ro. |
| “Ai cũng đồng ý bằng miệng, không cần bản ghi.” | Không truy vết được tiêu chí, ngoại lệ và thẩm quyền. | Lưu quyết định, bằng chứng, phiên bản và trách nhiệm. |
| “Người dùng góp ý mới trong UAT nghĩa là developer làm sai.” | Nhầm defect với nhu cầu mới; tạo tranh cãi. | Phân loại yêu cầu mới/khoảng trống/defect; xem lại phạm vi. |
| “Stakeholder càng đông ký duyệt càng an toàn.” | Chậm quyết định, trách nhiệm mờ nhạt. | Chọn đúng người tham vấn và một đầu mối quyết định cho mỗi phạm vi. |

## 14. Thực hành: lập kế hoạch xác nhận cho tính năng hoàn tiền

### Bối cảnh

Một nền tảng bán vé bổ sung tính năng **yêu cầu hoàn tiền**. Quy tắc ban đầu:

- Khách đã thanh toán có thể gửi yêu cầu hoàn trước thời hạn do nghiệp vụ quy định.
- Khi hoàn tiền được chấp nhận, hệ thống phải cập nhật trạng thái vé và gửi thông báo.
- Nhân viên hỗ trợ có thể tra cứu tình trạng để giải đáp cho khách.
- Khi cổng thanh toán chậm hoặc lỗi, giao diện không được báo sai rằng đã hoàn thành.

Nhóm có các vai trò: PO, BA, đại diện hành khách, nhân viên hỗ trợ, QA, developer, SRE và chuyên gia bảo mật.

### 14.1. Nhiệm vụ

1. Xác định **ai cung cấp yêu cầu**, **ai trực tiếp chạy kiểm chứng**, **ai được tham vấn** và **ai quyết định chấp nhận nghiệp vụ**.
2. Viết ít nhất **bốn acceptance criteria** có thể kiểm chứng, gồm một trường hợp ngoại lệ.
3. Chọn **hai tình huống UAT** và **hai tình huống kỹ thuật/tích hợp**, giải thích vì sao mỗi loại bằng chứng cần thiết.
4. Giả sử UAT pass luồng hoàn bình thường nhưng chưa thử được trường hợp cổng thanh toán timeout. Bạn có chấp nhận phát hành không? Cần bổ sung gì trước quyết định?
5. Giả sử QA và PO bất đồng: QA phát hiện màn hình ghi “Đã hoàn tiền” dù đối tác mới xác nhận tiếp nhận yêu cầu; PO nói “người dùng muốn thông báo đơn giản”. Hãy trình bày cách làm rõ bằng chứng, rủi ro và quyền quyết định.

### 14.2. Gợi ý lời giải

**Phân vai:** BA/chủ sở hữu nghiệp vụ làm rõ thời hạn, điều kiện chấp nhận, trạng thái và đối soát; người dùng đại diện và hỗ trợ kiểm thông báo/trải nghiệm; QA thiết kế/chạy test và tổng hợp bằng chứng; developer kiểm logic và hợp đồng với đối tác; SRE kiểm giám sát/khôi phục; bảo mật đánh giá truy cập dữ liệu hoàn tiền. PO chịu trách nhiệm chấp nhận kết quả nghiệp vụ trong **phạm vi thẩm quyền đã được tổ chức giao**. Release owner có thể cần phê duyệt triển khai riêng.

**Ví dụ tiêu chí:**

| ID | Tiêu chí chấp nhận | Ai xác nhận ý nghĩa |
|---|---|---|
| RF-01 | Người đủ điều kiện gửi được yêu cầu hoàn và nhận mã để theo dõi. | PO, BA, người dùng đại diện. |
| RF-02 | Người không đủ điều kiện được giải thích lý do theo quy tắc, không tạo yêu cầu hoàn hợp lệ trái quy trình. | BA/nghiệp vụ, hỗ trợ, PO. |
| RF-03 | Khi đối tác chỉ xác nhận **tiếp nhận** yêu cầu, hệ thống chưa hiển thị như đã **chi tiền hoàn tất**. | Nghiệp vụ/tài chính, PO, người dùng, đối tác. |
| RF-04 | Khi nhận bằng chứng hoàn tiền hoàn tất, vé và trạng thái hoàn được cập nhật nhất quán theo quy trình đã duyệt. | Nghiệp vụ/tài chính, kỹ thuật, hỗ trợ. |
| RF-05 | Người không có quyền không thể truy vấn thông tin hoàn tiền thuộc người khác. | Chủ sở hữu dữ liệu/bảo mật. |
| RF-06 | Khi timeout, hệ thống giữ trạng thái có thể đối soát và có hướng tra cứu/hỗ trợ rõ ràng. | Nghiệp vụ, hỗ trợ, vận hành, PO. |

**UAT đề xuất:** (1) khách đủ điều kiện gửi yêu cầu hoàn, tra cứu và hiểu từng trạng thái; (2) khách không đủ điều kiện hoặc gặp timeout có thể hiểu lý do và biết bước tiếp theo. Quan sát thực tế với người dùng và nhân viên hỗ trợ, không chỉ xem HTTP status.

**Kiểm thử tích hợp đề xuất:** (1) đối tác trả trạng thái “đã tiếp nhận” trước khi hoàn tất, ứng dụng giữ trạng thái trung gian đúng; (2) retry khi timeout không tạo hai yêu cầu hoàn không hợp lệ hoặc hai khoản hoàn cho cùng giao dịch theo contract. Bằng chứng cần trạng thái API, dữ liệu thử, mã tương quan và kết quả đối soát sandbox.

**Quyết định khi thiếu test timeout:** Chưa đủ bằng chứng để kết luận toàn bộ tính năng an toàn. Đánh giá mức rủi ro, yêu cầu môi trường thử hoặc bằng chứng thay thế phù hợp; chủ sở hữu quyết định theo thẩm quyền và chính sách bắt buộc. Có thể đề xuất giới hạn phạm vi phát hành, nhưng chỉ nếu biện pháp giảm thiểu và quyền chấp nhận rủi ro được xác nhận rõ.

**Khi PO và QA bất đồng:** Thu thập hợp đồng đối tác chứng minh trạng thái “tiếp nhận” khác “hoàn tất”; dùng giao dịch thử để xác định actual; cho người dùng/hỗ trợ đánh giá khả năng hiểu; phân tích khả năng khách hành động sai khi tin tiền đã hoàn. Thống nhất câu chữ theo trạng thái thật, cập nhật acceptance criteria và test; đưa rủi ro không được giải quyết tới đúng người có thẩm quyền thay vì chỉ tranh luận về cách dùng từ.

### 14.3. Câu hỏi tự kiểm tra

1. Vì sao QA có thể báo test pass nhưng PO vẫn chưa chấp nhận kết quả?
2. UAT có đồng nghĩa với toàn bộ validation không? Vì sao?
3. Trong RACI, khác nhau giữa **R** và **A** là gì?
4. Khi ai đó nói “giao diện khó hiểu”, cần thêm dữ liệu gì để biến nhận xét thành bằng chứng sử dụng được?
5. Đối với một bài kiểm thử quy tắc hoàn tiền, ai giúp xác định oracle và ai giúp tự động hóa kiểm chứng?
6. Phải xử lý thế nào khi hai stakeholder đưa ra expected mâu thuẫn?
7. Chấp nhận tính năng nghiệp vụ và phê duyệt phát hành có thể do hai người khác nhau không?
8. Tại sao bằng chứng từ sandbox thành công chưa tự động chứng minh hệ thống chạy tốt ở lưu lượng sản xuất?

**Định hướng trả lời:** (1) Test chỉ xác minh trong phạm vi đã chạy; còn nhu cầu, ngoại lệ, điều kiện vận hành, rủi ro. (2) Không; validation có thể diễn ra từ khám phá nhu cầu đến đo kết quả sau release. (3) R làm công việc, A chịu trách nhiệm cuối cho đầu ra/quyết định. (4) Tác vụ, người dùng đại diện, điều kiện sử dụng, quan sát, mức tác động và tiêu chí đánh giá. (5) BA/nghiệp vụ/chủ sở hữu quy tắc xác nhận oracle; QA/developer hiện thực hóa test. (6) Nêu mâu thuẫn thành ví dụ, xác nhận nguồn quy tắc và thẩm quyền, ghi thay đổi/phiên bản rồi cập nhật test. (7) Có, theo phân quyền tổ chức. (8) Môi trường, dữ liệu, tải, phụ thuộc và hành vi vận hành có thể khác; cần bằng chứng phù hợp phạm vi kết luận.

## 15. Checklist khi mời các bên liên quan xác nhận kết quả

- [ ] Đã nêu rõ **người dùng nào**, **công việc nào** và **kết quả thực tế nào** cần đạt?
- [ ] Đã phân biệt mục tiêu validation với các phép verification kỹ thuật?
- [ ] Đã có **đại diện người dùng và nghiệp vụ phù hợp**, không chỉ đại diện quản lý?
- [ ] Đã xác định chủ sở hữu yêu cầu, test oracle và người có quyền chấp nhận?
- [ ] Các chuyên gia liên quan (vận hành, hỗ trợ, bảo mật, đối tác...) đã được tham vấn theo rủi ro?
- [ ] Tiêu chí chấp nhận có điều kiện, ngoại lệ và kết quả mong đợi quan sát được?
- [ ] Từng rủi ro trọng yếu có test condition, người phụ trách và bằng chứng tương ứng?
- [ ] Dữ liệu, tài khoản, thiết bị, cấu hình và môi trường UAT đủ đại diện?
- [ ] Đã phân biệt kết quả pass/fail/blocked với quyết định accepted/rejected/deferred?
- [ ] Có biên bản ghi phạm vi, phiên bản, kết quả, lỗi chưa xử lý và phần chưa test?
- [ ] Nếu có bất đồng, đã ghi nguồn quy tắc, phân tích rủi ro và xác định cấp quyết định?
- [ ] Có cơ chế phản hồi sau phát hành để kiểm tra liệu sản phẩm thực sự đạt mục tiêu?

---

**Ghi nhớ:** **Validation không phải chữ ký của một người hay tổng số bài test pass.** Người dùng làm rõ trải nghiệm; nghiệp vụ xác định quy tắc và giá trị; PO điều phối mục tiêu và quyết định trong phạm vi được giao; QA cung cấp bằng chứng kiểm thử; developer và vận hành giải thích khả năng kỹ thuật, sẵn sàng triển khai và phục hồi; các chuyên gia bảo mật, hỗ trợ hoặc đối tác đóng góp những ràng buộc liên quan. Khi **mục tiêu → tiêu chí chấp nhận → test → bằng chứng → quyết định** được liên kết với đúng người, nhóm có cơ sở để xác nhận rằng sản phẩm không chỉ chạy đúng mà còn phục vụ đúng nhu cầu.
