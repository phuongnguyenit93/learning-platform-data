# Assumption và điều kiện khiến ca kiểm thử chưa thể tiếp tục

> **Assertion và quan sát** — Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Khi thực thi test, có những điều kiện mà người kiểm thử tạm chấp nhận là đúng nhưng chưa có bằng chứng xác nhận. Những điều kiện đó là assumption. Nếu assumption không đúng, hoặc một tiền điều kiện, dữ liệu, quyền truy cập hay dịch vụ phụ thuộc không sẵn sàng, test có thể chưa đủ cơ sở để chạy hoặc kết luận. Bài học hướng dẫn nhận diện và ghi nhận assumption, kiểm tra điều kiện sẵn sàng, phân biệt test bị chặn với test thất bại, xử lý khi điều kiện thay đổi và lưu bằng chứng để quyết định tiếp tục, dừng hay chạy lại.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích assumption trong kiểm thử và phân biệt assumption với fact, precondition, dependency và assertion.
2. Nhận diện những giả định có thể ảnh hưởng tới tính hợp lệ của kết quả test.
3. Chuyển assumption quan trọng thành điều kiện có thể xác minh hoặc thành câu hỏi cần người có trách nhiệm xác nhận.
4. Xác định điều kiện khiến một test case chưa thể bắt đầu hoặc phải dừng giữa chừng.
5. Phân biệt Pass, Fail, Blocked, Not run, Skipped và Inconclusive theo quy ước của dự án.
6. Tránh ghi Fail cho sản phẩm khi nguyên nhân thực tế là môi trường, dữ liệu, quyền hoặc dịch vụ phụ thuộc không sẵn sàng.
7. Thiết kế readiness check, stop condition và quy trình xử lý blocker.
8. Ghi nhận assumption, bằng chứng, người xác nhận, mức ảnh hưởng và thời điểm cần xem lại.
9. Đánh giá tác động khi assumption bị bác bỏ hoặc điều kiện thay đổi giữa lần chạy.
10. Kết hợp assertion với quan sát để đưa ra kết luận có căn cứ và có thể truy vết.

## 1. Tình huống mở đầu: test chưa chạy được có phải là test Fail?

Một tester được giao kiểm tra chức năng thanh toán bằng thẻ trên môi trường staging. Test case đã mô tả đầy đủ:

- Người dùng có tài khoản đang hoạt động.
- Giỏ hàng có sản phẩm còn hàng.
- Payment gateway sandbox chấp nhận giao dịch.
- Người dùng xác nhận thanh toán.
- Đơn hàng chuyển sang trạng thái đã thanh toán theo hợp đồng.

Tester đăng nhập thành công và tạo giỏ hàng. Tuy nhiên, gateway sandbox đang bảo trì nên request thanh toán không thể gửi đi. Tester không quan sát được hành vi của ứng dụng khi gateway phản hồi thành công hoặc từ chối.

Nếu ghi test Fail, báo cáo sẽ khiến người đọc hiểu rằng sản phẩm đã xử lý sai một tình huống thanh toán. Nhưng test chưa hề đến được điều kiện cần kiểm chứng. Kết quả đúng hơn là **Blocked** do phụ thuộc không sẵn sàng.

Một tình huống khác: tài liệu test ghi assumption rằng tài khoản có quyền CUSTOMER. Khi chạy, tài khoản thực tế là ADMIN. Test vẫn chạy nhưng kiểm tra quyền truy cập theo vai trò khách hàng. Kết quả có thể không còn giá trị vì dữ liệu ban đầu không đúng.

Hai tình huống cho thấy cần phân biệt:

- Điều gì được giả định là đúng?
- Điều gì bắt buộc phải đúng trước khi test?
- Điều kiện nào đã được xác minh?
- Test đã thực sự thực hiện hành vi cần kiểm tra chưa?
- Có đủ bằng chứng để kết luận sản phẩm Fail hay chưa?

**Assumption và điều kiện sẵn sàng quyết định liệu một phép kiểm thử có thể tạo ra bằng chứng đáng tin cậy hay không.**

## 2. Assumption trong kiểm thử là gì?

**Assumption (giả định)** là một điều kiện hoặc nhận định được tạm chấp nhận là đúng để lập kế hoạch hoặc thực hiện công việc, trong khi tại thời điểm đó chưa có đủ bằng chứng trực tiếp để xác nhận.

Trong kiểm thử phần mềm, assumption có thể liên quan đến:

- Môi trường đã triển khai đúng build.
- Tài khoản test thuộc đúng vai trò.
- Dữ liệu seed vẫn còn nguyên.
- Dịch vụ ngoài đang hoạt động.
- Đồng hồ server được đồng bộ.
- Một API giữ nguyên hợp đồng tương thích.
- Một callback sẽ đến trong khoảng thời gian xác định.
- Một feature flag đã được bật.
- Một tập người dùng nằm trong phạm vi hỗ trợ.
- Một thao tác trước đó đã hoàn tất thành công.

Assumption có thể cần thiết vì người kiểm thử không thể xác minh mọi điều ngay từ đầu. Tuy nhiên, assumption phải được nhận diện và quản lý. Nếu một giả định quan trọng sai, test có thể chạy trong điều kiện không hợp lệ hoặc dẫn tới kết luận sai.

### 2.1. Ví dụ assumption

| Assumption | Vì sao có thể ảnh hưởng tới test? | Cách xác minh gợi ý |
| --- | --- | --- |
| Build staging là bản release candidate được chỉ định | Chạy nhầm build khiến kết quả không đại diện | Kiểm tra build ID hoặc artifact digest |
| Tài khoản test có vai trò CUSTOMER | Quyền khác làm thay đổi hành vi | Kiểm tra role/permission trước test |
| Gateway đang ở chế độ sandbox | Có nguy cơ gọi nhầm dịch vụ thật | Xác minh endpoint và cấu hình môi trường |
| Queue consumer đang hoạt động | Event có thể không được xử lý | Kiểm tra health và trạng thái consumer |
| Server dùng UTC | Điều kiện hết hạn có thể bị đánh giá sai | Xác minh timezone và nguồn đồng hồ |
| Email sandbox giữ thư theo recipient | Test có thể đọc nhầm email cũ | Dùng mailbox riêng hoặc correlation ID |

### 2.2. Assumption không phải sự thật đã được xác nhận

Câu “database đang hoạt động” là assumption nếu người viết chỉ suy đoán từ lần chạy trước. Khi đã kiểm tra health endpoint, kết nối và truy vấn cần thiết, nó trở thành một nhận định có bằng chứng tại thời điểm kiểm tra.

Bằng chứng cũng có giới hạn. Health check thành công lúc 09:00 không bảo đảm database sẽ sẵn sàng suốt cả ngày. Vì vậy, cần xác định bằng chứng được thu ở thời điểm nào và có cần kiểm tra lại trước bước quan trọng hay không.

### 2.3. Assumption có thể đúng trong một phạm vi, sai ở phạm vi khác

Ví dụ “API trả response trong vòng hai giây” có thể đúng trong môi trường test với dữ liệu nhỏ, nhưng không đúng dưới tải cao. Assumption phải nêu phạm vi:

