# Thông báo lỗi rõ ràng

Trong một luồng xác thực mật khẩu, thông báo lỗi giúp người dùng biết bước tiếp theo cần làm. Tuy nhiên, mỗi thông tin hiển thị cũng có thể tiết lộ dữ liệu cho người đang dò tìm tài khoản. Một thông báo như “Tài khoản không tồn tại” giúp người dùng hiểu nhanh, nhưng cũng cho kẻ tấn công biết địa chỉ email nào đã đăng ký. Một thông báo quá chung như “Có lỗi xảy ra” lại khiến người dùng không biết nên sửa mật khẩu, chờ hệ thống hay liên hệ hỗ trợ.

Thiết kế tốt cần cân bằng khả năng hướng dẫn với việc bảo vệ thông tin xác thực. Giao diện nên đưa ra hành động hữu ích, còn chi tiết nội bộ như trạng thái tài khoản, thuật toán KDF, tham số hash, lỗi thư viện và nguyên nhân hệ thống cần được giữ trong log có kiểm soát.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Thiết kế thông báo phù hợp cho đăng nhập, đăng ký, đổi mật khẩu và khôi phục tài khoản.
- Hạn chế rò rỉ sự tồn tại của tài khoản và thông tin về password hash.
- Phân biệt lỗi do người dùng, giới hạn bảo vệ và lỗi vận hành nội bộ.
- Viết phản hồi API nhất quán để giao diện có thể hướng dẫn người dùng an toàn.
- Cung cấp hướng dẫn đặt mật khẩu rõ ràng, dễ tiếp cận và tương thích với password manager.
- Kiểm tra thông báo, thời gian phản hồi và hành vi lỗi trong các luồng xác thực.

## Nguyên tắc thiết kế thông báo

Một thông báo tốt cần đáp ứng bốn yêu cầu:

1. **Đúng với điều người dùng có thể làm:** hướng dẫn sửa dữ liệu, thử lại sau hoặc dùng kênh hỗ trợ phù hợp.
2. **Không tiết lộ bí mật:** không xác nhận tài khoản tồn tại, không hiển thị password hash, salt, pepper hoặc chi tiết nội bộ của KDF.
3. **Nhất quán:** cùng một tình huống bảo mật nên có phản hồi tương đương trên giao diện, API và các biến thể luồng đăng nhập.
4. **Có thể hành động:** nếu cần thử lại, đổi mật khẩu hoặc liên hệ hỗ trợ, thông báo phải chỉ ra bước tiếp theo và thời điểm thích hợp.

Nên phân biệt nội dung hiển thị cho người dùng với thông tin chẩn đoán dành cho đội vận hành. Hai lớp này phục vụ mục đích khác nhau và cần được thiết kế riêng.

| Lớp thông tin | Người nhận | Ví dụ |
|---|---|---|
| Thông báo giao diện | Người dùng cuối | “Thông tin đăng nhập chưa chính xác. Hãy kiểm tra và thử lại.” |
| Mã lỗi API ổn định | Ứng dụng client | AUTHENTICATION_FAILED |
| Log vận hành | Nhóm được phân quyền | Kết quả verify, profile ID, request ID, mã lỗi nội bộ |
| Audit/security event | Nhóm bảo mật | Tần suất thử, quyết định rate limit, sự kiện reset hoặc revoke |

Thông báo giao diện không nên sao chép nguyên văn exception hoặc log nội bộ. Mã lỗi API cũng không nên chứa username, email, password, chuỗi hash hoặc nguyên nhân chi tiết có thể dùng để phân loại tài khoản.

## Thông báo khi đăng nhập thất bại

### Không tiết lộ tài khoản có tồn tại hay không

Giả sử endpoint đăng nhập nhận email và mật khẩu. Có ít nhất hai trường hợp khác nhau trong hệ thống:

- Không tìm thấy tài khoản tương ứng.
- Có tài khoản nhưng mật khẩu không khớp.

Nếu giao diện trả về “Email chưa đăng ký” cho trường hợp đầu và “Sai mật khẩu” cho trường hợp thứ hai, người thử có thể dùng endpoint để thu thập danh sách tài khoản hợp lệ. Đây là rò rỉ thông tin tài khoản (account enumeration).

Một phản hồi phù hợp là dùng cùng nội dung cho cả hai trường hợp:

> Thông tin đăng nhập chưa chính xác. Hãy kiểm tra email và mật khẩu rồi thử lại.

