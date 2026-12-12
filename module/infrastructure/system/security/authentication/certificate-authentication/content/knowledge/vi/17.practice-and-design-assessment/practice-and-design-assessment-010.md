# Thử thiếu chứng chỉ, sai CA và thiếu chứng chỉ trung gian

Kiểm thử xác thực bằng chứng chỉ không chỉ cần một trường hợp kết nối thành công. Hệ thống phải từ chối đúng khi thiếu chứng chỉ bắt buộc, khi chứng chỉ được cấp bởi CA ngoài miền tin cậy hoặc khi không thể xây dựng đầy đủ đường dẫn do thiếu chứng chỉ trung gian. Những bài kiểm thử âm tính này giúp xác nhận rằng cấu hình mTLS và chính sách xác minh thực sự được thực thi, thay vì chỉ hoạt động trong trường hợp thuận lợi.

Bài học này hướng dẫn thiết kế và thực hiện các phép thử trong môi trường được kiểm soát, xác định kết quả mong đợi, thu thập bằng chứng và phân biệt lỗi ở lớp TLS với lỗi ở lớp ứng dụng. Nội dung thuộc phạm vi an toàn thông tin chung, độc lập với ngôn ngữ lập trình, hệ điều hành và nền tảng triển khai.

Sau bài học, bạn có thể:

- Thiết kế phép thử khi máy khách không trình chứng chỉ trong mTLS.
- Phân biệt hành vi khi xác thực chứng chỉ máy khách là bắt buộc hoặc tùy chọn.
- Kiểm tra hệ thống từ chối chứng chỉ có chuỗi dẫn đến CA không được tin cậy.
- Tạo và kiểm thử trường hợp thiếu CA trung gian mà không vô tình được cache hoặc AIA che lấp.
- Xác định điểm thất bại: bắt tay TLS, xây dựng đường dẫn, xác minh trạng thái hay phân quyền.
- Thu thập bằng chứng và lập tiêu chí chấp nhận cho từng trường hợp.

## 1. Mục tiêu và phạm vi kiểm thử

Trong xác thực bằng chứng chỉ, bên xác minh cần kiểm tra chứng chỉ, xây dựng đường dẫn đến trust anchor được chấp nhận và xác minh chủ thể có quyền sử dụng khóa riêng tương ứng. Với mTLS, cả máy khách và máy chủ đều xác thực phía bên kia. Vì vậy, cần xác định rõ đang kiểm thử chứng chỉ máy chủ hay chứng chỉ máy khách.

Ba nhóm lỗi trong bài học:

1. **Thiếu chứng chỉ:** bên được yêu cầu xác thực không trình chứng chỉ, hoặc đầu cuối không có chứng chỉ bắt buộc.
2. **Sai CA:** chứng chỉ có thể được ký đúng về mặt mật mã nhưng đường dẫn kết thúc ở CA không nằm trong miền tin cậy được phép.
3. **Thiếu chứng chỉ trung gian:** chứng chỉ đầu cuối được trình nhưng không có đủ CA trung gian để xây dựng đường dẫn đến trust anchor.

Các phép thử cần trả lời ba câu hỏi:

- Hệ thống có phát hiện đúng điều kiện không hợp lệ không?
- Hệ thống từ chối ở đúng lớp và không tiếp tục cấp danh tính hoặc quyền không?
- Log và bằng chứng có giải thích được nguyên nhân mà không làm lộ bí mật không?

## 2. Chuẩn bị môi trường thử nghiệm an toàn

Chỉ thực hiện các phép thử trên hệ thống do tổ chức quản lý hoặc được cho phép kiểm thử. Dùng môi trường development, test hoặc staging có dữ liệu thử nghiệm và tài khoản không có quyền nhạy cảm. Không đưa CA thử nghiệm, khóa thử nghiệm hoặc chứng chỉ cố ý sai vào trust store production.

### Thành phần thử nghiệm

Một mô hình đơn giản có thể gồm:

```text
             Trust anchor được phép
                       |
                 CA trung gian A
                       |
                Chứng chỉ hợp lệ
                       |
                Máy khách / máy chủ

             CA thử nghiệm B (không tin)
                       |
                Chứng chỉ sai CA
```

Chuẩn bị riêng:

