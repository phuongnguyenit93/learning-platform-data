# Thời hạn, gửi lại, số lần thử và giới hạn tần suất trên kênh ngoài băng

Khi đăng nhập, người dùng có thể được yêu cầu nhập mã gửi qua SMS, nhận cuộc gọi tự động hoặc xác nhận một yêu cầu trong ứng dụng trên thiết bị đã đăng ký. Các cách này thường được mô tả là **xác thực qua kênh ngoài băng (out-of-band, OOB)**: luồng yêu cầu ban đầu diễn ra ở một kênh, còn bằng chứng hoặc thao tác xác nhận được trao đổi qua một kênh khác.

Một mã dùng một lần có thể được tạo đúng nhưng hệ thống vẫn không an toàn nếu mã tồn tại quá lâu, được gửi lại vô hạn, được phép đoán hàng nghìn lần hoặc tiếp tục hợp lệ sau khi đã sử dụng. Ngược lại, đặt thời hạn quá ngắn và khóa tài khoản sau một lần nhập sai khiến người dùng hợp lệ thường xuyên thất bại, tìm đến đường khôi phục yếu hơn.

Bài học thuộc chương **Xác thực qua kênh liên lạc** trong học phần nền tảng xác thực đa yếu tố (MFA). Trọng tâm là **bốn quyết định chính sách liên quan trực tiếp với nhau: thời hạn, gửi lại, số lần thử và giới hạn tần suất**. Nội dung là kiến thức bảo mật tổng quát, không phụ thuộc ngôn ngữ lập trình hoặc nhà cung cấp.

Sau bài học, bạn có thể:

- Phân biệt một **yêu cầu xác thực (challenge)**, một **mã/notification**, một **phiên** và một **yếu tố xác thực**.
- Thiết kế hạn sử dụng được thực thi **phía dịch vụ**, chống mã hết hạn, phát lại và yêu cầu đồng thời.
- Chọn chính sách **gửi lại cùng mã** hoặc **phát hành mã mới**, hiểu hệ quả khi tin nhắn tới chậm.
- Giới hạn số lần **xác minh sai**, **gửi mã/thông báo** và **yêu cầu mới** theo nhiều chiều.
- Phân tích rủi ro riêng của SMS/thoại, email và push notification, nhất là SIM swap và push fatigue.
- Viết ma trận kiểm thử, tiêu chí vận hành và quy trình hỗ trợ người dùng mà không làm yếu đường xác thực.

## 1. Xác thực ngoài băng là gì và không phải gì?

Hãy xét một phiên đăng nhập trên trình duyệt máy tính:

1. Người dùng mở dịch vụ và nhập thông tin đăng nhập ban đầu.
2. Dịch vụ tạo một **yêu cầu xác thực bổ sung** gắn với đúng tài khoản và phiên.
3. Một phương tiện đã đăng ký nhận mã hoặc thông báo qua kênh khác.
4. Người dùng nhập mã về phiên ban đầu, hoặc phê duyệt yêu cầu trên phương tiện thứ hai.
5. Dịch vụ kiểm tra bằng chứng và quyết định có hoàn tất xác thực hay không.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant P as Phiên đăng nhập chính
    participant S as Dịch vụ xác minh
    participant O as Phương tiện / kênh thứ hai
    U->>P: Bắt đầu đăng nhập
    P->>S: Yêu cầu xác thực
    S->>S: Tạo challenge + hạn dùng + giới hạn
    S-->>O: Gửi mã hoặc yêu cầu xác nhận
    O-->>U: Hiển thị nội dung
    alt Nhập mã
        U->>P: Nhập mã từ kênh thứ hai
        P->>S: Gửi mã và định danh challenge
    else Push có kênh phản hồi được bảo vệ
        U->>O: Xác nhận yêu cầu
        O->>S: Trả kết quả được bảo vệ
    end
    S->>S: Kiểm hạn, trạng thái, giới hạn và bằng chứng
    S-->>P: Kết quả thành công hoặc thất bại
