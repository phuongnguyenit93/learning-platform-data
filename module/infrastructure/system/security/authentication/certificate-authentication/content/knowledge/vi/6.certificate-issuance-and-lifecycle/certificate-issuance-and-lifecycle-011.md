# Khoảng chồng lấp chứng chỉ để triển khai thay khóa không gián đoạn

Khi thay khóa cho một dịch vụ, thiết bị hoặc người dùng, chứng chỉ mới cần được triển khai tới các bên liên quan trước khi chứng chỉ cũ ngừng được chấp nhận. Nếu ngừng chứng chỉ cũ quá sớm, một số thành phần chưa cập nhật có thể mất kết nối. Nếu tiếp tục chấp nhận chứng chỉ cũ quá lâu, khóa cũ vẫn có thể được sử dụng trong thời gian không cần thiết.

**Khoảng chồng lấp chứng chỉ (certificate overlap period)** là khoảng thời gian chứng chỉ cũ và chứng chỉ mới cùng tồn tại và được các bên liên quan chấp nhận theo chính sách, nhằm tạo điều kiện chuyển đổi từng bước. Khoảng này hỗ trợ thay khóa và triển khai chứng chỉ mới mà không buộc mọi thành phần phải chuyển đổi tại cùng một thời điểm. Nó cần có điểm bắt đầu, điều kiện kết thúc, phạm vi áp dụng và cơ chế giám sát rõ ràng.

Nội dung này áp dụng cho quản lý chứng chỉ và khóa trong PKI nói chung, độc lập với ngôn ngữ lập trình hoặc nền tảng triển khai.

## 1. Phân biệt thay chứng chỉ, thay khóa và khoảng chồng lấp

Một chứng chỉ X.509 liên kết danh tính với khóa công khai và chứa các thuộc tính như thời hạn, mục đích sử dụng và thông tin tổ chức phát hành. Khi chứng chỉ sắp hết hạn, tổ chức có thể cấp chứng chỉ mới. Tuy nhiên, cần phân biệt hai trường hợp:

- **Gia hạn chứng chỉ nhưng giữ nguyên cặp khóa:** chứng chỉ mới được phát hành với khóa công khai cũ. Việc này cập nhật thời hạn hoặc thuộc tính chứng chỉ, nhưng không loại bỏ rủi ro nếu khóa riêng cũ đã bị lộ.
- **Thay khóa (key rotation) và cấp chứng chỉ mới:** tạo cặp khóa mới, chứng minh quyền kiểm soát khóa mới, rồi yêu cầu cấp chứng chỉ mới chứa khóa công khai mới. Đây là cách thay thế khóa cũ thực sự.

Trong bài học này, thay khóa là trọng tâm. Chứng chỉ cũ và mới có thể có các khoảng hiệu lực giao nhau, nhưng phải gắn với hai cặp khóa riêng biệt. Khóa riêng cũ và mới cần được quản lý riêng; không sao chép khóa riêng cũ sang vị trí lưu trữ của khóa mới để rút ngắn thao tác chuyển đổi.

Khoảng chồng lấp cũng không đơn thuần là hai chứng chỉ cùng có `Not Before`/`Not After` giao nhau. Nó còn phụ thuộc vào việc các bên xác minh có chấp nhận cả hai chứng chỉ, chuỗi tin cậy có hợp lệ, danh tính có khớp, trạng thái thu hồi có đạt chính sách và thành phần sử dụng đã chuyển sang khóa mới hay chưa.

## 2. Vì sao cần khoảng chồng lấp?

Trong một hệ thống thực tế, chứng chỉ có thể được sử dụng bởi nhiều thành phần: máy chủ, máy khách, bộ cân bằng tải, cổng kết nối, thiết bị, dịch vụ đối tác, hệ thống giám sát hoặc thành phần xác minh độc lập. Những thành phần này không nhất thiết được cập nhật cùng lúc.

Khoảng chồng lấp giúp:

- **Triển khai theo từng đợt:** một nhóm thành phần có thể chuyển sang chứng chỉ mới trong khi nhóm khác vẫn dùng chứng chỉ cũ.
- **Tránh gián đoạn do phân phối chậm:** các thành phần ở xa, thiết bị ít kết nối hoặc đối tác bên ngoài có thêm thời gian nhận và cài đặt chứng chỉ mới.
- **Kiểm tra hoạt động thực tế:** tổ chức có thể xác minh chứng chỉ mới, chuỗi tin cậy và giao dịch sau khi chuyển đổi trước khi ngừng chứng chỉ cũ.
- **Có thời gian xử lý lỗi:** nếu chứng chỉ mới chưa được một bên chấp nhận, nhóm vận hành có thể khắc phục trong khi chứng chỉ cũ vẫn còn được chấp nhận, nếu khóa cũ chưa bị xâm phạm.
- **Tránh chuyển đổi đồng loạt:** giảm rủi ro khi có nhiều thành phần phụ thuộc vào cùng một danh tính hoặc chuỗi chứng chỉ.

Khoảng chồng lấp không phải mục tiêu tự thân. Nó là cơ chế chuyển tiếp có thời hạn. Nếu không có điều kiện kết thúc, chứng chỉ cũ có thể tiếp tục được chấp nhận sau khi mọi thành phần đã chuyển đổi, làm tăng bề mặt rủi ro.

## 3. Các loại chồng lấp cần phân biệt

Trong một đợt thay khóa, có thể có nhiều lớp chồng lấp. Chúng liên quan với nhau nhưng giải quyết các vấn đề khác nhau.

| Loại chồng lấp | Nội dung | Mục đích |
| --- | --- | --- |
| Chồng lấp thời hạn chứng chỉ | Thời hạn hiệu lực của chứng chỉ cũ và mới giao nhau | Có thời gian chuyển đổi trước khi chứng chỉ cũ hết hạn |
| Chồng lấp triển khai | Một số thành phần dùng chứng chỉ mới, số khác tạm thời dùng chứng chỉ cũ | Cập nhật theo đợt và tránh chuyển đổi đồng loạt |
| Chồng lấp chấp nhận | Bên xác minh tạm thời chấp nhận cả danh tính/chứng chỉ cũ và mới theo chính sách | Cho phép các bên chưa cập nhật cùng thời điểm tiếp tục kết nối |
| Chồng lấp chuỗi tin cậy | Kho tin cậy có thể xác minh cả đường dẫn CA cũ và đường dẫn CA mới | Hỗ trợ chuyển CA trung gian hoặc trust anchor |
| Chồng lấp phiên hoạt động | Phiên đã thiết lập bằng chứng chỉ cũ vẫn tồn tại trong khi kết nối mới dùng chứng chỉ mới | Tránh cắt ngang phiên đang hoạt động và cho phép kết thúc có kiểm soát |

Chồng lấp thời hạn không tự tạo ra chồng lấp chấp nhận. Ví dụ, chứng chỉ mới có thể còn hạn nhưng một đối tác chưa tin cậy CA phát hành nó, hoặc danh sách cho phép của đối tác chưa có dấu vân tay mới. Ngược lại, một bên có thể đã cài chứng chỉ mới nhưng dịch vụ vẫn chưa chuyển sang sử dụng nó.

## 4. Mốc thời gian trong một đợt thay khóa

Một đợt chuyển đổi có thể chia thành các giai đoạn sau:

```text
T0                T1                 T2                  T3
|-----------------|------------------|-------------------|
Cấp chứng chỉ mới  Triển khai theo đợt  Xác nhận hội tụ      Ngừng chứng chỉ cũ
                  Một số bên dùng mới  Tất cả bên dùng mới  Thu hồi/loại bỏ theo chính sách

Chứng chỉ cũ:  [===========================]
Chứng chỉ mới:       [===============================]
                    ^ thời điểm bắt đầu chồng lấp
```