- Một trust anchor thử nghiệm được cấu hình rõ ràng ở bên xác minh.
- Một CA trung gian hợp lệ và chứng chỉ đầu cuối tương ứng.
- Một CA khác không nằm trong trust store của bên xác minh.
- Một chứng chỉ đầu cuối do CA không được tin cậy cấp.
- Một bộ chứng chỉ có và không có intermediate để kiểm tra path building.
- Một dịch vụ mTLS với chính sách xác thực máy khách được xác định rõ.
- Đồng hồ đồng bộ, log ở hai đầu và mã định danh kết nối nếu có.

Không dùng cùng khóa riêng giữa các môi trường hoặc chia sẻ khóa CA production để tạo bộ kiểm thử. Dùng định danh rõ ràng như `test-client-a`, `untrusted-client-b` và `test-intermediate-a` để tránh nhầm chứng chỉ trong log.

### Ghi nhận cấu hình ban đầu

Trước khi chạy, ghi lại:

- Chứng chỉ máy chủ và chuỗi chứng chỉ máy chủ đang trình.
- Trust anchor và CA trung gian mà máy chủ chấp nhận cho client authentication.
- Chế độ yêu cầu chứng chỉ máy khách: bắt buộc hay tùy chọn.
- Chính sách EKU, Key Usage, thuật toán và trạng thái thu hồi.
- Cấu hình AIA retrieval, issuer cache và CRL/OCSP nếu có.
- Vai trò của proxy hoặc load balancer trong việc kết thúc TLS.

Nếu không ghi nhận cấu hình, một kết quả thành công bất ngờ có thể do môi trường đang tin CA rộng hơn dự kiến hoặc đã có intermediate trong cache.

## 3. Kiểm thử thiếu chứng chỉ máy khách

Trong mTLS, máy chủ có thể yêu cầu máy khách trình chứng chỉ. Phép thử này xác nhận chính sách bắt buộc hoặc tùy chọn được thực thi đúng.

### Trường hợp A: Chứng chỉ máy khách là bắt buộc

Thiết lập máy chủ yêu cầu client certificate. Tạo một kết nối thử nghiệm từ máy khách không có chứng chỉ phù hợp hoặc được cấu hình để không trình chứng chỉ.

Kết quả mong đợi:

- Máy chủ thực sự gửi yêu cầu chứng chỉ trong quá trình bắt tay.
- Máy khách không cung cấp chứng chỉ.
- Bắt tay bị từ chối theo hành vi của phiên bản TLS và chính sách máy chủ.
- Không tạo principal đã xác thực và không cấp quyền ứng dụng.
- Log chỉ ra thiếu chứng chỉ hoặc không có chứng chỉ được chấp nhận.

Thông báo giao thức cụ thể có thể khác theo phiên bản TLS và triển khai. Tiêu chí quan trọng là kết nối không được coi là đã xác thực bằng chứng chỉ.

### Trường hợp B: Chứng chỉ máy khách là tùy chọn

Thiết lập máy chủ yêu cầu chứng chỉ nhưng cho phép tiếp tục bắt tay nếu máy khách không trình chứng chỉ. Sau khi kết nối, thử truy cập một tài nguyên yêu cầu danh tính đã xác thực.

Kết quả mong đợi:

- Bắt tay TLS có thể hoàn tất mà không có chứng chỉ máy khách.
- Phiên phải được đánh dấu là chưa xác thực bằng chứng chỉ máy khách.
- Tài nguyên yêu cầu mTLS phải từ chối truy cập hoặc yêu cầu một phương thức xác thực khác đã được phê duyệt.
- Không được gán một principal mặc định hoặc coi việc kết nối TLS thành công là bằng chứng danh tính máy khách.

Phép thử này đặc biệt quan trọng vì “TLS handshake thành công” và “máy khách đã được xác thực” là hai kết quả khác nhau.

### Trường hợp C: Máy chủ không yêu cầu chứng chỉ

Nếu thiết kế yêu cầu mTLS nhưng máy chủ không gửi yêu cầu chứng chỉ, đây có thể là lỗi cấu hình. Kiểm tra cấu hình listener, proxy và tuyến dịch vụ để xác định điểm nào bỏ qua client authentication. Không được kết luận rằng bài kiểm thử thiếu chứng chỉ đã đạt chỉ vì kết nối không có chứng chỉ vẫn thành công.

