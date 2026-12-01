# Sinh trắc học để kích hoạt phương tiện: ranh giới và dữ liệu nhạy cảm

Một người dùng mở khóa điện thoại bằng vân tay rồi đăng nhập vào tài khoản bằng passkey. Họ có thể nghĩ: “Dịch vụ đã nhận vân tay của mình và so sánh với dữ liệu lưu trên máy chủ”. Trong nhiều hệ thống xác thực hiện đại, **đó không phải điều đã diễn ra**. Thiết bị có thể chỉ dùng phép kiểm tra sinh trắc học **ngay tại chỗ** để cho phép một phương tiện xác thực sử dụng khóa mật mã. Dịch vụ từ xa sau đó kiểm tra **chữ ký mật mã**, không kiểm tra ảnh vân tay hay khuôn mặt.

Sự phân biệt này quyết định cách đánh giá **tính độc lập của các yếu tố**, **mức bảo đảm xác thực**, **ranh giới tin cậy** và **cách bảo vệ dữ liệu sinh trắc học**. Nếu không hiểu rõ, tổ chức dễ mắc hai sai lầm trái chiều: thu thập quá nhiều dữ liệu sinh trắc học nhạy cảm mà không thật sự cần, hoặc coi bất kỳ thao tác chạm vân tay nào cũng tương đương xác thực đa yếu tố (MFA) có độ tin cậy cao.

Bài học thuộc chương **Tính độc lập và mức bảo đảm xác thực** trong chủ đề bảo mật chung về MFA. Kiến thức áp dụng cho thiết bị cá nhân, tài khoản trực tuyến, hệ thống doanh nghiệp và dịch vụ tài chính; **không phụ thuộc ngôn ngữ lập trình, hệ điều hành hay một nhà sản xuất cụ thể**.

Sau bài học, bạn có thể:

- Phân biệt **đặc điểm sinh học**, **mẫu thu nhận**, **mẫu đặc trưng lưu trữ (template)**, **kết quả so khớp cục bộ** và **bằng chứng mật mã gửi tới dịch vụ**.
- Giải thích cách sinh trắc học hoặc PIN **kích hoạt một authenticator**, thay vì tự động trở thành dữ liệu đăng nhập phải gửi lên mạng.
- Đọc đúng các khái niệm **user presence (UP)**, **user verification (UV)** và **phương tiện xác thực có nhiều yếu tố**.
- Xác định điểm mà một tuyên bố “hai yếu tố độc lập” không còn được chứng minh chỉ bằng giao diện.
- Đánh giá rủi ro giả mạo, sai số, mất thiết bị, đăng ký lại phương tiện, cơ chế dự phòng và khôi phục tài khoản.
- Đưa ra nguyên tắc bảo vệ dữ liệu sinh trắc học khi thu nhận, xử lý, lưu, ghi log, chia sẻ và xóa.

## 1. Tách ba hoạt động thường bị hiểu nhầm là một

Hãy hình dung một lần đăng nhập có dòng chữ “Sử dụng vân tay để tiếp tục”.

| Hoạt động | Câu hỏi phải trả lời | Hệ thống thường liên quan |
| --- | --- | --- |
| **So khớp sinh trắc học** | Dữ liệu cảm biến có đủ giống mẫu đã đăng ký trên thiết bị không? | Cảm biến, hệ điều hành, thành phần xử lý sinh trắc học |
| **Kích hoạt phương tiện xác thực** | Có cho phép khóa hoặc authenticator tạo bằng chứng xác thực ở thời điểm này không? | Authenticator, kho khóa bảo vệ, cơ chế xác minh người dùng |
| **Xác thực ở dịch vụ từ xa** | Bằng chứng có hợp lệ, gắn với yêu cầu hiện tại và đúng tài khoản/dịch vụ không? | Máy chủ hoặc bên xác minh (*verifier*) |

**Điểm quyết định:** một phép so khớp cục bộ thành công có thể chỉ mở quyền **sử dụng một khóa**. Dịch vụ không cần biết người dùng dùng ngón tay nào, khuôn mặt nào, hay họ đã chọn PIN thay thế, trừ khi giao thức và chính sách cụ thể cung cấp thông tin đó một cách được bảo vệ.

So sánh hai thông báo:

- “Vân tay đã được nhận diện trên thiết bị”: mô tả kết quả **xác minh cục bộ**.
- “Đã xác thực với dịch vụ”: cần thêm bằng chứng rằng **giao thức đăng nhập từ xa hoàn tất hợp lệ**.

Thông báo thứ nhất không tự kéo theo thông báo thứ hai.

## 2. Các khái niệm cần phân biệt

### 2.1. Đặc điểm sinh học, mẫu và template

- **Đặc điểm sinh học (biometric characteristic):** đặc tính của con người được sử dụng cho đối sánh, chẳng hạn đặc điểm vân tay, khuôn mặt hoặc mống mắt.
- **Mẫu thu nhận (biometric sample):** dữ liệu lấy từ cảm biến khi đăng ký hoặc xác minh, có thể là ảnh hay tín hiệu đo.
- **Mẫu đặc trưng (biometric template/reference):** biểu diễn đặc trưng được rút ra để so sánh trong những lần sau. Template **không nhất thiết là ảnh gốc**.
- **Phép đối sánh (matching):** so sánh mẫu vừa thu với dữ liệu tham chiếu theo thuật toán và ngưỡng quyết định.
- **Kết quả xác minh người dùng:** kết luận cục bộ theo cơ chế của authenticator, không nhất thiết chỉ ra phương thức sinh trắc học nào đã được dùng.
- **Authenticator:** phương tiện tạo bằng chứng cho dịch vụ, ví dụ thiết bị giữ khóa riêng và ký thử thách.

Template dù khác ảnh thô vẫn là **dữ liệu sinh trắc học nhạy cảm**. Không được mặc định template là dữ liệu vô hại hay không thể suy ra, liên kết hoặc lạm dụng. Độ an toàn phụ thuộc thuật toán, mô hình lưu trữ, khả năng tấn công vào hệ thống và cách dữ liệu được sử dụng.

### 2.2. Sinh trắc học là yếu tố nào?

Trong phân loại MFA truyền thống:

| Nhóm yếu tố | Ví dụ |
| --- | --- |
| **Thứ bạn biết** (*knowledge*) | Mật khẩu, PIN |
| **Thứ bạn có/kiểm soát** (*possession*) | Khóa bảo mật, thiết bị chứa khóa mật mã |
| **Thuộc tính vốn có của bạn** (*inherence*) | Vân tay, khuôn mặt được xác minh qua cơ chế phù hợp |

Sinh trắc học thuộc nhóm **inherence**, nhưng **không phải một bí mật có thể thay đổi đơn giản như mật khẩu**. Dấu vân tay có thể được để lại trên vật dụng, khuôn mặt có thể xuất hiện trong ảnh, và một mẫu sinh trắc học khi bị xâm phạm có thể khó hoặc không thể “đổi” theo cách thay password.

Do đó, một thiết kế tốt thường **không dùng sinh trắc học làm khóa truy cập gửi tới mọi dịch vụ**; thay vào đó dùng nó để kích hoạt một phương tiện được bảo vệ, với giao thức mật mã cung cấp bằng chứng từ xa.