Có thể cung cấp liên kết “Quên mật khẩu?” bên dưới. Liên kết này cần dẫn tới luồng khôi phục có phản hồi không tiết lộ tài khoản tồn tại.

Không nên dùng các câu như:

- “Không tìm thấy email này.”
- “Tài khoản chưa được tạo.”
- “Mật khẩu sai đối với tài khoản hợp lệ.”
- “Tài khoản đã tồn tại nhưng đang bị khóa.”

Những câu này tiết lộ trạng thái tài khoản. Nếu người dùng cần trợ giúp với tài khoản bị khóa hoặc chưa xác minh, hãy xử lý qua một luồng hỗ trợ có xác minh danh tính, hoặc thông báo chung kèm hướng dẫn liên hệ hỗ trợ mà không tiết lộ trạng thái cho người chưa được xác thực.

### Đồng nhất nội dung và hành vi phản hồi

Chỉ dùng cùng câu chữ chưa chắc đã đủ. Nếu tài khoản tồn tại thì ứng dụng chạy Argon2id, còn tài khoản không tồn tại thì trả về ngay lập tức, người thử vẫn có thể phân biệt qua thời gian phản hồi.

Một số hệ thống dùng dummy hash: khi không tìm thấy tài khoản, ứng dụng chạy một phép xác minh giả với profile tương đương trước khi trả lỗi chung. Cách này giúp giảm chênh lệch thời gian giữa hai trường hợp. Dummy hash phải được tạo trước bằng profile được phê duyệt, không tạo mới mỗi request, và chi phí của nó phải được tính vào ngân sách tài nguyên.

Pseudo-code minh họa:

~~~text
login(identifier, password):
    account = lookup_account(identifier)

    if account exists:
        verifier = account.password_hash
    else:
        verifier = configured_dummy_verifier

    verified = verify_password(password, verifier)

    if account does not exist or not verified:
        return generic_authentication_failure

    if account.requires_rehash:
        upgrade_hash_after_successful_verification(account, password)

    return authenticated_session
~~~

Đây là mô hình khái niệm. Trong triển khai thực tế, phải xử lý thêm lỗi database, giới hạn tham số verifier, timeout, rate limit, trạng thái xác minh danh tính và các chính sách session. Không được coi lỗi khi chạy KDF là kết quả xác minh thành công.

Dummy verify làm tăng tải trên endpoint đăng nhập. Vì vậy, phải giới hạn request trước khi chạy KDF, giới hạn số phép verify đồng thời và theo dõi riêng số phép verify giả. Không tạo dummy hash yếu hoặc bỏ qua phép verify trong lúc hệ thống quá tải.

### Tránh tiết lộ trạng thái tài khoản qua mã HTTP hoặc cấu trúc JSON

Nếu trường hợp tài khoản không tồn tại trả 404, còn mật khẩu sai trả 401, client và người quan sát có thể phân biệt hai trường hợp. Với endpoint đăng nhập công khai, thường nên dùng cùng status code và cấu trúc phản hồi cho lỗi xác thực không thành công.

Ví dụ:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
~~~

~~~json
{
  "code": "AUTHENTICATION_FAILED",
  "message": "Thông tin đăng nhập chưa chính xác.",
  "request_id": "req-7f3a2c1"
}
~~~

Không đưa trường như account_exists, user_status hoặc hash_algorithm vào phản hồi. Request ID chỉ dùng để tra cứu log và không được chứa thông tin cá nhân.

Có thể trả các lỗi riêng cho những tình huống không tiết lộ trạng thái tài khoản, ví dụ request thiếu trường, định dạng email không hợp lệ hoặc bị giới hạn tốc độ. Tuy nhiên, không nên để mã lỗi phụ thuộc vào việc tài khoản có tồn tại hay không.

## Thông báo cho các luồng xác thực khác nhau

Không phải mọi lỗi trong hệ thống password hashing đều xảy ra ở đăng nhập. Mỗi luồng có bối cảnh và bước tiếp theo khác nhau.

### Đăng ký tài khoản

Khi người dùng đăng ký, email hoặc username có thể đã được sử dụng. Nếu chính sách yêu cầu tránh account enumeration, phản hồi công khai không nên xác nhận tài khoản đã tồn tại.

Một cách diễn đạt có thể là:

> Nếu địa chỉ email này đủ điều kiện đăng ký, bạn sẽ nhận được hướng dẫn tiếp theo. Hãy kiểm tra hộp thư của mình.

