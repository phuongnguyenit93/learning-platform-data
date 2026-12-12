# Kiểm tra chữ ký, thời hạn và đồng hồ trên đường dẫn chứng chỉ

Khi xác minh một chứng chỉ số, việc đọc được tên chủ thể hoặc nhìn thấy một chữ ký có vẻ hợp lệ chưa đủ để chấp nhận chứng chỉ. Bên xác minh cần kiểm tra chữ ký của từng chứng chỉ trên đường dẫn, bảo đảm các chứng chỉ còn hiệu lực tại thời điểm đánh giá và sử dụng một nguồn thời gian đáng tin cậy. Một đồng hồ sai có thể khiến chứng chỉ hợp lệ bị từ chối hoặc chứng chỉ đã hết hạn được chấp nhận nhầm.

Đường dẫn chứng chỉ (certification path) liên kết chứng chỉ của chủ thể với một điểm neo tin cậy (trust anchor) thông qua một hoặc nhiều CA trung gian. Chữ ký trên mỗi chứng chỉ con được xác minh bằng khóa công khai của bên phát hành tương ứng. Thời hạn của các chứng chỉ trong đường dẫn cũng cần được kiểm tra theo thời điểm đánh giá. Các bước này phải được kết hợp với kiểm tra danh tính, mục đích sử dụng, ràng buộc CA, trạng thái thu hồi và chính sách thuật toán.

Bài học trình bày nguyên tắc kiểm tra chữ ký, thời hạn và đồng hồ trên đường dẫn X.509 ở mức PKI tổng quát, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Đường dẫn chứng chỉ và mục tiêu xác minh

Một chứng chỉ đầu cuối thường được phát hành bởi CA trung gian. CA trung gian có thể được một CA cấp cao hơn ký, tiếp tục cho đến khi đường dẫn kết thúc tại trust anchor mà bên xác minh đã chấp nhận.

Mô hình khái quát:

```
Chứng chỉ đầu cuối
       |
       | chữ ký được kiểm tra bằng khóa của
       v
CA trung gian
       |
       | chữ ký được kiểm tra bằng khóa của
       v
CA cấp cao hơn
       |
       v
Trust anchor đã được cấu hình
```

Trong mô hình đơn giản, đường dẫn có ba chứng chỉ: chứng chỉ đầu cuối, chứng chỉ CA trung gian và chứng chỉ CA gốc. Trong thực tế, một CA có thể có nhiều chứng chỉ, được ký chéo (cross-signed) hoặc có nhiều đường dẫn khả dĩ. Bộ xây dựng đường dẫn (path builder) tìm một đường dẫn phù hợp; bộ xác minh (path validator) đánh giá đường dẫn đó theo tiêu chuẩn và chính sách.

Việc xác minh đường dẫn nhằm trả lời các câu hỏi:

- Chứng chỉ có được ký bởi khóa công khai của bên phát hành tương ứng không?
- Khóa của bên phát hành có thuộc một CA được phép phát hành chứng chỉ con không?
- Mọi chứng chỉ cần kiểm tra có nằm trong thời hạn hiệu lực tại thời điểm đánh giá không?
- Thuật toán, tham số và kích thước khóa có được chính sách chấp nhận không?
- Đường dẫn có kết thúc tại trust anchor đã được tin cậy không?
- Các ràng buộc và mục đích sử dụng có được đáp ứng không?

Chữ ký hợp lệ và thời hạn hợp lệ là điều kiện quan trọng, nhưng không tự chứng minh toàn bộ đường dẫn đáng tin cậy. Một chứng chỉ có thể được ký đúng bởi một khóa không được tin cậy, hoặc còn hạn nhưng sai tên máy chủ hay sai mục đích.

## 2. Chữ ký nằm ở đâu trong chứng chỉ X.509?

Chứng chỉ X.509 có cấu trúc tổng quát gồm ba phần:

1. `tbsCertificate`: nội dung chứng chỉ cần được ký, gồm Subject, Issuer, Validity, SubjectPublicKeyInfo và các extension.
2. `signatureAlgorithm`: thuật toán và tham số dùng để tạo chữ ký của chứng chỉ.
3. `signatureValue`: giá trị chữ ký số trên nội dung `tbsCertificate`.

Chữ ký được tính trên biểu diễn DER của `tbsCertificate`. DER là cách mã hóa ASN.1 có tính xác định. Khi xác minh, bên nhận cần dùng đúng byte đã được ký theo quy tắc chuẩn; không được giải mã rồi tự sắp xếp trường hoặc thay đổi biểu diễn trước khi kiểm tra.

Bên xác minh cũng cần xem hai trường thuật toán:

- `signature` nằm trong `tbsCertificate`.
- `signatureAlgorithm` nằm ngoài `tbsCertificate`.

Hai trường này phải chứa cùng định danh thuật toán và tham số theo cấu trúc `AlgorithmIdentifier`. Nếu chúng không khớp hoặc tham số không phù hợp, chứng chỉ không nên được chấp nhận.

### Chữ ký chứng chỉ khác chữ ký trên tài liệu

Chữ ký trên chứng chỉ do CA tạo để bảo vệ nội dung chứng chỉ. Chữ ký trên tài liệu hoặc thông điệp do chủ thể tạo để bảo vệ dữ liệu của họ. Hai chữ ký có thể dùng các khóa và thuật toán khác nhau.

Ví dụ:

- CA ký chứng chỉ của máy chủ bằng khóa riêng CA.
- Máy chủ dùng khóa riêng của mình trong một giao thức xác thực.
- Người dùng có thể dùng một khóa khác để ký tài liệu.

Khi xác minh đường dẫn, ta kiểm tra chữ ký của CA trên chứng chỉ. Khi xác minh một tài liệu đã ký, ta kiểm tra chữ ký của người ký trên tài liệu và đồng thời xác minh chứng chỉ liên kết khóa công khai của người ký với danh tính phù hợp.

## 3. Xác minh chữ ký của từng chứng chỉ

Với mỗi chứng chỉ con trong đường dẫn, bên xác minh dùng khóa công khai của Issuer để kiểm tra chữ ký trên `tbsCertificate` của chứng chỉ đó. Khóa công khai Issuer thường nằm trong chứng chỉ CA phát hành chứng chỉ con.

Quy trình khái quát:

1. Xác định chứng chỉ con cần kiểm tra và chứng chỉ Issuer ứng viên.
2. Kiểm tra quan hệ phát hành theo Issuer/Subject và các định danh khóa liên quan nếu có.
3. Kiểm tra CA Issuer có được phép ký chứng chỉ con hay không.
4. Lấy khóa công khai từ SubjectPublicKeyInfo của chứng chỉ Issuer.
5. Đọc thuật toán và tham số chữ ký của chứng chỉ con.
6. Xác minh chữ ký trên đúng dữ liệu DER của `tbsCertificate`.
7. Tiếp tục kiểm tra chứng chỉ CA Issuer trên đường dẫn với khóa của CA cấp trên.

Issuer DN của chứng chỉ con thường tương ứng với Subject DN của chứng chỉ CA phát hành nó. Authority Key Identifier và Subject Key Identifier có thể hỗ trợ chọn đúng chứng chỉ Issuer khi tồn tại nhiều chứng chỉ có tên tương tự. Tuy nhiên, các tên và định danh này chỉ hỗ trợ xây dựng đường dẫn; chúng không thay thế phép xác minh chữ ký.

### Ví dụ một đường dẫn ba tầng

Giả sử có:

- Chứng chỉ `service.example.invalid` do `Intermediate CA A` phát hành.
- `Intermediate CA A` do `Root CA R` phát hành.
- `Root CA R` được cài đặt làm trust anchor.

Bên xác minh thực hiện:

| Chứng chỉ cần kiểm tra | Khóa công khai dùng để xác minh chữ ký |
|---|---|
| Chứng chỉ dịch vụ | Khóa công khai trong chứng chỉ Intermediate CA A |
| Chứng chỉ Intermediate CA A | Khóa công khai của Root CA R |
| Trust anchor Root CA R | Được lấy từ cấu hình tin cậy đã quản trị |

Chứng chỉ đầu cuối không tự xác minh bằng khóa của chính nó trong mô hình thông thường. Nó được xác minh bằng khóa của Issuer. Tương tự, chứng chỉ CA trung gian được xác minh bằng khóa của CA cấp trên.

### Trust anchor là đầu vào tin cậy

Trong xác minh đường dẫn theo mô hình PKI, trust anchor là đầu vào tin cậy đã được thiết lập từ trước. Nó không nhất thiết được xử lý như một chứng chỉ con trong đường dẫn. Nếu trust anchor được biểu diễn bằng chứng chỉ gốc tự ký, phép kiểm tra chữ ký tự ký có thể hữu ích để phát hiện hỏng dữ liệu, nhưng chữ ký tự ký không tạo ra niềm tin cho root.

Niềm tin vào trust anchor đến từ cách khóa công khai hoặc chứng chỉ gốc được xác minh và cài đặt vào cấu hình tin cậy. Chính sách có thể đặt thêm yêu cầu về thời hạn, thuật toán hoặc ràng buộc của trust anchor; cần tuân theo chính sách đó thay vì mặc định mọi quy tắc áp dụng giống hệt chứng chỉ con.

## 4. Kiểm tra CA có quyền ký chứng chỉ con

Một chữ ký toán học hợp lệ chưa đủ để chứng minh bên ký có quyền phát hành chứng chỉ. Chứng chỉ Issuer phải đáp ứng các ràng buộc CA và mục đích sử dụng.

Các trường và extension quan trọng gồm:

- **Basic Constraints:** xác định chứng chỉ có phải CA hay không thông qua `CA:TRUE` hoặc `CA:FALSE`; có thể có `pathLenConstraint` giới hạn số CA trung gian bên dưới.
- **Key Usage:** nếu extension này hiện diện, chứng chỉ CA dùng để ký chứng chỉ con phải có bit `keyCertSign` được bật theo hồ sơ áp dụng.
- **Name Constraints:** giới hạn không gian tên mà CA trung gian được phép cấp.
- **Certificate Policies:** có thể giới hạn chính sách chứng chỉ được chấp nhận.
- **Path length:** giới hạn độ sâu CA trung gian theo cấu hình và quy tắc xác minh.

Ví dụ, một chứng chỉ đầu cuối có thể được ký hợp lệ bằng khóa trong một chứng chỉ Issuer nhưng Issuer lại có `CA:FALSE`. Khi đó, đường dẫn không hợp lệ vì Issuer không được phép đóng vai trò CA theo Basic Constraints.

Bên xác minh cần áp dụng các ràng buộc trên toàn đường dẫn. Không được chỉ kiểm tra chữ ký của từng chứng chỉ rồi bỏ qua vai trò và quyền của CA.

## 5. Thuật toán và tham số chữ ký phải được chấp nhận

Chữ ký có thể xác minh thành công về mặt toán học nhưng vẫn không đáp ứng chính sách bảo mật. Ví dụ, thuật toán có thể đã bị loại bỏ, khóa quá ngắn hoặc tham số không còn an toàn.

Khi đánh giá chữ ký, cần kiểm tra:

- OID của thuật toán chữ ký.
- Tham số thuật toán và cách mã hóa tham số.
- Loại khóa công khai và kích thước khóa.
- Độ mạnh của hàm băm nếu thuật toán chữ ký sử dụng hàm băm.
- Đường cong hoặc tham số miền đối với hệ mật mã tương ứng.
- Các giới hạn theo tiêu chuẩn và chính sách của tổ chức.

RSA, ECDSA, EdDSA và các cơ chế chữ ký khác có quy tắc xác minh riêng. Không nên tự ghép hàm băm, padding hoặc tham số theo phỏng đoán. Cần sử dụng bộ xác minh tuân thủ tiêu chuẩn và danh sách thuật toán được tổ chức phê duyệt.

Chính sách thuật toán cần được cập nhật theo thời gian. Một chứng chỉ được cấp khi thuật toán còn được chấp nhận có thể không còn đáp ứng chính sách mới. Khi đó, tổ chức có thể cần cấp lại chứng chỉ bằng khóa hoặc thuật toán phù hợp.

Không nên nhầm việc chữ ký hợp lệ với việc thuật toán đủ mạnh. Hai bước này có quan hệ nhưng là hai quyết định khác nhau: phép xác minh chữ ký kiểm tra tính nhất quán mật mã; chính sách thuật toán đánh giá liệu cơ chế đó có còn được phép sử dụng hay không.