## 3. Luồng mẫu: sinh trắc học mở quyền dùng khóa, dịch vụ xác minh chữ ký

Trong một kiến trúc kiểu FIDO2/WebAuthn, phương tiện xác thực có thể giữ **khóa riêng** gắn với thông tin đăng ký tại dịch vụ; dịch vụ lưu **khóa công khai** hoặc bản ghi credential tương ứng.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant D as Thiết bị / Authenticator
    participant B as Trình duyệt / Ứng dụng
    participant S as Dịch vụ xác thực
    U->>B: Yêu cầu đăng nhập
    B->>S: Bắt đầu phiên đăng nhập
    S-->>B: Thử thách mới và yêu cầu xác thực
    B->>D: Yêu cầu tạo bằng chứng
    D->>U: Yêu cầu xác minh tại thiết bị
    U->>D: Vân tay / khuôn mặt / PIN theo chính sách
    D->>D: Xác minh cục bộ, nếu thành công mới cho dùng khóa
    D-->>B: Kết quả mật mã và thông tin trạng thái phù hợp
    B-->>S: Bằng chứng theo giao thức
    S->>S: Kiểm chữ ký, thử thách, origin/RP, chính sách
    S-->>B: Chấp nhận hoặc từ chối xác thực
```

**Đăng ký diễn ra trước:** phải có quá trình liên kết credential với tài khoản và bảo vệ bước đăng ký authenticator. Sơ đồ trên chỉ mô tả một lần sử dụng credential đã đăng ký.

Những ý chính:

1. Máy chủ đưa ra một **challenge mới** để hạn chế việc phát lại bằng chứng cũ.
2. Thành phần thiết bị yêu cầu người dùng thực hiện thao tác theo chính sách, có thể là xác minh sinh trắc học **hoặc PIN của thiết bị**.
3. Sau khi điều kiện kích hoạt đạt, phương tiện dùng khóa riêng tạo **chữ ký** cho dữ liệu xác thực được giao thức xác định.
4. Dịch vụ kiểm chứng bằng khóa công khai và các thuộc tính an ninh liên quan.
5. **Dữ liệu sinh trắc học thô không bắt buộc được gửi lên máy chủ**, và trong thiết kế WebAuthn thông thường không nằm trong assertion gửi tới relying party.

Không suy ra rằng mọi giải pháp mang nhãn “đăng nhập bằng khuôn mặt” đều hoạt động như vậy. Một hệ thống kiểm tra selfie từ xa có thể **thật sự tải ảnh hoặc video lên máy chủ** — đó là kiến trúc khác, có mức rủi ro dữ liệu khác.

### Điều dịch vụ từ xa có thể và không thể kết luận

Dịch vụ có thể xác minh rằng một authenticator đã tạo bằng chứng hợp lệ cho yêu cầu và rằng các cờ/trường được giao thức hỗ trợ đáp ứng chính sách.

Dịch vụ **không tự nhiên biết**:

- Người dùng đã dùng ngón tay nào hoặc có sử dụng vân tay thay vì PIN không.
- Người đang cầm thiết bị là ai về mặt danh tính pháp lý.
- Cảm biến vừa dùng có mức chống giả mạo cao chỉ vì giao diện hiển thị biểu tượng sinh trắc học.
- Thiết bị tuyệt đối không bị chiếm quyền.
- Người dùng có quyền thực hiện mọi hành động sau đăng nhập.

Những kết luận bổ sung cần **bằng chứng và chính sách riêng**, không thể suy từ một lần mở khóa thành công.

## 4. Ranh giới tin cậy: dữ liệu đi qua đâu?

Có thể chia hệ thống thành các vùng:

```text
[Con người]
   │ đặc điểm sinh học
   ▼
[Cảm biến / xử lý sinh trắc học]
   │ kết quả đối sánh theo cơ chế thiết bị
   ▼
[Thành phần xác minh người dùng / authenticator]
   │ quyền dùng khóa và bằng chứng mật mã
   ▼
[Trình duyệt hoặc ứng dụng]
   │ thông điệp xác thực qua kênh được bảo vệ
   ▼
[Dịch vụ xác minh / tài khoản từ xa]
   │ quyết định xác thực và chính sách
   ▼