Hệ thống có thể gửi email xác minh hoặc hướng dẫn đăng nhập/khôi phục cho địa chỉ đã đăng ký. Nội dung email phải được thiết kế để không cho phép người nhận lợi dụng liên kết nhằm chiếm quyền tài khoản. Luồng đăng ký cần rate limit và bảo vệ chống gửi email hàng loạt.

Nếu sản phẩm chủ động công khai tính duy nhất của username, cần đánh giá rủi ro enumeration và có biện pháp giảm thiểu phù hợp. Quyết định này phải nhất quán với threat model và yêu cầu riêng tư của sản phẩm.

### Mật khẩu không đáp ứng chính sách

Khi người dùng đang tạo hoặc đổi mật khẩu, có thể cung cấp phản hồi cụ thể vì họ đang chủ động thiết lập bí mật mới. Thông báo nên giải thích điều kiện cần đáp ứng và giúp người dùng sửa ngay tại chỗ.

Ví dụ:

> Mật khẩu chưa đạt độ dài tối thiểu. Hãy dùng một cụm từ dài hơn, dễ nhớ.

Nếu hệ thống kiểm tra mật khẩu phổ biến hoặc mật khẩu đã bị lộ, có thể thông báo:

> Mật khẩu này xuất hiện trong danh sách mật khẩu đã biết là không an toàn. Hãy chọn một mật khẩu khác.

Không hiển thị mật khẩu người dùng đã nhập trong thông báo, log hoặc URL. Không biến phản hồi thành một danh sách quy tắc phức tạp không cần thiết. Chính sách nên khuyến khích mật khẩu dài, độc nhất và hỗ trợ password manager; tránh ép buộc quy tắc thành phần tùy tiện nếu không có căn cứ.

Các quy tắc phải được kiểm tra ở server. Kiểm tra phía client chỉ giúp phản hồi sớm và cải thiện trải nghiệm; nó không thay thế validation phía server.

### Đổi mật khẩu

Khi người dùng đã đăng nhập và chủ động đổi mật khẩu, giao diện có thể phân biệt lỗi xác minh mật khẩu hiện tại với lỗi chính sách mật khẩu mới. Tuy nhiên, không được hiển thị mật khẩu hiện tại hoặc giá trị bí mật trong thông báo.

Ví dụ:

| Tình huống | Thông báo phù hợp |
|---|---|
| Mật khẩu hiện tại không khớp | “Mật khẩu hiện tại chưa chính xác. Hãy kiểm tra và thử lại.” |
| Mật khẩu mới quá ngắn | “Mật khẩu mới chưa đạt độ dài tối thiểu. Hãy dùng một cụm từ dài hơn.” |
| Mật khẩu mới bị từ chối bởi kiểm tra mật khẩu phổ biến | “Hãy chọn mật khẩu khác chưa xuất hiện trong danh sách mật khẩu không an toàn.” |
| Mật khẩu mới trùng mật khẩu hiện tại và chính sách không cho phép | “Hãy chọn một mật khẩu khác với mật khẩu hiện tại.” |
| Phiên đăng nhập hết hạn | “Phiên làm việc đã hết hạn. Hãy đăng nhập lại để tiếp tục.” |

Sau khi đổi mật khẩu thành công, thông báo cần nói rõ kết quả và các phiên khác có bị đăng xuất hay không, theo chính sách thực tế của hệ thống. Ví dụ: “Mật khẩu đã được cập nhật. Các phiên đăng nhập khác đã bị đăng xuất.” Chỉ hiển thị câu này nếu hệ thống thật sự đã revoke các phiên đó.

### Khôi phục mật khẩu

Endpoint yêu cầu reset không nên xác nhận email có tài khoản hay không. Dùng phản hồi chung:

> Nếu địa chỉ email này có tài khoản, chúng tôi sẽ gửi hướng dẫn đặt lại mật khẩu.

Sau đó, hệ thống chỉ gửi thông điệp phù hợp tới địa chỉ đã đăng ký. Không hiển thị reset token trên giao diện hoặc ghi token vào log.

Nếu người dùng nhập token không hợp lệ, đã hết hạn hoặc đã được sử dụng, có thể hiển thị cùng một thông báo:

> Liên kết đặt lại mật khẩu không còn hợp lệ. Hãy yêu cầu một liên kết mới.