## 6. Trường Validity: notBefore và notAfter

Mỗi chứng chỉ X.509 có trường `Validity` gồm hai mốc thời gian:

- `notBefore`: thời điểm bắt đầu hiệu lực.
- `notAfter`: thời điểm kết thúc hiệu lực.

Theo cách kiểm tra thời hạn thông thường, chứng chỉ hợp lệ về thời gian tại thời điểm đánh giá `t` khi:

`notBefore <= t <= notAfter`

Thời điểm đánh giá phải nằm trong khoảng hiệu lực. Nếu thời điểm đánh giá sớm hơn `notBefore`, chứng chỉ chưa có hiệu lực. Nếu thời điểm đánh giá muộn hơn `notAfter`, chứng chỉ đã hết hạn.

Ví dụ:

```
Validity:
    Not Before: 2026-04-01 00:00:00 UTC
    Not After : 2027-04-01 00:00:00 UTC
```

Nếu thời điểm đánh giá là 2026-06-15 UTC, chứng chỉ nằm trong khoảng thời hạn. Nếu đồng hồ hệ thống cho rằng thời điểm hiện tại là 2026-03-31 UTC, nó có thể từ chối chứng chỉ vì cho rằng chứng chỉ chưa có hiệu lực. Nếu đồng hồ chạy chậm và hiển thị 2027-03-30 trong khi thời gian thực đã vượt `notAfter`, hệ thống có thể chấp nhận nhầm chứng chỉ đã hết hạn.

Các mốc thời gian được mã hóa theo kiểu thời gian ASN.1 thích hợp, thường là UTCTime hoặc GeneralizedTime. Công cụ có thể hiển thị thành ngày giờ dễ đọc; bên xác minh phải phân tích đúng giá trị và múi giờ theo tiêu chuẩn.

## 7. Kiểm tra thời hạn trên toàn đường dẫn

Không chỉ chứng chỉ đầu cuối cần còn hạn. Các chứng chỉ CA trung gian trên đường dẫn cũng phải đáp ứng kiểm tra thời hạn tại thời điểm đánh giá theo quy tắc xác minh.

Ví dụ:

| Thành phần | Thời hạn | Kết quả tại thời điểm đánh giá |
|---|---|---|
| Chứng chỉ dịch vụ | Còn hạn | Đạt điều kiện thời gian |
| Intermediate CA A | Đã hết hạn | Không đạt |
| Root CA R | Trust anchor được cấu hình | Đánh giá theo chính sách trust anchor |

Trong ví dụ này, chứng chỉ dịch vụ còn hạn nhưng chứng chỉ CA trung gian đã hết hạn. Đường dẫn không thể được chấp nhận theo kiểm tra thời hạn thông thường chỉ vì chứng chỉ đầu cuối còn hạn.

Trust anchor là trường hợp đặc biệt vì nó là đầu vào tin cậy, không nhất thiết là một chứng chỉ con được xử lý trong đường dẫn. Nếu trust anchor được biểu diễn bằng chứng chỉ, chính sách của hệ thống có thể quy định rõ có kiểm tra thời hạn chứng chỉ gốc hay không và áp dụng ràng buộc nào. Không nên tự động bỏ qua hoặc tự động áp dụng cùng quy tắc cho root mà không xem xét mô hình tin cậy.

### Kiểm tra từng chứng chỉ theo cùng thời điểm đánh giá

Khi đánh giá một đường dẫn cho kết nối hiện tại, các chứng chỉ trong đường dẫn cần được kiểm tra với cùng một thời điểm đánh giá đáng tin cậy. Không nên vô tình dùng thời điểm khác nhau cho từng chứng chỉ do đồng hồ thay đổi hoặc do một thành phần tự lấy thời gian riêng.

Với xác minh lịch sử, thời điểm đánh giá có thể là một thời điểm quá khứ được xác lập bởi bằng chứng tin cậy và chính sách lưu trữ. Đây là trường hợp khác với việc xác minh một kết nối mới tại thời điểm hiện tại.

## 8. Đồng hồ hệ thống ảnh hưởng đến xác minh như thế nào?

Chứng chỉ sử dụng thời gian tuyệt đối, thường được biểu diễn theo UTC. Bộ xác minh so sánh các mốc `notBefore` và `notAfter` với thời điểm mà hệ thống tin là hiện tại.

Nếu đồng hồ không chính xác, kết quả xác minh có thể sai:

- **Đồng hồ chạy nhanh:** chứng chỉ còn hạn có thể bị coi là hết hạn.
- **Đồng hồ chạy chậm:** chứng chỉ đã hết hạn có thể bị coi là còn hạn; chứng chỉ chưa có hiệu lực có thể bị chấp nhận sớm.
- **Đồng hồ bị lùi:** hệ thống có thể quay lại chấp nhận chứng chỉ hoặc token đã hết hạn theo thời gian thực.
- **Đồng hồ nhảy đột ngột:** các phiên, lịch gia hạn và kiểm tra trạng thái có thể cho kết quả không nhất quán.
- **Sai múi giờ hoặc diễn giải thời gian:** một giá trị UTC có thể bị hiểu nhầm thành giờ địa phương, dẫn đến lệch nhiều giờ.

Vì vậy, đồng hồ là một thành phần của cơ sở bảo mật. Nó ảnh hưởng tới xác minh chứng chỉ, token, dấu thời gian, nhật ký, phát hiện sự cố và nhiều chính sách hết hạn khác.

### UTC và múi giờ

Các mốc thời gian trong chứng chỉ được diễn giải theo quy tắc mã hóa chuẩn, thường quy về UTC. Máy chủ có thể hiển thị giờ địa phương cho người vận hành, nhưng phép so sánh cần dùng giá trị thời gian đã được chuẩn hóa đúng.

Không được cộng hoặc trừ múi giờ thủ công nếu thư viện và bộ phân tích đã xử lý UTC đúng. Cần phân biệt lỗi đồng hồ (clock offset) với cách hiển thị múi giờ.

## 9. Đồng bộ thời gian và bảo vệ nguồn thời gian

