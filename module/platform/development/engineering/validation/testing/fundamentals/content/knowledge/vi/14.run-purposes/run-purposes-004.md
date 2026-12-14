# Thống nhất cách hiểu sanity testing trong từng đội

## 1. Vì sao cùng nói “sanity test” nhưng mỗi người lại hiểu khác?

Sau khi sửa lỗi tính phí vận chuyển, một lập trình viên nhắn: “Build mới đã lên staging, nhờ QA sanity giúp.” QA hiểu đó là kiểm tra nhanh luồng checkout. Người quản lý kiểm thử lại mong muốn QA chạy một bộ smoke test cho toàn bộ ứng dụng. Một thành viên khác nghĩ sanity nghĩa là chỉ chạy lại đúng ca đã tái hiện defect. Cuối buổi, báo cáo ghi “sanity passed”, nhưng không ai biết chính xác những hành vi nào đã được kiểm tra.

Sự khác nhau này có thể gây ra ba vấn đề:

- **Kỳ vọng không đồng nhất:** người yêu cầu nghĩ đã kiểm tra rộng, người thực thi chỉ kiểm tra một điểm.
- **Bằng chứng khó hiểu:** cùng một nhãn “sanity PASS” nhưng phạm vi, dữ liệu và độ sâu khác nhau giữa các lần chạy.
- **Quyết định phát hành thiếu cơ sở:** đội tưởng một lượt sanity đã thay thế được smoke, confirmation hoặc regression testing.

Thuật ngữ **sanity testing** được các đội sử dụng không hoàn toàn giống nhau. Có đội dùng để chỉ một lượt kiểm tra hẹp, nhanh, tập trung vào khu vực vừa thay đổi; có đội dùng gần như đồng nghĩa với smoke testing; có đội dùng để nói về một lượt kiểm tra sơ bộ sau khi sửa lỗi. Vì vậy, không nên mặc định mọi tổ chức đều có cùng một định nghĩa duy nhất.

Điều quan trọng là **đội phải thống nhất định nghĩa vận hành của mình**: khi nào chạy, kiểm tra phần nào, chạy sâu đến đâu, ai thực hiện, kết quả nào được coi là đạt và lượt chạy đó cho phép đưa ra quyết định gì.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; biết thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá coverage theo rủi ro. Bài học thuộc chương **Mục đích các lượt chạy**, tập trung vào cách thống nhất cách hiểu sanity testing để các thành viên sử dụng thuật ngữ nhất quán và không suy rộng kết luận quá phạm vi đã kiểm tra.

Sau bài học, bạn có thể:

- Giải thích vì sao sanity testing có thể được hiểu khác nhau giữa các đội.
- Phân biệt cách dùng sanity với smoke, confirmation/retest và regression testing.
- Xây dựng quy ước sanity testing dựa trên trigger, mục tiêu, phạm vi, độ sâu, thời lượng và tiêu chí kết thúc.
- Chọn test case sanity theo thay đổi và rủi ro.
- Báo cáo chính xác PASS, FAIL, BLOCKED, NOT RUN và INCONCLUSIVE.
- Sử dụng kết quả sanity đúng mục đích trong quyết định tiếp tục kiểm thử hoặc phát hành.

## 2. Sanity testing là gì?

Trong nhiều đội phát triển, **sanity testing** là lượt kiểm tra có phạm vi tương đối hẹp, được thực hiện sau một thay đổi hoặc khi nhận build mới, nhằm xác nhận rằng khu vực liên quan hoạt động hợp lý ở mức cơ bản và thay đổi không tạo ra lỗi hiển nhiên trong phạm vi trọng tâm.

Ví dụ, sau khi sửa quy tắc tính phí vận chuyển:

- Kiểm tra dịch vụ pricing có khởi động và trả response hợp lệ.
- Kiểm tra một khách Standard dưới ngưỡng vẫn phải trả phí.
- Kiểm tra một khách Gold đạt đúng ngưỡng được miễn phí.
- Kiểm tra response tổng tiền không bị thiếu trường hoặc sai đơn vị.

Lượt này tập trung vào logic và vùng bị ảnh hưởng bởi thay đổi. Nó không tự động bao gồm toàn bộ hành trình đặt hàng, mọi phương thức thanh toán, tất cả trình duyệt hoặc mọi kịch bản hồi quy của sản phẩm.

### 2.1. Không có một phạm vi sanity áp dụng cho mọi đội

Khi định nghĩa sanity, cần tránh câu chung chung như “chạy các test quan trọng” hoặc “kiểm tra xem build có ổn không”. Những câu đó không nói rõ:

- “Quan trọng” theo tiêu chí nào?
- Build ổn ở mức nào?
- Kiểm tra tính năng vừa sửa hay toàn hệ thống?
- Có cần kiểm tra tích hợp và tác dụng phụ không?
- Khi một ca bị chặn thì kết luận thế nào?

Một quy ước có thể chọn cách hiểu sau:

> **Sanity testing là lượt kiểm tra có mục tiêu, time-box và phạm vi được xác định theo thay đổi; nó xác nhận các hành vi trọng tâm của khu vực bị ảnh hưởng và những phụ thuộc trực tiếp cần thiết trước khi quyết định chuyển sang bước kiểm thử rộng hơn.**

