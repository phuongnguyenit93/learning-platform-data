# Khóa phiên, thỏa thuận khóa và tính bí mật chuyển tiếp khác với ký chứng chỉ

Trong TLS, chứng chỉ số giúp xác minh danh tính của đầu kết nối và chữ ký trong quá trình bắt tay giúp chứng minh đầu đó đang nắm giữ khóa riêng tương ứng. Việc tạo khóa dùng để mã hóa dữ liệu phiên là một nhiệm vụ khác. Hai bên thường thực hiện thỏa thuận khóa để cùng thiết lập bí mật chung, sau đó dẫn xuất các khóa đối xứng dùng bảo vệ dữ liệu. Tính bí mật chuyển tiếp (forward secrecy) là thuộc tính bảo vệ các phiên đã ghi lại khỏi việc bị giải mã về sau nếu khóa riêng dài hạn dùng xác thực chứng chỉ bị lộ.

Các khái niệm này liên quan trong cùng một phiên TLS nhưng không thể thay thế cho nhau:

- **Chứng chỉ và chữ ký:** liên kết khóa công khai với danh tính và xác thực các tham số bắt tay.
- **Thỏa thuận khóa:** giúp hai đầu kết nối cùng tính ra bí mật phiên mà không gửi bí mật đó trực tiếp qua mạng.
- **Khóa phiên:** được dẫn xuất từ bí mật chung và dữ liệu bắt tay để mã hóa, xác thực dữ liệu truyền.
- **Forward secrecy:** hạn chế khả năng khóa xác thực dài hạn bị lộ trong tương lai làm lộ dữ liệu của các phiên trước.

Bài học tập trung vào cơ chế TLS và mật mã ở mức bảo mật tổng quát, độc lập với ngôn ngữ lập trình, thư viện, hệ điều hành hoặc nền tảng triển khai.

## Bốn nhiệm vụ mật mã khác nhau trong một kết nối TLS

Một kết nối TLS cần giải quyết nhiều câu hỏi. Việc kiểm tra chứng chỉ trả lời danh tính nào được tin cậy; bằng chứng sở hữu khóa chứng minh đầu kết nối có thể sử dụng khóa riêng; thỏa thuận khóa tạo bí mật chung; cơ chế mã hóa đối xứng bảo vệ dữ liệu sau bắt tay.

| Thành phần | Đầu vào chính | Kết quả hoặc bảo đảm |
|---|---|---|
| Xác minh chứng chỉ | Chứng chỉ, chuỗi CA, trust anchor, tên dịch vụ và chính sách | Xác định khóa công khai được liên kết với danh tính có thể chấp nhận |
| Chữ ký xác thực bắt tay | Khóa riêng dài hạn và dữ liệu bắt tay theo giao thức | Chứng minh quyền sử dụng khóa và ràng buộc danh tính với các tham số phiên |
| Thỏa thuận khóa | Khóa riêng tạm thời của mỗi bên và khóa công khai tạm thời của bên kia | Hai bên cùng tính ra một bí mật chung mà người nghe lén không tính được nếu không có khóa riêng tạm thời |
| Dẫn xuất khóa phiên | Bí mật chung, dữ liệu ngẫu nhiên và transcript bắt tay | Tạo các traffic secret và khóa đối xứng riêng cho từng hướng |
| Bảo vệ dữ liệu | Khóa phiên và thuật toán AEAD | Mã hóa và kiểm tra tính toàn vẹn/xác thực của bản ghi TLS |

Chứng chỉ hợp lệ không tự tạo ra khóa phiên. Chữ ký hợp lệ cũng không tự mã hóa dữ liệu ứng dụng. Ngược lại, hai bên có thể tính được một bí mật chung nhưng nếu không xác thực đúng đối tác, kẻ trung gian có thể thiết lập hai kết nối riêng và thực hiện tấn công xen giữa (man-in-the-middle).

## Khóa dài hạn trong chứng chỉ dùng để xác thực

