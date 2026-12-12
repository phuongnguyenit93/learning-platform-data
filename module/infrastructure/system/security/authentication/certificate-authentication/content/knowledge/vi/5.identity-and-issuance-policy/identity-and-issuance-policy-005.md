# Lựa chọn thời hạn chứng chỉ theo rủi ro và khả năng vận hành

Thời hạn chứng chỉ (certificate validity period) là khoảng thời gian mà chứng chỉ được khai báo có hiệu lực, được xác định bởi hai mốc `Not Before` và `Not After`. Chọn thời hạn quá dài có thể kéo dài khoảng thời gian một chứng chỉ bị lộ hoặc chứa thông tin danh tính cũ vẫn có thể được chấp nhận. Chọn thời hạn quá ngắn lại làm tăng tần suất gia hạn, phụ thuộc vào hệ thống cấp phát và nguy cơ gián đoạn nếu quy trình tự động gặp lỗi.

Vì vậy, không có một thời hạn phù hợp cho mọi chứng chỉ. Quyết định cần cân bằng rủi ro bảo mật, mức độ quan trọng của dịch vụ, khả năng thu hồi, tốc độ phát hiện sự cố, năng lực cấp phát và mức độ tự động hóa. Nội dung này xem xét chứng chỉ số trong PKI ở phạm vi bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Thời hạn chứng chỉ thể hiện điều gì?

Chứng chỉ X.509 thường chứa:

- `Not Before`: thời điểm bắt đầu hiệu lực.
- `Not After`: thời điểm kết thúc hiệu lực.

Bên xác minh đánh giá các mốc này theo thời gian hiện tại hoặc thời điểm được quy định trong chính sách. Chứng chỉ chưa đến thời điểm bắt đầu hoặc đã qua thời điểm kết thúc không đáp ứng điều kiện thời hạn, ngay cả khi chữ ký của chứng chỉ vẫn hợp lệ.

Thời hạn chứng chỉ cần được phân biệt với một số khái niệm gần nhau:

- **Tuổi đời khóa:** khoảng thời gian một cặp khóa được sử dụng. Gia hạn chứng chỉ nhưng tiếp tục dùng cùng khóa không đồng nghĩa khóa đã được thay mới.
- **Thời hạn tin cậy:** thời gian một bên dựa vào chứng chỉ sẵn sàng chấp nhận CA hoặc danh tính theo chính sách của mình. Bên xác minh có thể ngừng tin cậy trước `Not After` do thu hồi hoặc thay đổi chính sách.
- **Thời điểm gia hạn:** thời điểm quy trình bắt đầu xin chứng chỉ mới. Việc gia hạn thường cần diễn ra trước `Not After` để có thời gian xử lý lỗi và triển khai.
- **Trạng thái thu hồi:** thông tin chứng chỉ còn được chấp nhận hay đã bị thu hồi. Thu hồi có thể làm chứng chỉ mất khả năng được chấp nhận trước khi hết hạn, tùy chính sách kiểm tra.

Thời hạn ghi trong chứng chỉ không bảo đảm rằng chứng chỉ sẽ được chấp nhận suốt khoảng thời gian đó. Chuỗi tin cậy, danh tính, mục đích sử dụng, trạng thái thu hồi và chính sách thuật toán vẫn có thể khiến chứng chỉ bị từ chối.

## 2. Rủi ro khi chọn thời hạn quá dài

Thời hạn dài làm giảm tần suất cấp mới và có thể thuận tiện cho những môi trường khó kết nối tới cơ quan cấp chứng chỉ. Tuy nhiên, nó cũng kéo dài khoảng thời gian một chứng chỉ cũ có thể tồn tại trong hệ thống.

Các rủi ro chính gồm:

- **Khóa riêng bị lộ:** nếu khóa riêng bị sao chép, kẻ tấn công có thể tiếp tục sử dụng chứng chỉ bị ảnh hưởng cho đến khi bên xác minh nhận được và áp dụng thông tin thu hồi hoặc chứng chỉ hết hạn.
- **Danh tính thay đổi:** chủ thể có thể đổi vai trò, tổ chức, tên miền, quyền sở hữu thiết bị hoặc trạng thái quản lý trước khi chứng chỉ hết hạn.
- **Chính sách thay đổi:** thuật toán, độ dài khóa hoặc yêu cầu bảo mật có thể trở nên không còn phù hợp trong vòng đời dài của chứng chỉ.
- **Khó kiểm soát số lượng chứng chỉ cũ:** chứng chỉ đã cấp cho thiết bị hoặc dịch vụ ít được quản lý có thể tiếp tục tồn tại lâu sau khi chủ thể không còn cần truy cập.
- **Phụ thuộc vào thu hồi:** tổ chức phải dựa nhiều hơn vào việc phát hiện, công bố và kiểm tra thu hồi kịp thời khi muốn vô hiệu hóa chứng chỉ trước hạn.

Thời hạn dài không nhất thiết làm chứng chỉ mất an toàn ngay lập tức. Rủi ro tăng lên khi danh tính và khóa khó được giám sát, thu hồi không đáng tin cậy, hoặc thời gian phát hiện sự cố dài.

## 3. Rủi ro khi chọn thời hạn quá ngắn

Thời hạn ngắn giới hạn khoảng thời gian một chứng chỉ cũ có thể tiếp tục được chấp nhận nếu quy trình thu hồi bị chậm. Nó cũng buộc hệ thống thường xuyên xác minh lại danh tính và cấp phát chứng chỉ mới. Nhưng lợi ích này chỉ đạt được nếu quy trình gia hạn hoạt động đáng tin cậy.

Các rủi ro vận hành gồm:

- **Gia hạn thất bại:** sự cố mạng, cơ quan cấp chứng chỉ, xác minh quyền sở hữu, kho lưu trữ hoặc quy trình phê duyệt có thể khiến chứng chỉ mới không được cấp kịp.
- **Triển khai chậm:** chứng chỉ mới đã được cấp nhưng chưa được phân phối đến tất cả thành phần sử dụng trước khi chứng chỉ cũ hết hạn.
- **Phụ thuộc tự động hóa:** số lượng yêu cầu cấp mới tăng, vì vậy lỗi cấu hình, giới hạn yêu cầu, thông tin xác thực cấp phát hoặc hệ thống điều phối có thể ảnh hưởng nhiều dịch vụ.
- **Thiết bị ít kết nối:** thiết bị ngoại tuyến hoặc chỉ kết nối theo đợt có thể không gia hạn được đúng lúc.
- **Tải vận hành và kiểm toán:** hệ thống phải xử lý nhiều sự kiện cấp mới, luân chuyển, kiểm tra và cảnh báo hơn.
- **Sai lệch đồng hồ:** thiết bị có thời gian không chính xác có thể đánh giá chứng chỉ là chưa có hiệu lực hoặc đã hết hạn.

Thời hạn ngắn chỉ hữu ích khi tổ chức có thể phát hiện sớm, cấp phát, phân phối và kích hoạt chứng chỉ mới trước hạn với độ tin cậy phù hợp.

## 4. Các yếu tố cần cân nhắc khi chọn thời hạn

### Mức độ nhạy cảm và tác động của danh tính

Chứng chỉ dùng cho hệ thống có quyền truy cập dữ liệu nhạy cảm, hạ tầng trọng yếu hoặc quyền quản trị cao thường cần chu kỳ đánh giá và thay mới chặt chẽ hơn. Nếu chứng chỉ bị lạm dụng có thể gây thiệt hại lớn, cần giảm thời gian tồn tại của thông tin xác thực cũ và có khả năng thu hồi nhanh.

### Khả năng bảo vệ khóa riêng

Khóa được bảo vệ trong thiết bị chuyên dụng, vùng lưu trữ được kiểm soát hoặc quy trình quản lý khóa nghiêm ngặt có thể có mức rủi ro khác với khóa được sao chép và phân phối rộng. Cần đánh giá ai có thể truy cập khóa, khả năng trích xuất, kiểm soát bản sao, quy trình sao lưu và khả năng phát hiện sử dụng bất thường.

Thời hạn ngắn không bù được việc khóa riêng bị bảo vệ kém. Nếu khóa bị lộ, cần xử lý sự cố, thu hồi chứng chỉ và thay khóa theo quy trình phù hợp, thay vì chỉ chờ chứng chỉ hết hạn.

