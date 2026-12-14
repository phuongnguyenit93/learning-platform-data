# Chi phí phát hiện lỗi, sửa lỗi và phòng ngừa lỗi

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) phân biệt chi phí phát hiện, sửa và phòng ngừa lỗi; (2) giải thích vì sao chi phí thực tế của một defect vượt quá thời gian sửa mã; (3) phân loại chi phí chất lượng theo phòng ngừa, đánh giá, thất bại nội bộ và thất bại bên ngoài; (4) ước lượng lợi ích của kiểm thử theo rủi ro; (5) lựa chọn hoạt động ngăn lỗi, phát hiện lỗi và giảm tác động phù hợp với bối cảnh; (6) theo dõi chi phí và chất lượng mà không phụ thuộc máy móc vào số lượng bug.

Trong mô-đun **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure* đến *verification – validation*, các cấp độ và loại kiểm thử, thiết kế test case, chuẩn bị dữ liệu và môi trường, kiểm thử thủ công/tự động, ghi nhận lỗi và đánh giá độ bao phủ theo rủi ro. Bài học này thuộc chương **Chất lượng và rủi ro**, trả lời câu hỏi thực tế: **nên đầu tư bao nhiêu công sức để ngăn lỗi, tìm lỗi và sửa lỗi, và đầu tư ở đâu để giảm tổn thất tổng thể?**

## 1. Một lỗi nhỏ trong mã có thể tạo chi phí lớn

Một hệ thống bán hàng áp mã khuyến mãi **GIAM10**: đơn từ 500.000 đồng trở lên được giảm 10%, tối đa 100.000 đồng, mỗi khách dùng một lần. Lập trình viên viết nhầm điều kiện `total > 500000` thay vì `total >= 500000`.

Cùng một defect này có thể được phát hiện theo nhiều cách:

- **Ngay khi review yêu cầu hoặc code:** người review so sánh điều kiện với quy tắc “từ 500.000 đồng trở lên”, góp ý sửa một toán tử, sau đó cập nhật test.
- **Ở bước kiểm thử trước phát hành:** tester gặp đơn đúng 500.000 đồng không được giảm; đội phải ghi lỗi, tái hiện, tìm nguyên nhân, sửa, kiểm thử hồi quy và phối hợp đưa bản sửa vào nhánh phát hành.
- **Sau khi triển khai:** khách đủ điều kiện không nhận khuyến mãi; bộ phận hỗ trợ xử lý khiếu nại; nghiệp vụ đánh giá các đơn bị ảnh hưởng, cân nhắc bù ưu đãi; kỹ thuật tìm lỗi, triển khai bản vá, đối soát và theo dõi tái diễn.

Ở cả ba trường hợp, thay đổi mã có thể chỉ mất vài phút. **Thứ làm chi phí tăng là số người, hệ thống, dữ liệu, khách hàng và quyết định bị liên đới.** Vì vậy cần tách chi phí kỹ thuật trực tiếp khỏi tác động nghiệp vụ và chi phí cơ hội.

> **Ý chính:** “Sửa một dòng code” không đồng nghĩa “chi phí lỗi bằng thời gian sửa một dòng code”. Tùy bối cảnh, một số lỗi phát hiện muộn vẫn sửa rất rẻ; nhiều lỗi khác đắt lên do dữ liệu thật, tích hợp, quy trình phát hành và hậu quả với khách hàng.

## 2. Làm rõ các khái niệm trước khi tính chi phí

Trong kiểm thử, lỗi được nhắc đến ở các mức khác nhau:

| Khái niệm | Diễn giải | Ví dụ |
|---|---|---|
| **Error – sai sót của con người** | Nhầm lẫn khi hiểu yêu cầu, thiết kế, lập trình, kiểm thử hoặc cấu hình. | Hiểu câu “từ 500.000 đồng” thành “lớn hơn 500.000 đồng”. |
| **Defect/Fault – khiếm khuyết** | Sai lệch trong yêu cầu, thiết kế, mã, cấu hình hoặc tài liệu, có thể gây kết quả sai. | Điều kiện code dùng `>` thay cho `>=`. |
| **Failure – hành vi sai khi chạy** | Hệ thống thể hiện kết quả khác với mong đợi khi gặp điều kiện kích hoạt. | Đơn có tổng đúng 500.000 đồng bị từ chối ưu đãi. |
| **Incident – sự cố ghi nhận được** | Một tình huống cần điều tra hoặc ứng phó trong sử dụng/vận hành; có thể do defect, hạ tầng, dữ liệu hoặc tác nhân khác. | Bộ phận hỗ trợ nhận hàng loạt phản ánh về mã khuyến mãi không áp dụng. |

**Chi phí phát hiện lỗi** là nguồn lực để nhận biết và xác nhận vấn đề: review, kiểm thử, quan sát sản xuất, cảnh báo, phân tích log, tái hiện. **Chi phí sửa lỗi** gồm điều tra nguyên nhân, sửa đổi, kiểm chứng bản sửa, triển khai và xử lý hậu quả. **Chi phí phòng ngừa lỗi** là đầu tư làm giảm khả năng xuất hiện defect hoặc failure trong tương lai: làm rõ yêu cầu, thiết kế đơn giản và an toàn, đào tạo, chuẩn lập trình, review, công cụ phân tích tĩnh, quy trình quản lý thay đổi.

Ba loại có thể giao nhau trong thực tế. Một test biên vừa *phát hiện* defect hiện tại, vừa *phòng ngừa tái diễn* khi được giữ làm regression test. Phân loại nên dựa vào **mục đích của hoạt động tại thời điểm chi tiêu**, ghi rõ quy ước để tránh tính cùng khoản tiền hai lần.

Phân biệt thêm:

- **Sửa defect**: thay đổi hệ thống nhằm loại bỏ nguyên nhân của hành vi sai.
- **Khắc phục hậu quả**: bồi hoàn, điều chỉnh dữ liệu, hỗ trợ khách hàng, đối soát hoặc phục hồi dịch vụ.
- **Giảm thiểu rủi ro**: đặt giới hạn, giám sát, canary release, feature flag, rollback hay kiểm soát vận hành để giảm xác suất hoặc tác động của failure.

Giảm thiểu rủi ro có thể cần thiết trước khi sửa dứt điểm và cũng có chi phí riêng.

## 3. Khung Cost of Quality: nhìn tổng chi phí chất lượng

Một cách tổ chức chi phí phổ biến là mô hình **Cost of Quality (CoQ)**, chia chi phí thành bốn nhóm. Trong thực hành, nhóm phòng ngừa và đánh giá thường được gọi là *cost of conformance* (chi phí để đạt sự phù hợp); các tổn thất do sai lỗi là *cost of nonconformance* (chi phí do không đạt sự phù hợp).

