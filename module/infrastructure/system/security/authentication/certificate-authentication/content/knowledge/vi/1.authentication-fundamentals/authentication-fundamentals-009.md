# Khi chứng chỉ nhận diện thiết bị nhưng chưa đủ để xác thực người sử dụng

Chứng chỉ số có thể chứng minh rằng một thiết bị đang kết nối sở hữu khóa riêng tương ứng với khóa công khai trong chứng chỉ. Điều đó giúp hệ thống nhận diện và đánh giá độ tin cậy của thiết bị. Tuy nhiên, **nhận diện được thiết bị không đồng nghĩa đã xác thực được người đang sử dụng thiết bị**.

Một máy tính có thể được nhiều người dùng chung. Một điện thoại có thể bị người khác cầm lên. Một máy chủ có thể chạy nhiều workload hoặc phục vụ nhiều tài khoản. Chứng chỉ thiết bị thường đại diện cho máy, thiết bị đầu cuối hoặc một thành phần kỹ thuật; nó không tự xác định người đang ngồi trước màn hình hay người đang yêu cầu một hành động nghiệp vụ.

Bài học này phân biệt danh tính thiết bị với danh tính con người, giải thích giới hạn của xác thực bằng chứng chỉ, và trình bày cách kết hợp xác thực thiết bị với xác thực người dùng để tạo ra một phiên làm việc có thể kiểm soát.

## 1. Chứng chỉ số chứng minh điều gì?

Chứng chỉ số là một cấu trúc dữ liệu được tổ chức phát hành chứng chỉ (Certificate Authority, CA) ký. Nó liên kết một khóa công khai với một danh tính hoặc một tập thuộc tính theo chính sách phát hành. Bên xác minh kiểm tra chữ ký và chuỗi chứng chỉ, sau đó sử dụng khóa công khai để xác minh bằng chứng về việc bên kết nối sở hữu hoặc kiểm soát khóa riêng tương ứng.

Trong xác thực thiết bị, chứng chỉ có thể chứa hoặc ánh xạ đến các thông tin như:

- Mã định danh thiết bị trong hệ thống quản lý tài sản.
- Tên DNS hoặc URI định danh endpoint.
- Tổ chức, đơn vị quản lý hoặc môi trường triển khai.
- Mục đích sử dụng khóa được giới hạn bằng Extended Key Usage (EKU) hoặc chính sách chứng chỉ.
- Thông tin CA phát hành và thời hạn hiệu lực.

Trong TLS hai chiều (mutual TLS, mTLS), máy chủ yêu cầu client trình chứng chỉ. Client chứng minh quyền kiểm soát khóa riêng bằng cách tham gia vào quá trình bắt tay TLS. Máy chủ kiểm tra chứng chỉ theo chính sách tin cậy của mình. Nếu chứng chỉ đại diện cho laptop công ty, kết quả xác thực phù hợp là: **kết nối đến từ thiết bị được nhận diện và đã chứng minh quyền kiểm soát khóa của thiết bị đó**.

Kết quả này không tự trả lời các câu hỏi:

- Ai đang đăng nhập vào laptop?
- Người đó có phải nhân viên được cấp tài khoản hay không?
- Người đó đã xác thực gần đây chưa?
- Người đó có quyền xem hồ sơ, phê duyệt giao dịch hoặc truy cập dữ liệu đang yêu cầu không?
- Người đang sử dụng có phải chủ thể được phép dùng thiết bị hay chỉ đang mượn hoặc chiếm quyền điều khiển thiết bị?

Đây là ranh giới cốt lõi cần giữ khi thiết kế hệ thống.

## 2. Phân biệt danh tính thiết bị và danh tính người dùng

Danh tính thiết bị mô tả một tài sản hoặc endpoint kỹ thuật. Danh tính người dùng mô tả một chủ thể con người hoặc tài khoản được hệ thống quản lý. Hai danh tính có thể liên kết trong một thời điểm, nhưng chúng có vòng đời và bằng chứng xác thực khác nhau.

