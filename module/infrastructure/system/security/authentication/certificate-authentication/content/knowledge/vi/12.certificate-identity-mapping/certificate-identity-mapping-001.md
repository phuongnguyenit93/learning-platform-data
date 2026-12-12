# Chuyển chứng chỉ đã xác minh thành danh tính được xác thực

Một chứng chỉ số hợp lệ cung cấp bằng chứng mật mã về mối liên kết giữa khóa công khai và danh tính hoặc thuộc tính được CA xác nhận theo chính sách cấp phát. Khi chủ thể còn chứng minh được quyền kiểm soát khóa riêng tương ứng, bên xác minh có cơ sở chấp nhận chứng chỉ trong phiên hiện tại. Tuy nhiên, ứng dụng thường cần biết chủ thể đó tương ứng với tài khoản, người dùng, thiết bị hoặc dịch vụ nào trong hệ thống của mình. Công việc chuyển từ dữ liệu chứng chỉ đã xác minh sang một danh tính nội bộ được gọi là **ánh xạ danh tính** (identity mapping).

Ánh xạ danh tính là một quyết định bảo mật. Nếu ánh xạ sai, một chứng chỉ hợp lệ có thể bị gắn với nhầm tài khoản hoặc quyền. Nếu hệ thống chỉ dựa vào tên hiển thị, email hoặc một thuộc tính không duy nhất, người khác có thể nhận nhầm danh tính khi thuộc tính thay đổi hoặc được tái sử dụng. Bài học này trình bày cách lựa chọn định danh, xây dựng quy tắc ánh xạ, xử lý trường hợp không rõ ràng và quản lý vòng đời ánh xạ. Phạm vi là an toàn thông tin nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, bạn có thể:

- Phân biệt xác minh chứng chỉ, chứng minh quyền kiểm soát khóa và ánh xạ danh tính.
- Chọn thuộc tính chứng chỉ phù hợp để xác định một principal nội bộ.
- Thiết kế quy tắc ánh xạ duy nhất, có kiểm soát issuer và miền tin cậy.
- Xử lý chứng chỉ không ánh xạ được, ánh xạ nhiều kết quả hoặc thuộc về tài khoản không còn hoạt động.
- Tách quyết định xác thực khỏi quyết định phân quyền.
- Ghi nhận, kiểm thử và kiểm toán việc ánh xạ danh tính xuyên suốt vòng đời chứng chỉ.

## 1. Ba bước khác nhau trong xác thực bằng chứng chỉ

Một hệ thống cần tách rõ ba câu hỏi:

1. **Chứng chỉ có đáng tin và phù hợp không?** Bên xác minh kiểm tra đường dẫn đến trust anchor, chữ ký, thời hạn, trạng thái thu hồi, định danh, mục đích sử dụng và chính sách thuật toán.
2. **Bên đang kết nối có kiểm soát khóa riêng không?** Giao thức yêu cầu chủ thể tạo bằng chứng mật mã bằng khóa riêng tương ứng với khóa công khai trong chứng chỉ. Bằng chứng cần gắn với phiên hiện tại để chống phát lại.
3. **Chứng chỉ đã xác minh đại diện cho principal nào trong hệ thống?** Ứng dụng áp dụng quy tắc ánh xạ đã được quản trị để tìm đúng tài khoản, người dùng, thiết bị hoặc workload.

Các bước này bổ sung cho nhau nhưng không thể thay thế nhau. Chữ ký CA hợp lệ không tự cho biết tài khoản nội bộ. Một chữ ký chứng minh quyền kiểm soát khóa cũng không tự chứng minh tên trong chứng chỉ thuộc về ai. Ngược lại, tìm thấy một tài khoản có tên giống Subject không làm cho chứng chỉ trở nên đáng tin nếu chuỗi hoặc bằng chứng khóa không hợp lệ.