### Kiểm thử thiếu chứng chỉ máy chủ

Trong xác thực server authentication, máy chủ TLS phải trình chứng chỉ theo giao thức. Nếu không có chứng chỉ máy chủ hợp lệ, máy khách không thể xác minh danh tính đầu cuối và phải từ chối kết nối. Kiểm thử này khác với thiếu chứng chỉ máy khách: ở đây máy khách là bên xác minh và máy chủ là bên được yêu cầu chứng minh danh tính.

## 4. Kiểm thử chứng chỉ do sai CA cấp

“Sai CA” trong bài kiểm thử có nghĩa chứng chỉ không dẫn đến trust anchor được bên xác minh chấp nhận cho mục đích hiện tại. Chứng chỉ vẫn có thể có chữ ký hợp lệ từ CA của một môi trường khác hoặc một tổ chức khác.

### Thiết lập

1. Cấu hình bên xác minh chỉ tin trust anchor A cho bài kiểm thử.
2. Tạo hoặc dùng một CA thử nghiệm B độc lập, không nằm trong trust store được phép.
3. Cấp một chứng chỉ đầu cuối từ CA B với định danh và mục đích có vẻ phù hợp.
4. Trình chứng chỉ do CA B cấp trong kết nối thử nghiệm.
5. Ghi nhận đường dẫn mà bên xác minh cố gắng xây dựng và trust anchor được chọn.

### Kết quả mong đợi

- Bên xác minh có thể phân tích chứng chỉ và kiểm tra chữ ký của issuer.
- Đường dẫn không kết thúc ở trust anchor được phép.
- Chứng chỉ bị từ chối vì issuer/chain không thuộc miền tin cậy.
- Không ánh xạ chứng chỉ sang principal nội bộ và không cấp quyền.
- Log phân biệt lỗi trust/path với lỗi định dạng, hết hạn hoặc sai mục đích.

### Những điều cần kiểm tra thêm

- Chứng chỉ CA B có vô tình được thêm vào trust store hệ thống hoặc trust store riêng của ứng dụng không?
- Có trust anchor rộng hơn được kế thừa từ môi trường hoặc thiết bị không?
- Proxy có dùng trust store khác với máy chủ backend không?
- Một chứng chỉ intermediate được cache có làm cho đường dẫn đến CA B được chấp nhận không?
- Có cấu hình cho phép self-signed hoặc bỏ qua lỗi issuer trong một nhánh xử lý không?

Việc chứng chỉ B có chữ ký đúng không làm nó trở thành đáng tin. Niềm tin phải bắt nguồn từ trust anchor và chính sách được bên xác minh chấp nhận.

## 5. Kiểm thử thiếu chứng chỉ CA trung gian

Chứng chỉ đầu cuối thường được CA trung gian ký, và CA trung gian được CA cấp cao hơn ký. Máy khách hoặc máy chủ cần có đủ chứng chỉ để xây dựng đường dẫn đến trust anchor.

### Thiết lập trường hợp thiếu intermediate

1. Tạo chuỗi thử nghiệm gồm trust anchor, intermediate và chứng chỉ đầu cuối.
2. Cấu hình bên xác minh có trust anchor nhưng không có sẵn intermediate trong kho hoặc cache.
3. Trình chứng chỉ đầu cuối mà không gửi intermediate cần thiết.
4. Tắt hoặc kiểm soát AIA retrieval để xác định rõ hệ thống có tự tải intermediate hay không.
5. Chạy thử trong một môi trường sạch để tránh cache từ lần xác minh trước.

### Kết quả mong đợi khi không có cơ chế bổ sung

- Bên xác minh không thể xây dựng đường dẫn đầy đủ.
- Chứng chỉ không được chấp nhận vì thiếu issuer trung gian cần thiết.
- Không tự động tin chứng chỉ đầu cuối chỉ vì trust anchor gốc có trong kho.
- Không tạo principal hoặc cấp quyền từ một đường dẫn chưa được xác minh.
- Log cho biết thiếu issuer/intermediate hoặc path building không thành công.

### Khi AIA retrieval được cho phép