| Thuộc tính | Danh tính thiết bị | Danh tính người dùng |
|---|---|---|
| Chủ thể | Laptop, điện thoại, máy chủ, thiết bị chuyên dụng | Nhân viên, khách hàng, quản trị viên, người vận hành |
| Bằng chứng điển hình | Chứng chỉ thiết bị và quyền kiểm soát khóa riêng | Passkey, chứng chỉ cá nhân, mật khẩu kết hợp MFA, phương thức của nhà cung cấp danh tính |
| Vòng đời | Đăng ký, cấp phát, gia hạn, thay thế, thu hồi, thanh lý | Tạo tài khoản, thay đổi vai trò, khóa tài khoản, nghỉ việc, khôi phục |
| Câu hỏi được trả lời | Endpoint nào đang kết nối? | Ai đang yêu cầu truy cập? |
| Rủi ro điển hình | Thiết bị thất lạc, khóa bị trích xuất, firmware hoặc hệ điều hành bị xâm nhập | Lộ thông tin xác thực, chiếm tài khoản, lừa đảo, phiên đăng nhập bị đánh cắp |
| Quyết định thường liên quan | Thiết bị có được quản lý và đáp ứng chính sách không? | Người dùng có được phép thực hiện hành động không? |

Ví dụ, một laptop được cấp chứng chỉ hợp lệ cho công ty. Buổi sáng nhân viên A đăng nhập, buổi chiều nhân viên B dùng cùng laptop. Chứng chỉ thiết bị vẫn như cũ trong cả hai phiên. Nếu hệ thống chỉ dựa vào chứng chỉ đó, hệ thống không có căn cứ để phân biệt A và B.

Một tình huống khác là máy tính tại quầy tiếp nhận. Chứng chỉ có thể xác nhận máy thuộc quầy tiếp nhận của tổ chức. Người vận hành tại quầy thay đổi theo ca làm việc. Hệ thống vẫn cần xác thực từng người và gắn hành động với tài khoản của người thực hiện.

## 3. Vì sao chứng chỉ thiết bị không xác thực được người đang sử dụng?

Có một số nguyên nhân độc lập. Chúng cần được đánh giá trong mô hình đe dọa thay vì gộp thành một giả định rằng thiết bị đáng tin thì người dùng cũng đáng tin.

### 3.1. Một thiết bị có thể có nhiều người dùng

Chứng chỉ thiết bị thường được cài ở cấp máy, kho chứng chỉ của hệ điều hành hoặc phần cứng bảo mật. Nhiều tài khoản trên cùng máy có thể cùng sử dụng kết nối được xác thực bằng chứng chỉ đó.

Do vậy, danh tính thiết bị không phân biệt được các cá nhân. Muốn ghi nhận người thực hiện hành động, ứng dụng cần có bằng chứng xác thực gắn với từng tài khoản người dùng.

### 3.2. Thiết bị có thể bị mượn, thất lạc hoặc chiếm quyền điều khiển

Chứng chỉ vẫn có thể hợp lệ sau khi thiết bị bị lấy khỏi người sở hữu. Nếu khóa riêng có thể được sử dụng mà không cần xác nhận sự hiện diện của người dùng, người cầm thiết bị có thể tạo kết nối mang danh tính thiết bị.

Ngay cả khi khóa riêng không thể xuất ra khỏi phần cứng, phần mềm độc hại chạy trên thiết bị có thể tìm cách yêu cầu phần cứng thực hiện thao tác ký. Khả năng chống trích xuất khóa giúp bảo vệ khóa, nhưng không tự chứng minh rằng người hợp pháp đang điều khiển thiết bị.

### 3.3. Chứng chỉ không chứng minh trạng thái đăng nhập hiện tại

Chứng chỉ có thể có hiệu lực trong nhiều tháng hoặc theo chu kỳ gia hạn của tổ chức. Nó không tự thay đổi khi người dùng đăng xuất khỏi hệ điều hành, đổi ca trực hoặc tài khoản bị khóa.

Nếu ứng dụng xem một chứng chỉ còn hiệu lực là bằng chứng cho một phiên người dùng mới, nó đã sử dụng tín hiệu thiết bị vượt quá phạm vi mà tín hiệu đó chứng minh.

### 3.4. Thuộc tính trong chứng chỉ phụ thuộc chính sách cấp phát

Trường Subject hoặc Subject Alternative Name (SAN) chỉ có ý nghĩa theo cách CA phát hành và hệ thống xác minh ánh xạ chúng. Một tên máy, mã tài sản hay URI thiết bị không trở thành danh tính người dùng chỉ vì ứng dụng đọc được chuỗi đó.