Hệ thống cần nguồn thời gian có độ tin cậy và cơ chế giám sát sai lệch. Tùy môi trường, có thể sử dụng hạ tầng đồng bộ thời gian của tổ chức hoặc dịch vụ thời gian được quản lý. Điều quan trọng là nguồn thời gian, đường truyền, cấu hình và quyền thay đổi phải được kiểm soát.

Các nguyên tắc vận hành:

- Đồng bộ thời gian từ nguồn được tổ chức phê duyệt.
- Có nhiều nguồn tham chiếu phù hợp để phát hiện một nguồn bị sai hoặc không khả dụng.
- Giám sát độ lệch đồng hồ (clock offset) và cảnh báo khi vượt ngưỡng.
- Bảo vệ cấu hình đồng bộ thời gian và quyền quản trị máy chủ thời gian.
- Dùng cơ chế xác thực hoặc bảo vệ phù hợp cho giao thức đồng bộ nếu môi trường hỗ trợ.
- Ghi nhận sự kiện đồng hồ bị điều chỉnh, nhảy lùi hoặc mất đồng bộ.
- Kiểm tra đồng hồ sau khi khôi phục máy, di chuyển thiết bị hoặc thay đổi cấu hình ảo hóa.
- Đảm bảo các hệ thống ghi log, CA, OCSP responder và bên xác minh có thời gian nhất quán.

Một hệ thống có thể đồng bộ với nguồn thời gian nhưng vẫn sai nếu chính nguồn đó sai hoặc bị thao túng. Vì vậy, cần giám sát chéo, giới hạn quyền và quy trình xử lý khi phát hiện nguồn thời gian không đáng tin cậy.

### NTP và các cơ chế đồng bộ

NTP là giao thức phổ biến để đồng bộ đồng hồ qua mạng. Trong môi trường có yêu cầu bảo mật cao, cần xem xét cách xác thực hoặc bảo vệ nguồn thời gian, chẳng hạn cơ chế Network Time Security (NTS) khi phù hợp. Việc chỉ cấu hình địa chỉ một máy chủ thời gian không tự bảo đảm nguồn thời gian đó đáng tin cậy.

Không phải mọi hệ thống đều cần cùng một độ chính xác thời gian. Mức yêu cầu phụ thuộc vào độ dài chứng chỉ, thời hạn token, yêu cầu dấu thời gian và rủi ro của dịch vụ. Tuy nhiên, mọi hệ thống xác minh đều cần biết sai lệch đồng hồ hiện tại và có chính sách xử lý rõ ràng.

## 10. Clock skew và chính sách dung sai

Clock skew là độ lệch giữa đồng hồ của hệ thống và thời gian tham chiếu đáng tin cậy. Một số giao thức hoặc ứng dụng có thể cho phép dung sai nhỏ để xử lý sai lệch vận hành, nhưng không nên tự ý mở rộng thời hạn chứng chỉ.

Ví dụ, nếu chứng chỉ có `notBefore` lúc 10:00 UTC nhưng máy khách hiển thị 09:59 UTC, kết nối có thể thất bại vì máy khách cho rằng chứng chỉ chưa có hiệu lực. Nếu hệ thống có chính sách dung sai, phạm vi và lý do phải được xác định rõ.

Khi thiết kế dung sai, cần xem xét:

- Sai lệch đồng hồ thực tế của các hệ thống.
- Độ chính xác của nguồn thời gian.
- Thời lượng chứng chỉ và mức độ nhạy cảm của dịch vụ.
- Hành vi của các bộ xác minh và giao thức liên quan.
- Khả năng tạo cửa sổ chấp nhận chứng chỉ trước hoặc sau thời hạn.
- Yêu cầu tuân thủ và chính sách của tổ chức.

Dung sai không nên được dùng để che giấu lỗi đồng hồ kéo dài. Nếu phải chấp nhận một chứng chỉ chưa có hiệu lực hoặc đã hết hạn vì đồng hồ sai, cần xử lý nguyên nhân thời gian thay vì mở rộng khoảng hợp lệ vô hạn.

### Không áp dụng một con số dung sai cho mọi hệ thống

Không có một giá trị clock skew phổ quát phù hợp cho tất cả chứng chỉ và mọi giao thức. Mỗi chính sách cần xác định rõ dung sai có được phép hay không, áp dụng cho bước nào, giới hạn bao nhiêu và được ghi nhận ra sao. Nếu tiêu chuẩn hoặc hồ sơ xác minh yêu cầu từ chối khi ngoài thời hạn, bộ xác minh phải tuân thủ yêu cầu đó.

## 11. Xác minh tại thời điểm hiện tại và xác minh lịch sử

Với kết nối mới, thời điểm đánh giá thường là thời điểm hiện tại của hệ thống xác minh. Tuy nhiên, với tài liệu hoặc phần mềm đã ký trong quá khứ, câu hỏi có thể là: chữ ký có được tạo khi chứng chỉ còn hiệu lực hay không?

Cần phân biệt:

- **Thời điểm xác minh hiện tại:** thời gian hiện tại được dùng khi đánh giá chứng chỉ cho một kết nối hoặc giao dịch mới.
- **Thời điểm ký được khai báo:** thông tin thời gian do bên ký ghi trong dữ liệu hoặc thuộc tính chữ ký; tự nó không chứng minh thời điểm đó là đúng.
- **Dấu thời gian tin cậy:** bằng chứng được một Time-Stamping Authority (TSA) ký, ràng buộc dấu thời gian với dữ liệu hoặc chữ ký theo một giao thức chuẩn.
- **Thời điểm đánh giá lịch sử:** thời điểm được chọn theo chính sách khi xác minh chữ ký cũ, dựa trên bằng chứng tin cậy có sẵn.

Một trường `signingTime` do người ký tự khai không tương đương dấu thời gian tin cậy. Người ký có thể ghi một thời điểm bất kỳ. Nếu cần chứng minh dữ liệu đã tồn tại tại một thời điểm, hệ thống cần dấu thời gian từ TSA hoặc bằng chứng độc lập được chấp nhận.

### Ví dụ xác minh tài liệu đã ký

Một tài liệu được ký vào tháng 5, khi chứng chỉ người ký còn hiệu lực. Đến tháng 8, chứng chỉ hết hạn. Nếu tài liệu có dấu thời gian tin cậy chứng minh chữ ký đã tồn tại trong tháng 5 và chính sách cho phép xác minh lịch sử, việc chứng chỉ hết hạn ở tháng 8 không tự động làm chữ ký lịch sử mất giá trị.