- API nào?
- Phiên bản nào?
- Môi trường nào?
- Mức tải và dữ liệu nào?
- Khoảng thời gian nào?
- Có phụ thuộc dịch vụ ngoài không?

Giả định càng mơ hồ thì càng khó xác minh và càng dễ bị dùng sai.

## 3. Phân biệt assumption với các khái niệm liên quan

### 3.1. Assumption và fact

- **Assumption:** điều tạm được chấp nhận nhưng chưa có đủ bằng chứng xác nhận.
- **Fact:** thông tin đã được xác minh bằng nguồn hoặc bằng chứng phù hợp trong phạm vi cụ thể.

Ví dụ:
- Assumption: tài khoản test có quyền CUSTOMER.
- Fact tại thời điểm kiểm tra: truy vấn quyền cho account-test-07 trả về role CUSTOMER trên staging build đã ghi nhận.

Không nên gọi một điều là fact chỉ vì nó được ghi trong test case. Testware cũng có thể lỗi thời.

### 3.2. Assumption và precondition

**Precondition (tiền điều kiện)** là trạng thái phải thỏa trước khi bắt đầu test case. Precondition có thể được xác minh bằng một hoặc nhiều assumption, nhưng hai khái niệm không đồng nghĩa.

Ví dụ:

- Precondition: tài khoản đang ở trạng thái LOCKED.
- Assumption ban đầu: fixture đã tạo tài khoản LOCKED.
- Kiểm tra thực tế: đọc trạng thái tài khoản và xác nhận LOCKED.

Nếu precondition không đạt, test chưa sẵn sàng để chạy. Nếu assumption về fixture sai, cần sửa setup hoặc tạo lại fixture trước khi thực thi.

### 3.3. Assumption và dependency

**Dependency (phụ thuộc)** là thành phần, dịch vụ, dữ liệu, quyền hoặc hoạt động khác mà test cần để tiếp tục.

Ví dụ:
- Payment gateway sandbox.
- Identity provider.
- Database.
- Message broker.
- Dịch vụ gửi email.
- Một test setup khác đã tạo dữ liệu.

Assumption có thể mô tả kỳ vọng về dependency, chẳng hạn “gateway sandbox đang sẵn sàng”. Dependency là thứ cần có; assumption là nhận định tạm thời về trạng thái hoặc hành vi của nó.

### 3.4. Assumption và assertion

**Assertion (khẳng định kiểm thử)** là điều kiện được kiểm tra trong quá trình hoặc sau khi thực thi để xác định actual result có phù hợp expected result hay không.

Ví dụ:
- Assertion: response có mã 201.
- Assertion: đơn hàng có trạng thái CREATED.
- Assertion: người dùng không đọc được dữ liệu thuộc tenant khác.

Assumption thường được dùng trước hoặc trong quá trình lập kế hoạch; assertion là phép kiểm tra có thể đưa ra kết quả dựa trên quan sát. Không nên biến một assumption chưa xác minh thành assertion về sản phẩm.

Ví dụ không hợp lệ:
- Assumption: gateway luôn trả thành công.
- Assertion: mọi giao dịch đều phải thành công.

Nếu gateway từ chối theo hợp đồng, assertion trên sẽ kết luận sai. Cần kiểm soát response và expected result theo kịch bản cụ thể.

### 3.5. Assumption, risk và blocker

- **Risk:** khả năng một điều không chắc chắn gây ảnh hưởng tiêu cực.
- **Blocker:** trở ngại thực tế khiến test không thể bắt đầu hoặc tiếp tục một cách đáng tin cậy.
- **Assumption:** điều được tạm chấp nhận, có thể trở thành nguồn risk nếu sai.

Một assumption chưa xác minh không tự động là blocker. Nếu có thể kiểm tra nó trong setup, test vẫn có thể tiếp tục sau khi xác minh. Nếu không thể xác minh một assumption trọng yếu và kết quả phụ thuộc vào nó, test có thể phải dừng hoặc được đánh dấu Inconclusive theo quy ước.

### 3.6. Bảng phân biệt nhanh

| Khái niệm | Vai trò | Câu hỏi |
| --- | --- | --- |
| Assumption | Điều tạm chấp nhận | Ta đang cho rằng điều gì đúng? |
| Fact | Điều có bằng chứng | Ta đã xác minh điều gì và bằng chứng ở đâu? |
| Precondition | Điều kiện phải đạt trước test | Cần trạng thái nào để bắt đầu? |
| Dependency | Thành phần hoặc điều kiện phụ thuộc | Test cần ai/cái gì hoạt động? |
| Assertion | Điều kiện dùng để đánh giá actual result | Ta kiểm tra kết quả nào? |
| Risk | Tác động có thể xảy ra từ bất định | Nếu giả định sai thì hậu quả gì? |
| Blocker | Trở ngại ngăn thực thi đáng tin cậy | Điều gì khiến ta chưa thể tiếp tục? |

## 4. Nhận diện assumption trong test case

Assumption thường ẩn trong những câu có vẻ hiển nhiên. Khi đọc test case, hãy tìm các từ hoặc ý sau:

- “Đã sẵn sàng”.
- “Đang hoạt động”.
- “Hợp lệ”.
- “Đã được cấu hình”.
- “Sẽ phản hồi”.
- “Luôn có”.
- “Đã đồng bộ”.
- “Không thay đổi”.
- “Được hỗ trợ”.
- “Đã hoàn tất”.
- “Có thể truy cập”.
- “Dữ liệu đã tồn tại”.

Những từ này không sai, nhưng cần biết chúng dựa trên bằng chứng nào.

### 4.1. Đọc tiền điều kiện và tìm điều chưa được chứng minh

Ví dụ:

> Tài khoản có quyền quản trị và đã đăng nhập.

Cần hỏi:
- Quyền quản trị được gán ở đâu?
- Tài khoản có bị vô hiệu hóa không?
- Session còn hạn không?
- Token có đúng audience và scope không?
- Test có đang dùng nhầm tenant không?

Một câu tiền điều kiện có thể chứa nhiều assumption độc lập.

### 4.2. Đọc dữ liệu test và tìm trạng thái ngầm

Ví dụ:

> Sử dụng đơn hàng đã thanh toán.

Cần hỏi:
- Payment record có tồn tại không?
- Số tiền có khớp với order total không?
- Giao dịch thuộc sandbox nào?
- Đơn có bị hoàn tiền hoặc hủy sau đó không?
- Lịch sử sự kiện có đủ không?

Chỉ có trường status = PAID chưa chắc đã biểu diễn đầy đủ trạng thái nghiệp vụ.

### 4.3. Đọc bước thực hiện và tìm dependency

Ví dụ:

> Chờ email xác nhận được gửi.

Cần hỏi:
- Dịch vụ email có hoạt động không?
- Worker có đang chạy không?
- Test đang đọc đúng mailbox không?
- Có thể phân biệt email mới với email cũ không?
- Timeout chờ được xác định thế nào?

Nếu dependency chưa sẵn sàng, test có thể bị chặn trước khi assertion về email có ý nghĩa.

### 4.4. Đọc expected result và tìm giả định về hợp đồng

Ví dụ:

> API trả lỗi 409 khi tài nguyên đã tồn tại.