Chứng chỉ X.509 chứa khóa công khai và thông tin định danh được CA chứng thực. Chủ thể giữ khóa riêng tương ứng. Trong TLS có xác thực bằng chứng chỉ, khóa riêng dài hạn thường được dùng để ký dữ liệu bắt tay nhằm chứng minh quyền sử dụng khóa và xác thực các tham số đã thương lượng.

Ví dụ, trong TLS 1.3, máy chủ gửi chứng chỉ và thông điệp `CertificateVerify`. Chữ ký trong `CertificateVerify` được tạo từ khóa riêng tương ứng với chứng chỉ và bao phủ transcript bắt tay theo quy tắc giao thức. Máy khách kiểm tra chuỗi chứng chỉ, tên máy chủ, mục đích sử dụng khóa và chữ ký. Điều này giúp ngăn kẻ trung gian thay khóa công khai tạm thời của máy chủ mà không bị phát hiện.

Khóa riêng chứng chỉ cần được bảo vệ lâu dài vì nó đại diện cho danh tính của máy chủ hoặc máy khách. Tuy nhiên, trong các phương thức TLS hiện đại dùng thỏa thuận khóa tạm thời, khóa riêng này không trực tiếp mã hóa toàn bộ dữ liệu ứng dụng và không phải là bí mật chung dùng làm traffic key.

### Chữ ký chứng chỉ khác với ký dữ liệu bắt tay

Có hai loại chữ ký thường dễ bị nhầm:

- **Chữ ký CA trên chứng chỉ:** CA ký nội dung chứng chỉ để chứng thực liên kết giữa danh tính và khóa công khai. Bên xác minh kiểm tra chữ ký này khi xây dựng chuỗi tin cậy.
- **Chữ ký của chủ thể trong bắt tay:** chủ thể dùng khóa riêng của mình ký dữ liệu bắt tay theo giao thức để chứng minh quyền sử dụng khóa và ràng buộc phiên với danh tính đó.

Chữ ký CA không chứng minh máy chủ hiện tại đang nắm giữ khóa riêng. Bằng chứng trong bắt tay mới kiểm tra quyền sử dụng khóa tại thời điểm kết nối. Ngược lại, một chữ ký bắt tay có thể hợp lệ về mặt toán học nhưng vẫn không đáng tin nếu chứng chỉ không được xác minh, tên không khớp hoặc CA không nằm trong trust store được chấp nhận.

## Thỏa thuận khóa và bí mật chung

Thỏa thuận khóa (key agreement) cho phép hai bên đóng góp thông tin bí mật của riêng mình và tính ra cùng một giá trị chung. Với Diffie-Hellman, mỗi bên tạo một giá trị riêng và công bố giá trị công khai tương ứng. Hai bên kết hợp khóa riêng của mình với khóa công khai của đối tác để tính cùng một bí mật; người chỉ quan sát các giá trị công khai không thể dễ dàng suy ra bí mật chung nếu bài toán mật mã còn an toàn.

Mô tả khái niệm đơn giản:

```text
Máy khách: tạo khóa riêng tạm thời a, công bố A = g^a
Máy chủ:   tạo khóa riêng tạm thời b, công bố B = g^b

Máy khách tính: Z = B^a
Máy chủ tính:   Z = A^b

Hai bên thu được cùng bí mật Z.
Người nghe lén thấy A và B nhưng không có a hoặc b.
```

Trong thực tế, TLS dùng các nhóm và thuật toán được chuẩn hóa, chẳng hạn ECDHE (Ephemeral Elliptic Curve Diffie-Hellman) hoặc các nhóm Diffie-Hellman thích hợp. Ví dụ trên chỉ minh họa nguyên lý; không phải hướng dẫn tự triển khai thuật toán mật mã. Không nên tự thiết kế phép toán hoặc chọn tham số tùy ý cho một giao thức bảo mật.

