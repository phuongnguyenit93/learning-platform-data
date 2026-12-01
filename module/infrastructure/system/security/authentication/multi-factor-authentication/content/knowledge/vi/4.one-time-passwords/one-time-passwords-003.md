# TOTP: thời gian, độ lệch đồng hồ và cửa sổ chấp nhận

## 1. Vì sao TOTP có thể đúng mã ở điện thoại nhưng vẫn bị từ chối?

Bạn mở ứng dụng xác thực và nhìn thấy mã sáu chữ số còn khoảng 8 giây. Bạn nhập mã vào dịch vụ, nhưng hệ thống báo **“mã không hợp lệ”**. Bạn thử lần nữa với mã mới thì đăng nhập thành công. Nguyên nhân có thể không phải do nhập sai: mã TOTP được tạo theo **thời gian**, trong khi điện thoại và máy chủ không nhất thiết có cùng đồng hồ.

Tình huống ngược lại cũng cần lưu ý. Để giảm lỗi cho người dùng có đồng hồ lệch nhẹ hoặc nhập mã ngay sát thời điểm chuyển số, một dịch vụ có thể chấp nhận mã từ các khoảng thời gian liền kề. Điều này cải thiện trải nghiệm, nhưng đồng thời **mở rộng số mã mà máy chủ thử so khớp trong một lần xác thực**. Nếu cửa sổ quá rộng hoặc không giới hạn số lần thử, mức bảo vệ giảm.

Bài học thuộc chương **Mã dùng một lần** của chủ đề bảo mật xác thực đa yếu tố (MFA) nói chung, không phụ thuộc ngôn ngữ lập trình hay sản phẩm cụ thể. Ta sẽ tìm hiểu ba điểm quyết định tính đúng đắn của TOTP:

- **Bước thời gian (time step):** cách thời gian được chia thành các khoảng để tạo mã.
- **Độ lệch đồng hồ (clock skew/drift):** vì sao hai bên có thể tính ra mã khác nhau ở cùng thời điểm thực.
- **Cửa sổ chấp nhận (validation window):** máy chủ được phép kiểm tra bao nhiêu khoảng thời gian để cân bằng khả dụng và bảo mật.

**Mục tiêu:** sau bài học, bạn có thể đọc đúng công thức TOTP, tính chỉ số bước từ Unix time, phân tích trường hợp sát ranh giới 30 giây, thiết kế nguyên tắc chấp nhận lệch có giới hạn, giải thích chống dùng lại mã, và lập kịch bản kiểm thử an toàn.

> **Điểm mấu chốt:** TOTP không dựa vào thời gian “hiển thị 12:34” trên màn hình, cũng không yêu cầu ứng dụng xác thực nhận mã từ Internet mỗi 30 giây. Nó sử dụng **bí mật đã chia sẻ** và **chỉ số thời gian**. Mã được sinh trên thiết bị và được bên xác minh tính lại theo quy tắc tương ứng.

## 2. TOTP là gì và khác HOTP ở chỗ nào?

**TOTP (Time-Based One-Time Password)** là phương thức tạo mật khẩu dùng một lần dựa trên thời gian. Nó được chuẩn hóa trong **IETF RFC 6238**, xây dựng trên thuật toán **HOTP (HMAC-Based One-Time Password)** của **RFC 4226**.

| Đặc điểm | HOTP | TOTP |
| --- | --- | --- |
| Thành phần thay đổi | Bộ đếm sự kiện `C` tăng theo lượt. | Chỉ số thời gian `T` tăng khi sang khoảng thời gian mới. |
| Bí mật | Bí mật khóa `K` đã đăng ký giữa authenticator và verifier. | Cũng dùng khóa bí mật `K`. |
| Cách đồng bộ | Quản lý bộ đếm, cần cơ chế đồng bộ nếu hai bên mất nhịp. | Đồng bộ thời gian và quy tắc tính bước. |
| Cách mã thay đổi | Khi tăng counter. | Khi chuyển time step, ví dụ mỗi 30 giây. |
| Vấn đề nổi bật | Counter lệch và cách resynchronize. | Đồng hồ lệch, mã sát ranh giới và acceptance window. |
| Có chống phishing không? | Không tự có. | Không tự có; mã có thể bị chuyển tiếp khi còn hiệu lực. |

TOTP **không tự trở thành MFA** khi đứng một mình: nó thường là một authenticator dựa trên possession được kết hợp với mật khẩu hoặc tham gia một thiết kế xác thực đa yếu tố khác. Phân loại yếu tố và mức bảo đảm phải xét toàn bộ cơ chế, không chỉ vì giao diện hỏi “mã OTP”.

### Ví dụ quá trình sử dụng

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng TOTP
    participant V as Bên xác minh
    Note over A,V: Đã đăng ký cùng bí mật K và các tham số T0, X, số chữ số, thuật toán
    U->>A: Mở ứng dụng xác thực
    A->>A: Tính bước thời gian T và mã TOTP(K,T)
    A-->>U: Hiển thị mã hiện tại
    U->>V: Gửi mã trong yêu cầu xác thực
    V->>V: Tính mã kỳ vọng trong cửa sổ cho phép
    alt Mã đúng, chưa dùng và không vượt giới hạn thử
        V-->>U: Chấp nhận yếu tố TOTP
    else Không hợp lệ
        V-->>U: Từ chối
    end
