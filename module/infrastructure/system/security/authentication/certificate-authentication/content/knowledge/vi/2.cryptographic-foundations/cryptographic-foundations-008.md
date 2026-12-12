# Phân biệt CA ký chứng chỉ với bên xác minh quyền dùng khóa riêng

Trong xác thực bằng chứng chỉ số, có hai thao tác mật mã dễ bị nhầm lẫn: **CA ký chứng chỉ** và **bên kết nối chứng minh mình kiểm soát khóa riêng tương ứng**. Hai thao tác này phục vụ hai mục đích khác nhau và thường diễn ra ở hai giai đoạn khác nhau. Chữ ký của CA xác nhận rằng một khóa công khai được liên kết với danh tính và các thuộc tính ghi trong chứng chỉ theo quy trình cấp phát của CA. Bằng chứng sở hữu khóa riêng giúp bên nhận xác định rằng đối tượng đang tham gia phiên kết nối thực sự có thể sử dụng khóa riêng tương ứng với khóa công khai trong chứng chỉ.

Bài học này phân tích vai trò của CA, chủ thể được cấp chứng chỉ và bên xác minh (relying party), đồng thời mô tả cách hai loại chữ ký được kiểm tra. Phạm vi là cơ sở mật mã và an toàn thông tin nói chung, độc lập với ngôn ngữ lập trình, hệ điều hành hay nền tảng triển khai.

Sau bài học, bạn có thể:

- Giải thích chính xác nội dung mà chữ ký của CA trên chứng chỉ xác nhận.
- Phân biệt khóa riêng của CA với khóa riêng của chủ thể được chứng chỉ đại diện.
- Mô tả cách bên xác minh kiểm tra chuỗi chứng chỉ và mục đích sử dụng.
- Giải thích bằng chứng sở hữu khóa riêng trong một phiên xác thực.
- Nhận diện các lỗi thiết kế như chỉ kiểm tra chữ ký CA, bỏ qua danh tính hoặc chấp nhận bằng chứng có thể phát lại.

## 1. Ba vai trò trong một hệ thống chứng chỉ

Một quy trình xác thực bằng chứng chỉ thường có ít nhất ba vai trò logic:

| Vai trò | Trách nhiệm chính | Khóa riêng được sử dụng |
|---|---|---|
| Tổ chức cấp chứng chỉ (CA) | Xác minh yêu cầu cấp phát theo chính sách và ký chứng chỉ | Khóa ký của CA |
| Chủ thể (subject) | Được chứng chỉ đại diện; sử dụng khóa riêng tương ứng với khóa công khai trong chứng chỉ | Khóa riêng của chủ thể |
| Bên xác minh (relying party) | Đánh giá chứng chỉ và xác minh bằng chứng kiểm soát khóa trong phiên | Khóa công khai của CA và khóa công khai của chủ thể để kiểm tra chữ ký |

Ví dụ, một tổ chức cấp chứng chỉ cho một máy chủ. CA ký chứng chỉ bằng khóa ký của CA. Khi máy khách kết nối đến máy chủ, máy chủ sử dụng khóa riêng của chính nó để tạo bằng chứng mật mã trong giao thức. Máy khách kiểm tra chữ ký của CA bằng khóa công khai CA, rồi kiểm tra bằng chứng của máy chủ bằng khóa công khai nằm trong chứng chỉ.

Hai khóa riêng này thuộc hai vai trò khác nhau. Khóa riêng của CA dùng để ký chứng chỉ; khóa riêng của chủ thể dùng để chứng minh quyền kiểm soát khóa tương ứng trong phiên hoặc để thực hiện những hoạt động mật mã được chứng chỉ cho phép. Chủ thể không cần và không được nhận khóa riêng của CA.

## 2. CA ký chứng chỉ có ý nghĩa gì?