Cần hỏi:
- API contract có quy định 409 không?
- Phiên bản đang test có cùng hợp đồng không?
- Tài nguyên đã tồn tại trong đúng tenant chưa?
- Request có gửi đúng identity và payload không?

Expected result phải dựa trên yêu cầu hoặc hợp đồng đã được xác nhận, không chỉ dựa vào suy đoán của người viết.

## 5. Ghi nhận và quản lý assumption

Một assumption quan trọng nên được ghi lại để người thực hiện và người review hiểu giới hạn của phép thử.

### 5.1. Các trường nên có

| Trường | Nội dung |
| --- | --- |
| Assumption ID | Mã định danh |
| Nội dung | Điều đang được tạm chấp nhận |
| Phạm vi | Test, suite, môi trường hoặc phiên bản áp dụng |
| Lý do | Vì sao cần giả định điều này |
| Nguồn | Tài liệu, trao đổi hoặc quan sát dẫn tới giả định |
| Mức ảnh hưởng | Hậu quả nếu assumption sai |
| Khả năng xác minh | Có thể kiểm tra trước test hay không |
| Cách xác minh | Lệnh, API, health check, người xác nhận hoặc bằng chứng |
| Owner | Người chịu trách nhiệm xác nhận |
| Trạng thái | Open, Verified, Rejected, Expired hoặc trạng thái tương đương |
| Thời điểm xem lại | Khi nào hoặc sau thay đổi nào phải đánh giá lại |

Không phải mọi assumption nhỏ đều cần một bản ghi riêng. Ưu tiên các assumption có thể làm sai kết quả, ảnh hưởng bảo mật, dữ liệu hoặc quyết định phát hành.

### 5.2. Ví dụ assumption log

| ID | Assumption | Ảnh hưởng nếu sai | Cách xác minh | Trạng thái |
| --- | --- | --- | --- | --- |
| ASM-01 | Build staging đúng release candidate | Kết quả không thuộc build cần đánh giá | Kiểm tra build ID | Verified |
| ASM-02 | Gateway dùng sandbox | Có thể tạo giao dịch thật | Kiểm tra endpoint và account mode | Open |
| ASM-03 | Tài khoản thuộc tenant A | Test quyền truy cập sai phạm vi | Kiểm tra tenant ID | Verified |
| ASM-04 | Email worker xử lý trong 30 giây | Test có thể timeout sai | Kiểm tra worker health và SLA test | Open |

Bảng là ví dụ minh họa. Trạng thái Verified chỉ nên được gán sau khi lưu bằng chứng phù hợp.

### 5.3. Ưu tiên assumption theo rủi ro

Có thể đánh giá theo hai chiều:

- Khả năng assumption sai.
- Mức ảnh hưởng nếu assumption sai.

Một cách phân loại đơn giản:

| Khả năng sai | Ảnh hưởng | Cách xử lý gợi ý |
| --- | --- | --- |
| Thấp | Thấp | Ghi nhận nếu cần; có thể xác minh theo lịch |
| Cao | Thấp | Kiểm tra nhanh trước khi chạy |
| Thấp | Cao | Xác minh bằng nguồn tin cậy trước test |
| Cao | Cao | Không dựa vào assumption; cần xác minh hoặc chặn test |

Đối với thanh toán, quyền truy cập, dữ liệu nhạy cảm và thao tác có side effect, assumption trọng yếu cần được xác minh trước khi thực hiện.

### 5.4. Khi nào assumption hết hiệu lực?

Assumption có thể mất hiệu lực khi:

- Build hoặc release thay đổi.
- Cấu hình môi trường thay đổi.
- Dependency được nâng phiên bản.
- Dữ liệu test được reset hoặc seed lại.
- Tài khoản hoặc quyền được cập nhật.
- Hợp đồng API thay đổi.
- Feature flag đổi trạng thái.
- Lịch bảo trì hoặc sự cố dịch vụ xảy ra.
- Quá thời hạn xác nhận đã đặt.

Không nên dùng kết quả Verified từ một lần chạy cũ cho môi trường đã thay đổi mà không kiểm tra lại.

## 6. Điều kiện khiến test chưa thể bắt đầu

Một test case chỉ nên bắt đầu khi những điều kiện thiết yếu đã được xác minh. Các điều kiện sau thường khiến test bị chặn.

### 6.1. Build hoặc artifact không đúng

Ví dụ:
- Chưa deploy build được giao.
- Build ID không xác định.
- Frontend và backend lệch phiên bản ngoài ma trận hỗ trợ.
- Migration chưa chạy.
- Artifact bị lỗi hoặc thiếu.

Cách xử lý:
- Kiểm tra build ID, commit hoặc image digest.
- Đối chiếu với release candidate.
- Xác minh deployment hoàn tất.
- Ghi Blocked nếu không thể xác nhận phiên bản.

### 6.2. Môi trường không sẵn sàng

Ví dụ:
- Ứng dụng không khởi động.
- Database không kết nối.
- Service health check không đạt.
- DNS hoặc chứng chỉ lỗi.
- Queue consumer chưa chạy.
- Môi trường đang bảo trì.

Cần phân biệt:
- Môi trường lỗi do cấu hình/deployment.
- Môi trường đang có sự cố ngoài phạm vi test.
- Sản phẩm không đáp ứng health contract.

Nếu mục tiêu test chính là health check, việc health check fail có thể là kết quả Fail của test đó. Nếu test đang kiểm tra chức năng thanh toán và môi trường không khởi động được, đó có thể là Blocked.

### 6.3. Tiền điều kiện dữ liệu không đạt

Ví dụ:
- Tài khoản chưa được tạo.
- Đơn hàng không ở trạng thái yêu cầu.
- Sản phẩm hết hàng ngoài dự kiến.
- Mã giảm giá đã được sử dụng.
- Dữ liệu quan hệ không nhất quán.
- Fixture hoặc seed data thiếu.

Cách xử lý:
- Kiểm tra dữ liệu bằng phương thức được phép.
- Tạo lại fixture hoặc reset theo quy trình.
- Xác minh bất biến dữ liệu.
- Không sửa dữ liệu production hoặc vùng dùng chung ngoài quyền hạn.
- Chỉ bắt đầu lại khi tiền điều kiện đạt.

### 6.4. Thiếu quyền hoặc thông tin xác thực

Ví dụ:
- Tài khoản test không có role cần thiết.
- Token hết hạn.
- Secret chưa được cấp.
- Chứng chỉ client không hợp lệ.
- Tài khoản bị khóa.
- Quyền truy cập môi trường bị thu hồi.

Nếu test nhằm kiểm tra chính sách từ chối truy cập, việc bị từ chối có thể là expected result. Nhưng nếu tester không có quyền để vào môi trường thực thi test, đây là blocker về quyền truy cập.

### 6.5. Dependency không sẵn sàng

Ví dụ:
- Payment sandbox bảo trì.
- Email provider không phản hồi.
- API bên ngoài bị rate limit.
- Message broker không kết nối.
- Dịch vụ giả lập chưa được khởi động.

Nếu test cần dependency đó để đi tới assertion, không nên ghi Fail cho sản phẩm chỉ vì dependency không sẵn sàng.

### 6.6. Thiếu dữ liệu hoặc đặc tả cần thiết