### Khả năng thu hồi và phát hiện sự cố

Nếu hệ thống kiểm tra CRL hoặc OCSP đáng tin cậy và có thể cập nhật nhanh, tổ chức có thêm phương tiện vô hiệu hóa chứng chỉ trước hạn. Nếu nhiều bên xác minh không kiểm tra trạng thái thu hồi, dùng dữ liệu cũ hoặc không thể truy cập dịch vụ trạng thái, thời hạn ngắn có thể giảm thời gian tồn tại của chứng chỉ cũ nhưng không thay thế quy trình ứng phó sự cố.

Đánh giá cần xem xét thời gian phát hiện khóa bị lộ, thời gian phê duyệt thu hồi, thời gian phân phối trạng thái mới và thời gian các bên xác minh cập nhật thông tin đó.

### Tần suất kết nối và khả năng tự động hóa

Một dịch vụ luôn kết nối và có thể tự động xin, cài đặt, kiểm tra chứng chỉ mới có thể vận hành với chu kỳ ngắn hơn một thiết bị ở xa, chỉ kết nối định kỳ. Cần xác định liệu quy trình cấp phát có hoạt động khi dịch vụ cấp chứng chỉ gián đoạn, khi thiết bị ngoại tuyến, hoặc khi thông tin xác minh quyền sở hữu không sẵn sàng hay không.

### Quy mô và phân bố hệ thống

Một chứng chỉ được dùng bởi một dịch vụ đơn lẻ có quy trình triển khai khác với chứng chỉ được phân phối tới hàng nghìn thiết bị ở nhiều khu vực. Quy mô lớn đòi hỏi theo dõi trạng thái cấp phát, triển khai theo đợt, xử lý thiết bị ngoại tuyến và khả năng khôi phục khi một đợt gia hạn gặp lỗi.

### Yêu cầu pháp lý, tiêu chuẩn và chính sách của bên tin cậy

Một số hệ sinh thái, hồ sơ chứng chỉ, cơ quan quản lý hoặc chương trình tin cậy quy định thời hạn tối đa, yêu cầu luân chuyển hoặc quy tắc sử dụng riêng. Thời hạn được chọn phải tuân thủ các giới hạn áp dụng cho đúng loại chứng chỉ và mục đích sử dụng. Không nên lấy thời hạn của một loại chứng chỉ làm quy tắc chung cho tất cả loại khác.

## 5. Thời hạn nên khác nhau theo vai trò chứng chỉ

Các loại chứng chỉ có vai trò và tác động khác nhau, vì vậy chính sách vòng đời cũng có thể khác nhau.

| Loại chứng chỉ | Yếu tố cần ưu tiên | Cân nhắc vận hành |
| --- | --- | --- |
| Chứng chỉ máy chủ hoặc máy khách | Mức độ nhạy cảm của dịch vụ, khả năng tự động gia hạn, tốc độ thay đổi danh tính và khả năng thu hồi | Có thể dùng chu kỳ ngắn hơn khi cấp phát và triển khai đã tự động hóa, giám sát tốt |
| Chứng chỉ thiết bị | Khả năng bảo vệ khóa, thời gian ngoại tuyến, tuổi đời thiết bị và năng lực kết nối tới dịch vụ cấp phát | Cần quy trình gia hạn phù hợp với chu kỳ kết nối, có cơ chế xử lý thiết bị mất liên lạc |
| Chứng chỉ người dùng | Tốc độ thay đổi vai trò, quy trình quản lý danh tính và mức độ nhạy cảm của quyền truy cập | Cần phối hợp thu hồi hoặc cấp mới khi người dùng rời tổ chức hay thay đổi vai trò |
| Chứng chỉ CA trung gian | Phạm vi phát hành, số lượng chứng chỉ cấp dưới, quyền hạn CA và kế hoạch thay thế | Cần thời gian đủ cho luân chuyển, cập nhật chuỗi và phối hợp với các bên dựa vào chứng chỉ |
| Chứng chỉ CA gốc / trust anchor | Quản trị tin cậy, bảo vệ khóa CA và quy trình phân phối trust anchor | Thường có vòng đời và kế hoạch thay thế riêng; thay trust anchor có thể ảnh hưởng diện rộng |