| Nhóm | Câu hỏi | Hoạt động/ví dụ trong phần mềm |
|---|---|---|
| **Prevention – phòng ngừa** | Đầu tư gì để giảm khả năng tạo ra lỗi? | Làm rõ acceptance criteria; review thiết kế; hướng dẫn coding; đào tạo; cải thiện kiến trúc; phân tích rủi ro trước triển khai. |
| **Appraisal – đánh giá/phát hiện** | Đầu tư gì để kiểm chứng và tìm ra vấn đề? | Code review nhằm phát hiện sai sót; unit/API/UI test; kiểm thử thủ công; kiểm thử hiệu năng và bảo mật; thiết lập dữ liệu test; báo cáo chất lượng. |
| **Internal failure – thất bại nội bộ** | Khiếm khuyết được phát hiện trước khi ảnh hưởng người dùng mục tiêu gây chi phí gì? | Debug, sửa mã, chạy lại CI, kiểm thử hồi quy, làm lại tài liệu, hoãn release, xử lý môi trường test không đạt. |
| **External failure – thất bại bên ngoài** | Khiếm khuyết thoát ra sử dụng thực tế gây tổn thất gì? | Khiếu nại, hỗ trợ, hoàn tiền, thất thoát giao dịch, mất dữ liệu, điều tra sự cố, downtime, bồi thường, mất uy tín hoặc xử lý pháp lý nếu phát sinh. |

**Tổng chi phí chất lượng trong phạm vi đo**:

\[
CoQ = C_{prevention} + C_{appraisal} + C_{internal\ failure} + C_{external\ failure}
\]

Đây là **khung hạch toán để ra quyết định**, không phải phương trình nói rằng mọi phần chi phí có thể đo chính xác hoặc độc lập. Ví dụ code review có cả tác dụng hướng dẫn (phòng ngừa) và tìm bug (đánh giá); nhóm cần một quy ước nhất quán để phân bổ hoặc ghi vào một nhóm chính, tránh cộng trùng.

Chi phí thường có hai phần:

1. **Trực tiếp, dễ quan sát:** giờ công kỹ sư, tester, vận hành; hạ tầng test; chi phí công cụ; hoàn tiền; thời gian dịch vụ gián đoạn.
2. **Gián tiếp, khó quy đổi:** mất niềm tin, giảm khả năng chuyển đổi, chậm tính năng mới, chi phí phối hợp, gián đoạn công việc và tác động dài hạn tới hình ảnh thương hiệu.

Không nên đưa con số tiền cụ thể cho phần khó đo khi chưa có cơ sở. Có thể ghi **khoảng ước lượng**, giả định và mức độ tin cậy thay vì tạo độ chính xác giả.

### Tại sao tổng chi phí có thể giảm dù ngân sách kiểm thử tăng?

Một dự án đầu tư thêm vào review, test và môi trường ổn định có thể làm tăng `C_prevention + C_appraisal` trước mắt nhưng giảm `C_internal_failure + C_external_failure` lớn hơn. Tuy nhiên, **kiểm thử nhiều không mặc nhiên tiết kiệm**: test trùng lặp, môi trường giả lập thiếu thực tế, kiểm thử giao diện mong manh hoặc cảnh báo báo sai cũng làm tăng chi phí mà ít giảm rủi ro.

Mục tiêu không phải tối thiểu hóa mọi khoản chi riêng lẻ. Mục tiêu là **giảm tổng tổn thất kỳ vọng**, đồng thời đáp ứng các yêu cầu chất lượng và ràng buộc bắt buộc.

## 4. Chi phí phát hiện lỗi gồm những gì?

“Chạy một test case” chỉ là một bước nhỏ trong phát hiện lỗi. Chi phí phát hiện thường gồm:

| Hoạt động | Nguồn lực cần tính | Ghi chú |
|---|---|---|
| Phân tích yêu cầu và xác định phạm vi | BA, PO, QA, developer; thời gian làm rõ quy tắc và rủi ro | Có thể vừa là phòng ngừa vừa là đánh giá; ghi theo quy ước. |
| Thiết kế test | Xác định test condition, test case, oracle, dữ liệu biên, phân vùng tương đương | Cần biết kết quả đúng trước khi so sánh. |
| Chuẩn bị môi trường và dữ liệu | Tạo tài khoản, dữ liệu, tích hợp sandbox, quyền truy cập, seed/reset | Môi trường lỗi làm hỏng bằng chứng. |
| Thực thi | Công lao động hoặc chi phí chạy CI, thiết bị, hạ tầng, dịch vụ thử nghiệm | Chạy tự động không có nghĩa là không tốn chi phí. |
| Phân tích kết quả | Điều tra test fail, phân biệt lỗi sản phẩm với lỗi test, flaky test, cấu hình | False positive có thể khiến cả nhóm mất thời gian. |
| Ghi nhận và tái hiện | Bug report, log, screenshot, video, request ID, bước tái hiện | Thiếu dữ liệu tái hiện làm tăng thời gian sửa. |
| Duy trì bộ test | Cập nhật assertion, dữ liệu, hợp đồng API, dọn test không còn phù hợp | Chi phí lặp lại xuyên suốt vòng đời sản phẩm. |

Các chi phí ít được để ý:

- **False negative:** test pass dù hệ thống có vấn đề do assertion quá yếu hoặc dữ liệu chưa chạm điều kiện kích hoạt.
- **False positive:** test báo fail vì test/environment, khiến developer điều tra sai hướng.
- **Flaky test:** cùng đầu vào và phiên bản nhưng kết quả không ổn định do timing, dữ liệu chia sẻ hoặc phụ thuộc hạ tầng.
- **Độ trễ phản hồi:** test chạy rất lâu khiến developer chuyển ngữ cảnh, chậm tích hợp thay đổi, hoặc bỏ qua cảnh báo.

Một bộ test có chất lượng không được đánh giá đơn thuần bằng **số lượng test**. Cần xem test phát hiện được rủi ro đáng kể hay không, chạy đúng lúc, kết quả có đáng tin, và có dễ bảo trì hay không.

## 5. Chi phí sửa lỗi vượt xa thời gian chỉnh sửa mã

Sau khi xác nhận defect, công việc sửa có thể trải qua chuỗi sau:

~~~mermaid
flowchart TD
    A["Nhận tín hiệu lỗi"] --> B["Tái hiện và đánh giá ảnh hưởng"]
    B --> C["Khoanh vùng nguyên nhân gốc"]
    C --> D["Thiết kế và triển khai bản sửa"]
    D --> E["Review, test bản sửa và hồi quy"]
    E --> F["Tích hợp, triển khai, theo dõi"]
    F --> G["Đối soát và xử lý hậu quả nếu có"]
    G --> H["Rút kinh nghiệm, bổ sung phòng ngừa"]
~~~

