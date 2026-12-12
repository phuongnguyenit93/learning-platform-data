# Thu hồi, ngừng sử dụng và hủy bỏ chứng chỉ cùng khóa liên quan

Chứng chỉ số và khóa mật mã có vòng đời riêng. Khi một người dùng rời tổ chức, thiết bị bị mất, workload kết thúc hoặc khóa riêng bị nghi ngờ lộ, tổ chức phải quyết định chứng chỉ nào cần bị thu hồi, khóa nào phải ngừng sử dụng và dữ liệu khóa nào cần được hủy an toàn. Các hành động này liên quan nhưng không đồng nghĩa với nhau.

Chứng chỉ X.509 là tài liệu công khai liên kết một khóa công khai với danh tính và các ràng buộc do CA xác nhận. Thu hồi chứng chỉ làm thay đổi trạng thái tin cậy của chứng chỉ trước khi hết hạn. Khóa riêng là bí mật cho phép tạo chữ ký hoặc thực hiện thao tác mật mã; ngừng sử dụng và hủy khóa phải được quản lý riêng. Xóa một bản sao chứng chỉ công khai không làm mất khả năng sử dụng khóa riêng, cũng không thông báo cho các bên xác thực rằng chứng chỉ không còn được chấp nhận.

Bài học thuộc module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chương `Cấp phát và vòng đời chứng chỉ`. Nội dung trình bày nguyên tắc PKI và quản lý khóa ở mức bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Phân biệt hết hạn, thu hồi, ngừng sử dụng và hủy bỏ chứng chỉ hoặc khóa.
- Xác định tình huống cần thu hồi chứng chỉ và lựa chọn lý do thu hồi phù hợp.
- Giải thích cách CRL, OCSP và chính sách kiểm tra trạng thái giúp bên xác thực nhận biết chứng chỉ bị thu hồi.
- Lập quy trình ngừng dùng, luân chuyển và hủy khóa riêng an toàn.
- Xử lý các trường hợp khóa bị lộ, thiết bị bị mất, CA bị xâm phạm và workload kết thúc.
- Đánh giá tác động tới dữ liệu đã mã hóa, chữ ký đã tạo, bản sao lưu và các hệ thống phụ thuộc.

## 1. Phân biệt các khái niệm trong vòng đời

Một chứng chỉ có thể hết hạn theo thời gian, bị thu hồi trước ngày hết hạn hoặc được thay thế trong quá trình luân chuyển. Khóa riêng tương ứng có thể tiếp tục tồn tại sau khi chứng chỉ bị thu hồi. Vì vậy, quy trình phải xác định rõ đối tượng nào đang được xử lý.

| Khái niệm | Đối tượng | Ý nghĩa | Tác động chính |
|---|---|---|---|
| Hết hạn (expiration) | Chứng chỉ | Thời điểm `notAfter` đã qua | Chứng chỉ không còn hợp lệ theo thời hạn; trạng thái thu hồi không thay thế kiểm tra thời hạn. |
| Thu hồi (revocation) | Chứng chỉ | CA hoặc cơ quan có thẩm quyền tuyên bố chứng chỉ không còn được tin cậy trước khi hết hạn | Bên xác thực phải kiểm tra trạng thái và từ chối theo chính sách. |
| Ngừng sử dụng (retirement) | Khóa, chứng chỉ hoặc danh tính | Không còn dùng cho hoạt động mới, nhưng có thể giữ lại có kiểm soát để xác minh, giải mã hoặc kiểm toán | Ngăn sử dụng mới và chuyển sang tài nguyên thay thế. |
| Hủy khóa (key destruction) | Khóa riêng và các bản sao có thể khôi phục | Loại bỏ khả năng sử dụng khóa bằng cách xóa vật liệu khóa an toàn theo môi trường lưu trữ | Không thể tiếp tục ký hoặc giải mã bằng khóa đã hủy, trừ khi còn bản sao chưa được xử lý. |
| Xóa bản sao chứng chỉ | Tài liệu công khai | Xóa một bản lưu của chứng chỉ khỏi hệ thống hoặc kho lưu trữ | Không thu hồi chứng chỉ và không hủy khóa riêng. |
| Thay thế (rekey/reissue) | Cặp khóa và chứng chỉ | Tạo khóa mới và phát hành chứng chỉ mới theo chính sách | Chuyển hoạt động sang định danh mật mã mới. |

Một chứng chỉ bị thu hồi vẫn có thể tồn tại trong kho lưu trữ, email, bản sao lưu hoặc hệ thống kiểm toán. Điều đó không có nghĩa nó còn được chấp nhận. Ngược lại, xóa chứng chỉ khỏi một máy chủ không khiến các bên khác biết rằng chứng chỉ đã bị thu hồi.

Khóa riêng cũng không tự biến mất khi chứng chỉ hết hạn hoặc bị thu hồi. Nếu khóa cần được loại bỏ vì bị lộ hoặc không còn được phép sử dụng, phải thực hiện quy trình quản lý khóa riêng biệt và xử lý tất cả bản sao liên quan.