Chứng chỉ số, phổ biến là chứng chỉ X.509, chứa khóa công khai và thông tin nhận dạng hoặc thuộc tính của chủ thể. CA tạo chữ ký số trên phần dữ liệu chứng chỉ bằng khóa ký của CA. Chữ ký này bảo vệ tính toàn vẹn của nội dung chứng chỉ và cho phép bên kiểm tra xác minh chứng chỉ được ký bởi khóa tương ứng với chứng chỉ CA đã được tin cậy.

Trước khi phát hành, CA thực hiện các bước theo chính sách cấp chứng chỉ, có thể bao gồm:

- Xác minh danh tính hoặc quyền đại diện của bên yêu cầu.
- Kiểm tra yêu cầu cấp phát có đúng phạm vi, vai trò và thẩm quyền không.
- Kiểm tra khóa công khai, thuật toán và tham số có đáp ứng chính sách không.
- Xác định Subject, Subject Alternative Name (SAN), thời hạn và mục đích sử dụng.
- Áp dụng giới hạn, chính sách và quy trình phê duyệt cần thiết.

Khi bên xác minh kiểm tra được chữ ký CA hợp lệ và xây dựng được đường dẫn tin cậy, điều đó cho thấy dữ liệu chứng chỉ không bị sửa sau khi ký và chữ ký được tạo bởi khóa ký tương ứng với chứng chỉ phát hành. Theo chính sách và quy trình của CA, chứng chỉ thể hiện sự liên kết giữa danh tính/thuộc tính được ghi và khóa công khai.

**Chữ ký CA không chứng minh rằng bên đang kết nối hiện có khóa riêng của chủ thể.** CA thường không tham gia vào từng phiên kết nối sau khi cấp chứng chỉ. Chữ ký CA cũng không tự xác nhận rằng tài khoản vẫn đang hoạt động, thiết bị chưa bị đánh cắp, dịch vụ chưa bị vô hiệu hóa hoặc chủ thể được quyền truy cập một tài nguyên cụ thể.

## 3. Chữ ký của CA được xác minh như thế nào?

Bên xác minh không thể tin một chứng chỉ chỉ vì nó có chữ ký. Bên đó cần có một trust anchor được cấu hình và kiểm tra đường dẫn chứng chỉ từ chứng chỉ chủ thể đến trust anchor này.

Một quy trình kiểm tra thường bao gồm:

1. Xác định chứng chỉ chủ thể và các chứng chỉ CA trung gian cần thiết.
2. Xây dựng đường dẫn đến một CA gốc hoặc trust anchor được bên xác minh chấp nhận.
3. Kiểm tra chữ ký trên từng chứng chỉ trong đường dẫn bằng khóa công khai của issuer tương ứng.
4. Kiểm tra Basic Constraints, Key Usage, giới hạn CA và chính sách chứng chỉ.
5. Kiểm tra thời hạn hiệu lực của các chứng chỉ.
6. Kiểm tra trạng thái thu hồi theo chính sách, chẳng hạn thông qua CRL hoặc OCSP.
7. Kiểm tra định danh và mục đích sử dụng của chứng chỉ chủ thể trong ngữ cảnh kết nối.

Việc xác minh chữ ký chứng chỉ trả lời câu hỏi về tính toàn vẹn và nguồn phát hành trong một chuỗi tin cậy. Nó không thay thế kiểm tra tên máy chủ, định danh người dùng, định danh thiết bị, mục đích sử dụng hoặc quyền truy cập.

Ví dụ, một chứng chỉ có thể có chữ ký CA hợp lệ nhưng chứa SAN không khớp với tên máy chủ mà bên xác minh đang truy cập. Trong trường hợp đó, chứng chỉ không phù hợp với danh tính đích và phải bị từ chối theo chính sách, dù chữ ký CA hoàn toàn hợp lệ.

## 4. Bằng chứng sở hữu khóa riêng là gì?

Sau khi nhận chứng chỉ, bên xác minh cần biết liệu đối tượng đang kết nối có kiểm soát khóa riêng tương ứng với khóa công khai trong chứng chỉ hay không. Điều này thường được gọi là *proof of possession* (PoP) hoặc bằng chứng sở hữu/kiểm soát khóa riêng.