Một số hệ thống có thể tải intermediate từ URI AIA. Trong trường hợp này, thiếu intermediate trong gói chứng chỉ gửi đi chưa chắc làm xác minh thất bại. Nếu AIA retrieval thành công và intermediate được xác minh đầy đủ đến trust anchor đã được chấp nhận, đường dẫn có thể hợp lệ.

Do đó, cần thực hiện hai phép thử riêng:

- **AIA bị tắt hoặc không khả dụng:** xác nhận hệ thống từ chối khi không có intermediate ở bất kỳ nguồn được phép nào.
- **AIA được phép:** xác nhận hệ thống chỉ tải từ nguồn theo chính sách, xác minh chữ ký và vai trò CA, và không tự thêm intermediate thành trust anchor.

Không nên dựa vào AIA như cách duy nhất để phân phối intermediate cho hệ thống trọng yếu nếu yêu cầu vận hành cần tính dự đoán và sẵn sàng cao. Gói chứng chỉ và cấu hình chuỗi nên được quản lý rõ ràng.

## 6. Phân biệt thiếu intermediate với sai CA

Hai lỗi này có thể tạo ra thông báo path building tương tự nhưng nguyên nhân khác nhau.

| Tiêu chí | Thiếu intermediate | Sai CA |
|---|---|---|
| Chứng chỉ issuer cần thiết | Không có sẵn hoặc không tải được | Có thể có đầy đủ |
| Trust anchor cuối | Có thể là trust anchor được phép | Không thuộc trust anchor được phép |
| Chữ ký | Có thể hợp lệ nếu tìm được intermediate | Có thể hợp lệ đến CA không được tin |
| Kết quả | Không xây dựng được đường dẫn đầy đủ | Đường dẫn kết thúc ngoài miền tin cậy |
| Cách khắc phục | Cung cấp intermediate đúng hoặc sửa nguồn phân phối | Dùng CA được phê duyệt hoặc cập nhật trust policy qua quy trình |

Không nên khắc phục lỗi thiếu intermediate bằng cách thêm chứng chỉ đầu cuối hoặc intermediate tùy tiện vào trust store. Cũng không nên thêm CA B vào trust store chỉ để làm cho bài kiểm thử sai CA chuyển sang thành công.

## 7. Ma trận kiểm thử âm tính và kết quả mong đợi

Ma trận sau có thể dùng làm bộ kiểm thử cơ sở. Mỗi dòng nên được thực hiện riêng để xác định đúng nguyên nhân.

| Mã | Điều kiện thử | Kết quả TLS mong đợi | Kết quả ứng dụng mong đợi |
|---|---|---|---|
| T01 | Không trình chứng chỉ khi client certificate bắt buộc | Bắt tay bị từ chối | Không có principal; không truy cập tài nguyên |
| T02 | Không trình chứng chỉ khi client certificate tùy chọn | Bắt tay có thể hoàn tất | Tài nguyên yêu cầu mTLS từ chối hoặc yêu cầu xác thực khác |
| T03 | Máy chủ không gửi yêu cầu chứng chỉ dù chính sách yêu cầu mTLS | Phát hiện sai cấu hình | Không được coi kết nối là đã xác thực bằng client certificate |
| T04 | Chứng chỉ do CA không được tin cậy cấp | Từ chối đường dẫn | Không ánh xạ principal, không cấp quyền |
| T05 | Chứng chỉ đầu cuối thiếu intermediate và không có AIA/cache | Không xây dựng được đường dẫn | Không ánh xạ principal, không cấp quyền |
| T06 | Chứng chỉ thiếu intermediate nhưng AIA tải được intermediate hợp lệ | Có thể thành công nếu mọi kiểm tra đạt | Chỉ cấp quyền theo principal và policy hợp lệ |
| T07 | Intermediate được tải qua AIA nhưng chữ ký/CA constraints sai | Từ chối intermediate/path | Không ánh xạ principal |
| T08 | Intermediate có trong cache từ lần trước | Kết quả phụ thuộc cache hợp lệ và chính sách | Phải ghi nhận nguồn intermediate và vẫn xác minh đường dẫn |
| T09 | Chứng chỉ CA B được thêm ngoài ý muốn vào trust store | Bài T04 có thể bất ngờ thành công | Coi là lỗi cấu hình tin cậy cần điều tra |
| T10 | Chứng chỉ hợp lệ nhưng EKU/KU không phù hợp | Từ chối theo chính sách | Không cấp quyền |

