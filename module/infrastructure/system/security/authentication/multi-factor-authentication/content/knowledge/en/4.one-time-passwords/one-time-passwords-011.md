# Đồng bộ lại HOTP, thay đổi thiết bị và xử lý lộ bí mật OTP

Một người dùng bấm tạo mã trên token phần cứng nhiều lần nhưng không đăng nhập. Lần sau, dịch vụ báo mã HOTP không đúng dù token vẫn hoạt động. Một người khác chuyển ứng dụng xác thực sang điện thoại mới nhưng hai thiết bị lại cho mã khác nhau. Nghiêm trọng hơn, mã QR đăng ký OTP bị đưa vào ảnh chụp màn hình và chia sẻ nhầm: từ đó người không có thiết bị cũng có thể tạo mã.

Ba tình huống này nhìn giống nhau ở giao diện — “OTP không hoạt động” — nhưng cần **ba cách xử lý khác nhau**:

- **Lệch bộ đếm HOTP:** xác minh lại quyền sử dụng rồi đồng bộ bộ đếm trong phạm vi an toàn.
- **Thay thiết bị:** ưu tiên đăng ký một trình xác thực mới với bí mật mới và thu hồi trình xác thực cũ; không xem việc sao chép bí mật là một lần chuyển giao an toàn mặc định.
- **Lộ bí mật tạo OTP:** coi trình xác thực đó đã bị xâm phạm, **thu hồi bí mật cũ và cấp bí mật mới**; chỉ đồng bộ bộ đếm không giải quyết được sự cố.

Bài thuộc chương **Mã dùng một lần** của mô-đun `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, nhằm hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan. Phạm vi là an toàn thông tin nói chung, **không phụ thuộc ngôn ngữ lập trình, nền tảng hay nhà cung cấp**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao HOTP dùng bộ đếm, cách bộ đếm phía người dùng và phía dịch vụ bị lệch.
2. Mô tả cửa sổ tìm kiếm (*look-ahead window*) và quy trình đồng bộ lại bằng hai HOTP liên tiếp.
3. Xác định các kiểm soát không thể thiếu: giới hạn thử, chống dùng lại mã, cập nhật bộ đếm nguyên tử và xác minh quyền thực hiện đồng bộ.
4. Phân biệt chuyển ứng dụng, sao chép bí mật, đăng ký lại với bí mật mới và khôi phục khi mất thiết bị.
5. Xử lý đúng sự cố lộ **một mã OTP** so với lộ **bí mật gốc tạo OTP**.
6. Lập checklist vận hành, tình huống ứng cứu và tiêu chí xác minh sau thay đổi.

## 1. HOTP hoạt động như thế nào?

**HOTP — HMAC-based One-Time Password** là cơ chế sinh mã dùng một lần dựa trên một **bí mật chung `K`** và **bộ đếm sự kiện `C`**. Trình xác thực của người dùng và hệ thống xác minh phải có cùng bí mật, đồng thời duy trì trạng thái bộ đếm phù hợp.

Theo RFC 4226, cách biểu diễn rút gọn là:

\[
\operatorname{HOTP}(K,C)=\operatorname{Truncate}(\operatorname{HMAC\!-\!SHA1}(K,C))\bmod 10^d
\]

Trong đó:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `K` | Bí mật được cấp khi đăng ký trình xác thực; **không phải mã sáu chữ số** |
| `C` | Bộ đếm tăng theo sự kiện sinh mã hoặc tiêu thụ mã, tùy phía xử lý |
| `d` | Số chữ số của OTP, thường là 6 hoặc 8 theo cấu hình tương thích |
| HMAC và Truncate | Phép tính mật mã và bước rút gọn theo đặc tả HOTP |

HOTP **không dựa vào đồng hồ**. Mỗi lần token tăng `C`, mã mới được tính từ cùng `K` với giá trị bộ đếm mới. Máy chủ không cần nhận `K` trong mỗi lần đăng nhập: nó đã có bản ghi bí mật an toàn tương ứng với trình xác thực.

```mermaid
flowchart LR
    subgraph A["Trình xác thực người dùng"]
      K1["Bí mật K"] --> F1["HOTP(K, C_client)"]
      C1["Bộ đếm C_client"] --> F1
      F1 --> CODE["Mã OTP"]
    end
    CODE --> V["Dịch vụ xác minh"]
    subgraph B["Phía dịch vụ"]
      K2["Bí mật K tương ứng"] --> F2["Tính các HOTP trong cửa sổ cho phép"]
      C2["Bộ đếm C_server"] --> F2
      F2 --> V
    end
    V --> RESULT{"Hợp lệ, chưa dùng, chưa vượt giới hạn?"}
    RESULT -->|Có| NEXT["Tiêu thụ mã và cập nhật C_server"]
    RESULT -->|Không| NO["Từ chối và áp dụng giới hạn thử"]