```

Máy chủ phải biết **bí mật của tài khoản đã đăng ký** và chính sách kiểm tra. Mã sáu chữ số không chứa đầy đủ khóa bí mật; nó chỉ là đầu ra ngắn được tính từ khóa và thời gian.

## 3. Công thức TOTP: hiểu đúng `T0`, `X` và `T`

RFC 6238 mô tả:

\[
T = \left\lfloor \frac{t-T_0}{X} \right\rfloor
\]

Trong đó:

| Ký hiệu | Ý nghĩa | Giá trị minh họa |
| --- | --- | --- |
| `t` | Thời điểm hiện tại tính bằng **Unix time**, đơn vị giây. | `1 700 000 000` giây tính từ Unix epoch. |
| `T0` | Mốc bắt đầu dùng để đếm bước thời gian. | Thường là `0` (Unix epoch). |
| `X` | Độ dài mỗi bước thời gian, tính bằng giây. | Thông dụng là `30` giây. |
| `T` | Số nguyên chỉ số bước; dùng làm counter đầu vào của HOTP. | `floor(t/30)` nếu `T0=0`, `X=30`. |
| `K` | Bí mật khóa giữa authenticator và verifier. | Bí mật ngẫu nhiên được bảo vệ, **không** phải mã OTP. |
| `digits` | Số chữ số thập phân của OTP. | Thường `6`; có thể `8` khi cả hai phía hỗ trợ. |
| `algorithm` | Hàm HMAC được hai phía thỏa thuận. | HMAC-SHA-1 phổ biến về tương thích; RFC hỗ trợ SHA-256, SHA-512. |

Công thức tổng quát:

\[
\mathrm{TOTP}(K,t)=\mathrm{HOTP}\left(K,\left\lfloor\frac{t-T_0}{X}\right\rfloor\right)
\]

HOTP sử dụng **HMAC** trên chỉ số counter được mã hóa theo quy tắc của chuẩn, sau đó **dynamic truncation** và rút gọn về số chữ số mong muốn. OTP sáu chữ số có thể bắt đầu bằng `0`: khi so sánh/hiển thị phải giữ đủ sáu ký tự, không biến `004281` thành `4281`.

**Quan trọng:** `T0=0` và `X=30` là các lựa chọn được sử dụng rộng rãi, nhưng không phải mọi authenticator đều tự động dùng đúng cùng tham số. Hai phía phải thống nhất cả **bí mật, mốc thời gian, chu kỳ, thuật toán HMAC và số chữ số**. Sai một trong các tham số cũng có thể khiến mã luôn không khớp, dù đồng hồ được đồng bộ hoàn hảo.

### Tính thử chỉ số bước

Nếu `T0 = 0` và `X = 30`:

| Unix time `t` | Phép tính | Chỉ số bước `T` |
| --- | --- | --- |
| `29` | `floor(29/30)` | `0` |
| `30` | `floor(30/30)` | `1` |
| `59` | `floor(59/30)` | `1` |
| `60` | `floor(60/30)` | `2` |
| `89` | `floor(89/30)` | `2` |
| `90` | `floor(90/30)` | `3` |

Giây `59` và `60` chỉ cách nhau **một giây**, nhưng thuộc **hai bước khác nhau**. Ngược lại giây `60` và `89` cách nhau 29 giây nhưng vẫn dùng cùng chỉ số `T=2`.

Vì thế không thể dự đoán “hai đồng hồ lệch 5 giây thì chắc chắn cùng mã”: nếu đúng lúc qua ranh giới bước, chúng có thể đang tạo mã khác nhau.

## 4. Unix time, múi giờ và đồng hồ thiết bị

**Unix time** mô tả thời gian đã trôi qua kể từ mốc epoch theo quy ước timestamp, không phải chuỗi hiển thị có nhãn múi giờ. Với cùng một thời điểm thực, một thiết bị ở Việt Nam và một máy chủ ở châu Âu phải tính được **cùng timestamp** dù đồng hồ hiển thị giờ địa phương khác nhau.

Do đó:

- Thay đổi cách **hiển thị** múi giờ từ UTC sang UTC+7 không tự làm TOTP sai nếu đồng hồ hệ thống giữ đúng thời điểm tuyệt đối.
- **Giờ mùa hè (DST)** không phải lý do tự nhiên để đổi mã, nếu TOTP được tính từ Unix timestamp đúng.
- Đặt sai **ngày/giờ hệ thống**, cấu hình đồng bộ sai hoặc thiết bị chạy chậm/nhanh mới là nguyên nhân điển hình gây lệch.
- Ứng dụng TOTP có thể tính mã **offline**: nó không cần kết nối Internet ở mỗi chu kỳ nếu đã có bí mật và đồng hồ đủ đúng.
- Mã không phụ thuộc vào việc người dùng nhìn thấy đồng hồ đếm ngược trong ứng dụng. Thanh đếm ngược chỉ thể hiện thời gian còn lại của bước phía ứng dụng.

Một thiết bị có thể hiển thị “đúng giờ địa phương” do người dùng điều chỉnh màn hình nhưng timestamp bên trong vẫn sai; ngược lại giao diện hiển thị múi giờ khác có thể không làm ảnh hưởng thuật toán. Khi điều tra, hãy kiểm tra **thời điểm tuyệt đối và nguồn đồng bộ**, không chỉ so hai mặt đồng hồ.

## 5. Ranh giới thời gian: vì sao mã đổi đột ngột?

Mỗi bước kéo dài `X` giây. Với `X=30`, giả sử số bước liên tiếp là `k-1`, `k`, `k+1`:

```text
Thời gian (giây)  →  ... | 30k-30        | 30k           | 30k+30        | 30k+60 ...
Bước T            →      | k-1           | k             | k+1           |
Mã sinh từ khóa K  →      | OTP(K,k-1)    | OTP(K,k)      | OTP(K,k+1)    |
                               ↑                 ↑                 ↑
                             mã cũ            mã hiện tại        mã kế tiếp