## 2. Khi nào cần thu hồi chứng chỉ?

Thu hồi được sử dụng khi chứng chỉ không còn đại diện đáng tin cậy cho chủ thể hoặc không còn đáp ứng chính sách, dù thời hạn ghi trong chứng chỉ chưa kết thúc. Quyết định cần dựa trên rủi ro và bằng chứng, đồng thời phải được thực hiện nhanh đủ để hạn chế việc tiếp tục sử dụng chứng chỉ.

Các tình huống thường gặp:

### Khóa riêng bị lộ hoặc nghi ngờ bị lộ

Đây là lý do nghiêm trọng. Bên không được phép có thể tạo chữ ký hoặc thực hiện xác thực bằng khóa đó. Chứng chỉ gắn với khóa bị lộ cần được thu hồi, khóa mới phải được tạo và các bên phụ thuộc cần chuyển sang chứng chỉ mới.

Không nhất thiết phải chứng minh khóa đã bị sử dụng trái phép mới bắt đầu ứng phó. Nếu có căn cứ đáng tin cậy cho thấy khóa có thể đã bị sao chép, tổ chức cần đánh giá và xử lý theo chính sách sự cố.

### Chủ thể không còn đủ điều kiện

Ví dụ, người dùng rời tổ chức, thay đổi quan hệ công việc, mất quyền đăng ký hoặc không còn được phép sử dụng chứng chỉ cho vai trò đã cấp. Tổ chức cần thu hồi hoặc ngừng chấp nhận chứng chỉ tương ứng, đồng thời cập nhật tài khoản và chính sách truy cập.

### Thiết bị bị mất, thanh lý hoặc chuyển quyền sở hữu

Chứng chỉ của thiết bị cần được thu hồi khi thiết bị rời khỏi phạm vi quản lý hoặc không còn đáp ứng điều kiện tin cậy. Nếu thiết bị bị mất, cần xem xét khả năng khóa riêng có thể bị truy cập, sao chép hoặc sử dụng qua thiết bị.

### Workload hoặc dịch vụ kết thúc

Khi một workload bị xóa, thay thế hoặc chuyển sang danh tính khác, chứng chỉ cũ không nên tiếp tục được chấp nhận chỉ vì chưa hết hạn. Danh tính cũ cần được ngừng cấp mới, chứng chỉ liên quan được thu hồi khi phù hợp và quyền truy cập được cập nhật.

### Chứng chỉ được cấp sai

Nếu chứng chỉ chứa danh tính, khóa, mục đích sử dụng hoặc thuộc tính sai, CA cần thu hồi và phát hành lại sau khi xác minh. Chứng chỉ sai có thể được ký hợp lệ về mặt mật mã nhưng vẫn không đáp ứng chính sách cấp phát.

### CA hoặc khóa ký của CA bị xâm phạm

Nếu khóa riêng của CA bị lộ, các chứng chỉ được ký bởi CA đó có thể không còn đáng tin cậy. Phạm vi xử lý có thể lớn hơn một chứng chỉ đơn lẻ: cần đánh giá chứng chỉ CA, chứng chỉ cấp dưới, các chứng chỉ đầu cuối phụ thuộc và trust anchor đã được phân phối. Đây là sự cố PKI nghiêm trọng cần kế hoạch ứng phó riêng.

### Thuật toán hoặc chính sách không còn được chấp nhận

Một chứng chỉ có thể cần bị ngừng chấp nhận nếu thuật toán, kích thước khóa hoặc mục đích sử dụng không còn đáp ứng chính sách. Việc thay đổi cần được điều phối để tránh làm gián đoạn dịch vụ, nhưng không nên kéo dài việc chấp nhận một thuật toán bị cấm chỉ vì quá trình chuyển đổi chưa hoàn tất.

## 3. Lý do thu hồi và mức độ ảnh hưởng

CRL có thể ghi nhận lý do thu hồi cho từng chứng chỉ. Các mã lý do theo chuẩn giúp bên vận hành hiểu nguyên nhân và hỗ trợ kiểm toán. Một số lý do thường gặp:

| Lý do | Ý nghĩa khái quát | Tình huống ví dụ |
|---|---|---|
| `keyCompromise` | Khóa riêng của chủ thể bị xâm phạm | Khóa bị sao chép hoặc thiết bị chứa khóa bị kiểm soát trái phép |
| `CACompromise` | Khóa riêng của CA bị xâm phạm | Kẻ tấn công có khả năng ký chứng chỉ giả |
| `affiliationChanged` | Quan hệ hoặc đơn vị của chủ thể thay đổi | Người dùng chuyển khỏi đơn vị được cấp chứng chỉ |
| `superseded` | Chứng chỉ được thay thế | Chứng chỉ mới được phát hành theo quy trình rekey |
| `cessationOfOperation` | Chủ thể hoặc dịch vụ ngừng hoạt động | Thiết bị hoặc dịch vụ bị ngừng vận hành |
| `certificateHold` | Tạm thời đình chỉ trạng thái chấp nhận | Cần điều tra trước khi quyết định thu hồi cuối cùng |
| `privilegeWithdrawn` | Quyền hoặc tư cách liên quan đã bị rút | Chủ thể không còn đủ điều kiện cho mục đích chứng chỉ |