Mỗi bước có thể tiêu tốn công sức của nhiều vai trò: developer, tester, SRE, BA, PO, chăm sóc khách hàng, kế toán đối soát, bảo mật hoặc pháp chế tùy sự cố. Ví dụ:

- **Chẩn đoán:** Có log hay không? Có dữ liệu tái hiện được không? Defect có liên quan phiên bản, cấu hình, timezone, tải đồng thời hay dữ liệu lịch sử?
- **Sửa và hồi quy:** Bản sửa có gây lỗi cho các quy tắc khuyến mãi khác? Có phải kiểm thử lại thanh toán và hoàn tiền?
- **Phát hành:** Có phải hotfix, dừng phát hành, xin phê duyệt, rollback hoặc triển khai ngoài giờ?
- **Dữ liệu:** Cần sửa các bản ghi đã tạo sai, chạy migration, đối soát hoặc khôi phục backup?
- **Bên ngoài:** Có khách hàng bị tác động? Cần liên hệ, hỗ trợ, điều chỉnh quyền lợi hay thông báo theo nghĩa vụ áp dụng?

Đặc biệt, **sửa mã đúng** và **khắc phục sự cố đã xảy ra** là hai đầu việc khác nhau. Bản vá không tự hoàn tiền cho khách hoặc phục hồi dữ liệu đã thất lạc.

### 5.1. Phân biệt severity, priority và chi phí

- **Severity – mức nghiêm trọng:** failure ảnh hưởng nặng đến hoạt động, dữ liệu, an toàn, quyền riêng tư hay trải nghiệm đến mức nào.
- **Priority – mức ưu tiên xử lý:** nên xử lý sớm đến đâu, xét mức nghiêm trọng, khả năng gặp, số người ảnh hưởng, thời điểm phát hành, ràng buộc và biện pháp tạm thời.
- **Cost – chi phí:** cần bao nhiêu nguồn lực để tìm, sửa và xử lý tác động, cộng chi phí cơ hội.

Chúng không tương đương. Lỗi hiếm nhưng gây mất dữ liệu có severity cao; lỗi làm hỏng nút mua hàng ở chiến dịch đang chạy có priority rất cao; sửa một lỗi nghiêm trọng có thể ít giờ code nhưng tổn thất bên ngoài lớn.

### 5.2. Vì sao phát hiện muộn *thường* tốn kém hơn?

Một defect có thể đi qua nhiều tầng: yêu cầu → thiết kế → mã → tích hợp → kiểm thử → phát hành → sử dụng. Khi chưa được phát hiện, các thành phần và quyết định mới có thể dựa trên giả định sai, khiến:

1. **Phạm vi sửa mở rộng:** nhiều module, giao diện, dữ liệu hoặc tài liệu cần điều chỉnh.
2. **Số phiên bản chịu ảnh hưởng tăng:** phải đưa bản vá cho nhiều nhánh hoặc môi trường.
3. **Khả năng tái hiện giảm:** môi trường sản xuất phức tạp, dữ liệu khó sao chép, thiếu khả năng quan sát.
4. **Chi phí phối hợp tăng:** cần tham gia nhiều nhóm, quy trình khẩn cấp hoặc xử lý khách hàng.
5. **Hậu quả tích lũy:** sai lệch dữ liệu, giao dịch, báo cáo và uy tín có thể đã phát sinh.

**Không tồn tại hệ số “lỗi lên production luôn đắt gấp 10, 100 lần” áp dụng cho mọi hệ thống.** Chi phí phụ thuộc loại defect, ngữ cảnh kích hoạt, kiến trúc, khả năng quan sát, quy trình release và phạm vi ảnh hưởng. Có lỗi đánh máy sau phát hành sửa rất nhanh; có lỗi logic được phát hiện trong review nhưng phải đổi kiến trúc lớn. Sử dụng số liệu lịch sử của chính đội và khoảng ước lượng sẽ hữu ích hơn một hệ số chung.

## 6. Chi phí phòng ngừa: đầu tư để giảm lỗi ngay từ nguyên nhân

Phòng ngừa khác với chỉ “thêm test”. Test nhằm *phát hiện* sự sai khác; phòng ngừa mạnh hơn khi làm cho sai khác ít có khả năng được tạo ra.

| Nguồn lỗi thường gặp | Phòng ngừa phù hợp | Cơ chế giảm rủi ro |
|---|---|---|
| Yêu cầu mơ hồ, điều kiện biên bị bỏ sót | Example mapping, ba bên PO–Dev–QA trao đổi trước khi xây, acceptance criteria có ví dụ | Giảm hiểu sai về hành vi cần làm. |
| Thiết kế luồng trạng thái thiếu trường hợp ngoại lệ | Review thiết kế, mô hình trạng thái, phân tích timeout/retry, threat modeling khi phù hợp | Phát hiện giả định thiếu hoặc nguy hiểm trước khi triển khai. |
| Lỗi lập trình lặp đi lặp lại | Coding convention, lint, type checking, static analysis, code review tập trung rủi ro | Giảm lỗi cú pháp, kiểu dữ liệu, sai sót phổ biến và phát hiện sai lệch sớm. |
| Thành phần tích hợp không thống nhất hợp đồng | Hợp đồng API rõ ràng, contract testing, quản lý phiên bản, sandbox nhất quán | Giảm mismatch khi các nhóm phát hành độc lập. |
| Dữ liệu và cấu hình khác biệt giữa môi trường | Quản lý cấu hình bằng mã khi phù hợp, dữ liệu test đại diện, migration review | Giảm lỗi do môi trường và đường dữ liệu đặc biệt. |
| Regression sau mỗi thay đổi | Bộ test tự động có assertion tốt, pipeline phản hồi nhanh, ranh giới module rõ | Không ngăn mọi defect mới nhưng hạn chế lỗi cũ tái diễn/lọt qua. |
| Không thấy sự cố trong vận hành | Observability, cảnh báo hướng theo hành vi nghiệp vụ, canary/rollback | Giảm thời gian phát hiện và phạm vi tác động; đây là biện pháp giảm thiểu hậu quả, không hoàn toàn là ngăn defect. |

Ví dụ quy tắc khuyến mãi nên được làm rõ bằng **bảng quyết định** trước khi code:

| Tổng trước giảm | Mã còn hạn | Khách còn lượt | Kết quả mong đợi |
|---:|---|---|---|
| 499.999 đồng | Có | Có | Không áp dụng vì chưa đủ giá trị tối thiểu. |
| 500.000 đồng | Có | Có | Áp dụng giảm 10% nếu các điều kiện khác đều hợp lệ. |
| 600.000 đồng | Không | Có | Từ chối vì hết hạn; tổng tiền không đổi. |
| 600.000 đồng | Có | Không | Từ chối vì đã hết lượt; tổng tiền không đổi. |
| 2.000.000 đồng | Có | Có | Giảm tối đa 100.000 đồng nếu không có điều kiện giới hạn khác. |