Tuy nhiên, cần đánh giá thêm trạng thái thu hồi và thời điểm thu hồi, chuỗi chứng thực, thuật toán, dấu thời gian và bằng chứng được lưu tại thời điểm liên quan. Nếu không có bằng chứng đáng tin cậy về thời điểm ký, chỉ dựa vào ngày giờ do người ký ghi không đủ để kết luận chữ ký được tạo khi chứng chỉ còn hạn.

## 12. Thời hạn của chứng chỉ Issuer và chuỗi CA

Một chứng chỉ đầu cuối có thể còn hiệu lực trong khi chứng chỉ CA trung gian đã hết hạn. Khi đó, đường dẫn có thể không còn hợp lệ tại thời điểm hiện tại. Tương tự, CA trung gian còn hạn nhưng chứng chỉ của CA cấp cao hơn trong đường dẫn không đáp ứng thời hạn hoặc chính sách thì đường dẫn cũng có thể bị từ chối.

Ví dụ:

- Chứng chỉ dịch vụ: 01/06/2026 đến 01/06/2027.
- Intermediate CA: 01/01/2025 đến 01/01/2026.
- Thời điểm xác minh: 01/09/2026.

Chứng chỉ dịch vụ còn hạn, nhưng Intermediate CA đã hết hạn trước thời điểm xác minh. Đường dẫn không đáp ứng kiểm tra thời hạn của chứng chỉ trung gian theo chính sách thông thường.

Khi cấp chứng chỉ, CA cần bảo đảm thời hạn chứng chỉ con không vượt quá giới hạn được phép theo chính sách và thời hạn của CA cấp phát. Tuy nhiên, việc chứng chỉ con có `notAfter` sớm hơn chứng chỉ CA không thay thế kiểm tra thời hạn tại bên xác minh.

Đối với trust anchor, chính sách tin cậy có thể quy định thời hạn và các ràng buộc riêng. Cần phân biệt chứng chỉ gốc được lưu trong trust store với chứng chỉ CA trung gian được xác minh như một phần của đường dẫn.

## 13. Thu hồi khác với thời hạn và chữ ký

Ba phép kiểm tra sau trả lời ba câu hỏi khác nhau:

| Kiểm tra | Câu hỏi | Ví dụ kết quả thất bại |
|---|---|---|
| Chữ ký | Nội dung chứng chỉ có được ký bằng khóa của Issuer tương ứng không? | Chữ ký sai hoặc dữ liệu bị sửa |
| Thời hạn | Chứng chỉ có nằm trong khoảng notBefore–notAfter tại thời điểm đánh giá không? | Chưa có hiệu lực hoặc đã hết hạn |
| Thu hồi | CA có đánh dấu chứng chỉ không còn được chấp nhận không? | Có trong CRL hoặc OCSP trả revoked |

Một chứng chỉ có chữ ký hợp lệ và còn hạn vẫn có thể bị thu hồi. Một chứng chỉ chưa bị thu hồi nhưng đã hết hạn vẫn phải bị từ chối theo kiểm tra thời hạn. Một chứng chỉ còn hạn và chưa bị thu hồi nhưng chữ ký không hợp lệ cũng không thể được chấp nhận.

Trạng thái thu hồi thường được kiểm tra qua CRL, OCSP hoặc cơ chế được chính sách quy định. Độ mới của thông tin thu hồi cũng phụ thuộc thời gian. Bên xác minh không nên coi việc không truy cập được dịch vụ thu hồi là bằng chứng chứng chỉ chưa bị thu hồi.

## 14. Lỗi đồng hồ thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Chứng chỉ báo chưa có hiệu lực ngay sau khi cấp | Đồng hồ bên xác minh chạy chậm hoặc notBefore được đặt trong tương lai | Kiểm tra UTC, nguồn thời gian và thời điểm cấp |
| Chứng chỉ báo hết hạn sớm | Đồng hồ chạy nhanh hoặc thời hạn được cấu hình sai | Đối chiếu nguồn thời gian và giá trị notAfter |
| Một số máy xác minh thành công, máy khác thất bại | Đồng hồ giữa các máy lệch nhau hoặc chính sách dung sai khác nhau | Đồng bộ và giám sát thời gian trên toàn hệ thống |
| Nhật ký có sự kiện theo thứ tự bất thường | Đồng hồ nhảy hoặc các máy không đồng bộ | Dùng nguồn thời gian thống nhất và ghi nhận điều chỉnh |
| Token hoặc phiên hết hạn không nhất quán | Các dịch vụ dùng thời gian khác nhau | Kiểm tra đồng hồ, cache và cách tính thời hạn |
| Chứng chỉ lịch sử bị từ chối dù chữ ký tạo trước ngày hết hạn | Thiếu dấu thời gian tin cậy hoặc chính sách chỉ đánh giá hiện tại | Xác định loại xác minh cần thực hiện và lưu bằng chứng phù hợp |

Không nên sửa ngày giờ của một máy riêng lẻ để làm cho chứng chỉ “chạy được” nếu chưa xác định nguyên nhân. Thay đổi đồng hồ có thể ảnh hưởng đến xác thực, nhật ký, giao dịch, token và các hệ thống phụ thuộc.

## 15. Quy trình xác minh chữ ký và thời hạn trên đường dẫn

Một quy trình đánh giá đường dẫn có thể được tổ chức theo các bước:

1. **Nhận đầu vào:** chứng chỉ đầu cuối, các chứng chỉ CA trung gian cần thiết và trust anchor từ nguồn cấu hình tin cậy.
2. **Xây dựng đường dẫn ứng viên:** xác định Issuer tương ứng cho từng chứng chỉ, sử dụng tên và định danh khóa để hỗ trợ chọn CA.
3. **Xác minh chữ ký từng chứng chỉ con:** dùng khóa công khai của Issuer để kiểm tra chữ ký trên DER `tbsCertificate`.
4. **Kiểm tra thuật toán và tham số:** từ chối thuật toán, khóa hoặc tham số không đáp ứng chính sách.
5. **Kiểm tra quyền CA:** xác nhận Basic Constraints, Key Usage, Name Constraints và giới hạn đường dẫn.
6. **Kiểm tra thời hạn:** so sánh notBefore/notAfter của từng chứng chỉ cần đánh giá với cùng thời điểm đáng tin cậy.
7. **Kiểm tra trạng thái thu hồi:** áp dụng CRL, OCSP hoặc cơ chế trạng thái được yêu cầu.
8. **Kiểm tra mục đích và danh tính:** xác nhận EKU, Key Usage, SAN hoặc định danh tham chiếu phù hợp với giao dịch.
9. **Đánh giá trust anchor:** bảo đảm đường dẫn kết thúc tại điểm neo tin cậy được chấp nhận và đáp ứng các ràng buộc cấu hình.
10. **Đưa ra kết quả:** chấp nhận, từ chối hoặc trả về trạng thái chưa xác định theo chính sách; ghi nhận lý do.