Đây là một định nghĩa mẫu để đội thảo luận và điều chỉnh. Đội có thể dùng định nghĩa khác nếu ghi rõ và áp dụng nhất quán.

### 2.2. Sanity không phải là chứng nhận chất lượng toàn diện

Sanity thường có phạm vi hẹp và thời lượng ngắn hơn một lượt regression đầy đủ. Do đó:

- Sanity PASS nghĩa là các điều kiện đã chọn đạt trong môi trường/build được ghi nhận.
- Sanity FAIL nghĩa là có vấn đề trong phạm vi đã thử hoặc điều kiện chạy cần điều tra.
- Sanity BLOCKED nghĩa là chưa thể thực hiện hoặc kết luận do thiếu điều kiện.
- Sanity PASS không chứng minh toàn bộ tính năng, toàn hệ thống hoặc mọi rủi ro đều an toàn.

Không dùng kết quả sanity để thay thế báo cáo coverage hoặc che giấu các test quan trọng chưa chạy.

## 3. Vì sao thuật ngữ sanity thường gây nhầm lẫn?

### 3.1. Thuật ngữ được dùng theo nhiều truyền thống

Trong thực tế, các nhóm có thể gặp những cách dùng:

1. **Sanity như kiểm tra hẹp sau thay đổi:** xác minh nhanh phần vừa sửa và khu vực gần đó.
2. **Sanity như lượt kiểm tra build mới:** xác nhận một số hành vi cốt lõi trước khi tiếp tục test.
3. **Sanity gần nghĩa smoke:** một số đội gọi lượt kiểm tra nhanh ban đầu là sanity, dù đội khác gọi là smoke.
4. **Sanity sau bug fix:** kiểm tra khu vực liên quan sau khi lập trình viên sửa defect; phạm vi có thể gần với confirmation testing.

Những cách dùng này không nhất thiết sai trong ngữ cảnh nội bộ, nhưng sẽ gây nhầm lẫn khi chuyển đội, đọc báo cáo, làm việc với đối tác hoặc thống kê kết quả nếu không có glossary.

### 3.2. Đừng tranh luận chỉ bằng tên gọi

Thay vì hỏi “sanity có đúng là smoke không?”, hãy hỏi:

- Lượt này được kích hoạt bởi sự kiện nào?
- Nó cần xác nhận điều gì?
- Test case nào được chạy?
- Những thành phần nào nằm trong phạm vi?
- Có cần kiểm tra luồng rộng hoặc tác dụng phụ không?
- Sau lượt chạy, đội được phép kết luận điều gì?

Nếu hai người dùng cùng từ nhưng trả lời khác nhau, vấn đề là quy ước chưa rõ. Hãy thống nhất nội dung thực thi rồi mới chốt tên.

## 4. Phân biệt sanity với smoke, confirmation và regression testing

Các mục đích chạy kiểm thử có thể gần nhau nhưng trả lời các câu hỏi khác nhau. Bảng dưới đây dùng một quy ước tham khảo phổ biến; đội cần điều chỉnh glossary theo cách tổ chức của mình.

| Loại lượt chạy | Câu hỏi chính | Phạm vi điển hình | Thời điểm kích hoạt | Kết quả hỗ trợ quyết định |
| --- | --- | --- | --- | --- |
| **Smoke testing** | Build có đủ ổn định để bắt đầu kiểm thử sâu hơn không? | Rộng theo các luồng cốt lõi, nhưng nông | Sau deploy/build mới hoặc trước test cycle | Có nên nhận build để tiếp tục kiểm thử? |
| **Sanity testing** | Thay đổi/khu vực trọng tâm có hoạt động hợp lý ở mức cần thiết không? | Hẹp và có mục tiêu theo change | Sau thay đổi, build mới hoặc sửa một vùng | Có thể tiếp tục kiểm thử rộng hơn ở khu vực này không? |
| **Confirmation testing / retesting** | Defect cụ thể đã được sửa chưa? | Tập trung vào bước và điều kiện tái hiện defect | Sau khi có bản sửa defect | Defect đã được xác nhận là không còn tái hiện trong điều kiện thử chưa? |
| **Regression testing** | Thay đổi có làm hỏng hành vi đang hoạt động trước đó không? | Các khu vực liên quan và hành vi cần bảo vệ | Sau thay đổi code, cấu hình, dữ liệu hoặc phụ thuộc | Có tác dụng phụ không mong muốn ở vùng khác không? |

### 4.1. Smoke testing: build có đủ tốt để tiếp tục?

Smoke test thường là tập test tương đối rộng nhưng nông, kiểm tra các luồng chính và khả năng sử dụng cơ bản của build. Ví dụ:

- Ứng dụng khởi động và người dùng đăng nhập được.
- Danh sách sản phẩm tải được.
- Có thể mở giỏ hàng.
- Có thể truy cập checkout.
- API trọng yếu trả response theo contract cơ bản.

Smoke test giúp phát hiện build hỏng rõ rệt trước khi đội đầu tư thời gian vào test sâu. Nó thường không kiểm tra chi tiết tất cả quy tắc của từng tính năng.

### 4.2. Sanity testing: phần vừa thay đổi có hợp lý?