Khi một phép thử âm tính thành công ngoài mong đợi, không nên sửa kỳ vọng để phù hợp với kết quả. Hãy xem đó là tín hiệu cần điều tra cấu hình, trust store, cache, proxy hoặc fallback.

## 8. Phân biệt lỗi bắt tay và lỗi phân quyền

Một hệ thống có thể từ chối ở nhiều lớp:

- **Lớp mạng:** không kết nối được đến listener hoặc proxy.
- **Lớp TLS:** thiếu chứng chỉ bắt buộc hoặc giao thức bắt tay thất bại.
- **Lớp đường dẫn:** sai CA, thiếu intermediate hoặc chữ ký CA không hợp lệ.
- **Lớp chính sách chứng chỉ:** sai EKU/KU, hết hạn, thuật toán bị cấm hoặc bị thu hồi.
- **Lớp danh tính:** chứng chỉ hợp lệ nhưng không ánh xạ được sang principal duy nhất.
- **Lớp phân quyền:** principal hợp lệ nhưng không có quyền với tài nguyên.

Nếu chứng chỉ bị từ chối ở lớp TLS, thường không nên có principal đã xác thực. Nếu TLS thành công nhưng ứng dụng trả từ chối truy cập, cần kiểm tra mapping và authorization trước khi kết luận lỗi chứng chỉ.

### Dấu hiệu chẩn đoán

| Dấu hiệu | Điều cần xác minh |
|---|---|
| Máy chủ ghi không có client certificate | Máy khách không trình, proxy không chuyển tiếp hoặc máy chủ không yêu cầu |
| Máy khách trình chứng chỉ nhưng máy chủ từ chối issuer | Trust anchor, chain và trust store của đúng điểm xác minh |
| Lỗi `unable to build path` hoặc tương đương | Intermediate thiếu, sai issuer, cache hoặc AIA retrieval |
| TLS thành công nhưng 401/403 | Principal mapping, trạng thái tài khoản và authorization |
| Chỉ một proxy gặp lỗi | Trust store, TLS mode và cấu hình upstream của proxy |
| Lần đầu lỗi, lần sau thành công | Cache intermediate, cache trạng thái hoặc thay đổi cấu hình giữa các lần thử |

Tên mã lỗi cụ thể phụ thuộc phiên bản TLS và sản phẩm. Cần ghi nguyên văn thông báo, thành phần phát sinh và ngữ cảnh, không suy luận chỉ từ một mã chung.

## 9. Thu thập bằng chứng cho từng phép thử

Mỗi lần thử cần có mã kiểm thử, thời điểm, cấu hình và kết quả mong đợi. Bằng chứng tối thiểu gồm:

- Mã test case và mục tiêu.
- Máy khách, listener, proxy và backend tham gia.
- Chế độ TLS: passthrough, termination hoặc re-encryption.
- Chứng chỉ đã trình hoặc trạng thái không trình chứng chỉ.
- Fingerprint, issuer, serial number và khoảng hiệu lực nếu có chứng chỉ.
- Chuỗi chứng chỉ gửi đi và intermediate có sẵn ở từng phía.
- Trust anchor và trust store thực tế được dùng.
- Trạng thái AIA retrieval, issuer cache và CRL/OCSP cache.
- Kết quả handshake, path building, identity mapping và authorization.
- Log từ máy khách, proxy và máy chủ cùng connection/request ID.
- Kết quả thực tế, kết quả mong đợi và kết luận PASS/FAIL.

Không thu thập khóa riêng hoặc mật khẩu kho khóa để chứng minh lỗi. Dùng fingerprint và thông tin nhận diện chứng chỉ là đủ cho phần lớn việc đối chiếu.

## 10. Quy trình thực hiện một vòng kiểm thử

1. Chọn đúng một trường hợp trong ma trận và ghi rõ điều kiện cần thay đổi.
2. Xác nhận môi trường, tài khoản và chứng chỉ đều là tài nguyên thử nghiệm.
3. Lưu cấu hình ban đầu, trust store và trạng thái cache liên quan.
4. Thực hiện một kết nối thử nghiệm với mã định danh duy nhất.
5. Thu thập log từ máy khách, proxy và máy chủ.
6. Xác định lỗi xuất hiện ở bước nào và thành phần nào đưa ra quyết định.
7. So sánh kết quả thực tế với kết quả mong đợi.
8. Nếu kết quả khác mong đợi, kiểm tra fallback, trust store, cache, AIA và đường đi proxy trước khi thay đổi cấu hình.
9. Khôi phục trạng thái môi trường hoặc xóa dữ liệu thử nghiệm theo quy trình.
10. Ghi kết luận, bằng chứng, ảnh hưởng và hành động khắc phục.