```

**HOTP được sử dụng đúng một lần không có nghĩa bí mật `K` cũng chỉ dùng một lần.** `K` có thể tạo một chuỗi rất dài mã khác nhau. Nếu `K` bị lộ, người khác có thể tạo mã trong tương lai cho đến khi trình xác thực bị thu hồi, bất kể một mã trước đó đã hết hiệu lực.

### Phân biệt phía người dùng và phía dịch vụ

Gọi:

- `C_client`: giá trị mà token sẽ sử dụng để tạo mã tiếp theo.
- `C_server`: giá trị bộ đếm thấp nhất mà dịch vụ còn cho phép kiểm tra cho token này.

Đây là quy ước dùng trong bài để dễ giải thích; **thiết bị và máy chủ cụ thể có thể định nghĩa thời điểm tăng bộ đếm khác nhau**. Điều bất biến cần giữ là dịch vụ không được chấp nhận lại một mã/sự kiện đã tiêu thụ.

## 2. Vì sao bộ đếm HOTP bị lệch?

HOTP tăng theo sự kiện, nên không giống TOTP: thiết bị có thể đi trước máy chủ dù cả hai đều giữ đúng bí mật `K`.

Các nguyên nhân thường gặp:

| Tình huống | Hậu quả |
| --- | --- |
| Người dùng bấm nút sinh mã nhiều lần nhưng không gửi mã nào | `C_client` tiến lên, `C_server` đứng yên |
| Người dùng sinh mã rồi đóng trang trước khi xác minh | Bộ đếm hai phía có thể lệch |
| Mã hết thời gian chờ của phiên đăng nhập hoặc đường truyền lỗi | Client có thể đã tăng bộ đếm nhưng server chưa tiêu thụ mã |
| Khôi phục bản sao lưu trạng thái token cũ | Thiết bị có thể lùi về một bộ đếm đã sử dụng |
| Hai ứng dụng sao chép cùng bí mật HOTP và tạo mã độc lập | Mỗi bản sao tăng bộ đếm riêng, dễ lệch và khó phân biệt chủ thể |
| Nhiều máy chủ xác minh ghi bộ đếm vào trạng thái không nhất quán | Mã cũ có thể bị chấp nhận lại hoặc mã mới bị từ chối |

**Không phải mọi mã HOTP bị từ chối đều do lệch bộ đếm.** Cũng có thể sai tài khoản, sai bí mật, tài khoản bị khóa, dùng nhầm mã TOTP, mã đã tiêu thụ hoặc hệ thống xác minh gặp sự cố.

### Ví dụ lệch nhỏ

Giả sử dịch vụ kỳ vọng giá trị `C_server = 120`. Người dùng đã tạo năm mã mà không gửi, nên lần tạo tiếp theo sử dụng `C_client = 125`.

```text
Dịch vụ đang chờ: 120
Token sắp tạo:    125
Khoảng cách:      5 sự kiện
```

Nếu dịch vụ chỉ so sánh với bộ đếm 120, mã 125 sẽ bị từ chối. Một **cửa sổ nhìn trước** cho phép kiểm tra một số bộ đếm kế tiếp có thể giải quyết tình huống hợp lệ này.

## 3. Cửa sổ tìm kiếm (*look-ahead window*)

Thay vì chỉ tính `HOTP(K, C_server)`, dịch vụ có thể kiểm tra một khoảng hữu hạn các giá trị bộ đếm kế tiếp. Ví dụ cửa sổ gồm 10 giá trị:

```text
C_server = 120
Các giá trị được xét: 120, 121, 122, ..., 129
Mã được nhận:       HOTP(K, 125)
Nếu hợp lệ:         C_server mới = 126
```

Khi xác nhận mã ở giá trị 125, dịch vụ phải coi **mọi giá trị đến 125 đã bị vượt qua**, không tiếp tục chấp nhận mã cũ ở 120–125. Điều này duy trì tính dùng một lần.

| Quyết định | Hành vi phù hợp |
| --- | --- |
| Mã trùng một giá trị chưa tiêu thụ trong cửa sổ | Chấp nhận nếu toàn bộ kiểm soát khác đạt; cập nhật bộ đếm vượt giá trị vừa dùng |
| Mã thuộc giá trị đã tiêu thụ | Từ chối, không cho replay |
| Mã không trùng giá trị nào trong cửa sổ | Từ chối hoặc chuyển sang quy trình đồng bộ lại được bảo vệ |
| Lặp lại nhiều mã sai | Thực thi giới hạn thử và phát hiện lạm dụng |
| Hai yêu cầu cùng dùng một mã | Chỉ tối đa một yêu cầu được tiêu thụ mã thành công theo trạng thái chung |

### Cửa sổ càng lớn có luôn tốt hơn không?

Không. Một cửa sổ lớn giúp chịu được độ lệch lớn hơn nhưng cũng tăng số giá trị được thử tại mỗi yêu cầu. Với mã ngắn, nhiều khả năng ứng viên được xét hơn có thể tăng cơ hội trùng ngẫu nhiên trong một lần đoán. Vì thế cần **giới hạn cửa sổ và giới hạn số lần thử**, thay vì mở rộng không giới hạn.

Một ước lượng đơn giản với mã gồm `d` chữ số và cửa sổ có `s` giá trị, khi đầu vào đoán ngẫu nhiên và bỏ qua chi tiết trùng mã, có xác suất trúng một trong các mã đang xét vào khoảng:

\[
P_{\text{một lần đoán}}\lesssim \frac{s}{10^d}
\]

Đây là **ước lượng để hiểu đánh đổi**, không phải xác suất tấn công thành công toàn hệ thống: giới hạn thử, khóa tài khoản, đặc điểm giao thức, khả năng thu thập thông tin và phòng vệ khác đều ảnh hưởng.

**Không chọn cửa sổ chỉ bằng cảm tính.** Phải xét đặc tả, hành vi thiết bị, số lần thử bị giới hạn, độ dài mã và mức rủi ro của tài khoản.

## 4. Đồng bộ lại HOTP khi độ lệch vượt cửa sổ thường lệ

Nếu token đã tiến rất xa, mã mới có thể nằm **ngoài cửa sổ xác minh đăng nhập**. Mở rộng cửa sổ của mọi lần đăng nhập để tìm thật xa không phải giải pháp tốt, vì nó tăng bề mặt đoán mã.

Thay vào đó, RFC 4226 mô tả hướng đồng bộ lại bằng **hai mã HOTP liên tiếp**. Mục đích là có thêm bằng chứng rằng trình xác thực đang theo cùng chuỗi bộ đếm, đồng thời dùng phạm vi tìm kiếm lớn hơn một cách có kiểm soát.

### Quy trình ở mức nguyên tắc

1. Người dùng vào **luồng đồng bộ lại chính thức** của dịch vụ, không phải một biểu mẫu bên thứ ba.
2. Dịch vụ xác minh người yêu cầu có quyền thực hiện thao tác nhạy cảm này; tùy mức rủi ro có thể cần một yếu tố độc lập, phiên xác thực mới hoặc quy trình phục hồi.
3. Trình xác thực tạo **hai mã liên tiếp** bằng cùng bí mật `K`, ở hai bộ đếm liền nhau `C` và `C+1`.
4. Dịch vụ kiểm tra hai mã theo thứ tự trong **một phạm vi tìm kiếm đồng bộ hữu hạn, đã cấu hình và có giới hạn thử**.
5. Nếu cả hai khớp một cặp bộ đếm liên tiếp, bí mật/trình xác thực chưa bị thu hồi và điều kiện rủi ro đạt, dịch vụ **cập nhật bộ đếm kế tiếp thành `C+2`**.
6. Dịch vụ ghi lại sự kiện đồng bộ, cho người dùng tiếp tục đăng nhập theo chính sách và cảnh báo nếu hoạt động bất thường.

```mermaid
flowchart TD
    A["HOTP không khớp cửa sổ thường lệ"] --> B["Mở luồng resync đã được bảo vệ"]
    B --> C{"Xác minh quyền và giới hạn thử đạt?"}
    C -->|Không| X["Từ chối / recovery có kiểm soát"]
    C -->|Có| D["Nhận hai mã HOTP liên tiếp"]
    D --> E{"Có cặp C, C+1 khớp trong phạm vi cho phép?"}
    E -->|Không| F["Không thay bộ đếm; xử lý lỗi/giới hạn thử"]
    E -->|Có| G["Cập nhật bộ đếm nguyên tử đến C+2"]
    G --> H["Audit, hoàn tất resync"]