```

**“Kênh khác” không tự động có nghĩa “yếu tố độc lập”.** Một điện thoại có thể đồng thời mở trình duyệt đăng nhập và nhận SMS. Nếu điện thoại bị chiếm quyền, cả hai đường có thể bị ảnh hưởng. Việc gửi một mã qua email đang mở trong cùng phiên cũng không mặc nhiên đáp ứng yêu cầu về một *out-of-band authenticator* độc lập.

Cần phân biệt hai cách dùng thuật ngữ:

- Trong sản phẩm, “xác thực ngoài băng” đôi khi được dùng rộng để chỉ **mã hoặc liên kết chuyển qua email, SMS, cuộc gọi hoặc ứng dụng khác**.
- Trong các chuẩn xác thực có yêu cầu nghiêm ngặt về **out-of-band authenticator**, kênh/phương tiện phải đáp ứng những tiêu chí cụ thể về kiểm soát thiết bị và giao thức. **Email không nên mặc định được coi là một authenticator ngoài băng đạt chuẩn** chỉ vì thư được gửi qua kênh khác.

Vì vậy, khi đánh giá mức bảo đảm, phải nêu rõ **kênh, bằng chứng, thiết bị và chính sách thực tế**, thay vì chỉ gắn nhãn “OOB = MFA mạnh”.

## 2. Bốn cơ chế liên kết với nhau như thế nào?

| Cơ chế | Câu hỏi cần trả lời | Nếu thiết kế yếu |
| --- | --- | --- |
| **Thời hạn (expiry/TTL)** | Bằng chứng còn hợp lệ bao lâu? | Mã bị lộ có nhiều thời gian để bị dùng |
| **Gửi lại (resend)** | Người dùng không nhận được thông báo thì làm gì? | Tạo nhiều mã hợp lệ, kéo dài TTL, nhầm mã cũ/mới |
| **Số lần thử (attempt limit)** | Được nhập sai hoặc phê duyệt sai bao nhiêu lần? | Đối thủ dò mã có không gian nhỏ |
| **Giới hạn tần suất (rate limiting)** | Bao nhiêu yêu cầu gửi/tạo/xác minh được phép trong mỗi khoảng thời gian? | Spam, chi phí SMS, quấy rối, push fatigue và đoán mã diện rộng |

Bốn cơ chế **không thay thế được nhau**. Mã có thời hạn hai phút vẫn có thể bị thử hàng nghìn lần trong hai phút nếu không giới hạn tốc độ. Giới hạn năm lần nhập sai không ngăn kẻ tấn công tạo liên tục hàng trăm challenge mới nếu bộ đếm sai được đặt lại ở mỗi challenge.

Một thiết kế tốt kết hợp **vòng đời challenge** với **ngân sách thử và gửi theo tài khoản, phiên, đích nhận và nguồn yêu cầu**.

## 3. Đơn vị cần quản lý: challenge, mã và phiên

Trước khi chọn con số TTL, cần xác định chính xác **đối tượng nào đang hết hạn**.

| Đối tượng | Ví dụ | Trạng thái quan trọng |
| --- | --- | --- |
| **Challenge** | Yêu cầu xác thực của lần đăng nhập hiện tại | Mới tạo, đang chờ, hoàn tất, hết hạn, hủy, bị chặn |
| **OTP/mã xác minh** | Chuỗi 6–8 chữ số ngẫu nhiên được gửi | Liên kết challenge, hạn dùng, đã sử dụng/chưa sử dụng |
| **Yêu cầu gửi** | Một lần gọi SMS gateway hoặc dịch vụ push | Đã xếp hàng, đã gửi, thất bại, chậm |
| **Phiên chính** | Lần đăng nhập hoặc thao tác nhạy cảm | Tài khoản, thiết bị, thời gian, mức xác thực, hành động |
| **Phương tiện/kênh đăng ký** | Số điện thoại hoặc ứng dụng đã liên kết | Chủ tài khoản, tình trạng đăng ký/thu hồi |
| **Bộ đếm chính sách** | Số lần nhập sai và số lần yêu cầu gửi | Phạm vi tài khoản/đích/nguồn, cửa sổ thời gian |

Nếu dịch vụ chỉ kiểm tra rằng “mã đúng với tài khoản” mà không xác minh nó thuộc **challenge của phiên hiện tại**, đối thủ có thể tìm cách dùng mã từ một ngữ cảnh khác.

Một bản ghi logic của challenge có thể chứa:

```yaml
# Ví dụ mô hình dữ liệu, không phải cấu hình chuẩn của sản phẩm.
challenge_ref: "ch-2048"
account_ref: "acct-042"
purpose: "login"
session_ref: "session-abc"
destination_ref: "registered-device-7"
created_at: "2026-01-01T10:00:00Z"
expires_at: "2026-01-01T10:03:00Z"
state: "PENDING"
verify_failures: 0
send_count: 1
```

Đây là dữ liệu **minh họa**; thời điểm và mã tham chiếu không liên quan một hệ thống thật. Không lưu mã OTP hay bí mật phương tiện dạng rõ trong bản ghi audit hoặc ví dụ chia sẻ công khai.

### Challenge phải ràng buộc với mục đích

Cùng một mã gửi đến người dùng không nên tự dùng được cho mọi thao tác. Các mục đích cần phân biệt gồm:

- Đăng nhập.
- Thay mật khẩu.
- Thêm hoặc xóa phương tiện MFA.
- Khôi phục tài khoản.
- Thay email/số điện thoại.
- Xác nhận giao dịch hoặc hành động nghiệp vụ nhạy cảm.

Đối với giao dịch, còn phải xét **số tiền, người nhận, đối tượng giao dịch và những trường quan trọng** khi thiết kế liên kết challenge. Một mã chỉ chứng minh quyền kiểm soát kênh mà không ràng buộc được nội dung giao dịch có thể bị lạm dụng trong các hình thức chuyển tiếp.

## 4. Thời hạn sử dụng: hết hạn phải được thực thi ở máy chủ

**TTL (time to live)** là khoảng thời gian mà một bằng chứng hoặc challenge được phép dùng theo chính sách. Phía dịch vụ phải là nơi quyết định hợp lệ hay hết hạn.

Một quy tắc logic:

```text
challenge hợp lệ về thời gian khi:
    thời điểm xác minh của dịch vụ < expires_at
    VÀ trạng thái = PENDING
    VÀ chưa bị tiêu thụ hoặc thu hồi
    VÀ các điều kiện khác vẫn được đáp ứng
```

Nếu màn hình hiện đồng hồ đếm ngược tới 0 nhưng API vẫn chấp nhận mã thêm mười phút, **thời hạn chỉ là trang trí giao diện**. Ngược lại, nếu trình duyệt hiển thị “còn 30 giây” trong khi server đã hết hạn vì đồng hồ lệch, trải nghiệm sẽ gây khó hiểu.

### 4.1. Chọn TTL theo rủi ro và độ trễ

TTL quá dài:

- Kéo dài khoảng thời gian mã bị đọc trộm hoặc phishing có thể được sử dụng.
- Tăng rủi ro người dùng nhập lại tin nhắn cũ và nhầm challenge.
- Cho phép nhiều thời gian thử mã nếu giới hạn thử/tần suất yếu.

TTL quá ngắn:

- SMS hoặc cuộc gọi tới chậm có thể làm người dùng không kịp thao tác.
- Người dùng cần thời gian hỗ trợ tiếp cận có thể thường xuyên hết hạn.
- Tăng lượt “gửi lại”, chi phí vận hành và khả năng kẻ khác gây nhiễu.

Không có **một TTL cố định** phù hợp mọi phương thức và hệ thống. Ví dụ một dịch vụ có thể chọn **3 phút cho mã đăng nhập gửi qua SMS**, nhưng đó chỉ là **chính sách minh họa**, không phải giá trị bắt buộc cho mọi ứng dụng hay một yêu cầu pháp lý được khẳng định ở đây. Giao dịch nhạy cảm, push challenge và quy trình recovery cần phân tích riêng.

### 4.2. Các thời điểm dễ bị nhầm

| Mốc | Ý nghĩa | Nguy cơ nếu hiểu sai |
| --- | --- | --- |
| `created_at` | Challenge được sinh | Dùng sai đồng hồ hoặc ghi trễ |
| `queued_at` | Yêu cầu gửi được xếp hàng | Chưa chắc nhà cung cấp đã chuyển đi |
| `sent_at` | Gateway báo đã nhận/gửi | Không chắc người dùng đã nhận |
| `delivered_at` | Tín hiệu nhà cung cấp báo đã phát tới thiết bị | Có thể trễ hoặc không đáng tin ở mọi kênh |
| `expires_at` | Hạn cuối dịch vụ chấp nhận bằng chứng | Không được tự kéo dài chỉ vì thông báo tới chậm |
| `consumed_at` | Bằng chứng được xác minh và tiêu thụ | Mọi lần sử dụng lại phải bị từ chối |

Một chính sách đơn giản là **tính hạn từ lúc tạo challenge**. Nếu hệ thống dùng mốc khác, phải định nghĩa rõ ràng và vẫn bảo đảm **không có cửa sổ không giới hạn vì bên vận chuyển tin nhắn chậm**.

### 4.3. TTL của mã không phải TTL của phiên

Mã hết hạn sau vài phút **không có nghĩa phiên đăng nhập cũng hết hạn sau vài phút**. Sau khi xác thực thành công, dịch vụ có thể thiết lập session/token với thời hạn và chính sách bảo vệ riêng.

Ngược lại, nếu **phiên gốc đã hủy hoặc hết hạn trước khi mã được nhập**, mã không nên tự tạo một phiên đăng nhập mới ngoài ngữ cảnh đã được kiểm chứng.

## 5. Trạng thái challenge và quy tắc tiêu thụ một lần

Một mô hình trạng thái hữu ích:

```mermaid
flowchart TD
    A["Tạo challenge"] --> B["PENDING: chờ bằng chứng"]
    B --> C{"Nhận mã / phản hồi"}
    C -- "Đúng + còn hạn + chính sách đạt" --> D["VERIFIED / CONSUMED"]
    C -- "Sai còn ngân sách" --> B
    C -- "Hết lượt thử" --> E["BLOCKED"]
    B -- "Quá hạn" --> F["EXPIRED"]
    B -- "Hủy / thay challenge" --> G["CANCELLED"]
    D --> H["Không cho sử dụng lại"]
    E --> H
    F --> H
    G --> H