Phản hồi này không cần phân biệt token chưa từng tồn tại, đã hết hạn hay đã được dùng. Các trạng thái chi tiết vẫn có thể được ghi nhận nội bộ bằng mã sự kiện an toàn.

### MFA và xác minh bổ sung

Nếu hệ thống yêu cầu xác minh đa yếu tố, thông báo cần hướng dẫn người dùng chọn phương thức hợp lệ, kiểm tra thời gian thiết bị hoặc dùng mã khôi phục. Không tiết lộ phương thức chưa đăng ký hoặc thông tin khôi phục của một tài khoản chưa được xác minh.

Ví dụ:

> Không thể xác minh mã này. Hãy kiểm tra mã mới nhất hoặc dùng phương thức khôi phục đã thiết lập.

Nếu người dùng thử quá nhiều lần, thông báo cần giải thích giới hạn và cách tiếp tục an toàn. Không công khai số lần thử còn lại nếu điều đó làm lộ chính sách chống tấn công có thể bị khai thác; quyết định cần dựa trên threat model.

## Thông báo khi hệ thống gặp lỗi KDF

Lỗi nội bộ của password hashing có thể xuất phát từ thư viện, cấu hình, bộ nhớ, timeout, secret manager hoặc dữ liệu verifier bị hỏng. Người dùng không cần biết chi tiết thuật toán hoặc tham số để tiếp tục.

| Tình huống nội bộ | Phản hồi giao diện | Thông tin vận hành cần ghi |
|---|---|---|
| KDF timeout hoặc worker bận | “Dịch vụ xác thực đang bận. Hãy thử lại sau ít phút.” | Mã lỗi, thời gian xử lý, queue depth, profile ID |
| Không cấp phát đủ bộ nhớ | “Hiện chưa thể hoàn tất đăng nhập. Hãy thử lại sau.” | Loại lỗi, memory pressure, instance, concurrency |
| Secret manager không truy cập được khi cần pepper | “Dịch vụ xác thực tạm thời không khả dụng.” | Secret ID/version, dependency status, lỗi truy cập đã làm sạch |
| Password hash không parse được | “Không thể hoàn tất xác minh. Hãy liên hệ bộ phận hỗ trợ nếu lỗi tiếp tục.” | Verifier format version, profile category, record reference giả danh hóa |
| Thuật toán hoặc phiên bản không hỗ trợ | “Không thể hoàn tất xác minh tài khoản. Hãy liên hệ hỗ trợ.” | Algorithm/version ID, release, parser result |
| Lỗi database khi đọc verifier | “Dịch vụ xác thực tạm thời không khả dụng.” | Database error class, query duration, request ID |
| Lỗi ghi hash mới trong rehash | Nếu xác minh thành công và chính sách cho phép, tiếp tục đăng nhập an toàn; nếu không, trả lỗi phù hợp | Rehash failure code, old/new profile ID, transaction result |

Điểm quan trọng là phân biệt **mật khẩu không khớp** với **không thể xác minh**. Nếu KDF bị timeout hoặc không đọc được verifier, ứng dụng không có bằng chứng để kết luận mật khẩu sai. Cũng không được bỏ qua verify hoặc tự động chấp nhận đăng nhập để tránh làm người dùng thất vọng.

Nếu xác minh mật khẩu thành công nhưng bước rehash thất bại, hệ thống có thể giữ verifier cũ và tiếp tục phiên đăng nhập theo chính sách đã được phê duyệt. Cần bảo đảm việc ghi hash mới là thao tác nâng cấp có kiểm soát, không làm mất verifier cũ khi cập nhật thất bại. Ghi nhận rehash failure để đội vận hành xử lý.

## Thông báo rate limit và bảo vệ chống dò đoán

Khi có quá nhiều lần thử, hệ thống có thể giới hạn theo nguồn, tài khoản, thiết bị hoặc toàn cục. Thông báo cần giúp người dùng hiểu vì sao phải chờ, nhưng không nên tiết lộ ngưỡng nội bộ chi tiết.

Ví dụ:

> Bạn đã thử đăng nhập quá nhiều lần. Hãy chờ một lúc rồi thử lại.

Nếu có thời gian chờ chính xác và hệ thống có thể bảo đảm, có thể hiển thị:

> Hãy thử lại sau khoảng 10 phút.

Không hiển thị bộ đếm như “Bạn còn 2 lần thử” nếu chính sách có thể bị dùng để tối ưu dò đoán. Cũng không khóa cứng tài khoản chỉ vì một nguồn liên tục gửi mật khẩu sai; kẻ tấn công có thể lợi dụng điều này để gây từ chối dịch vụ cho người dùng thật.