Một cách khái quát, bên xác minh tạo một dữ liệu thử thách mới hoặc một ngữ cảnh phiên duy nhất. Chủ thể dùng khóa riêng để ký dữ liệu đó. Bên xác minh dùng khóa công khai trong chứng chỉ để kiểm tra chữ ký. Nếu kiểm tra thành công và dữ liệu được gắn với đúng phiên, bên xác minh có bằng chứng mật mã rằng đối tượng tham gia phiên có khả năng sử dụng khóa riêng tương ứng.

```text
Bên xác minh                                  Chủ thể
     |                                           |
     |------ yêu cầu xác thực / dữ liệu phiên -->|
     |                                           |
     |                            dùng khóa riêng để ký
     |                                           |
     |<----- chữ ký chứng minh kiểm soát khóa ---|
     |                                           |
     | dùng khóa công khai trong chứng chỉ       |
     | kiểm tra chữ ký và ràng buộc phiên        |
     |                                           |
     |------ chấp nhận hoặc từ chối -------------|
```

Trong giao thức thực tế, dữ liệu được ký có thể là một thử thách ngẫu nhiên, một transcript của quá trình bắt tay hoặc một giá trị được ràng buộc với phiên. Giao thức phải xác định chính xác dữ liệu nào được ký, cách xác minh và cách chống phát lại. Không nên tự thiết kế một thử thách mật mã riêng khi đã có giao thức xác thực chuẩn phù hợp.

### Bằng chứng phải gắn với phiên hiện tại

Nếu chủ thể chỉ ký một thông điệp tĩnh có thể bị sao chép, kẻ tấn công có thể phát lại chữ ký đó trong một phiên khác. Để chống phát lại, thử thách hoặc dữ liệu ký cần có tính mới và ràng buộc với phiên, chẳng hạn thông qua nonce, transcript hoặc cơ chế tương đương được giao thức quy định.

Một chữ ký hợp lệ trên dữ liệu không liên quan đến phiên hiện tại không đủ chứng minh rằng bên đang kết nối kiểm soát khóa riêng trong phiên đó. Bên xác minh phải kiểm tra cả chữ ký lẫn ngữ cảnh mà chữ ký đại diện.

## 5. Phân biệt hai loại chữ ký

Hai thao tác có thể đều sử dụng thuật toán chữ ký số, nhưng khác nhau về khóa, dữ liệu được ký và câu hỏi cần trả lời.

| Tiêu chí | CA ký chứng chỉ | Chủ thể chứng minh kiểm soát khóa riêng |
|---|---|---|
| Người ký | CA hoặc issuer | Chủ thể được chứng chỉ đại diện |
| Khóa riêng | Khóa ký của CA | Khóa riêng tương ứng với khóa công khai trong chứng chỉ chủ thể |
| Dữ liệu được ký | Nội dung chứng chỉ | Thử thách, transcript hoặc dữ liệu phiên theo giao thức |
| Bên kiểm tra | Bên xây dựng đường dẫn tin cậy | Bên đang xác thực chủ thể |
| Mục đích | Xác nhận chữ ký trên liên kết danh tính/thuộc tính với khóa công khai | Chứng minh khả năng sử dụng khóa riêng tương ứng trong phiên |
| Thời điểm thường gặp | Khi chứng chỉ được phát hành | Khi chủ thể tham gia một phiên xác thực hoặc giao dịch cần chữ ký |
| Không tự chứng minh | Chủ thể hiện đang giữ khóa riêng hoặc có quyền truy cập | Danh tính ghi trong chứng chỉ đã được CA xác minh đúng |