```text
Chứng chỉ được trình
        |
        v
Xác minh chuỗi, thời hạn, trạng thái,
định danh, mục đích và thuật toán
        |
        v
Xác minh bằng chứng kiểm soát khóa riêng
        |
        v
Ánh xạ định danh đã xác minh
sang đúng một principal nội bộ
        |
        v
Đánh giá trạng thái principal
        |
        v
Áp dụng chính sách phân quyền
```

Chỉ sau khi các kiểm tra cần thiết hoàn tất, hệ thống mới có thể xem phiên kết nối là đã xác thực với một principal cụ thể.

## 2. Principal là gì và cần ổn định ra sao?

Principal là thực thể mà hệ thống dùng để quy trách nhiệm và áp dụng chính sách truy cập. Principal có thể đại diện cho:

- Một người dùng hoặc tài khoản cá nhân.
- Một thiết bị đã đăng ký và được quản lý.
- Một máy chủ hoặc workload.
- Một dịch vụ trong một miền quản trị.
- Một tài khoản kỹ thuật hoặc thực thể vận hành được phê duyệt.

Principal nên có định danh nội bộ ổn định, duy nhất và không phụ thuộc vào thuộc tính dễ thay đổi như tên hiển thị. Ví dụ, mã principal nội bộ có thể giữ nguyên khi người dùng đổi tên hoặc địa chỉ email. Một workload có thể được định danh bằng URI trong namespace do tổ chức kiểm soát, sau đó ánh xạ sang mã dịch vụ nội bộ.

Không nên dùng trực tiếp toàn bộ Subject DN hoặc một chuỗi tên làm khóa chính nếu các thành phần trong đó có thể thay đổi, được chuẩn hóa theo nhiều cách hoặc được cấp cho nhiều chủ thể. Cần xác định rõ thuộc tính nào là định danh, thuộc tính nào chỉ là thông tin mô tả.

## 3. Những thuộc tính có thể dùng để ánh xạ

Chứng chỉ X.509 có nhiều trường và phần mở rộng. Không phải trường nào cũng phù hợp làm định danh chính. Việc lựa chọn cần dựa trên loại chủ thể, chính sách cấp chứng chỉ và khả năng bảo đảm tính duy nhất.

| Thuộc tính | Có thể dùng cho | Điểm cần thận trọng |
|---|---|---|
| Subject Distinguished Name (DN) | Người dùng, tổ chức, thiết bị hoặc CA theo profile | Có thể thay đổi cách biểu diễn, thành phần và thứ tự; không phải lúc nào cũng duy nhất |
| Common Name (CN) | Tên mô tả theo profile cụ thể | Thường không đủ duy nhất; có thể trùng hoặc thay đổi; không nên tự coi là định danh chính |
| DNS SAN | Máy chủ, thiết bị hoặc dịch vụ được quản lý theo tên DNS | Tên có thể có alias, chuyển chủ sở hữu hoặc được tái sử dụng |
| URI SAN | Workload hoặc dịch vụ trong namespace được quản trị | Cần kiểm soát namespace, quy tắc đặt tên và quyền phát hành |
| Email SAN | Người dùng hoặc địa chỉ thư | Địa chỉ có thể thay đổi hoặc được tái cấp cho người khác |
| IP SAN | Thiết bị hoặc máy chủ có địa chỉ được quản lý | Địa chỉ có thể được phân bổ lại hoặc thay đổi |
| Định danh trong `otherName` | Chủ thể theo namespace riêng | Phải có định nghĩa và quy tắc xác minh rõ ràng |
| Issuer và serial number | Nhận diện một chứng chỉ cụ thể | Hữu ích để truy vết chứng chỉ, nhưng không nhất thiết là danh tính lâu dài của chủ thể |

Một hệ thống có thể kết hợp nhiều thuộc tính. Ví dụ, issuer cùng serial number nhận diện một chứng chỉ cụ thể; URI SAN được dùng để tìm workload; trạng thái đăng ký nội bộ xác nhận workload đó thuộc môi trường nào. Quy tắc kết hợp phải được định nghĩa trước và không được tự thay đổi theo dữ liệu đầu vào.