- **T0 – Chuẩn bị và cấp mới:** tạo khóa mới, xác minh quyền yêu cầu, thực hiện proof of possession, kiểm tra danh tính và nhận chứng chỉ mới.
- **T1 – Bắt đầu triển khai:** phân phối chứng chỉ và khóa mới tới một nhóm thành phần; xác nhận các bên xác minh chấp nhận chứng chỉ mới.
- **T2 – Hội tụ:** chuyển các thành phần còn lại, xác nhận các phiên và giao dịch mới không còn phụ thuộc chứng chỉ cũ, xử lý bộ nhớ đệm và thiết bị ngoại tuyến.
- **T3 – Kết thúc chồng lấp:** ngừng sử dụng chứng chỉ cũ, thu hồi hoặc loại bỏ nó theo chính sách, cập nhật kho lưu trữ và hoàn tất kiểm toán.

Các mốc này là khung lập kế hoạch. Trong thực tế, có thể cần nhiều đợt triển khai hoặc giai đoạn xác minh riêng cho từng nhóm đối tác. Không nên kết thúc chồng lấp chỉ vì chứng chỉ mới đã được cấp hoặc đã cài trên một máy chủ.

## 5. Xác định độ dài khoảng chồng lấp

Không có một con số cố định phù hợp với mọi hệ thống. Khoảng chồng lấp cần đủ dài để hoàn thành quá trình phân phối, cập nhật, xác minh và xử lý lỗi, nhưng không dài hơn mức cần thiết khiến khóa cũ tiếp tục được chấp nhận vô ích.

Các yếu tố cần tính đến:

1. **Thời gian phân phối:** cần bao lâu để chứng chỉ mới tới tất cả máy chủ, thiết bị, đối tác và khu vực vận hành?
2. **Chu kỳ kết nối:** có thiết bị nào chỉ kết nối định kỳ hoặc có thể ngoại tuyến trong thời gian dài không?
3. **Thời gian thay đổi cấu hình:** các bên xác minh cần bao lâu để cập nhật kho tin cậy, danh sách cho phép, ánh xạ danh tính hoặc dấu vân tay chứng chỉ?
4. **Phiên đang hoạt động:** phiên được thiết lập trước khi thay chứng chỉ có thời hạn hoặc cơ chế tái xác thực ra sao?
5. **Bộ nhớ đệm và độ trễ truyền bá:** chứng chỉ, chuỗi, trạng thái thu hồi hoặc cấu hình có được lưu đệm ở nhiều tầng không?
6. **Sai lệch đồng hồ:** các thiết bị có thể đánh giá thời hạn khác nhau do đồng hồ không chính xác không?
7. **Thời gian quan sát và xử lý lỗi:** cần bao lâu để xác nhận hoạt động ổn định và khắc phục lỗi triển khai?
8. **Giới hạn chính sách:** thời hạn tối đa, yêu cầu của CA, tiêu chuẩn hoặc bên dựa vào chứng chỉ có giới hạn nào?

Khoảng chồng lấp nên được tính từ thời gian chuyển đổi dài nhất trong nhóm thành phần được quản lý, cộng thêm dự phòng hợp lý cho lỗi và độ trễ. Cần dựa trên số liệu thực tế của quy trình phân phối và khôi phục, không chọn tùy ý một khoảng thời gian chỉ vì thuận tiện.

Đồng thời, cần xác định thời điểm bắt đầu gia hạn đủ sớm để chứng chỉ mới được cấp và kiểm tra trước khi bước vào giai đoạn chuyển đổi. Khoảng chồng lấp không thể bù cho việc bắt đầu quy trình cấp mới quá muộn.

## 6. Quy trình thay khóa và triển khai có kiểm soát

Một quy trình tổng quát có thể gồm các bước sau:

### Bước 1: Lập danh mục phụ thuộc

Xác định tất cả nơi sử dụng chứng chỉ cũ và các bên xác minh nó. Danh mục nên ghi nhận chủ sở hữu, vai trò, vị trí, đối tác phụ thuộc, cách phân phối, thời gian kết nối và cơ chế kiểm tra chứng chỉ. Cần biết thành phần nào xác minh chuỗi CA, thành phần nào kiểm tra dấu vân tay, và thành phần nào ánh xạ danh tính dựa trên Subject hoặc SAN.

### Bước 2: Tạo khóa mới và yêu cầu cấp chứng chỉ