Hai kiểm tra bổ sung cho nhau. Nếu chỉ có chữ ký CA, bên xác minh biết chứng chỉ được phát hành theo một chuỗi tin cậy nhưng chưa biết đối tượng kết nối có khóa riêng. Nếu chỉ có một chữ ký bằng khóa riêng mà không có chứng chỉ hoặc cơ chế tin cậy khác, bên xác minh có thể kiểm tra chữ ký bằng khóa công khai nhưng chưa biết khóa đó thuộc về danh tính nào.

## 6. Ví dụ trong xác thực hai chiều và xác thực máy chủ

### Xác thực máy chủ

Khi một ứng dụng kết nối đến một máy chủ có chứng chỉ:

1. Máy chủ gửi chứng chỉ của nó.
2. Ứng dụng xác minh đường dẫn chứng chỉ, thời hạn, mục đích sử dụng và tên máy chủ.
3. Trong quá trình bắt tay, máy chủ tạo bằng chứng mật mã bằng khóa riêng tương ứng.
4. Ứng dụng kiểm tra bằng chứng đó bằng khóa công khai trong chứng chỉ và kiểm tra ràng buộc với phiên bắt tay.
5. Nếu mọi kiểm tra cần thiết đều đạt, ứng dụng có thể chấp nhận danh tính máy chủ cho kết nối đó.

Chứng chỉ CA hợp lệ mà không có bằng chứng khóa riêng hợp lệ sẽ không đủ để xác thực máy chủ đang tham gia phiên. Tương tự, bằng chứng khóa riêng hợp lệ không thể bù cho tên máy chủ sai hoặc chuỗi chứng chỉ không được tin cậy.

### Xác thực hai chiều

Trong xác thực hai chiều, cả hai phía đều có thể trình chứng chỉ và chứng minh quyền kiểm soát khóa riêng tương ứng. Mỗi phía đóng vai trò bên xác minh đối với chứng chỉ của phía kia. Việc một phía xác thực thành công không tự động có nghĩa phía còn lại cũng đã được xác thực; mỗi chiều cần có bằng chứng và chính sách kiểm tra riêng.

Sau khi xác thực hai chiều thành công, hệ thống vẫn cần ánh xạ danh tính đã xác minh sang principal hoặc tài khoản và áp dụng chính sách phân quyền. Bằng chứng khóa riêng chỉ giúp xác nhận khả năng kiểm soát khóa, không tự cấp quyền truy cập.

## 7. Quy trình cấp phát cũng có thể kiểm tra quyền kiểm soát khóa

Trong giai đoạn đăng ký, bên yêu cầu có thể gửi một yêu cầu ký chứng chỉ (CSR) chứa khóa công khai và thông tin nhận dạng đề nghị. Với định dạng CSR phổ biến, yêu cầu được ký bằng khóa riêng tương ứng để chứng minh người gửi có quyền sử dụng khóa đó tại thời điểm tạo yêu cầu.

CA có thể kiểm tra chữ ký CSR như một phần của quy trình tiếp nhận. Tuy nhiên, kiểm tra này không thay thế việc xác minh danh tính hoặc quyền được cấp chứng chỉ. Một người có thể tạo cặp khóa và ký CSR hợp lệ nhưng không vì thế mà có quyền nhận chứng chỉ cho tên miền, tài khoản, thiết bị hoặc tổ chức bất kỳ.

Hãy tách hai câu hỏi trong quy trình cấp phát:

- **Quyền kiểm soát khóa tại thời điểm đăng ký:** yêu cầu có được ký bởi khóa riêng tương ứng với khóa công khai được đề nghị không?
- **Quyền nhận chứng chỉ cho danh tính được yêu cầu:** người gửi đã chứng minh được quyền đối với danh tính hoặc thuộc tính sẽ ghi trong chứng chỉ chưa?

CA cần kiểm tra cả hai theo chính sách. Sau khi chứng chỉ được cấp, bên xác minh vẫn phải kiểm tra bằng chứng khóa riêng trong phiên sử dụng; không nên coi việc CSR đã được ký là bằng chứng cho mọi phiên trong tương lai.

## 8. Các giới hạn của bằng chứng sở hữu khóa