Không nên suy ra danh tính con người từ tên thiết bị, địa chỉ IP, tên máy chủ hoặc một trường CN tùy ý. Hệ thống phải xác minh chứng chỉ theo chuỗi tin cậy, mục đích sử dụng, định danh được phép và quy tắc ánh xạ đã công bố.

## 4. Phân biệt ba kết quả xác thực thường bị nhầm lẫn

Một thiết kế rõ ràng cần phân biệt ba câu hỏi sau:

1. **Xác thực thiết bị:** thiết bị nào đang kết nối và có bằng chứng kiểm soát khóa hợp lệ không?
2. **Xác thực người dùng:** ai đang yêu cầu thao tác và bằng chứng danh tính người đó có hợp lệ không?
3. **Đánh giá quyền truy cập:** danh tính đã xác thực có được phép thực hiện hành động trên tài nguyên này trong ngữ cảnh hiện tại không?

Ví dụ, chứng chỉ thiết bị xác định laptop D-104. Người dùng đăng nhập bằng passkey và được nhà cung cấp danh tính xác nhận là tài khoản U-27. Hệ thống sau đó kiểm tra U-27 có quyền truy cập hồ sơ cụ thể hay không, đồng thời xác nhận D-104 còn được quản lý và đáp ứng chính sách thiết bị.

Kết quả có thể là:

- Thiết bị hợp lệ, người dùng hợp lệ, quyền phù hợp: cho phép.
- Thiết bị hợp lệ, người dùng chưa xác thực: yêu cầu đăng nhập.
- Người dùng hợp lệ nhưng thiết bị bị thu hồi hoặc không đạt chính sách: từ chối hoặc yêu cầu quy trình khắc phục.
- Cả hai danh tính hợp lệ nhưng người dùng không có quyền trên tài nguyên: từ chối thao tác.

Xác thực thành công không đồng nghĩa được cấp mọi quyền. Quyết định cuối cùng còn phụ thuộc authorization, chính sách tài nguyên và ngữ cảnh.

## 5. Kết hợp xác thực thiết bị với xác thực người dùng

Một quy trình thông dụng có thể chia thành các bước sau:

1. **Thiết lập kết nối và xác thực thiết bị.** Client trình chứng chỉ thiết bị. Máy chủ kiểm tra chuỗi chứng chỉ đến CA tin cậy, thời hạn, chữ ký, mục đích sử dụng, định danh thiết bị và trạng thái thu hồi theo chính sách.
2. **Gắn kết nối với principal thiết bị.** Hệ thống ánh xạ chứng chỉ đã xác minh đến một định danh thiết bị nội bộ. Không dùng nguyên chuỗi do client tự khai báo làm danh tính đã tin cậy.
3. **Yêu cầu xác thực người dùng.** Người dùng đăng nhập bằng phương thức phù hợp, chẳng hạn passkey, phương thức MFA của tổ chức hoặc chứng chỉ cá nhân có xác minh người dùng.
4. **Xác minh bằng chứng người dùng.** Hệ thống kiểm tra kết quả từ thành phần xác thực hoặc nhà cung cấp danh tính, bao gồm issuer, audience, thời điểm xác thực, trạng thái tài khoản và các yêu cầu bảo đảm cần thiết.
5. **Liên kết hai danh tính trong phiên.** Phiên ứng dụng lưu principal người dùng và principal thiết bị đã xác minh cùng các thuộc tính cần thiết như thời điểm xác thực, mức bảo đảm và chính sách áp dụng.
6. **Đánh giá quyền cho từng yêu cầu.** Hệ thống xét người dùng, thiết bị, tài nguyên, hành động, rủi ro và trạng thái phiên trước khi cho phép.

Có thể hình dung luồng tổng quát như sau:

```mermaid
sequenceDiagram
    participant U as Người sử dụng
    participant C as Thiết bị
    participant S as Ứng dụng / Máy chủ
    participant I as Nhà cung cấp danh tính
    participant P as Bộ quyết định chính sách

    U->>C: Mở ứng dụng
    C->>S: Thiết lập TLS và trình chứng chỉ thiết bị
    S->>S: Xác minh chứng chỉ và ánh xạ thiết bị
    S-->>C: Thiết bị được nhận diện
    C->>S: Yêu cầu đăng nhập người dùng
    S->>I: Chuyển yêu cầu xác thực
    I->>U: Thử thách xác thực người dùng
    U->>I: Hoàn thành passkey / MFA
    I-->>S: Kết quả xác thực người dùng
    S->>P: Đánh giá user + device + resource + action
    P-->>S: Quyết định cho phép hoặc từ chối
    S-->>C: Tạo phiên phù hợp hoặc báo từ chối
```