### Chọn định danh theo loại chủ thể

- **Người dùng:** ưu tiên mã định danh cá nhân hoặc tài khoản ổn định được kiểm soát trong tổ chức. Email có thể dùng làm thuộc tính phụ nếu có xác minh và quy tắc xử lý thay đổi.
- **Thiết bị:** dùng định danh tài sản hoặc định danh thiết bị được đăng ký; có thể đối chiếu với DNS SAN hoặc URI SAN theo profile.
- **Máy chủ:** xác minh DNS SAN theo tên máy chủ dự kiến, rồi ánh xạ sang bản ghi dịch vụ hoặc tài sản được quản lý.
- **Dịch vụ/workload:** ưu tiên URI SAN hoặc định danh DNS trong namespace do tổ chức kiểm soát; cần gắn với chủ sở hữu, môi trường và workload cụ thể.

Không nên áp dụng một thuộc tính chung cho mọi loại chủ thể. Email phù hợp trong một số quy trình người dùng nhưng không phải định danh mặc định cho thiết bị hoặc workload. Tên DNS phù hợp cho máy chủ nhưng không nhất thiết đại diện duy nhất cho một cá nhân.

## 4. Xác minh trước, chuẩn hóa sau, rồi mới tra cứu

Ánh xạ cần diễn ra trên thuộc tính đã được xác minh. Không nên tra cứu principal từ dữ liệu chứng chỉ trước khi kiểm tra chuỗi tin cậy, định danh và bằng chứng khóa, vì điều đó có thể tạo ra tác dụng phụ hoặc tiết lộ thông tin cho chứng chỉ giả mạo.

Một quy trình ánh xạ có thể gồm:

1. Hoàn tất kiểm tra mật mã và chính sách chứng chỉ.
2. Xác định loại chủ thể và thuộc tính định danh có thẩm quyền trong profile.
3. Chuẩn hóa thuộc tính theo một quy tắc cố định và được phiên bản hóa.
4. Kết hợp miền tin cậy hoặc issuer nếu chính sách yêu cầu.
5. Tra cứu principal bằng khóa định danh duy nhất.
6. Kiểm tra kết quả có đúng một principal đang hoạt động không.
7. Ghi nhận phiên bản quy tắc, kết quả và lý do ánh xạ.

### Chuẩn hóa phải nhất quán

Tên miền, email, URI và Subject DN có thể có nhiều cách biểu diễn. Hệ thống cần định nghĩa cách chuẩn hóa phù hợp với từng loại dữ liệu, chẳng hạn quy tắc chữ hoa/chữ thường, mã hóa ký tự, dấu chấm cuối của tên DNS hoặc cách phân tích DN. Không nên tùy tiện loại bỏ ký tự, cắt chuỗi hoặc so sánh một phần tên vì có thể khiến hai định danh khác nhau trở thành giống nhau.

Chuẩn hóa cần giữ nguyên ý nghĩa của định danh và tuân theo chuẩn tương ứng. Nếu có nhiều cách diễn giải hợp lệ nhưng không thể xác định một kết quả duy nhất, hệ thống nên từ chối ánh xạ thay vì đoán.

### Không dùng so khớp gần đúng

So sánh kiểu “bắt đầu bằng”, “chứa chuỗi” hoặc bỏ qua phần miền có thể gắn nhầm chứng chỉ vào principal. Ví dụ, `service-a.example.invalid` không được xem là cùng danh tính với `service-a-admin.example.invalid` chỉ vì có chung tiền tố. Quy tắc ánh xạ nên dùng so khớp chính xác sau chuẩn hóa theo loại định danh.

## 5. Ràng buộc ánh xạ với issuer và miền tin cậy

Một định danh có thể xuất hiện trong nhiều PKI. Hai CA độc lập có thể cấp chứng chỉ chứa cùng một email hoặc tên DNS, nhưng chính sách của tổ chức có thể chỉ tin một CA hoặc một miền cho mục đích cụ thể.