Bằng chứng mật mã chứng minh khả năng sử dụng khóa riêng tương ứng, nhưng không nhất thiết chứng minh chỉ một cá nhân hoặc một thiết bị duy nhất có quyền sử dụng khóa đó.

Ví dụ, nếu khóa riêng bị sao chép và nhiều người cùng có bản sao, bất kỳ người nào trong số họ cũng có thể tạo chữ ký hợp lệ. Bên xác minh không thể chỉ dựa vào chữ ký để phân biệt ai là người đang sử dụng khóa. Vì vậy cần kết hợp các kiểm soát khác:

- Bảo vệ khóa riêng bằng phần cứng hoặc kho khóa có kiểm soát truy cập phù hợp.
- Hạn chế xuất khóa và cấp quyền sử dụng khóa theo đúng chủ thể.
- Ghi nhận việc cấp phát, sử dụng, gia hạn và thu hồi chứng chỉ.
- Thu hồi hoặc vô hiệu hóa chứng chỉ khi có dấu hiệu lộ khóa hoặc chủ thể không còn được phép sử dụng.
- Dùng định danh riêng theo người dùng, thiết bị hoặc dịch vụ để hỗ trợ truy vết và giới hạn phạm vi ảnh hưởng.

Khóa được bảo vệ trong phần cứng có thể làm giảm khả năng trích xuất, nhưng không tự chứng minh toàn bộ môi trường đang an toàn. Chính sách vẫn cần xem xét việc ai hoặc thành phần nào được phép yêu cầu phần cứng ký dữ liệu, và liệu thiết bị có đang ở trạng thái được chấp nhận hay không.

## 9. Những lỗi thường gặp khi review

| Lỗi | Vì sao sai | Cách xử lý |
|---|---|---|
| Cho rằng chữ ký CA chứng minh chủ thể đang giữ khóa riêng | CA ký chứng chỉ bằng khóa của CA, không phải khóa của chủ thể | Yêu cầu bằng chứng kiểm soát khóa riêng trong phiên |
| Chỉ kiểm tra chữ ký CA mà không kiểm tra SAN hoặc danh tính | Chứng chỉ có thể hợp lệ nhưng thuộc chủ thể khác | Kiểm tra định danh theo đúng mục đích và ngữ cảnh |
| Chấp nhận chữ ký chủ thể không gắn với phiên | Chữ ký cũ có thể bị phát lại | Dùng giao thức có nonce hoặc ràng buộc transcript/phiên |
| Nhầm kiểm tra CSR với xác thực phiên | CSR chỉ là một phần của quy trình đăng ký | Xác minh khóa riêng lại trong mỗi phiên cần xác thực |
| Coi khóa riêng bị sao chép vẫn đại diện duy nhất cho một người | Nhiều bên có bản sao có thể tạo chữ ký giống nhau về mặt xác minh | Bảo vệ khóa, cấp khóa riêng biệt và có quy trình ứng cứu |
| Coi chứng chỉ hợp lệ đồng nghĩa được cấp quyền | Chứng chỉ xác thực danh tính/khóa, không mô tả mọi quyền ứng dụng | Ánh xạ principal và thực hiện authorization riêng |
| Bỏ qua trạng thái thu hồi hoặc thời hạn | Chứng chỉ có thể không còn được phép sử dụng | Kiểm tra thời hạn và trạng thái theo chính sách |

## 10. Checklist xác minh cho bên relying party

Trước khi chấp nhận một chủ thể dựa trên chứng chỉ, bên xác minh nên kiểm tra:

### Chứng chỉ và chuỗi tin cậy

- [ ] Có trust anchor được cấu hình và chấp nhận cho mục đích này.
- [ ] Chữ ký trên chứng chỉ và đường dẫn CA hợp lệ.
- [ ] Thời hạn hiệu lực và trạng thái thu hồi đáp ứng chính sách.
- [ ] Subject/SAN phù hợp với danh tính cần xác minh.
- [ ] Key Usage, EKU và các giới hạn chứng chỉ cho phép mục đích hiện tại.