Sanity test thường tập trung vào thay đổi cụ thể và những đường đi gần nhất có thể bị ảnh hưởng. Sau khi đổi công thức phí vận chuyển, nhóm có thể kiểm tra:

- Biên ngay dưới ngưỡng.
- Đúng ngưỡng.
- Ngay trên ngưỡng.
- Hạng thành viên liên quan.
- Một tình huống voucher tác động tới net amount.

Sanity có thể chạy sau smoke hoặc chạy theo quy trình riêng tùy đội. Nếu build mới chưa thể khởi động, sanity chức năng không thể được kết luận PASS chỉ vì code review đã đạt.

### 4.3. Confirmation testing: defect cụ thể đã được sửa?

Confirmation testing (thường gọi retesting) kiểm tra lại defect đã được báo. Nếu bug là “Gold có net amount đúng 400.000 vẫn bị tính phí”, confirmation test phải tái hiện đúng:

- Cùng điều kiện hạng Gold.
- Net amount đúng 400.000.
- Policy version áp dụng.
- Expected result là phí 0 theo yêu cầu đã xác nhận.

Nếu test này PASS, nó cung cấp bằng chứng defect cụ thể không còn tái hiện trong điều kiện đó. Nó chưa chứng minh các biên khác hoặc khu vực khác không bị ảnh hưởng.

### 4.4. Regression testing: có tác dụng phụ ở nơi khác?

Regression test kiểm tra hành vi vốn cần tiếp tục đúng sau thay đổi. Với sửa lỗi phí vận chuyển, regression có thể gồm:

- Standard dưới ngưỡng vẫn tính phí.
- Standard đúng ngưỡng vẫn được miễn phí.
- Gold dưới ngưỡng vẫn tính phí.
- Voucher hợp lệ vẫn được áp dụng đúng.
- Tổng tiền trên checkout, API tạo đơn và hóa đơn nhất quán.
- Phương thức thanh toán và các vùng giao hàng không bị ảnh hưởng ngoài ý muốn.

Regression có thể rộng hoặc chọn lọc theo rủi ro. Một lượt sanity hẹp không tự thay thế regression.

### 4.5. Các lượt chạy có thể chồng lấn

Một ca test có thể được dùng trong nhiều mục đích khác nhau. Ví dụ, ca Gold đúng ngưỡng:

- Là confirmation khi nó tái hiện bug cụ thể.
- Là sanity khi được chọn để kiểm tra nhanh thay đổi pricing.
- Là regression khi nó bảo vệ hành vi đã có qua các lần sửa sau.

Điều làm thay đổi mục đích là **câu hỏi mà lượt chạy đang trả lời và bối cảnh kích hoạt**, không phải chỉ tên của test case.

## 5. Xây dựng glossary sanity testing cho đội

Một quy ước hữu ích nên đủ ngắn để mọi người nhớ, nhưng đủ cụ thể để triển khai giống nhau.

### 5.1. Bảy yếu tố cần thống nhất

| Yếu tố | Câu hỏi cần quyết định | Ví dụ quy ước |
| --- | --- | --- |
| **Trigger** | Khi nào phải chạy sanity? | Sau khi thay đổi nhỏ được triển khai lên test environment hoặc sau bug fix thuộc phạm vi đội |
| **Purpose** | Lượt chạy nhằm xác nhận điều gì? | Hành vi trọng tâm của change hoạt động hợp lý |
| **Scope** | Phần nào phải kiểm tra? | Feature vừa đổi và phụ thuộc trực tiếp |
| **Depth** | Kiểm tra nông hay sâu đến đâu? | Happy path trọng tâm, biên quan trọng và một số lỗi liên quan theo risk |
| **Time-box** | Thời gian dự kiến là bao lâu? | Đội thống nhất theo kích thước và rủi ro change, không dùng con số cứng cho mọi thay đổi |
| **Exit criteria** | Điều kiện nào để kết thúc và kết luận? | Tất cả ca bắt buộc PASS hoặc có trạng thái BLOCKED/FAIL được báo rõ |
| **Ownership/report** | Ai chuẩn bị, chạy, review và nhận kết quả? | Người sở hữu change phối hợp với QA; báo cáo gắn build, môi trường và test IDs |

### 5.2. Ví dụ glossary mẫu

Đội có thể thông qua một quy ước như sau:

~~~text
Tên lượt chạy: Sanity

Mục đích:
  Xác minh nhanh hành vi trọng tâm của thay đổi và các phụ thuộc
  trực tiếp trước khi chuyển sang kiểm thử rộng hơn.

Trigger:
  - Build có thay đổi ở một feature/component thuộc phạm vi đội.
  - Bug fix đã được triển khai lên test environment.
  - Có yêu cầu kiểm tra mục tiêu sau một thay đổi cấu hình.

Phạm vi:
  - Các test condition gắn trực tiếp với change.
  - Các biên/rủi ro cao trong vùng bị ảnh hưởng.
  - Một số dependency quan trọng nếu change chạm vào chúng.

Không mặc định bao gồm:
  - Toàn bộ regression suite.
  - Kiểm thử hiệu năng/bảo mật chuyên sâu.
  - Xác nhận toàn bộ hành trình người dùng.

Kết quả:
  PASS / FAIL / BLOCKED / NOT RUN / INCONCLUSIVE.