Do đó, khóa ánh xạ đôi khi cần kết hợp:

- Miền tin cậy hoặc trust anchor đã xác minh.
- Issuer hoặc CA trung gian được chấp nhận.
- Loại chứng chỉ và profile.
- Thuộc tính định danh đã xác minh trong Subject/SAN.
- Môi trường hoặc namespace áp dụng.

Ví dụ, cùng URI SAN `urn:org:service:orders` có thể xuất hiện trong hai môi trường thử nghiệm và sản xuất. Nếu hệ thống chỉ tra cứu URI mà không phân biệt miền tin cậy hoặc môi trường, chứng chỉ thử nghiệm có thể bị ánh xạ nhầm sang dịch vụ sản xuất.

Issuer và serial number có thể giúp nhận diện một chứng chỉ cụ thể trong hồ sơ, nhưng việc thay chứng chỉ khi gia hạn hoặc luân chuyển khóa thường làm serial number thay đổi. Vì vậy, không nên mặc định serial number là định danh lâu dài của principal. Nó phù hợp để truy vết phiên bản chứng chỉ, sự kiện cấp phát và thu hồi.

## 6. Quy tắc ánh xạ cần duy nhất và có thể giải thích

Một kết quả ánh xạ an toàn nên có đúng một principal được chấp nhận. Có ba kết quả chính:

| Kết quả tra cứu | Ý nghĩa | Hành động |
|---|---|---|
| Không tìm thấy principal | Chứng chỉ hợp lệ nhưng chưa có danh tính nội bộ tương ứng hoặc không thuộc phạm vi | Từ chối hoặc chuyển sang quy trình đăng ký được kiểm soát |
| Tìm thấy đúng một principal | Có một kết quả duy nhất đáp ứng quy tắc | Tiếp tục kiểm tra trạng thái principal và phân quyền |
| Tìm thấy nhiều principal | Định danh không duy nhất hoặc dữ liệu ánh xạ bị xung đột | Từ chối; yêu cầu xử lý xung đột bởi người có thẩm quyền |

Không nên chọn kết quả đầu tiên, principal mới nhất hoặc tài khoản có tên gần giống nhất khi có nhiều kết quả. Sự mơ hồ là một lỗi bảo mật cần được giải quyết, không phải trường hợp để hệ thống tự phỏng đoán.

### Ví dụ quy tắc ánh xạ

Giả sử một tổ chức cấp chứng chỉ dịch vụ với URI SAN theo namespace nội bộ:

```text
URI SAN: urn:example:workload:payments:production
Issuer:  CN=Internal Workload CA
Profile: workload-client-v2
```

Quy tắc có thể yêu cầu đồng thời:

- Chuỗi chứng chỉ phải kết thúc ở trust anchor dành cho workload.
- Issuer phải thuộc CA được phép cấp chứng chỉ workload.
- URI SAN phải đúng định dạng namespace đã đăng ký.
- Profile phải cho phép mục đích xác thực máy khách.
- Bản ghi workload phải tồn tại, đang hoạt động và thuộc môi trường production.
- Kết quả phải ánh xạ đến đúng một principal dịch vụ.

Nếu cùng URI xuất hiện trong chứng chỉ do CA thử nghiệm cấp, hệ thống phải từ chối vì miền tin cậy không phù hợp, dù URI SAN giống hệt.

## 7. Trạng thái tài khoản và vòng đời principal

Tìm được principal chưa đủ để xác thực thành công. Principal có thể đã bị khóa, xóa, hết hiệu lực hoặc không còn được phép sử dụng chứng chỉ.

Sau khi ánh xạ, hệ thống cần kiểm tra:

- Tài khoản hoặc workload có tồn tại và đang hoạt động không?
- Chủ thể còn thuộc tổ chức hoặc miền quản trị tương ứng không?
- Thiết bị còn được đăng ký và quản lý không?
- Dịch vụ còn được triển khai và có chủ sở hữu hợp lệ không?
- Chứng chỉ có được liên kết với principal hiện tại theo quy trình cấp phát không?
- Có sự kiện khóa tài khoản, thu hồi quyền hoặc thay đổi vai trò nào cần áp dụng không?