Ví dụ:
- Không rõ trạng thái nào được coi là hợp lệ.
- Expected result chưa được chủ sản phẩm xác nhận.
- Thiếu test account.
- Không có dữ liệu biên cần thiết.
- API contract chưa thống nhất.
- Quy tắc thời gian hoặc làm tròn chưa được định nghĩa.

Có thể tiếp tục những phần độc lập nếu không làm sai mục tiêu, nhưng không nên tự bịa expected result cho phần đang thiếu căn cứ.

### 6.7. Điều kiện an toàn chưa được bảo đảm

Ví dụ:
- Chưa xác nhận endpoint là sandbox.
- Dữ liệu test có thể là dữ liệu khách hàng thật.
- Cleanup có thể xóa tài nguyên của nhóm khác.
- Test có thể gửi email hoặc SMS ra bên ngoài.
- Test có thể tạo giao dịch tài chính thật.
- Không có quyền thực hiện thao tác cần thiết.

Khi rủi ro side effect chưa được kiểm soát, dừng trước hành động đó và xác minh phạm vi an toàn.

## 7. Điều kiện khiến test phải dừng giữa chừng

Một test có thể bắt đầu hợp lệ nhưng gặp blocker trong quá trình thực thi.

### 7.1. Dependency mất kết nối

Ví dụ, gateway đang hoạt động lúc setup nhưng mất kết nối khi test gửi request. Cần ghi nhận bước đã hoàn thành, thời điểm mất kết nối và request ID.

Không nên tự động chạy lại toàn bộ test nếu hành động trước đó có thể đã tạo giao dịch. Trước khi retry, cần xác minh trạng thái side effect và tính idempotent.

### 7.2. Dữ liệu bị thay đổi bởi tiến trình khác

Ví dụ, một test khác thay đổi trạng thái đơn hoặc tài khoản dùng chung. Actual result không còn phản ánh điều kiện ban đầu.

Cần:
- Dừng phép thử bị ảnh hưởng.
- Ghi object ID và trạng thái trước/sau nếu có.
- Xác định nguồn thay đổi.
- Cô lập dữ liệu hoặc tạo fixture riêng.
- Chạy lại sau khi điều kiện được khôi phục.

### 7.3. Môi trường drift trong lúc chạy

Môi trường có thể thay build, feature flag, cấu hình hoặc service version giữa test run. Khi phát hiện, cần xác định phạm vi test bị ảnh hưởng.

Nếu thay đổi xảy ra giữa một test case, không nên ghép kết quả trước và sau thay đổi thành một kết luận duy nhất nếu điều kiện không còn nhất quán.

### 7.4. Test runner hoặc công cụ quan sát gặp lỗi

Ví dụ:
- Runner bị ngắt.
- Log không được ghi.
- Browser session bị đóng.
- Test harness không nhận callback.
- Đồng hồ điều khiển không hoạt động.

Nếu thiếu khả năng quan sát cần thiết để đánh giá expected result, kết quả có thể là Inconclusive hoặc Blocked theo quy ước. Không tự ghi Pass chỉ vì không nhìn thấy lỗi.

### 7.5. Stop condition do an toàn hoặc dữ liệu

Dừng khi:
- Có dấu hiệu gọi nhầm production.
- Có nguy cơ tạo giao dịch thật.
- Test tác động tới dữ liệu ngoài phạm vi.
- Credential bị lộ.
- Cleanup có thể phá hủy tài nguyên dùng chung.
- Một hành động có thể gây side effect không thể đảo ngược ngoài sandbox.

Ghi lại bước đã dừng, phạm vi ảnh hưởng và bằng chứng an toàn đã thu thập. Không tiếp tục chỉ để hoàn thành checklist.

## 8. Phân biệt Pass, Fail, Blocked và Inconclusive

Đây là quyết định quan trọng để báo cáo trung thực.

### 8.1. Pass

Ghi Pass khi:
- Setup và tiền điều kiện cần thiết đạt.
- Test đã thực thi đủ các bước thuộc phạm vi.
- Actual result phù hợp expected result.
- Bằng chứng đủ để đánh giá.
- Không có điều kiện chưa xác minh làm vô hiệu kết luận.

Pass chỉ áp dụng cho phạm vi đã kiểm tra, không chứng minh mọi biến thể đều đúng.

### 8.2. Fail

Ghi Fail khi:
- Điều kiện setup và tiền điều kiện hợp lệ.
- Test đã thực thi hành vi cần kiểm tra.
- Actual result khác expected result theo căn cứ.
- Sai khác có bằng chứng đủ tin cậy.

Ví dụ: gateway sandbox phản hồi thành công hợp lệ nhưng ứng dụng ghi đơn thành PAYMENT_FAILED trái với hợp đồng.

### 8.3. Blocked

Ghi Blocked khi một trở ngại ngăn test bắt đầu hoặc tiếp tục một cách đáng tin cậy.

Ví dụ:
- Gateway sandbox không sẵn sàng.
- Tài khoản cần thiết chưa được cấp.
- Build không đúng.
- Database test không truy cập được.
- Dữ liệu tiền điều kiện không thể chuẩn bị.

Blocked không có nghĩa sản phẩm đã Fail hoặc Pass. Nó cho biết chưa có kết luận hợp lệ.

### 8.4. Not run và Skipped

- **Not run:** test chưa được thực hiện trong vòng hiện tại.
- **Skipped:** test được chủ động bỏ qua theo quy tắc hoặc quyết định đã ghi nhận.

Skipped cần có lý do, chẳng hạn tính năng không nằm trong build hoặc một suite đã bị loại khỏi phạm vi release. Không nên dùng Skipped để che giấu blocker chưa xử lý.

### 8.5. Inconclusive

**Inconclusive (chưa đủ cơ sở kết luận)** dùng khi đã thực hiện một phần hoặc thu được kết quả nhưng bằng chứng không đủ để xác định Pass hay Fail.

Ví dụ:
- Response bị mất và không thể xác minh giao dịch đã được xử lý hay chưa.
- Log bị mất đúng thời điểm xảy ra sai khác.
- Một dependency trả dữ liệu không xác định.
- Hai nguồn quan sát mâu thuẫn và chưa thể phân giải.

Một số công cụ không có trạng thái Inconclusive riêng. Khi đó, dùng trạng thái dự án quy định và ghi rõ lý do, không tự tạo status không được hỗ trợ.

### 8.6. Bảng quyết định

| Tình huống | Trạng thái thường phù hợp | Lý do |
| --- | --- | --- |
| Setup đạt, hành vi đúng | Pass | Có bằng chứng phù hợp |
| Setup đạt, hành vi sai theo expected | Fail | Sai khác thuộc phạm vi sản phẩm |
| Build sai hoặc dependency không sẵn sàng trước test | Blocked | Chưa thể thực thi hợp lệ |
| Test đang chạy nhưng môi trường mất ổn định | Blocked hoặc Inconclusive | Phụ thuộc mức bằng chứng và quy ước |
| Chưa chạy do chưa đến lịch | Not run | Chưa có lần thực thi |
| Chủ động bỏ qua theo phạm vi đã duyệt | Skipped | Có quyết định và lý do |
| Có kết quả nhưng thiếu bằng chứng quyết định | Inconclusive | Chưa đủ cơ sở kết luận |