Lý do thu hồi phải phản ánh sự kiện thực tế và quy tắc của profile chứng chỉ. Không chọn một mã chỉ vì nó tiện cho hệ thống. Một số lý do có ý nghĩa xử lý đặc biệt; ví dụ, `certificateHold` có thể được gỡ trong những trường hợp mà chính sách và cơ chế CRL cho phép, còn thu hồi do khóa bị xâm phạm thường là quyết định cuối cùng.

Không phải mọi hệ thống đều hiển thị toàn bộ lý do hoặc xử lý chúng giống nhau. Bên vận hành cần dựa trên chuẩn đang áp dụng và chính sách của CA.

## 4. Cách bên xác thực nhận biết chứng chỉ bị thu hồi

Việc CA thu hồi chứng chỉ chỉ có hiệu quả khi bên xác thực nhận biết và áp dụng trạng thái đó. Hai cơ chế phổ biến là Certificate Revocation List (CRL) và Online Certificate Status Protocol (OCSP).

### Certificate Revocation List (CRL)

CRL là danh sách được CA ký, ghi nhận các chứng chỉ đã bị thu hồi trong phạm vi phát hành tương ứng. CRL thường chứa:

- Thông tin định danh của CA phát hành CRL.
- Thời điểm phát hành và thời điểm dự kiến phát hành bản cập nhật tiếp theo.
- Danh sách số sê-ri của chứng chỉ bị thu hồi.
- Thời điểm thu hồi và có thể có lý do thu hồi.
- Chữ ký số của CA hoặc chủ thể có quyền ký CRL.

Bên xác thực tải CRL, kiểm tra chữ ký và phạm vi áp dụng, sau đó đối chiếu số sê-ri chứng chỉ cần kiểm tra. CRL có thể được lưu cache để giảm truy vấn mạng, nhưng cache quá cũ có thể làm chậm việc nhận biết thu hồi mới.

CRL phù hợp khi hệ thống cần phân phối trạng thái theo lô hoặc có nhiều điểm xác thực có thể tải danh sách định kỳ. Nhược điểm là kích thước danh sách có thể lớn và thông tin thu hồi mới không nhất thiết được phân phối tức thời.

### Online Certificate Status Protocol (OCSP)

OCSP cho phép bên xác thực truy vấn trạng thái của một chứng chỉ cụ thể từ responder. Phản hồi thường cho biết chứng chỉ ở trạng thái:

- `good`: responder không ghi nhận chứng chỉ bị thu hồi theo dữ liệu và phạm vi mà nó quản lý. Trạng thái này không tự chứng minh chứng chỉ hợp lệ về mọi mặt hoặc chứng chỉ đã được cấp đúng.
- `revoked`: chứng chỉ đã bị thu hồi; phản hồi có thể kèm thời điểm và lý do.
- `unknown`: responder không có đủ thông tin để xác định trạng thái chứng chỉ.

Phản hồi OCSP phải được xác minh chữ ký, danh tính responder, phạm vi ủy quyền, thời điểm `thisUpdate`, `nextUpdate` nếu có và các quy tắc liên quan. Một phản hồi đã ký nhưng quá cũ hoặc không thuộc đúng issuer không nên được sử dụng như trạng thái hiện tại.

OCSP có thể giảm nhu cầu tải toàn bộ CRL, nhưng phụ thuộc vào khả năng truy cập responder và cách cache phản hồi. Một số hệ thống sử dụng OCSP stapling để máy chủ gửi kèm phản hồi đã được ký, giúp bên kết nối kiểm tra trạng thái mà không phải tự truy vấn responder trong mỗi phiên.

### So sánh CRL và OCSP

| Tiêu chí | CRL | OCSP |
|---|---|---|
| Dữ liệu | Danh sách nhiều chứng chỉ bị thu hồi | Trạng thái cho một chứng chỉ cụ thể |
| Cách lấy | Tải danh sách từ điểm phân phối | Truy vấn responder hoặc nhận phản hồi được đính kèm |
| Cache | Cache cả danh sách theo thời hạn | Cache phản hồi theo thời hạn và chính sách |
| Kích thước | Có thể lớn khi có nhiều chứng chỉ | Thường nhỏ cho mỗi phản hồi |
| Tính cập nhật | Phụ thuộc chu kỳ phát hành và phân phối CRL | Có thể truy vấn trạng thái mới hơn, tùy responder và cache |
| Phụ thuộc mạng | Cần lấy CRL mới theo chính sách | Cần truy cập responder nếu chưa có phản hồi hợp lệ |
| Rủi ro vận hành | CRL cũ hoặc tải không thành công | Responder không khả dụng, phản hồi cũ hoặc sai phạm vi |

CRL và OCSP không thay thế việc xác minh chữ ký chứng chỉ, thời hạn, danh tính, Key Usage, EKU hoặc đường dẫn tin cậy. Chúng chỉ là một phần của kiểm tra trạng thái chứng chỉ.