Thỏa thuận khóa tự nó không xác thực đối tác. Nếu không ràng buộc khóa công khai tạm thời với danh tính đã xác minh, kẻ trung gian có thể thay thế các giá trị công khai và tạo bí mật riêng với từng đầu kết nối. TLS kết hợp thỏa thuận khóa với chữ ký bắt tay, chứng chỉ hoặc một cơ chế xác thực khác để ngăn việc thay thế đó.

## Khóa tạm thời và vai trò của ECDHE

Trong ECDHE, chữ `E` cuối chỉ tính chất ephemeral: mỗi phiên bắt tay sử dụng các khóa riêng tạm thời được tạo cho phiên đó. Mỗi bên gửi khóa công khai tạm thời cho bên kia và giữ khóa riêng tạm thời trong thời gian cần thiết để tính bí mật chung.

Sau khi tính xong bí mật chung và dẫn xuất các khóa cần thiết, khóa riêng tạm thời nên được xóa khỏi bộ nhớ theo quy trình của implementation. Không tái sử dụng khóa riêng tạm thời giữa các phiên nếu giao thức yêu cầu khóa ephemeral mới. Việc tái sử dụng kéo dài hoặc lưu trữ không cần thiết có thể làm suy yếu mục tiêu tách biệt các phiên.

Các thuật ngữ cần phân biệt:

- **Long-term key:** khóa tồn tại lâu hơn một phiên, thường gắn với danh tính trong chứng chỉ.
- **Ephemeral key:** khóa tạm thời được tạo cho một lần bắt tay hoặc một phạm vi phiên theo giao thức.
- **Key share:** giá trị công khai được gửi trong bắt tay để thực hiện thỏa thuận khóa.
- **Shared secret:** bí mật chung mà hai bên tính được từ khóa riêng và key share của đối tác.
- **Traffic key:** khóa đối xứng được dẫn xuất để bảo vệ dữ liệu truyền theo một hướng.

Khóa công khai tạm thời có thể xuất hiện trong bản ghi bắt tay mà không làm lộ bí mật chung. Điều cần bảo vệ là khóa riêng tạm thời và các bí mật dẫn xuất. Một bản ghi bắt tay bị ghi lại thường không đủ để tính lại bí mật chung nếu các khóa riêng ephemeral đã được xóa và thuật toán vẫn an toàn.

## Từ bí mật chung đến khóa phiên

Bí mật chung từ ECDHE không được dùng trực tiếp như khóa mã hóa dữ liệu ứng dụng. TLS đưa bí mật và dữ liệu bắt tay qua một hàm dẫn xuất khóa (Key Derivation Function, KDF) để tạo các bí mật và khóa có mục đích rõ ràng. TLS 1.3 sử dụng HKDF trong quá trình dẫn xuất.

Ở mức khái niệm, quá trình gồm:

1. Hai bên thực hiện thỏa thuận khóa và thu được cùng bí mật đầu vào.
2. Giao thức kết hợp bí mật với các giá trị và transcript bắt tay theo quy tắc đã chuẩn hóa.
3. KDF tạo các handshake secret và application traffic secret.
4. Từ traffic secret, hệ thống dẫn xuất khóa mã hóa và IV phù hợp cho từng hướng truyền.
5. AEAD dùng khóa tương ứng để mã hóa và xác thực các bản ghi TLS.

```mermaid
flowchart TD
    A[Chứng chỉ và xác minh danh tính] --> B[Chữ ký xác thực transcript]
    C[Khóa riêng ephemeral của client] --> E[Thỏa thuận khóa ECDHE]
    D[Khóa riêng ephemeral của server] --> E
    E --> F[Bí mật chung]
    F --> G[KDF và transcript bắt tay]
    G --> H[Traffic secret theo từng hướng]
    H --> I[Khóa đối xứng và IV]
    I --> J[AEAD bảo vệ dữ liệu ứng dụng]
    B --> K[Kết nối được xác thực]
    J --> K
```

Hai hướng truyền thường có traffic secret và khóa riêng biệt. Điều này tránh dùng cùng một khóa cho cả chiều gửi và chiều nhận, đồng thời cho phép giao thức quản lý việc cập nhật khóa theo từng hướng. Khóa phiên là vật liệu đối xứng dùng trong một kết nối hoặc một giai đoạn của kết nối; nó khác với khóa riêng dài hạn trong chứng chỉ.