## 9. Phân biệt blocker của môi trường với defect của sản phẩm

Không phải mọi lỗi xuất hiện trong lúc test đều là blocker. Cũng không phải mọi blocker đều là lỗi môi trường. Cần xác định mục tiêu test và ranh giới trách nhiệm.

### 9.1. Khi môi trường là đối tượng kiểm thử

Nếu test case được thiết kế để xác minh hệ thống có khởi động đúng, kết nối database đúng hoặc phát hiện cấu hình thiếu, môi trường có thể là đối tượng kiểm thử. Sai khác trong phạm vi đó có thể là Fail.

Ví dụ:
- Test deployment health yêu cầu service readiness endpoint trả trạng thái healthy.
- Endpoint trả unhealthy do ứng dụng không khởi động sau deploy.
- Đây là kết quả Fail của kiểm thử deployment/health.

### 9.2. Khi môi trường chỉ là điều kiện để kiểm thử chức năng

Nếu mục tiêu là kiểm tra tính toán hóa đơn, nhưng database staging bị ngắt kết nối trước khi gọi chức năng, test tính toán chưa được thực hiện. Trạng thái thường là Blocked.

### 9.3. Dùng câu hỏi phân loại

1. Điều kiện đang gặp có nằm trong mục tiêu hoặc expected result của test không?
2. Tiền điều kiện đã được xác minh chưa?
3. Test đã đến được hành vi cần kiểm tra chưa?
4. Actual result có thể quy về sản phẩm bằng bằng chứng không?
5. Nếu thay môi trường bằng một baseline hợp lệ, sai khác có còn tái hiện không?

Nếu câu trả lời cho câu 1 và 3 là không, thường không đủ cơ sở ghi Fail cho chức năng chính.

### 9.4. Không kết luận nguyên nhân quá sớm

Một request timeout có thể do:
- Ứng dụng không gửi request.
- Network test bị lỗi.
- Gateway không sẵn sàng.
- Timeout cấu hình quá ngắn.
- Dịch vụ xử lý chậm.
- Test runner mất kết nối.

Ghi lại bằng chứng và phân loại sơ bộ. Chỉ gán defect cho thành phần cụ thể khi có đủ căn cứ.

## 10. Readiness check trước khi chạy

Readiness check là tập hợp kiểm tra ngắn để xác nhận test có thể bắt đầu trong điều kiện đã định.

### 10.1. Checklist readiness

- [ ] Đúng build, commit hoặc artifact ID.
- [ ] Đúng môi trường và endpoint.
- [ ] Schema/migration đúng phiên bản.
- [ ] Dịch vụ phụ thuộc cần thiết sẵn sàng.
- [ ] Tài khoản, role và quyền phù hợp.
- [ ] Dữ liệu tiền điều kiện tồn tại và nhất quán.
- [ ] Feature flag và cấu hình đúng.
- [ ] Clock/timezone/locale đúng khi có liên quan.
- [ ] Sandbox/mock được xác nhận, không gọi nhầm hệ thống thật.
- [ ] Test runner và công cụ quan sát sẵn sàng.
- [ ] Không có tài nguyên tồn dư làm sai điều kiện.
- [ ] Có phương án cleanup cho side effect có thể phát sinh.

Không phải test nào cũng cần mọi mục. Chỉ chọn điều kiện liên quan, nhưng các điều kiện trọng yếu phải được xác minh trước hành động có side effect.

### 10.2. Health check không thay thế toàn bộ readiness

Health endpoint có thể trả healthy trong khi:
- Tài khoản test không có quyền.
- Dữ liệu fixture bị thiếu.
- Queue consumer không xử lý được loại message cần dùng.
- Gateway sandbox không có tài khoản phù hợp.
- Feature flag đang tắt.

Readiness cần kiểm tra đúng các dependency và điều kiện mà test sẽ sử dụng.

### 10.3. Ghi nhận readiness evidence

Có thể lưu:
- Timestamp và timezone.
- Build ID.
- Environment ID.
- Health check result.
- Dependency status.
- Data fixture ID.
- Account/role test ID đã làm sạch thông tin nhạy cảm.
- Config revision.
- Test run ID.

Bằng chứng nên gắn với lần thực thi cụ thể, không chỉ tham chiếu một ảnh chụp từ tuần trước.

## 11. Xử lý blocker theo quy trình

~~~mermaid
flowchart TD
    A["Chuẩn bị chạy test"] --> B["Kiểm tra assumption và precondition"]
    B --> C{"Điều kiện trọng yếu đã đạt?"}
    C -- "Có" --> D["Thực thi test"]
    C -- "Không" --> E["Ghi blocker và bằng chứng"]
    E --> F["Xác định owner và hành động khắc phục"]
    F --> G["Khắc phục / xác minh lại"]
    G --> H{"Điều kiện đã đạt?"}
    H -- "Có" --> I["Reset nếu cần và chạy test"]
    H -- "Không" --> J["Giữ Blocked hoặc Escalate"]
    D --> K["Đánh giá actual so với expected"]
    K --> L["Pass / Fail / Inconclusive"]
~~~

### 11.1. Mô tả blocker có thể hành động

Một báo cáo blocker cần có:

- Test case ID và test run ID.
- Điều kiện cần đạt.
- Actual condition.
- Thời điểm và môi trường.
- Bước bị chặn.
- Bằng chứng.
- Tác động tới phạm vi test.
- Owner hoặc nhóm xử lý.
- Hành động tiếp theo.
- Điều kiện để gỡ blocker.

Tránh ghi đơn giản “không test được” hoặc “staging lỗi”. Những mô tả đó không cho biết cần làm gì để tiếp tục.

### 11.2. Ví dụ blocker report

> **Tiêu đề:** Không thể chạy test thanh toán do gateway sandbox không sẵn sàng.  
> **Test case:** PAY-01.  
> **Môi trường:** Staging, build RC-42, endpoint sandbox đã ghi nhận.  
> **Tiền điều kiện đã đạt:** Tài khoản, giỏ hàng và đơn test đã sẵn sàng.  
> **Actual condition:** Health check của gateway trả lỗi kết nối tại thời điểm setup; chưa gửi request charge.  
> **Bước bị chặn:** Gửi yêu cầu thanh toán.  
> **Tác động:** Chưa có bằng chứng về luồng thanh toán thành công hoặc từ chối.  
> **Bằng chứng:** Timestamp, correlation ID nếu có, health check result và log đã làm sạch.  
> **Trạng thái:** Blocked.  
> **Điều kiện gỡ:** Gateway sandbox sẵn sàng và được xác minh lại; kiểm tra trạng thái đơn trước khi chạy lại.

### 11.3. Xác định owner và thời hạn

Blocker có thể thuộc:
- Nhóm phát triển.
- Nhóm môi trường/DevOps.
- Nhóm quản lý dữ liệu.
- Chủ dịch vụ phụ thuộc.
- Quản trị tài khoản/quyền.
- Product owner hoặc người xác nhận yêu cầu.

Ghi owner giúp blocker có người xử lý. Thời hạn cần dựa trên quy trình dự án và mức ảnh hưởng, không tự đặt SLA nếu chưa có quy định.