```

Ứng dụng thường chỉ **hiển thị** mã ở bước nó đang tính. Khi bước đổi, mã đổi ngay, không giảm từ từ. Một mã mới hoàn toàn có thể bắt đầu bằng số 0 hoặc tình cờ trùng mã khác do đầu ra bị rút còn ít chữ số; việc trùng do ngẫu nhiên không làm thay đổi quy tắc chống dùng lại mã.

### Ba tình huống nhập mã

1. **Đầu bước:** người dùng còn nhiều thời gian nhập mã; ít bị ảnh hưởng bởi chậm nhập hoặc truyền mạng.
2. **Cuối bước:** người dùng nhìn mã `k` nhưng bấm gửi sau khi máy chủ đã chuyển sang `k+1`; nếu chỉ chấp nhận bước hiện tại, yêu cầu có thể bị từ chối.
3. **Thiết bị chạy nhanh:** ứng dụng đã hiển thị mã `k+1` trong khi máy chủ vẫn ở `k`; nếu cửa sổ không cho phép bước tương lai, mã cũng bị từ chối.

Điểm quyết định là **chỉ số bước khi hai bên tính**, không phải chỉ số phút trên màn hình và cũng không chỉ là “mã còn 5 giây” theo điện thoại.

## 6. Độ lệch đồng hồ: sai số bao nhiêu là vấn đề?

Có hai cách nói thường bị nhập nhằng:

- **Clock offset/skew:** thiết bị đang nhanh hơn hoặc chậm hơn máy chủ bao nhiêu giây tại một thời điểm.
- **Clock drift:** sự thay đổi sai lệch theo thời gian, ví dụ đồng hồ thiết bị dần chạy nhanh hơn sau nhiều ngày không được đồng bộ.

Với cùng `T0` và `X`, ký hiệu `t_s` là thời điểm máy chủ, `t_c` là thời điểm thiết bị:

\[
T_s = \left\lfloor \frac{t_s-T_0}{X}\right\rfloor,\qquad
T_c = \left\lfloor \frac{t_c-T_0}{X}\right\rfloor,\qquad
\Delta T = T_c-T_s
\]

**`\Delta T`** là độ lệch theo *số bước*, không phải số giây. Một offset nhỏ có thể làm `\Delta T=1` khi đúng ranh giới.

Ví dụ với `T0=0`, `X=30`:

| Giờ máy chủ `t_s` | Giờ thiết bị `t_c` | Offset (giây) | `T_s` | `T_c` | `\Delta T` |
| --- | --- | ---: | ---: | ---: | ---: |
| `75` | `75` | `0` | `2` | `2` | `0` |
| `59` | `60` | `+1` | `1` | `2` | `+1` |
| `60` | `59` | `-1` | `2` | `1` | `-1` |
| `89` | `119` | `+30` | `2` | `3` | `+1` |
| `89` | `120` | `+31` | `2` | `4` | `+2` |
| `60` | `120` | `+60` | `2` | `4` | `+2` |

**Kết luận:** “Cho phép lệch một bước” **không** giống “mọi đồng hồ lệch không quá 30 giây đều hợp lệ” theo một khoảng giây cố định. Cửa sổ TOTP được triển khai chủ yếu theo **các counter lân cận**, và độ lệch theo bước phụ thuộc vị trí tương đối với ranh giới.

### Phân biệt lỗi lệch đồng hồ với lỗi đăng ký

Nếu mọi mã đều thất bại ngay cả khi đồng hồ và chu kỳ được kiểm tra là đúng, vấn đề còn có thể là:

- Bí mật `K` trên điện thoại không khớp bản đang đăng ký.
- Người dùng chọn sai tài khoản trong ứng dụng xác thực.
- Số chữ số, thuật toán HMAC, `T0` hoặc chu kỳ `X` khác nhau.
- Authenticator cũ đã bị thu hồi hoặc thay thế.
- Dịch vụ đang áp chính sách khóa, giới hạn thử, chống replay, hoặc bước xác thực khác chưa thành công.

Không nên tự động nới cửa sổ TOTP mỗi khi người dùng báo sai mã. Đầu tiên cần **phân loại nguyên nhân**.

## 7. Cửa sổ chấp nhận: máy chủ kiểm tra những bước nào?

Bên xác minh thường tính mã cho một tập chỉ số bước quanh thời điểm máy chủ. Ký hiệu:

- `T_s`: bước hiện tại theo máy chủ.
- `w_-`: số bước quá khứ được cho phép.
- `w_+`: số bước tương lai được cho phép.

Khi đó tập chỉ số xét là:

\[
\{T_s-w_-,\ldots,T_s-1,T_s,T_s+1,\ldots,T_s+w_+\}
\]

Số vị trí tối đa phải xét trong một phép kiểm tra là:

\[
N=w_-+1+w_+
\]

Ví dụ với `X=30`:

| Chính sách minh họa | Counter được thử | Số bước `N` | Ý nghĩa |
| --- | --- | ---: | --- |
| **Chỉ hiện tại** `(0,0)` | `T_s` | 1 | Chặt, dễ từ chối mã sát ranh giới. |
| **Một bước quá khứ** `(1,0)` | `T_s-1,T_s` | 2 | Chấp nhận mã vừa hết bước trên máy chủ. |
| **Một bước mỗi phía** `(1,1)` | `T_s-1,T_s,T_s+1` | 3 | Hỗ trợ trễ và lệch nhẹ theo cả hai hướng. |
| **Hai bước mỗi phía** `(2,2)` | `T_s-2,\ldots,T_s+2` | 5 | Dễ chấp nhận sai lệch lớn hơn nhưng tăng rủi ro thử đoán. |

Đây là **các chính sách để phân tích**, không phải tuyên bố tất cả dịch vụ đều mặc định chấp nhận ±1 bước. Theo RFC 6238, verifier cần cân nhắc độ trễ truyền và drift; tài liệu khuyến nghị giới hạn việc xét bước xung quanh thay vì mở rộng tùy tiện. Một triển khai thực tế có thể bất đối xứng, dùng trạng thái drift riêng hoặc có chính sách chặt hơn.

**Quy tắc thiết kế:** chỉ mở rộng cửa sổ vừa đủ đáp ứng sai số đo được và nhu cầu sử dụng. Mỗi bước bổ sung là thêm một mã ứng viên trong lần xác minh, nên cần đi kèm chống thử đoán và chống replay.

## 8. “Mã sống được bao lâu?” – phân biệt hiển thị với chấp nhận

Với chu kỳ 30 giây, ứng dụng thường hiển thị một mã trong **30 giây**. Nhưng khoảng thời gian máy chủ **có thể chấp nhận** chính mã đó phụ thuộc cửa sổ validation và trạng thái sử dụng.

Giả sử mã được sinh cho bước `k`:

- Nếu chỉ chấp nhận bước hiện tại: mã `k` được chấp nhận khi máy chủ đang ở bước `k`, tức một khoảng 30 giây.
- Nếu máy chủ chấp nhận một bước quá khứ và một bước tương lai: mã `k` *có thể* khớp khi máy chủ ở bước `k-1`, `k` hoặc `k+1`. Theo thời gian máy chủ, đó là một **khoảng gồm ba bước, tổng 90 giây**.
- Điều đó **không có nghĩa ứng dụng thường hiển thị mã trong 90 giây**: nó chỉ hiển thị khi **đồng hồ ứng dụng** đang ở bước `k`.
- Việc mã *có thể khớp theo thuật toán* cũng không đồng nghĩa nó được sử dụng nhiều lần: sau khi một mã đã được chấp nhận, verifier cần áp dụng chính sách **chống replay**.

Ví dụ với cửa sổ `[-1,0,+1]`, máy chủ có thể bắt đầu chấp nhận mã `k` trước khi đồng hồ máy chủ vào bước `k`. Mục đích là hỗ trợ thiết bị chạy nhanh; hệ quả là một mã đã bị lộ có thể có thêm cơ hội bị chuyển tiếp. Tính hữu dụng của cửa sổ phải được cân bằng với rủi ro này.

**Không đánh đồng:** `period=30s`, `thời gian mã hiển thị=30s` và `khoảng server có thể chấp nhận một mã` là ba khái niệm khác nhau.

## 9. Chống dùng lại mã: thời gian hợp lệ không có nghĩa được chấp nhận hai lần

TOTP là **mã dùng một lần**, không chỉ là mã “hết hạn nhanh”. RFC 6238 yêu cầu verifier **không được chấp nhận lần thứ hai** một OTP đã được sử dụng thành công. Nếu chỉ kiểm tra mã có khớp trong cửa sổ mà không nhớ trạng thái đã dùng, kẻ khác có thể gửi lại cùng mã trong thời gian nó còn được chấp nhận.

Ví dụ:

1. Người dùng gửi OTP của bước `k` và xác thực thành công.
2. Trong cùng cửa sổ, một yêu cầu khác chứa chính OTP đó xuất hiện.
3. Verifier cần **từ chối sử dụng lại**, kể cả khi thuật toán vẫn tính được giá trị khớp.

Cần phân biệt:

- **Mã khớp:** bằng chứng mật mã đúng với khóa và một counter trong tập ứng viên.
- **Mã được chấp nhận:** mã khớp, chưa bị sử dụng theo chính sách chống replay, chưa vượt giới hạn thử và toàn bộ điều kiện xác thực liên quan đều đạt.

### Trạng thái chống replay trong hệ thống thực

Một thiết kế verifier nên lưu dấu vết sử dụng **gắn với tài khoản/authenticator và bước thời gian đã chấp nhận**. Với các cụm máy chủ, trạng thái này phải nhất quán giữa các node. Nếu hai node cùng kiểm tra mã đúng gần như đồng thời nhưng không chia sẻ trạng thái, cả hai có thể vô tình chấp nhận cùng một OTP.

Yêu cầu quan trọng:

- **Kiểm tra và ghi nhận đã sử dụng một cách nguyên tử** để chống hai yêu cầu song song.
- Không chỉ nhớ mã trong bộ nhớ tạm của một máy chủ riêng lẻ khi dịch vụ chạy nhiều node.
- Gắn trạng thái với **đúng authenticator**; người dùng có thể có nhiều ứng dụng/thiết bị được đăng ký độc lập.
- Quyết định rõ cách xử lý khi counter được chấp nhận nằm ở **bước tương lai** (do cửa sổ cho phép) rồi đồng hồ máy chủ đi tới bước đó.
- Không xóa trạng thái đã dùng chỉ vì người dùng refresh trang hoặc gửi lại request.

Một số thiết kế quản lý **counter cuối đã chấp nhận** theo thứ tự tăng; thiết kế khác lưu các counter đã dùng trong phạm vi thời gian cần chống replay. Cách chọn phụ thuộc chính sách, nhất là khi cho phép offset và đồng hồ có thể điều chỉnh. Điều bắt buộc là **không chấp nhận lại cùng OTP đã được dùng thành công** trong thời hạn mà hệ thống còn xem nó hợp lệ.

**Chú ý:** mã có số chữ số hữu hạn nên hai counter khác nhau có thể tình cờ tạo ra cùng chuỗi số. Vì vậy verifier phải xử lý trường hợp khớp nhiều ứng viên mà không làm hỏng nguyên tắc một lần, thay vì mặc định chuỗi OTP luôn xác định duy nhất một counter.

## 10. Cửa sổ lớn hơn nghĩa là nhiều cơ hội thử đoán hơn

Giả sử OTP có `d` chữ số và việc tạo mã có phân bố đủ gần ngẫu nhiên, không có thông tin về bí mật. Có khoảng `10^d` chuỗi mã có thể xuất hiện. Nếu verifier thử `N` counter ứng viên, một phép đoán ngẫu nhiên có thể khớp bất kỳ ứng viên nào.

Để hình dung **rủi ro một lần đoán**, xác suất gần đúng trong mô hình đơn giản là:

\[
P_{\text{đoán trúng mỗi lần}} \approx \frac{N}{10^d}
\]

Ví dụ cửa sổ `[-1,0,+1]` có `N=3`:

| Số chữ số OTP | Số chuỗi khả dĩ | Xác suất xấp xỉ cho **một lần đoán** với 3 ứng viên |
| --- | ---: | ---: |
| 6 | 1.000.000 | `3/1.000.000`, khoảng `0,0003%` |
| 8 | 100.000.000 | `3/100.000.000`, khoảng `0,000003%` |

Đây là **phép ước lượng để hiểu trade-off**, không phải cam kết rằng mã luôn độc lập tuyệt đối hoặc một phiên đăng nhập chỉ cần vượt OTP. Độ mạnh thực còn phụ thuộc khóa bí mật, HMAC, cách triển khai, số lần thử, các yếu tố khác và những đường đăng nhập/khôi phục được chấp nhận.

Nếu hệ thống cho thử hàng nghìn lần không giới hạn, rủi ro tích lũy sẽ khác hẳn một yêu cầu đơn lẻ. Vì vậy:

1. **Giới hạn số lần thử thất bại** theo tài khoản và các tín hiệu phù hợp.
2. Áp dụng backoff, chặn/tạm hoãn và cảnh báo theo mức rủi ro, tránh tạo cơ chế gây khóa tài khoản hàng loạt quá dễ.
3. Không trả về thông báo tiết lộ “mã sai vì lệch đúng một bước” cho người ngoài.
4. Áp dụng chống replay kể cả khi một OTP nằm trong cửa sổ hợp lệ.
5. Xem xét thêm step-up hoặc xác thực mạnh hơn cho thao tác nhạy cảm.
6. Không kéo dài cửa sổ chỉ để giảm yêu cầu hỗ trợ, nếu nguyên nhân thực là đồng hồ hoặc enrollment sai.

**Nguyên tắc:** cửa sổ chỉ là dung sai đồng bộ thời gian, không thay thế xác thực mạnh, rate limiting và giám sát bất thường.

## 11. Đồng bộ đồng hồ và xử lý độ lệch trên thiết bị

Khi người dùng báo “mã vừa hiện nhưng bị từ chối”, nên kiểm tra từ những nguyên nhân **ít xâm lấn nhất**:

### 11.1. Đối với người dùng

- Chọn đúng tài khoản trong ứng dụng tạo mã; nhiều tài khoản có tên gần giống nhau.
- Bật chế độ tự động cập nhật **ngày giờ** và **múi giờ** khi thiết bị hỗ trợ. Điều cần đúng cho TOTP là thời điểm tuyệt đối.
- Đảm bảo thiết bị không bị thay đổi thời gian thủ công vì mục đích khác; kiểm tra lại sau khi đi du lịch, restore thiết bị hoặc chạy môi trường ảo.
- Dùng mã mới ở **đầu hoặc giữa bước**, hạn chế nhập mã khi thanh đếm ngược gần hết.
- Chỉ thử lại theo giới hạn cho phép; không gửi hàng loạt mã liên tiếp vì có thể kích hoạt bảo vệ chống thử đoán.
- Nếu vẫn lỗi, sử dụng phương thức dự phòng hoặc kênh hỗ trợ chính thức để kiểm tra **enrollment**, không tự tắt MFA.

Một số ứng dụng xác thực có tính năng đồng bộ/hiệu chỉnh thời gian; cách thực hiện khác nhau tùy sản phẩm. Không nên coi “có Internet” là bảo đảm đồng hồ chắc chắn đúng.

### 11.2. Đối với bên vận hành/verifier

- Dùng một nguồn thời gian đáng tin cậy và cơ chế đồng bộ phù hợp, ví dụ NTP được quản trị, trên các máy chủ.
- Theo dõi **clock offset**, trạng thái đồng bộ và những lần điều chỉnh giờ bất thường trên toàn bộ node.
- Đảm bảo các node xác minh dùng cùng `T0`, `X`, thuật toán, số chữ số và chính sách cửa sổ.
- Không giả định hệ thống container hoặc máy ảo tự luôn có đồng hồ chuẩn; chúng vẫn phụ thuộc host/hạ tầng thời gian.
- Theo dõi tỉ lệ thất bại TOTP theo vùng thời gian/máy chủ; một node lệch có thể khiến người dùng đăng nhập lúc được lúc không.
- Khi phát hiện đồng hồ máy chủ bị chỉnh lùi hoặc nhảy nhanh, đánh giá ảnh hưởng tới **cửa sổ, replay state và phiên**.
- Không thay đổi kích thước cửa sổ toàn hệ thống chỉ vì một thiết bị người dùng bị sai ngày giờ.

**Vận hành thực tế:** hãy kiểm tra hạ tầng thời gian của verifier trước khi đổ lỗi cho hàng nghìn thiết bị khách. Nếu chỉ một cụm/node báo lỗi, xem trạng thái đồng bộ giữa các node; nếu chỉ một người dùng báo lỗi, xem đồng hồ, đúng authenticator và tham số enrollment của người đó.

## 12. Có nên tự học độ lệch đồng hồ cho từng authenticator?

Một số hệ thống muốn tăng khả dụng bằng cách **ghi nhớ offset có giới hạn** cho thiết bị có đồng hồ thường xuyên lệch. Ví dụ verifier phát hiện một authenticator luôn tính trước máy chủ đúng một bước trong những phiên xác thực đáng tin cậy, rồi ghi nhận offset đó để kiểm tra theo policy.

Cách tiếp cận này có thể giảm yêu cầu người dùng liên tục chỉnh giờ, nhưng phải quản lý chặt:

- **Không học offset từ yêu cầu thất bại không xác thực.** Kẻ tấn công không được phép điều khiển verifier dịch cửa sổ chỉ bằng các mã đoán.
- Chỉ hiệu chỉnh sau khi có **bằng chứng xác thực phù hợp** và quy trình xác minh được thiết kế an toàn.
- Giới hạn offset tối đa, độ thay đổi mỗi lần và thời gian giữ trạng thái; sai lệch quá lớn cần điều tra hoặc tái đăng ký có xác minh.
- Gắn offset với **authenticator**, không áp cùng một giá trị mặc định cho mọi người dùng trong tổ chức.
- Phải bảo đảm quy tắc chống replay vẫn đúng khi cửa sổ trung tâm di chuyển theo offset đã lưu.
- Ghi nhận và cảnh báo những thay đổi offset bất thường; tránh biến chức năng tự hiệu chỉnh thành cơ chế chấp nhận mã quá cũ/quá sớm.

Ví dụ minh họa logic:

```text
Authenticator A có lệch được xác minh và phê duyệt: +1 bước.
Máy chủ hiện tại T_s = 5000.