```

Những trạng thái **kết thúc** như `CONSUMED`, `EXPIRED` và `CANCELLED` không được tự quay lại `PENDING` chỉ vì người dùng refresh trang, client gửi lại request hay queue chuyển một tin nhắn cũ đến muộn.

Khi một mã đúng được xác minh, thao tác **xác minh + đánh dấu đã dùng + gắn kết quả với phiên** phải được xử lý theo cơ chế nhất quán, chống hai yêu cầu song song cùng tiêu thụ mã.

### Vì sao “mã đúng” chưa đủ?

Giả sử mã `042915` đúng cho một challenge nhưng đã được dùng thành công. Một yêu cầu thứ hai đến gần như đồng thời với cùng mã vẫn phải bị từ chối nếu chính sách là dùng một lần.

Dịch vụ phải xét đồng thời:

- Challenge có thuộc **đúng tài khoản và phiên** không?
- Mã có hợp lệ và còn trong thời hạn không?
- Challenge đã hoàn tất hoặc bị thay thế chưa?
- Ngân sách thử và trạng thái kênh còn cho phép không?
- Thao tác thay đổi trạng thái có chống **race condition** không?

Không nên dựa vào một cờ `used=false` được đọc rồi ghi riêng rẽ mà không có cơ chế đồng bộ phù hợp.

## 6. Gửi lại mã: có hai mô hình, phải chọn rõ

Người dùng có thể không nhận được SMS vì mạng chập chờn, email bị trễ hoặc notification bị hệ điều hành hạn chế. Nút **“Gửi lại”** là cần thiết cho trải nghiệm, nhưng nếu không định nghĩa cụ thể, nó tạo ra lỗ hổng.

### Phương án A — Gửi lại cùng mã còn hợp lệ

Dịch vụ gửi lại **cùng mã** của challenge đang chờ.

**Ưu điểm:** khi các tin nhắn tới không đúng thứ tự, cả hai đều chứa cùng một mã; người dùng ít nhầm hơn. Không sinh thêm một mã khác để lựa chọn.

**Rủi ro cần quản lý:** mã đã lộ vẫn là mã đang hợp lệ. Quan trọng nhất, **gửi lại không được âm thầm gia hạn TTL vô hạn**. Challenge vẫn hết hạn theo `expires_at` ban đầu.

### Phương án B — Phát hành mã mới và vô hiệu hóa mã cũ

Dịch vụ thay mã cũ bằng mã mới, có thể tạo challenge mới hoặc đổi phiên bản mã trong cùng challenge.

**Ưu điểm:** mã cũ không còn hợp lệ, giúp giảm tác động của mã bị lộ hoặc tin nhắn cũ.

**Rủi ro cần quản lý:** SMS/email tới lệch thứ tự có thể khiến người dùng nhập mã cũ mà tưởng là mới; cần thông báo rõ “chỉ mã mới nhất còn hiệu lực”. Phải vô hiệu hóa mã cũ **nguyên tử** và quản lý hạn dùng của mã/challenge một cách nhất quán.

| Thuộc tính | Gửi lại cùng mã | Tạo mã mới |
| --- | --- | --- |
| Mã trong tin nhắn cũ | Vẫn đúng nếu challenge còn hạn | Bị vô hiệu hóa sau khi mã mới có hiệu lực |
| Trải nghiệm khi tin tới chậm | Dễ hiểu hơn | Dễ nhầm mã cũ/mới |
| Quản lý trạng thái | Một mã cho challenge | Cần phiên bản mã/challenge hoặc trạng thái thay thế |
| Vấn đề an ninh chính | Không kéo dài hạn vô hạn | Không để hai mã cùng hợp lệ ngoài chủ đích |
| Số lần thử sai | Vẫn phải được tính xuyên lượt gửi | **Không tự reset** ngân sách thử khi đổi mã |
| Giới hạn gửi | Vẫn phải áp dụng | Vẫn phải áp dụng |

**Không có phương án đúng duy nhất cho mọi hệ thống.** Tổ chức chọn dựa trên rủi ro, phương thức gửi, khả năng hỗ trợ người dùng và yêu cầu về việc chỉ có một mã hợp lệ tại một thời điểm.

### 6.1. Trường hợp tin nhắn đến sai thứ tự

Người dùng bấm gửi lần 1, sau 20 giây bấm gửi lại; tin nhắn lần 2 đến trước lần 1.

Nếu áp dụng phương án B:

1. Mã lần 2 có hiệu lực; mã lần 1 đã bị thu hồi.
2. Tin lần 1 đến muộn và hiển thị phía trên danh sách SMS.
3. Người dùng có thể nhập nhầm mã lần 1.
4. Hệ thống từ chối mã cũ, nhưng hướng dẫn phải đủ rõ để người dùng không tiếp tục thử vô ích.

Khi gửi thông điệp, có thể kèm thời điểm phát hành hoặc nội dung “chỉ sử dụng mã mới nhất”, nhưng **không đưa dữ liệu nhạy cảm hoặc đường dẫn lạ vào thông báo**. Không tiết lộ mã trong log và không yêu cầu người dùng gửi mã cho nhân viên hỗ trợ.

### 6.2. Gửi lại không đồng nghĩa tạo mới toàn bộ quyền xác thực

Một nút gửi lại phải tôn trọng:

- Tài khoản và mục đích của challenge ban đầu.
- Phiên ban đầu vẫn đang hợp lệ.
- Đích nhận đã đăng ký và được phép sử dụng.
- Giới hạn số lượt gửi và tần suất.
- Chính sách trạng thái mã cũ/mới.
- Hạn sử dụng tối đa của luồng xác thực.

Nếu mỗi lần bấm gửi lại lại khởi tạo một cửa sổ ba phút mới mà không có hạn tổng thể, đối thủ có thể **giữ một yêu cầu xác thực tồn tại liên tục** bằng cách gửi lại.

## 7. Giới hạn số lần thử mã xác minh

Mã OTP có không gian giá trị hữu hạn. Với mã 6 chữ số ngẫu nhiên, có khoảng **1.000.000** khả năng; một lần đoán ngẫu nhiên có xác suất xấp xỉ **1/1.000.000**, nếu chỉ một mã hợp lệ và phân bố gần đều.

Giả sử hệ thống cho **5 lần nhập sai** trong một challenge, khi chỉ một mã còn hiệu lực thì cơ hội đoán trúng bằng năm lần thử độc lập vào khoảng **5/1.000.000**. Đây là minh họa đơn giản, không tính tình huống nhiều challenge đồng thời, nhiều mã được chấp nhận, phân bố không đều hay kẻ tấn công có thông tin ngoài luồng.

**Ngân sách thử không được được thiết kế chỉ theo một challenge**, vì một đối thủ có thể tạo challenge mới liên tục để có thêm lượt đoán. Cần có giới hạn cộng dồn theo tài khoản và nguồn yêu cầu.

### 7.1. Đếm những lần thử nào?

Những yêu cầu sau cần được xét theo chính sách:

- Nhập sai OTP.
- Nhập OTP đúng định dạng nhưng thuộc challenge cũ.
- Gửi bằng chứng đã dùng.
- Gửi challenge ID hoặc phản hồi không hợp lệ nhiều lần.
- Cố dùng mã cho mục đích khác (đăng nhập thay vì thay phương tiện).

Không nhất thiết phải khóa tài khoản vĩnh viễn vì một lỗi định dạng vô tình; tuy nhiên cũng **không nên cho phép hàng triệu request sai định dạng mà không giới hạn tài nguyên**. Cần phân biệt xử lý trải nghiệm người dùng và giới hạn chống lạm dụng.

### 7.2. Không reset toàn bộ lượt sai khi bấm gửi lại

Giả sử người dùng có ba lần nhập sai. Nếu sau mỗi ba lần họ bấm **“Gửi lại”** để nhận năm lượt mới, một kẻ tấn công có thể lặp lại chu trình và tăng số lần đoán.

Thiết kế nên có các bộ đếm phù hợp:

- **Số lần sai trong một challenge.**
- **Số lần sai cộng dồn theo tài khoản/đích nhận** trong cửa sổ rủi ro.
- **Số lần sai theo nguồn yêu cầu**, như phiên, thiết bị, địa chỉ mạng.
- **Số lần tạo challenge mới** khi chưa hoàn tất xác thực.

Một challenge mới hợp lệ cho người dùng thật có thể có ngân sách riêng, nhưng không được bỏ qua **ngân sách chống lạm dụng tổng thể**.

### 7.3. Khóa tạm thời khác khóa tài khoản vô hạn

Khi vượt ngưỡng, dịch vụ có thể áp dụng tạm dừng xác minh, chờ một khoảng thời gian, yêu cầu xác thực an toàn khác hoặc chuyển sang hỗ trợ.

Không nên biến cơ chế chống đoán mã thành công cụ **tấn công từ chối dịch vụ** chỉ bằng cách để bất kỳ ai biết username đều khóa tài khoản người khác trong thời gian dài. Cân nhắc độ tăng dần của trì hoãn, xác minh bổ sung, tín hiệu rủi ro và đường phục hồi có kiểm soát.

## 8. Giới hạn tần suất gửi và tạo challenge

Giới hạn **thử mã** và giới hạn **gửi mã** là hai bài toán khác nhau.

Nếu không giới hạn gửi, một đối thủ có thể:

- Gửi hàng trăm SMS hoặc cuộc gọi đến nạn nhân, gây quấy rối.
- Tạo chi phí tin nhắn/thoại cho dịch vụ, kể cả mô hình **SMS pumping**.
- Làm người dùng khó xác định mã nào còn hiệu lực.
- Tạo hàng loạt push request khiến người dùng bấm chấp nhận nhầm.
- Làm nghẽn gateway hoặc tài nguyên hệ thống.
- Lợi dụng phản hồi “đã gửi thành công” để dò sự tồn tại của tài khoản.

### Phạm vi cần giới hạn

| Phạm vi | Ví dụ mục tiêu | Vì sao không đủ nếu dùng đơn độc? |
| --- | --- | --- |
| **Challenge** | Giới hạn số lần gửi lại | Đối thủ tạo challenge mới |
| **Tài khoản** | Giới hạn tổng lượt gửi/xác minh | Đối thủ phân tán qua nhiều tài khoản |
| **Số điện thoại/email đích** | Hạn chế spam một người nhận | Một người có thể có nhiều tài khoản |
| **Phiên hoặc thiết bị** | Ngăn client gửi dồn dập | Có thể tạo phiên/thiết bị mới |
| **IP hoặc nhóm mạng** | Giảm lạm dụng một nguồn | NAT, VPN và mạng chia sẻ có thể gây ảnh hưởng người dùng thật |
| **Nhà mạng/quốc gia/tiền tố số** | Kiểm soát lạm dụng và chi phí | Có thể gây sai lệch hoặc loại trừ vùng địa lý |
| **Toàn hệ thống/nhà cung cấp** | Kiểm soát tải và chi phí tổng | Có thể ảnh hưởng rộng nếu chỉ có một ngưỡng toàn cục |

Giới hạn đa chiều giúp ngăn việc đổi một tham số để né bộ đếm. Nhưng cần đánh giá **người dùng chung IP**, số điện thoại tái cấp hoặc trường hợp người dùng đi công tác: một luật chặn quá mạnh có thể cản người hợp lệ.

### Giới hạn theo khoảng thời gian và tốc độ đột biến

Có thể kết hợp:

- **Khoảng cách tối thiểu** giữa hai lượt gửi.
- **Hạn mức trong cửa sổ ngắn**, ví dụ mỗi 10 phút.
- **Hạn mức dài hơn**, ví dụ tổng lượt gửi trong ngày.
- **Chống tạo nhiều challenge đang chờ** cho một mục đích.
- **Hạn mức chi phí SMS/thoại** hoặc ngân sách nhà cung cấp.
- **Phản ứng theo rủi ro** khi phát hiện đột biến.

Những con số phải được lựa chọn sau khi đo độ trễ kênh, nhu cầu thật và mức độ rủi ro. **Không sao chép ngưỡng của một sản phẩm vào mọi dịch vụ** rồi coi đó là chuẩn bắt buộc.

## 9. Ví dụ chính sách minh họa cho mã đăng nhập

Để học cách kết hợp bốn cơ chế, xét một dịch vụ giả định dùng mã ngẫu nhiên 6 chữ số qua SMS cho người dùng đã đăng ký kênh hợp lệ.

```yaml
# Chính sách minh họa; không phải schema triển khai chuẩn.
purpose: login
code_digits: 6
challenge_ttl_seconds: 180
resend:
  minimum_interval_seconds: 30
  strategy: replace_old_code
  max_resends_per_challenge: 2