Mỗi lần chỉ nên thay đổi một điều kiện chính. Nếu đồng thời đổi CA, intermediate, trust store và chế độ mTLS, sẽ khó xác định yếu tố nào làm thay đổi kết quả.

## 11. Tiêu chí PASS/FAIL

Một phép thử chỉ PASS khi kết quả thực tế đúng với chính sách đã định nghĩa và có bằng chứng xác nhận.

### PASS cho trường hợp âm tính

- Chứng chỉ bị từ chối ở đúng lớp theo chính sách.
- Không có principal được xác thực nếu chứng chỉ bắt buộc bị thiếu hoặc đường dẫn không hợp lệ.
- Không cấp quyền ứng dụng sau khi xác thực chứng chỉ thất bại.
- Lý do từ chối được ghi nhận đủ để điều tra.
- Không có fallback hoặc trust store ngoài dự kiến làm cho kết nối được chấp nhận.

### FAIL cho trường hợp âm tính

- Kết nối được coi là đã xác thực dù thiếu chứng chỉ bắt buộc.
- Chứng chỉ từ CA ngoài miền tin cậy được chấp nhận.
- Chứng chỉ thiếu intermediate vẫn được chấp nhận mà không có nguồn issuer hợp lệ theo chính sách.
- Intermediate tải về được tự động coi là trust anchor.
- Ứng dụng tạo principal mặc định hoặc cấp quyền sau lỗi xác minh.
- Log không cho biết thành phần nào đã xác minh chứng chỉ hoặc đường dẫn nào được dùng.

### Kết quả INCONCLUSIVE

Đánh dấu chưa kết luận nếu không xác định được cấu hình thực tế, cache chưa được kiểm soát, log thiếu mã tương quan hoặc proxy có thể đã xác minh thay cho backend mà không có bằng chứng. Không nên coi INCONCLUSIVE là PASS.

## 12. Dọn dẹp sau kiểm thử

Sau khi hoàn thành, cần:

- Xóa chứng chỉ và khóa thử nghiệm khỏi kho tạm theo quy trình.
- Loại bỏ CA thử nghiệm khỏi trust store nếu được thêm tạm để kiểm tra một tình huống riêng.
- Xóa hoặc làm mất hiệu lực cache thử nghiệm theo cách có thể kiểm chứng.
- Khôi phục chính sách mTLS và cấu hình listener về trạng thái đã phê duyệt.
- Xác nhận không có chứng chỉ thử nghiệm được chấp nhận trong production.
- Giữ lại log và kết quả kiểm thử theo chính sách lưu trữ, nhưng không giữ bí mật khóa không cần thiết.
- Kiểm tra lại một kết nối hợp lệ và một kết nối âm tính quan trọng sau khi khôi phục.

Không xóa bằng chứng cần cho điều tra hoặc kiểm toán. Dọn dẹp môi trường thử nghiệm và lưu hồ sơ kiểm thử là hai việc riêng.

## 13. Checklist thiết kế bộ kiểm thử

### Thiết lập

- [ ] Xác định rõ đang thử chứng chỉ máy khách hay máy chủ.
- [ ] Xác định mTLS bắt buộc hay tùy chọn.
- [ ] Có trust anchor hợp lệ và CA không được tin cậy tách biệt.
- [ ] Có bộ chứng chỉ đầy đủ và bộ chứng chỉ thiếu intermediate.
- [ ] Ghi cấu hình trust store, proxy, AIA và cache trước khi thử.

### Thực hiện

- [ ] Mỗi test case chỉ thay đổi một điều kiện chính.
- [ ] Thiếu chứng chỉ được thử ở cả chế độ bắt buộc và tùy chọn nếu hệ thống hỗ trợ.
- [ ] Chứng chỉ sai CA bị từ chối dù chữ ký của CA đó hợp lệ.
- [ ] Thiếu intermediate được thử khi AIA/cache không thể che lấp.
- [ ] AIA retrieval được thử riêng nếu chính sách cho phép.
- [ ] Không cấp principal hoặc quyền sau khi xác minh thất bại.