### Bằng chứng khóa riêng

- [ ] Giao thức yêu cầu chủ thể chứng minh quyền kiểm soát khóa riêng tương ứng.
- [ ] Bằng chứng được kiểm tra bằng khóa công khai đúng trong chứng chỉ đã xác minh.
- [ ] Dữ liệu được ký gắn với phiên hoặc thử thách mới, chống phát lại.
- [ ] Chữ ký và thuật toán đáp ứng chính sách mật mã hiện hành.
- [ ] Lỗi xác minh dẫn đến từ chối xác thực theo chính sách, không âm thầm bỏ qua kiểm tra.

### Danh tính và quyền truy cập

- [ ] Danh tính chứng chỉ được ánh xạ chính xác sang principal hoặc tài khoản.
- [ ] Trạng thái người dùng, thiết bị hoặc dịch vụ còn được phép hoạt động.
- [ ] Quyền truy cập được quyết định riêng theo tài nguyên và hành động.
- [ ] Nhật ký đủ để điều tra nhưng không làm lộ khóa riêng hoặc dữ liệu bí mật.

## 11. Tình huống tự đánh giá

**Tình huống 1: Một chứng chỉ có chữ ký CA hợp lệ, nhưng máy chủ không tạo được bằng chứng bằng khóa riêng tương ứng.** Có nên chấp nhận kết nối không?

Không. Chữ ký CA xác nhận chứng chỉ theo chuỗi tin cậy, nhưng máy chủ chưa chứng minh được quyền kiểm soát khóa riêng trong phiên. Bên xác minh phải từ chối xác thực.

**Tình huống 2: Một chủ thể ký đúng một thông điệp cũ mà bên xác minh đã từng nhận.** Chữ ký có đủ chứng minh quyền kiểm soát khóa trong phiên hiện tại không?

Không. Thông điệp cũ có thể bị phát lại. Bằng chứng phải gắn với thử thách mới hoặc ngữ cảnh phiên hiện tại theo giao thức.

**Tình huống 3: CSR được ký hợp lệ bằng khóa riêng tương ứng.** CA có bắt buộc phải cấp chứng chỉ cho danh tính được yêu cầu không?

Không. CSR hợp lệ chỉ hỗ trợ chứng minh quyền kiểm soát khóa tại bước đăng ký. CA vẫn phải xác minh danh tính, quyền đại diện và chính sách cấp phát.

**Tình huống 4: Chứng chỉ và bằng chứng khóa riêng đều hợp lệ.** Chủ thể có mặc nhiên được truy cập mọi tài nguyên không?

Không. Hệ thống cần ánh xạ danh tính và kiểm tra phân quyền riêng. Xác thực thành công không đồng nghĩa với được cấp mọi quyền.

## 12. Kết luận

CA ký chứng chỉ bằng khóa riêng của CA để bảo vệ liên kết giữa danh tính/thuộc tính và khóa công khai theo quy trình cấp phát. Bên relying party kiểm tra chữ ký CA và chuỗi tin cậy để đánh giá chứng chỉ, sau đó xác minh bằng chứng được tạo bằng khóa riêng của chủ thể để biết đối tượng đang kết nối có thể sử dụng khóa tương ứng trong phiên hiện tại.

Hai thao tác trả lời hai câu hỏi khác nhau và không thể thay thế cho nhau. Thiết kế xác thực vững chắc cần kiểm tra cả chứng chỉ, định danh, mục đích sử dụng, trạng thái thu hồi và bằng chứng khóa riêng gắn với phiên; sau đó mới ánh xạ danh tính và áp dụng phân quyền. Giữ rõ ranh giới này giúp tránh chấp nhận một chứng chỉ hợp lệ trong sai ngữ cảnh hoặc nhầm chữ ký của CA với bằng chứng rằng chủ thể đang kiểm soát khóa riêng.