Việc viết bảng giúp cả nghiệp vụ, developer và tester thấy sớm điều kiện `>=`, mức trần, điều kiện hết hạn và lượt sử dụng. Có thể biến các dòng thành test case, nhưng giá trị phòng ngừa xuất hiện **ngay khi nhóm thống nhất cách hiểu**.

## 7. Ví dụ đầy đủ: cùng một defect, ba thời điểm phát hiện

**Giả định minh họa**, đơn vị tiền là **triệu đồng (trđ)**; các số không phải số liệu chuẩn ngành. Khi triển khai thực tế phải thay bằng giờ công, đơn giá, dữ liệu vận hành và tổn thất ước lượng của tổ chức.

Defect: đơn hàng đúng 500.000 đồng không được giảm 10%. Nhóm so sánh ba kịch bản giả định với cùng lỗi nền tảng:

| Hạng mục chi phí | A. Phát hiện trong review | B. Phát hiện ở test trước release | C. Phát hiện sau release |
|---|---:|---:|---:|
| Phát hiện, tái hiện, phân tích | 0,4 | 1,5 | 3,0 |
| Sửa mã, review, hồi quy | 0,6 | 2,5 | 4,0 |
| Phối hợp phát hành và theo dõi | 0,0 | 0,5 | 3,0 |
| Hỗ trợ, đối soát, bù ưu đãi | 0,0 | 0,0 | 10,0 |
| **Tổng giả định** | **1,0** | **4,5** | **20,0** |

Diễn giải:

- Bảng chỉ mô tả chi phí **phát hiện và xử lý khiếm khuyết cụ thể trong mỗi kịch bản**, không tính toàn bộ ngân sách review/test vốn phát sinh kể cả khi không có lỗi.
- Chi phí triển khai và hậu quả ở C tăng vì khách hàng đã bị ảnh hưởng; với lỗi không gây tác động thực tế, tổng C có thể thấp hơn đáng kể.
- Không nên kết luận “mọi lỗi ở sản xuất đắt gấp 20 lần review” từ ví dụ. Tỉ lệ **20/1** chỉ là kết quả từ các giả định minh họa trong bảng.
- Để đánh giá lợi ích **đầu tư thêm** vào phòng ngừa hoặc test, phải tính cả chi phí đầu tư phát sinh ở mọi lần chạy, kể cả khi không phát hiện defect, và xác suất thực sự tìm được lỗi.

### 7.1. Chất lượng từ ba góc nhìn

- **Người dùng:** không bị mất quyền lợi khuyến mãi, có thông báo dễ hiểu và được hỗ trợ khi xảy ra vấn đề.
- **Nghiệp vụ:** doanh thu, chi phí bù ưu đãi, quy tắc chương trình, số đơn ảnh hưởng và hoạt động đối soát được kiểm soát.
- **Đội phát triển:** thời gian tìm nguyên nhân, chất lượng log, mức phụ thuộc code, test hồi quy và thời gian đưa bản sửa tới sản xuất.

Một phép đo chỉ đếm số giờ developer sửa code sẽ bỏ sót chi phí của hai nhóm còn lại.

## 8. Ước lượng quyết định đầu tư bằng rủi ro và chi phí kỳ vọng

Trong điều kiện thông tin không hoàn hảo, dùng **expected loss – tổn thất kỳ vọng** để so sánh lựa chọn:

\[
E[L] = P(\text{sự kiện gây tổn thất}) \times E[\text{tổn thất}\mid\text{sự kiện}]
\]

Đây là phép ước lượng để thảo luận, **không phải dự đoán chắc chắn**. Khi có nhiều kịch bản, tính xác suất và tác động cho từng kịch bản phù hợp, tránh cộng trùng hậu quả. Rủi ro pháp lý, an toàn, riêng tư hoặc nghĩa vụ bắt buộc phải được xem xét riêng; không được tự động bỏ qua chỉ vì giá trị kỳ vọng bằng tiền thấp.

### 8.1. Mô hình đơn giản cho một biện pháp phát hiện lỗi

Giả sử:

- Xác suất tồn tại một defect gây hậu quả đáng kể trong phần thay đổi sắp phát hành: **8%**.
- Một bài kiểm thử tích hợp mới có khả năng phát hiện defect đó trước release, **nếu defect tồn tại**: **70%**.
- Nếu defect lọt sản xuất, ước lượng chi phí khắc phục cộng tổn thất: **135 trđ**.
- Nếu test phát hiện sớm, chi phí xử lý lỗi trước release: **4 trđ**.
- Chi phí thiết kế, chạy và bảo trì ban đầu của bài test: **3 trđ** trong phạm vi quyết định này.

Trong mô hình một lỗi, giả định các giá trị trên đã bao gồm các chi phí liên quan và test không tạo chi phí phát sinh đáng kể khác:

\[
\begin{aligned}
P(\text{phát hiện sớm}) &= 0{,}08 \times 0{,}70 = 0{,}056\\
\text{Lợi ích kỳ vọng trước chi phí test}
 &= 0{,}056 \times (135 - 4)\\
 &= 7{,}336 \text{ trđ}\\
\text{Lợi ích kỳ vọng ròng} &= 7{,}336 - 3 = 4{,}336 \text{ trđ}.
\end{aligned}
\]

Theo **các giả định này**, thêm test có lợi ích kỳ vọng dương. Nếu xác suất defect hoặc hiệu quả phát hiện thấp hơn nhiều, kết quả có thể đảo chiều. Bài toán cũng chưa tính các lợi ích lâu dài khi tái sử dụng test cho lần phát hành sau; muốn tính cần bổ sung chi phí bảo trì và rủi ro của từng lần.

### 8.2. Điểm hòa vốn để kiểm tra giả định

Với:

- `p`: xác suất có defect thuộc loại đang xét;
- `d`: xác suất biện pháp phát hiện defect trước khi gây tác động, nếu defect tồn tại;
- `L_late`: chi phí nếu phát hiện muộn;
- `L_early`: chi phí xử lý nếu phát hiện sớm;
- `C_control`: chi phí của biện pháp;

một điều kiện hòa vốn giản lược là:

\[
p \times d \times (L_{late}-L_{early}) \geq C_{control}
\]

Nếu `L_late > L_early`, xác suất defect tối thiểu để đạt hòa vốn là:

\[
p_{\min}=\frac{C_{control}}{d(L_{late}-L_{early})}
\]

Trong ví dụ trên:

\[
p_{\min}=\frac{3}{0{,}70 \times (135-4)} \approx 3{,}27\%.
\]

Xác suất giả định **8%** lớn hơn **3,27%** nên cho kết quả dương. Tuy nhiên, `p`, `d` và mức tác động thường chỉ là ước lượng thô. Nên thử **nhiều kịch bản**: lạc quan, cơ sở, bi quan; ghi nguồn dữ liệu và mức không chắc chắn; hỏi điều gì xảy ra nếu test báo sai hoặc bỏ sót lỗi.