Các bộ xác minh chuẩn thường thực hiện nhiều kiểm tra này như một phần của thuật toán path validation. Danh sách trên giúp người vận hành hiểu những điều kiện cần có; không nên tự thay thế bộ xác minh tiêu chuẩn bằng một tập phép kiểm tra thủ công thiếu ràng buộc.

### Sơ đồ xử lý khái quát

```mermaid
flowchart TD
    A[Nhận chứng chỉ và trust anchor] --> B[Xây dựng đường dẫn ứng viên]
    B --> C[Xác minh chữ ký từng chứng chỉ con]
    C --> D{Chữ ký và thuật toán hợp lệ?}
    D -- Không --> X[Từ chối đường dẫn]
    D -- Có --> E[Kiểm tra quyền CA và ràng buộc]
    E --> F{Ràng buộc đạt?}
    F -- Không --> X
    F -- Có --> G[Đọc thời điểm đánh giá đáng tin cậy]
    G --> H[Kiểm tra notBefore và notAfter]
    H --> I{Tất cả chứng chỉ cần kiểm tra còn hạn?}
    I -- Không --> X
    I -- Có --> J[Kiểm tra thu hồi và mục đích]
    J --> K{Đạt chính sách và trust anchor?}
    K -- Không --> X
    K -- Có --> L[Chấp nhận đường dẫn]
```

Sơ đồ mô tả logic khái quát. Một triển khai thực tế có thể xây dựng đường dẫn và đánh giá một số điều kiện theo thứ tự nội bộ khác, nhưng kết quả cuối phải đáp ứng các yêu cầu của tiêu chuẩn và chính sách.

## 16. Xử lý lỗi và kết quả không xác định

Không phải mọi lỗi xác minh đều có cùng nguyên nhân hoặc cách xử lý. Cần phân loại để tránh bỏ qua lỗi bảo mật hoặc làm gián đoạn không cần thiết.

| Kết quả | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Chữ ký không hợp lệ | Dữ liệu có thể bị sửa hoặc khóa xác minh không đúng | Từ chối; kiểm tra nguồn và đường dẫn |
| Không tìm thấy Issuer | Thiếu chứng chỉ trung gian hoặc đường dẫn ứng viên | Lấy chứng chỉ từ nguồn tin cậy hoặc kiểm tra cấu hình |
| Chứng chỉ chưa có hiệu lực | Thời điểm đánh giá trước notBefore | Kiểm tra đồng hồ và thời điểm cấp; không tự bỏ qua |
| Chứng chỉ hết hạn | Thời điểm đánh giá sau notAfter | Cấp mới hoặc dùng quy trình xác minh lịch sử nếu phù hợp |
| Thuật toán không được phép | Chữ ký có thể đúng nhưng không đáp ứng chính sách | Cấp lại bằng thuật toán được chấp nhận |
| CA không được phép ký | Basic Constraints hoặc Key Usage không đáp ứng | Từ chối đường dẫn |
| Không xác định trạng thái thu hồi | Không đủ thông tin từ CRL/OCSP | Xử lý theo hard-fail/soft-fail được phê duyệt |
| Đồng hồ không đáng tin cậy | Không thể xác định chắc chắn thời điểm đánh giá | Khôi phục nguồn thời gian trước khi đưa ra quyết định nhạy cảm |

Không nên biến mọi lỗi thành một thông báo chung “certificate invalid” trong log vận hành. Có thể trả thông báo bên ngoài ở mức an toàn, nhưng nhật ký nội bộ cần ghi mã lỗi và ngữ cảnh đủ để điều tra mà không làm lộ bí mật.

## 17. Kiểm thử chữ ký, thời hạn và đồng hồ

Kiểm thử cần xác nhận bộ xác minh từ chối đúng các đường dẫn sai và chấp nhận đường dẫn hợp lệ trong điều kiện thời gian được kiểm soát.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Chứng chỉ con được ký bởi khóa Issuer hợp lệ | Chữ ký vượt qua bước xác minh |
| Một byte trong dữ liệu được ký bị thay đổi | Chữ ký không còn hợp lệ |
| Chứng chỉ con dùng khóa không tương ứng với Issuer | Từ chối đường dẫn |
| Chứng chỉ CA trung gian có chữ ký sai | Từ chối đường dẫn |
| Thuật toán chữ ký bị chính sách cấm | Từ chối dù phép toán có thể xác minh |
| Chứng chỉ chưa tới notBefore | Từ chối theo kiểm tra thời hạn |
| Thời điểm đánh giá đúng notBefore | Đạt điều kiện thời gian theo quy tắc biên áp dụng |
| Chứng chỉ đúng tại notAfter | Đạt điều kiện thời gian theo quy tắc biên áp dụng |
| Thời điểm đánh giá sau notAfter | Từ chối vì hết hạn |
| Chứng chỉ đầu cuối còn hạn nhưng CA trung gian hết hạn | Từ chối đường dẫn theo kiểm tra thời hạn |
| Đồng hồ chạy chậm | Phát hiện sai lệch; không tự nới thời hạn ngoài chính sách |
| Đồng hồ chạy nhanh | Phát hiện sai lệch; không từ chối nhầm mà không điều tra |
| Đồng hồ bị lùi đột ngột | Ghi nhận và xử lý theo chính sách thời gian |
| OCSP/CRL không khả dụng | Áp dụng chính sách trạng thái không xác định |
| Chứng chỉ lịch sử có dấu thời gian tin cậy | Đánh giá theo chính sách xác minh lịch sử |