Không nên tự động áp dụng thời hạn ngắn của chứng chỉ đầu cuối cho chứng chỉ CA. Thay một CA trung gian hoặc trust anchor thường cần phối hợp nhiều hệ thống, phân phối chuỗi mới và xác minh khả năng tương thích trước khi ngừng chứng chỉ cũ.

## 6. Xây dựng chính sách thời hạn theo rủi ro

Một quy trình ra quyết định có thể gồm các bước sau:

1. **Phân loại chứng chỉ:** xác định chứng chỉ dùng cho người dùng, máy chủ, máy khách, thiết bị, CA trung gian hay trust anchor.
2. **Xác định tác động khi bị lạm dụng:** đánh giá quyền mà chứng chỉ đại diện, dữ liệu có thể truy cập và phạm vi ảnh hưởng nếu khóa riêng bị lộ.
3. **Đánh giá vòng đời danh tính và khóa:** xác định tần suất thông tin chủ thể thay đổi, cách bảo vệ khóa và khả năng thay khóa khi có sự cố.
4. **Đo năng lực vận hành:** đánh giá tốc độ cấp phát, phê duyệt, phân phối, cài đặt, kiểm tra và khôi phục khi gia hạn thất bại.
5. **Đánh giá thu hồi:** xác định cách công bố trạng thái, thời gian cập nhật và hành vi của các bên xác minh khi không lấy được thông tin.
6. **Kiểm tra giới hạn bên ngoài:** đối chiếu yêu cầu của hệ sinh thái tin cậy, tiêu chuẩn, hợp đồng và chính sách nội bộ.
7. **Chọn thời hạn và chu kỳ gia hạn:** chọn khoảng thời gian đáp ứng giới hạn rủi ro, đồng thời dành đủ thời gian để phát hiện và xử lý lỗi trước khi chứng chỉ hết hạn.
8. **Thử nghiệm và theo dõi:** triển khai thử trên một nhóm nhỏ, theo dõi lỗi gia hạn và khả năng phục hồi, rồi mới mở rộng.
9. **Rà soát định kỳ:** điều chỉnh khi quy mô, mức độ rủi ro, khả năng tự động hóa hoặc chính sách tin cậy thay đổi.

Quyết định nên được ghi thành chính sách có chủ sở hữu, phạm vi áp dụng, thời hạn tối đa, thời điểm bắt đầu gia hạn, yêu cầu luân chuyển khóa, quy tắc thu hồi và cách xử lý ngoại lệ.

## 7. Lập kế hoạch gia hạn và thay thế trước khi hết hạn

Gia hạn không nên bắt đầu vào đúng ngày chứng chỉ hết hạn. Cần có một khoảng dự phòng (renewal window) đủ lớn để thực hiện các bước cấp mới và triển khai, cũng như xử lý ít nhất một lần thất bại mà không làm gián đoạn dịch vụ.

Một chu trình quản lý có thể được mô tả như sau:

```text
Chứng chỉ đang được sử dụng
          |
          v
Theo dõi thời gian còn lại và trạng thái cấp phát
          |
          v
Đến ngưỡng bắt đầu gia hạn?
       /       \
     Chưa       Rồi
      |           |
      v           v
   Theo dõi   Yêu cầu cấp chứng chỉ mới
                  |
                  v
          Xác minh nội dung và chuỗi
                  |
                  v
          Triển khai theo đợt
                  |
                  v
          Kiểm tra hoạt động thực tế
                  |
             Thành công?
              /     \
            Có       Không
            |          |
            v          v
       Hoàn tất    Cảnh báo, khôi phục,
       luân chuyển thử lại trước hạn
```

Các bước cần được thiết kế rõ ràng:

- Theo dõi ngày hết hạn, ngày bắt đầu hiệu lực và trạng thái gia hạn của từng chứng chỉ.
- Cấp chứng chỉ mới trước khi chứng chỉ cũ hết hạn, kiểm tra đúng danh tính, mục đích, chuỗi tin cậy và thông tin khóa.
- Phân phối chứng chỉ mới tới các thành phần sử dụng theo một quy trình có thể quan sát và xác nhận.
- Kiểm tra kết nối hoặc giao dịch thực tế sau khi triển khai, thay vì chỉ xác nhận tệp chứng chỉ đã được sao chép.
- Giữ phương án khôi phục trong thời gian chuyển đổi; chỉ ngừng chứng chỉ cũ theo chính sách và sau khi xác nhận các thành phần cần thiết đã chuyển đổi.
- Nếu gia hạn thất bại, cảnh báo đủ sớm để xử lý trước hạn; không âm thầm tiếp tục vận hành với chứng chỉ sắp hết hạn.

Khi thay khóa, cần tạo và bảo vệ khóa mới theo quy trình quản lý khóa. Chỉ cấp chứng chỉ mới với cùng khóa cũ có thể duy trì rủi ro nếu khóa cũ đã bị lộ. Việc chứng chỉ mới được cấp cũng không tự động thu hồi chứng chỉ cũ; hai hành động cần được quản lý riêng.

## 8. Giám sát và chỉ số vận hành

Để biết thời hạn đã chọn có phù hợp hay không, cần theo dõi cả tình trạng chứng chỉ và chất lượng quy trình gia hạn.

Các chỉ số hữu ích gồm:

- Số chứng chỉ còn dưới ngưỡng thời gian cảnh báo, được phân nhóm theo dịch vụ, chủ sở hữu và mức độ quan trọng.
- Tỷ lệ gia hạn thành công ngay lần đầu và tỷ lệ phải xử lý thủ công.
- Thời gian từ lúc bắt đầu gia hạn đến khi chứng chỉ mới được triển khai và xác minh.
- Số lỗi cấp phát, lỗi xác minh danh tính, lỗi phân phối và lỗi tải lại chứng chỉ.
- Số dịch vụ hoặc thiết bị vẫn sử dụng chứng chỉ cũ sau khi chứng chỉ mới đã được cấp.
- Số sự cố hết hạn ngoài dự kiến và thời gian khôi phục.
- Thời gian từ lúc phát hiện khóa bị lộ đến lúc chứng chỉ bị thu hồi và các bên xác minh áp dụng trạng thái mới.

Ngưỡng cảnh báo nên được đặt dựa trên thời gian thực tế cần để cấp phát, phê duyệt, triển khai và khắc phục lỗi. Với chứng chỉ có chu kỳ ngắn, cảnh báo cần tính theo phần thời gian còn lại và độ trễ vận hành, không thể dùng một mốc cố định cho mọi loại chứng chỉ. Cảnh báo cần được gửi tới nhóm có trách nhiệm xử lý và có quy trình chuyển cấp khi không được giải quyết.

## 9. Ví dụ lựa chọn theo hai bối cảnh

### Dịch vụ trực tuyến có cấp phát tự động

Một nhóm dịch vụ có kết nối ổn định tới cơ quan cấp chứng chỉ, tự động xác minh danh tính, triển khai chứng chỉ và kiểm tra hoạt động sau thay đổi. Nhóm có giám sát ngày hết hạn, cảnh báo lỗi và khả năng thay khóa. Trong bối cảnh này, thời hạn tương đối ngắn có thể giảm thời gian chứng chỉ cũ còn được chấp nhận, đồng thời tần suất gia hạn cao vẫn nằm trong năng lực vận hành.

Trước khi áp dụng rộng, nhóm cần thử nghiệm lỗi mất kết nối tới CA, giới hạn yêu cầu cấp phát, lỗi phân phối, sai cấu hình danh tính và sự cố khi tải lại chứng chỉ. Nếu một trong các bước này không tự phục hồi, thời hạn ngắn có thể làm tăng sự cố gián đoạn.

### Thiết bị ở xa, kết nối không thường xuyên

Một thiết bị có thể không kết nối mạng trong thời gian dài và không có kênh quản trị thay thế. Thời hạn quá ngắn có thể khiến thiết bị không kịp gia hạn, sau đó không còn thiết lập được kết nối để xin chứng chỉ mới. Chính sách cần tính đến chu kỳ hoạt động, khả năng kết nối phục hồi, bảo vệ khóa và quy trình cấp lại khi thiết bị ngoại tuyến vượt quá thời hạn.