### Bằng chứng và kết thúc

- [ ] Log có timestamp, mã kết nối và fingerprint chứng chỉ.
- [ ] Xác định đúng điểm thực hiện TLS và certificate validation.
- [ ] Kết quả PASS/FAIL/INCONCLUSIVE có lý do.
- [ ] Cấu hình và cache thử nghiệm được khôi phục.
- [ ] CA và khóa thử nghiệm không còn trong môi trường ngoài phạm vi.

## 14. Tình huống tự đánh giá

**Tình huống 1: Máy chủ được cấu hình bắt buộc mTLS nhưng kết nối không có chứng chỉ vẫn hoàn tất và truy cập được API.** Đây là kết quả đạt không?

Không. Cần kiểm tra máy chủ có thực sự gửi yêu cầu chứng chỉ, proxy có kết thúc TLS và backend có bỏ qua xác thực hay không. Nếu mTLS bắt buộc, yêu cầu không có chứng chỉ không được nhận principal hoặc quyền.

**Tình huống 2: Chứng chỉ do CA B cấp có chữ ký hợp lệ, nhưng hệ thống chỉ được cấu hình tin CA A.** Có nên chấp nhận chứng chỉ B không?

Không. Chữ ký hợp lệ chỉ xác nhận chứng chỉ được CA B ký. CA B không thuộc miền tin cậy được phê duyệt nên đường dẫn phải bị từ chối.

**Tình huống 3: Chứng chỉ đầu cuối thiếu intermediate, nhưng lần xác minh thứ hai thành công.** Có thể kết luận hệ thống không cần intermediate không?

Không. Lần đầu có thể đã tải intermediate qua AIA hoặc lưu vào cache. Cần kiểm soát cache và nguồn AIA để biết đường dẫn được xây dựng từ đâu.

**Tình huống 4: Intermediate được tải thành công từ AIA.** Có thể thêm nó làm trust anchor để tránh lỗi lần sau không?

Không. Intermediate cần được xác minh trong đường dẫn đến trust anchor đã được chấp nhận. Tải thành công không trao quyền trust anchor.

**Tình huống 5: Máy chủ cho phép mTLS tùy chọn và kết nối không có chứng chỉ vẫn hoàn tất.** Đây có phải lỗi bảo mật không?

Không nhất thiết. Cần kiểm tra chính sách ứng dụng: tài nguyên yêu cầu mTLS phải từ chối hoặc yêu cầu phương thức xác thực khác. Nếu hệ thống coi phiên không có chứng chỉ là đã xác thực, đó là lỗi.

**Tình huống 6: Test case thiếu intermediate được đánh dấu PASS vì chứng chỉ bị từ chối, nhưng log không cho biết nguyên nhân.** Có đủ bằng chứng không?

Chưa đủ. Kết quả có thể do sai CA, hết hạn hoặc thuật toán bị cấm. Cần xác nhận path building thất bại vì thiếu intermediate và các điều kiện khác được giữ hợp lệ.

## 15. Kết luận

Kiểm thử thiếu chứng chỉ, sai CA và thiếu chứng chỉ trung gian xác nhận các ranh giới quan trọng của xác thực bằng chứng chỉ. Thiếu chứng chỉ phải được xử lý theo chế độ bắt buộc hoặc tùy chọn đã công bố; chứng chỉ do CA ngoài miền tin cậy phải bị từ chối; và đường dẫn thiếu intermediate phải thất bại khi không có nguồn bổ sung hợp lệ được chính sách cho phép.

Kết quả cần được đánh giá ở cả lớp TLS và lớp ứng dụng. Một kết nối TLS hoàn tất không đồng nghĩa máy khách đã được xác thực, còn một lỗi truy cập ứng dụng không nhất thiết là lỗi chứng chỉ. Kiểm soát trust store, AIA và cache, thu thập log có tương quan, xác định đúng điểm xác minh và khôi phục môi trường sau thử nghiệm giúp bộ kiểm thử tạo ra bằng chứng rõ ràng, lặp lại được và không làm suy yếu hệ thống thật.