```

**Điều kiện then chốt:** hai mã phải là **hai mã kế tiếp từ cùng một trình xác thực**, không phải một mã cũ được lưu trên ảnh và một mã khác từ thiết bị chưa rõ nguồn. Không dùng hai mã này để “chứng minh” người đang thực hiện là chủ tài khoản nếu chưa có cơ chế kiểm soát việc khởi tạo resync.

### Ví dụ số cụ thể

Giả sử:

```text
C_server ban đầu:        200
Cửa sổ đăng nhập:        200..209
Token đã tiến đến:       230
Hai mã resync được tạo:  HOTP(K,230) và HOTP(K,231)
Sau resync hợp lệ:       C_server = 232
```

Dịch vụ **không tiếp tục chấp nhận** các mã thuộc bộ đếm 230 hoặc 231; hai mã ấy đã được sử dụng trong quy trình đồng bộ. Ví dụ không công bố giá trị OTP thật hay bí mật `K`.

### Vì sao phải giới hạn luồng resync?

Tìm xa hơn là một đặc quyền xác minh bổ sung. Nếu bất kỳ ai cũng có thể gửi vô hạn cặp mã và được tra một phạm vi rất lớn, cơ chế đồng bộ có thể trở thành đường **dò đoán OTP**. Vì vậy cần:

- Giới hạn số yêu cầu resync theo tài khoản, trình xác thực và các tín hiệu rủi ro thích hợp.
- Giới hạn kích thước phạm vi tìm kiếm; không tự tăng vô hạn sau khi thất bại.
- Dùng một luồng có kiểm soát quyền và thông báo lỗi không tiết lộ quá nhiều về bộ đếm.
- Không chấp nhận lại mã đã tiêu thụ.
- Ghi dấu sự kiện an toàn, phát hiện tần suất bất thường và có kênh hỗ trợ chính thức.
- Nếu không thể khớp an toàn, **đăng ký lại trình xác thực** thay vì giảm kiểm soát để “tìm cho bằng được”.

## 5. Chống replay và cập nhật bộ đếm nguyên tử

Một lỗi thiết kế dễ bị bỏ qua: dịch vụ có nhiều bản sao máy chủ hoặc xử lý nhiều yêu cầu song song. Hai yêu cầu có thể cùng đọc `C_server = 120`, cùng xác minh thành công một mã ở 125 và cùng ghi `126`. Nếu không kiểm soát cạnh tranh, **cùng mã có thể được chấp nhận nhiều lần**.

Hệ thống cần một phép **xác minh và tiêu thụ mã như một thao tác nhất quán**. Có thể thực hiện bằng giao dịch, khóa hoặc cập nhật có điều kiện trên một trạng thái phiên bản, tùy kiến trúc. Ví dụ quy tắc logic:

```text
Trạng thái trước: C_server = S

1. Kiểm tra mã trong phạm vi cho phép bắt đầu từ S.
2. Tìm được mã tại bộ đếm M, với M >= S.
3. Chỉ xác nhận thành công nếu có thể ghi đồng thời:
      C_server = M + 1
   và bảo đảm trạng thái chưa bị một yêu cầu khác tiêu thụ.
4. Nếu cập nhật xung đột: đánh giá lại bằng trạng thái mới;
   không tự động trả về thành công cho cả hai yêu cầu.