### Vì sao không dùng trực tiếp khóa riêng chứng chỉ làm khóa phiên?

Khóa riêng chứng chỉ có mục đích xác thực và cần được bảo vệ trong suốt vòng đời chứng chỉ. Nếu dùng nó trực tiếp để mã hóa dữ liệu, việc lộ khóa có thể ảnh hưởng rộng đến dữ liệu và các phiên phụ thuộc. Thỏa thuận khóa ephemeral tạo bí mật riêng cho mỗi phiên, còn KDF tách các khóa theo mục đích, hướng truyền và giai đoạn giao thức.

Thiết kế này cũng giúp tách việc thay chứng chỉ khỏi việc mã hóa dữ liệu. Một máy chủ có thể thay chứng chỉ xác thực mà không cần dùng khóa chứng chỉ làm khóa dữ liệu. Ngược lại, việc thay khóa phiên trong kết nối không đồng nghĩa đã thay danh tính chứng chỉ.

## Forward secrecy là gì?

Forward secrecy, còn được gọi là perfect forward secrecy (PFS) trong nhiều ngữ cảnh, là thuộc tính mà việc lộ khóa dài hạn dùng xác thực trong tương lai không làm lộ các khóa phiên của những phiên trước, với điều kiện các bí mật tạm thời và bí mật phiên đã được bảo vệ, xóa đúng cách và thuật toán thỏa thuận khóa vẫn an toàn.

Ví dụ: kẻ tấn công ghi lại lưu lượng TLS hôm nay nhưng chưa thể giải mã. Nhiều tháng sau, khóa riêng chứng chỉ máy chủ bị đánh cắp. Nếu phiên trước dùng ECDHE với khóa ephemeral riêng cho phiên và khóa riêng ephemeral đã được xóa, chỉ có khóa chứng chỉ bị lộ thường không đủ để tính bí mật chung của phiên đã ghi lại. Do đó, lưu lượng cũ vẫn được bảo vệ.

Forward secrecy giảm hậu quả của việc khóa xác thực dài hạn bị lộ về sau. Nó không có nghĩa mọi dữ liệu đều an toàn trong mọi tình huống và không thay thế bảo vệ endpoint.

### Điều kiện để đạt forward secrecy

Thuộc tính này phụ thuộc vào toàn bộ thiết kế và vận hành:

- Phiên dùng một cơ chế thỏa thuận khóa ephemeral có forward secrecy, chẳng hạn ECDHE phù hợp.
- Khóa riêng ephemeral được tạo đủ an toàn và không bị tái sử dụng ngoài quy tắc giao thức.
- Khóa riêng ephemeral và bí mật trung gian được xóa khi không còn cần thiết.
- Thuật toán, nhóm và tham số mật mã đáp ứng yêu cầu an toàn.
- Khóa traffic và bí mật phiên không bị ghi vào log, dump hoặc hệ thống giám sát không được bảo vệ.
- Transcript và key share được xác thực để kẻ trung gian không thay thế chúng.
- Endpoint không bị xâm phạm trong lúc phiên đang hoạt động.

Nếu khóa ephemeral bị lưu lại, bị lấy từ bộ nhớ hoặc được tái sử dụng theo cách làm mất tính tách biệt, forward secrecy có thể suy yếu. Nếu máy chủ bị kiểm soát khi phiên đang chạy, kẻ tấn công có thể lấy traffic key hiện hành hoặc đọc dữ liệu plaintext ở đầu cuối; forward secrecy không ngăn được điều đó.

## So sánh các kiểu trao đổi khóa và hệ quả

Không phải mọi phương thức TLS lịch sử đều cung cấp forward secrecy. Cần phân biệt cơ chế thỏa thuận khóa ephemeral với cơ chế vận chuyển bí mật bằng khóa công khai dài hạn.