Báo cáo tối thiểu:
  Build, môi trường, change ID, test IDs, kết quả, evidence,
  defect liên quan và rủi ro chưa được kiểm tra.
~~~

Đây chỉ là mẫu. Đội cần xác nhận nó phù hợp quy trình và trách nhiệm thực tế. Không nên sao chép nguyên văn nếu trigger hoặc phạm vi của đội khác.

### 5.3. Ghi rõ các trường hợp ngoại lệ

Một quy ước tốt nên trả lời cả tình huống không chuẩn:

- Nếu build chưa ổn định hoặc smoke fail thì có chạy sanity không?
- Nếu môi trường không có dependency cần thiết thì đánh dấu thế nào?
- Nếu change ảnh hưởng nhiều component thì sanity mở rộng tới đâu?
- Nếu bug fix có rủi ro cao về tiền hoặc quyền truy cập thì có cần confirmation và regression riêng?
- Ai quyết định khi sanity time-box kết thúc nhưng còn ca chưa chạy?

Không được tự chuyển ca chưa chạy thành PASS để kết thúc lượt.

## 6. Thiết kế phạm vi sanity theo thay đổi và rủi ro

Sanity không nên là một danh sách cố định không đổi. Nó cần được chọn theo change và risk.

### 6.1. Bắt đầu từ change impact

Trước khi chọn test, xác định:

1. Thành phần, API, dữ liệu hoặc quy tắc nào thay đổi?
2. Requirement và acceptance criteria nào liên quan?
3. Những phụ thuộc trực tiếp nào có thể bị ảnh hưởng?
4. Failure nào có hậu quả lớn nhất?
5. Có thay đổi nào chỉ là refactor nhưng có thể ảnh hưởng hành vi?
6. Môi trường và dữ liệu nào cần để tạo điều kiện?

Nếu không biết change chạm vào đâu, sanity dễ trở thành một lượt chạy ngẫu nhiên.

### 6.2. Ưu tiên test condition

Có thể xếp ưu tiên theo:

- Mức nghiêm trọng nếu hành vi sai.
- Khả năng xảy ra failure.
- Mức độ thay đổi và độ phức tạp.
- Lịch sử defect của khu vực.
- Khả năng phát hiện sớm bằng một phép thử nhỏ.
- Chi phí thực thi và khả năng tái hiện.

Ví dụ, thay đổi cách tính tiền cần ưu tiên biên, đơn vị và tổng tiền; thay đổi nội dung banner có thể ưu tiên hiển thị, responsive và hành vi đóng/mở. Không nên áp cùng một bộ test cho mọi loại change.

### 6.3. Phạm vi theo lớp

Một cách chọn test thực dụng:

| Lớp | Nội dung | Có đưa vào sanity? |
| --- | --- | --- |
| **Core changed behavior** | Hành vi chính vừa thay đổi | Gần như luôn có |
| **Critical boundaries** | Biên và trường hợp có hậu quả cao | Có khi liên quan trực tiếp |
| **Direct dependencies** | API, component hoặc dữ liệu được change sử dụng trực tiếp | Có theo rủi ro |
| **Adjacent behavior** | Hành vi gần đó có khả năng bị ảnh hưởng | Chọn lọc |
| **Unrelated regression** | Khu vực không liên quan trực tiếp | Thường để regression suite xử lý |
| **Deep non-functional** | Load, penetration, resilience chuyên sâu | Chạy theo kế hoạch/rủi ro riêng, không mặc định nằm trong sanity |

### 6.4. Time-box không được làm giảm chất lượng bằng chứng

Time-box giúp lượt sanity không kéo dài vô hạn, nhưng không phải lý do để bỏ qua ca rủi ro cao mà vẫn báo PASS. Khi hết thời gian:

- Ghi ca đã chạy và kết quả.
- Ghi ca chưa chạy là NOT RUN.
- Ghi ca không thể thực hiện là BLOCKED.
- Nêu rủi ro chưa có bằng chứng.
- Đề xuất tiếp tục sanity, chuyển sang regression hoặc escalates theo mức độ.

Đội có thể thống nhất thời lượng tham khảo theo loại change, nhưng phải cho phép mở rộng khi risk cao.

## 7. Ví dụ áp dụng: thay đổi quy tắc tính phí vận chuyển

Giả sử hệ thống bán hàng có quy tắc đã được phê duyệt:

- Standard miễn phí khi tổng sau giảm giá từ 500.000 VND.
- Gold miễn phí khi tổng sau giảm giá từ 400.000 VND.
- Nếu không đạt ngưỡng, phí là 30.000 VND.

Một change sửa lỗi: khách Gold có net amount đúng 400.000 VND vẫn bị tính phí.

### 7.1. Xác định phạm vi change

| Thành phần | Thông tin |
| --- | --- |
| Change ID | CH-PRICE-17 |
| Defect | BUG-217 |
| Requirement | Gold được miễn phí tại net amount ≥ 400.000 VND |
| Thành phần thay đổi | Shipping rule trong pricing component |
| Phụ thuộc trực tiếp | Membership tier, net amount sau voucher |
| Rủi ro | Tính phí sai, hiển thị khác với số tiền tạo đơn |

### 7.2. Sanity suite có mục tiêu