### 8.3. Không dùng mô hình tiền tệ thay quyết định an toàn

Các giới hạn quan trọng:

1. Hậu quả rất hiếm nhưng thảm khốc khó ước lượng bằng số trung bình.
2. Không phải tổn thất nào cũng quy đổi được hoặc được phép bù bằng tiền.
3. Không phải test nào cũng độc lập; hai test gần giống nhau có thể phát hiện cùng tập lỗi.
4. Xác suất phát hiện phụ thuộc dữ liệu, môi trường, cách viết oracle và kỹ năng thực thi.
5. Bảo mật, quyền riêng tư, an toàn và nghĩa vụ pháp lý có thể đặt **điều kiện tối thiểu bắt buộc** bất kể công thức hòa vốn.

Vì vậy, phép tính dùng để **cụ thể hóa giả định và thảo luận lựa chọn**, không thay thế chính sách chất lượng, kiến thức chuyên môn hay sự chấp nhận rủi ro có thẩm quyền.

## 9. Cách lựa chọn giữa phòng ngừa, phát hiện và giảm thiểu tác động

Có ba câu hỏi khác nhau cho cùng rủi ro:

| Câu hỏi | Nhóm biện pháp | Ví dụ với mã giảm giá |
|---|---|---|
| Làm sao **ít tạo ra defect** hơn? | Phòng ngừa | Làm rõ ngưỡng `>= 500000`, bảng quyết định, review thiết kế, biểu diễn quy tắc tập trung tại một nơi. |
| Làm sao **tìm defect trước khi khách chịu ảnh hưởng**? | Phát hiện/đánh giá | Unit test giá trị 499.999/500.000/500.001; integration test với đơn và dữ liệu khuyến mãi; review kết quả. |
| Nếu defect vẫn lọt, làm sao **giảm tác động và phục hồi nhanh**? | Kiểm soát/giảm thiểu | Log kết quả áp mã theo mã theo dõi, cảnh báo tỷ lệ từ chối bất thường, feature flag, quy trình bù ưu đãi và hỗ trợ. |

Một hệ thống chất lượng cần **nhiều lớp bảo vệ**. Phòng ngừa không bảo đảm không còn defect; phát hiện không tìm được mọi trường hợp; vận hành tốt không làm bug biến mất nhưng có thể giới hạn thiệt hại.

### 9.1. Chọn hoạt động theo cấp độ kiểm thử

| Cấp độ/hoạt động | Chi phí thường thấy | Lợi ích với chi phí lỗi |
|---|---|---|
| Review yêu cầu, thiết kế và code | Thời gian trao đổi, đọc, rà soát | Tìm sai lệch trước khi có nhiều mã phụ thuộc; làm rõ hành vi mong đợi. |
| Unit test | Công tạo test và bảo trì; thường chạy nhanh | Khoanh vùng lỗi logic nhỏ, phản hồi sớm; phù hợp giá trị biên và quy tắc thuần. |
| Integration/contract test | Cần sandbox, dữ liệu, dịch vụ giả lập hoặc dịch vụ thật ở môi trường thử | Phát hiện lỗi giao tiếp, định dạng, trạng thái và phụ thuộc. |
| System/end-to-end test | Môi trường lớn, chạy chậm hơn, dễ bị ảnh hưởng bởi dữ liệu và đồng bộ | Bắt lỗi hành trình toàn cục nhưng khó khoanh vùng nguyên nhân và bảo trì hơn. |
| Acceptance/usability test | Cần sự tham gia của nghiệp vụ/người dùng và đánh giá định tính | Phát hiện sản phẩm giải quyết sai nhu cầu dù test theo mã đều pass. |
| Kiểm thử hiệu năng, bảo mật, phục hồi | Cần công cụ, hạ tầng chuyên biệt, chuyên môn | Giảm nguy cơ failure hậu quả lớn mà functional test thường bỏ sót. |
| Quan sát và ứng phó sản xuất | Chi phí telemetry, cảnh báo, trực vận hành, diễn tập | Rút ngắn thời gian phát hiện và khắc phục; cung cấp dữ liệu để phòng ngừa lần sau. |

Chọn **test manual hay automated** theo bản chất phép kiểm và vòng đời sử dụng. Luồng có oracle rõ và lặp lại thường phù hợp tự động. Kiểm thử khám phá, đánh giá thông báo lỗi, hành vi mới hoặc trải nghiệm người dùng có thể cần con người. Tự động hóa test tốn chi phí xây dựng và bảo trì; chỉ hiệu quả khi tần suất chạy, khả năng phát hiện và độ ổn định đủ lớn.

### 9.2. Minh họa một test case phát hiện defect giá trị biên

**TC-DISCOUNT-BOUNDARY-01 — Đơn bằng đúng ngưỡng được giảm giá**

| Trường | Nội dung |
|---|---|
| Mục tiêu | Phát hiện sai lệch `>` so với `>=` ở ngưỡng tối thiểu. |
| Tiền điều kiện | Mã GIAM10 còn hạn; khách chưa sử dụng; đơn không chứa sản phẩm bị loại trừ. |
| Dữ liệu | Tổng tiền đủ điều kiện trước giảm = 500.000 đồng; mã giảm 10%, trần 100.000 đồng. |
| Thực hiện | Tạo đơn thử, nhập GIAM10, xác nhận áp dụng, kiểm tra tổng tiền và thông tin hiển thị. |
| Kết quả mong đợi | Giảm 50.000 đồng; tổng sau giảm = 450.000 đồng, giả sử không có phí/thuế hay quy tắc khác trong ví dụ. |
| Bằng chứng | Kết quả UI/API; phép tính kỳ vọng; mã test run; log đã loại thông tin nhạy cảm. |
| Test liên quan | Đơn 499.999 đồng không đủ điều kiện; đơn 500.001 đồng đủ điều kiện; mã hết hạn/đã dùng; cận trên mức giảm. |

Test chỉ đáng tin khi **oracle** (kết quả mong đợi) được xác nhận từ quy tắc nghiệp vụ, không được sao chép từ công thức đang nghi sai. Nếu người thiết kế test hiểu sai ngưỡng giống developer, test có thể pass dù sản phẩm vẫn sai; vì thế việc review yêu cầu là đầu tư phòng ngừa thiết yếu.

## 10. Ưu tiên đầu tư theo rủi ro, không theo số bug nhiều hay ít

Khi nguồn lực hữu hạn, ưu tiên theo **khả năng xảy ra và mức tác động**, cộng các ràng buộc bắt buộc và độ bất định. Có thể dùng thang 1–3 để thảo luận:

| Rủi ro | Khả năng | Tác động | Điểm sơ bộ | Hoạt động ưu tiên |
|---|---:|---:|---:|---|
| Tính sai số tiền phải thu | 2 | 3 | 6 | Review quy tắc; test biên, rounding, API; đối soát giao dịch. |
| Khách dùng vượt giới hạn lượt mã do race condition | 2 | 3 | 6 | Test đồng thời; ràng buộc dữ liệu/transaction; quan sát số lượt. |
| Thông báo từ chối mã khó hiểu | 3 | 2 | 6 | Usability review, test trạng thái lỗi, nội dung hướng dẫn. |
| Khoảng cách nhãn sai trên thiết bị ít dùng | 2 | 1 | 2 | Kiểm tra UI trong tập thiết bị hỗ trợ khi phù hợp. |
| Log chứa dữ liệu nhạy cảm | 1 | 3 | 3 | Rà soát bảo mật và loại bỏ dữ liệu không cần thiết, dù điểm không cao. |

**Điểm = Khả năng × Tác động** là cách xếp ưu tiên thô, không phải xác suất khoa học. Hai rủi ro cùng điểm có thể cần can thiệp khác nhau. Có rủi ro điểm thấp vẫn bắt buộc xử lý vì quy định, an toàn hoặc tác động không thể chấp nhận.

Quy trình ra quyết định:

1. **Xác định đối tượng có thể chịu thiệt hại:** người dùng, nghiệp vụ, hệ thống, dữ liệu, đội vận hành.
2. **Nêu failure cụ thể:** điều gì sai, điều kiện kích hoạt, phạm vi và hậu quả có thể có.
3. **Đánh giá rủi ro hiện tại:** dữ liệu sự cố trước, mức thay đổi, phụ thuộc, tần suất sử dụng, độ bất định.
4. **Liệt kê biện pháp:** phòng ngừa, test phát hiện, giám sát/giảm thiểu, quy trình hỗ trợ.
5. **Ước lượng chi phí và hiệu quả:** gồm thiết kế, chạy, bảo trì, lỗi bị bỏ sót và chi phí hội họp/phối hợp.
6. **Chọn và ghi nhận phần chưa kiểm:** ưu tiên những biện pháp có tín hiệu rõ, giảm rủi ro đáng kể và phù hợp khả năng thực hiện.
7. **Đo lại sau phát hành:** đối chiếu lỗi thực tế, false alarm, thời gian sửa và cập nhật giả định.

### Rủi ro sau kiểm soát

Việc có test không làm rủi ro bằng 0. Khi một test tìm được 70% defect của loại đang xét, vẫn có khả năng tồn tại defect ngoài miền dữ liệu được kiểm tra, sai oracle hoặc fail chỉ xuất hiện ở production. Đội cần ghi rõ **rủi ro còn lại**, môi trường chưa bao phủ và cơ chế quan sát khi phát hành.

## 11. Đo chi phí và hiệu quả mà không gây sai lệch hành vi

Một bảng theo dõi tối thiểu cho từng defect có thể lưu:

| Trường dữ liệu | Mục đích |
|---|---|
| Loại/tác động của failure; mức nghiêm trọng; thành phần bị ảnh hưởng | Phân tích chi phí theo rủi ro và nguyên nhân. |
| Thời điểm ghi nhận; giai đoạn phát hiện; phiên bản/môi trường | Phân biệt phát hiện trước hay sau release; đo độ trễ. |
| Giai đoạn nghi ngờ defect được tạo ra (nếu có bằng chứng) | Tìm điểm cần phòng ngừa; không mặc định nơi phát hiện là nơi gây lỗi. |
| Giờ điều tra, sửa, review, kiểm thử lại, triển khai | Ước lượng chi phí kỹ thuật trực tiếp. |
| Giờ hỗ trợ, đối soát, downtime, khoản bù, số người ảnh hưởng | Ước lượng chi phí bên ngoài; tránh ghi đè dữ liệu cá nhân nhạy cảm. |
| Nguyên nhân gốc và biện pháp phòng ngừa/kiểm soát | Cải tiến quy trình, không chỉ đóng ticket. |
| Bằng chứng, giả định, mức độ chắc chắn của ước lượng | Phân biệt dữ liệu đo được với nhận định. |

Một số chỉ số hữu ích:

- **Defect escape/leakage theo phạm vi:** số defect được phát hiện sau release, phân nhóm theo severity, chức năng và thời điểm. Nếu dùng tỷ lệ `defect production / (defect trước release + defect production)`, phải thống nhất cửa sổ đo, cách đếm và mức severity; nó không tự phản ánh số defect thực sự còn ẩn.
- **Mean time to detect (MTTD):** thời gian từ khi sự cố bắt đầu đến khi được phát hiện, chỉ tính được tin cậy khi biết thời điểm bắt đầu.
- **Mean time to restore/recover (MTTR):** thời gian phục hồi dịch vụ theo định nghĩa vận hành đã thống nhất; **khác** thời gian sửa triệt để nguyên nhân.
- **Reopen rate:** tỷ lệ bug phải mở lại, gợi ý chất lượng bản sửa hoặc xác nhận; cần xem nguyên nhân cụ thể.
- **Flaky test rate và thời gian CI:** phản ánh chi phí phát hiện không ổn định và độ trễ phản hồi.
- **Chi phí xử lý theo nhóm defect:** giờ công và chi phí ngoài sản phẩm, phân nhóm lỗi có ý nghĩa để ưu tiên cải tiến.
- **Risk coverage:** tỷ lệ các rủi ro trọng yếu có biện pháp và bằng chứng kiểm chứng phù hợp; không được đồng nhất với code coverage.

Không nên sử dụng đơn lẻ **số bug được tìm thấy**, **số bug do mỗi tester tìm được**, hoặc **100% code coverage** làm thước đo năng suất hay chất lượng. Một đợt review tốt có thể giảm bug xuất hiện về sau; test được chạy trên phạm vi ít rủi ro có thể tăng coverage mà không giảm tổn thất đáng kể.

### Chú ý khi lập báo cáo chi phí

- Tránh **đếm trùng giờ công**: cùng một giờ điều tra có thể nằm trong cả “debug” và “xử lý incident” nếu không có quy ước.
- Nên quy đổi giờ công theo cách nhất quán, ghi rõ có/không gồm overhead và chi phí hạ tầng.
- Phân biệt **chi phí đã xảy ra** với **tổn thất kỳ vọng** hoặc **tổn thất giả định nếu không có test**.
- Không dùng so sánh trước/sau thiếu kiểm soát để khẳng định test là nguyên nhân duy nhất làm chi phí thay đổi; quy mô, tính năng, mức tải, đội ngũ và tiêu chí ghi nhận cũng thay đổi.
- Chi phí doanh thu mất đi hoặc uy tín cần phương pháp ước lượng; nếu không đủ bằng chứng, ghi định tính và khoảng bất định.