Trong thực tế, bước xác thực người dùng có thể diễn ra trong ứng dụng, qua giao thức liên kết danh tính hoặc thông qua hệ thống đăng nhập một lần (SSO). Điều quan trọng là kết quả xác thực người dùng phải được xác minh độc lập và gắn với phiên ứng dụng đang xử lý yêu cầu.

## 6. Chọn phương thức xác thực người dùng phù hợp

Phương thức xác thực cần phù hợp với mức độ rủi ro, khả năng triển khai và trải nghiệm người dùng. Chứng chỉ thiết bị có thể là một tín hiệu bổ sung để đánh giá ngữ cảnh, nhưng không nên được tính như một yếu tố xác thực người dùng nếu nó chỉ đại diện cho máy.

| Phương thức | Bằng chứng chính | Điểm cần lưu ý |
|---|---|---|
| Passkey / FIDO2 | Người dùng kiểm soát credential và hoàn thành xác minh người dùng theo cơ chế của authenticator | Cần kiểm tra origin, challenge, RP ID và kết quả xác minh; mức bảo đảm phụ thuộc authenticator và chính sách |
| Chứng chỉ cá nhân trên thẻ thông minh | Khóa cá nhân được cấp cho người dùng; thao tác thường được bảo vệ bằng PIN hoặc xác minh người dùng | Cần bảo vệ thẻ, PIN, quy trình cấp phát, thu hồi và xác minh người dùng thực sự đang sử dụng thẻ |
| Mật khẩu kết hợp MFA | Thông tin bí mật và yếu tố bổ sung | Chống phishing và quản lý khôi phục tài khoản cần được xem xét |
| SSO qua nhà cung cấp danh tính | Assertion hoặc token đã được issuer tin cậy phát hành sau xác thực | Phải xác minh chữ ký, issuer, audience, thời hạn, nonce/state và mức xác thực theo giao thức |

### Chứng chỉ cá nhân khác chứng chỉ thiết bị

Một chứng chỉ có thể được cấp cho cá nhân thay vì thiết bị. Ví dụ, chứng chỉ trên thẻ thông minh có thể ánh xạ đến tài khoản nhân viên. Khi đó, chứng chỉ có thể tham gia vào xác thực người dùng nếu hệ thống chứng minh người đó kiểm soát khóa cá nhân theo chính sách.

Tuy vậy, chỉ thấy một chứng chỉ cá nhân chưa chắc đã chứng minh đúng người đang hiện diện. Nếu thẻ và PIN được chia sẻ, mượn hoặc bị đánh cắp, người khác có thể sử dụng chúng. Vì vậy, chính sách có thể yêu cầu PIN, xác minh sự hiện diện, khóa phần cứng, kiểm soát thiết bị đọc và quy trình xử lý mất thẻ.

Cần phân biệt:

- Chứng chỉ thiết bị: khóa đại diện cho thiết bị hoặc endpoint.
- Chứng chỉ người dùng: khóa được cấp và ánh xạ đến một cá nhân.
- Xác minh người dùng tại authenticator: bước xác nhận người đang sử dụng credential, ví dụ PIN hoặc sinh trắc học theo chính sách authenticator.

Ba khái niệm này có thể kết hợp nhưng không thể tự động thay thế nhau.

## 7. Ràng buộc phiên với cả người dùng và thiết bị

Sau khi xác thực thành công, ứng dụng nên tạo một phiên có ngữ cảnh rõ ràng. Phiên có thể ghi nhận tối thiểu:

- Định danh người dùng đã được xác minh.
- Định danh thiết bị đã được xác minh.
- Nhà cung cấp danh tính hoặc issuer có thẩm quyền.
- Thời điểm xác thực người dùng và mức bảo đảm đạt được.
- Thời điểm tạo phiên, thời hạn và thời điểm cần xác thực lại.
- Các thuộc tính thiết bị cần cho chính sách, chẳng hạn trạng thái quản lý hoặc mức tuân thủ.