| Phương thức | Cách thiết lập bí mật phiên | Forward secrecy trước việc lộ khóa chứng chỉ về sau? |
|---|---|---|
| TLS dùng ECDHE/DHE | Hai bên tạo khóa riêng tạm thời và tính bí mật chung | Có, nếu khóa ephemeral và bí mật phiên được bảo vệ, xóa đúng cách |
| TLS 1.2 dùng RSA key transport tĩnh | Client tạo premaster secret và mã hóa bằng khóa công khai RSA trong chứng chỉ; server giải mã bằng khóa riêng RSA | Không; khóa riêng RSA bị lộ về sau có thể giúp giải mã các phiên đã ghi lại |
| TLS 1.3 với (EC)DHE | Thỏa thuận khóa ephemeral kết hợp xác thực bắt tay | Có, theo các điều kiện của cơ chế ephemeral |
| TLS 1.3 PSK-only | Dựa trên pre-shared key mà không có đóng góp DHE mới | Không cung cấp forward secrecy cho phiên theo cách PSK-DHE cung cấp |
| TLS 1.3 PSK với DHE | Kết hợp PSK với thỏa thuận khóa ephemeral mới | Có forward secrecy cho phiên khi DHE và bí mật ephemeral được bảo vệ |

TLS 1.3 loại bỏ các bộ mã hóa dùng RSA key transport tĩnh và các phương thức trao đổi khóa tĩnh cũ. Với TLS 1.2, cần kiểm tra cipher suite và cấu hình thực tế thay vì chỉ nhìn vào chứng chỉ RSA hay ECDSA. Một chứng chỉ RSA có thể được dùng để ký tham số ECDHE; điều đó khác hoàn toàn việc dùng RSA để vận chuyển premaster secret.

### Chữ ký RSA không đồng nghĩa RSA key transport

Tên thuật toán khóa trong chứng chỉ không đủ để kết luận cơ chế trao đổi khóa. Ví dụ, máy chủ có chứng chỉ RSA có thể dùng khóa riêng RSA để ký tham số ECDHE trong bắt tay TLS 1.2. Bí mật phiên vẫn đến từ ECDHE. Trường hợp này có thể cung cấp forward secrecy.

Trong RSA key transport tĩnh của các phiên bản TLS cũ, client dùng khóa công khai RSA của máy chủ để mã hóa premaster secret. Máy chủ dùng khóa riêng RSA dài hạn để giải mã. Nếu khóa riêng này bị lộ về sau và kẻ tấn công đã ghi lại lưu lượng phù hợp, họ có thể khôi phục premaster secret và dẫn xuất khóa phiên. Vì vậy, phương thức đó không có forward secrecy.

Phân biệt này rất quan trọng khi đánh giá rủi ro: **thuật toán chữ ký của chứng chỉ không cho biết đầy đủ cách TLS thiết lập khóa phiên**. Cần xem phiên bản TLS, key exchange hoặc nhóm được thương lượng và chế độ bắt tay thực tế.

## TLS 1.2 và TLS 1.3 trong việc thiết lập khóa

TLS 1.2 có nhiều kiểu trao đổi khóa lịch sử. Với các bộ mã hóa ECDHE, client và server trao đổi tham số ephemeral; server ký các tham số cần xác thực bằng khóa riêng chứng chỉ. Với RSA key transport, client mã hóa premaster secret bằng khóa công khai RSA của server. Hai cách có hệ quả forward secrecy khác nhau.

TLS 1.3 chuẩn hóa cách bắt tay hiện đại hơn. Trong bắt tay chứng chỉ thông thường, hai bên trao đổi key share cho (EC)DHE, xác minh danh tính và chữ ký transcript, rồi dẫn xuất các bí mật handshake/application. Khóa chứng chỉ xác thực transcript; bí mật phiên được hình thành từ thỏa thuận khóa và quá trình dẫn xuất khóa.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello và key share tạm thời
    S-->>C: ServerHello và key share tạm thời
    S-->>C: Certificate và CertificateVerify
    Note over C,S: Hai bên tính cùng bí mật ECDHE
    Note over C,S: Xác minh transcript và dẫn xuất traffic secret
    C->>S: Finished và dữ liệu được bảo vệ
    S-->>C: Finished và dữ liệu được bảo vệ