[Phiên đăng nhập / yêu cầu tài nguyên]
```

Mỗi mũi tên là một **ranh giới** cần được đánh giá. Đặc biệt:

- **Cảm biến → thuật toán đối sánh:** dữ liệu có thể bị giả, thay thế hoặc bị thu thập quá mức nếu phần cứng/phần mềm không đáng tin.
- **Đối sánh → kích hoạt khóa:** kẻ tấn công có thể tìm cách bỏ qua xác minh người dùng hoặc gọi API sử dụng khóa không đúng điều kiện.
- **Authenticator → ứng dụng:** hệ điều hành, ứng dụng độc hại, quyền hệ thống và cơ chế xác nhận giao dịch có thể ảnh hưởng điều người dùng nhìn thấy.
- **Ứng dụng → dịch vụ:** phải bảo vệ challenge, origin, định danh dịch vụ và tính toàn vẹn của bằng chứng.
- **Dịch vụ → phiên:** một phiên bị đánh cắp sau đăng nhập có thể bị lạm dụng dù bước sinh trắc học trước đó hợp lệ.

Nhiều thiết bị có thành phần bảo vệ khóa/cơ chế đối sánh như secure element hoặc vùng thực thi cô lập. **Không nên mặc định mọi thiết bị đều có cùng khả năng bảo vệ, hay mọi mẫu sinh trắc học luôn nằm trong một phần cứng cụ thể.** Cần đọc đặc tính và giới hạn của nền tảng/thiết bị được triển khai.

## 5. “Một chạm” có thể đại diện cho nhiều yếu tố không?

**Có thể**, nhưng không được kết luận chỉ bằng số thao tác giao diện.

Ví dụ một authenticator được thiết kế để dùng khóa riêng do thiết bị kiểm soát (**possession**) và chỉ cho phép tạo bằng chứng sau khi xác minh người dùng bằng vân tay (**inherence**) hoặc PIN (**knowledge**). Theo cấu trúc và tiêu chí của hệ thống đánh giá, nó có thể hoạt động như một **authenticator đa yếu tố** dù người dùng chỉ chạm một lần.

Tuy vậy, phải chứng minh các giả định an ninh:

| Câu hỏi | Vì sao cần hỏi? |
| --- | --- |
| Khóa riêng thực sự được bảo vệ thế nào? | Nếu khóa có thể bị sao chép/lấy ra dễ dàng thì yếu tố kiểm soát phương tiện suy yếu |
| Xác minh người dùng có bắt buộc trước khi ký không? | Nếu được ký không cần UV, không được coi mọi assertion là bằng chứng đã xác minh người dùng |
| Dùng vân tay, PIN hay chỉ chạm hiện diện? | Các cơ chế này có tính chất bảo đảm khác nhau |
| Có phương thức mở khóa dự phòng yếu hơn không? | Kẻ tấn công có thể chọn đường dễ hơn |
| Có thể đăng ký credential mới qua phiên yếu không? | Tài khoản có thể bị chiếm qua bước enrollment/recovery |
| Thiết bị có bị chia sẻ hoặc người khác đăng ký mẫu sinh trắc học không? | “Có người được thiết bị chấp nhận” chưa đủ chứng minh đúng chủ tài khoản |
| Authenticator bị sao lưu/đồng bộ ra sao? | Rủi ro và khả năng phục hồi khác nhau giữa credential gắn thiết bị và credential đồng bộ |

**Tính độc lập yếu tố** không có nghĩa hai yếu tố không bao giờ dùng chung thiết bị. Điểm cốt lõi là một sự cố đơn lẻ có thể phá vỡ cả hai cơ chế đến mức nào, và có cơ chế bảo vệ để chống lạm dụng chung hay không.

### Ví dụ cần phân biệt

| Trải nghiệm | Có thể kết luận gì? | Không được suy diễn |
| --- | --- | --- |
| Nhập mật khẩu + PIN của cùng tài khoản | Hai giá trị thuộc nhóm knowledge | Không tự thành MFA |
| Mật khẩu + mã từ ứng dụng OTP đã đăng ký | Có thể là hai nhóm yếu tố | Không tự chống phishing hoặc malware trên thiết bị |
| Vân tay mở màn hình, rồi nhập mật khẩu website | Thiết bị đã qua mở khóa cục bộ | Website không nhất thiết biết hoặc xác minh yếu tố sinh trắc học |
| Chạm vân tay rồi WebAuthn ký bằng khóa được bảo vệ | Có thể dùng authenticator có UV cùng khả năng kiểm soát khóa | Không thể mặc định server biết đã dùng vân tay thay vì PIN |
| Mở ứng dụng OTP bằng khuôn mặt | Ứng dụng có một lớp khóa cục bộ | Không tự biến giao thức OTP thành phương thức chống phishing |
| Nhận diện khuôn mặt từ camera gửi lên server | Dịch vụ có thể đang xử lý dữ liệu sinh trắc học từ xa | Không tương đương về riêng tư và bằng chứng với khóa bảo mật WebAuthn |

## 6. User presence và user verification không phải một

Trong những giao thức và authenticator hỗ trợ, cần phân biệt:

- **User presence (UP):** có tương tác thể hiện người dùng hiện diện, ví dụ chạm vào khóa hoặc thực hiện thao tác xác nhận được thiết kế cho mục đích này.
- **User verification (UV):** authenticator đã thực hiện một cơ chế xác minh người dùng cục bộ theo khả năng và chính sách của nó, chẳng hạn PIN hoặc sinh trắc học.
- **Xác thực thành công ở dịch vụ:** verifier kiểm tra bằng chứng, yêu cầu của phiên và thuộc tính liên quan rồi chấp nhận.

Trong WebAuthn, các **cờ trạng thái có trong dữ liệu xác thực được bảo vệ bởi bằng chứng mật mã** cho phép relying party đánh giá liệu UP/UV có được báo cáo hay không. Khi chính sách yêu cầu UV, phía dịch vụ phải thực thi yêu cầu đó; không chỉ tin lời mô tả giao diện như “hãy dùng vân tay”.

Một vài giới hạn quan trọng:

1. **UP không đồng nghĩa UV.** Chạm khóa có thể thể hiện sự hiện diện nhưng chưa xác minh danh tính người đang chạm.
2. **UV không cho biết chính xác loại sinh trắc học.** Cờ UV có thể được thiết lập sau một phương thức được hỗ trợ khác như PIN.
3. **UV thành công không tự xác định danh tính pháp lý.** Việc liên kết authenticator với tài khoản và quản lý người dùng đăng ký trên thiết bị vẫn quan trọng.
4. **Không thể chỉ từ một cờ suy ra toàn bộ chất lượng phần cứng hoặc chống giả mạo.** Đánh giá authenticator cần thêm đặc tính sản phẩm/chính sách khi mức rủi ro đòi hỏi.
5. **Máy chủ phải xác minh toàn bộ giao thức**, gồm tính hợp lệ của challenge, danh tính dịch vụ/origin theo ngữ cảnh, chữ ký và trạng thái credential, không chỉ một trường UV.

### User verification và step-up

Với giao dịch nhạy cảm, một dịch vụ có thể yêu cầu **bằng chứng xác thực mới với UV hoặc một phương thức mạnh hơn**, thay vì mặc định phiên đăng nhập trước đó vẫn đủ. Đây là **step-up authentication**.

Step-up không cấp thêm quyền nghiệp vụ. Nếu người dùng không có quyền duyệt giao dịch, họ vẫn bị từ chối sau khi thực hiện UV thành công.

## 7. Mức bảo đảm xác thực không phải một nhãn “có vân tay”

Mức bảo đảm phụ thuộc **cả hệ thống** chứ không chỉ độ chính xác của cảm biến.

Một phép đánh giá cần xét:

- **Đăng ký danh tính và credential:** ai gắn phương tiện với tài khoản, qua quy trình nào, có kiểm tra phù hợp không?
- **Kiểm soát phương tiện:** khóa riêng có thể bị xuất, sao chép, đồng bộ hay chia sẻ như thế nào?
- **Xác minh người dùng:** có UV không, phương thức nào có thể thỏa mãn UV, kẻ tấn công có thể bỏ qua không?
- **Chống giả mạo dữ liệu sinh trắc học:** cảm biến/thuật toán xử lý ảnh giả, vật mẫu giả và các bất thường ra sao?
- **Giao thức:** bằng chứng có ràng buộc với dịch vụ và thử thách không, có chống phishing/phát lại không?
- **Vòng đời:** thêm phương tiện, reset PIN, thay thiết bị, phục hồi tài khoản và thu hồi credential có được bảo vệ tương xứng không?
- **Phiên và phân quyền:** khi đã đăng nhập, session/token và từng hành động có được bảo vệ đúng không?
- **Điều kiện thiết bị:** hệ điều hành, bản vá, quyền ứng dụng, root/jailbreak, malware và vùng bảo vệ khóa có ảnh hưởng gì?

Một authenticator có độ chính xác so khớp sinh trắc học cao nhưng cho phép phục hồi tài khoản chỉ bằng một cuộc gọi xác minh yếu vẫn có thể tạo ra **đường chiếm quyền tài khoản dễ hơn bước đăng nhập chính**.

Tương tự, **các mức bảo đảm trong một tiêu chuẩn cụ thể** là kết quả đánh giá theo các tiêu chí và điều kiện được quy định, không thể tự gắn nhãn một cấp độ chỉ vì có cảm biến vân tay hay passkey. Nếu tổ chức áp dụng các mức AAL hoặc yêu cầu tuân thủ, cần đánh giá **toàn bộ phương thức, authenticator, phiên và quy trình vận hành** theo tiêu chuẩn/phiên bản thực sự áp dụng.

## 8. Dữ liệu sinh trắc học nhạy cảm ở những lớp nào?

Dữ liệu có thể xuất hiện dưới nhiều dạng:

| Loại dữ liệu | Ví dụ | Rủi ro |
| --- | --- | --- |
| Mẫu thô | Ảnh khuôn mặt, ảnh vân tay, đoạn âm thanh hoặc video | Lộ đặc điểm nhận diện, dùng lại hoặc lạm dụng ngoài mục đích |
| Template/đặc trưng | Vectơ đặc trưng, dữ liệu tham chiếu sinh trắc học | Có thể bị lạm dụng đối sánh, liên kết danh tính hoặc hỗ trợ tấn công tùy thiết kế |
| Kết quả so khớp | Điểm tương đồng, quyết định pass/fail | Tiết lộ thông tin về đối sánh, có thể giúp dò đoán khi bị truy cập rộng |
| Metadata đăng ký | Thiết bị, thời điểm, phương thức sinh trắc học, trạng thái đăng ký | Lộ thông tin về người dùng, thiết bị và lịch sử bảo mật |
| Sự kiện xác thực | “UV hoàn tất”, loại authenticator, kết quả đăng nhập | Có thể cần audit nhưng vẫn là dữ liệu liên quan hành vi cá nhân |
| Bản sao phụ | Crash dump, log, backup, telemetry, ảnh chụp màn hình | Bị bỏ quên ngoài vòng đời xóa dữ liệu chính |

**Không nên chỉ bảo vệ ảnh gốc rồi xem template, dữ liệu điểm số và backup là không nhạy cảm.** Mức độ rủi ro phụ thuộc khả năng liên kết, khai thác, ghép dữ liệu và tác động tới người dùng.

### Vì sao dữ liệu này khác password?

Password có thể được thay đổi bằng cách tạo chuỗi mới và thu hồi mật khẩu cũ. Một người **không thể thay đổi vân tay hoặc khuôn mặt theo cách tương tự**. Nếu một mẫu sinh trắc học bị sử dụng trái phép, việc “xóa bản đã lộ” ở một hệ thống không bảo đảm bản sao ở nơi khác biến mất hoặc đặc điểm sinh học không còn bị lợi dụng.

Một kỹ thuật tạo template có thể được thiết kế nhằm hạn chế việc tái dựng hoặc liên kết giữa các dịch vụ, nhưng **không nên hứa rằng mọi template là không thể đảo ngược hoặc hoàn toàn vô hại**. Cần bằng chứng bảo mật cụ thể cho thuật toán và cách vận hành.

## 9. Xác minh cục bộ và xác minh sinh trắc học từ xa là hai kiến trúc khác nhau

### Kiến trúc A — Kích hoạt authenticator tại thiết bị

```text
Người dùng → cảm biến của thiết bị
              ↓
        đối sánh cục bộ
              ↓
       cho phép dùng khóa
              ↓
         chữ ký mật mã
              ↓
       dịch vụ kiểm chữ ký