Mỗi yêu cầu cần được kiểm tra với phiên và chính sách hiện tại. Không nên chỉ dựa vào cookie hoặc token tồn tại lâu mà bỏ qua trạng thái tài khoản, thu hồi thiết bị hoặc thay đổi quyền.

### Thiết bị dùng chung

Với thiết bị dùng chung, phiên người dùng phải được tách biệt:

- Mỗi người dùng đăng nhập bằng tài khoản của mình.
- Khi đăng xuất, token và dữ liệu phiên của người dùng trước phải được xóa hoặc vô hiệu hóa theo thiết kế.
- Người tiếp theo phải xác thực bằng danh tính riêng.
- Không lưu thông tin xác thực người dùng ở vùng dùng chung mà người khác có thể đọc.
- Có thể yêu cầu khóa màn hình hoặc xác thực lại khi chuyển người dùng hoặc khi phiên không hoạt động quá thời gian quy định.

Chứng chỉ thiết bị vẫn có thể tồn tại trên máy dùng chung. Nó chỉ giúp ứng dụng biết endpoint thuộc nhóm thiết bị nào; nó không được dùng để kế thừa phiên người dùng trước.

### Xác thực lại cho thao tác nhạy cảm

Một phiên đã đăng nhập không phải bằng chứng vĩnh viễn cho mọi hành động. Các thao tác như phê duyệt thanh toán, thay đổi thông tin bảo mật, cấp quyền quản trị hoặc xuất dữ liệu nhạy cảm có thể yêu cầu xác thực lại.

Chính sách xác thực lại nên xét:

- Thời gian kể từ lần xác thực người dùng gần nhất.
- Mức bảo đảm của phương thức đã sử dụng.
- Mức độ nhạy cảm của hành động.
- Tín hiệu rủi ro hoặc thay đổi thiết bị.
- Yêu cầu xác minh người dùng hiện diện tại thời điểm thực hiện.

Nếu chỉ kiểm tra chứng chỉ thiết bị còn hiệu lực, hệ thống có thể cho phép một người cầm thiết bị đã đăng nhập thực hiện thao tác quan trọng mà không xác minh danh tính hoặc ý định của người đó.

## 8. Bảo vệ khóa riêng và vòng đời chứng chỉ thiết bị

Xác thực thiết bị chỉ đáng tin khi quy trình cấp và quản lý chứng chỉ được kiểm soát. Một số nguyên tắc quan trọng:

**Cấp phát và đăng ký**

- Chỉ cấp chứng chỉ sau khi xác minh thiết bị thuộc tổ chức hoặc đáp ứng quy trình đăng ký.
- Liên kết chứng chỉ với mã định danh thiết bị trong kho quản lý tài sản.
- Giới hạn mục đích sử dụng khóa, chẳng hạn client authentication, theo chính sách.
- Ghi nhận issuer, thời gian cấp, thời hạn, chủ thể quản lý và quy trình gia hạn.

**Bảo vệ khóa**

- Ưu tiên lưu khóa riêng trong TPM, secure element hoặc phần cứng bảo mật tương đương khi nền tảng hỗ trợ.
- Đánh giá khóa có thể xuất ra hay không và ai có thể yêu cầu thiết bị ký.
- Áp dụng quyền truy cập tối thiểu đối với kho khóa và dịch vụ sử dụng khóa.
- Theo dõi các yêu cầu ký bất thường, lỗi xác thực và dấu hiệu phần mềm độc hại.

Khóa không xuất được giúp giảm nguy cơ sao chép khóa sang thiết bị khác, nhưng không đảm bảo hệ điều hành đang sạch hoặc người sử dụng là chủ thiết bị. Cần kết hợp kiểm soát thiết bị và xác thực người dùng.

**Gia hạn, thu hồi và thanh lý**

- Gia hạn trước khi chứng chỉ hết hạn theo quy trình có kiểm soát.
- Thu hồi hoặc vô hiệu hóa danh tính thiết bị khi mất, bị đánh cắp, thanh lý hoặc không còn được phép kết nối.
- Có quy trình xử lý khi khóa bị lộ hoặc nghi bị lạm dụng.
- Cập nhật trạng thái thiết bị trong hệ thống quản lý và chính sách truy cập.
- Kiểm tra cơ chế CRL, OCSP hoặc nguồn trạng thái thu hồi phù hợp với kiến trúc và yêu cầu sẵn sàng.