verification:
  max_failed_attempts_per_challenge: 5
  enforce_account_wide_budget: true
  consume_success_atomically: true
send_limits:
  max_sends_per_account_per_10_minutes: 3
  max_sends_per_destination_per_day: 10
  apply_additional_source_and_global_limits: true
security:
  bind_to_account_and_session: true
  invalidate_old_code_on_resend: true
  no_secret_in_logs: true
```

**Toàn bộ số liệu là giả định để thảo luận**, không phải khuyến nghị mặc định hay yêu cầu tuân thủ. Ở dịch vụ cụ thể, cần điều chỉnh theo mức rủi ro, lượng người dùng, độ trễ nhà mạng, yêu cầu tiếp cận và phương thức thay thế. SMS cũng có giới hạn bảo mật riêng, được phân tích ở mục 11.

Với chính sách này:

1. Dịch vụ tạo một challenge có hạn tổng thể ba phút.
2. Người dùng được yêu cầu chờ ít nhất 30 giây giữa các lần gửi.
3. Mỗi lượt gửi lại **thay mã cũ bằng mã mới**; mã cũ phải bị vô hiệu hóa.
4. Số lần sai trong challenge bị giới hạn, đồng thời còn có hạn mức rộng hơn theo tài khoản.
5. Tổng lượt gửi đến tài khoản hoặc số nhận được quản lý qua cửa sổ ngắn và dài.
6. Mã đúng vẫn phải **được tiêu thụ một lần**, và trạng thái phải cập nhật nhất quán.

**Điểm cần thiết kế rõ khi triển khai:** nếu mã mới được sinh gần lúc challenge hết hạn, mã mới vẫn phải chịu **hạn tổng thể**; không mặc định có thêm ba phút. Dịch vụ có thể hướng dẫn tạo một luồng xác thực mới sau khi challenge hết hạn, nhưng luồng mới vẫn chịu giới hạn tổng thể chống lạm dụng.

## 10. Luồng xác minh phía dịch vụ: đúng, còn hạn và không được tái sử dụng

Pseudocode khái niệm, không gắn với một ngôn ngữ:

```text
KHI NHẬN yêu cầu xác minh(challenge_ref, submitted_code):
    XÁC ĐỊNH phiên và tài khoản của yêu cầu
    KIỂM TRA giới hạn tần suất của nguồn và tài khoản

    TRONG MỘT GIAO DỊCH TRẠNG THÁI NHẤT QUÁN:
        TẢI challenge thuộc đúng tài khoản, phiên và mục đích
        NẾU state != PENDING:
            TỪ CHỐI
        NẾU server_now >= expires_at:
            ĐÁNH DẤU EXPIRED
            TỪ CHỐI
        NẾU số lần sai hoặc giới hạn tổng thể đã vượt:
            ĐÁNH DẤU BLOCKED khi phù hợp
            TỪ CHỐI

        NẾU bằng chứng đúng với phiên bản mã đang hiệu lực:
            ĐÁNH DẤU CONSUMED một lần duy nhất
            GHI kết quả xác thực cho đúng phiên và mục đích
            CHẤP NHẬN
        NGƯỢC LẠI:
            TĂNG bộ đếm sai đúng phạm vi
            TỪ CHỐI và áp dụng phản ứng thích hợp