### 11.4. Gỡ blocker và chạy lại

Khi blocker được xử lý:

1. Xác minh điều kiện đã đạt bằng bằng chứng mới.
2. Kiểm tra dữ liệu và side effect còn tồn từ lần chạy trước.
3. Reset hoặc tạo fixture mới nếu cần.
4. Xác nhận build và cấu hình không thay đổi ngoài dự kiến.
5. Ghi liên kết giữa lần chạy bị Blocked và lần chạy lại.
6. Thực thi lại test.
7. Ghi kết quả mới; giữ lịch sử blocker cũ.

Không xóa trạng thái Blocked trước đó. Nó là bằng chứng về điều kiện và tiến độ của lần chạy ban đầu.

## 12. Assumption thay đổi trong quá trình thực thi

Một assumption có thể được xác nhận lúc bắt đầu nhưng mất hiệu lực giữa test.

### 12.1. Thay đổi cấu hình

Ví dụ feature flag bị tắt trong lúc chạy. Test đang kiểm tra tính năng bật có thể không còn hợp lệ.

Cần:
- Ghi thời điểm phát hiện.
- Xác định test nào đã bị ảnh hưởng.
- Dừng hoặc cô lập các bước phụ thuộc flag.
- Xác minh cấu hình hiện tại.
- Chạy lại với baseline ổn định.

### 12.2. Thay đổi dữ liệu

Ví dụ một worker khác cập nhật đơn hàng. Nếu test đang kiểm tra trạng thái trước/sau, dữ liệu bị thay đổi có thể làm kết quả không thể diễn giải.

Cần dùng ID riêng, kiểm tra version hoặc lock khi phù hợp, và lưu trạng thái trước/sau. Nếu không xác định được tác nhân thay đổi, đánh dấu kết quả chưa đủ cơ sở.

### 12.3. Dependency gián đoạn

Nếu dịch vụ ngoài mất kết nối sau khi đã nhận request, không thể mặc định thao tác chưa xảy ra. Cần truy vấn trạng thái hoặc đối soát trước khi retry.

Ví dụ payment request timeout:
- Gateway có thể chưa nhận request.
- Gateway có thể đã xử lý nhưng response bị mất.
- Gateway có thể đang xử lý.
- Test có thể đã gửi request hai lần.

Đây là trường hợp cần trạng thái Inconclusive hoặc Blocked cho đến khi xác định được side effect, thay vì đơn giản chạy lại.

### 12.4. Thay đổi hợp đồng hoặc yêu cầu

Nếu expected result thay đổi giữa test run, cần xác định phiên bản căn cứ áp dụng. Không ghép kết quả theo hai phiên bản yêu cầu khác nhau thành một báo cáo.

## 13. Từ assumption thành điều kiện có thể kiểm chứng

Một cách cải thiện testware là chuyển assumption quan trọng thành readiness check, assertion setup hoặc điều kiện kiểm soát.

### 13.1. Ví dụ chuyển đổi

| Assumption ban đầu | Điều kiện kiểm chứng | Bằng chứng |
| --- | --- | --- |
| Build là RC-42 | Build ID đang chạy bằng RC-42 | Build metadata |
| User có role CUSTOMER | Quyền hiệu lực chứa CUSTOMER trong tenant dự kiến | Access/identity query |
| Gateway là sandbox | Endpoint và account mode thuộc sandbox | Environment config |
| Đơn đang PAID | Order và payment record nhất quán ở PAID | API/fixture verification |
| Worker đang hoạt động | Consumer health và test message được xử lý | Health check và correlation ID |
| Session chưa hết hạn | Token/session còn hiệu lực theo server | Auth introspection hoặc test fixture |

### 13.2. Đặt điều kiện ở đúng tầng

- Kiểm tra build và service health ở setup.
- Kiểm tra role, tenant và session ở precondition.
- Kiểm tra dữ liệu nghiệp vụ trước hành động chính.
- Kiểm tra response, trạng thái và side effect trong assertion.
- Kiểm tra cleanup sau khi test kết thúc.

Đừng đặt mọi kiểm tra vào test body nếu chúng là điều kiện chung cho toàn suite. Có thể dùng fixture hoặc readiness hook, nhưng cần giữ thông tin để hiểu vì sao test bị Blocked.

### 13.3. Không biến mọi assumption thành assertion

Một số assumption là giới hạn phạm vi hoặc quyết định được chấp nhận, không thể kiểm tra bằng code trong mỗi test.

Ví dụ:
- “Chỉ phiên bản trình duyệt nằm trong support matrix thuộc phạm vi bài test.”
- “Dữ liệu được cung cấp đã ẩn danh theo chính sách.”
- “Nhà cung cấp sandbox chịu trách nhiệm giả lập response.”

Những điều này có thể cần review tài liệu, phê duyệt hoặc xác nhận của owner thay vì assertion runtime.

## 14. Assertion và quan sát để đưa ra kết luận

### 14.1. Assertion kiểm tra điều gì?

Assertion so sánh actual result với điều kiện mong đợi.

Ví dụ:
- Giá trị tổng tiền bằng 250.000 đồng.
- Trạng thái đơn là PAID.
- Response có schema theo contract.
- Không có session sau đăng nhập thất bại.

Assertion chỉ có ý nghĩa khi:
- Căn cứ expected result rõ.
- Test chạy trong điều kiện hợp lệ.
- Dữ liệu đầu vào được xác nhận.
- Quan sát đủ tin cậy.
- Side effect liên quan đã được xử lý hoặc chờ hoàn tất.

### 14.2. Quan sát không đầy đủ có thể tạo kết luận sai

Ví dụ test chỉ nhìn response HTTP 202 và kết luận email đã gửi. Nhưng 202 có thể chỉ có nghĩa request được tiếp nhận để xử lý bất đồng bộ.

Cần kiểm tra đúng điều kiện:
- Request được chấp nhận.
- Job được tạo.
- Worker xử lý.
- Email sandbox ghi nhận message.
- Message thuộc recipient/correlation ID mong đợi.

Không nên khẳng định kết quả cuối từ một tín hiệu trung gian nếu hợp đồng không nói như vậy.

### 14.3. Assertion thất bại không luôn đồng nghĩa defect sản phẩm

Nếu assertion kiểm tra tiền điều kiện và nó không đạt, có thể đó là setup failure hoặc blocker. Nếu assertion kiểm tra hành vi sản phẩm sau khi mọi điều kiện hợp lệ, sai khác có thể là test failure do defect.

Nên phân loại assertion theo mục đích:
- Setup/precondition assertion.
- Product behavior assertion.
- Integration/dependency assertion.
- Teardown/baseline assertion.

Điều này giúp báo cáo rõ lớp nào không đạt.

### 14.4. Hard assertion và soft assertion

- **Hard assertion:** khi thất bại, test dừng ngay vì các bước sau không còn hợp lệ hoặc có thể gây side effect.
- **Soft assertion:** ghi nhận nhiều sai khác trong một lần chạy rồi tổng hợp sau, khi tiếp tục vẫn an toàn và có ý nghĩa.

Ví dụ:
- Nếu không xác minh được đang ở sandbox, dùng hard stop trước khi gửi thanh toán.
- Nếu kiểm tra nhiều nhãn hiển thị độc lập trên cùng trang, soft assertions có thể giúp thu thập nhiều sai khác.