Tạo cặp khóa mới tại nơi phù hợp với chủ thể sử dụng. Bảo vệ khóa riêng theo chính sách, giới hạn quyền truy cập và không chuyển khóa riêng qua các kênh phân phối chứng chỉ. Tạo yêu cầu cấp chứng chỉ, chứng minh quyền kiểm soát khóa mới và xác minh danh tính, thẩm quyền yêu cầu.

### Bước 3: Kiểm tra chứng chỉ mới trước khi triển khai

Xác minh chữ ký CA, chuỗi tin cậy, thời hạn, Subject/SAN, Key Usage, Extended Key Usage, thuật toán và các ràng buộc liên quan. Kiểm tra chứng chỉ mới có thể được bên dựa vào chấp nhận cho đúng vai trò hay không. Nếu hệ thống dùng danh sách cho phép hoặc pinning, cần cập nhật theo quy trình được phê duyệt.

### Bước 4: Phân phối và cài đặt theo đợt

Triển khai chứng chỉ mới tới nhóm thử nghiệm trước. Xác nhận khóa riêng tương ứng có sẵn tại đúng nơi sử dụng và không bị nhầm với khóa cũ. Sau đó mở rộng theo từng nhóm, ghi nhận phiên bản chứng chỉ và trạng thái triển khai của từng thành phần.

### Bước 5: Chuyển lưu lượng và xác minh

Cho các kết nối mới sử dụng chứng chỉ mới. Kiểm tra cả xác thực một chiều và hai chiều nếu hệ thống dùng mTLS. Theo dõi lỗi bắt tay, lỗi xác minh chuỗi, lỗi tên, lỗi quyền truy cập, lỗi tải chứng chỉ và các dấu hiệu thành phần vẫn dùng chứng chỉ cũ.

### Bước 6: Xác nhận không còn phụ thuộc vào chứng chỉ cũ

Kiểm tra danh mục thành phần, đối tác, phiên dài hạn, bộ nhớ đệm, thiết bị ngoại tuyến và hệ thống khôi phục. Cần có bằng chứng rằng mọi bên bắt buộc đã chuyển đổi hoặc đã có phương án được phê duyệt cho bên chưa thể cập nhật.

### Bước 7: Kết thúc chồng lấp

Ngừng sử dụng chứng chỉ cũ, thu hồi nếu chính sách yêu cầu, cập nhật trạng thái và kho lưu trữ, loại bỏ cấu hình cũ và xác nhận các bên xác minh không còn chấp nhận khóa cũ. Lưu lại thời điểm, lý do và người phê duyệt.

## 7. Quản lý chồng lấp khi thay CA hoặc chuỗi tin cậy

Thay khóa của một chứng chỉ đầu cuối khác với thay CA trung gian hoặc trust anchor. Khi thay CA, bên xác minh cần có khả năng xây dựng đường dẫn tin cậy mới trước khi các chứng chỉ đầu cuối mới được sử dụng rộng rãi.

Một trình tự chuyển CA thường cần:

1. Chuẩn bị CA mới và kiểm tra chính sách, bảo vệ khóa ký, Basic Constraints, Key Usage, giới hạn đường dẫn và các thuộc tính liên quan.
2. Phân phối chứng chỉ CA mới hoặc trust anchor mới tới các bên xác minh qua kênh quản trị đáng tin cậy.
3. Xác nhận các bên có thể xây dựng và xác minh đường dẫn mới.
4. Bắt đầu cấp chứng chỉ đầu cuối từ CA mới và triển khai theo đợt.
5. Duy trì khả năng xác minh đường dẫn cũ trong thời gian các chứng chỉ đầu cuối cũ vẫn còn được sử dụng, nếu chính sách cho phép.
6. Sau khi chuyển đổi hoàn tất, loại bỏ trust anchor hoặc CA cũ theo kế hoạch và xác nhận không còn chứng chỉ phụ thuộc.

Không nên xóa trust anchor cũ ngay khi CA mới được tạo. Những chứng chỉ đầu cuối còn được sử dụng dưới CA cũ có thể mất đường dẫn tin cậy. Ngược lại, không nên giữ CA cũ vô thời hạn sau khi đã chuyển đổi, vì điều đó duy trì một gốc tin cậy không còn cần thiết.