Với HTTP API, có thể dùng 429 Too Many Requests và Retry-After nếu đây là quyết định rate limit. Cấu trúc phản hồi nên chứa mã lỗi ổn định và thời gian retry phù hợp, nhưng không chứa trạng thái tồn tại của tài khoản.

Ví dụ:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 600
Content-Type: application/json
~~~

~~~json
{
  "code": "AUTH_RATE_LIMITED",
  "message": "Bạn đã thử đăng nhập quá nhiều lần. Hãy thử lại sau.",
  "retry_after_seconds": 600,
  "request_id": "req-a84d9f2"
}
~~~

Giá trị 600 giây chỉ là ví dụ. Thời gian thật phải lấy từ chính sách giới hạn và không nên được hardcode vào giao diện.

## Hướng dẫn tạo mật khẩu dễ hiểu và an toàn

Trải nghiệm đặt mật khẩu ảnh hưởng trực tiếp đến chất lượng bí mật người dùng chọn. Một form khó dùng có thể khiến người dùng chọn mật khẩu ngắn, tái sử dụng mật khẩu hoặc ghi mật khẩu vào nơi không an toàn.

### Đưa chính sách vào đúng thời điểm

Hiển thị yêu cầu trước hoặc trong lúc người dùng tạo mật khẩu. Không chờ tới khi gửi form mới trả về một lỗi chung không giải thích.

Ví dụ nội dung trợ giúp:

- Dùng mật khẩu dài và độc nhất cho tài khoản này.
- Có thể dùng một cụm từ gồm nhiều từ.
- Password manager được hỗ trợ; bạn có thể dán mật khẩu hoặc dùng chức năng tự điền.
- Không dùng lại mật khẩu của tài khoản khác.
- Nếu mật khẩu bị từ chối vì đã xuất hiện trong danh sách mật khẩu phổ biến hoặc bị lộ, hãy chọn một mật khẩu khác.

Nên hỗ trợ độ dài lớn theo giới hạn được thiết kế và kiểm thử. Không cắt ngắn mật khẩu âm thầm. Nếu có giới hạn tối đa vì lý do vận hành, thông báo trước và xử lý nhất quán ở đăng ký, đăng nhập, đổi mật khẩu và reset.

### Tránh quy tắc thành phần gây khó dùng

Các quy tắc kiểu “phải có một chữ hoa, một chữ thường, một chữ số và một ký tự đặc biệt” thường khiến người dùng tạo biến thể dễ đoán. Chính sách nên ưu tiên độ dài, tính độc nhất, kiểm tra mật khẩu phổ biến/bị lộ và MFA cho các tài khoản có rủi ro cao.

Nếu tổ chức vẫn có yêu cầu thành phần do quy định nội bộ, phải giải thích cụ thể, kiểm tra nhất quán và không áp dụng khác nhau giữa các luồng.

### Hỗ trợ Unicode và password manager

Mật khẩu có thể chứa dấu tiếng Việt, emoji, ký tự ngoài ASCII hoặc khoảng trắng. Cần xác định rõ cách xử lý encoding và normalization. Nếu ứng dụng chuẩn hóa Unicode, phải dùng cùng quy tắc khi tạo hash và xác minh, không thay đổi hành vi giữa các phiên bản mà không có migration.

Không tự động trim khoảng trắng đầu/cuối nếu người dùng có thể cố ý dùng chúng như một phần mật khẩu. Không loại bỏ ký tự đặc biệt hoặc thay thế ký tự. Thông báo lỗi cần tránh làm người dùng nghĩ rằng một ký tự hợp lệ đã bị bỏ đi.

Form mật khẩu nên cho phép paste và password manager autofill. Nút hiển thị/ẩn mật khẩu có thể hữu ích nhưng cần mặc định ẩn, có nhãn rõ ràng và không làm lộ giá trị trong log hoặc analytics.

### Hiển thị lỗi ngay tại trường liên quan

Nếu mật khẩu mới không đáp ứng chính sách, đặt thông báo gần trường mật khẩu và dùng liên kết trợ giúp hoặc danh sách điều kiện ngắn. Không chỉ dựa vào màu sắc để báo lỗi; thêm văn bản và trạng thái hỗ trợ screen reader.

Ví dụ:

**Ví dụ nội dung giao diện:**

~~~text
Mật khẩu mới
[••••••••••••••••]

Hãy dùng mật khẩu dài theo yêu cầu hiển thị trên biểu mẫu.
Bạn có thể dùng một cụm từ dài hoặc password manager.

[ Cập nhật mật khẩu ]
~~~

Nếu lỗi xảy ra, giữ lại các trường không nhạy cảm như email khi phù hợp, nhưng xóa hoặc không giữ giá trị mật khẩu trong state lâu hơn cần thiết. Không đưa mật khẩu vào query string, URL fragment, telemetry hoặc nội dung lỗi.

## Thiết kế phản hồi API ổn định

API nên có schema lỗi nhất quán để client hiển thị đúng thông báo và đội vận hành tra cứu được sự kiện.

Một cấu trúc tham khảo:

~~~json
{
  "code": "AUTHENTICATION_FAILED",
  "message": "Thông tin đăng nhập chưa chính xác.",
  "request_id": "req-7f3a2c1"
}
~~~

Các trường nên được kiểm soát:

| Trường | Mục đích | Lưu ý |
|---|---|---|
| code | Mã lỗi ổn định cho client | Không mã hóa trạng thái tài khoản |
| message | Nội dung có thể hiển thị hoặc thay bằng bản dịch client | Không chứa chi tiết KDF, hash hoặc exception |
| request_id | Liên kết với log nội bộ | Không chứa dữ liệu cá nhân |
| retry_after_seconds | Thời gian chờ khi rate limit | Chỉ có ở phản hồi giới hạn |
| field_errors | Lỗi validation cho form tạo/đổi mật khẩu | Chỉ dùng với dữ liệu người dùng có thể sửa |

Không nên trả stack trace, tên lớp exception, đường dẫn file, phiên bản thư viện hoặc cấu hình KDF. Các thông tin này có thể giúp người tấn công nhận diện môi trường và tìm cách khai thác.

Mã lỗi phải có ý nghĩa ổn định qua các phiên bản. Nếu client cần phân biệt lỗi mật khẩu mới không đạt chính sách với lỗi xác thực hiện tại, có thể dùng code riêng trong luồng đổi mật khẩu đã xác thực. Nhưng lỗi đăng nhập công khai cần giữ phản hồi chung cho tài khoản không tồn tại và mật khẩu sai.

## Log và telemetry hỗ trợ người dùng mà không làm lộ bí mật

Giao diện cần thông báo ngắn gọn; đội hỗ trợ cần đủ dữ liệu để tìm nguyên nhân. Có thể dùng request ID để liên kết phản hồi với log, cùng các trường đã chuẩn hóa:

- Timestamp và request ID.
- Endpoint và loại thao tác: login, register, password_change, reset hoặc rehash.
- Kết quả tổng quát: success, invalid_credentials, rate_limited hoặc internal_error.
- Profile ID/algorithm label nằm trong allowlist.
- Thời gian lookup, verify, rehash và tổng request.
- Quyết định rate limit và mã lỗi nội bộ ổn định.
- Phiên bản ứng dụng, instance hoặc deployment ID.

Không log password, password hash đầy đủ, salt, pepper, reset token, access token, refresh token hoặc session cookie. Tránh dùng email, username, IP hay account ID làm nhãn metric có cardinality không giới hạn. Nếu cần liên kết tài khoản qua nhiều sự kiện, dùng mã giả danh theo cơ chế được tổ chức phê duyệt và bảo vệ khóa HMAC.

Đội hỗ trợ nên tra cứu bằng request ID hoặc mã tham chiếu an toàn, không yêu cầu người dùng gửi mật khẩu, mã MFA hoặc reset link qua email/chat.

## Khả năng tiếp cận và bản địa hóa thông báo

Thông báo lỗi cần dễ hiểu với nhiều người dùng và công nghệ hỗ trợ:

- Dùng ngôn ngữ ngắn, câu trực tiếp và thuật ngữ quen thuộc.
- Đặt thông báo gần trường nhập liệu hoặc vùng kết quả liên quan.
- Dùng văn bản cùng với biểu tượng hoặc màu sắc; không dùng màu đơn độc.
- Đưa focus tới vùng lỗi phù hợp sau khi submit.
- Dùng aria-live hoặc cơ chế tương đương để screen reader đọc thông báo mới.
- Không tự động xóa thông báo trước khi người dùng có cơ hội đọc.
- Giữ nội dung thông báo nhất quán trên web, mobile và email.
- Không dịch mã lỗi API; dịch message theo locale ở lớp client hoặc dịch vụ thông báo.