```

Khi được thiết kế đúng, dịch vụ từ xa không cần thu ảnh vân tay/khuôn mặt để xử lý lần đăng nhập này. Nó vẫn cần quản lý **public key, credential ID, kết quả xác thực, metadata tài khoản và log thích hợp**.

### Kiến trúc B — Dịch vụ nhận ảnh hoặc video để đối sánh

```text
Người dùng → camera / ứng dụng thu nhận
              ↓
         ảnh/video hoặc đặc trưng
              ↓
       truyền và xử lý phía dịch vụ
              ↓
    so khớp / kiểm tra tính sống / quyết định
```

Kiến trúc này có thể được sử dụng cho **identity proofing**, xác minh tài liệu hoặc xác minh sinh trắc học từ xa theo nhu cầu cụ thể. Nó mở thêm những câu hỏi về đồng ý, mục đích, truyền dữ liệu, bên xử lý, lưu trữ, xóa, bảo vệ mẫu, sai số và quyền khiếu nại.

**Không phải mọi ứng dụng có bước selfie đều là MFA theo nghĩa có hai yếu tố độc lập.** Chụp ảnh khuôn mặt đối chiếu với hồ sơ có thể là một phép kiểm tra sinh trắc học; cần xem liệu còn yếu tố nào khác, bằng chứng có thể bị thay thế và tài khoản đã được liên kết chính xác chưa.

### Câu hỏi đầu tiên khi review một sản phẩm

**“Dữ liệu sinh trắc học thô và template có rời khỏi thiết bị không; nếu có, chúng được gửi đến ai, để làm gì và được giữ bao lâu?”**

Đừng chấp nhận câu trả lời “chúng tôi dùng AI và mã hóa” như một mô tả kiến trúc đầy đủ. Mã hóa đường truyền không giải quyết quyền đọc ở phía người nhận hay bản sao dữ liệu trong hệ thống phân tích.

## 10. Các điểm thất bại trong so khớp và giả mạo

Sinh trắc học là một **phép đo có sai số**, không phải so sánh chính xác hai mật khẩu giống hệt nhau.

Hai tình huống cần phân biệt:

- **Chấp nhận nhầm (false accept):** hệ thống chấp nhận một mẫu không thuộc người được phép, hoặc chấp nhận tấn công giả mạo.
- **Từ chối nhầm (false reject):** hệ thống từ chối người hợp lệ vì điều kiện thu nhận, sai số hoặc đặc điểm cơ thể thay đổi.

Những chỉ số như *false match rate* và *false non-match rate* đo các loại lỗi đối sánh trong điều kiện đánh giá đã định. **Tỷ lệ lỗi đối sánh không tự đại diện cho xác suất một hệ thống hoàn chỉnh bị chiếm tài khoản**, vì hệ thống còn có cơ chế chống giả mạo, giới hạn thử, bảo vệ khóa và phục hồi.

### Giả mạo sinh trắc học và presentation attack

Một số dạng tấn công cần xét:

- Sử dụng ảnh, mặt nạ, video hoặc vật mẫu nhằm đánh lừa cảm biến.
- Phát lại dữ liệu ở đường vào hoặc thay kết quả của thành phần đối sánh nếu hệ thống thiếu bảo vệ ranh giới.
- Lạm dụng một người dùng khác đã được đăng ký vân tay/khuôn mặt trên thiết bị dùng chung.
- Ép buộc người dùng xác minh dưới áp lực; sinh trắc học không tự bảo vệ khỏi cưỡng ép.
- Vượt qua bước xác minh người dùng bằng lỗi phần mềm hoặc khai thác thiết bị.

**Presentation Attack Detection (PAD)** là cơ chế nhằm phát hiện một số kiểu trình bày mẫu giả. Không nên dịch PAD thành bảo đảm “không thể giả mạo”; khả năng phát hiện phụ thuộc cảm biến, thuật toán, loại tấn công và điều kiện đánh giá.

Các biện pháp phù hợp gồm bảo vệ đường cảm biến→authenticator, giới hạn số lần thử, chính sách khóa/tạm dừng, phần cứng và phần mềm đáng tin, kiểm thử khả năng chống giả mạo và kênh báo cáo sự cố. Không được sử dụng dữ liệu người thật cho thử nghiệm nếu chưa có cơ sở cho phép và biện pháp bảo vệ quyền riêng tư.

### Tính công bằng và khả năng tiếp cận

Chất lượng thu nhận hoặc đối sánh có thể khác giữa người dùng, điều kiện ánh sáng, đặc điểm sinh học, tình trạng khuyết tật hoặc thiết bị. Vì vậy:

- Không dùng một phép đối sánh thất bại làm kết luận chắc chắn rằng người dùng gian lận.
- Cần đường xác minh thay thế **có mức an toàn tương xứng**, không mang tính phân biệt đối xử.
- Kiểm tra tỷ lệ từ chối sai và trải nghiệm trên nhóm người dùng/thiết bị đại diện theo cơ sở pháp lý và nguyên tắc riêng tư.
- Cung cấp hỗ trợ nếu người dùng không thể sử dụng vân tay hoặc khuôn mặt.

Một phương thức an toàn nhưng loại trừ người dùng hợp lệ có thể khiến tổ chức phải mở đường trợ giúp quá yếu, từ đó vô tình làm giảm an toàn tổng thể.

## 11. Rủi ro của thiết bị dùng chung và nhiều mẫu được đăng ký

Giả sử một điện thoại có ba mẫu vân tay: chủ thiết bị, người thân và một người từng được cho mượn điện thoại. Một ứng dụng yêu cầu “xác minh bằng vân tay” có thể nhận kết quả xác minh người dùng cục bộ từ thiết bị, nhưng dịch vụ từ xa **không mặc định biết mẫu nào đã được sử dụng**.

Điều đó tạo ra ranh giới quan trọng:

- **Thiết bị xác minh một người được thiết bị chấp nhận**.
- **Dịch vụ muốn xác thực đúng chủ tài khoản**.

Hai câu không phải lúc nào cũng tương đương.

Các câu hỏi phải giải quyết theo sản phẩm và chính sách:

1. Ai có quyền thêm hoặc xóa mẫu sinh trắc học trên thiết bị?
2. Khi có mẫu mới được đăng ký, credential dùng cho dịch vụ còn được cho phép sử dụng không?
3. Nền tảng có cơ chế khóa/vô hiệu hóa khóa khi cấu hình sinh trắc học thay đổi không?
4. Tài khoản có thể được dùng bởi nhiều người trên cùng thiết bị không?
5. Có yêu cầu credential riêng theo người hoặc thiết bị cho hành động nhạy cảm không?

**Không được giả định mọi khóa bảo vệ bằng sinh trắc học đều tự hủy khi thêm một vân tay mới.** Hành vi phụ thuộc nền tảng, cách tạo khóa và chính sách phần cứng/phần mềm.

## 12. PIN dự phòng: tiện ích cần thiết nhưng ảnh hưởng mức bảo đảm

Nhiều authenticator cho phép **PIN hoặc một phương thức khác** khi sinh trắc học thất bại, cảm biến hỏng hoặc người dùng không thể sử dụng sinh trắc học.

Đây là thiết kế có thể hợp lý vì:

- Đặc điểm sinh học không phải lúc nào cũng thu được (tay bị thương, điều kiện môi trường, thay đổi ngoại hình).
- Sinh trắc học có tỷ lệ từ chối nhầm.
- Một số người không thể hoặc không muốn dùng phương thức sinh trắc học.
- Cần có khả năng tiếp tục sử dụng tài khoản một cách tiếp cận được.

Nhưng phải đánh giá **đường dễ nhất để kẻ tấn công kích hoạt phương tiện**.

| Cơ chế | Lợi ích | Điều cần kiểm soát |
| --- | --- | --- |
| Sinh trắc học cục bộ | Nhanh, thuận tiện | Chống giả mạo, bảo vệ mẫu, sai số, thay đổi enrollment |
| PIN của authenticator | Thay thế khi sinh trắc học không khả dụng | Độ khó đoán, giới hạn thử, chống dò trực tuyến/ngoại tuyến theo thiết kế |
| Mật khẩu hệ điều hành | Hỗ trợ thiết bị và khôi phục | Ai có thể biết/reset và khả năng dùng để mở khóa credential |
| Recovery code | Trợ giúp khi mất phương tiện | Cấp, lưu, sử dụng một lần, thu hồi và thông báo |
| Helpdesk phục hồi | Cần cho một số trường hợp | Chống social engineering, xác minh có căn cứ, ghi audit |

**PIN vẫn là yếu tố knowledge**. Khi dùng cùng một authenticator giữ khóa mật mã, nó có thể là phương thức UV thay cho sinh trắc học. Tuy nhiên, **việc có PIN dự phòng không có nghĩa mọi đường kích hoạt đều mạnh như nhau**. Tổ chức cần biết phương thức dự phòng nào được hỗ trợ và có phù hợp mức rủi ro không.

## 13. Passkey gắn thiết bị và passkey đồng bộ

Trong môi trường sử dụng passkey, khả năng lưu và sao lưu credential rất quan trọng.

### Credential gắn với thiết bị

Khóa riêng được quản lý bởi authenticator và chính sách có thể giới hạn khả năng xuất/di chuyển. Mất thiết bị có thể đòi hỏi một credential dự phòng hoặc quy trình khôi phục được bảo vệ.

### Credential có thể đồng bộ

Một số hệ sinh thái hỗ trợ đồng bộ credential giữa các thiết bị qua tài khoản/dịch vụ đồng bộ. Việc này cải thiện khả năng sử dụng và phục hồi, nhưng đưa thêm các ranh giới như:

- Bảo mật tài khoản đồng bộ.
- Chính sách thêm thiết bị mới.
- Cơ chế bảo vệ khóa khi đồng bộ và lưu.
- Khả năng khôi phục tài khoản đồng bộ.
- Quyền truy cập khi một thiết bị bị mất hoặc bị chiếm.

Đừng đánh đồng mọi passkey đồng bộ là không an toàn, cũng đừng coi mọi khóa gắn thiết bị tự đạt mức bảo đảm cao nhất. **Cần đánh giá vòng đời và khả năng bảo vệ thực tế** của hệ sinh thái, cùng mức rủi ro của giao dịch.

Một máy chủ xác thực thường kiểm tra bằng chứng từ credential đã đăng ký; việc credential được đồng bộ có thể ảnh hưởng chính sách, nhưng **không làm máy chủ tự biết người dùng đã dùng vân tay ở thiết bị cụ thể nào**.

## 14. Đăng ký và thay phương tiện: ranh giới dễ bị bỏ sót

Bảo vệ lần đăng nhập chính chưa đủ. Một tài khoản có thể bị chiếm qua việc:

- Thêm passkey/thiết bị mới từ một phiên đã bị đánh cắp.
- Thay số điện thoại hoặc email phục hồi qua xác minh yếu.
- Vô hiệu hóa yêu cầu MFA bằng một quy trình hỗ trợ thiếu kiểm tra.
- Đăng ký mẫu sinh trắc học mới trên thiết bị dùng chung hoặc bị chiếm.
- Dùng mã dự phòng bị lộ.
- Lợi dụng chính sách tin thiết bị quá lâu sau khi nhân sự rời tổ chức.

Một quy trình quản trị vòng đời nên phân biệt:

| Sự kiện | Kiểm soát gợi ý |
| --- | --- |
| Đăng ký authenticator đầu tiên | Xác minh tài khoản đúng và mức bằng chứng tương xứng |
| Thêm authenticator mới | Yêu cầu phiên đủ mới, step-up nếu cần, cảnh báo kênh cũ |
| Thay hoặc reset yếu tố mở khóa | Kiểm tra quy định của nền tảng và tín hiệu rủi ro |
| Mất thiết bị | Thu hồi credential/session có nguy cơ, hỗ trợ khôi phục an toàn |
| Đổi điện thoại hoặc chuyển thiết bị | Liên kết thiết bị mới với tài khoản qua quy trình được kiểm soát |
| Tài khoản bị nghi chiếm | Tạm khóa, bảo toàn bằng chứng, đánh giá credential và recovery |
| Người dùng rời tổ chức | Thu hồi quyền, phiên và phương tiện được tổ chức quản lý |

Bất kỳ phương thức phục hồi nào cũng cần có **chủ sở hữu, tiêu chí cho phép, log kiểm toán và giới hạn lạm dụng**. Một quy trình “gọi điện cho hỗ trợ rồi bỏ MFA” có thể trở thành điểm yếu nghiêm trọng.

## 15. Quyền riêng tư: giảm thu thập trước khi nghĩ đến mã hóa

Nguyên tắc tốt nhất với dữ liệu sinh trắc học là: **nếu bài toán có thể giải quyết bằng bằng chứng mật mã mà không cần thu mẫu sinh trắc học về máy chủ, hãy cân nhắc kiến trúc đó trước**.

Các câu hỏi thiết kế:

1. **Mục đích:** việc thu nhận có thực sự cần cho xác thực hay chỉ để tăng tiện ích?
2. **Giảm thiểu dữ liệu:** có cần ảnh/video thô không, hay chỉ cần bằng chứng phương tiện đã xác minh người dùng?
3. **Vị trí xử lý:** việc so khớp có thể diễn ra cục bộ trên thiết bị không?
4. **Giới hạn mục đích:** dữ liệu có bị sử dụng để theo dõi, quảng cáo, phân tích hành vi hoặc huấn luyện hệ thống khác không?
5. **Minh bạch:** người dùng có hiểu dữ liệu đi đâu, ai xử lý và khi nào bị xóa không?
6. **Lựa chọn:** có phương thức khác an toàn, tiếp cận được và phù hợp với người không sử dụng sinh trắc học không?
7. **Lưu trữ và xóa:** thời hạn nào hợp lý, có bản sao trong backup/telemetry không?
8. **Chia sẻ:** bên thứ ba nào có thể đọc hoặc xử lý dữ liệu?
9. **Quyền truy cập:** ai được phép xem dữ liệu thô/template và để làm gì?
10. **Tác động:** nếu lộ dữ liệu, người dùng sẽ bị ảnh hưởng lâu dài ra sao?

Dữ liệu sinh trắc học có thể chịu **quy định pháp luật đặc biệt** tùy khu vực, loại hệ thống và mục đích sử dụng. Vì thế phải đánh giá yêu cầu hiện hành với nhóm pháp lý/riêng tư có thẩm quyền, thay vì giả định chỉ cần người dùng bấm “đồng ý” là đủ cơ sở xử lý mọi loại dữ liệu.

### Các biện pháp khi thật sự phải xử lý dữ liệu

- Giới hạn quyền truy cập và tách môi trường.
- Mã hóa khi truyền và khi lưu theo mô hình đe dọa.
- Không đưa ảnh/template vào log, crash dump, hệ thống phân tích hoặc ticket hỗ trợ.
- Có kiểm soát sao chép, xuất dữ liệu, backup và thời hạn giữ.
- Tách danh tính và mẫu sinh trắc học khi khả thi, hạn chế liên kết chéo.
- Có quy trình xóa, xác nhận xóa, xử lý sự cố và phản hồi người dùng.
- Kiểm thử bảo vệ template và khả năng chống giả mạo, không chỉ kiểm tra chức năng “mở khóa được”.

**Mã hóa không xóa rủi ro từ bên đã được cấp quyền giải mã** hoặc từ việc người dùng bị ép cung cấp mẫu. Đây là lý do giảm thu thập và chọn ranh giới xử lý có giá trị ngang với biện pháp mật mã.

## 16. Log và bằng chứng: nên giữ điều gì?

Hệ thống cần audit để điều tra đăng nhập bất thường nhưng không nên thu thập dữ liệu sinh trắc học nhiều hơn cần thiết.

| Có thể cần ghi (theo chính sách) | Tránh ghi |
| --- | --- |
| Thời điểm và mã sự kiện xác thực | Ảnh khuôn mặt, vân tay hoặc video thô |
| Tài khoản/credential ID dạng tham chiếu phù hợp | Template sinh trắc học |
| Kết quả thành công/thất bại | Mã PIN hoặc dữ liệu nhập để mở khóa |
| Thông tin phương thức ở mức được phép (ví dụ UV có/không) | Đặc điểm sinh trắc học chi tiết không cần cho dịch vụ |
| Thiết bị hoặc nguồn đăng nhập đã được giảm thiểu dữ liệu | Bản dump bộ nhớ chứa dữ liệu nhạy cảm |
| Hoạt động đăng ký/thu hồi credential | Khóa riêng hoặc secret khôi phục |
| Mã lý do chính sách và tương quan sự cố | Dữ liệu định danh pháp lý không cần thiết |

Cũng không nên suy diễn **cờ UV bằng chứng “đã quét vân tay”** trong audit: đó có thể là kết quả xác minh bằng PIN. Mô tả log cần phản ánh đúng dữ liệu mà hệ thống thực sự có.

Ví dụ một record logic đã giảm dữ liệu:

```yaml
event: authentication_completed
account_reference: "user-042"
credential_reference: "cred-7"
result: success
user_verification: true
method_detail: "not_asserted_by_server"
risk_decision: permitted
```

Đây chỉ là cấu trúc minh họa, không phải định dạng log chuẩn cho mọi hệ thống. Trường `user_verification: true` **không có nghĩa hệ thống biết người dùng đã dùng vân tay**.

## 17. Đánh giá một thiết kế qua ma trận ranh giới

Giả sử doanh nghiệp cân nhắc ba giải pháp:

| Phương án | Dữ liệu về máy chủ | Điểm mạnh | Điểm cần làm rõ |
| --- | --- | --- | --- |
| A. Passkey có UV cục bộ | Bằng chứng mật mã và metadata cần thiết | Hạn chế thu mẫu sinh trắc học từ xa, hỗ trợ ràng buộc origin | Cách bảo vệ credential, UV, recovery, device sharing |
| B. Mật khẩu + TOTP, ứng dụng OTP mở bằng vân tay | Mật khẩu và mã OTP qua giao thức đăng nhập | Có thể tăng độ an toàn so với chỉ mật khẩu | OTP vẫn có thể bị phishing; mở ứng dụng bằng vân tay không chứng minh verifier đã kiểm tra vân tay |
| C. Selfie tải lên máy chủ để so khớp | Có thể có ảnh/video và dữ liệu đặc trưng | Có thể phục vụ bài toán xác minh danh tính từ xa | Mục đích, tính cần thiết, PAD, quyền riêng tư, lưu/xóa, sai số, kiểm soát truy cập |

Không có một “điểm an toàn” duy nhất phù hợp mọi use case. Chọn giải pháp phải xuất phát từ **rủi ro cần giảm**, **mục tiêu xác thực hoặc chứng minh danh tính**, **quyền của người dùng** và **chi phí xử lý dữ liệu nhạy cảm**.

### Bộ câu hỏi review có thể dùng trong cuộc họp

1. Chúng ta đang **xác minh người dùng của authenticator**, **xác thực tài khoản từ xa** hay **chứng minh danh tính một người thật**?
2. Sinh trắc học diễn ra ở đâu: cục bộ hay server?
3. Dịch vụ nhận dữ liệu gì, có cần mẫu/template không?
4. Nếu sử dụng khóa mật mã, khóa được bảo vệ và ràng buộc vào dịch vụ như thế nào?
5. Phía dịch vụ có thực thi yêu cầu UV/challenge/credential đúng không?
6. Có thể bỏ qua sinh trắc học bằng PIN, reset hoặc đường recovery nào?
7. Khi một người thêm mẫu vân tay mới, khóa đã đăng ký còn dùng được theo chính sách nào?
8. Khi mất thiết bị hoặc tài khoản đồng bộ bị chiếm, có thể thu hồi gì?
9. Người không thể dùng sinh trắc học có lựa chọn tương đương không?
10. Log, backup và nhà cung cấp phụ nào có thể tiếp cận dữ liệu nhạy cảm?
11. Mức đảm bảo tuyên bố có dựa trên kiểm thử và tiêu chí cụ thể không?
12. Khi người dùng thu hồi quyền hoặc xóa tài khoản, dữ liệu và credential được xử lý thế nào?

## 18. Các ca kiểm thử nên có

Không cần thu ảnh vân tay thật vào bộ test để đánh giá kiến trúc. Với môi trường thử nghiệm và tài khoản được phép, có thể kiểm tra:

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| T1 | Authenticator báo chỉ có UP trong khi chính sách yêu cầu UV | Dịch vụ không chấp nhận như một lần đăng nhập đã đạt UV |
| T2 | Người dùng hủy bước xác minh tại thiết bị | Không cấp bằng chứng đăng nhập hợp lệ cho yêu cầu đó |
| T3 | Nhập PIN sai nhiều lần ở authenticator | Chính sách giới hạn thử/khóa của authenticator được thực thi |
| T4 | Challenge cũ bị dùng lại | Verifier từ chối bằng chứng không hợp lệ cho phiên hiện tại |
| T5 | Bằng chứng không gắn với đúng dịch vụ/origin | Verifier từ chối theo kiểm tra giao thức |
| T6 | Authenticator mới được thêm khi phiên yếu | Phải có quy trình nâng độ tin cậy hoặc phê duyệt phù hợp |
| T7 | Thiết bị bị mất và credential bị thu hồi | Không chấp nhận credential đã thu hồi |
| T8 | Tài khoản có nhiều mẫu sinh trắc học trên cùng thiết bị | Chính sách thể hiện đúng giới hạn về ai được thiết bị chấp nhận |
| T9 | Người dùng không thể sử dụng sinh trắc học | Có đường thay thế an toàn, tiếp cận được |
| T10 | Hệ thống ghi log lần đăng nhập | Không chứa ảnh/template/PIN hoặc khóa riêng |
| T11 | Đăng nhập thành công nhưng thiếu quyền nghiệp vụ | Yêu cầu hành động vẫn bị từ chối |
| T12 | Thu hồi vai trò hoặc kết thúc phiên | Yêu cầu mới tuân thủ chính sách cập nhật |

Đối với ca T4/T5, bài tập nên dùng **bộ kiểm thử giao thức hoặc môi trường giả lập được ủy quyền**, không thử tấn công các tài khoản/dịch vụ của người khác. Mục tiêu là xác minh chính sách và ranh giới, không phải thu thập sinh trắc học thật.

## 19. Ba tình huống cần lập luận

### Tình huống A — Điện thoại có nhiều người đăng ký vân tay

Một người sử dụng điện thoại chung với người thân và lưu passkey cho tài khoản công việc. Hệ điều hành cho phép nhiều mẫu vân tay mở khóa.

**Câu hỏi:** một thông báo “UV thành công” có chứng minh người đang đăng nhập là chính chủ tài khoản công việc không?

**Phân tích:** không tự động. Authenticator có thể chứng minh thiết bị đã chấp nhận một người theo chính sách cục bộ, nhưng chủ sở hữu mẫu sinh trắc học cụ thể có thể không được chia sẻ cho dịch vụ từ xa. Với tài khoản nhạy cảm, cần chính sách thiết bị riêng, không chia sẻ hoặc kiểm soát enrollment/phục hồi. Không suy rằng server có khả năng nhận biết “ngón tay chính chủ”.

### Tình huống B — Ứng dụng yêu cầu gửi selfie ở mọi lần đăng nhập

Một doanh nghiệp muốn tăng bảo mật bằng cách yêu cầu ảnh khuôn mặt ở mỗi lần vào ứng dụng, dù đã có đăng nhập bằng khóa mật mã có UV.

**Câu hỏi:** việc thu selfie có luôn làm xác thực mạnh hơn không?

**Phân tích:** không thể kết luận như vậy. Cần chứng minh kiểm tra bổ sung chống được đe dọa nào, có độc lập với yếu tố cũ hay không, và vì sao cần tải dữ liệu sinh trắc học lên server. Nếu không có lý do cụ thể, có thể tăng rủi ro riêng tư, sai số, gánh nặng sử dụng mà không mang lại lợi ích tương xứng.

### Tình huống C — Mất điện thoại, helpdesk cấp lại quyền qua cuộc gọi

Một tổ chức dùng passkey có xác minh vân tay nhưng cho phép helpdesk xóa toàn bộ yếu tố và đăng ký thiết bị mới chỉ sau khi người gọi biết mã nhân viên và ngày sinh.

**Câu hỏi:** ranh giới yếu nhất nằm ở đâu?

**Phân tích:** ở **quy trình khôi phục/đăng ký phương tiện mới**, vì thông tin cá nhân dễ biết không chứng minh đủ quyền kiểm soát tài khoản. Cần phương thức xác minh phục hồi mạnh và chống lừa đảo xã hội, kiểm soát cấp quyền, thông báo và audit. Độ tốt của cảm biến vân tay cũ không bù được lỗ hổng recovery.

## 20. Bài tập thực hành và thảo luận

**Bài 1 — Vẽ đường đi dữ liệu.** Với một ứng dụng đăng nhập bằng passkey có UV cục bộ, vẽ ranh giới con người → cảm biến → authenticator → ứng dụng → dịch vụ. Tại mỗi điểm ghi rõ loại dữ liệu/giá trị được truyền và nơi có thể xuất hiện dữ liệu sinh trắc học.

**Bài 2 — So sánh UP/UV.** Giải thích tình huống một khóa bảo mật chỉ yêu cầu chạm và tình huống authenticator yêu cầu thêm PIN. Bằng chứng nào khác nhau? Vì sao chạm khóa không tự chứng minh đã xác minh người dùng?

**Bài 3 — Phân loại bằng chứng.** Đánh giá bốn trải nghiệm: mật khẩu + PIN; mật khẩu + TOTP; mở ứng dụng OTP bằng vân tay; passkey dùng khóa riêng với UV. Chỉ ra yếu tố, tính độc lập, khả năng chống phishing và giả định cần kiểm chứng.

**Bài 4 — Review sản phẩm selfie.** Một nhà cung cấp nói “chúng tôi mã hóa ảnh khuôn mặt”. Hãy viết tám câu hỏi để làm rõ việc thu, lưu, so khớp, chia sẻ, thời hạn xóa, điểm yếu giả mạo và lựa chọn thay thế.

**Bài 5 — Đánh giá fallback.** Một thiết bị cho phép vân tay hoặc PIN để kích hoạt cùng credential. Viết các tiêu chí kiểm soát PIN và giới hạn thử; lý giải vì sao tổ chức không thể chỉ công bố “100% người dùng xác thực bằng vân tay”.

**Bài 6 — Chính sách thiết bị dùng chung.** Thiết kế quy định cho tài khoản công việc nhạy cảm khi nhiều người sử dụng cùng điện thoại. Phân biệt hạn chế ở thiết bị, authenticator, tài khoản và phía dịch vụ.

**Bài 7 — Khôi phục phương tiện.** Lập kịch bản mất điện thoại và đăng ký thiết bị thay thế. Nêu bước kiểm soát danh tính, cảnh báo, trì hoãn/phê duyệt theo rủi ro, thu hồi credential cũ và kiểm tra session.

**Bài 8 — Audit không lộ dữ liệu.** Thiết kế sự kiện audit tối thiểu cho một lần WebAuthn thành công, một lần UV thất bại và một lần thêm authenticator. Trình bày vì sao không cần ghi ảnh vân tay hoặc điểm đối sánh vào các log này.

**Bài 9 — Ma trận bảo đảm.** So sánh ba giải pháp tại mục 17 trên các trục: ràng buộc với dịch vụ, dữ liệu thu nhận, kiểm soát thiết bị, recovery, nguy cơ giả mạo, accessibility và khả năng thu hồi.

**Bài 10 — Kiểm thử chính sách.** Chọn ít nhất sáu ca tại mục 18, viết expected result và bằng chứng cần quan sát trong môi trường test được phép, không thu mẫu sinh trắc học thật.

### Câu hỏi tự đánh giá

1. Sinh trắc học dùng để kích hoạt authenticator khác gì với xác minh sinh trắc học trực tiếp ở máy chủ?
2. Template sinh trắc học có nhất thiết là ảnh gốc không? Nó có phải dữ liệu nhạy cảm không?
3. Trong luồng WebAuthn thông thường, dịch vụ xác minh điều gì thay vì nhận ảnh vân tay?
4. Vì sao cờ UV không chứng minh chắc chắn phương thức vừa dùng là vân tay?
5. UP và UV khác nhau ra sao?
6. Một lần chạm có thể đi cùng một authenticator nhiều yếu tố trong điều kiện nào?
7. Vì sao hai yếu tố nằm trên cùng thiết bị cần được phân tích về điểm lỗi chung?
8. Mở ứng dụng TOTP bằng Face ID/vân tay có tự làm TOTP chống phishing không?
9. Vì sao PIN dự phòng có thể quyết định mức an toàn của cả phương tiện?
10. Những vấn đề nào phát sinh khi nhiều người đăng ký vân tay trên một thiết bị?
11. Passkey đồng bộ và khóa gắn thiết bị khác nhau ở vòng đời nào?
12. PAD giải quyết nhóm rủi ro gì và vì sao không bảo đảm tuyệt đối?
13. Sai số đối sánh tác động tới bảo mật và trải nghiệm người dùng như thế nào?
14. Vì sao dữ liệu sinh trắc học lộ khó xử lý như đổi một mật khẩu bị lộ?
15. Khi nào thu selfie lên máy chủ có thể là một bước identity proofing thay vì MFA?
16. Vì sao phải xem xét đăng ký lại, recovery và thu hồi credential khi đánh giá mức bảo đảm?
17. Bằng chứng gì nên được lưu cho audit, và dữ liệu gì nên tránh?
18. Xác thực mạnh có tự cấp quyền truy cập đối tượng hoặc hành động nhạy cảm không?

## 21. Bảng thuật ngữ

| Thuật ngữ | Nghĩa trong bài |
| --- | --- |
| **Biometric sample** | Dữ liệu sinh trắc học thu từ cảm biến |
| **Biometric template/reference** | Dữ liệu đặc trưng tham chiếu phục vụ đối sánh |
| **Local biometric matching** | Đối sánh tại thiết bị hoặc thành phần cục bộ |
| **Authenticator** | Phương tiện tạo bằng chứng xác thực |
| **Possession / inherence / knowledge** | Yếu tố sở hữu / đặc tính sinh học / kiến thức |
| **User presence (UP)** | Tín hiệu tương tác hiện diện theo cơ chế authenticator |
| **User verification (UV)** | Cơ chế authenticator xác minh người sử dụng bằng phương thức được hỗ trợ |
| **WebAuthn/FIDO2** | Họ cơ chế xác thực khóa công khai, với khả năng ràng buộc credential và dịch vụ |
| **Challenge** | Dữ liệu thử thách mới mà bằng chứng xác thực phải gắn vào |
| **Origin / RP** | Nguồn web và dịch vụ relying party trong ngữ cảnh giao thức |
| **PAD** | Cơ chế phát hiện một số kiểu trình bày mẫu sinh trắc học giả |
| **False accept / false reject** | Chấp nhận nhầm / từ chối nhầm trong đối sánh |
| **Step-up** | Yêu cầu xác thực thêm khi một hành động cần mức đảm bảo cao hơn |
| **Credential recovery** | Quy trình khôi phục hoặc cấp lại khả năng xác thực |
| **Privacy by design** | Thiết kế giảm xử lý dữ liệu cá nhân/nhạy cảm ngay từ kiến trúc |

## 22. Ghi nhớ

- **Sinh trắc học có thể chỉ là cơ chế kích hoạt phương tiện**, không phải dữ liệu phải gửi lên máy chủ để đăng nhập. Trong luồng WebAuthn thông dụng, dịch vụ xác minh bằng chứng mật mã.
- **Đối sánh cục bộ, sử dụng khóa và xác thực từ xa là các bước khác nhau**; hiểu ranh giới này mới đánh giá đúng tính độc lập và mức bảo đảm.
- **UP không đồng nghĩa UV**, và UV không chứng minh hệ thống biết chính xác vân tay/khuôn mặt nào đã được dùng; PIN cũng có thể đáp ứng UV theo thiết kế.
- **Một thao tác giao diện có thể tương ứng với authenticator nhiều yếu tố**, nhưng phải kiểm tra cách bảo vệ khóa, điều kiện mở khóa, điểm lỗi chung và phương thức dự phòng.
- **Mẫu thô, template và dữ liệu liên quan sinh trắc học đều cần bảo vệ**; không coi template vô hại hoặc dễ thu hồi như mật khẩu.
- **Giảm thu thập là biện pháp riêng tư mạnh**: nếu có thể xác thực bằng chữ ký mật mã mà không nhận mẫu sinh trắc học từ xa, cần cân nhắc thiết kế đó.
- **Mức bảo đảm đến từ toàn bộ vòng đời** gồm đăng ký, sử dụng, thiết bị, chống giả mạo, fallback, đồng bộ, khôi phục và thu hồi — không phải riêng một cảm biến.
- **MFA và sinh trắc học không thay thế phân quyền hay bảo vệ phiên**. Mọi hành động nhạy cảm vẫn cần chính sách truy cập và kiểm soát phù hợp.