## 5. Chính sách khi không kiểm tra được trạng thái thu hồi

Một vấn đề quan trọng là hành vi khi bên xác thực không lấy được CRL hoặc không truy cập được OCSP responder. Hệ thống phải xác định rõ sẽ từ chối hay tiếp tục xác thực trong tình huống đó.

**Fail-closed** nghĩa là nếu không thể xác minh trạng thái theo yêu cầu, hệ thống từ chối hoặc tạm ngừng quyết định truy cập. Cách này giảm nguy cơ chấp nhận chứng chỉ đã bị thu hồi nhưng có thể làm gián đoạn dịch vụ khi hạ tầng trạng thái gặp sự cố.

**Fail-open** nghĩa là hệ thống có thể tiếp tục chấp nhận trong một số điều kiện khi không thể lấy trạng thái. Cách này tăng khả năng sẵn sàng nhưng tạo khoảng thời gian mà chứng chỉ bị thu hồi có thể vẫn được chấp nhận.

Không có một lựa chọn phù hợp cho mọi hệ thống. Chính sách cần dựa trên mức độ nhạy cảm của tài nguyên, khả năng phát hiện sự cố, thời hạn chứng chỉ, độ tin cậy của cache và yêu cầu sẵn sàng. Với hệ thống đặc quyền hoặc rủi ro cao, việc không kiểm tra được trạng thái có thể cần dẫn tới từ chối. Nếu có chế độ dự phòng, cần giới hạn rõ thời gian, phạm vi và loại chứng chỉ được phép.

Các câu hỏi cần trả lời:

- Trạng thái được xem là đủ mới trong bao lâu?
- Có chấp nhận CRL hoặc OCSP response đã cache không?
- Khi `nextUpdate` đã qua hoặc phản hồi thiếu thông tin thời hạn thì xử lý thế nào?
- Nếu responder không khả dụng, có cơ chế dự phòng nào?
- Chính sách có khác nhau giữa chứng chỉ người dùng, thiết bị, workload và CA không?
- Làm sao ghi nhận việc hệ thống đã bỏ qua kiểm tra trạng thái và lý do?

Không nên âm thầm bỏ qua lỗi kiểm tra thu hồi. Quyết định fail-open hay fail-closed phải là chính sách được phê duyệt, kiểm thử và ghi nhận.

## 6. Quy trình thu hồi chứng chỉ

Một quy trình thu hồi cần xác định ai có quyền yêu cầu, ai có quyền phê duyệt, CA nào thực hiện, cách phân phối trạng thái và cách thông báo cho các bên phụ thuộc.

Quy trình tổng quát:

```text
Phát hiện sự kiện hoặc nhận yêu cầu
              |
              v
Xác minh chủ thể, chứng chỉ và căn cứ
              |
              v
Đánh giá phạm vi ảnh hưởng và lý do
              |
              v
Phê duyệt theo chính sách
              |
              v
CA ghi nhận thu hồi và cập nhật CRL/OCSP
              |
              v
Phân phối trạng thái tới các điểm xác thực
              |
              v
Chuyển dịch vụ sang chứng chỉ/khóa thay thế
              |
              v
Kiểm tra, kiểm toán và đóng sự cố
```

Các bước cần được thực hiện có kiểm soát:

1. **Nhận diện đúng chứng chỉ.** Dùng issuer, serial number, fingerprint và hồ sơ phát hành để tránh thu hồi nhầm chứng chỉ cùng tên.
2. **Xác minh căn cứ.** Xác nhận sự kiện như khóa bị lộ, thiết bị mất, người dùng rời tổ chức hoặc chứng chỉ cấp sai.
3. **Xác định phạm vi.** Tìm các dịch vụ, thiết bị, workload, hệ thống xác thực và chứng chỉ phụ thuộc.
4. **Phê duyệt.** Áp dụng phân tách nhiệm vụ phù hợp, đặc biệt với chứng chỉ CA hoặc hệ thống đặc quyền.
5. **Thực hiện thu hồi.** CA ghi nhận trạng thái và lý do theo quy trình được phép.
6. **Cập nhật trạng thái.** Phát hành CRL hoặc cập nhật OCSP và bảo đảm các điểm xác thực nhận được thông tin.
7. **Thay thế thông tin xác thực.** Tạo khóa mới và chứng chỉ mới nếu chủ thể vẫn cần hoạt động.
8. **Xác minh sau thu hồi.** Kiểm tra rằng chứng chỉ cũ bị từ chối ở các điểm xác thực quan trọng.
9. **Lưu bằng chứng.** Ghi lại người yêu cầu, người phê duyệt, thời điểm, lý do, chứng chỉ và các hệ thống đã được cập nhật.

Không nên coi việc CA đánh dấu thu hồi là kết thúc toàn bộ quy trình. Nếu các điểm xác thực đang dùng cache cũ, phản hồi trạng thái chưa được phân phối hoặc chính sách không kiểm tra trạng thái, chứng chỉ có thể tiếp tục được chấp nhận trong một khoảng thời gian.