| Test ID | Điều kiện | Expected | Lý do chọn |
| --- | --- | --- | --- |
| SAN-PRICE-01 | Gold, net = 400.000 | Phí 0 | Đúng điểm defect |
| SAN-PRICE-02 | Gold, net = 399.999 | Phí 30.000 | Kiểm tra biên dưới |
| SAN-PRICE-03 | Gold, net = 400.001 | Phí 0 | Kiểm tra biên trên |
| SAN-PRICE-04 | Standard, net = 500.000 | Phí 0 | Đảm bảo nhánh Standard không bị ảnh hưởng |
| SAN-PRICE-05 | Gold, gross = 410.000, discount = 10.000 | Net 400.000, phí 0 | Kiểm tra cách tính net qua voucher |

Sanity suite này vẫn chưa bao phủ tất cả trường hợp. Ví dụ, chưa kiểm tra voucher hết hạn, nhiều voucher, vùng giao hàng, API tạo đơn và hóa đơn. Các mục đó có thể thuộc regression hoặc test bổ sung tùy change impact.

### 7.3. Confirmation và regression liên quan

| Mục đích | Ca chạy | Câu hỏi được trả lời |
| --- | --- | --- |
| Confirmation | Tái hiện đúng Gold net 400.000 | BUG-217 đã được sửa chưa? |
| Sanity | SAN-PRICE-01…05 | Pricing behavior trọng tâm và nhánh liên quan có hợp lý không? |
| Regression | Checkout total, invoice, voucher, shipping zones, payment handoff | Thay đổi có làm hỏng hành vi liên quan khác không? |
| Smoke | Đăng nhập, xem sản phẩm, mở giỏ, vào checkout | Build có đủ ổn định để tiếp tục test không? |

Một test có thể xuất hiện ở nhiều lượt chạy, nhưng mục đích và báo cáo phải ghi rõ. Nếu chỉ chạy confirmation, không ghi “regression complete”.

## 8. Ví dụ sau khi thay đổi cấu hình hoặc dependency

Không phải mọi sanity run đều xuất phát từ thay đổi mã. Ví dụ đội thay URL của Promotion Service hoặc bật feature flag cho một nhóm khách.

Sanity có thể kiểm tra:

1. Ứng dụng đọc được cấu hình mới.
2. Pricing component gọi đúng dependency hoặc route.
3. Voucher hợp lệ được xử lý đúng.
4. Voucher không hợp lệ trả trạng thái theo contract.
5. Response và tổng tiền không bị thay đổi ngoài dự kiến.

Nếu change chạm vào network, authentication hoặc contract bên ngoài, test có thể cần integration test chứ không chỉ unit/component test. Lượt sanity là **mục đích và phạm vi được chọn**, không phải cấp độ kỹ thuật cố định.

## 9. Quy trình thực hiện sanity testing

### Bước 1 — Nhận thông tin change

Thu thập change ID, defect ID nếu có, build/version, thành phần thay đổi, requirement, owner và ghi chú triển khai. Nếu chưa biết change chạm vào đâu, yêu cầu người thực hiện hoặc Tech Lead cung cấp thông tin trước khi chọn test.

### Bước 2 — Xác định mục tiêu của lượt chạy

Viết một câu ngắn:

> “Lượt sanity này xác nhận pricing component tính phí Gold theo net amount tại ngưỡng mới và không làm thay đổi nhánh Standard.”

Mục tiêu phải cụ thể đủ để biết test nào liên quan.

### Bước 3 — Chọn test condition và test case

Ưu tiên hành vi vừa thay đổi, biên quan trọng và dependency trực tiếp. Xác định ca nào là bắt buộc, ca nào có thể chạy nếu còn thời gian và lý do.

### Bước 4 — Chuẩn bị build, dữ liệu và môi trường

Ghi nhận:

- Build/commit hoặc phiên bản.
- Môi trường và cấu hình/feature flag.
- Dữ liệu khách hàng, hạng thành viên, voucher, trạng thái.
- Dependency thật, mock, stub hoặc sandbox.
- Điều kiện reset/cleanup và quyền thực thi.

Nếu môi trường không đáp ứng điều kiện cần, không giả định kết quả sẽ tương đương production.

### Bước 5 — Thực thi và lưu evidence

Chạy test theo thứ tự hợp lý. Ghi actual result, expected result, request/trace ID, log, ảnh hoặc dữ liệu cần thiết. Nếu một test fail, dừng hoặc mở rộng theo quy tắc triage của đội; không tự bỏ qua vì lượt chạy đang bị time-box.

### Bước 6 — Phân loại kết quả

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **PASS** | Test đã chạy và đạt oracle | Lưu evidence, tiếp tục theo kế hoạch |
| **FAIL** | Actual khác expected trong điều kiện hợp lệ | Ghi defect hoặc điều tra nguyên nhân |
| **BLOCKED** | Không thể chạy do môi trường, dữ liệu, quyền hoặc dependency | Ghi trở ngại, owner và rủi ro |
| **NOT RUN** | Chưa thực thi trong lượt này | Nêu lý do và tác động |
| **INCONCLUSIVE** | Đã chạy nhưng bằng chứng/oracle không đủ để kết luận | Làm rõ requirement hoặc thiết kế lại phép thử |