Nếu có nhiều đường dẫn do cross-signing, cần kiểm thử từng đường dẫn mà bên xác minh có thể chọn. Chỉ cài chứng chỉ CA mới trên máy chủ không bảo đảm các bên xác minh đã tin cậy CA mới.

## 8. Xử lý danh tính và chính sách chấp nhận trong thời gian chồng lấp

Khi chứng chỉ cũ và mới cùng tồn tại, có thể có hai khóa công khai khác nhau nhưng cùng đại diện cho một chủ thể. Chính sách cần xác định cách ánh xạ cả hai chứng chỉ về cùng một danh tính trong thời gian chuyển đổi, nếu nghiệp vụ yêu cầu.

Những điểm cần kiểm tra:

- **Subject và SAN:** các thuộc tính danh tính có giữ nguyên không, và có được xác minh lại theo chính sách không?
- **Dấu vân tay chứng chỉ:** nếu bên xác minh pin theo fingerprint, phải cập nhật cho chứng chỉ mới và có thời hạn rõ ràng cho fingerprint cũ.
- **Ánh xạ danh tính:** nếu hệ thống dựa trên serial number, issuer, subject hoặc thuộc tính khác, cần xác nhận quy tắc nhận diện không nhầm chứng chỉ cũ và mới thành hai chủ thể không liên quan.
- **Quyền truy cập:** việc một chứng chỉ mới được xác thực không nên tự động làm thay đổi quyền của chủ thể. Phân quyền cần tiếp tục dựa trên chính sách riêng.
- **Danh sách cho phép và từ chối:** cập nhật đúng phạm vi, có kiểm soát và kiểm toán; tránh giữ lại một chứng chỉ cũ trong danh sách cho phép sau khi kết thúc chồng lấp.

Chấp nhận đồng thời hai chứng chỉ phải được giới hạn cho đúng chủ thể, mục đích và khoảng thời gian. Không nên nới lỏng xác minh chuỗi, danh tính hoặc mục đích sử dụng chỉ để làm quá trình chuyển đổi dễ dàng hơn.

## 9. Giám sát, kiểm soát và điều kiện kết thúc

Trong thời gian chồng lấp, nhóm vận hành cần có số liệu để biết quá trình chuyển đổi đã tới đâu. Các chỉ số có thể gồm:

- Tỷ lệ thành phần đã cài và đang sử dụng chứng chỉ mới.
- Số kết nối mới vẫn xác thực bằng chứng chỉ cũ.
- Số đối tác hoặc thiết bị chưa xác nhận cập nhật.
- Số lỗi xác minh chứng chỉ mới theo nguyên nhân: chuỗi, thời hạn, tên, mục đích, trạng thái thu hồi hoặc pinning.
- Số phiên còn sử dụng chứng chỉ cũ và thời gian tồn tại của các phiên đó.
- Thời gian từ khi phân phối chứng chỉ mới đến khi thành phần xác nhận hoạt động.
- Số ngoại lệ được phê duyệt và ngày hết hạn của từng ngoại lệ.

Trước khi bắt đầu, cần xác định tiêu chí kết thúc có thể đo lường. Ví dụ: tất cả thành phần thuộc phạm vi đã chuyển sang chứng chỉ mới; đối tác quan trọng đã xác nhận; không còn giao dịch mới dùng chứng chỉ cũ trong một khoảng quan sát phù hợp; phiên cũ đã kết thúc; và kế hoạch xử lý thiết bị ngoại tuyến đã được hoàn tất hoặc phê duyệt.

Không nên chỉ dựa vào việc không thấy lỗi trong log. Cần xác nhận rằng log bao phủ đủ thành phần và các bên xác minh. Một hệ thống không ghi nhận fingerprint hoặc serial của chứng chỉ đang dùng có thể không cung cấp bằng chứng đủ để kết luận đã chuyển đổi.

## 10. Rollback và xử lý sự cố

Trong một đợt thay khóa bình thường, rollback có thể cho phép quay lại chứng chỉ cũ nếu chứng chỉ đó vẫn hợp lệ, khóa riêng cũ chưa bị xâm phạm và chính sách cho phép. Tuy nhiên, rollback cần được giới hạn thời gian và có phê duyệt; nếu không, nó có thể khiến hệ thống quay lại phụ thuộc vào khóa cũ vô thời hạn.