## 7. Ngừng sử dụng và luân chuyển khóa

Ngừng sử dụng khóa (key retirement) là việc ngăn khóa được dùng cho hoạt động mới. Khóa có thể cần được giữ lại trong một thời gian giới hạn cho mục đích xác minh chữ ký cũ, giải mã dữ liệu đã mã hóa hoặc đáp ứng yêu cầu kiểm toán. Quyết định giữ lại phải được ghi nhận, giới hạn quyền truy cập và gắn với thời hạn rõ ràng.

Quy trình luân chuyển khóa (key rotation) thường gồm:

1. Xác định lý do luân chuyển và phạm vi hệ thống bị ảnh hưởng.
2. Tạo cặp khóa mới trong môi trường quản lý khóa phù hợp.
3. Xác minh quyền kiểm soát khóa mới và đăng ký yêu cầu chứng chỉ mới.
4. Phát hành chứng chỉ mới với danh tính, mục đích và thời hạn phù hợp.
5. Phân phối chứng chỉ mới tới các bên sử dụng.
6. Chuyển hoạt động sang khóa mới và xác minh các giao dịch hoặc phiên mới dùng đúng chứng chỉ.
7. Ngừng sử dụng khóa cũ theo thời điểm và chính sách đã định.
8. Thu hồi chứng chỉ cũ nếu cần, rồi hủy khóa cũ khi không còn nhu cầu hợp lệ.

Trong giai đoạn chuyển tiếp, có thể tồn tại đồng thời chứng chỉ cũ và mới. Hệ thống cần phân biệt rõ mục đích và thời điểm chấp nhận của từng chứng chỉ. Không nên xóa khóa cũ ngay nếu còn dữ liệu cần giải mã hoặc chữ ký cần xác minh; cũng không nên giữ khóa vô thời hạn chỉ vì chưa có kế hoạch lưu trữ.

### Chữ ký số và khóa mã hóa có nhu cầu lưu giữ khác nhau

Khóa ký số cũ có thể cần được giữ lại trong một kho lưu trữ chỉ đọc để xác minh chữ ký đã tạo trước đó, nhưng không được dùng để tạo chữ ký mới. Việc giữ khóa riêng để xác minh chữ ký thường không cần thiết vì xác minh sử dụng khóa công khai; trong nhiều trường hợp, chỉ cần lưu chứng chỉ, chuỗi tin cậy, dấu thời gian và bằng chứng kiểm tra trạng thái tại thời điểm ký. Nếu có yêu cầu pháp lý hoặc nghiệp vụ đặc biệt, việc lưu khóa riêng phải được đánh giá rất cẩn trọng.

Khóa mã hóa có thể cần thiết để giải mã dữ liệu đã mã hóa trong quá khứ. Hủy khóa mã hóa quá sớm có thể làm dữ liệu không thể khôi phục. Vì vậy, trước khi hủy, cần xác định dữ liệu còn phụ thuộc vào khóa, yêu cầu lưu trữ và khả năng chuyển mã (re-encryption) sang khóa mới.

Không áp dụng một quy tắc giữ hoặc hủy chung cho mọi loại khóa. Quyết định phải dựa trên mục đích mật mã và yêu cầu lưu giữ dữ liệu.

## 8. Hủy khóa riêng an toàn

Hủy khóa (key destruction) nhằm loại bỏ khả năng sử dụng khóa trong tương lai. Thao tác xóa một file hoặc xóa một tham chiếu trong giao diện quản lý chưa chắc đã hủy vật liệu khóa thật sự. Khóa có thể còn trong bản sao lưu, bản sao bộ nhớ, thiết bị dự phòng, snapshot, hệ thống đồng bộ hoặc thiết bị phần cứng.

Các nguyên tắc cần áp dụng:

**Xác định đầy đủ vị trí lưu trữ.** Lập danh sách nơi khóa có thể tồn tại: thiết bị đầu cuối, kho khóa, HSM, token, bản sao lưu, hệ thống phục hồi, môi trường dự phòng và các bản xuất được phép.

**Dùng cơ chế hủy phù hợp nơi lưu trữ.** Với HSM hoặc thiết bị bảo vệ khóa, sử dụng quy trình zeroize hoặc chức năng hủy khóa được nhà cung cấp và chính sách bảo mật hỗ trợ. Với kho phần mềm, cần hiểu cơ chế xóa, mã hóa lưu trữ, snapshot và backup để xác định liệu khóa có thể khôi phục hay không.

**Xử lý bản sao lưu và phục hồi.** Khóa trong bản sao lưu phải được xóa theo vòng đời backup hoặc được bảo vệ bằng cơ chế khiến nó không thể khôi phục sau khi hết hạn. Không được tuyên bố hủy hoàn tất nếu bản sao còn khả năng phục hồi mà chưa được xử lý.

**Kiểm soát quyền.** Chỉ người hoặc vai trò được ủy quyền mới được phép hủy khóa. Với khóa CA hoặc khóa ảnh hưởng lớn, nên áp dụng phê duyệt nhiều bên và phân tách nhiệm vụ.