Nên có bộ dữ liệu kiểm thử với chứng chỉ hợp lệ, chứng chỉ bị sửa, chứng chỉ hết hạn, chứng chỉ chưa có hiệu lực và đường dẫn thiếu CA trung gian. Đồng hồ trong môi trường kiểm thử cần có thể điều khiển hoặc mô phỏng để kiểm tra các mốc biên mà không thay đổi thời gian của hệ thống sản xuất.

### Kiểm thử đồng hồ cần có giám sát

Ngoài kiểm thử chức năng, hãy xác nhận:

- Đồng hồ có đồng bộ với nguồn thời gian được phê duyệt không?
- Sai lệch được đo và cảnh báo thế nào?
- Hệ thống xử lý khi mất nguồn thời gian ra sao?
- Sự kiện điều chỉnh đồng hồ có được ghi nhận không?
- Các dịch vụ phụ thuộc có dùng cùng cơ sở thời gian không?
- Sau khi khôi phục đồng bộ, kết quả xác minh có trở lại nhất quán không?

## 18. Ví dụ phân tích một đường dẫn

Giả sử một dịch vụ có chứng chỉ đầu cuối với các thông tin:

```
Subject: service.example.invalid
Issuer: Intermediate CA A
Validity:
    Not Before: 2026-05-01 00:00:00 UTC
    Not After : 2027-05-01 00:00:00 UTC
Signature Algorithm: Algorithm A
```

Chứng chỉ Intermediate CA A có:

```
Subject: Intermediate CA A
Issuer: Root CA R
Validity:
    Not Before: 2025-01-01 00:00:00 UTC
    Not After : 2027-01-01 00:00:00 UTC
Basic Constraints: CA:TRUE
Key Usage: keyCertSign
```

Root CA R đã được quản trị viên xác minh và cài làm trust anchor theo chính sách. Thời điểm đáng tin cậy của bên xác minh là 2026-10-01 UTC.

Phân tích:

1. Chứng chỉ dịch vụ nằm trong thời hạn tại 2026-10-01.
2. Intermediate CA A cũng nằm trong thời hạn tại thời điểm đó.
3. Chữ ký chứng chỉ dịch vụ phải xác minh bằng khóa công khai của Intermediate CA A.
4. Chữ ký chứng chỉ Intermediate CA A phải xác minh bằng khóa công khai của Root CA R.
5. Intermediate CA A có Basic Constraints và Key Usage phù hợp với vai trò CA theo ví dụ.
6. Thuật toán và tham số chữ ký của cả hai chứng chỉ phải được chính sách chấp nhận.
7. Bên xác minh vẫn cần kiểm tra thu hồi, SAN/định danh dịch vụ, EKU và các ràng buộc khác.

Nếu đồng hồ của máy xác minh chạy nhanh đến 2027-06-01 UTC, chứng chỉ dịch vụ có thể bị báo hết hạn dù thời điểm thực tế vẫn là 2026-10-01. Nếu đồng hồ chạy chậm đến 2026-04-01 UTC, chứng chỉ dịch vụ có thể bị báo chưa có hiệu lực. Cả hai kết quả đều xuất phát từ cơ sở thời gian không chính xác, không phải từ việc chữ ký chứng chỉ thay đổi.

Nếu Intermediate CA A hết hạn vào 2026-01-01, đường dẫn sẽ không đạt kiểm tra thời hạn tại 2026-10-01 dù chứng chỉ dịch vụ còn hạn. Điều này cho thấy cần kiểm tra mọi chứng chỉ cần đánh giá trên đường dẫn, không chỉ chứng chỉ đầu cuối.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Chữ ký chứng chỉ hợp lệ nghĩa là chứng chỉ đáng tin | Cần xác minh khóa Issuer và đường dẫn đến trust anchor |
| Chỉ cần kiểm tra chữ ký chứng chỉ đầu cuối | Phải kiểm tra chữ ký của các chứng chỉ con trên đường dẫn |
| Issuer DN khớp Subject DN là đủ | Cần xác minh chữ ký và các định danh khóa, ràng buộc |
| Chứng chỉ đầu cuối còn hạn thì đường dẫn còn hạn | CA trung gian cũng phải đáp ứng kiểm tra thời hạn |
| Chữ ký root tự xác minh tạo ra trust anchor | Trust anchor phải được thiết lập qua quy trình tin cậy |
| Đồng hồ địa phương hiển thị đúng là đủ | Cần thời gian UTC và nguồn thời gian được bảo vệ, giám sát |
| Cộng thêm vài phút để tránh lỗi notBefore | Dung sai phải được chính sách và hồ sơ xác minh cho phép |
| signingTime do người ký ghi là bằng chứng thời gian | Cần dấu thời gian tin cậy hoặc bằng chứng độc lập |
| Chứng chỉ hết hạn luôn làm chữ ký tài liệu cũ mất giá trị | Xác minh lịch sử có thể dùng dấu thời gian và chính sách riêng |
| Chữ ký hợp lệ nghĩa là thuật toán còn an toàn | Cần kiểm tra thuật toán và tham số theo chính sách |
| CRL/OCSP không truy cập được nghĩa là chưa bị thu hồi | Đây là trạng thái không xác định, cần xử lý theo chính sách |

## 20. Checklist vận hành

Trước khi chấp nhận một đường dẫn chứng chỉ, hãy kiểm tra:

- Đường dẫn có kết thúc tại trust anchor được cấu hình và chấp nhận không?
- Mỗi chứng chỉ con có được xác minh chữ ký bằng khóa Issuer phù hợp không?
- Dữ liệu DER được xác minh có đúng là nội dung đã ký không?
- Hai trường thuật toán chữ ký có nhất quán không?
- Thuật toán, tham số và kích thước khóa có đáp ứng chính sách không?
- CA Issuer có Basic Constraints và Key Usage phù hợp không?
- Name Constraints và giới hạn đường dẫn có được thực thi không?
- notBefore và notAfter của từng chứng chỉ cần đánh giá có bao phủ thời điểm đánh giá không?
- Trust anchor có chính sách thời hạn hoặc ràng buộc riêng không?
- Đồng hồ có đồng bộ với nguồn thời gian đáng tin cậy không?
- Sai lệch đồng hồ có được giám sát và cảnh báo không?
- Có chính sách rõ ràng cho clock skew và trạng thái thời gian không xác định không?
- CRL/OCSP có mới và hợp lệ theo chính sách không?
- Danh tính, SAN, EKU và mục đích sử dụng có khớp giao dịch không?
- Với chữ ký lịch sử, có dấu thời gian tin cậy và bằng chứng cần thiết không?
- Kết quả xác minh và lý do từ chối có được ghi nhận phù hợp không?