## 12. Từ bug report đến hành động tiết kiệm chi phí

Bug report rõ ràng giúp giảm vòng trao đổi và thời gian tái hiện:

~~~text
ID: DISCOUNT-142
Tiêu đề: GIAM10 không áp dụng cho đơn có tổng đủ điều kiện đúng 500.000đ
Môi trường: Staging, build 2.4.0-rc3, thời gian/đặc tả được ghi rõ
Tiền điều kiện: Mã còn hạn, khách còn lượt, đơn đủ điều kiện
Bước tái hiện:
  1. Tạo đơn thử có tổng áp dụng mã bằng 500.000đ
  2. Nhập mã GIAM10
  3. Xác nhận áp dụng
Thực tế: Hệ thống báo "Chưa đủ giá trị đơn hàng"
Mong đợi: Chấp nhận mã, giảm 50.000đ theo quy tắc đã duyệt
Bằng chứng: Request ID, payload đã ẩn dữ liệu nhạy cảm, screenshot
Mức tác động: Cản trở ưu đãi ở ngưỡng biên; cần đối chiếu phạm vi ảnh hưởng
Thông tin bổ sung: 499.999đ bị từ chối đúng; 500.001đ được chấp nhận
~~~

Từ báo cáo này, developer có thể nghi vấn điều kiện so sánh, kiểm tra hợp đồng nghiệp vụ, thêm test cho biên và sửa mã. Sau khi đóng lỗi, nhóm có thể xem xét vì sao điều kiện ngưỡng chưa xuất hiện trong acceptance criteria hoặc test, từ đó cập nhật checklist **dùng được cho nhiều thay đổi tương tự**.

Một vòng xử lý có ích:

1. **Ghi nhận đầy đủ** failure và bằng chứng; bảo vệ dữ liệu người dùng.
2. **Đánh giá tác động và ưu tiên** theo rủi ro hiện tại, không chỉ theo người phát hiện.
3. **Tái hiện, tìm nguyên nhân gốc** và xác nhận phạm vi lỗi liên quan.
4. **Sửa và kiểm chứng** bằng test cho trường hợp lỗi và các đường đi có liên quan.
5. **Triển khai, quan sát**, xử lý dữ liệu/hậu quả còn tồn đọng.
6. **Cải tiến phòng ngừa** nếu nguyên nhân có tính hệ thống; đo xem biện pháp mới có hữu ích hay không.

Một RCA (root cause analysis) tốt tìm nguyên nhân trong yêu cầu, công cụ, môi trường hoặc quy trình để cải thiện hệ thống; không biến việc điều tra thành đổ lỗi cá nhân.

## 13. Những hiểu lầm thường gặp

| Nhận định sai | Cách hiểu chính xác hơn |
|---|---|
| “Càng phát hiện nhiều bug càng chứng minh test tốt.” | Cần xét loại rủi ro được phát hiện, chất lượng test, phạm vi thay đổi và lượng defect lọt ra thực tế. |
| “Lỗi phát hiện ở production luôn tốn gấp 10 lần.” | Không có hệ số phổ quát; hãy phân tích từng loại lỗi, phạm vi ảnh hưởng và dữ liệu thực tế. |
| “Chi phí sửa lỗi là số giờ developer viết patch.” | Cần tính chẩn đoán, kiểm chứng, phát hành, phối hợp, đối soát và hậu quả bên ngoài khi phù hợp. |
| “Chỉ cần đầu tư phòng ngừa, không cần kiểm thử.” | Phòng ngừa không loại bỏ hoàn toàn sai sót; vẫn cần bằng chứng về hành vi trong các điều kiện quan trọng. |
| “Thêm automation thì chi phí test sẽ luôn giảm.” | Automation có chi phí thiết kế, chạy, flakiness và bảo trì; cần chọn đúng test lặp lại và ổn định. |
| “Đã có code coverage cao là đủ.” | Coverage chỉ cho biết phần mã được thực thi theo phép đo; không bảo đảm oracle, luồng nghiệp vụ, hiệu năng hay rủi ro đã được kiểm chứng. |
| “Sửa xong bug nghĩa là sự cố đã kết thúc.” | Có thể còn phải phục hồi dữ liệu, hỗ trợ người dùng, đối soát, đánh giá nguyên nhân gốc và theo dõi tái diễn. |
| “Rủi ro điểm thấp có thể bỏ qua.” | Tác động không thể chấp nhận hoặc nghĩa vụ bắt buộc có thể yêu cầu kiểm soát ngay cả khi xác suất thấp. |
| “Chi phí phòng ngừa cao là lãng phí.” | Đánh giá bằng tổng chi phí và rủi ro giảm được, không chỉ nhìn ngân sách một hạng mục. |

## 14. Bài thực hành: chọn khoản đầu tư cho một đợt phát hành

### Bối cảnh

Đội đang chuẩn bị phát hành tính năng đặt lịch khám trực tuyến. Ba vấn đề tiềm ẩn được thảo luận:

- **A – Đặt trùng lịch:** hai yêu cầu gần đồng thời có thể cùng giữ một chỗ, ảnh hưởng người dùng và khâu vận hành.
- **B – Thông báo lỗi khó hiểu:** khi khung giờ hết chỗ, giao diện chỉ hiển thị “Error 409”.
- **C – Lệch căn lề nhãn phụ:** xuất hiện trên một kích thước màn hình ít dùng.

Nhóm có **6 giờ công bổ sung** cho kiểm soát chất lượng trước release. Các phương án **giả định**:

| Biện pháp | Chi phí dự kiến | Phát hiện/phòng ngừa chủ yếu |
|---|---:|---|
| Review thiết kế giao dịch và điều kiện đồng thời | 2 giờ | A – giảm nguy cơ thiết kế đặt trùng. |
| Tạo integration test hai yêu cầu giữ chỗ cùng lúc | 3 giờ | A – phát hiện failure khi có cạnh tranh. |
| Review thông báo và thử tác vụ với người dùng đại diện | 2 giờ | B – xác nhận thông báo dễ hiểu, có hướng xử lý. |
| Kiểm tra nhãn phụ trên nhóm thiết bị mở rộng | 1 giờ | C – phát hiện lỗi hiển thị. |

**Yêu cầu:**

1. Xác định từng biện pháp thuộc phòng ngừa, đánh giá/phát hiện hay có tính chất kết hợp.
2. Chọn kế hoạch dùng tối đa 6 giờ. Giải thích bằng rủi ro và bằng chứng mong muốn; không chỉ đếm số test.
3. Với A, thiết kế ít nhất hai tình huống kiểm thử, nêu tiền điều kiện, dữ liệu, kết quả mong đợi.
4. Nếu lỗi A xảy ra sau phát hành, liệt kê tối thiểu bốn khoản chi phí trực tiếp/gián tiếp cần cân nhắc.
5. Nêu một tình huống khiến bạn thay đổi ưu tiên và cách xác minh giả định đó.