**Xác minh và ghi nhận.** Lưu bằng chứng về định danh khóa, phạm vi bản sao đã xử lý, phương pháp hủy, người thực hiện, người phê duyệt, thời điểm và kết quả xác minh. Không ghi giá trị khóa riêng vào hồ sơ.

**Đánh giá hậu quả dữ liệu.** Trước khi hủy khóa mã hóa, xác định dữ liệu nào sẽ không thể giải mã và liệu đã có bản mã mới hoặc quy trình lưu trữ thay thế hay chưa.

### Hủy khóa trong hệ thống phần cứng và phần mềm

Trong thiết bị phần cứng bảo vệ khóa, việc hủy có thể được thực hiện bằng lệnh zeroize, xóa đối tượng khóa hoặc tái khởi tạo thiết bị theo quy trình được kiểm soát. Cần xác minh thao tác đã áp dụng cho đúng đối tượng và mọi bản sao dự phòng.

Trong kho khóa phần mềm, cần xem xét các bản sao trong bộ nhớ, file tạm, snapshot, bản sao lưu và hệ thống đồng bộ. Xóa file không nhất thiết ghi đè vật lý dữ liệu trên thiết bị lưu trữ hiện đại; cách xử lý phụ thuộc công nghệ lưu trữ và cơ chế mã hóa. Với dữ liệu được mã hóa bằng khóa riêng biệt, crypto-erasure có thể là một lựa chọn khi việc hủy khóa mã hóa làm dữ liệu không thể giải mã và không còn bản sao khóa có thể phục hồi.

Crypto-erasure chỉ có hiệu quả nếu khóa dùng để mã hóa dữ liệu thực sự được hủy ở mọi nơi và không còn bản sao của khóa đó trong backup hoặc hệ thống khác. Nếu dữ liệu được mã hóa bằng khóa dữ liệu (DEK) rồi DEK được bảo vệ bởi khóa mã hóa khóa (KEK), cần hiểu chính xác lớp khóa nào bị hủy và ảnh hưởng tới khả năng khôi phục.

## 9. Ứng phó khi khóa bị xâm phạm

Khi nghi ngờ khóa riêng bị lộ, ưu tiên là ngăn sử dụng trái phép và giới hạn ảnh hưởng. Quy trình cần được kích hoạt theo mức độ nghiêm trọng, không chỉ chờ chứng cứ về giao dịch gian lận.

Các bước thường bao gồm:

1. **Cô lập hoặc hạn chế sử dụng khóa.** Ngừng cấp yêu cầu ký mới, hạn chế quyền gọi dịch vụ khóa hoặc cô lập thiết bị có liên quan khi phù hợp.
2. **Xác định phạm vi.** Xác định khóa, chứng chỉ, chủ thể, CA, hệ thống và dữ liệu phụ thuộc.
3. **Thu hồi chứng chỉ.** Ghi nhận lý do phù hợp, cập nhật CRL/OCSP và thông báo cho các điểm xác thực.
4. **Tạo khóa thay thế.** Tạo khóa mới trong môi trường được kiểm soát, xác minh và phát hành chứng chỉ mới.
5. **Cập nhật các bên phụ thuộc.** Chuyển dịch vụ, cấu hình và đối tác sang chứng chỉ mới; xác minh không còn dùng khóa cũ.
6. **Đánh giá dữ liệu và giao dịch.** Xem xét chữ ký, phiên xác thực hoặc dữ liệu có thể bị ảnh hưởng trong khoảng thời gian nghi ngờ.
7. **Hủy khóa bị lộ khi phù hợp.** Sau khi bảo toàn bằng chứng điều tra và xử lý nhu cầu giải mã/lưu giữ, hủy các bản sao theo chính sách.
8. **Rà soát nguyên nhân.** Xác định khóa bị lộ do cấu hình, kiểm soát truy cập, thiết bị, quy trình backup hay hành vi nội bộ; khắc phục nguyên nhân.

Nếu khóa riêng bị xâm phạm, chỉ thu hồi chứng chỉ mà không xử lý khóa và các bản sao có thể để lại nguy cơ tiếp tục bị sử dụng. Ngược lại, hủy khóa mà không thu hồi chứng chỉ có thể khiến các bên vẫn chấp nhận chứng chỉ trong khi trạng thái thực tế đã không còn đáng tin. Hai hành động phải được phối hợp.

Với khóa CA bị xâm phạm, cần xem xét toàn bộ miền tin cậy phụ thuộc vào CA. Có thể phải thu hồi chứng chỉ CA, loại bỏ trust anchor khỏi kho tin cậy, thay khóa CA, xây dựng lại chuỗi và phát hành lại chứng chỉ đầu cuối. Việc loại bỏ trust anchor thường cần phân phối cấu hình tin cậy mới tới các bên xác thực; không thể giả định rằng CRL của CA tự động loại bỏ một trust anchor đã được cài đặt cục bộ.

## 10. Quản lý chứng chỉ cũ và bằng chứng lịch sử