Không nên tiếp tục sau hard precondition failure chỉ để thu thêm kết quả không đáng tin.

## 15. Thiết kế test case có assumption rõ ràng

### 15.1. Mẫu test case mở rộng

~~~text
Test case ID:
Mục tiêu:
Requirement / test condition:
Phạm vi và phiên bản căn cứ:

Assumptions:
- ASM-01:
- ASM-02:

Preconditions:
- PC-01:
- PC-02:

Readiness checks:
- Build/environment:
- Data:
- Account/permission:
- Dependencies:
- Configuration/sandbox:

Test data:
Steps:
Expected results:
Stop conditions:
- SC-01:
- SC-02:

Evidence:
Execution status:
Blocker / defect reference:
Cleanup / restore:
~~~

Mẫu này đặc biệt hữu ích với test tích hợp, test có side effect, test phụ thuộc hệ thống ngoài hoặc test chạy trên môi trường dùng chung.

### 15.2. Ví dụ test case thanh toán

**PAY-01 — Thanh toán thành công qua sandbox**

- Mục tiêu: xác nhận đơn được chuyển sang trạng thái thanh toán thành công khi gateway sandbox trả kết quả hợp lệ.
- Assumption ASM-01: endpoint được cấu hình là sandbox.
- Assumption ASM-02: tài khoản test có quyền thực hiện giao dịch giả lập.
- Precondition: đơn PENDING_PAYMENT, tổng tiền xác định, chưa có giao dịch thành công.
- Readiness: build đúng, gateway health đạt, sandbox account hoạt động, clock và currency đúng.
- Bước 1: xác minh endpoint và account mode.
- Bước 2: gửi yêu cầu thanh toán với idempotency key riêng.
- Bước 3: chờ response hoặc callback theo contract.
- Expected: chỉ một giao dịch được ghi nhận; đơn có trạng thái theo hợp đồng; số tiền và currency khớp.
- Stop condition: endpoint không phải sandbox hoặc không thể xác minh chế độ sandbox.
- Bằng chứng: build ID, gateway mode, request ID, transaction reference đã làm sạch.
- Cleanup: hủy/hoàn giao dịch sandbox và dọn dữ liệu theo test run.

Nếu không xác minh được endpoint là sandbox, dừng trước bước gửi request. Không ghi Fail cho chức năng thanh toán vì test chưa thực hiện hành vi chính.

## 16. Các tình huống phân loại thực tế

### 16.1. Tài khoản không có quyền

Mục tiêu test: xác nhận user CUSTOMER không thể truy cập trang quản trị.

- Nếu tài khoản thực tế là ADMIN: precondition sai, test chưa hợp lệ; tạo lại tài khoản đúng.
- Nếu tài khoản là CUSTOMER và ứng dụng vẫn cho truy cập: Fail theo expected result.
- Nếu tester không được cấp quyền đăng nhập vào môi trường: Blocked về quyền môi trường.

### 16.2. Dữ liệu không tồn tại

Mục tiêu test: xác nhận API trả 404 khi mã đơn không tồn tại.

- Nếu test chủ động dùng một ID chưa tồn tại: đây là dữ liệu test hợp lệ.
- Nếu test cần một đơn đã tạo nhưng setup không tạo được: Blocked do setup.
- Nếu đơn tồn tại nhưng API trả 404: có thể là Fail sau khi xác minh tenant, quyền và ID.

### 16.3. Email không xuất hiện

Mục tiêu test: xác nhận email được gửi sau khi đăng ký.

- Worker chưa chạy: Blocked nếu worker là dependency ngoài mục tiêu test.
- Worker chạy, job hoàn tất nhưng không có email trong sandbox: có thể là Fail.
- Email có nhưng mailbox đang chứa thư cũ và không có correlation ID: Inconclusive nếu không xác định được thư thuộc lần chạy nào.
- Email gửi đúng recipient nhưng đến chậm hơn SLA: Fail nếu SLA là một phần của expected result và môi trường hợp lệ.

### 16.4. Phiên đăng nhập hết hạn

Mục tiêu test: xác nhận token hết hạn bị từ chối.

- Clock test không được điều khiển và thời gian chưa đến hạn: precondition chưa đạt.
- Token hết hạn theo server nhưng API vẫn chấp nhận: Fail.
- Identity provider không phản hồi: Blocked hoặc Inconclusive tùy test đã đi đến bước nào.
- Client clock khác server clock: cần xác minh nguồn thời gian trước khi kết luận.

### 16.5. Phiên bản API không đúng

Mục tiêu test: kiểm tra client cũ với backend mới.

- Backend triển khai nhầm phiên bản: Blocked vì môi trường sai.
- Backend đúng phiên bản nhưng phá vỡ hợp đồng client cũ: Fail.
- Không có thông tin xác định phiên bản server: Inconclusive cho đến khi xác minh.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Không ghi assumption | Người chạy không biết điều gì đang được tạm chấp nhận | Ghi assumption quan trọng và cách xác minh |
| Xem assumption là fact | Kết luận dựa trên điều chưa được chứng minh | Lưu nguồn và bằng chứng theo thời điểm |
| Nhầm precondition với assertion sản phẩm | Báo Fail sai lớp | Tách setup/precondition assertion khỏi behavior assertion |
| Ghi Fail khi dependency ngừng hoạt động | Quy kết sai cho sản phẩm | Phân loại Blocked hoặc Inconclusive theo bằng chứng |
| Ghi Pass khi test chưa chạy hết | Tạo bằng chứng giả | Chỉ Pass khi đủ bước và expected result |
| Dùng Skipped để che blocker | Mất khả năng theo dõi trở ngại | Ghi Blocked và owner xử lý |
| Retry sau timeout mà không kiểm tra side effect | Có thể tạo giao dịch hoặc dữ liệu trùng | Đối soát trạng thái và idempotency trước retry |
| Dùng health check chung cho mọi dependency | Bỏ sót điều kiện cụ thể của test | Kiểm tra readiness theo dependency thực tế |
| Không ghi build/config | Không tái hiện được kết quả | Lưu fingerprint và test run ID |
| Assumption không có owner | Không ai xác nhận hoặc cập nhật | Gán người/nhóm chịu trách nhiệm |
| Không xem lại assumption sau thay đổi | Test dùng giả định lỗi thời | Đặt điều kiện hết hạn và trigger review |
| Tiếp tục sau stop condition | Có thể gây side effect ngoài ý muốn | Dừng trước hành động rủi ro và ghi bằng chứng |
| Chỉ nhìn response trung gian | Kết luận sai trạng thái cuối | Quan sát side effect và trạng thái theo contract |

## 18. Bài thực hành: phân loại assumption và blocker cho luồng hoàn tiền

### Bối cảnh

Một hệ thống cho phép hoàn tiền cho đơn đã thanh toán. Test case cần xác minh khi yêu cầu hoàn tiền hợp lệ được chấp nhận, hệ thống gửi lệnh tới payment sandbox, ghi nhận refund reference và cập nhật trạng thái theo hợp đồng.

Nhóm nhận được thông tin:

- Build được cho là RC-52 nhưng chưa xác minh.
- Đơn test có trạng thái PAID theo fixture.
- Tài khoản gateway sandbox vừa được đổi credential.
- Queue consumer có health check thành công từ đầu ngày.
- Tester không biết refund sandbox có đang dùng đúng merchant account không.
- Một request refund trước đó đã timeout, chưa rõ gateway có xử lý hay chưa.

### Nhiệm vụ

1. Liệt kê ít nhất năm assumption trong bối cảnh.
2. Chuyển các assumption trọng yếu thành readiness check.
3. Xác định precondition cho test hoàn tiền.
4. Nêu stop condition trước khi gửi refund request.
5. Phân loại tình huống nào là Blocked, Fail hoặc Inconclusive.
6. Mô tả bằng chứng cần thu thập.
7. Nêu cách xử lý request refund trước đó đã timeout trước khi chạy lại.

### Gợi ý phân tích

**1. Assumption**

- Build đang chạy là RC-52.
- Fixture tạo đơn PAID hợp lệ.
- Credential mới có hiệu lực.
- Endpoint đang trỏ đến sandbox.
- Merchant account đúng.
- Queue consumer đang xử lý message.
- Request timeout trước đó chưa tạo refund.

**2. Readiness checks**

- Kiểm tra build ID.
- Đọc trạng thái đơn và payment reference.
- Xác minh credential được nạp và có thể xác thực trong sandbox.
- Xác minh endpoint, merchant account và mode.
- Kiểm tra queue consumer và test message.
- Tra cứu refund reference theo request cũ.

**3. Preconditions**

- Đơn thuộc tài khoản test.
- Đơn có payment đã được xác nhận.
- Chưa có refund hoàn tất hoặc refund đang xử lý ngoài kịch bản.
- Số tiền hoàn nằm trong giới hạn.
- Sandbox và quyền phù hợp.

**4. Stop condition**

Dừng trước khi gửi request nếu chưa xác minh endpoint/merchant là sandbox hoặc không xác định được request refund cũ đã tạo side effect hay chưa.

**5. Phân loại**

- Build không phải RC-52: Blocked do môi trường sai.
- Credential không hợp lệ: Blocked nếu test chưa thể gửi request.
- Sandbox hợp lệ nhưng sản phẩm gửi sai amount: Fail.
- Request cũ timeout và chưa biết gateway đã hoàn tiền chưa: Inconclusive cho trạng thái giao dịch, cần đối soát.
- Queue consumer không hoạt động và xử lý queue là dependency của test: Blocked.

**6. Bằng chứng**

Build ID, environment config revision, endpoint/mode, merchant test ID, order/payment/refund reference, timestamp, correlation ID, health result và log đã làm sạch.

**7. Request timeout cũ**

Không gửi lại bằng một key mới. Tra cứu trạng thái theo idempotency key hoặc transaction reference; đối soát với sandbox. Chỉ chạy lại sau khi xác định trạng thái và dùng quy tắc retry đúng hợp đồng.

## 19. Tự kiểm tra kiến thức

**Câu 1.** Assumption là gì?

**Đáp án:** Là điều kiện hoặc nhận định tạm được chấp nhận là đúng nhưng chưa có đủ bằng chứng xác nhận tại thời điểm sử dụng.

**Câu 2.** Assumption khác precondition thế nào?

**Đáp án:** Assumption là điều được tạm giả định; precondition là trạng thái bắt buộc phải đạt trước khi test bắt đầu. Assumption có thể được dùng để lập precondition nhưng cần xác minh nếu trọng yếu.

**Câu 3.** Khi nào một test nên được đánh dấu Blocked?

**Đáp án:** Khi trở ngại khiến test không thể bắt đầu hoặc tiếp tục một cách đáng tin cậy, ví dụ build sai, dependency không sẵn sàng hoặc dữ liệu tiền điều kiện không có.

**Câu 4.** Nếu test đã chạy nhưng log quan trọng bị mất, có nên ghi Fail không?

**Đáp án:** Không tự động. Nếu thiếu bằng chứng để xác định actual result, có thể cần Inconclusive theo quy ước dự án.

**Câu 5.** Một assumption đã Verified có thể dùng mãi không?

**Đáp án:** Không. Nó có thể hết hiệu lực khi build, cấu hình, dependency, dữ liệu hoặc phiên bản thay đổi. Cần xem lại theo trigger và thời điểm.

**Câu 6.** Nếu gateway sandbox không hoạt động trong test thanh toán thì sao?

**Đáp án:** Thường là Blocked nếu gateway là dependency cần thiết và test chưa thể kiểm tra hành vi chính. Nếu mục tiêu chính là kiểm tra readiness của gateway thì kết quả có thể là Fail.

**Câu 7.** Assertion có thay thế assumption không?

**Đáp án:** Không hoàn toàn. Assertion kiểm tra một điều kiện có thể quan sát; một số assumption cần xác nhận bằng tài liệu, owner hoặc cấu hình. Assumption trọng yếu nên được chuyển thành readiness check khi có thể.

**Câu 8.** Vì sao không nên retry ngay sau timeout thanh toán?

**Đáp án:** Vì gateway có thể đã xử lý giao dịch nhưng response bị mất. Cần đối soát trạng thái và dùng idempotency key theo hợp đồng để tránh side effect trùng.

## 20. Tổng kết

Assumption và điều kiện khiến test chưa thể tiếp tục cần được quản lý rõ để bảo vệ tính hợp lệ của kết quả:

- **Assumption** là điều tạm chấp nhận nhưng chưa được xác minh đầy đủ.
- **Precondition** là trạng thái bắt buộc trước khi test bắt đầu; **dependency** là thành phần hoặc điều kiện test cần.
- **Assertion** kiểm tra actual result theo expected result; nó không thay thế việc xác minh tiền điều kiện.
- Assumption quan trọng cần có phạm vi, nguồn, ảnh hưởng, cách xác minh, owner và thời điểm xem lại.
- Build sai, môi trường không sẵn sàng, dữ liệu thiếu, quyền không phù hợp hoặc dependency gián đoạn có thể khiến test bị Blocked.
- Test chỉ nên Fail khi điều kiện thực thi hợp lệ và actual result khác expected result theo căn cứ.
- Inconclusive phù hợp khi đã có quan sát nhưng bằng chứng chưa đủ để kết luận; Not run và Skipped cần được phân biệt theo quy ước.
- Readiness check xác minh các điều kiện trước test; stop condition ngăn hành động khi rủi ro hoặc assumption trọng yếu chưa được kiểm soát.
- Khi blocker được gỡ, cần xác minh lại điều kiện, kiểm tra side effect tồn dư, tạo trạng thái sạch và liên kết lần chạy lại với lịch sử trước.
- Kết quả setup, test và teardown nên được ghi riêng để báo cáo không che giấu nguồn sai khác.

**Nguyên tắc thực hành:** trước khi kết luận một test Fail, hãy xác minh test đã chạy trong đúng build, môi trường, dữ liệu, quyền và dependency. Nếu một điều kiện thiết yếu chưa được chứng minh, ghi nhận blocker hoặc kết quả chưa đủ cơ sở; đừng biến sự không chắc chắn thành defect của sản phẩm.