### Bước 7 — Báo cáo kết luận có giới hạn

Kết luận nên nêu:

- Build, môi trường và change được kiểm tra.
- Số test PASS/FAIL/BLOCKED/NOT RUN/INCONCLUSIVE.
- Defect mới hoặc defect tái hiện.
- Phần chưa kiểm tra và rủi ro tồn dư.
- Đề xuất bước tiếp theo: tiếp tục regression, sửa lỗi, chờ môi trường hoặc dừng rollout.

Không kết luận “build tốt” nếu lượt sanity chỉ kiểm tra một component.

## 10. Sanity testing thủ công và tự động

### 10.1. Khi nào nên tự động hóa?

Sanity test phù hợp để tự động hóa khi:

- Điều kiện và oracle ổn định.
- Test được chạy thường xuyên sau mỗi build/change.
- Dữ liệu có thể tạo và cleanup an toàn.
- Thời gian thực thi thủ công lặp lại đáng kể.
- Có thể thu evidence và kết quả rõ ràng từ runner.

Ví dụ: các ca biên phí vận chuyển hoặc API contract có thể chạy tự động trong pipeline sau khi deploy test environment.

### 10.2. Khi nào nên thực hiện thủ công?

Manual sanity có ích khi:

- Change mới, chưa ổn định và cần exploratory.
- Giao diện/nội dung cần đánh giá trực quan.
- Môi trường hoặc dữ liệu không thể tự động chuẩn bị dễ dàng.
- Cần xác minh nhanh một hành vi chưa có automation đáng tin cậy.
- Người kiểm thử cần quan sát luồng và đặt câu hỏi tiếp theo.

Manual không có nghĩa thiếu kỷ luật. Vẫn cần test objective, dữ liệu, bước, expected result và evidence tối thiểu.

### 10.3. Kết hợp hai cách

Một đội có thể tự động chạy các ca sanity cốt lõi trong CI/CD, sau đó tester thực hiện một lượt exploratory hẹp trên khu vực thay đổi. Báo cáo cần phân biệt:

- Automated sanity: test IDs, pipeline run, build và kết quả.
- Manual sanity: người chạy, thiết bị/trình duyệt, bước thực hiện và bằng chứng.

Không gộp hai nhóm thành một trạng thái PASS nếu có test bắt buộc chưa chạy.

## 11. Quy tắc ra quyết định sau sanity

Sanity là một tín hiệu trong quyết định kiểm thử, không phải quyền phát hành tự động.

### 11.1. Bảng quyết định mẫu

| Kết quả | Tình huống | Hướng xử lý |
| --- | --- | --- |
| Tất cả ca bắt buộc PASS | Mục tiêu sanity đạt, không có vấn đề nghiêm trọng | Tiếp tục regression/kiểm thử theo kế hoạch |
| Có FAIL nghiêm trọng | Hành vi trọng tâm sai hoặc có nguy cơ lớn | Dừng phạm vi liên quan, ghi defect và điều tra |
| Có FAIL không rõ nguyên nhân | Có thể do sản phẩm, test hoặc môi trường | Triage; không tự chuyển thành PASS |
| Có BLOCKED | Thiếu dependency hoặc dữ liệu | Tìm cách khôi phục điều kiện hoặc đánh giá rủi ro có thẩm quyền |
| Có NOT RUN | Hết time-box hoặc chưa đủ tài nguyên | Nêu rõ khoảng trống; quyết định có cần chạy tiếp |
| Có INCONCLUSIVE | Oracle chưa rõ hoặc evidence mâu thuẫn | Làm rõ căn cứ, không kết luận đạt |

### 11.2. Sanity PASS có thể cho phép điều gì?

Theo quy ước của đội, sanity PASS thường cho phép:

- Tiếp tục regression hoặc test sâu hơn.
- Đưa build vào vòng UAT/acceptance nếu các điều kiện khác đã sẵn sàng.
- Tiếp tục bước rollout tiếp theo khi có các gate và monitoring riêng.

Sanity PASS không tự động cho phép:

- Bỏ qua regression bắt buộc.
- Đóng defect chỉ vì một ca khác đã pass.
- Khẳng định tất cả yêu cầu đã được kiểm thử.
- Phát hành tính năng rủi ro cao khi test quan trọng còn BLOCKED.

### 11.3. Ai quyết định?

QA/tester báo cáo kết quả và rủi ro. Người sở hữu change, Product Owner, release manager hoặc vai trò được tổ chức giao quyền sẽ quyết định bước tiếp theo theo quy trình. Với lỗi nghiêm trọng, security issue hoặc rủi ro tài chính, cần escalation theo chính sách thay vì để người chạy sanity tự chấp nhận.

## 12. Mẫu báo cáo sanity testing

~~~text
Run ID: SAN-2026-041
Change ID: CH-PRICE-17
Defect liên quan: BUG-217
Build: 2.4.2
Environment: Staging
Mục tiêu:
  Xác nhận phí vận chuyển Gold tại ngưỡng net 400.000 VND
  và các điều kiện trực tiếp liên quan.

Phạm vi:
  - SAN-PRICE-01 ... SAN-PRICE-05
  - Pricing component và API quote

Ngoài phạm vi:
  - Regression toàn bộ checkout
  - Performance test
  - Payment provider production