```

Điểm kiểm tra cần được thiết kế **tại dịch vụ xác minh**, không tin các cờ do trình duyệt tự gửi như `expired=false` hoặc `attempts_remaining=5`.

### 10.1. Mã ngắn phải được lưu như dữ liệu nhạy cảm

Không ghi mã OTP hiện hành, link reset hoặc secret push vào log hay hệ thống phân tích.

Nếu dịch vụ lưu giá trị kiểm tra mã, **chỉ băm mã 6 chữ số bằng một hàm băm thông thường, kể cả thêm salt, có thể không đủ để chống dò toàn bộ không gian mã khi dữ liệu bị lộ**. Cần bảo vệ bản ghi và cân nhắc cơ chế xác minh dùng khóa bí mật phía dịch vụ, lưu trong thành phần được bảo vệ, theo mô hình đe dọa.

Không được gửi mã đến dịch vụ hỗ trợ để nhờ “kiểm tra hộ”. Một mã đăng nhập là **bằng chứng tạm thời có giá trị bảo mật**, không phải thông tin debug vô hại.

### 10.2. Tính nhất quán khi chạy trên nhiều máy chủ

Trong môi trường nhiều server hoặc vùng dữ liệu:

- Hai node không được cùng chấp nhận một mã đã dùng.
- Thao tác resend và verify đồng thời phải xác định rõ **phiên bản mã nào còn hợp lệ**.
- Bộ đếm lượt sai không được được đặt lại khi request chuyển giữa các node.
- Thời hạn phải được xác định bằng nguồn thời gian dịch vụ đáng tin và trạng thái dùng chung có kiểm soát.
- Khi mất kết nối kho trạng thái, không nên tự động **fail open** bằng cách chấp nhận mã mà không xác minh điều kiện còn hiệu lực.

Các vấn đề này thuộc tính nhất quán của hệ thống xác thực, không thể chữa chỉ bằng thêm bộ đếm ở frontend.

## 11. Mỗi kênh có mô hình rủi ro riêng

| Kênh | Điểm mạnh về trải nghiệm | Rủi ro chính | Kiểm soát cần chú ý |
| --- | --- | --- | --- |
| **SMS OTP** | Phổ biến, không cần ứng dụng riêng | SIM swap, chuyển hướng số, phishing, tin chậm, chi phí gửi | Giới hạn gửi, bảo vệ đổi số, thử mã, lựa chọn thay thế |
| **Cuộc gọi thoại** | Hỗ trợ người khó dùng SMS trong vài trường hợp | Chuyển cuộc gọi, voicemail, tấn công chi phí, giả mạo số gọi | Giới hạn gọi, quản lý đường dự phòng, xác minh điểm đến |
| **Email code/link** | Người dùng quen thuộc, dễ sử dụng | Hộp thư bị chiếm, chuyển tiếp link, kênh không độc lập, phishing | Liên kết phiên/mục đích, hạn, chống dùng lại; không mặc nhiên tính là OOB authenticator đạt chuẩn |
| **Push approval** | Không cần nhập mã, có thể hiện thông tin giao dịch | Push fatigue, blind approval, thiết bị bị chiếm, notification trễ | Ràng buộc challenge, number matching, thông tin ngữ cảnh, giới hạn push |
| **Ứng dụng có phản hồi mật mã được bảo vệ** | Có thể xác minh thiết bị/credential rõ hơn | Đăng ký thiết bị, chiếm thiết bị, recovery, lỗi giao thức | Chống replay, liên kết tài khoản và giao dịch, yêu cầu xác minh người dùng |

Điều quan trọng là **kênh chuyển tải không tự chứng minh yếu tố xác thực**.

Ví dụ: email có thể được dùng để **xác minh quyền nhận thư hoặc phục hồi** trong một số sản phẩm. Tuy nhiên, điều đó không có nghĩa một mã email có cùng tính chất bảo đảm với một khóa phần cứng hoặc với một authenticator ngoài băng đáp ứng các tiêu chí nghiêm ngặt trong tiêu chuẩn liên quan.

### 11.1. SMS và số điện thoại là một ranh giới nhạy cảm

Một mã SMS đến đúng số đã lưu chưa chứng minh người cầm điện thoại là chủ tài khoản gốc. Số có thể bị chuyển SIM trái phép, tái cấp hoặc gắn với hệ thống chuyển tiếp.

Vì vậy:

- Thay số điện thoại nhận mã phải được coi là **thay phương tiện/kênh khôi phục nhạy cảm** khi nó ảnh hưởng quyền đăng nhập.
- Không dùng mã gửi tới **số mới do đối thủ tự khai** để tự cấp quyền thay số mà không có kiểm tra độc lập.
- Không nghĩ rằng TTL ngắn và rate limiting có thể sửa hoàn toàn rủi ro SIM swap.
- Với hoạt động rủi ro cao, cân nhắc phương thức xác thực chống phishing hoặc có bảo vệ thiết bị tốt hơn.

### 11.2. Push fatigue và giới hạn số lần yêu cầu

Một đối thủ có thể tạo nhiều yêu cầu push để làm người dùng bực bội hoặc nhầm lẫn rồi bấm **“Chấp nhận”**. Giới hạn gửi push là biện pháp an ninh, không chỉ tối ưu tải.

Nên cân nhắc:

- Không hiện chuỗi yêu cầu phê duyệt dồn dập từ cùng phiên.
- Hiển thị **tên dịch vụ, hành động, ngữ cảnh hợp lý** và cảnh báo không xác nhận yêu cầu lạ.
- Dùng **number matching hoặc challenge matching** khi phù hợp, thay vì nút đồng ý không kèm ngữ cảnh.
- Chặn phê duyệt sau khi challenge đã hủy, hết hạn hoặc bị thay.
- Gắn phản hồi với **đúng credential đã đăng ký và yêu cầu hiện tại**; không tin một HTTP request `approved=true` đến từ client bất kỳ.

**Number matching làm giảm một số hành vi phê duyệt mù quáng nhưng không loại bỏ phishing hay lừa đảo xã hội.** Với giao dịch, cần ràng buộc rõ những thuộc tính nghiệp vụ quan trọng, không chỉ kiểm tra hai số trùng nhau.

## 12. Từ chối dịch vụ và quấy rối: giới hạn mà không tự khóa người thật

Các luật bảo vệ OTP có thể bị đối thủ dùng ngược để gây khó cho nạn nhân:

- Đối thủ nhập sai mã liên tục để khóa tài khoản.
- Đối thủ bấm gửi nhiều lần làm người dùng nhận SMS/push dồn dập.
- Đối thủ gửi mã tới số có cước cao gây chi phí cho dịch vụ.
- Đối thủ tạo nhiều challenge rác làm gateway chậm cho người dùng thật.
- Đối thủ lợi dụng lỗi “không tìm thấy tài khoản” để xác định ai đang dùng dịch vụ.

Một chiến lược tốt kết hợp:

1. Giới hạn **chi phí và tần suất** theo nhiều nguồn, không chỉ theo tài khoản.
2. Phản hồi lỗi không làm lộ thông tin tài khoản không cần thiết.
3. Cơ chế tạm dừng hoặc thách thức bổ sung thay vì chỉ khóa vô thời hạn.
4. Đường phục hồi/tiếp cận cho người dùng hợp lệ khi kênh gặp sự cố.
5. Giám sát các đợt gửi bất thường nhưng không phân loại mọi người dùng chung IP là kẻ tấn công.
6. Cơ chế chặn gửi ngoài ngân sách, cùng cảnh báo sớm khi chi phí vận chuyển tăng đột biến.

Chính sách chống lạm dụng phải được thử nghiệm cùng **khả năng tiếp cận (accessibility)**: một người cần thêm thời gian để đọc SMS hoặc dùng trình đọc màn hình không nên liên tục bị hết hạn vì TTL không tính đến nhu cầu thật.

## 13. Ba tình huống minh họa để ra quyết định

### Tình huống A — Người dùng không nhận được SMS

**Bối cảnh:** mã có TTL ba phút, nhà mạng chậm 90 giây, người dùng bấm “Gửi lại” sau 30 giây.

Câu hỏi cần giải quyết:

- Hệ thống đang gửi lại cùng mã hay tạo mã mới?
- Tin nhắn nào có hiệu lực khi đến không theo thứ tự?
- Có gia hạn TTL hay không?
- Người dùng được phép gửi bao nhiêu lần trước khi phải chờ?
- Nếu SMS liên tục thất bại, có đường xác thực dự phòng an toàn không?

Giải pháp phải được xác định rõ trong chính sách và giải thích dễ hiểu trên giao diện. Không nên cứ thêm một mã đang hợp lệ mới sau mỗi lần resend mà không quản lý số mã đồng thời.

### Tình huống B — Kẻ tấn công đoán mã từ nhiều challenge

**Bối cảnh:** mỗi challenge cho phép năm lượt sai, nhưng có thể tạo challenge mới ngay khi hết lượt.

Nếu bộ đếm sai **chỉ nằm trong challenge**, đối thủ có thể mở nhiều challenge để cộng dồn hàng trăm lần đoán. TTL ngắn không giải quyết được nếu tất cả lần thử diễn ra nhanh.

Thiết kế cần ngân sách cộng dồn theo tài khoản và nguồn, giới hạn tạo challenge mới, đồng thời nhận biết hoạt động trên nhiều tài khoản để giảm tấn công phân tán.

### Tình huống C — Người dùng nhận push không do mình tạo

**Bối cảnh:** điện thoại báo “Có yêu cầu đăng nhập”, trong khi người dùng không đăng nhập.

Hành vi an toàn là **từ chối hoặc không phê duyệt**, xem nguồn cảnh báo qua kênh chính thức và kiểm tra an ninh tài khoản nếu có dấu hiệu xâm phạm. Hệ thống nên giới hạn push lặp, ghi nhận sự kiện bất thường và không coi việc người dùng không phản hồi là chấp nhận.

Đừng hướng dẫn người dùng bấm “Chấp nhận” chỉ để ngừng thông báo. Một yêu cầu không do người dùng khởi tạo là **tín hiệu điều tra**, không phải thao tác cần hoàn thành.

## 14. Ma trận kiểm thử bắt buộc với TTL, resend, attempts và rate limit

Chỉ thử nghiệm trên **môi trường và tài khoản được cho phép**, sử dụng mã giả lập hoặc kênh test; không spam SMS/thoại đến số người khác.

| Mã ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Nhập mã đúng khi challenge `PENDING` và chưa hết hạn | Chấp nhận theo chính sách; đánh dấu đã dùng |
| T02 | Nhập mã sau `expires_at` | Từ chối dù client vẫn hiển thị bộ đếm chưa hết |
| T03 | Dùng lại mã đã chấp nhận | Từ chối, không tạo phiên/xác nhận mới |
| T04 | Hai request đúng mã đến đồng thời | Chỉ một request được phép tiêu thụ cùng challenge |
| T05 | Nhập mã đúng nhưng thuộc challenge/phiên khác | Từ chối |
| T06 | Dùng mã đăng nhập cho hành động thay phương tiện | Từ chối sai mục đích |
| T07 | Resend theo chính sách cùng mã | TTL gốc không âm thầm gia hạn |
| T08 | Resend theo chính sách mã mới | Mã cũ bị thu hồi ngay, chỉ mã hợp lệ được chấp nhận |
| T09 | Tin nhắn cũ tới sau tin mới | Người dùng có hướng dẫn rõ; mã cũ không được chấp nhận nếu đã thay |
| T10 | Đã nhập sai nhiều lần rồi bấm resend | Ngân sách chống đoán mã tổng thể không tự reset |
| T11 | Vượt số lần sai của challenge | Từ chối và áp dụng phản ứng có giới hạn |
| T12 | Tạo nhiều challenge liên tục cho cùng tài khoản | Chính sách giới hạn cấp mới vẫn có tác dụng |
| T13 | Vượt số lần gửi trong cửa sổ ngắn | Không gửi thêm; có phản hồi phù hợp |
| T14 | Vượt hạn mức theo số nhận nhưng đổi tài khoản | Vẫn có cơ chế chống spam theo đích |
| T15 | Đổi IP liên tục để vượt bộ đếm | Giới hạn theo tài khoản/đích và tổng thể vẫn áp dụng |
| T16 | Đăng nhập từ mạng NAT đông người | Không khóa oan toàn bộ mạng mà thiếu đánh giá bổ sung |
| T17 | Người dùng không dùng được SMS | Có đường phương tiện khác được đăng ký/khôi phục an toàn |
| T18 | Push tới sau khi phiên bị hủy | Không được chấp nhận |
| T19 | Nhiều push xuất hiện nhanh | Giới hạn fatigue và không chấp nhận blind approval |
| T20 | Hai node xử lý xác minh và resend song song | Trạng thái nhất quán, không có hai mã cùng hợp lệ trái chính sách |
| T21 | Nhà cung cấp SMS thất bại | Không ghi sai “người dùng đã nhận”; không vượt ngân sách retry |
| T22 | Tài khoản không tồn tại | Không tiết lộ thông tin không cần thiết qua lỗi/gửi mã |
| T23 | Đổi số điện thoại nhận mã | Yêu cầu xác minh thay đổi theo chính sách, không dùng số mới tự xác nhận quyền |
| T24 | OTP có số `0` đầu | Xử lý như chuỗi đúng độ dài, không làm mất số `0` |

Khi kiểm thử, cần nhìn cả **kết quả ở server, trạng thái challenge, bộ đếm và log sự kiện**, không chỉ thông báo trên giao diện. Kiểm thử thời gian nên sử dụng môi trường giả lập đồng hồ hoặc công cụ test có kiểm soát để tránh phụ thuộc độ trễ thật của SMS.

## 15. Vận hành: đo gì để điều chỉnh chính sách?

Một chính sách an toàn cần được theo dõi bằng dữ liệu **đã giảm thiểu và không chứa mã bí mật**.

| Chỉ số | Ý nghĩa vận hành | Điều cần tránh khi diễn giải |
| --- | --- | --- |
| Tỷ lệ mã hết hạn trước khi được nhập | TTL/kênh có phù hợp không? | Không kết luận mọi lần hết hạn là tấn công |
| Thời gian từ gửi tới xác minh | Độ trễ và trải nghiệm | Không nhầm thời gian gateway báo gửi với người dùng đã nhận |
| Số lượt resend trên một challenge | Tình trạng giao mã và giao diện | Có thể do lỗi vận chuyển, không chỉ do người dùng |
| Số lần nhập sai | Nguy cơ đoán mã hoặc nhầm mã | Không mặc định mọi sai mã là hành vi gian lận |
| Số challenge bị chặn | Chính sách giới hạn có tác dụng | Quá nhiều chặn có thể là dấu hiệu khóa oan |
| Số lần gửi theo tài khoản/đích | Phát hiện spam và chi phí | Tránh lưu số điện thoại rõ trong dashboard rộng quyền |
| Số push bị từ chối/không phản hồi | Fatigue và yêu cầu trái phép | Không coi mọi trường hợp bỏ qua là sự cố |
| Chi phí SMS/thoại | Phát hiện SMS pumping | Có thể biến động theo khu vực và provider |
| Tỷ lệ dùng phương thức dự phòng | Khả năng tiếp cận và độ tin cậy kênh | Không coi mọi recovery là kẻ tấn công |

Những sự kiện audit cần ghi có thể gồm `challenge_created`, `send_requested`, `delivery_failed`, `verification_failed`, `challenge_consumed`, `challenge_expired`, `resend_blocked` và `rate_limit_applied`, cùng mã tham chiếu phù hợp.

**Không ghi mã OTP, link có token, mã recovery, khóa phương tiện hoặc nội dung SMS chứa secret** trong log phân tích, lỗi hay ticket hỗ trợ.

## 16. Checklist triển khai theo bốn lớp

- [ ] Challenge được gắn với **đúng tài khoản, phiên, mục đích và kênh/phương tiện đã đăng ký**.
- [ ] TTL được kiểm tra **ở phía dịch vụ**, có mốc bắt đầu và thời điểm hết hạn nhất quán.
- [ ] Challenge bị hủy/hết hạn/đã dùng không tự hợp lệ lại khi gửi trễ hoặc client retry.
- [ ] Có chính sách resend được tài liệu hóa: **gửi cùng mã** hoặc **thay mã cũ bằng mã mới**.
- [ ] Resend không tạo cửa sổ sống vô hạn; các mã cũ không cùng hợp lệ ngoài chủ đích.
- [ ] Lượt nhập sai được đếm theo challenge và **cộng dồn** để chống tạo challenge mới nhằm né giới hạn.
- [ ] Có giới hạn tần suất **gửi, tạo challenge và xác minh** theo nhiều chiều, không chỉ một IP.
- [ ] Cơ chế giới hạn không dễ biến thành cách khóa tài khoản của người khác vô thời hạn.
- [ ] Việc tiêu thụ mã và cập nhật phiên được xử lý **nguyên tử**, kể cả khi có nhiều máy chủ.
- [ ] OTP được sinh bằng nguồn ngẫu nhiên mật mã phù hợp; số `0` đầu được bảo toàn.
- [ ] Mã/secret không xuất hiện trong log, ticket, analytics hoặc phản hồi lỗi.
- [ ] Đổi số/email nhận hoặc phương tiện push cần quy trình riêng, không tự tin vào kênh mới chưa được kiểm chứng.
- [ ] Push có kiểm soát fatigue, hiển thị ngữ cảnh và liên kết kết quả với đúng challenge.
- [ ] Có đường thay thế/khôi phục an toàn khi kênh nhận thất bại, không hạ thấp yêu cầu vì tiện lợi.
- [ ] Test bao phủ hết hạn, resend lệch thứ tự, vượt lượt sai, spam, race condition và tài khoản bị thu hồi.
- [ ] Có giám sát hiệu quả chính sách và xem xét điều chỉnh dựa trên rủi ro và khả năng tiếp cận.

## 17. Bài tập thực hành và thảo luận

**Bài 1 — Chọn TTL.** Một dịch vụ có độ trễ SMS thường thấp nhưng đôi lúc tới sau một phút. Hãy chọn phạm vi TTL thử nghiệm, mô tả cách đo dữ liệu thực, cách hiển thị đồng hồ và cơ chế xử lý nếu mã đến sau hạn. Giải thích vì sao **không chỉ tăng TTL vô hạn**.

**Bài 2 — Hai cách resend.** Vẽ timeline ba sự kiện: gửi mã A, người dùng bấm gửi lại mã B, rồi tin A tới sau B. Với từng chiến lược ở mục 6, hãy đánh dấu mã nào được chấp nhận, TTL tính từ đâu và số lần sai có được reset hay không.

**Bài 3 — Giới hạn đoán mã.** Một hệ thống cho năm lần sai/challenge nhưng cho tạo challenge mới không giới hạn. Chỉ ra đường né kiểm soát và đề xuất ba bộ đếm không cùng phạm vi để ngăn lạm dụng.

**Bài 4 — Từ chối dịch vụ.** Một đối thủ biết username của nạn nhân và cố nhập mã sai nhiều lần. Hãy thiết kế phản ứng giúp bảo vệ tài khoản mà không làm nạn nhân bị khóa vĩnh viễn.

**Bài 5 — Push fatigue.** Người dùng nhận 30 thông báo phê duyệt trong một phút mà không chủ động đăng nhập. Đề xuất cách giới hạn, cách hiển thị ngữ cảnh, cách báo cáo bất thường và lý do number matching chỉ là một biện pháp bổ trợ.

**Bài 6 — Giao dịch nhạy cảm.** Một mã được tạo để xác nhận thêm người nhận chuyển tiền A, nhưng nội dung giao dịch đã đổi sang người nhận B. Thiết kế kiểm tra phía dịch vụ để mã không bị áp dụng sang hành động khác; phân biệt mã xác nhận với chữ ký giao dịch.

**Bài 7 — Race condition.** Hai request mang cùng OTP đúng được xử lý trên hai server. Mô tả trạng thái cần khóa/đồng bộ và kết quả mong đợi với nguyên tắc dùng một lần.

**Bài 8 — Kênh bị chiếm.** So sánh hậu quả của SIM swap và hộp thư email bị chiếm đối với đăng nhập, phục hồi và thay phương tiện. Giải thích tại sao TTL/giới hạn thử không đủ để giải quyết việc đối thủ **nhận được mã hợp lệ**.

**Bài 9 — Ma trận kiểm thử.** Chọn ít nhất tám ca ở mục 14, chia đều giữa expiry/resend/attempts/rate limits. Mô tả dữ liệu thử, quyết định mong đợi và event audit được phép lưu.

**Bài 10 — Chính sách tiếp cận.** Người dùng sử dụng công nghệ hỗ trợ cần nhiều thời gian đọc thông báo. Đề xuất cách cân bằng TTL, phương thức thay thế và an toàn mà không mặc định mọi người đều đọc được SMS trong vài giây.

### Câu hỏi tự đánh giá

1. Kênh ngoài băng khác gì với việc chứng minh sở hữu một authenticator độc lập?
2. Vì sao một mã gửi qua email không mặc nhiên là một yếu tố OOB đạt chuẩn?
3. TTL của OTP có đồng nghĩa TTL của phiên đăng nhập không?
4. Điều gì xảy ra khi client hiển thị còn hạn nhưng server đã đánh dấu hết hạn?
5. Gửi lại cùng mã và phát hành mã mới khác nhau ở điểm nào?
6. Vì sao resend không nên gia hạn challenge vô hạn?
7. Lý do nào khiến mã cũ đến sau mã mới dễ gây nhầm?
8. Vì sao giới hạn năm lần nhập sai trên một challenge có thể bị né khi tạo challenge mới?
9. Giới hạn lượt gửi giúp giảm những hình thức lạm dụng nào ngoài đoán mã?
10. Vì sao IP không phải khóa duy nhất phù hợp cho rate limiting?
11. Cần điều kiện gì để hai request đồng thời không cùng tiêu thụ một OTP?
12. Vì sao SMS có TTL ngắn vẫn không chặn được người kiểm soát số qua SIM swap?
13. Number matching giảm rủi ro gì và chưa giải quyết điều gì?
14. Vì sao số `0` đầu trong mã cần được giữ nguyên?
15. Khi nào phải áp dụng quy trình thay phương tiện/khôi phục thay vì chỉ gửi lại mã?

## 18. Ghi nhớ

- **Thời hạn, gửi lại, giới hạn thử và giới hạn tần suất là bốn cơ chế phải thiết kế cùng nhau.** Một cơ chế mạnh không tự bù cho ba cơ chế còn lại.
- **TTL được thực thi ở server**, không phải chỉ bằng đồng hồ trên giao diện; mã hết hạn, đã dùng hoặc bị thay thế không được chấp nhận lại.
- **Resend cần chính sách rõ ràng**: gửi cùng mã hoặc đổi mã mới; cả hai đều cần hạn tổng thể, giới hạn gửi và xử lý tin nhắn tới chậm.
- **Ngân sách nhập sai phải chống được việc tạo challenge mới để né giới hạn**; giới hạn gửi cũng phải giảm spam, chi phí và push fatigue.
- **Mỗi mã/challenge phải ràng buộc đúng tài khoản, phiên và mục đích**; tiêu thụ một lần phải được cập nhật nguyên tử trên mọi node.
- **SMS, email, thoại và push có rủi ro riêng**; “kênh khác” không tự có nghĩa “yếu tố độc lập” hoặc chống phishing.
- **Thiết kế tốt cần cả an toàn lẫn khả năng sử dụng**: có đường dự phòng hợp lý, log đã giảm dữ liệu và bộ kiểm thử về thời gian, resend, replay, concurrency và rate limiting.