Nếu khóa riêng cũ bị nghi ngờ hoặc xác nhận đã lộ, không được duy trì chồng lấp chỉ để giữ khả năng quay lui về khóa đó. Khi ấy, cần ưu tiên cô lập hoặc ngừng chấp nhận chứng chỉ cũ, thu hồi theo chính sách, phát hành và triển khai khóa mới, đồng thời dùng phương án dự phòng khác để duy trì dịch vụ. An toàn của danh tính bị xâm phạm quan trọng hơn việc giữ đường quay lui bằng chính khóa đã bị lộ.

Kế hoạch ứng phó cần xác định:

- Ai có quyền ra quyết định dừng chấp nhận chứng chỉ cũ khẩn cấp?
- Làm thế nào để phân phối trạng thái thu hồi hoặc cấu hình từ chối tới các bên xác minh?
- Có thể chuyển sang một chứng chỉ dự phòng độc lập với khóa cũ không?
- Làm sao xác nhận tất cả điểm cuối đã ngừng sử dụng khóa bị ảnh hưởng?
- Cần lưu bằng chứng gì để phục vụ kiểm toán và điều tra sự cố?

## 11. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách kiểm soát |
| --- | --- | --- |
| Cấp chứng chỉ mới rồi lập tức thu hồi chứng chỉ cũ | Thành phần chưa cập nhật có thể mất kết nối | Triển khai theo đợt và chỉ kết thúc chồng lấp khi đạt tiêu chí |
| Để hai chứng chỉ được chấp nhận vô thời hạn | Khóa cũ tiếp tục có thể được sử dụng | Đặt ngày kết thúc và chủ sở hữu cho ngoại lệ |
| Chỉ kiểm tra thời hạn chứng chỉ | Bỏ sót lỗi chuỗi, danh tính, mục đích hoặc pinning | Kiểm tra toàn bộ điều kiện xác minh ở từng bên liên quan |
| Cấp chứng chỉ mới nhưng giữ nguyên khóa cũ bị lộ | Không loại bỏ rủi ro khóa | Tạo cặp khóa mới và xử lý khóa cũ theo quy trình sự cố |
| Cập nhật máy chủ nhưng quên đối tác hoặc thiết bị ngoại tuyến | Một số kết nối vẫn thất bại khi chứng chỉ cũ hết hạn | Duy trì danh mục phụ thuộc và xác nhận cập nhật từng nhóm |
| Xóa CA cũ trước khi mọi chứng chỉ phụ thuộc đã chuyển đổi | Đường dẫn cũ không còn được tin cậy | Chuyển trust store theo giai đoạn và kiểm tra chuỗi mới/cũ |
| Không ghi nhận serial hoặc fingerprint đang sử dụng | Khó chứng minh đã chuyển đổi hoàn tất | Giám sát danh tính chứng chỉ tại các điểm cuối và lưu lịch sử |
| Dùng rollback về khóa đã bị xâm phạm | Khôi phục khả năng tấn công | Dùng phương án dự phòng độc lập và ngừng chấp nhận khóa bị lộ |

## 12. Trường hợp kiểm thử nên có