### Khi người dùng thay đổi thông tin

Tên và email có thể thay đổi trong khi principal nội bộ vẫn giữ nguyên. Nếu ánh xạ dựa trên email, cần có quy trình cập nhật có kiểm soát để tránh email cũ được cấp cho người khác nhưng vẫn dẫn đến principal cũ. Mã định danh ổn định giúp giảm rủi ro này.

### Khi thiết bị hoặc dịch vụ bị thay thế

Thiết bị mới hoặc workload mới không nên tự động kế thừa danh tính của thiết bị/dịch vụ cũ chỉ vì chúng dùng cùng tên hiển thị hoặc DNS. Cần xác minh quyền sở hữu, đăng ký lại và quyết định rõ liệu principal cũ được giữ, vô hiệu hóa hay thay thế. Chứng chỉ cũ phải được xử lý theo quy trình thu hồi hoặc kết thúc vòng đời.

### Khi chứng chỉ được gia hạn hoặc thay khóa

Một principal có thể được đại diện bởi nhiều chứng chỉ nối tiếp theo thời gian. Hệ thống nên ánh xạ chứng chỉ mới về cùng principal nếu danh tính và quyền đại diện vẫn hợp lệ, nhưng cần lưu từng chứng chỉ và thời gian hiệu lực riêng để phục vụ truy vết. Không nên coi mọi chứng chỉ cùng Subject là cùng một principal nếu issuer hoặc profile khác nhau.

## 8. Ánh xạ nhiều tenant hoặc nhiều miền quản trị

Trong hệ thống đa tổ chức hoặc đa tenant, cùng một thuộc tính như email hoặc tên dịch vụ có thể tồn tại ở nhiều miền. Ánh xạ cần gắn định danh với tenant hoặc namespace đã xác minh.

Các nguyên tắc:

- Xác định tenant từ một nguồn đáng tin cậy, chẳng hạn miền CA, profile hoặc định danh được phê duyệt; không lấy tenant chỉ từ một trường do chứng chỉ tự khai nếu trường đó chưa được xác minh.
- Không cho phép một chứng chỉ của tenant này ánh xạ sang principal của tenant khác chỉ vì cùng email hoặc tên.
- Tách quy tắc ánh xạ và trust anchor theo miền khi mức độ cô lập yêu cầu.
- Kiểm tra tính duy nhất trong phạm vi tenant và trong toàn hệ thống nếu có định danh toàn cục.
- Ghi nhận tenant, issuer và quy tắc ánh xạ trong kết quả xác thực để hỗ trợ kiểm toán.

Ví dụ, hai tổ chức có thể cùng có tài khoản `admin@example.invalid` trong các miền quản trị khác nhau. Email giống nhau không chứng minh đó là cùng một người hoặc cùng một quyền. Principal phải được phân biệt bằng miền tin cậy và định danh nội bộ của từng tổ chức.

## 9. Ánh xạ danh tính không phải phân quyền

Ánh xạ trả lời câu hỏi “chứng chỉ này đại diện cho principal nào?”. Phân quyền trả lời “principal đó được phép làm gì?”. Hai bước cần được tách để tránh cấp quyền chỉ dựa trên sự hiện diện của một thuộc tính chứng chỉ.

Ví dụ, chứng chỉ được ánh xạ thành principal `service:inventory-reader`. Sau đó, chính sách có thể cho phép principal này đọc dữ liệu tồn kho nhưng không được thay đổi số lượng, truy cập thông tin thanh toán hoặc quản trị tài khoản.

Không nên:

- Cấp quyền quản trị chỉ vì Subject chứa `admin`.
- Cấp quyền dựa trên tên CA mà không kiểm tra principal cụ thể.
- Dùng EKU hoặc OU trong Subject như một vai trò ứng dụng nếu chưa có quy tắc tin cậy và quản trị rõ ràng.
- Cho phép mọi chứng chỉ trong một miền CA truy cập cùng một tập tài nguyên.
- Tự động tạo quyền từ các thuộc tính không được phê duyệt.

Quyền nên được cấp theo principal đã xác minh, tài nguyên, hành động, môi trường và nguyên tắc quyền tối thiểu. Nếu chính sách cần dùng thuộc tính chứng chỉ để hỗ trợ quyết định, phải định nghĩa nguồn, mức tin cậy, phạm vi và cách xử lý thay đổi.

## 10. Tự động tạo tài khoản và đăng ký lần đầu

Một số hệ thống muốn tự động tạo principal khi gặp chứng chỉ hợp lệ chưa từng thấy. Đây là quy trình đăng ký hoặc cấp quyền lần đầu, không nên được xem là một phần mặc định của ánh xạ.

Tự động tạo principal chỉ nên được phép khi có quy trình được phê duyệt, chẳng hạn:

- CA hoặc profile đã được chỉ định rõ quyền đăng ký tự động.
- Định danh có namespace và quy tắc duy nhất.
- Chủ thể đã được xác minh theo mức bảo đảm yêu cầu.
- Có kiểm soát chống tạo hàng loạt hoặc chiếm giữ tên định danh.
- Principal được tạo với quyền mặc định tối thiểu hoặc chưa có quyền truy cập nhạy cảm.
- Có hồ sơ người chịu trách nhiệm, thời điểm, nguồn chứng chỉ và lý do tạo.
- Có quy trình vô hiệu hóa hoặc xóa principal nếu đăng ký sai.

Nếu không có chính sách rõ, chứng chỉ không ánh xạ được nên bị từ chối hoặc chuyển đến quy trình đăng ký thủ công. Không nên tự tạo tài khoản chỉ vì chứng chỉ được ký bởi một CA tin cậy.

## 11. Lỗi ánh xạ thường gặp và biện pháp phòng tránh

| Lỗi | Nguyên nhân | Hệ quả | Biện pháp |
|---|---|---|---|
| Dùng CN làm định danh duy nhất | CN có thể trùng hoặc thay đổi | Ánh xạ nhầm tài khoản | Dùng định danh ổn định theo profile và kiểm tra duy nhất |
| Dùng email làm khóa chính lâu dài | Email có thể thay đổi hoặc được tái sử dụng | Người mới có thể nhận nhầm principal cũ | Dùng mã định danh ổn định; quản lý email như thuộc tính có vòng đời |
| Bỏ qua issuer hoặc miền tin cậy | Cùng tên xuất hiện trong nhiều PKI | Chứng chỉ từ CA sai có thể ánh xạ vào tài khoản thật | Ràng buộc ánh xạ với trust domain và profile |
| So khớp một phần chuỗi | Quy tắc tìm kiếm quá rộng | Hai định danh khác nhau bị coi là một | So khớp chính xác sau chuẩn hóa chuẩn tắc |
| Chọn kết quả đầu tiên khi có nhiều kết quả | Không kiểm tra tính duy nhất | Kết quả phụ thuộc thứ tự dữ liệu | Từ chối khi mơ hồ và xử lý xung đột |
| Tự tạo principal không kiểm soát | Coi chứng chỉ hợp lệ là đủ để đăng ký | Tạo tài khoản giả hoặc chiếm giữ danh tính | Quy trình đăng ký riêng, phê duyệt và quyền mặc định tối thiểu |
| Không kiểm tra trạng thái principal | Chỉ kiểm tra chứng chỉ | Tài khoản đã khóa vẫn được xác thực | Kiểm tra trạng thái người dùng/thiết bị/workload |
| Trộn ánh xạ với phân quyền | Dùng thuộc tính chứng chỉ cấp quyền trực tiếp | Quyền quá rộng hoặc sai vai trò | Tách principal resolution và authorization |