Thay vì chỉ kiểm tra quanh 5000, chính sách có thể
xét quanh 5001 với phạm vi nhỏ đã định rõ.

Cần kiểm tra giới hạn offset, chống replay và
điều kiện cập nhật độ lệch trước khi chấp nhận.
```

Đây là mô hình quản lý trạng thái, **không phải cấu hình mặc định được áp dụng cho mọi dịch vụ**. Có hệ thống chọn không tự hiệu chỉnh và yêu cầu người dùng sửa thời gian; lựa chọn nào cũng phải dựa trên phân tích rủi ro và hỗ trợ vận hành.

## 13. Minh họa RFC 6238 với một bộ dữ liệu công khai

RFC 6238 cung cấp các **test vector công khai** để kiểm tra bộ tạo mã TOTP. Chúng dành cho việc học và kiểm thử, **không** phải bí mật thực của người dùng.

Ví dụ từ bộ test vector HMAC-SHA-1:

| Tham số | Giá trị |
| --- | --- |
| Bí mật thử nghiệm `K` | Chuỗi ASCII `12345678901234567890` (công khai trong RFC). |
| `T0` | `0` |
| `X` | `30` giây |
| Thời gian Unix `t` | `59` |
| Counter `T` | `floor(59/30)=1` |
| Thuật toán | HMAC-SHA-1 |
| Độ dài đầu ra | 8 chữ số |
| OTP theo RFC | **`94287082`** |

Nếu đổi `t` từ `59` sang `60`, counter chuyển từ `1` sang `2`. Mã kỳ vọng theo thuật toán sẽ thay đổi, trừ trường hợp trùng ngẫu nhiên vì đầu ra hữu hạn.

**Đừng so mã tám chữ số trong test vector với ứng dụng đang cấu hình sáu chữ số** rồi kết luận phần mềm lỗi. Số chữ số là một tham số của cả authenticator và verifier.

### Một phép tính không cần phần mềm

Giả sử máy chủ ở `t_s=89` giây và thiết bị ở `t_c=120` giây, cùng `T0=0`, `X=30`:

\[
T_s=\left\lfloor\frac{89}{30}\right\rfloor=2,\qquad
T_c=\left\lfloor\frac{120}{30}\right\rfloor=4
\]

Thiết bị **nhanh 31 giây** nhưng lệch **hai bước**. Nếu máy chủ chỉ xét `T_s-1`, `T_s` và `T_s+1`, tức `1,2,3`, mã của bước `4` nằm **ngoài cửa sổ**.

So sánh nếu thiết bị ở `119` giây: `T_c=3`, mã nằm trong cửa sổ `1,2,3` (giả sử chưa dùng và các điều kiện khác đạt).

Đây là lý do một mức sai số thời gian rất nhỏ quanh ranh giới có thể làm thay đổi kết quả của chính sách cửa sổ.

## 14. Luồng xác minh đúng về nguyên tắc

Dưới đây là **mô tả logic độc lập với ngôn ngữ**, không phải đoạn mã triển khai production.

```text
Đầu vào:
  - Danh tính tài khoản / authenticator đã đăng ký
  - OTP người dùng cung cấp
  - Bí mật K đã được bảo vệ của authenticator
  - Thuật toán, số chữ số, T0, X
  - Giới hạn thử, trạng thái chống replay, chính sách cửa sổ