```

Mô tả này là **quy tắc bất biến bảo mật**, không phải đoạn mã mẫu cho một ngôn ngữ hay cơ sở dữ liệu cụ thể.

Các điểm cần giữ:

- Mọi phiên xác minh cùng một trình xác thực phải dùng **trạng thái bộ đếm có tính nhất quán cần thiết**.
- Khi một mã được chấp nhận, những bộ đếm cũ hơn không được phép quay lại có hiệu lực.
- Resync cũng phải tuân thủ cơ chế cập nhật nguyên tử, không được mở đường ghi bộ đếm lùi.
- Thông báo từ trình xác thực hoặc ứng dụng không được có quyền tự sửa `C_server` tùy ý.

**Không thể coi “mã HOTP chỉ dùng một lần” là thuộc tính tự nhiên của chuỗi sáu chữ số.** Tính dùng một lần được tạo bởi quy tắc xử lý và trạng thái phía dịch vụ.

## 6. HOTP khác TOTP: đừng sửa nhầm loại đồng bộ

TOTP cũng dựa trên HMAC và một bí mật chung, nhưng thay bộ đếm sự kiện bằng **giá trị thời gian rời rạc** được tính từ đồng hồ. Vì thế lỗi thường có nguyên nhân và cách xử lý khác.

| Nội dung | HOTP | TOTP |
| --- | --- | --- |
| Yếu tố thay đổi mã | Bộ đếm tăng theo sự kiện | Bước thời gian |
| Lỗi thường gặp | Thiết bị tạo mã nhiều lần, bộ đếm vượt máy chủ | Đồng hồ lệch, bước thời gian sai, mã vừa hết hạn |
| Kiểm tra linh hoạt | Cửa sổ bộ đếm nhìn trước | Cửa sổ thời gian hữu hạn quanh thời điểm hiện tại |
| Đồng bộ lại | Có thể xác minh hai HOTP liên tiếp theo quy trình có kiểm soát | Kiểm tra thời gian và độ lệch; không dùng kỹ thuật tăng bộ đếm như HOTP |
| Rủi ro khi secret `K` lộ | Kẻ khác tính được mã tương lai theo bộ đếm | Kẻ khác tính được mã theo thời gian |
| Biện pháp khi `K` lộ | Thu hồi và cấp `K` mới | Thu hồi và cấp `K` mới |

**Không dùng hướng dẫn “chỉnh đồng hồ điện thoại” cho một token HOTP thuần túy.** Ngược lại, cũng không yêu cầu người dùng tạo hai mã liên tiếp như một thao tác đồng bộ bộ đếm nếu hệ thống thực chất dùng TOTP.

Một ứng dụng có thể hỗ trợ cả hai thuật toán. Tên ứng dụng hoặc hình thức mã sáu chữ số **không đủ** để kết luận loại OTP; phải kiểm tra cấu hình/trình xác thực đã đăng ký.

## 7. Thay thiết bị: chuyển bí mật hay đăng ký mới?

Với HOTP, mỗi trình xác thực được nhận diện bằng bí mật `K` và trạng thái bộ đếm tương ứng. Đổi điện thoại không chỉ là đổi giao diện hiển thị mã: câu hỏi then chốt là **thiết bị mới dùng bản sao `K` cũ hay được cấp một `K_new` khác?**

### Hai mô hình

| Cách thực hiện | Hành vi | Đánh giá |
| --- | --- | --- |
| **Sao chép/nhập bí mật `K` cũ** vào thiết bị mới | Cả thiết bị cũ và mới có thể tạo mã từ cùng chuỗi HOTP | Dễ gây lệch bộ đếm và mở rộng số nơi có bí mật; không tự vô hiệu thiết bị cũ |
| **Đăng ký trình xác thực mới với `K_new`** | Dịch vụ tạo bản ghi mới và thu hồi bản ghi cũ theo chính sách | **Ưu tiên** khi hệ thống hỗ trợ; dễ xác định và thu hồi đúng thiết bị |

Sao chép seed có thể là tính năng chính thức của một số phần mềm, nhưng nó **không nên được xem là bằng chứng đã chuyển quyền sở hữu an toàn**. Đặc biệt với HOTP, nếu hai bản sao không chia sẻ cùng trạng thái bộ đếm, chúng có thể sinh mã không đồng bộ và làm người dùng nhầm rằng một thiết bị “hỏng”.

### Quy trình thay thiết bị có kiểm soát

1. **Khởi tạo từ tài khoản đang tin cậy:** yêu cầu người dùng xác thực lại bằng phương thức phù hợp, không chỉ dựa vào một phiên rất cũ.
2. **Đăng ký thiết bị mới:** tạo bí mật mới có độ ngẫu nhiên và bảo vệ phù hợp, ràng buộc với tài khoản và một định danh trình xác thực riêng.
3. **Cấp bí mật qua kênh được bảo vệ:** tránh để mã QR/chuỗi seed xuất hiện trong ảnh, URL công khai, nhật ký hoặc ticket hỗ trợ.
4. **Xác minh thiết bị mới:** yêu cầu mã kiểm tra từ thiết bị mới và xác minh khả năng hoạt động theo cơ chế đã cấu hình.
5. **Thu hồi thiết bị cũ:** vô hiệu bí mật/bản ghi cũ và cập nhật các quyền hoặc phiên liên quan theo chính sách.
6. **Thông báo và ghi nhận:** ghi thời gian, tài khoản, loại thay đổi và trạng thái, nhưng **không lưu raw seed hoặc mã OTP**.
7. **Xác nhận phương thức dự phòng:** để người dùng không bị khóa khỏi tài khoản nếu thiết bị mới gặp lỗi.

```mermaid
flowchart TD
    A["Yêu cầu đổi thiết bị"] --> B["Xác thực lại và đánh giá rủi ro"]
    B --> C{"Đủ quyền thay đổi yếu tố?"}
    C -->|Không| X["Từ chối hoặc recovery có kiểm soát"]
    C -->|Có| D["Tạo K_new và bản ghi trình xác thực mới"]
    D --> E["Chuyển seed qua kênh an toàn"]
    E --> F{"Xác minh thiết bị mới bằng OTP?"}
    F -->|Không| G["Không kích hoạt hoặc hủy bản ghi chờ"]
    F -->|Có| H["Kích hoạt bản mới, thu hồi bản cũ"]
    H --> I["Thông báo, audit và kiểm tra khả năng đăng nhập"]