Kết quả:
  PASS: 4
  FAIL: 1
  BLOCKED: 0
  NOT RUN: 0
  INCONCLUSIVE: 0

Defect:
  BUG-221 - Standard bị miễn phí sai tại 499.999 VND

Evidence:
  - Pipeline run / request IDs / response đã khử dữ liệu

Kết luận:
  Sanity FAIL. Không chuyển sang gate tiếp theo cho pricing
  cho đến khi BUG-221 được phân tích và xử lý.

Rủi ro còn lại:
  Chưa chạy regression invoice và các vùng giao hàng.

Người thực hiện / thời điểm:
  QA owner / timestamp có timezone
~~~

Các ID và số liệu trên chỉ là ví dụ. Báo cáo thực tế cần liên kết đến artifact thật và không lưu secret hoặc dữ liệu cá nhân không cần thiết.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Mỗi người hiểu sanity theo một nghĩa | Kết quả và kỳ vọng không đồng nhất | Viết glossary chung với trigger/scope/exit criteria |
| Gọi sanity là smoke mà không phân biệt | Không biết build gate hay change-focused check | Mô tả mục đích, phạm vi và quyết định hỗ trợ |
| Dùng sanity thay regression | Tác dụng phụ ở vùng khác có thể bị bỏ sót | Chạy regression theo change impact và risk |
| Chỉ chạy lại đúng bug và gọi là sanity toàn bộ | Phạm vi quá hẹp nhưng báo cáo quá rộng | Ghi rõ confirmation/retest và giới hạn |
| Sanity không có test IDs hoặc evidence | Không thể tái hiện và audit | Lưu build, test, actual/expected và artifact |
| Time-box hết thì đánh dấu tất cả PASS | Che giấu test chưa chạy | Dùng NOT RUN/BLOCKED và nêu rủi ro |
| Luôn chạy cùng một sanity suite cho mọi change | Test thừa hoặc thiếu theo bối cảnh | Chọn test theo change impact |
| Sanity PASS đồng nghĩa phát hành an toàn | Suy rộng kết luận vượt bằng chứng | Kết hợp smoke, regression, acceptance, release readiness và monitoring |
| Không xem xét môi trường | Có thể nhầm lỗi môi trường với defect | Ghi cấu hình, dependency và dữ liệu |
| Chỉ tự động hóa vì muốn chạy nhanh | Test dễ flaky hoặc oracle yếu | Tự động hóa khi có mục tiêu, dữ liệu và assertion ổn định |

## 14. Cách thống nhất sanity trong một buổi làm việc của đội

Một buổi thống nhất có thể kéo dài ngắn hoặc dài tùy mức độ khác biệt. Nên có QA, developer, người sở hữu sản phẩm và người quản lý phát hành/vận hành nếu quy trình yêu cầu.

### Bước 1 — Thu thập cách dùng hiện tại

Hỏi từng thành viên:

- Khi nghe “chạy sanity”, bạn sẽ làm gì?
- Sự kiện nào khiến bạn chạy?
- Bạn mong đợi báo cáo gì sau đó?
- Có ví dụ gần đây nào mà cách hiểu khác nhau gây vấn đề?

Ghi lại khác biệt mà không phán xét đúng/sai ngay.

### Bước 2 — Thống nhất mục đích chính

Chọn câu trả lời cho câu hỏi:

> “Sau lượt sanity, đội cần biết điều gì để quyết định bước kiểm thử tiếp theo?”

Nếu câu trả lời là “build có thể bắt đầu test không?”, đội có thể đang mô tả smoke. Nếu là “bug cụ thể đã sửa chưa?”, đó là confirmation. Nếu là “khu vực vừa đổi có hoạt động hợp lý không?”, đó gần với sanity theo quy ước change-focused.

### Bước 3 — Chốt ranh giới và trigger

Ghi rõ:

- Build mới, bug fix, config change hay deployment nào kích hoạt.
- Thành phần và dependency nào nằm trong scope.
- Những test condition bắt buộc.
- Những test được để cho regression hoặc test sâu hơn.

### Bước 4 — Chốt cách báo cáo và quyền quyết định

Thống nhất trạng thái, template, nơi lưu evidence, người nhận kết quả và ai quyết định bước tiếp theo. Nêu rõ test BLOCKED/NOT RUN ảnh hưởng thế nào tới gate.

### Bước 5 — Thử quy ước trên một change thật

Chọn một thay đổi gần đây, áp dụng định nghĩa mới, xem thời gian và khả năng phát hiện vấn đề. Nếu quá rộng hoặc quá hẹp, điều chỉnh dựa trên evidence.

### Bước 6 — Công bố và xem lại

Đưa glossary vào nơi đội thường tra cứu, ví dụ test strategy hoặc working agreement. Review lại khi kiến trúc, pipeline hoặc quy trình release thay đổi.

## 15. Bài tập thực hành

### Bài 1 — Phân biệt mục đích lượt chạy

Gắn nhãn **SMOKE**, **SANITY**, **CONFIRMATION** hoặc **REGRESSION**:

1. Sau deploy, kiểm tra đăng nhập, xem sản phẩm, mở giỏ và vào checkout.
2. Sau sửa bug phí Gold, tái hiện đúng net amount 400.000 VND.
3. Sau thay đổi pricing, kiểm tra Gold ở ba giá trị biên và Standard ở ngưỡng liên quan.
4. Sau thay đổi pricing, kiểm tra tổng tiền trên hóa đơn và API thanh toán không bị ảnh hưởng.

**Gợi ý:** (1) Smoke; (2) Confirmation; (3) Sanity theo quy ước change-focused; (4) Regression.

### Bài 2 — Phát hiện định nghĩa mơ hồ

Một ticket ghi: “Run sanity before merge.” Hãy liệt kê ít nhất năm thông tin cần làm rõ.

**Gợi ý:** Trigger là trước merge hay sau deploy? Mục tiêu là kiểm tra build hay change? Test IDs nào? Môi trường nào? Ai chạy? Có dependency nào? Exit criteria? Kết quả BLOCKED được xử lý thế nào? Merge gate có yêu cầu test khác không?

### Bài 3 — Chọn phạm vi sanity theo change

Một change chỉ cập nhật cách hiển thị nhãn trạng thái đơn. Hãy đề xuất các test sanity và nêu những test không cần mặc định chạy trong lượt này.

**Gợi ý:** Kiểm tra nhãn cho trạng thái chính, trạng thái chờ/lỗi, responsive và nội dung dễ hiểu; kiểm tra mapping trạng thái từ API nếu thay đổi liên quan. Không mặc định chạy toàn bộ performance suite hoặc toàn bộ thanh toán nếu không có impact.

### Bài 4 — Xử lý kết quả không đầy đủ

Sanity có 4 test bắt buộc: 3 PASS, 1 BLOCKED vì dịch vụ voucher sandbox ngừng hoạt động. Bạn có thể báo “Sanity PASS” không?

**Gợi ý:** Không. Báo 3 PASS, 1 BLOCKED, nêu mục tiêu bị ảnh hưởng và rủi ro chưa có bằng chứng. Người có thẩm quyền quyết định có thể tiếp tục một phần kiểm thử khác hay phải chờ dependency.

### Bài 5 — Viết glossary cho đội

Soạn một quy ước sanity testing ngắn cho đội của bạn gồm trigger, purpose, scope, depth, time-box, exit criteria và owner.

**Gợi ý:** Định nghĩa nên đủ rõ để hai thành viên độc lập chọn được phạm vi gần giống nhau cho cùng change. Thử nghiệm trên một change thực tế để kiểm tra tính nhất quán.

### Bài 6 — Đánh giá một báo cáo sanity

Báo cáo: “Sanity passed. All good.” Không có build, test IDs, môi trường hoặc evidence.

Hãy nêu ít nhất sáu thông tin cần bổ sung và một kết luận mà người đọc chưa được phép rút ra.

**Gợi ý:** Cần build, change ID, mục tiêu, scope, test IDs, số lượng trạng thái, actual/expected, evidence, người chạy và rủi ro còn lại. Không được kết luận toàn bộ regression hoặc toàn hệ thống đã đạt.

## 16. Checklist sử dụng sanity testing

- [ ] Đội có glossary mô tả rõ sanity và phân biệt với smoke, confirmation và regression.
- [ ] Mỗi lượt chạy có trigger và mục tiêu cụ thể.
- [ ] Phạm vi được chọn theo change impact và risk.
- [ ] Test condition/test case bắt buộc có ID và oracle.
- [ ] Build, môi trường, cấu hình và dữ liệu được ghi nhận.
- [ ] Dependency thật/mock/sandbox được mô tả khi có ảnh hưởng đến bằng chứng.
- [ ] Time-box không khiến test chưa chạy bị ghi PASS.
- [ ] PASS, FAIL, BLOCKED, NOT RUN và INCONCLUSIVE được phân biệt.
- [ ] Evidence và defect liên quan có thể truy nguyên.
- [ ] Kết luận không vượt quá phạm vi đã kiểm tra.
- [ ] Regression và các test sâu hơn vẫn được lập kế hoạch theo rủi ro.
- [ ] Người có thẩm quyền quyết định bước tiếp theo và rủi ro chấp nhận.
- [ ] Glossary được review khi quy trình hoặc kiến trúc thay đổi.

## 17. Ghi nhớ

**Sanity testing không có một cách hiểu vận hành duy nhất được mọi đội sử dụng giống nhau.** Có đội dùng nó cho lượt kiểm tra hẹp theo change, có đội dùng gần với smoke hoặc kiểm tra sơ bộ sau bug fix. Điều đó khiến việc thống nhất glossary nội bộ trở nên quan trọng hơn tranh luận tên gọi.

Một quy ước sanity rõ cần nêu trigger, mục đích, phạm vi, độ sâu, time-box, tiêu chí kết thúc, owner và cách báo cáo. Hãy phân biệt sanity với smoke (build có đủ ổn định để test tiếp?), confirmation (defect cụ thể đã được sửa?) và regression (thay đổi có gây tác dụng phụ?). Kết quả chỉ chứng minh những điều kiện đã chạy với oracle và môi trường đã ghi nhận. **Dùng đúng mục đích và giới hạn của từng lượt chạy giúp đội phối hợp tốt hơn, ra quyết định có căn cứ và không tạo cảm giác an toàn vượt quá bằng chứng.**