Chứng chỉ bị thu hồi hoặc hết hạn có thể vẫn cần được lưu để kiểm toán, điều tra, xác minh chữ ký hoặc chứng minh trạng thái tại một thời điểm trong quá khứ. Chứng chỉ là dữ liệu công khai nên việc giữ một bản lưu thường không tạo rủi ro tương tự việc giữ khóa riêng, nhưng cần bảo vệ tính toàn vẹn và nguồn gốc.

Đối với chữ ký số đã tạo, khả năng xác minh về sau có thể cần:

- Chứng chỉ người ký tại thời điểm ký.
- Chuỗi chứng chỉ và thông tin trust anchor áp dụng.
- Dấu thời gian đáng tin cậy nếu có.
- Bằng chứng trạng thái thu hồi tại hoặc gần thời điểm ký.
- Chính sách thuật toán và quy tắc xác minh có hiệu lực tại thời điểm đó.
- Bản dữ liệu đã ký và thông tin kiểm tra tính toàn vẹn.

Việc chứng chỉ bị thu hồi sau ngày ký không tự động chứng minh mọi chữ ký trước đó đều không hợp lệ. Cần xác định thời điểm khóa bị xâm phạm, thời điểm thu hồi có hiệu lực, bằng chứng dấu thời gian và chính sách đánh giá chữ ký. Nếu không có dấu thời gian đáng tin cậy hoặc thông tin trạng thái lịch sử, việc kết luận có thể khó khăn hơn.

Không giữ khóa riêng chỉ vì muốn xác minh chữ ký lịch sử; thông thường khóa công khai là đủ để xác minh. Nếu có lý do nghiệp vụ cần giữ khóa mã hóa cũ để giải mã dữ liệu, phải quản lý riêng với quyền truy cập nghiêm ngặt và thời hạn lưu giữ rõ ràng.

## 11. Quản lý sự phụ thuộc và phối hợp thay đổi

Một chứng chỉ có thể được dùng bởi nhiều dịch vụ, thiết bị hoặc đối tác. Thu hồi đột ngột mà không xác định phụ thuộc có thể làm gián đoạn hệ thống. Tuy nhiên, trong sự cố khóa bị lộ, tốc độ ngăn chặn có thể quan trọng hơn việc duy trì tương thích. Kế hoạch phải cân bằng theo mức rủi ro và có quyết định rõ ràng.

Trước khi thu hồi trong một thay đổi có kế hoạch, cần lập danh sách:

- Chủ thể và chủ sở hữu nghiệp vụ.
- Serial number, issuer, fingerprint và thời hạn chứng chỉ.
- Các dịch vụ đang sử dụng chứng chỉ.
- Các điểm xác thực cần nhận trạng thái thu hồi.
- Kho khóa, HSM, backup và bản sao dự phòng liên quan.
- Đối tác hoặc hệ thống bên ngoài cần cập nhật.
- Dữ liệu đã mã hóa hoặc chữ ký lịch sử phụ thuộc vào khóa.
- Người phê duyệt và cửa sổ thay đổi.

Trong thay đổi có kế hoạch, có thể phát hành chứng chỉ mới, phân phối, xác minh hoạt động rồi ngừng chứng chỉ cũ theo thời điểm đã định. Với sự cố khẩn cấp, có thể cần thu hồi ngay và chấp nhận gián đoạn tạm thời trong khi khôi phục dịch vụ bằng khóa mới.

Không nên kéo dài việc chấp nhận chứng chỉ bị xâm phạm chỉ để tránh thay đổi cấu hình. Thay vào đó, cần có cơ chế chuyển đổi nhanh, danh sách phụ thuộc cập nhật và quy trình khôi phục đã được diễn tập.

## 12. Kiểm thử thu hồi, ngừng sử dụng và hủy khóa

Kiểm thử cần xác minh cả trạng thái chứng chỉ, việc sử dụng khóa và tác động tới dữ liệu. Các ca sau nên được thực hiện trong môi trường thử nghiệm với chứng chỉ và khóa không dùng cho sản xuất.

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Chứng chỉ hết hạn | Thời điểm kiểm tra sau `notAfter` | Từ chối do hết hạn |
| Chứng chỉ bị thu hồi | CRL hoặc OCSP cho biết trạng thái revoked | Từ chối theo chính sách |
| CRL mới | Phát hành CRL có serial của chứng chỉ thử nghiệm | Điểm xác thực nhận và áp dụng trạng thái mới |
| CRL cũ | CRL đã quá hạn hoặc không còn đủ mới | Xử lý theo chính sách trạng thái; không âm thầm coi là dữ liệu mới |
| OCSP revoked | Responder trả trạng thái revoked với chữ ký hợp lệ | Từ chối |
| OCSP unknown | Responder không biết chứng chỉ | Áp dụng chính sách đã định; không diễn giải unknown thành good |
| OCSP response cũ | Phản hồi nằm ngoài thời hạn được chấp nhận | Không sử dụng như trạng thái hiện tại |
| Responder không khả dụng | Không thể truy vấn trạng thái | Thực hiện fail-open/fail-closed đúng chính sách |
| Khóa cũ sau luân chuyển | Dịch vụ đã chuyển sang khóa mới | Khóa cũ không được dùng cho hoạt động mới |
| Khóa bị hủy | Mọi bản sao được quản lý đã xử lý | Không thể thực hiện thao tác bằng khóa đã hủy |
| Backup chứa khóa cũ | Khôi phục thử nghiệm từ backup | Quy trình phải ngăn khóa đã bị hủy quay lại trạng thái sử dụng |
| Chứng chỉ CA bị thu hồi | Chuỗi phụ thuộc vào CA thử nghiệm bị thu hồi | Đường dẫn không còn được chấp nhận theo chính sách |
| Trust anchor bị loại bỏ | Gỡ trust anchor thử nghiệm khỏi cấu hình | Chuỗi phụ thuộc không còn được tin cậy |
| Dữ liệu mã hóa cũ | Khóa mã hóa cũ được đề xuất hủy | Chỉ hủy sau khi xác minh yêu cầu giải mã và lưu trữ đã được giải quyết |
| Chữ ký lịch sử | Chứng chỉ bị thu hồi sau thời điểm ký có dấu thời gian | Đánh giá theo bằng chứng lịch sử và chính sách, không chỉ theo trạng thái hiện tại |