```

Trong một khoảng chuyển đổi ngắn, hệ thống có thể cần quy tắc để tránh khóa người dùng. **Không kéo dài thời gian cả hai bí mật cùng có hiệu lực một cách tùy tiện**. Với tài khoản nhạy cảm hoặc dấu hiệu thiết bị cũ bị chiếm, ưu tiên thu hồi sớm và dùng kênh xác thực dự phòng đã chuẩn bị.

### Nếu không còn thiết bị cũ

Trường hợp mất, hỏng hoặc bị đánh cắp thiết bị **không nên xử lý bằng việc yêu cầu người dùng gửi seed qua email để hỗ trợ**. Quy trình recovery cần:

- Bằng chứng sở hữu tài khoản phù hợp mức rủi ro.
- Phương thức dự phòng đã đăng ký (ví dụ khóa bảo mật, passkey hoặc recovery codes được bảo vệ) khi có.
- Kiểm soát helpdesk, quyền phê duyệt và cảnh báo thay đổi đối với tài khoản quan trọng.
- Thu hồi bí mật/bản ghi trên thiết bị thất lạc khi không còn tin cậy.
- Kiểm tra các phiên đã tồn tại và hoạt động bất thường, không chỉ việc đăng ký OTP.

Một quy trình recovery quá yếu có thể cho phép kẻ tấn công **bỏ qua yếu tố OTP mạnh** ngay cả khi thuật toán HOTP/TOTP không có lỗi.

## 8. Mã QR và chuỗi cấp phát OTP có nhạy cảm không?

**Có.** Khi đăng ký OTP, dịch vụ thường hiển thị một mã QR hoặc chuỗi nhập tay chứa thông tin để trình xác thực lấy được `K`. Với nhiều hệ thống, URI cấp phát có dạng khái niệm:

```text
otpauth://hotp/<issuer>:<account>?secret=<BASE32_SECRET>&issuer=<issuer>&counter=<C_INITIAL>
```

Đây là **mẫu ký hiệu**, không phải seed thật; dấu ngoặc nhọn chỉ chỗ thông tin được điền. Cần dùng đúng quy ước encode và dữ liệu đăng ký của sản phẩm khi triển khai thực tế.

Chú ý:

- Tham số `secret` chứa **bí mật có thể dùng lâu dài**, không phải mã OTP ngắn hạn.
- `counter` là trạng thái khởi tạo; **không phải bí mật thay cho `K`**.
- `issuer`/`account` giúp trình xác thực hiển thị đúng tài khoản; tên hiển thị **không chứng minh** seed đến từ dịch vụ hợp lệ.
- Ảnh chụp mã QR, bản export hoặc bản sao lưu có thể tạo **bản sao của yếu tố sở hữu**.

Không gửi mã QR hoặc chuỗi seed qua chat, email, tài liệu nội bộ hay ticket khi không có cơ chế bảo vệ được phê duyệt. **Không đọc mã QR thay cho người dùng hoặc nhờ bộ phận hỗ trợ “kiểm tra hộ” bằng cách nhập seed vào ứng dụng khác.**

## 9. Lộ một mã OTP khác lộ bí mật tạo mã

Đây là phân biệt quan trọng nhất trong xử lý sự cố.

| Tài sản bị lộ | Khả năng của người có được | Phản ứng chính |
| --- | --- | --- |
| **Một mã HOTP/TOTP** | Có thể cố dùng mã nếu còn hiệu lực/chưa tiêu thụ; phụ thuộc kiểm soát replay, thời gian/bộ đếm và tấn công chuyển tiếp | Chặn phiên/challenge đáng ngờ, không chấp nhận replay, rà soát hoạt động và phishing |
| **Bí mật chung `K` / seed** | Có thể tạo nhiều mã mới theo cùng bí mật cho đến khi bị thu hồi | **Thu hồi trình xác thực cũ, cấp bí mật mới**, đánh giá toàn bộ phạm vi ảnh hưởng |
| **Mã QR đăng ký chứa `K`** | Tương đương khả năng biết seed nếu đọc được QR | Xử lý như lộ `K`, không chỉ xóa ảnh |
| **Thiết bị giữ seed bị đánh cắp** | Có thể làm lộ hoặc cho phép dùng trình xác thực tùy cơ chế bảo vệ thiết bị | Đánh giá quyền truy cập/khả năng trích xuất; thu hồi khi không thể bảo đảm an toàn |
| **Bản sao lưu/export của ứng dụng OTP** | Có thể chứa nhiều seed cho nhiều tài khoản | Đánh giá **tất cả** tài khoản/seeds bị ảnh hưởng; xoay theo phạm vi |
| **Mật khẩu tài khoản** | Có thể vượt qua yếu tố kiến thức, nhưng chưa mặc nhiên có seed OTP | Xử lý mật khẩu và kiểm tra phương thức MFA khác; không nhầm với sự cố seed |

**HOTP không tự chống phishing.** Mã ngắn có thể bị người dùng nhập vào một trang giả và bị chuyển tiếp kịp thời. Chống replay giúp ngăn dùng mã đã tiêu thụ, nhưng không chắc chặn được lần sử dụng trái phép **đầu tiên** của mã hợp lệ.

**Thay bộ đếm không làm `K` thành bí mật lại.** Người đã biết `K` có thể tiếp tục tính các mã mới nếu họ biết hoặc suy đoán được trạng thái bộ đếm. Vì vậy **resync chỉ phù hợp với lệch trạng thái khi bí mật vẫn đáng tin**, còn khi `K` lộ phải thu hồi/cấp mới.

## 10. Quy trình ứng cứu khi nghi lộ bí mật OTP

Sự cố có thể xuất phát từ ảnh QR bị chia sẻ, sao lưu không được mã hóa phù hợp, log lưu seed, thiết bị bị mất, quyền của nhân viên vận hành hoặc một dịch vụ bên thứ ba bị xâm phạm.

### A. Xác định phạm vi

1. **Phân loại tài sản:** một mã sử dụng ngắn hạn, seed `K`, QR đăng ký, file export hay cả hệ thống quản lý seeds?
2. **Xác định tài khoản/trình xác thực:** seed thuộc tài khoản nào, môi trường nào, dịch vụ nào; có thể nhiều seed bị ảnh hưởng hay không.
3. **Đánh giá khả năng bị sử dụng:** thời điểm lộ, quyền truy cập vào nguồn lộ, hoạt động đăng nhập lạ, thay đổi thiết bị và sự kiện recovery.
4. **Bảo vệ bằng chứng:** ghi lại nguồn, phạm vi, thời gian, quyền truy cập và người xử lý; không sao chép thêm seed vào báo cáo điều tra.

### B. Chặn nguy cơ và thu hồi

5. **Thu hồi bí mật/bản ghi trình xác thực bị nghi lộ** theo chính sách khẩn cấp. Nếu nhiều seeds liên quan, xử lý theo phạm vi đã xác định.
6. **Kiểm tra hoặc thu hồi các phiên đã tồn tại** khi có dấu hiệu chiếm tài khoản. Thu hồi seed không tự hủy mọi cookie hoặc token phiên đã được cấp trước đó.
7. **Kiểm tra các đường duy trì quyền truy cập:** trình xác thực mới được thêm trái phép, email khôi phục, recovery codes, API keys hoặc thay đổi quyền.
8. Nếu nguồn lộ đến từ log, backup, ảnh, thiết bị hoặc nhà cung cấp, **ngăn tiếp tục phát tán**; nhưng không dựa vào việc xóa bản sao để kết luận seed cũ an toàn.

### C. Phục hồi và đóng sự cố

9. **Đăng ký lại với `K_new`** được tạo mới an toàn; không tái dùng bí mật cũ hoặc chỉ đặt bộ đếm về 0.
10. Yêu cầu xác minh quyền thay yếu tố bằng một phương thức phù hợp; không chuyển seed mới tới kênh chưa được kiểm chứng.
11. Kiểm tra trình xác thực mới hoạt động, bản ghi cũ bị từ chối, các phiên/thiết bị đáng ngờ đã được xử lý.
12. Thông báo cho người dùng hoặc bộ phận liên quan theo chính sách; xác định nguyên nhân gốc và điều chỉnh bảo vệ lưu trữ/logging/recovery.

```mermaid
flowchart TD
    A["Phát hiện OTP/QR/seed có thể bị lộ"] --> B{"Chỉ lộ một mã hay lộ K/seed?"}
    B -->|Một mã| C["Kiểm tra mã đã dùng, phiên và dấu hiệu phishing"]
    B -->|K hoặc không thể loại trừ| D["Thu hồi trình xác thực cũ"]
    D --> E["Đánh giá phiên, tài khoản, backup và nguồn lộ"]
    E --> F["Xác minh lại quyền sở hữu tài khoản"]
    F --> G["Tạo K_new và đăng ký trình xác thực mới"]
    G --> H["Chứng minh bản cũ không còn được chấp nhận"]
    C --> I["Giám sát, xử lý rủi ro và thông báo phù hợp"]
    H --> I