Trong bối cảnh này, có thể cần thời hạn dài hơn kết hợp kiểm soát khóa chặt chẽ, giám sát khi thiết bị kết nối trở lại và cơ chế thu hồi khi thiết bị mất hoặc bị xâm phạm. Thời hạn dài hơn phải được bù bằng biện pháp kiểm soát phù hợp, không phải bỏ qua quản lý vòng đời.

## 10. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách kiểm soát |
| --- | --- | --- |
| Dùng cùng một thời hạn cho mọi loại chứng chỉ | Không phản ánh khác biệt về rủi ro và khả năng vận hành | Phân loại theo vai trò, tác động và quy trình cấp phát |
| Chọn thời hạn ngắn nhưng chưa tự động hóa gia hạn | Tăng nguy cơ hết hạn và gián đoạn | Thử nghiệm cấp phát, phân phối, tải lại và khôi phục trước khi rút ngắn |
| Chọn thời hạn dài vì không có hệ thống thu hồi | Chứng chỉ bị lộ có thể tồn tại lâu | Cải thiện phát hiện và thu hồi; đánh giá lại thời hạn |
| Gia hạn nhưng giữ nguyên khóa bị nghi ngờ lộ | Rủi ro khóa bị xâm phạm vẫn còn | Thay khóa và xử lý chứng chỉ cũ theo quy trình sự cố |
| Chỉ theo dõi ngày hết hạn | Có thể phát hiện quá muộn khi quy trình gia hạn đã thất bại | Theo dõi cả trạng thái yêu cầu, triển khai và kiểm tra sau thay đổi |
| Thu hồi chứng chỉ cũ ngay khi cấp chứng chỉ mới | Thành phần chưa chuyển đổi có thể mất kết nối | Lập kế hoạch chuyển đổi, xác minh và thu hồi theo giai đoạn phù hợp |
| Không tính tới thiết bị ngoại tuyến và sai lệch đồng hồ | Chứng chỉ có thể bị xem là hết hạn hoặc chưa có hiệu lực ngoài dự kiến | Thiết kế đồng bộ thời gian và quy trình phục hồi phù hợp |

## 11. Danh sách kiểm tra trước khi ban hành chính sách

- [ ] Đã phân loại chứng chỉ theo vai trò và phạm vi sử dụng.
- [ ] Đã đánh giá tác động nếu khóa riêng bị lộ hoặc danh tính thay đổi.
- [ ] Đã xác định thời hạn tối đa theo tiêu chuẩn và chính sách áp dụng.
- [ ] Đã đánh giá năng lực cấp mới, phân phối và triển khai chứng chỉ.
- [ ] Đã đặt thời điểm bắt đầu gia hạn và ngưỡng cảnh báo dựa trên thời gian xử lý thực tế.
- [ ] Đã thử nghiệm lỗi cấp phát, lỗi kết nối, lỗi phân phối và khôi phục.
- [ ] Đã quy định khi nào cần thay khóa thay vì chỉ gia hạn chứng chỉ.
- [ ] Đã quy định cách thu hồi và xử lý trạng thái thu hồi không xác định.
- [ ] Đã có chủ sở hữu và quy trình rà soát định kỳ.

## Ghi nhớ

- Thời hạn chứng chỉ cần cân bằng thời gian phơi nhiễm rủi ro với năng lực cấp phát và gia hạn.
- Thời hạn ngắn chỉ có lợi khi tự động hóa, giám sát và phục hồi đủ tin cậy.
- Thời hạn dài làm tăng tầm quan trọng của bảo vệ khóa, cập nhật danh tính và thu hồi kịp thời.
- Chứng chỉ đầu cuối, CA trung gian và trust anchor có vòng đời và kế hoạch thay thế khác nhau.
- Gia hạn chứng chỉ không đồng nghĩa thay khóa; khi khóa bị lộ cần thay khóa và xử lý thu hồi.
- Chính sách tốt phải đi kèm quy trình gia hạn trước hạn, cảnh báo, kiểm thử và chủ sở hữu vận hành rõ ràng.