Thông báo không nên đổ lỗi hoặc làm người dùng xấu hổ. Ví dụ “Bạn đã nhập sai quá nhiều lần” có thể được thay bằng “Bạn đã thử đăng nhập nhiều lần. Hãy chờ một lúc rồi thử lại.”

Khi nội dung cần bảo vệ tài khoản, có thể dùng thông báo chung nhưng vẫn cung cấp bước tiếp theo hữu ích. Tính nhất quán giữa các ngôn ngữ rất quan trọng: bản tiếng Việt không nên tiết lộ tài khoản tồn tại trong khi bản tiếng Anh lại dùng phản hồi chung.

## Ví dụ kiểm thử thông báo lỗi

Một bộ test nên kiểm tra cả nội dung, status code, thời gian và side effect. Ví dụ ma trận:

| Ca kiểm thử | Đầu vào/tình huống | Kỳ vọng giao diện/API |
|---|---|---|
| Đăng nhập với tài khoản không tồn tại | Identifier hợp lệ về định dạng, không có bản ghi | Thông báo chung, status và schema giống lỗi mật khẩu sai |
| Đăng nhập với mật khẩu sai | Tài khoản tồn tại, mật khẩu không khớp | Cùng phản hồi công khai với tài khoản không tồn tại |
| Đăng nhập đúng | Tài khoản và mật khẩu hợp lệ | Tạo phiên theo chính sách; không hiển thị hash/profile |
| Rate limit | Vượt giới hạn đã cấu hình | Thông báo chờ, 429/Retry-After theo hợp đồng API |
| KDF timeout | Worker không thể hoàn tất verify | Lỗi dịch vụ chung; không coi là mật khẩu sai hoặc đăng nhập thành công |
| Memory limit | KDF không cấp phát được bộ nhớ | Phản hồi dịch vụ tạm thời; log nội bộ có mã lỗi |
| Hash format lỗi | Verifier hỏng hoặc không hỗ trợ | Không xác thực; thông báo chung và sự kiện vận hành |
| Reset cho email chưa đăng ký | Không có tài khoản | Cùng phản hồi công khai với email đã đăng ký |
| Reset token hết hạn | Token đã quá hạn | Hướng dẫn yêu cầu liên kết mới, không tiết lộ trạng thái chi tiết |
| Mật khẩu mới quá ngắn | Không đáp ứng policy | Lỗi cụ thể gần trường mật khẩu |
| Mật khẩu phổ biến/bị lộ | Bộ kiểm tra từ chối | Hướng dẫn chọn mật khẩu khác, không ghi mật khẩu vào log |
| Unicode và password manager | Mật khẩu có dấu, emoji hoặc paste | Dữ liệu được xử lý nhất quán, không bị trim/cắt âm thầm |

### Kiểm tra account enumeration

Có thể dùng hai nhóm request với cùng định dạng:

- Nhóm A: identifier không tồn tại.
- Nhóm B: identifier tồn tại nhưng mật khẩu sai.

So sánh:

- HTTP status code.
- Response body và độ dài phản hồi.
- Header, cookie và redirect.
- Thời gian phản hồi ở nhiều lần thử.
- Số lần gọi KDF, rate limit và side effect.
- Email hoặc notification được gửi trong luồng đăng ký/reset.

Không yêu cầu thời gian phải bằng nhau tuyệt đối vì hệ thống phân tán có biến động. Cần tìm chênh lệch ổn định có thể phân loại tài khoản và giảm nó bằng thiết kế luồng phù hợp. Dummy verify chỉ là một biện pháp; cache, database lookup và rate limit cũng có thể tạo khác biệt.

### Kiểm tra không rò rỉ dữ liệu nhạy cảm

Tạo test tự động gửi mật khẩu giả có dấu hiệu nhận diện, reset token giả và request ID, sau đó kiểm tra log, trace, error response và analytics. Không tìm kiếm hoặc dùng dữ liệu bí mật production trong test.

Test cần bảo đảm:

- Password không xuất hiện trong log hoặc response.
- Hash và salt không được trả về client.
- Pepper và secret manager payload không xuất hiện trong telemetry.
- Stack trace và đường dẫn nội bộ không lộ ra ngoài.
- Mã lỗi không phân biệt tài khoản tồn tại với không tồn tại.
- Thông báo lỗi được bản địa hóa đúng và screen reader có thể đọc.