```

**Nếu chưa biết seed có bị lộ hay không**, phải đưa ra quyết định theo rủi ro và bằng chứng, không mặc định một ảnh QR được công khai “chắc chưa ai quét”. Với tài khoản quản trị hoặc hệ thống nhạy cảm, thu hồi sớm thường là lựa chọn cần cân nhắc.

## 11. Bảo vệ bí mật HOTP/TOTP từ lúc đăng ký đến khi thu hồi

Bí mật OTP là **chìa khóa cho yếu tố xác thực**, không phải dữ liệu cấu hình vô hại.

| Giai đoạn | Kiểm soát cần có |
| --- | --- |
| **Sinh bí mật** | Dùng nguồn ngẫu nhiên mật mã đủ mạnh, tạo seed riêng cho từng bản ghi trình xác thực; không lấy từ thông tin dễ đoán |
| **Cấp phát** | Kênh bảo vệ, chỉ người có quyền đăng ký thấy seed/QR; giới hạn thời gian và phạm vi hiển thị |
| **Lưu tại dịch vụ** | Bảo vệ seed để dịch vụ có thể xác minh HOTP/TOTP: mã hóa/bảo vệ khóa, phân quyền, audit truy cập, cô lập hệ thống phù hợp |
| **Lưu trên thiết bị** | Ưu tiên vùng lưu trữ/trình xác thực an toàn, khóa thiết bị, kiểm soát sao lưu và quyền của ứng dụng |
| **Đồng bộ/backup** | Biết seed có được copy hay không, nơi lưu và cơ chế phục hồi; không coi “đồng bộ tiện lợi” là không có đánh đổi |
| **Khi sử dụng** | Bảo vệ phiên, giới hạn thử, chống replay; không ghi mã/seed vào log |
| **Khi thay đổi/thu hồi** | Xác thực lại, tạo seed mới, thu hồi seed cũ, thông báo và kiểm tra các phiên liên quan |

### Vì sao chỉ băm seed như băm mật khẩu có thể không đủ?

Máy chủ HOTP thường cần khả năng **tính HMAC từ chính `K`** cho những giá trị bộ đếm. Một giá trị hash một chiều thông thường của `K` không thay thế được `K` trong công thức HOTP. Vì vậy cần thiết kế **bảo vệ bí mật có thể sử dụng được**, ví dụ mã hóa khi lưu, tách quyền truy cập và bảo vệ khóa mã hóa bằng cơ sở hạ tầng phù hợp.

Điều này không có nghĩa mọi nhân viên vận hành phải được đọc seed. Hãy giới hạn quyền và ngăn hiển thị nguyên văn; khi có khả năng, dùng dịch vụ/trình xử lý mật mã tách biệt để thu hẹp phạm vi tiếp xúc.

### Trình xác thực đồng bộ qua đám mây

Một số ứng dụng có chức năng sao lưu hoặc đồng bộ các tài khoản OTP. Người dùng có thể chuyển thiết bị dễ hơn, nhưng phải đánh giá:

- Bí mật nào được đồng bộ và được bảo vệ thế nào?
- Tài khoản đồng bộ có thể khôi phục bằng cơ chế yếu hơn tài khoản đang bảo vệ không?
- Có thể đăng xuất/thu hồi bản sao cũ không?
- Với **HOTP**, các bản sao có chia sẻ trạng thái bộ đếm hay mỗi bản tự tăng riêng?
- Một sự cố tài khoản đồng bộ có ảnh hưởng nhiều seed cùng lúc không?

Không tự suy rằng dịch vụ sao lưu OTP luôn sao chép `K` ở dạng dễ đọc, cũng không tự suy rằng một nhãn “encrypted backup” làm mọi mô hình tấn công biến mất. Cần đọc chính sách và cấu trúc bảo vệ của sản phẩm cụ thể.

## 12. MFA, tính độc lập yếu tố và lựa chọn thay thế

HOTP/TOTP thường đóng vai trò **bằng chứng sở hữu hoặc kiểm soát một trình xác thực đã đăng ký**, kết hợp với mật khẩu thành hai yếu tố theo thiết kế thông thường. Nhưng cần phân biệt:

- **Có OTP không đồng nghĩa chống phishing.** Mã có thể bị chuyển tiếp trong thời gian còn hợp lệ.
- **Hai ứng dụng cùng giữ một seed không tạo ra hai yếu tố độc lập.** Chúng là hai bản sao của cùng một bí mật.
- **Mất seed không thể khôi phục bằng cách biết bộ đếm.** Bộ đếm không phải bí mật gốc.
- **Thêm thiết bị OTP mới không tự chứng minh chủ tài khoản hợp lệ.** Bảo mật đăng ký và recovery quyết định liệu kẻ tấn công có thể gắn trình xác thực của họ hay không.

Khi dịch vụ hỗ trợ và mức rủi ro cao, **trình xác thực chống phishing** như khóa bảo mật FIDO2/WebAuthn hoặc passkey có xác minh người dùng phù hợp thường được ưu tiên hơn OTP, đặc biệt cho tài khoản đặc quyền. Tuy nhiên, chúng cũng cần quản lý vòng đời, phiên đăng nhập và khôi phục an toàn.

### Fallback khi không thể đồng bộ lại

Không nên hạ chính sách bằng cách:

- Cho thử OTP vô hạn.
- Tắt MFA chỉ vì ứng dụng báo lỗi.
- Gửi seed qua email/chat để bộ phận hỗ trợ “xác minh hộ”.
- Cho người dùng tự chọn bộ đếm mới mà không xác minh quyền.
- Cho khôi phục tài khoản chỉ bằng câu hỏi bảo mật dễ tìm.

Thay vào đó, dùng **phương thức dự phòng đã đăng ký**, mã khôi phục được bảo vệ hoặc luồng phục hồi có kiểm soát, sau đó phát hành trình xác thực mới với seed mới.

## 13. Runbook phân loại sự cố HOTP

Khi nhận yêu cầu hỗ trợ “Mã OTP không hoạt động”, người vận hành nên phân loại trước khi can thiệp.

| Dấu hiệu | Câu hỏi chẩn đoán | Hướng xử lý |
| --- | --- | --- |
| Token HOTP từng dùng được, người dùng bấm nhiều lần | `C_client` có thể vượt cửa sổ thường lệ không? | Luồng resync bảo vệ, hai mã liên tiếp, giới hạn thử |
| Người dùng vừa chuyển ứng dụng sang điện thoại mới | Có sao chép cùng seed? Bộ đếm còn nhất quán không? | Ưu tiên re-enroll seed mới và thu hồi thiết bị cũ |
| Mã chạy theo thời gian và thay đổi đều đặn | Đây là TOTP thay vì HOTP? Đồng hồ có lệch không? | Kiểm tra đồng bộ thời gian và chính sách TOTP |
| OTP trước đó vừa được gửi và chấp nhận | Mã có bị tiêu thụ/replay? | Không cho sử dụng lại; xin mã mới khi cần |
| Có ảnh QR/chuỗi seed trong ticket hoặc log | Bí mật dài hạn có bị tiết lộ không? | Xử lý như lộ seed: thu hồi và cấp mới |
| Thiết bị bị mất hoặc ứng dụng bị xâm phạm | Có tin cậy vào seed hiện tại nữa không? | Đánh giá rủi ro, thu hồi, recovery và kiểm tra phiên |
| Nhiều người dùng đồng loạt thất bại | Có lỗi lưu bộ đếm, replication hoặc dịch vụ xác minh? | Xem sự cố hệ thống, không reset hàng loạt seeds tùy tiện |
| Resync lặp lại nhiều lần thất bại | Có sai tài khoản/seed hoặc tấn công đoán mã? | Dừng mở rộng cửa sổ, chuyển recovery/re-enroll có kiểm soát |

### Thông tin hỗ trợ được phép thu thập

Nên hỏi **loại trình xác thực**, thời điểm sự cố, đã chuyển thiết bị hay chưa, ứng dụng nào được hỗ trợ, tài khoản nào (theo kênh đã xác minh) và thông báo lỗi không chứa bí mật.

**Không yêu cầu người dùng đọc OTP qua điện thoại, gửi mã QR đăng ký, seed, recovery codes hoặc ảnh sao lưu**. Nếu dịch vụ cần hai mã cho resync, chúng phải được nhập vào **luồng chính thức có kênh bảo vệ**, không gửi qua kênh hỗ trợ chung.

## 14. Các tình huống thực hành

### Tình huống 1 — Lệch nhẹ và look-ahead

Máy chủ đang chờ `C_server=50`, cửa sổ xét `50..57`. Token sinh mã ở `C=55`, chưa có mã nào trong chuỗi này được dùng trước đó.

**Câu hỏi:** Nếu tất cả kiểm soát khác đạt và mã trùng, bộ đếm phía máy chủ nên trở thành bao nhiêu?

**Đáp án gợi ý:** `56`, để không chấp nhận mã thuộc 50–55 nữa. Việc tiêu thụ phải nhất quán nếu có yêu cầu đồng thời.

### Tình huống 2 — Lệch quá xa

Dịch vụ xét `100..109`, nhưng token đã tạo mã đến `C=145`. Người hỗ trợ đề nghị nâng cửa sổ thường lệ lên 10.000 giá trị cho mọi tài khoản.

**Đáp án gợi ý:** Không. Cửa sổ lớn tăng phạm vi đoán mã. Dùng resync riêng được xác minh quyền, cặp mã liên tiếp, giới hạn phạm vi/attempts; nếu không thể khớp an toàn thì đăng ký lại.

### Tình huống 3 — Hai mã đồng bộ

Luồng resync tìm được mã thứ nhất tại `C=145`, mã thứ hai tại `C=146` theo cùng `K`.

**Câu hỏi:** Giá trị tiếp theo phía dịch vụ nên là bao nhiêu?

**Đáp án gợi ý:** `147`; cả hai mã resync đã bị tiêu thụ, không được dùng lại để đăng nhập.

### Tình huống 4 — Hai thiết bị cùng seed

Người dùng export HOTP từ máy cũ sang máy mới, tiếp tục bấm mã trên cả hai. Máy A đã tới bộ đếm 80, máy B mới ở 72.

**Đáp án gợi ý:** Hai bản sao có trạng thái lệch và khó duy trì tính dùng một lần. Nên đăng ký thiết bị mới với seed riêng và thu hồi seed/bản ghi cũ theo chính sách, thay vì duy trì cùng `K` trên hai thiết bị.

### Tình huống 5 — Một mã OTP bị nhìn thấy

Người dùng vô tình để lộ một mã HOTP mà họ chưa gửi. Không có bằng chứng seed bị lộ.

**Đáp án gợi ý:** Mã đó có thể bị lợi dụng trước khi được tiêu thụ. Cần đánh giá phiên, phát hiện phishing và bảo đảm mã chỉ được chấp nhận một lần; chưa thể kết luận `K` đã lộ chỉ vì một mã bị nhìn thấy.

### Tình huống 6 — Ảnh QR đăng ký bị đăng công khai

Một nhân viên chụp màn hình mã QR OTP đăng ký và gửi vào diễn đàn.

**Đáp án gợi ý:** QR có thể chứa `K` nên cần xử lý như lộ bí mật dài hạn: thu hồi seed cũ, đăng ký seed mới, đánh giá phiên và nguồn lộ. Xóa ảnh sau đó không đủ để coi seed cũ đã an toàn.

### Tình huống 7 — Tăng bộ đếm sau khi lộ seed

Đội vận hành biết seed có thể đã bị sao chép nhưng chỉ tăng `C_server` thêm 1.000 để “làm mã cũ không dùng được”.

**Đáp án gợi ý:** Không giải quyết được. Người giữ `K` vẫn có khả năng tính chuỗi HOTP, đặc biệt nếu biết hoặc dò được phạm vi đếm. Cần thu hồi và cấp `K_new`.

### Tình huống 8 — Race condition

Hai yêu cầu dùng cùng HOTP được xử lý bởi hai máy chủ. Cả hai đều đọc trạng thái trước khi mã được tiêu thụ và trả về thành công.

**Đáp án gợi ý:** Vi phạm tính dùng một lần. Thiết kế cần xác minh và cập nhật bộ đếm nguyên tử trong trạng thái nhất quán dùng chung.

### Tình huống 9 — Mất điện thoại

Người dùng mất thiết bị nhưng vẫn có khóa bảo mật dự phòng đã đăng ký. Nhân viên hỗ trợ muốn tắt MFA để người dùng đăng nhập ngay.

**Đáp án gợi ý:** Không cần tắt MFA. Dùng phương thức dự phòng đủ bảo đảm để xác thực lại, thu hồi trình xác thực đã mất và đăng ký mới, kèm cảnh báo/audit.

### Tình huống 10 — Nhầm HOTP với TOTP

Ứng dụng tạo mã thay đổi theo thời gian ngay cả khi không bấm gì. Bộ phận hỗ trợ định yêu cầu hai lần bấm để đồng bộ lại.

**Đáp án gợi ý:** Cần xác nhận đó là TOTP. Nếu vậy, kiểm tra đồng hồ và chính sách thời gian, không áp dụng máy móc quy trình resync bộ đếm HOTP.

## 15. Checklist kỹ thuật và vận hành

| Hạng mục | Câu hỏi cần xác nhận |
| --- | --- |
| **Loại OTP** | Trình xác thực là HOTP hay TOTP; có đúng tài khoản và cấu hình không? |
| **Seed** | `K` được tạo đủ ngẫu nhiên, riêng từng bản ghi và còn đáng tin không? |
| **Bộ đếm** | `C_server` được duy trì chính xác, không lùi và có cập nhật nguyên tử không? |
| **Look-ahead** | Cửa sổ hữu hạn và phù hợp độ dài mã, giới hạn thử, mức rủi ro không? |
| **Resync** | Có xác minh quyền, hai mã liên tiếp, phạm vi hữu hạn và audit không? |
| **Chống replay** | Mã đã tiêu thụ không được chấp nhận lần hai, kể cả trên nhiều máy chủ? |
| **Thiết bị mới** | Có ưu tiên seed mới và thu hồi bản ghi cũ không? |
| **Thiết bị mất** | Có fallback/recovery đủ bảo đảm và kiểm tra phiên không? |
| **Lộ bí mật** | Có phân biệt lộ một OTP với lộ seed/QR/export không? |
| **Thu hồi** | Seed cũ bị từ chối thật sự, không chỉ bị ẩn khỏi giao diện? |
| **Lưu trữ** | Seed được bảo vệ khỏi log, ticket, bản sao lưu không kiểm soát và quyền truy cập rộng? |
| **Chống phishing** | Có nhận diện giới hạn của OTP và lựa chọn trình xác thực chống phishing cho tài khoản rủi ro cao? |
| **Audit** | Có ghi sự kiện đăng ký, resync, thu hồi mà không ghi OTP/seed không? |
| **Kiểm thử** | Đã thử lệch nhỏ/lớn, replay, race condition, đổi thiết bị và incident seed leak trong môi trường được phép chưa? |

## 16. Ghi nhớ

1. **HOTP dùng `K` và bộ đếm `C`**, không phụ thuộc đồng hồ; thiết bị tạo mã ngoài luồng đăng nhập có thể làm bộ đếm lệch.
2. **Cửa sổ nhìn trước chỉ có phạm vi hữu hạn.** Sau khi dùng một mã, máy chủ phải tiến vượt bộ đếm ấy và không chấp nhận mã cũ.
3. **Đồng bộ lại dùng hai HOTP liên tiếp** trong luồng có kiểm soát quyền, giới hạn thử và phạm vi tìm kiếm; không mở rộng vô hạn cửa sổ thường lệ.
4. **Chống replay phụ thuộc trạng thái phía dịch vụ** và cập nhật nguyên tử, nhất là khi xử lý nhiều yêu cầu hoặc nhiều máy chủ.
5. **Chuyển thiết bị an toàn ưu tiên seed mới, bản ghi mới và thu hồi seed cũ.** Sao chép cùng seed HOTP giữa hai thiết bị dễ tạo lệch bộ đếm và tăng rủi ro.
6. **Lộ một OTP khác lộ `K`.** Lộ seed hoặc mã QR là nguy cơ dài hạn; resync, đổi bộ đếm hay xóa ảnh không thay thế thu hồi và cấp bí mật mới.
7. **Bảo vệ đăng ký và recovery quan trọng như kiểm tra OTP.** Không để đường hỗ trợ yếu hơn trở thành cách bỏ qua MFA.
8. **OTP không tự chống phishing.** Với tài khoản có rủi ro cao, nên đánh giá trình xác thực có tính chống phishing phù hợp.

### Tài liệu tham khảo

- [RFC 4226 — HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226): thuật toán HOTP, bộ đếm, cửa sổ nhìn trước, resynchronization và giới hạn thử.
- [RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): thuật toán theo thời gian và khác biệt với HOTP.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): bảo vệ trình xác thực, OTP, giới hạn thử và khôi phục theo mức bảo đảm.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): thiết kế MFA, thay đổi yếu tố và recovery.
- [Google Authenticator Key URI Format](https://github.com/google/google-authenticator/wiki/Key-Uri-Format): định dạng URI cấp phát OTP thường gặp, bao gồm `hotp`, `secret`, `counter` và khả năng tương thích.

Các giá trị bộ đếm trong bài chỉ để minh họa nguyên lý, **không phải thông số mặc định bắt buộc**. Khi triển khai thật, hãy đối chiếu đặc tả, thiết bị, chính sách an toàn và khả năng vận hành của hệ thống cụ thể.