Ngoài kết quả cho phép hoặc từ chối, cần kiểm tra:

- Trạng thái thu hồi được phân phối tới tất cả điểm xác thực quan trọng.
- Cache CRL/OCSP được làm mới hoặc hết hiệu lực theo chính sách.
- Chứng chỉ cũ không được chấp nhận ở các luồng mới sau thời điểm thu hồi có hiệu lực.
- Khóa cũ không còn quyền ký hoặc giải mã ngoài phạm vi được phê duyệt.
- Backup và bản sao dự phòng không vô tình phục hồi khóa đã bị hủy.
- Các dịch vụ đã chuyển sang chứng chỉ mới và có thể xác thực lẫn nhau.
- Hồ sơ kiểm toán ghi nhận đủ hành động nhưng không tiết lộ vật liệu khóa.
- Việc hủy khóa không làm mất dữ liệu cần lưu giữ hoặc khả năng khôi phục đã được phê duyệt.

## 13. Checklist vận hành

Trước khi kết thúc một quy trình thu hồi hoặc hủy khóa, hãy xác minh:

1. Đã xác định đúng chứng chỉ, issuer, serial number, fingerprint và chủ thể chưa?
2. Căn cứ thu hồi và lý do có phù hợp với sự kiện không?
3. Ai có quyền phê duyệt và thực hiện thao tác?
4. CRL/OCSP đã được cập nhật và các điểm xác thực đã nhận trạng thái chưa?
5. Chính sách xử lý khi không kiểm tra được trạng thái đã được áp dụng chưa?
6. Các dịch vụ phụ thuộc đã chuyển sang chứng chỉ mới hay đã dừng hoạt động?
7. Khóa riêng cũ còn cần cho giải mã, điều tra hoặc yêu cầu lưu giữ hợp lệ không?
8. Đã xác định mọi vị trí và bản sao khóa, gồm backup và thiết bị dự phòng chưa?
9. Cơ chế hủy phù hợp với loại thiết bị hoặc kho lưu trữ chưa?
10. Đã xác minh khóa không thể được khôi phục hoặc sử dụng lại chưa?
11. Chứng chỉ và bằng chứng lịch sử có được lưu giữ theo chính sách không?
12. Hồ sơ kiểm toán có ghi nhận người thực hiện, người phê duyệt, thời điểm và kết quả không?
13. Có kế hoạch xử lý nếu phát hiện bản sao khóa cũ sau khi đã tuyên bố hủy không?

## Kết luận

Thu hồi chứng chỉ, ngừng sử dụng khóa và hủy khóa là những hành động khác nhau trong quản lý vòng đời PKI. Thu hồi làm cho chứng chỉ không còn được chấp nhận trước ngày hết hạn; CRL và OCSP giúp các bên xác thực nhận biết trạng thái đó. Ngừng sử dụng khóa ngăn các hoạt động mới nhưng có thể cho phép giữ lại có kiểm soát để phục vụ nhu cầu hợp lệ. Hủy khóa phải xử lý cả bản sao, backup và cơ chế phục hồi để loại bỏ khả năng sử dụng khóa trong tương lai.

Quy trình an toàn cần phối hợp thu hồi, thay thế chứng chỉ, luân chuyển khóa, cập nhật các điểm xác thực, xử lý dữ liệu phụ thuộc và lưu hồ sơ kiểm toán. Khi khóa bị xâm phạm, cần hành động nhanh để ngăn sử dụng trái phép, đồng thời đánh giá toàn bộ phạm vi ảnh hưởng. Một chứng chỉ đã bị xóa khỏi một máy tính chưa chắc đã bị thu hồi; một khóa đã bị xóa khỏi giao diện quản lý chưa chắc đã được hủy. Chỉ xác nhận hoàn tất khi trạng thái tin cậy và toàn bộ vật liệu khóa liên quan đã được xử lý theo chính sách.