```

Sơ đồ giản lược các nhóm thông điệp để nhấn mạnh vai trò khác nhau; thứ tự và chi tiết phụ thuộc loại bắt tay, xác thực client, PSK và các phần mở rộng được thương lượng. `Finished` là thông điệp xác thực transcript bằng khóa bắt tay dẫn xuất; nó không phải chữ ký bằng khóa riêng chứng chỉ.

### Session resumption và PSK

TLS có cơ chế tiếp tục phiên để giảm chi phí bắt tay. Trong TLS 1.3, việc tiếp tục thường dựa trên pre-shared key (PSK) được hình thành từ bí mật phiên trước hoặc ticket. Có thể tiếp tục bằng PSK-only hoặc kết hợp PSK với một trao đổi khóa DHE mới.

- **PSK-only:** không thêm một trao đổi khóa ephemeral mới. Nếu PSK bị lộ, khả năng bảo vệ của phiên tiếp tục phụ thuộc vào bí mật và dữ liệu bắt tay theo chế độ này; không có forward secrecy mới từ DHE.
- **PSK-DHE:** kết hợp PSK với key share ephemeral mới. DHE bổ sung bí mật mới cho phiên tiếp tục và có thể cung cấp forward secrecy cho phiên đó, với điều kiện bí mật ephemeral được bảo vệ và xóa đúng cách.

Ticket resumption không nên được coi là tương đương một bắt tay chứng chỉ mới. Một phiên được tiếp tục có thể không gửi lại chứng chỉ và không thực hiện lại cùng quy trình xác thực danh tính như kết nối đầy đủ. Chính sách cần xác định thời hạn ticket, cách bảo vệ PSK, cách thu hồi hoặc vô hiệu hóa ticket và khi nào cần bắt tay đầy đủ để xác minh lại danh tính.

## Key update không giống một lần thỏa thuận khóa mới

Trong TLS 1.3, traffic secret có thể được cập nhật để tạo khóa bảo vệ mới trong cùng kết nối. Việc cập nhật giúp giới hạn lượng dữ liệu được bảo vệ bằng một khóa và hỗ trợ quản lý vòng đời traffic key.

Tuy nhiên, `KeyUpdate` không thực hiện một trao đổi Diffie-Hellman mới và không bổ sung bí mật entropy mới từ peer. Nó dẫn xuất khóa tiếp theo từ traffic secret hiện tại theo quy tắc giao thức. Vì vậy, key update không tương đương một lần bắt tay mới có DHE và không nên được coi là biện pháp khôi phục forward secrecy nếu traffic secret hiện tại đã bị lộ.

Một lần bắt tay mới với trao đổi khóa ephemeral mới có thể tạo bí mật độc lập hơn cho kết nối mới. Việc chọn đóng/mở kết nối, tiếp tục phiên hay thực hiện bắt tay đầy đủ phải theo chính sách an ninh, hiệu năng và khả năng tương thích.

## Forward secrecy bảo vệ và không bảo vệ điều gì?

| Tình huống | Forward secrecy có giúp không? | Giải thích |
|---|---|---|
| Khóa riêng chứng chỉ máy chủ bị lộ nhiều tháng sau phiên ECDHE đã kết thúc | Thường có | Khóa chứng chỉ không đủ để tính bí mật ephemeral đã xóa |
| Kẻ tấn công ghi lại key share công khai và ciphertext của phiên ECDHE | Thường có | Giá trị công khai không tiết lộ khóa riêng ephemeral nếu thuật toán an toàn |
| Khóa riêng ephemeral bị lấy trước khi xóa | Không | Kẻ tấn công có thể tính bí mật chung của phiên liên quan |
| Endpoint bị kiểm soát khi phiên đang hoạt động | Không | Kẻ tấn công có thể lấy traffic secret hoặc dữ liệu plaintext |
| Traffic key bị lộ từ bộ nhớ hoặc dump | Không bảo vệ phiên tương ứng | Forward secrecy không che giấu khóa phiên đã bị lấy trực tiếp |
| Phiên dùng RSA key transport tĩnh và khóa RSA bị lộ về sau | Không | Khóa riêng dài hạn có thể giải mã premaster secret đã ghi lại |
| Phiên TLS 1.3 PSK-only và PSK bị lộ | Không có FS từ DHE mới | Phiên không có trao đổi khóa ephemeral bổ sung |
| Phiên TLS 1.3 PSK-DHE và PSK bị lộ về sau | DHE có thể bảo vệ phiên cũ | Bí mật DHE mới vẫn cần thiết để tái tạo bí mật phiên |
| Dữ liệu plaintext bị ghi ở ứng dụng hoặc log | Không | Dữ liệu đã giải mã nằm ngoài phạm vi bảo vệ của forward secrecy |

Forward secrecy bảo vệ tính bí mật của các phiên trước trong một mô hình đe dọa cụ thể. Nó không ngăn kẻ tấn công mạo danh máy chủ trong tương lai nếu khóa chứng chỉ bị lộ và chứng chỉ vẫn được chấp nhận. Khi khóa chứng chỉ bị xâm phạm, cần thu hồi, thay khóa, cấp chứng chỉ mới và xử lý các phiên/ticket liên quan.

## Quản lý vòng đời các loại khóa

Vì khóa chứng chỉ, khóa ephemeral và traffic key có mục đích khác nhau, chúng cần chính sách vòng đời riêng:

| Loại khóa/bí mật | Thời gian tồn tại | Yêu cầu quản lý |
|---|---|---|
| Khóa riêng chứng chỉ | Dài hạn, theo vòng đời chứng chỉ và chính sách tổ chức | Bảo vệ trong kho khóa, giới hạn quyền ký, giám sát và xoay vòng khi cần |
| Khóa riêng ephemeral | Ngắn hạn, theo lần bắt tay hoặc phạm vi phiên | Tạo bằng nguồn ngẫu nhiên an toàn, không tái sử dụng ngoài quy tắc và xóa sau khi dùng |
| Bí mật chung | Trong quá trình dẫn xuất khóa | Không ghi log hoặc tiết lộ; chỉ giữ trong phạm vi cần thiết |
| Handshake secret | Trong giai đoạn bắt tay tương ứng | Dẫn xuất đúng theo giao thức và loại bỏ khi không còn cần |
| Application traffic secret/key | Trong giai đoạn dữ liệu được bảo vệ | Tách theo hướng, cập nhật theo giao thức và bảo vệ bộ nhớ |
| PSK/session ticket secret | Theo thời hạn resumption | Giới hạn thời gian, bảo vệ kho ticket và có cơ chế vô hiệu hóa phù hợp |

Không nên sao chép khóa riêng chứng chỉ sang mọi máy chủ nếu kiến trúc có thể dùng danh tính và khóa riêng tách biệt cho từng endpoint. Không nên ghi traffic secret hoặc khóa ephemeral vào log chẩn đoán. Các bản dump bộ nhớ, snapshot máy ảo và bản sao lưu cũng có thể chứa bí mật phiên nếu được tạo trong thời điểm không phù hợp; cần có chính sách bảo vệ và xóa dữ liệu nhạy cảm.

## Lựa chọn cấu hình và tiêu chí review

Khi đánh giá một triển khai TLS, cần xác định rõ cơ chế thực tế được thương lượng, không suy ra từ tên chứng chỉ. Các câu hỏi review gồm:

1. Phiên sử dụng TLS 1.2 hay TLS 1.3? Có cho phép phiên bản cũ không còn đáp ứng chính sách không?
2. Key exchange là ECDHE/DHE, PSK-only, PSK-DHE hay phương thức cũ khác?
3. Khóa chứng chỉ được dùng để ký xác thực bắt tay hay cho cơ chế key transport lịch sử?
4. Chữ ký bắt tay có bao phủ đúng transcript và các tham số key share không?
5. Khóa ephemeral được tạo mới theo yêu cầu, bảo vệ trong lúc dùng và xóa khi hoàn tất không?
6. KDF và thuật toán AEAD được chọn theo bộ giao thức an toàn, có tách khóa theo hướng và mục đích không?
7. Session ticket/PSK được bảo vệ, giới hạn thời hạn và vô hiệu hóa khi danh tính hoặc khóa bị xâm phạm như thế nào?
8. Chính sách resumption có phân biệt PSK-only với PSK-DHE và yêu cầu bắt tay đầy đủ khi cần xác minh lại không?
9. KeyUpdate có bị nhầm với một lần thỏa thuận khóa mới không?
10. Khóa chứng chỉ, bí mật ephemeral, traffic secret và plaintext có bị ghi vào log, crash dump hoặc snapshot không?
11. Khi khóa chứng chỉ bị lộ, hệ thống có thu hồi, thay khóa và xử lý phiên/ticket đang tồn tại không?

Trong kiểm thử, nên xác nhận phiên bản TLS và nhóm trao đổi khóa được thương lượng, xác minh chữ ký transcript, kiểm tra việc từ chối tham số không được hỗ trợ, và đánh giá cấu hình resumption. Một bài kiểm thử chỉ xác nhận chứng chỉ hợp lệ chưa chứng minh phiên có forward secrecy. Cần quan sát cấu hình key exchange và chế độ bắt tay thực tế.

## Các nhầm lẫn thường gặp

| Nhầm lẫn | Điều đúng cần hiểu |
|---|---|
| Chứng chỉ chứa khóa công khai nên nó cũng là khóa phiên | Chứng chỉ chứa khóa công khai định danh; traffic key được dẫn xuất riêng cho kết nối |
| Chữ ký CA trên chứng chỉ chứng minh máy chủ đang giữ khóa riêng | Chữ ký CA xác thực chứng chỉ; máy chủ phải chứng minh sở hữu khóa trong bắt tay |
| Dùng RSA certificate luôn không có forward secrecy | RSA certificate có thể ký tham số ECDHE; cần phân biệt chữ ký RSA với RSA key transport |
| ECDHE tự xác thực máy chủ | ECDHE tạo bí mật chung nhưng cần chữ ký/chứng chỉ hoặc cơ chế xác thực khác chống MITM |
| Có mã hóa TLS nghĩa là có forward secrecy | Forward secrecy phụ thuộc cơ chế thỏa thuận khóa và quản lý bí mật ephemeral |
| KeyUpdate tạo một bí mật DH mới | KeyUpdate dẫn xuất traffic key tiếp theo, không phải một lần trao đổi khóa DHE mới |
| Thu hồi chứng chỉ tự giải mã hoặc đóng các phiên cũ | Thu hồi cập nhật trạng thái tin cậy; kết nối, session ticket và token cần được xử lý riêng |

## Kết luận

Trong TLS, chứng chỉ và chữ ký bắt tay xác thực danh tính cùng quyền sử dụng khóa; thỏa thuận khóa như ECDHE tạo bí mật chung; KDF dẫn xuất traffic secret và khóa đối xứng để bảo vệ dữ liệu. Forward secrecy đến từ việc dùng bí mật ephemeral riêng cho phiên và xóa chúng đúng cách, nhờ đó việc lộ khóa chứng chỉ dài hạn về sau thường không giải mã được các phiên ECDHE đã kết thúc. Cần phân biệt ECDHE với RSA key transport tĩnh, PSK-only với PSK-DHE và KeyUpdate với một lần thỏa thuận khóa mới. Khi review, hãy kiểm tra phiên bản TLS, cơ chế key exchange thực tế, xác thực transcript, quản lý khóa và chính sách resumption thay vì suy luận chỉ từ loại chứng chỉ.