## Ví dụ luồng đăng nhập hoàn chỉnh

Giả sử người dùng nhập email và mật khẩu:

1. Client kiểm tra trường bắt buộc và định dạng email cơ bản.
2. Request đi qua TLS, gateway và rate limiter.
3. Server tra cứu tài khoản; nếu không tìm thấy, dùng dummy verifier theo thiết kế.
4. Server xác minh password hash với tham số được kiểm tra giới hạn.
5. Nếu xác minh không thành công, trả lỗi chung cho cả tài khoản không tồn tại và mật khẩu sai.
6. Nếu KDF gặp lỗi nội bộ, trả phản hồi dịch vụ tạm thời và ghi mã lỗi nội bộ.
7. Nếu xác minh thành công và hash cần nâng cấp, thực hiện rehash theo chính sách, xử lý lỗi ghi có kiểm soát.
8. Tạo session hoặc yêu cầu MFA theo chính sách.
9. Ghi sự kiện audit không chứa bí mật.
10. Client hiển thị thông báo phù hợp và bước tiếp theo.

Luồng này tách kết quả xác thực khỏi lỗi vận hành. Người dùng không phải biết ứng dụng đang dùng Argon2id hay bcrypt, nhưng đội vận hành có thể tra cứu profile ID và request ID để điều tra khi cần.

## Checklist thiết kế thông báo

- [ ] Đăng nhập sai và tài khoản không tồn tại có phản hồi công khai tương đương.
- [ ] Reset password không tiết lộ email có tài khoản.
- [ ] Lỗi KDF nội bộ được phân biệt với mật khẩu không khớp.
- [ ] Rate limit có hướng dẫn thử lại phù hợp.
- [ ] Thông báo tạo/đổi mật khẩu nêu rõ điều kiện người dùng cần sửa.
- [ ] Password manager, paste và Unicode được hỗ trợ nhất quán.
- [ ] Không hiển thị hoặc ghi log password, hash, salt, pepper hay token.
- [ ] API dùng mã lỗi ổn định và không trả stack trace.
- [ ] Có request ID để đội hỗ trợ tra cứu sự cố.
- [ ] Kiểm thử account enumeration qua body, status, timing và side effect.
- [ ] Kiểm tra thông báo với screen reader và nhiều ngôn ngữ.
- [ ] Mọi luồng lỗi đều không bỏ qua bước xác minh hoặc tạo phiên ngoài ý muốn.

## Tự kiểm tra

**1. Vì sao không nên trả “Tài khoản không tồn tại” khi email không có trong database?**

Thông báo này cho phép người gửi request xác định email nào đã đăng ký. Nên dùng phản hồi chung cho tài khoản không tồn tại và mật khẩu sai.

**2. Nếu KDF timeout, có nên hiển thị “Mật khẩu sai” không?**

Không. Timeout nghĩa là hệ thống không hoàn tất xác minh, không chứng minh mật khẩu sai. Hãy trả lỗi dịch vụ tạm thời và ghi mã lỗi nội bộ.

**3. Vì sao cùng thông báo lỗi vẫn có thể bị account enumeration?**

Vì status code, độ dài response, header, redirect, side effect hoặc thời gian phản hồi có thể khác nhau. Cần kiểm tra toàn bộ hành vi quan sát được, không chỉ câu chữ.

**4. Người dùng có nên được phép paste mật khẩu và dùng password manager không?**

Có. Hỗ trợ paste/autofill giúp người dùng dùng mật khẩu dài và độc nhất. Không nên ép họ tự gõ hoặc tạo mật khẩu dễ đoán để phù hợp với form.

**5. Có nên hiển thị số lần thử còn lại trước khi khóa hoặc rate limit không?**

Chỉ khi threat model và chính sách cho phép. Bộ đếm chi tiết có thể giúp kẻ tấn công tối ưu thử mật khẩu hoặc gây khóa tài khoản. Thông báo nên hướng dẫn chờ và cách khôi phục an toàn.

**6. Làm sao giúp đội hỗ trợ điều tra mà không yêu cầu người dùng gửi mật khẩu?**

Dùng request ID và log đã làm sạch để tra cứu thời điểm, thao tác, mã lỗi, profile ID và trạng thái phụ thuộc. Không yêu cầu người dùng gửi password, mã MFA hoặc reset token.