Bước 1: Kiểm tra yêu cầu và giới hạn số lần thử.
Bước 2: Lấy timestamp đáng tin cậy của verifier.
Bước 3: T_s = floor((timestamp - T0) / X).
Bước 4: Lập tập counter ứng viên đã được cho phép,
        có xét offset riêng nếu chính sách hỗ trợ.
Bước 5: Tính OTP kỳ vọng cho từng counter hợp lệ.
Bước 6: Kiểm tra mã nhập với kết quả tương ứng,
        áp dụng cách so sánh an toàn phù hợp.
Bước 7: Kiểm tra counter/mã chưa được chấp nhận trước đó.
Bước 8: Ghi nhận trạng thái đã sử dụng một cách nguyên tử.
Bước 9: Chỉ sau đó chấp nhận yếu tố TOTP trong
        quy trình xác thực tài khoản.

Nếu bước bất kỳ không đạt:
  - Từ chối, áp giới hạn thử và ghi log bảo mật
    không tiết lộ mã/bí mật.
```

**Không dùng chỉ số thời gian do client tự gửi làm nguồn sự thật** để máy chủ quyết định bất kỳ mã nào cũng hợp lệ: attacker có thể tùy ý sửa timestamp phía client. Verifier phải dựa trên thời gian của chính nó và dung sai được định nghĩa.

### Trạng thái nào cần được bảo vệ?

Ngoài bí mật `K`, verifier có thể cần quản lý thông số thuật toán, thời gian đăng ký, trạng thái authenticator, counter đã chấp nhận, offset tin cậy và giới hạn số lần thử. Dữ liệu này phải được phân tách theo danh tính, bảo vệ truy cập và không ghi thừa vào log.

Cấu hình đúng thời gian **không cứu được** hệ thống nếu attacker có quyền đọc toàn bộ khóa TOTP của người dùng. Chất lượng bảo vệ bí mật và quy trình đăng ký/thu hồi là điều kiện tiên quyết.

## 15. Đăng ký TOTP: vì sao sai tham số giống lỗi đồng hồ?

Khi người dùng liên kết ứng dụng TOTP với tài khoản, dịch vụ cung cấp bí mật và các thông số theo cách mà authenticator hiểu được. Thường gặp là QR code chứa URI theo quy ước `otpauth://totp/...`. Những trường phổ biến bao gồm:

| Thành phần | Mục đích | Rủi ro cấu hình |
| --- | --- | --- |
| `secret` | Khóa bí mật dùng để tạo HMAC, thường được biểu diễn dạng Base32 cho việc nhập vào ứng dụng. | Lộ QR/secret thì người khác có thể tạo mã tương tự. |
| `issuer` và nhãn tài khoản | Giúp người dùng chọn đúng dịch vụ/tài khoản. | Nhãn trùng hoặc mơ hồ khiến nhập mã của account khác. |
| `algorithm` | HMAC-SHA-1, SHA-256 hoặc SHA-512 tùy hỗ trợ. | Hai phía dùng thuật toán khác nhau thì mã không khớp. |
| `digits` | Số chữ số, thường 6 hoặc 8. | Khác chiều dài dẫn tới từ chối dù secret đúng. |
| `period` | Chu kỳ `X` (giây), thường 30. | Ứng dụng và máy chủ dùng khác chu kỳ thì lệch liên tục. |
| `T0` | Mốc gốc tính bước nếu có hỗ trợ cấu hình. | Bất đồng mốc làm chỉ số thời gian khác nhau. |

Một số ứng dụng xác thực **không hỗ trợ đầy đủ mọi giá trị thuật toán/chu kỳ được mô tả trong URI**. Khi triển khai phải kiểm tra tương thích thực tế; không chỉ tạo QR đúng định dạng rồi mặc định tất cả điện thoại đều sinh cùng mã.

**Bảo mật enrollment:**

- Tạo bí mật có đủ entropy từ nguồn sinh ngẫu nhiên an toàn.
- Cấp bí mật qua phiên đăng ký đã được xác thực và kết nối được bảo vệ.
- Yêu cầu người dùng chứng minh ứng dụng tạo được mã đúng trước khi hoàn tất liên kết.
- Không ghi QR, URI chứa `secret`, seed TOTP, mã đang sử dụng vào ảnh chụp hướng dẫn, analytics hoặc support ticket.
- Quản lý bí mật ở phía verifier bằng cơ chế bảo vệ truy cập và mã hóa phù hợp. Vì verifier phải tính được mã kỳ vọng, **không thể chỉ lưu một hash một chiều của seed rồi mong dùng như khi kiểm tra mật khẩu**.
- Khi mất thiết bị hoặc nghi lộ seed, cần **thu hồi và cấp lại authenticator**, không chỉ đặt lại thời gian.
- Có phương thức dự phòng/khôi phục được kiểm soát để không biến sửa giờ thành một quy trình bỏ MFA yếu.

Một quy trình hỗ trợ tốt không bao giờ yêu cầu người dùng **đọc mã TOTP hoặc gửi ảnh QR bí mật** cho nhân viên để “đồng bộ đồng hồ”.

## 16. Chẩn đoán lỗi TOTP theo triệu chứng