## 12. Ghi nhận và kiểm toán kết quả ánh xạ

Kết quả ánh xạ cần có thể giải thích và tái dựng. Hồ sơ xác thực có thể ghi:

- Mã hoặc dấu vân tay chứng chỉ, issuer và số sê-ri.
- Trust anchor hoặc miền tin cậy được sử dụng.
- Loại định danh được chọn và giá trị đã chuẩn hóa ở mức phù hợp.
- Phiên bản quy tắc ánh xạ hoặc certificate profile.
- Principal được ánh xạ, tenant hoặc namespace nếu có.
- Trạng thái principal tại thời điểm xác thực.
- Kết quả: thành công, không tìm thấy, mơ hồ, bị vô hiệu hóa hoặc bị từ chối theo chính sách.
- Thời điểm, nguồn yêu cầu và mã lý do.

Không nên ghi khóa riêng, mật khẩu, bí mật phiên hoặc toàn bộ dữ liệu cá nhân nếu không cần thiết. Log cần được bảo vệ khỏi sửa đổi trái phép và chỉ người có thẩm quyền mới được truy cập. Khi dùng định danh nhạy cảm, có thể lưu mã tham chiếu hoặc giá trị đã giảm thiểu thay vì nội dung đầy đủ, miễn là vẫn hỗ trợ điều tra theo chính sách.

## 13. Kiểm thử quy tắc ánh xạ

Kiểm thử cần bao phủ các trường hợp hợp lệ, không hợp lệ và mơ hồ. Không chỉ kiểm tra một chứng chỉ ánh xạ thành công.

### Trường hợp thành công

- Chứng chỉ hợp lệ, đúng issuer, đúng profile và có một principal đang hoạt động.
- Subject/SAN được chuẩn hóa theo quy tắc đã định nghĩa và khớp chính xác.
- Chứng chỉ mới sau gia hạn ánh xạ về cùng principal theo chính sách.
- Chứng chỉ thiết bị hoặc dịch vụ được ánh xạ đúng namespace và tenant.

### Trường hợp phải từ chối

- Chứng chỉ chưa vượt qua xác minh chuỗi hoặc bằng chứng khóa.
- Định danh không tồn tại trong hệ thống.
- Một định danh khớp nhiều principal.
- Cùng SAN nhưng issuer hoặc trust domain không được phép.
- Principal đã bị khóa, xóa hoặc không còn được quản lý.
- Định danh thay đổi nhưng chưa có bằng chứng cập nhật quyền sở hữu.
- Chứng chỉ thuộc tenant khác hoặc namespace không được chấp nhận.
- Quy tắc ánh xạ không xác định được một kết quả duy nhất.

### Kiểm thử thay đổi vòng đời

- Người dùng đổi email nhưng giữ nguyên mã principal.
- Email cũ được cấp cho người khác.
- Thiết bị bị mất và sau đó được thay thế.
- Workload được triển khai lại với định danh mới.
- Chứng chỉ bị thu hồi trong khi principal vẫn tồn tại.
- Principal bị vô hiệu hóa trong khi chứng chỉ vẫn còn thời hạn.
- Quy tắc ánh xạ được cập nhật và cần xử lý phiên đang hoạt động.

Kết quả kiểm thử phải xác nhận không có trường hợp mơ hồ nào bị tự động chấp nhận và không có principal đã vô hiệu hóa nào được sử dụng ngoài chính sách.

## 14. Checklist thiết kế và vận hành

### Trước khi ánh xạ

- [ ] Chứng chỉ đã vượt qua kiểm tra chuỗi, chữ ký, thời hạn, trạng thái và mục đích.
- [ ] Chủ thể đã chứng minh quyền kiểm soát khóa riêng theo giao thức.
- [ ] Đã xác định loại chủ thể và thuộc tính định danh có thẩm quyền.
- [ ] Đã xác định trust domain, issuer và profile được phép.

### Trong khi ánh xạ