Việc thu hồi chứng chỉ thiết bị không tự động khóa tài khoản người dùng đã đăng nhập trên các thiết bị khác. Ngược lại, khóa tài khoản người dùng cũng không tự thu hồi chứng chỉ của thiết bị. Hai vòng đời phải được xử lý độc lập và phối hợp khi có sự cố.

## 9. Những sai lầm thiết kế thường gặp

| Sai lầm | Rủi ro | Cách xử lý |
|---|---|---|
| Coi chứng chỉ thiết bị là danh tính người dùng | Không phân biệt được người dùng chung máy hoặc người chiếm quyền thiết bị | Xác thực người dùng riêng và gắn hai principal vào phiên |
| Dùng tên máy hoặc CN làm user ID | Định danh sai, ánh xạ không đáng tin | Xác minh SAN và ánh xạ theo kho đăng ký có thẩm quyền |
| Cho rằng khóa nằm trong TPM là đủ | Phần mềm độc hại vẫn có thể yêu cầu ký; người cầm máy có thể không hợp pháp | Bổ sung xác minh người dùng, trạng thái thiết bị và bảo vệ phiên |
| Cho rằng chứng chỉ còn hạn nghĩa là thiết bị vẫn an toàn | Chứng chỉ chưa hết hạn nhưng thiết bị có thể mất hoặc bị xâm nhập | Kiểm tra thu hồi và trạng thái quản lý thiết bị |
| Dùng chung một tài khoản trên kiosk hoặc máy trạm | Không quy trách nhiệm được hành động cho cá nhân | Tài khoản riêng, xác thực theo ca hoặc mỗi phiên và ghi nhật ký theo user |
| Coi đăng nhập thành công là cấp quyền | Người dùng có thể truy cập vượt quyền | Kiểm tra authorization cho từng tài nguyên và hành động |
| Giữ phiên vô thời hạn vì TLS đã xác thực thiết bị | Người khác có thể dùng phiên còn mở | Giới hạn thời gian, đăng xuất, khóa phiên và xác thực lại |

## 10. Nhật ký và khả năng truy vết

Khi cần điều tra, nhật ký phải phân biệt ai đã xác thực và thiết bị nào được sử dụng. Một bản ghi sự kiện hữu ích có thể bao gồm:

- User principal đã xác thực và nguồn xác thực.
- Device principal đã xác minh và chứng chỉ hoặc mã định danh chứng chỉ liên quan.
- Kết quả xác thực thiết bị và người dùng.
- Thời điểm, ứng dụng, tài nguyên và hành động.
- Quyết định chính sách: cho phép, từ chối hoặc yêu cầu xác thực bổ sung.
- Lý do từ chối hoặc tín hiệu rủi ro đã kích hoạt chính sách.

Không ghi khóa riêng, mật khẩu, PIN, token bí mật hoặc dữ liệu xác thực nhạy cảm vào log. Khi lưu dấu vết chứng chỉ, chỉ ghi thông tin định danh cần thiết theo chính sách bảo mật và thời hạn lưu trữ.

Nếu chỉ ghi “client certificate valid” mà không ghi user principal, hệ thống có thể chứng minh một thiết bị đã kết nối nhưng không thể quy trách nhiệm đáng tin cậy cho cá nhân đã thực hiện hành động.

## 11. Kiểm thử các ranh giới tin cậy

Kiểm thử không nên dừng ở trường hợp chứng chỉ hợp lệ và đăng nhập thành công. Cần kiểm tra các tình huống mà danh tính thiết bị và danh tính người dùng không còn đồng nhất:

| Tình huống | Kết quả mong đợi |
|---|---|
| Thiết bị hợp lệ, chưa có người dùng đăng nhập | Chỉ xác nhận thiết bị; yêu cầu xác thực người dùng trước khi truy cập chức năng cần danh tính người |
| Thiết bị hợp lệ, người dùng A đăng nhập | Phiên gắn user A với device đã xác minh |
| Người dùng A đăng xuất, người dùng B sử dụng cùng thiết bị | B phải xác thực bằng tài khoản riêng; không kế thừa phiên A |
| Chứng chỉ thiết bị hết hạn hoặc bị thu hồi | Từ chối hoặc áp dụng quy trình khắc phục theo chính sách thiết bị |
| Người dùng bị khóa nhưng chứng chỉ thiết bị còn hợp lệ | Không tạo phiên người dùng mới |
| Người dùng hợp lệ trên thiết bị không đạt chính sách | Từ chối hoặc giới hạn theo chính sách; không bỏ qua trạng thái thiết bị |
| Người dùng hợp lệ nhưng không có quyền trên tài nguyên | Từ chối hành động ở bước authorization |
| Phiên quá hạn hoặc thao tác yêu cầu xác thực lại | Yêu cầu xác thực người dùng lại |
| Thiết bị mất sau khi đã đăng nhập | Thu hồi hoặc chặn thiết bị, vô hiệu hóa phiên liên quan theo khả năng hệ thống |
| Chứng chỉ có SAN không ánh xạ đến thiết bị đã đăng ký | Từ chối ánh xạ hoặc chuyển sang quy trình đăng ký có kiểm soát |

Ngoài kiểm thử chức năng, cần thử nghiệm:

- Chứng chỉ từ CA không được tin cậy.
- Chứng chỉ sai mục đích sử dụng hoặc sai định danh.
- Chứng chỉ hợp lệ về chữ ký nhưng đã bị thu hồi.
- Khóa riêng bị lộ hoặc thiết bị bị sao chép cấu hình.
- Người dùng đăng xuất trong khi một yêu cầu đang chạy.
- Tài khoản bị khóa hoặc quyền thay đổi khi phiên còn hoạt động.
- Token hoặc cookie bị phát lại từ thiết bị khác.
- Nhiều người dùng lần lượt đăng nhập trên cùng một máy.

Kết quả kiểm thử phải chứng minh rằng hệ thống không biến một tín hiệu tin cậy của thiết bị thành bằng chứng danh tính con người.

## 12. Khung quyết định khi thiết kế

Trước khi đưa xác thực chứng chỉ vào một hệ thống, hãy xác định rõ:

1. **Chứng chỉ đại diện cho ai hoặc cái gì?** Thiết bị, workload, dịch vụ hay cá nhân? Chính sách CA và ánh xạ danh tính phải trả lời được câu hỏi này.
2. **Bằng chứng quyền kiểm soát khóa được tạo ra thế nào?** Khóa lưu ở đâu, có thể xuất ra không, ai có thể yêu cầu ký và có cần xác minh người dùng hiện diện không?
3. **Ai đang yêu cầu thao tác?** Hệ thống xác thực người dùng bằng phương thức nào và kiểm tra trạng thái tài khoản ra sao?
4. **Hai danh tính được liên kết trong phiên nào?** Có tách biệt người dùng trên thiết bị dùng chung không? Có hết hạn và xác thực lại không?
5. **Quyền truy cập được quyết định ở đâu?** Hệ thống có xét user, device, resource, action và rủi ro không?
6. **Khi một danh tính bị thu hồi thì điều gì xảy ra?** Thu hồi chứng chỉ, khóa tài khoản, vô hiệu hóa phiên và ghi nhận sự cố có phối hợp hay không?

Một thiết kế an toàn thường giữ hai principal riêng biệt và kết hợp chúng trong quyết định chính sách. Cách này giúp hệ thống biết thiết bị nào được sử dụng, ai đang sử dụng, và hành động cụ thể có được phép hay không.

## Kết luận

Chứng chỉ thiết bị là bằng chứng hữu ích để nhận diện endpoint và xác minh quyền kiểm soát khóa riêng. Nó không tự chứng minh danh tính của người đang sử dụng endpoint. Trong môi trường có thiết bị dùng chung, thiết bị thất lạc hoặc nguy cơ chiếm quyền điều khiển, sự phân biệt này đặc biệt quan trọng.

Hãy xác thực thiết bị và người dùng bằng các bằng chứng phù hợp với từng chủ thể, liên kết hai danh tính trong phiên có thời hạn, rồi đánh giá quyền theo tài nguyên và hành động. Khi đó chứng chỉ phát huy đúng vai trò của nó trong kiến trúc xác thực mà không tạo ra cảm giác an toàn sai rằng thiết bị hợp lệ đồng nghĩa người sử dụng cũng hợp lệ.