| Hiện tượng | Giả thuyết cần kiểm tra | Cách xử lý phù hợp |
| --- | --- | --- |
| **Chỉ lỗi khi nhập sát lúc mã đổi** | Độ trễ nhập/gửi, ranh giới bước và cửa sổ quá chặt. | Kiểm tra thời điểm server xác minh; hướng dẫn nhập sớm hơn, điều chỉnh dung sai có giới hạn nếu chính sách cho phép. |
| **Mọi mã đều sai trên một thiết bị** | Đồng hồ sai, sai tài khoản, seed cũ, thuật toán/số chữ số/chu kỳ khác. | So timestamp, trạng thái enrollment và tham số; không xin người dùng gửi seed/QR. |
| **Cùng tài khoản, lúc vào được lúc không** | Đồng hồ các node verifier lệch; tải cân bằng đưa request tới node khác. | Kiểm tra đồng bộ thời gian, cấu hình và trạng thái dùng mã giữa các node. |
| **Mã vừa dùng thành công lại bị từ chối** | Cơ chế chống replay hoạt động đúng. | Đợi mã mới hoặc thực hiện quy trình xác thực mới, không vô hiệu chống replay. |
| **Thiết bị nhanh hơn khoảng một bước** | Mã tương lai nằm ngoài cửa sổ hiện tại. | Sửa đồng hồ hoặc sử dụng chính sách drift đã duyệt, không mở vô hạn. |
| **Một thiết bị mới sinh mã khác thiết bị cũ** | Không cùng seed, chu kỳ, thuật toán; bản mới chưa đăng ký thành công. | Kiểm tra quy trình thay thiết bị và trạng thái xác nhận mã lần đầu. |
| **Mã đúng trên tài khoản A nhưng sai trên B** | Mỗi tài khoản có seed riêng; người dùng chọn nhầm entry. | Kiểm tra nhãn issuer/account, không gộp seed giữa tài khoản. |
| **TOTP bị từ chối sau nhiều lần thử** | Rate limiting, khóa tạm, rủi ro đăng nhập hoặc chính sách step-up. | Theo quy trình hỗ trợ, xem log đã lọc secret; không thử liên tục. |
| **Sau reboot/khôi phục VM, nhiều user lỗi** | Thời gian máy chủ lệch hoặc đồng bộ chưa ổn định. | Kiểm tra hạ tầng thời gian và các node trước khi thay đổi enrollment. |
| **Sau khi thay MFA, mã từ máy cũ vẫn hoạt động** | Authenticator cũ chưa được thu hồi hoặc nhiều phương tiện còn đăng ký. | Rà soát danh sách authenticator và thu hồi đúng thiết bị. |
| **Có MFA nhưng bị chiếm tài khoản qua phishing** | OTP bị chuyển tiếp thời gian thực, hoặc recovery/phiên bị chiếm. | Điều tra log/phiên, thu hồi credential và xem xét phương thức chống phishing. |

**Không dựa riêng vào thông báo “invalid code”.** Cùng một thông báo có thể che nhiều trạng thái: sai OTP, hết hạn, mã đã dùng, authenticator bị thu hồi hoặc giới hạn số lần thử. Verifier nên có **log nội bộ đủ để chẩn đoán**, trong khi phản hồi cho người ngoài phải hạn chế tiết lộ thông tin giúp dò mã.

## 17. Ma trận kiểm thử thời gian và cửa sổ

Khi thiết kế hoặc đánh giá một hệ thống TOTP, tạo **tài khoản/seed thử nghiệm riêng** và mô phỏng thời gian trong môi trường được phép. Không thay đồng hồ hệ điều hành production hoặc tắt NTP của hệ thống đang phục vụ người dùng.

Giả định cho bảng: `X=30` giây, `T0=0`, cửa sổ máy chủ `[-1,0,+1]`, không có offset đã lưu. Mục tiêu là kiểm tra *chỉ số bước có nằm trong cửa sổ hay không*; còn chấp nhận thật vẫn phụ thuộc đúng mã, chưa dùng, rate limiting và tình trạng tài khoản.

| Trường hợp | Bước máy chủ `T_s` | Bước ứng dụng `T_c` | Kỳ vọng về **cửa sổ** |
| --- | ---: | ---: | --- |
| Hai bên ở giây 75 | 2 | 2 | Trong cửa sổ. |
| Server giây 59, app giây 60 | 1 | 2 | Trong cửa sổ: app đi trước một bước. |
| Server giây 60, app giây 59 | 2 | 1 | Trong cửa sổ: app đi sau một bước. |
| Server giây 89, app giây 119 | 2 | 3 | Trong cửa sổ: đi trước một bước. |
| Server giây 89, app giây 120 | 2 | 4 | Ngoài cửa sổ: đi trước hai bước. |
| Server giây 90, app giây 29 | 3 | 0 | Ngoài cửa sổ: đi sau ba bước. |
| Server giây 90, app giây 120 | 3 | 4 | Trong cửa sổ: đi trước một bước. |
| Dùng lại đúng OTP đã được chấp nhận | Bất kỳ bước còn hiệu lực | Counter đã dùng | **Phải từ chối do replay**, dù mã còn khớp. |

### Các bài kiểm tra phi thời gian bắt buộc

1. **Sai thuật toán/digits/period:** dùng credential lab có tham số không khớp; hệ thống phải từ chối, không tự đoán bí mật hay âm thầm hạ chính sách.
2. **Sai seed hoặc sai tài khoản:** cùng timestamp nhưng khóa khác phải không được coi là cùng phương tiện.
3. **Sai liên tiếp:** xác nhận giới hạn thử, ghi log và phản hồi an toàn.
4. **Gửi song song cùng OTP:** chỉ một yêu cầu hợp lệ được chấp nhận theo quy tắc chống replay, kể cả ở hai node khác nhau.
5. **Node lệch thời gian:** kiểm tra đồng bộ trước khi thêm dung sai; phát hiện node bất thường.
6. **Chỉnh giờ máy chủ lùi/tiến trong lab:** đảm bảo chống replay và cửa sổ hoạt động theo chính sách sau điều chỉnh.
7. **Thay authenticator:** xác minh seed cũ đã bị thu hồi và mã của thiết bị mới được chấp nhận sau enrollment.
8. **Mất phương tiện:** thử quy trình khôi phục bằng tài khoản lab, không bỏ yêu cầu xác minh danh tính.
9. **Đăng nhập từ trang giả:** về mặt thiết kế, OTP không chống được relay thời gian thực; tài khoản nhạy cảm cần đánh giá phương thức chống phishing thay vì cho rằng test TOTP pass là đủ.

Không suy ra một hệ thống “đạt mọi tiêu chuẩn MFA” chỉ từ việc test các dòng trong bảng; đây là ma trận học tập tập trung vào thời gian và an toàn khi xác minh mã.