### Gợi ý đáp án

**Phương án tham khảo:** Chọn review thiết kế A (**2 giờ**), integration test A (**3 giờ**) và kiểm tra thông báo B ở mức smoke/heuristic **1 giờ** nếu nhóm có thể thu gọn phạm vi với kết quả vẫn có ý nghĩa. Nếu **bắt buộc** dùng đúng các gói nguyên vẹn trong bảng, có thể chọn review A (**2 giờ**) + review B (**2 giờ**) + kiểm tra C (**1 giờ**) = **5 giờ**, hoặc integration test A (**3 giờ**) + review B (**2 giờ**) + kiểm tra C (**1 giờ**) = **6 giờ**; nhưng không có gói nào trong hai phương án này gồm cả review và integration test A. Một lựa chọn đáng cân nhắc là **review A (2) + integration A (3) = 5 giờ**, dành 1 giờ cho thu thập thêm bằng chứng về B nếu được phép tạo hoạt động nhỏ mới; quyết định thực tế cần xét mức nghiêm trọng và thông tin về người dùng. Không có một đáp án duy nhất khi chưa biết xác suất, tác động và độ tin cậy của từng kiểm soát.

**Hai test case cho A:**

- **A1 – Hai người đặt một khung giờ còn đúng một chỗ:** Chuẩn bị lịch thử còn một suất; gửi gần đồng thời hai yêu cầu từ hai tài khoản hợp lệ; mong đợi **tối đa một đặt chỗ được xác nhận**, trạng thái còn lại rõ ràng và không có hai bản ghi xác nhận trái quy tắc.
- **A2 – Retry khi phản hồi bị chậm:** Chuẩn bị một yêu cầu có mã nhận diện phù hợp hợp đồng API; giả lập mất phản hồi rồi thử lại; mong đợi không tạo hai lịch hẹn cho cùng ý định đặt và có thể truy vết kết quả cuối cùng.

**Chi phí nếu A lọt sản xuất:** hỗ trợ người đặt lịch, điều phối lại lịch, thời gian nhân viên vận hành, khoản bù nếu có, sửa mã/hồi quy/hotfix, mất uy tín hoặc cơ hội đặt lịch. Không tự động giả định mọi khoản đều xảy ra; cần chứng cứ theo mức ảnh hưởng thực.

**Giả định làm thay đổi ưu tiên:** nếu 409 khiến người dùng không biết đã đặt lịch thành công hay chưa và liên tục gửi lại yêu cầu, B có thể góp phần làm tăng nguy cơ A. Khi đó cần kết hợp đánh giá trải nghiệm với test retry và xác định trạng thái đơn/lịch; không nên xếp B như lỗi “chỉ về chữ”.

## 15. Checklist áp dụng khi chuẩn bị kiểm thử một tính năng

Trước khi quyết định phân bổ công sức, tự trả lời:

- [ ] Đã hiểu rõ **người dùng**, **quy tắc nghiệp vụ** và **giới hạn kỹ thuật/vận hành**?
- [ ] Đã xác định failure có tác động lớn nhất, điều kiện kích hoạt và các bên bị ảnh hưởng?
- [ ] Đã phân biệt hoạt động **phòng ngừa**, **phát hiện** và **giảm thiểu hậu quả**?
- [ ] Có test cho đường đi chính, điều kiện biên, ngoại lệ và rủi ro trọng yếu?
- [ ] Kết quả mong đợi được xác nhận độc lập từ yêu cầu/nghiệp vụ, không sao chép từ mã?
- [ ] Dữ liệu, sandbox, môi trường, quyền truy cập và khả năng dọn dữ liệu test phù hợp?
- [ ] Đã tính chi phí tạo test **và** vận hành/bảo trì test trong các lần sau?
- [ ] Đã biết cách ghi bằng chứng, phân biệt lỗi test với defect sản phẩm và báo bug rõ ràng?
- [ ] Có cách quan sát, phản ứng, phục hồi nếu lỗi vẫn lọt ra sản xuất?
- [ ] Các rủi ro còn lại, giả định chi phí và người chấp nhận rủi ro đã được ghi nhận?

### Câu hỏi tự kiểm tra

1. Chi phí phát hiện lỗi khác chi phí sửa lỗi và chi phí phòng ngừa ở điểm nào? Nêu một hoạt động có tính chất kết hợp.
2. Vì sao cùng một dòng code sai, chi phí sau release có thể cao hơn trước release? Có phải lúc nào cũng như vậy?
3. Tại sao một bộ test tự động có nhiều test và tỷ lệ pass cao vẫn có thể tạo giá trị thấp?
4. Trong công thức hòa vốn `p × d × (L_late - L_early) ≥ C_control`, mỗi thành phần là gì? Giả định nào dễ sai nhất trong hệ thống bạn biết?
5. Khi thấy điểm rủi ro thấp nhưng tác động liên quan dữ liệu nhạy cảm, bạn sẽ quyết định ra sao?
6. Nêu ba chỉ số/bằng chứng giúp đánh giá một cải tiến quy trình thực sự giảm chi phí lỗi.

**Định hướng trả lời:** (1) Phát hiện tìm vấn đề, sửa loại bỏ nguyên nhân và xử lý hậu quả, phòng ngừa giảm khả năng tạo lỗi; một regression test vừa phát hiện hiện tại vừa hạn chế tái diễn. (2) Vì phụ thuộc, điều tra, triển khai, dữ liệu và khách hàng; không có hệ số tăng cố định. (3) Vì test có thể sai oracle, trùng lặp, bỏ sót rủi ro hoặc thường xuyên flaky. (4) Xác suất tồn tại defect, xác suất biện pháp phát hiện, chi phí muộn/sớm và chi phí kiểm soát; các xác suất và tác động đều cần kiểm chứng. (5) Xét nghĩa vụ bảo mật/quy định, độ bất định và kiểm soát bắt buộc, không chỉ dựa vào điểm nhân. (6) Ví dụ: số/độ nghiêm trọng của defect lọt production theo cùng phạm vi, thời gian khôi phục, chi phí xử lý lỗi và độ ổn định của test; đối chiếu thêm thay đổi về lưu lượng và quy mô.

---

**Ghi nhớ:** Chất lượng có chi phí, nhưng **thiếu chất lượng cũng có chi phí**. Phòng ngừa nhằm giảm khả năng tạo defect, kiểm thử nhằm tìm failure hoặc sai lệch trước khi gây hại, sửa lỗi nhằm loại bỏ nguyên nhân, còn quan sát và ứng phó nhằm hạn chế hậu quả khi vẫn có sự cố. Quyết định đúng cần xét **tổng chi phí, mức rủi ro, bằng chứng kiểm chứng được và nhu cầu thực tế**, thay vì chỉ đếm số bug hay số test.