## 21. Tình huống luyện tập

**Tình huống 1: Chữ ký chứng chỉ đầu cuối hợp lệ nhưng chữ ký CA trung gian sai**

Chứng chỉ máy chủ có chữ ký hợp lệ theo khóa công khai được ghi trong chứng chỉ CA trung gian. Tuy nhiên, chữ ký trên chứng chỉ CA trung gian không xác minh được bằng khóa của CA cấp trên. Có thể chấp nhận đường dẫn không?

Không. Khóa của CA trung gian chưa được xác thực qua đường dẫn. Chữ ký hợp lệ trên chứng chỉ đầu cuối không tạo ra niềm tin cho CA trung gian nếu chứng chỉ CA đó không được xác minh.

**Tình huống 2: Chứng chỉ đầu cuối còn hạn nhưng CA trung gian hết hạn**

Máy chủ có chứng chỉ còn hạn, nhưng chứng chỉ CA trung gian đã hết hạn tại thời điểm xác minh. Có thể chấp nhận vì chứng chỉ máy chủ vẫn còn hạn không?

Không theo kiểm tra thời hạn thông thường của đường dẫn. Chứng chỉ CA trung gian cũng phải đáp ứng điều kiện thời hạn tại thời điểm đánh giá, theo chính sách áp dụng.

**Tình huống 3: Máy khách chạy đồng hồ chậm**

Chứng chỉ được cấp với notBefore là 12:00 UTC. Máy khách hiển thị 11:55 UTC trong khi thời gian thực là 12:05 UTC. Kết nối bị từ chối vì chứng chỉ chưa có hiệu lực. Cần xử lý thế nào?

Kiểm tra nguồn thời gian và độ lệch đồng hồ trước. Không tự thay đổi notBefore hoặc tắt kiểm tra thời hạn. Nếu có chính sách dung sai được phê duyệt, áp dụng đúng phạm vi; nếu không, khôi phục đồng hồ đáng tin cậy rồi xác minh lại.

**Tình huống 4: Đồng hồ chạy chậm làm chấp nhận chứng chỉ đã hết hạn**

Thời gian thực đã vượt notAfter nhưng đồng hồ máy xác minh vẫn hiển thị trước notAfter. Hệ thống chấp nhận chứng chỉ. Đây có phải lỗi chữ ký không?

Không. Chữ ký có thể hoàn toàn hợp lệ; lỗi nằm ở cơ sở thời gian. Cần khắc phục đồng hồ, xác định các quyết định đã bị ảnh hưởng và đánh giá lại các phiên hoặc giao dịch được chấp nhận trong khoảng thời gian sai lệch.

**Tình huống 5: Tài liệu có signingTime trước ngày hết hạn**

Một tài liệu được ký bằng chứng chỉ hiện đã hết hạn. Tài liệu có trường signingTime do người ký tự khai, ghi ngày ký trước khi chứng chỉ hết hạn. Có đủ bằng chứng để xác minh lịch sử không?

Chưa đủ. signingTime tự khai không chứng minh thời điểm ký. Cần dấu thời gian tin cậy hoặc bằng chứng độc lập được chính sách chấp nhận, cùng thông tin chứng chỉ và trạng thái liên quan tại thời điểm đó.

**Tình huống 6: Chữ ký xác minh được nhưng thuật toán bị loại khỏi chính sách**

Chứng chỉ có chữ ký xác minh thành công về mặt toán học nhưng thuật toán đã bị tổ chức loại bỏ. Có thể chấp nhận không?

Không. Phép xác minh chữ ký và quyết định chấp nhận thuật toán là hai bước riêng. Nếu thuật toán không đáp ứng chính sách, đường dẫn phải bị từ chối hoặc được xử lý theo quy trình chuyển đổi được phê duyệt.

## 22. Quy trình ra quyết định

Khi đánh giá chữ ký, thời hạn và đồng hồ trên đường dẫn chứng chỉ, hãy thực hiện:

1. **Xác định trust anchor:** lấy điểm neo từ cấu hình hoặc quy trình tin cậy đã được phê duyệt.
2. **Xây dựng đường dẫn:** xác định các chứng chỉ Issuer phù hợp cho chứng chỉ đầu cuối và CA trung gian.
3. **Xác minh chữ ký:** kiểm tra chữ ký trên từng chứng chỉ con bằng khóa công khai của Issuer tương ứng.
4. **Kiểm tra quyền CA:** đánh giá Basic Constraints, Key Usage, Name Constraints và giới hạn đường dẫn.
5. **Đánh giá thuật toán:** kiểm tra OID, tham số, loại khóa và chính sách mật mã.
6. **Lấy thời điểm đáng tin cậy:** sử dụng đồng hồ đã đồng bộ và được giám sát.
7. **Kiểm tra thời hạn:** so sánh notBefore/notAfter trên toàn đường dẫn với cùng thời điểm đánh giá, theo quy tắc trust anchor.
8. **Kiểm tra trạng thái và mục đích:** xác minh thu hồi, SAN, EKU và chính sách sử dụng.
9. **Xử lý ngoại lệ:** phân biệt chữ ký sai, hết hạn, chưa có hiệu lực, trạng thái thu hồi không xác định và lỗi đồng hồ.
10. **Ghi nhận kết quả:** lưu đường dẫn được chọn, thời điểm đánh giá, kết quả kiểm tra và lý do chấp nhận hoặc từ chối.

Chữ ký xác minh đúng cho biết nội dung chứng chỉ phù hợp với khóa của Issuer; thời hạn cho biết chứng chỉ có được phép sử dụng tại thời điểm đánh giá hay không; đồng hồ đáng tin cậy giúp phép so sánh thời gian có ý nghĩa. Khi kết hợp các kiểm tra này với trust anchor, ràng buộc CA, trạng thái thu hồi, danh tính và chính sách thuật toán, bên xác minh mới có cơ sở đánh giá đường dẫn chứng chỉ một cách nhất quán.