## 18. Bài tập và câu hỏi tự đánh giá

### Bài A – Tính counter, không cần phần mềm

Với `T0=0`, `X=30`, tính `T` tại các thời điểm:

- `t=0`, `t=29`, `t=30`, `t=59`, `t=60`.
- `t=89`, `t=90`, `t=119`, `t=120`.

**Đáp án kiểm tra:** lần lượt là `0, 0, 1, 1, 2, 2, 3, 3, 4`. Giải thích vì sao một giây qua ranh giới có thể làm mã đổi.

### Bài B – Đánh giá ba chính sách cửa sổ

Giả sử `T_s=100`. Hãy liệt kê các counter ứng viên với ba chính sách:

- Chỉ hiện tại `(0,0)`.
- Một bước quá khứ và không có bước tương lai `(1,0)`.
- Một bước quá khứ và một bước tương lai `(1,1)`.

**Đáp án:** `{100}`; `{99,100}`; `{99,100,101}`. Nêu lợi ích và rủi ro khi mở thêm một counter; giải thích vì sao phải giới hạn thử đoán.

### Bài C – Đồng hồ nhanh nhưng mã vẫn có thể hợp lệ

Máy chủ ở giây `89`, điện thoại ở giây `119`. Sau một giây theo thời gian thực, cả hai vẫn lệch 30 giây. Hãy tính counter mới của mỗi bên và so cửa sổ `[-1,0,+1]`.

**Gợi ý:** lúc đầu `T_s=2`, `T_c=3`; sau đó `T_s=3`, `T_c=4`, vẫn lệch một bước. Nhưng thay điện thoại ở giây `120` **khi server còn ở 89** sẽ tạo lệch hai bước. Vị trí ranh giới quan trọng hơn cách nói “lệch khoảng 30 giây”.

### Bài D – Chống replay ở cụm hai máy chủ

Một OTP đúng được gửi đồng thời tới hai node. Mỗi node đều tính được mã khớp trong cửa sổ.

**Câu hỏi:** nếu trạng thái “mã đã dùng” chỉ lưu ở RAM riêng của từng node, điều gì có thể xảy ra? Hãy đề xuất nguyên tắc ghi nhận nguyên tử và chia sẻ trạng thái mà không cần viết mã.

**Gợi ý:** hai node có thể đồng thời chấp nhận cùng OTP. Cần trạng thái được chia sẻ nhất quán, gắn đúng tài khoản/authenticator và counter.

### Bài E – Phân tích lựa chọn sản phẩm

Dịch vụ A dùng TOTP sáu chữ số, cửa sổ ±2 bước và không giới hạn số lần thử. Dịch vụ B dùng TOTP sáu chữ số, cửa sổ ±1 bước, chống replay và có rate limiting hợp lý. Dịch vụ C dùng WebAuthn có user verification.

**Câu hỏi:** dịch vụ nào có rủi ro dò mã lớn nhất, dịch vụ nào có khả năng chống phishing tốt hơn, và vì sao không thể kết luận một phương thức an toàn chỉ từ chu kỳ 30 giây?

### Câu hỏi ôn tập

1. Trong TOTP, `T0`, `X`, `T` và `K` nghĩa là gì?
2. Vì sao TOTP có thể hoạt động offline?
3. Múi giờ Việt Nam khác UTC có khiến mã TOTP sai không nếu timestamp đúng?
4. Vì sao sai lệch một giây đôi khi đủ khiến hai bên tạo hai mã khác nhau?
5. Cửa sổ `[-1,0,+1]` tương ứng bao nhiêu counter ứng viên?
6. Một OTP được hiển thị 30 giây có nhất thiết chỉ được server chấp nhận đúng 30 giây không?
7. Vì sao chấp nhận mã đúng lần thứ hai là lỗi an toàn?
8. Vì sao cửa sổ rộng phải đi kèm giới hạn số lần thử?
9. Tại sao không nên tự học clock offset từ các yêu cầu xác thực thất bại?
10. TOTP có khả năng chống phishing thời gian thực tương đương WebAuthn/FIDO2 không?
11. Sai những tham số nào trong lúc đăng ký có thể tạo cảm giác “đồng hồ bị lệch”?
12. Nếu nhiều node xác minh không đồng bộ giờ hoặc replay state, người dùng có thể gặp những lỗi gì?

## 19. Tài liệu tham khảo và kết luận

Những tài liệu sau là nền tảng để đối chiếu khi xây dựng hoặc đánh giá một chính sách TOTP thực tế:

- [IETF RFC 6238 – TOTP: Time-Based One-Time Password Algorithm](https://datatracker.ietf.org/doc/html/rfc6238): công thức thời gian, time step, test vectors, độ lệch và yêu cầu an toàn khi xác minh mã.
- [IETF RFC 4226 – HOTP: An HMAC-Based One-Time Password Algorithm](https://datatracker.ietf.org/doc/html/rfc4226): HOTP, dynamic truncation, yêu cầu xác minh và chống thử đoán.
- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): khái niệm authenticator, xác thực dùng mã, bảo vệ verifier, vòng đời và mức bảo đảm.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): bảo vệ bí mật, enrollment, recovery, rate limiting và hạn chế của OTP trước phishing.

**Ghi nhớ ba quy tắc vận hành:**

1. **Đúng thời gian:** hai phía phải có cùng khóa và tham số, tính bước từ Unix timestamp phù hợp; độ lệch theo giây không suy ra trực tiếp độ lệch theo counter.
2. **Dung sai có giới hạn:** cửa sổ chấp nhận hỗ trợ mã sát ranh giới hoặc lệch đồng hồ, nhưng càng mở rộng càng tăng số ứng viên; không dùng cửa sổ lớn thay cho đồng bộ thời gian.
3. **Một lần thật sự:** chỉ chấp nhận mã khớp khi còn hợp lệ, chưa được sử dụng, không vượt giới hạn thử và mọi điều kiện khác đều đạt; chống replay phải hoạt động cả trong hệ thống nhiều máy chủ.

TOTP là phương tiện thuận tiện để tăng bảo vệ tài khoản khi được dùng trong một cơ chế xác thực phù hợp, nhưng nó **không tự chống phishing thời gian thực**. Đối với tài khoản có tác động cao, cần cân nhắc phương thức mật mã chống phishing, bảo vệ phiên và quy trình khôi phục chặt chẽ bên cạnh việc vận hành đúng đồng hồ và cửa sổ chấp nhận.