- [ ] Thuộc tính được chuẩn hóa theo quy tắc nhất quán.
- [ ] So khớp chính xác, không dùng tìm kiếm gần đúng hoặc một phần.
- [ ] Kết quả là đúng một principal duy nhất.
- [ ] Tenant/namespace được xác định từ nguồn tin cậy.
- [ ] Không tự động tạo principal nếu chưa có chính sách đăng ký được phê duyệt.

### Sau khi ánh xạ

- [ ] Principal còn hoạt động và được phép xác thực.
- [ ] Phân quyền được thực hiện riêng theo tài nguyên và hành động.
- [ ] Kết quả và phiên bản quy tắc ánh xạ có thể truy vết.
- [ ] Không ghi khóa riêng hoặc dữ liệu nhạy cảm không cần thiết vào log.
- [ ] Có kiểm thử xung đột, thay đổi định danh và vô hiệu hóa principal.

## 15. Tình huống tự đánh giá

**Tình huống 1: Chứng chỉ có email SAN hợp lệ và được CA tin cậy cấp, nhưng email đó không còn thuộc người dùng hiện tại vì đã được cấp lại cho người khác.** Có nên ánh xạ sang tài khoản cũ không?

Không. Email là thuộc tính có thể thay đổi và tái sử dụng. Cần định danh ổn định hoặc quy trình xác minh quyền sở hữu hiện tại; không được tự gắn email mới vào principal cũ.

**Tình huống 2: Hai CA được tin cậy cùng cấp chứng chỉ có URI SAN giống nhau.** Có thể ánh xạ chỉ dựa trên URI không?

Không nếu chính sách phân biệt miền tin cậy hoặc CA. Cần kết hợp issuer/trust domain và profile để ngăn chứng chỉ từ miền khác ánh xạ vào principal nội bộ.

**Tình huống 3: Một chứng chỉ hợp lệ ánh xạ đến hai tài khoản do dữ liệu trùng lặp.** Hệ thống nên chọn tài khoản nào?

Không chọn tài khoản nào một cách tự động. Phải từ chối vì kết quả mơ hồ và yêu cầu xử lý xung đột dữ liệu bằng quy trình có thẩm quyền.

**Tình huống 4: Chứng chỉ ánh xạ đúng principal nhưng tài khoản đã bị khóa.** Xác thực có nên thành công không?

Không. Sau khi ánh xạ, trạng thái principal phải được kiểm tra. Tài khoản bị khóa không được phép xác thực chỉ vì chứng chỉ vẫn còn hạn.

**Tình huống 5: Một workload được cấp chứng chỉ mới sau khi luân chuyển khóa.** Có phải tạo principal mới không?

Không nhất thiết. Nếu danh tính workload và quyền sở hữu vẫn hợp lệ, chứng chỉ mới có thể ánh xạ về cùng principal. Cần lưu riêng từng chứng chỉ và liên kết lịch sử để truy vết.

## 16. Kết luận

Ánh xạ danh tính chuyển một chứng chỉ đã được xác minh và bằng chứng kiểm soát khóa riêng thành một principal mà hệ thống có thể quản lý. Quy trình an toàn cần chọn định danh ổn định theo loại chủ thể, chuẩn hóa nhất quán, ràng buộc với issuer và miền tin cậy, bảo đảm kết quả duy nhất, rồi kiểm tra trạng thái principal.

Không tìm thấy hoặc có nhiều kết quả phải được xử lý rõ ràng, không đoán và không tự tạo tài khoản ngoài quy trình đăng ký đã phê duyệt. Sau khi ánh xạ, hệ thống vẫn phải phân quyền riêng theo nguyên tắc quyền tối thiểu. Khi các bước xác minh, ánh xạ, kiểm tra trạng thái và phân quyền được tách biệt, hệ thống có thể xác định đúng ai hoặc thành phần nào đang kết nối, giải thích quyết định và truy vết trách nhiệm trong suốt vòng đời chứng chỉ.