| Trường hợp | Kết quả cần xác nhận |
| --- | --- |
| Chứng chỉ cũ và mới cùng còn hạn trong giai đoạn chuyển đổi | Các bên được phép chấp nhận cả hai theo đúng chính sách và danh tính |
| Một thành phần đã chuyển sang chứng chỉ mới, thành phần khác vẫn dùng chứng chỉ cũ | Kết nối giữa các thành phần vẫn hoạt động theo thiết kế chuyển tiếp |
| Chứng chỉ mới có chuỗi hoặc EKU không phù hợp | Bị từ chối dù chứng chỉ cũ vẫn còn hiệu lực |
| Chứng chỉ mới được cài nhưng fingerprint chưa được cập nhật tại bên xác minh | Lỗi được phát hiện và có hướng xử lý rõ ràng |
| Phiên được thiết lập bằng chứng chỉ cũ còn hoạt động khi bắt đầu chuyển đổi | Phiên được xử lý theo chính sách về thời gian sống và tái xác thực |
| Một thiết bị ngoại tuyến quay lại sau khi phần lớn hệ thống đã chuyển đổi | Thiết bị được cập nhật hoặc cấp lại theo quy trình phục hồi đã định |
| CA mới được phân phối trước khi cấp chứng chỉ đầu cuối mới | Bên xác minh xây dựng và xác minh được đường dẫn mới |
| Trust anchor cũ bị loại bỏ khi còn chứng chỉ phụ thuộc | Kiểm thử phải phát hiện đường dẫn cũ không còn được chấp nhận |
| Chứng chỉ cũ hết hạn hoặc bị thu hồi sau khi chuyển đổi | Không còn kết nối mới được chấp nhận bằng chứng chỉ cũ theo chính sách |
| Khóa cũ bị xác nhận đã lộ trong thời gian chồng lấp | Quy trình khẩn cấp dừng chấp nhận khóa cũ, không rollback về khóa đó |
| Một bên chưa hoàn tất cập nhật khi tới hạn kết thúc | Có cảnh báo và quyết định ngoại lệ hoặc kế hoạch xử lý được phê duyệt |

Nên kiểm thử cả luồng thành công và các trường hợp lỗi phân phối, lỗi xác minh, mất kết nối, sai lệch thời gian và rollback. Kiểm thử cần xác nhận không chỉ chứng chỉ mới được chấp nhận mà cả chứng chỉ cũ được ngừng chấp nhận đúng thời điểm.

## 13. Danh sách kiểm tra trước khi kết thúc chồng lấp

- [ ] Đã xác định tất cả dịch vụ, thiết bị, đối tác và thành phần xác minh phụ thuộc vào chứng chỉ cũ.
- [ ] Khóa mới là cặp khóa riêng biệt, được tạo và bảo vệ theo chính sách.
- [ ] Chứng chỉ mới đã được xác minh về chuỗi, danh tính, thời hạn, mục đích và trạng thái.
- [ ] Các bên xác minh đã chấp nhận chứng chỉ mới, bao gồm cập nhật trust store hoặc pinning nếu có.
- [ ] Các nhóm thành phần đã chuyển đổi và có bằng chứng triển khai.
- [ ] Phiên cũ, bộ nhớ đệm và thiết bị ngoại tuyến đã được xử lý.
- [ ] Không còn giao dịch mới phụ thuộc chứng chỉ cũ trong khoảng quan sát đã định.
- [ ] Có phê duyệt và thời hạn cụ thể cho mọi ngoại lệ còn lại.
- [ ] Chứng chỉ cũ được thu hồi hoặc ngừng chấp nhận theo chính sách.
- [ ] Đã kiểm tra các bên xác minh không còn tin cậy hoặc sử dụng khóa cũ ngoài phạm vi cho phép.
- [ ] Nhật ký, serial, fingerprint và quyết định chuyển đổi đã được lưu để kiểm toán.

## Ghi nhớ

- Khoảng chồng lấp cho phép chứng chỉ cũ và mới cùng tồn tại trong thời gian chuyển đổi có kiểm soát.
- Thay khóa thực sự cần cặp khóa mới; cấp chứng chỉ mới với khóa cũ không loại bỏ rủi ro khóa bị lộ.
- Độ dài khoảng chồng lấp phải dựa trên thời gian phân phối, cập nhật, phiên hoạt động, thiết bị ngoại tuyến, giám sát và khả năng khôi phục.
- Chồng lấp thời hạn, triển khai, chấp nhận và chuỗi tin cậy là các khía cạnh khác nhau; cần kiểm tra từng khía cạnh.
- Chỉ kết thúc chồng lấp khi các bên phụ thuộc đã chuyển đổi và có bằng chứng; không giữ chứng chỉ cũ được chấp nhận vô thời hạn.
- Nếu khóa cũ bị xâm phạm, phải ngừng chấp nhận khóa đó và dùng phương án phục hồi độc lập, không duy trì rollback về khóa bị lộ.
