# HOTP sử dụng HMAC, bộ đếm và thuật toán rút gọn động

**HOTP (HMAC-Based One-Time Password)** là cơ chế tạo mã xác thực dùng một lần từ **khóa bí mật được chia sẻ** và **bộ đếm sự kiện**. Thay vì gửi bí mật gốc qua mạng ở mỗi lần đăng nhập, thiết bị tạo một mã ngắn, thường gồm 6 hoặc 8 chữ số, để người dùng nhập vào dịch vụ. Dịch vụ có cùng bí mật và trạng thái bộ đếm nên có thể tự tính mã dự kiến để kiểm tra.

Ba thành phần làm nên HOTP là:

1. **HMAC:** sử dụng khóa bí mật cùng thông điệp bộ đếm để tạo giá trị xác thực bằng mật mã.
2. **Bộ đếm (counter):** mỗi lần tạo mã, phương tiện xác thực tiến sang một giá trị sự kiện mới; HOTP **không dựa vào đồng hồ**.
3. **Rút gọn động (dynamic truncation):** chọn một đoạn từ kết quả HMAC, tạo số nguyên dương 31 bit rồi lấy phần dư để nhận mã có độ dài cố định.

HOTP được chuẩn hóa trong **RFC 4226**. Bài học thuộc chương **Mã dùng một lần** của học phần bảo mật tổng quát về xác thực đa yếu tố (MFA), không phụ thuộc vào ngôn ngữ lập trình, hệ điều hành hay nhà cung cấp cụ thể.

Sau bài học, bạn có thể giải thích chính xác phép tính HOTP, tự kiểm tra một test vector công khai, mô tả cách dịch vụ xác minh mã và đồng bộ bộ đếm, đồng thời đánh giá giới hạn bảo mật của HOTP trong hệ thống MFA thực tế.

## 1. HOTP giải quyết bài toán gì?

Giả sử một người đã biết mật khẩu tài khoản nhưng dịch vụ yêu cầu thêm mã từ thiết bị đã đăng ký. Nếu chỉ có mật khẩu, người đó chưa đủ bằng chứng để hoàn tất đăng nhập theo chính sách.

Với HOTP, phương tiện xác thực và dịch vụ chia sẻ trước một bí mật `K`. Khi người dùng yêu cầu mã, thiết bị tính một giá trị từ `K` và bộ đếm `C`. Mã được hiển thị để người dùng nhập; dịch vụ tính lại mã cho bộ đếm mà nó dự kiến rồi so sánh.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Phương tiện HOTP
    participant V as Dịch vụ xác minh
    Note over A,V: Đã đăng ký bí mật K và bộ đếm khởi tạo
    U->>A: Yêu cầu tạo mã
    A->>A: HOTP(K, C); tăng bộ đếm cục bộ
    A-->>U: Mã gồm d chữ số
    U->>V: Nhập mã trong luồng đăng nhập
    V->>V: Tính HOTP cho các bộ đếm được phép
    alt Mã hợp lệ và chính sách đạt
        V->>V: Tiêu thụ bộ đếm khớp, lưu trạng thái
        V-->>U: Xác thực bước HOTP thành công
    else Sai mã hoặc vượt chính sách
        V-->>U: Từ chối, áp dụng giới hạn thử
    end
```

Điểm khác biệt quan trọng:

- Người dùng **không gửi khóa bí mật `K`** trong lần xác thực thông thường.
- Mã được tạo từ một **sự kiện/bộ đếm**, không dựa vào số giây hiện tại.
- Dịch vụ cần quản lý trạng thái bộ đếm để mã đã được dùng **không thể tiếp tục hợp lệ tại cùng vị trí bộ đếm**.
- HOTP **không tự tạo thành MFA**: một mã HOTP là một bằng chứng xác thực; việc nó đóng vai trò yếu tố thứ hai phụ thuộc vào cách đăng ký, bảo vệ phương tiện và kết hợp với yếu tố khác.

## 2. Thành phần và ký hiệu của thuật toán

| Ký hiệu | Ý nghĩa | Yêu cầu cơ bản |
| --- | --- | --- |
| `K` | Khóa bí mật dùng chung giữa phương tiện và dịch vụ | Sinh ngẫu nhiên bằng cơ chế mật mã, giữ kín ở cả hai phía |
| `C` | Giá trị bộ đếm của một lần tạo mã | Số nguyên không âm được mã hóa thành **8 byte**, thứ tự byte lớn trước (*big-endian*) |
| `HMAC-SHA-1` | Hàm xác thực thông điệp dựa trên khóa và SHA-1 | Cơ chế chuẩn của HOTP trong RFC 4226 |
| `HS` | Kết quả HMAC-SHA-1 | Dãy **20 byte** |
| `DT` | Phép rút gọn động | Tạo số nguyên không âm **31 bit** từ 4 byte được chọn |
| `Digit` | Số chữ số đầu ra | Thường là **6 hoặc 8** |
| `HOTP` | Mã đầu ra | Biểu diễn phần dư bằng đúng `Digit` chữ số, **giữ số 0 ở đầu** |

Công thức khái quát:

\[
\operatorname{HOTP}(K,C)=\operatorname{DT}(\operatorname{HMAC\!-\!SHA1}(K,C))\bmod 10^{\mathrm{Digit}}
\]

Trong công thức, `C` phải được biểu diễn thành **8 byte không dấu, big-endian** trước khi đưa vào HMAC. Đây là phần của giao thức, không phải lựa chọn trình bày tùy ý.

Ví dụ bộ đếm `C = 1` phải được mã hóa thành:

```text
00 00 00 00 00 00 00 01
```

Không được thay bằng chuỗi văn bản `"1"`, một byte `01` hoặc dạng little-endian. Các biểu diễn khác nhau sẽ tạo HMAC khác nhau dù giá trị số của bộ đếm có vẻ giống nhau.

### Một bí mật dùng chung, nhưng không phải bí mật công khai

Phương tiện xác thực cần `K` để tính mã. Dịch vụ xác minh cũng cần đủ vật liệu khóa để tự tính mã dự kiến. Vì thế hệ thống phải bảo vệ cả **khâu cấp phát bí mật**, **nơi lưu trên phương tiện** và **nơi lưu tại dịch vụ**.

RFC 4226 yêu cầu bí mật đủ mạnh; **tối thiểu 128 bit** và khuyến nghị **160 bit**. Bí mật phải được tạo bằng nguồn ngẫu nhiên mật mã, không suy ra từ username, số điện thoại hoặc mật khẩu dễ đoán.

## 3. Vì sao sử dụng HMAC thay vì phép băm đơn giản?

HMAC là một cơ chế xác thực thông điệp sử dụng **khóa bí mật** cùng một hàm băm. Cùng một thông điệp `C`, hai khóa khác nhau sẽ tạo ra kết quả khác nhau với xác suất rất cao.

Về ý tưởng:

```text
Khóa bí mật K + bộ đếm C (8 byte)
                 |
                 v
           HMAC-SHA-1
                 |
                 v
       Chuỗi kết quả HS (20 byte)
```

HMAC **không phải** chỉ là phép băm `SHA1(K || C)` do người thiết kế tự ghép hai chuỗi. Thuật toán HMAC có cấu trúc trộn khóa riêng, được định nghĩa và kiểm tra độc lập.

Trong HOTP chuẩn:

- `K` giữ bí mật và được chia sẻ trước.
- `C` không cần giữ bí mật; nó là đầu vào xác định vị trí sự kiện.
- HMAC biến cặp `(K, C)` thành kết quả khó dự đoán nếu không biết khóa.
- Bên kiểm tra có thể tái tạo kết quả vì biết cùng `K` và giá trị `C`.

### SHA-1 có làm HOTP vô dụng không?

RFC 4226 quy định **HMAC-SHA-1**. Những yếu điểm va chạm đã biết của **SHA-1 dùng như hàm băm không khóa** không tự động đồng nghĩa có thể suy ra khóa bí mật hoặc dự đoán HOTP từ HMAC-SHA-1.

Dù vậy, việc chọn hoặc duy trì thuật toán trong một hệ thống mới phải xét chính sách mật mã, tiêu chuẩn tổ chức và khả năng tương thích của thiết bị. **Không tự ý thay SHA-1 bằng SHA-256** rồi gọi kết quả là HOTP RFC 4226 tương thích: nếu hai phía không thống nhất thuật toán, mã sẽ không khớp. Các hệ thống OTP khác có thể có biến thể thuật toán, nhưng cần đặc tả và cấu hình tương ứng.

## 4. Thuật toán rút gọn động hoạt động thế nào?

HMAC-SHA-1 tạo ra **160 bit (20 byte)**, dài hơn nhiều so với mã 6 chữ số mà người dùng có thể nhập. HOTP dùng thuật toán **dynamic truncation** để chọn 4 byte từ kết quả này, tạo số 31 bit rồi chuyển thành mã thập phân.

### 4.1. Chọn vị trí bằng nibble thấp của byte cuối

Gọi kết quả HMAC là `HS[0]` đến `HS[19]`, mỗi phần tử là một byte.

Bước đầu lấy:

```text
offset = HS[19] AND 0x0F
```

`0x0F` lấy **4 bit thấp** của byte cuối. Vì giá trị offset nằm từ `0` đến `15`, thuật toán có thể lấy an toàn 4 byte liên tiếp bắt đầu từ vị trí `offset` trong vùng `HS[0]` đến `HS[18]`.

Tên **“rút gọn động”** xuất phát từ việc **vị trí bắt đầu được xác định bởi chính kết quả HMAC**, thay vì luôn lấy 4 byte đầu hoặc 4 byte cuối.

### 4.2. Ghép bốn byte thành số 31 bit

Chọn các byte:

```text
HS[offset], HS[offset+1], HS[offset+2], HS[offset+3]
```

Ghép chúng theo thứ tự big-endian. Đồng thời bỏ bit cao nhất của byte đầu để bảo đảm giá trị không âm, 31 bit:

```text
binary =
    ((HS[offset]   AND 0x7F) << 24)
  OR ((HS[offset+1] AND 0xFF) << 16)
  OR ((HS[offset+2] AND 0xFF) << 8)
  OR  (HS[offset+3] AND 0xFF)
```

Điểm quan trọng:

- `0x7F` giữ 7 bit thấp của byte đầu, loại bit dấu cao nhất.
- Ba byte tiếp theo giữ nguyên 8 bit.
- Dịch bit và phép OR ghép thành **số nguyên từ 0 đến \(2^{31}-1\)**.
- Đây là bước xác định dữ liệu, **không tự bảo đảm mã không bao giờ trùng** ở hai bộ đếm khác nhau.

### 4.3. Lấy phần dư để có đúng số chữ số

Với `Digit = 6`:

```text
otp_number = binary MOD 1000000
otp_text   = biểu diễn otp_number bằng đúng 6 chữ số
```

Nếu kết quả là `4821`, mã hiển thị phải là `004821`. Không được biến mã thành số nguyên rồi làm mất số `0` đầu khi truyền hoặc so sánh.

Với 8 chữ số, chia lấy dư cho `100000000` rồi bổ sung số `0` ở đầu nếu cần.

**Lưu ý:** phép lấy dư có thể tạo một độ lệch xác suất rất nhỏ vì \(2^{31}\) không chia hết cho \(10^{\mathrm{Digit}}\). Không nên suy ra rằng mỗi đầu ra có đúng xác suất bằng nhau tuyệt đối; khi phân tích nguy cơ đoán mã, có thể dùng xấp xỉ theo số chữ số và số ứng viên hợp lệ.

## 5. Ví dụ tính HOTP từng bước với dữ liệu kiểm thử công khai

RFC 4226 đưa ra bộ thử nghiệm với khóa:

```text
K = ASCII("12345678901234567890")
C = 0
Digit = 6
```

**Đây là khóa thử nghiệm đã công bố, không phải bí mật được phép dùng cho tài khoản thật.**

Bộ đếm `0` được mã hóa thành 8 byte:

```text
00 00 00 00 00 00 00 00
```

Kết quả HMAC-SHA-1:

```text
HS = cc93cf18508d94934c64b65d8ba7667fb7cde4b0
```

Các bước rút gọn:

1. Byte cuối là `b0` (hex); `b0 AND 0f = 0`, do đó `offset = 0`.
2. Lấy 4 byte từ vị trí 0: `cc 93 cf 18`.
3. Xóa bit cao nhất của byte đầu: `cc AND 7f = 4c`.
4. Giá trị 31 bit thu được: `4c93cf18` (hex), tức **1.284.755.224** (thập phân).
5. `1.284.755.224 MOD 1.000.000 = 755224`.
6. Mã HOTP 6 chữ số là **`755224`**.

```mermaid
flowchart TD
    A["K công khai cho test + C = 0"] --> B["HMAC-SHA-1: 20 byte"]
    B --> C["Byte cuối b0: offset = 0"]
    C --> D["Chọn cc 93 cf 18"]
    D --> E["Loại bit cao: 4c 93 cf 18"]
    E --> F["Số 31 bit: 1284755224"]
    F --> G["MOD 1000000"]
    G --> H["HOTP: 755224"]
```

Đây là một **test vector** giúp xác minh tính tương thích của cách tính. Nó không chứng minh một hệ thống triển khai đã an toàn trong đăng ký, lưu khóa, giới hạn thử, chống replay hoặc khôi phục tài khoản.

### Các mã kiểm thử tiếp theo

Với cùng khóa công khai và `Digit = 6`:

| Bộ đếm `C` | HOTP dự kiến |
| ---: | :--- |
| 0 | `755224` |
| 1 | `287082` |
| 2 | `359152` |
| 3 | `969429` |
| 4 | `338314` |
| 5 | `254676` |
| 6 | `287922` |
| 7 | `162583` |
| 8 | `399871` |
| 9 | `520489` |

Các giá trị này dùng để đối chiếu phép tính HOTP chuẩn trong môi trường học tập hoặc kiểm thử. **Không sử dụng khóa thử nghiệm cho hệ thống thật.**

## 6. Pseudocode khái niệm của bộ tạo HOTP

Để tránh phụ thuộc một ngôn ngữ lập trình, có thể mô tả thuật toán bằng pseudocode:

```text
FUNCTION HOTP(K, C, digits):
    REQUIRE C là số nguyên không âm trong miền bộ đếm 64 bit
    REQUIRE digits là số chữ số được hai phía thống nhất

    message = ENCODE_UNSIGNED_64_BIT_BIG_ENDIAN(C)
    HS = HMAC_SHA1(K, message)             # 20 byte

    offset = HS[19] AND 0x0F
    binary =
        ((HS[offset]   AND 0x7F) << 24)
      OR ((HS[offset+1] AND 0xFF) << 16)
      OR ((HS[offset+2] AND 0xFF) <<  8)
      OR  (HS[offset+3] AND 0xFF)

    number = binary MOD (10 ^ digits)
    RETURN LEFT_PAD_WITH_ZERO(number, digits)
END
```

Những lỗi có thể khiến hai phía tính khác mã:

- Dùng chuỗi chữ số của bộ đếm thay vì **8 byte big-endian**.
- Bắt đầu chỉ số mảng ở vị trí khác mà không quy đổi đúng.
- Lấy nibble **cao** thay vì nibble **thấp** của byte cuối.
- Quên xóa bit cao của byte đầu và xử lý sai số có dấu.
- Lấy 4 byte theo little-endian.
- Dùng phép làm tròn thay vì **phần dư modulo**.
- Làm rơi số `0` đầu của mã.
- Dùng khóa đã bị biến đổi sai khi nhập/giải mã định dạng cấp phát.
- Hai phía không thống nhất số chữ số hoặc thuật toán HMAC.

Đối với sản phẩm thực tế, nên sử dụng thành phần mật mã và HOTP đã được kiểm thử, kiểm tra test vector và cấu hình được hỗ trợ thay vì tự viết lại HMAC.

## 7. Bộ đếm làm cho mã có tính “dùng một lần” như thế nào?

Phương tiện HOTP có **bộ đếm cục bộ**. Bên xác minh có **bộ đếm phía dịch vụ** hoặc vị trí dự kiến tiếp theo.

Ví dụ cả hai bắt đầu tại `C = 20`:

1. Phương tiện tạo `HOTP(K,20)` rồi tiến bộ đếm cục bộ tới `21`.
2. Người dùng nhập mã cho `20`.
3. Dịch vụ chấp nhận mã tại bộ đếm `20` và lưu bộ đếm dự kiến tiếp theo là `21`.
4. Nếu có yêu cầu gửi lại **cùng mã cho cùng sự kiện `20`**, dịch vụ không còn chấp nhận vị trí đó.
5. Lần tạo mới tại bộ đếm `21` cho ra mã tiếp theo.

**Tính “một lần” được thực thi nhờ trạng thái xác minh của bộ đếm**, không phải vì một chuỗi 6 chữ số không bao giờ xuất hiện lại. Với một triệu mã 6 chữ số, **hai bộ đếm khác nhau có thể trùng cùng chuỗi số**. Dịch vụ phải quản lý vị trí bộ đếm đã tiêu thụ; không thể chỉ lưu một danh sách số OTP rồi kết luận mã giống nhau vĩnh viễn không hợp lệ.

### Mã được tạo nhưng chưa gửi

Giả sử người dùng bấm tạo mã ba lần mà không nhập:

- Thiết bị đã tiến bộ đếm ba bước.
- Dịch vụ chưa nhận được mã nào, nên trạng thái bộ đếm phía dịch vụ **không tự tăng theo**.
- Lần gửi tiếp theo có thể nằm “trước” vị trí dự kiến của dịch vụ vài bước.

Đó là nguyên nhân phải có **cơ chế đồng bộ bộ đếm có giới hạn**.

## 8. Xác minh với cửa sổ nhìn trước (*look-ahead window*)

Nếu dịch vụ chỉ tính mã tại đúng một giá trị `C_server`, việc người dùng tạo nhiều mã chưa dùng có thể làm thiết bị và máy chủ mất đồng bộ.

Một kỹ thuật thông dụng là cho phép tìm trong cửa sổ các bộ đếm kế tiếp. Giả sử:

```text
Bộ đếm dịch vụ dự kiến: C_server = 100
Số bước nhìn trước: s = 3
Những vị trí có thể kiểm tra: 100, 101, 102, 103
```

Dịch vụ tính HOTP cho các vị trí này và tìm mã khớp. Nếu mã nhập khớp `C = 102`, dịch vụ lưu **vị trí dự kiến tiếp theo là `103`**, không phải `101`.

```text
C_server = 100
  |
  +-- 100: không khớp
  +-- 101: không khớp
  +-- 102: KHỚP
  +-- 103: không cần dùng để cập nhật
              |
              v
C_server mới = 103
```

### Pseudocode phía xác minh

```text
FUNCTION VERIFY_HOTP(account, submitted_code):
    LOAD K, expected_counter, policy_for_account

    REQUIRE submitted_code đúng định dạng và số chữ số
    ENFORCE giới hạn thử, khóa/tạm dừng và chính sách rủi ro

    FOR candidate IN expected_counter ... expected_counter + s:
        expected_code = HOTP(K, candidate, digits)
        IF SAFE_COMPARE(submitted_code, expected_code):
            ATOMICALLY:
                RECHECK trạng thái account và expected_counter
                CONSUME candidate, không cho dùng lại
                SET expected_counter = candidate + 1
            RETURN ACCEPT

    RECORD thất bại theo chính sách, không tiết lộ K hoặc vị trí counter
    RETURN REJECT
END
```

Đây là **mô hình logic**, không phải mã sản phẩm đã xử lý đầy đủ cạnh tranh đồng thời. Trong triển khai thật, việc cập nhật trạng thái phải chống được hai yêu cầu cùng lúc cùng dùng một mã. Nếu cả hai cùng thấy bộ đếm cũ rồi đều thành công, yêu cầu chống replay đã bị phá vỡ.

**Vì sao cửa sổ càng lớn càng rủi ro?** Nếu dịch vụ chấp nhận `s+1` mã tiềm năng cùng lúc, một lần đoán ngẫu nhiên có nhiều cơ hội khớp hơn so với chỉ một mã. Với mã 6 chữ số và 11 vị trí được kiểm tra, xác suất khớp tình cờ trong một lần thử xấp xỉ tối đa `11 / 1.000.000`, bỏ qua một số chi tiết về phân bố và mã trùng.

Do đó, cần chọn cửa sổ theo trải nghiệm sử dụng thật, **không tăng vô hạn chỉ để không bao giờ phải hỗ trợ đồng bộ lại**.

### Hai điểm an toàn bắt buộc

**Chống replay:** sau khi chấp nhận tại một vị trí, những vị trí đã đi qua phải không còn dùng được trong ngữ cảnh đó. Việc tăng bộ đếm chỉ ở bộ nhớ tạm mà không lưu bền vững có thể khiến mã cũ hợp lệ trở lại sau restart/rollback.

**Tính nguyên tử:** cập nhật bộ đếm và quyết định tiêu thụ mã phải có cơ chế đồng bộ để không có hai phiên đăng nhập song song cùng chấp nhận một giá trị `C`.

## 9. Mất đồng bộ và khôi phục bộ đếm

HOTP có thể mất đồng bộ khi:

- Người dùng bấm nút tạo mã nhiều lần nhưng không nhập.
- Ứng dụng tạo mã mới khi người dùng làm mới giao diện hoặc thử lại.
- Phương tiện và dịch vụ bị phục hồi từ bản sao lưu có trạng thái khác nhau.
- Một hệ thống lưu trạng thái không bền vững hoặc nhân bản dữ liệu sai.
- Nhiều bản sao phương tiện cùng sử dụng một `K` nhưng mỗi bản có bộ đếm riêng.

### 9.1. Phục hồi khi lệch ít

Nếu lệch trong cửa sổ cho phép, dịch vụ tìm được mã ở vị trí mới hơn và tiến bộ đếm đến vị trí đó. Người dùng không cần thao tác đặc biệt.

### 9.2. Phục hồi khi lệch nhiều

Khi vượt cửa sổ, dịch vụ có thể yêu cầu quy trình **resynchronization** riêng, ví dụ hai mã HOTP liên tiếp từ cùng phương tiện, theo chính sách xác minh và giới hạn thử.

Lý do: hai mã kế tiếp giúp tăng bằng chứng rằng người dùng thật sự kiểm soát phương tiện đang tạo một chuỗi theo bộ đếm. Tuy nhiên:

- Dịch vụ không nên quét một khoảng counter cực lớn chỉ dựa vào **một mã 6 chữ số**.
- Các mã phải được kiểm tra là **liên tiếp đúng thứ tự**, không chỉ là hai số bất kỳ.
- Quy trình vẫn cần giới hạn thử và chống lạm dụng.
- Nếu không còn phương tiện, đây không phải bài toán đồng bộ nữa mà là **khôi phục tài khoản/phương tiện**.
- Không xóa sạch bộ đếm phía dịch vụ rồi đặt về `0` với **cùng khóa `K`** để “sửa nhanh”: việc đó có thể làm sống lại các mã ở vị trí cũ.

Một lựa chọn quản trị rõ ràng khi không tin trạng thái cũ là **thu hồi credential hiện có và cấp khóa `K` mới**, sau khi xác minh đúng chủ tài khoản theo quy trình thích hợp.

## 10. Các biện pháp phòng thủ cần có ngoài thuật toán

HOTP mạnh hay yếu trong sử dụng thực tế không chỉ phụ thuộc vào HMAC.

| Nguy cơ | Biện pháp kiểm soát |
| --- | --- |
| Đoán mã 6 chữ số | **Giới hạn số lần thử**, kiểm soát tốc độ, giám sát bất thường |
| Tìm trong quá nhiều vị trí bộ đếm | Giới hạn cửa sổ `s` và tách quy trình đồng bộ lại |
| Phát lại OTP đã chấp nhận | Lưu bộ đếm tiếp theo, tiêu thụ mã **nguyên tử và bền vững** |
| Lộ khóa `K` | Bí mật sinh ngẫu nhiên mạnh, lưu và cấp phát an toàn, thu hồi/thay khóa |
| Lộ khóa qua QR hoặc URI cấp phát | Bảo vệ màn hình, kênh cấp phát, log, clipboard, bản sao lưu |
| Hai thiết bị dùng cùng `K`/counter | Mỗi authenticator nên có bí mật và bộ đếm riêng |
| Phishing mã OTP | Giáo dục rủi ro, giám sát phiên; ưu tiên phương thức chống phishing cho nhu cầu nhạy cảm |
| Chiếm phiên sau khi nhập OTP | Bảo vệ session/token, phát hiện và thu hồi phiên |
| Thêm phương tiện trái phép | Xác thực lại, kiểm chứng đăng ký, thông báo và audit |
| Lộ dữ liệu qua log | Không lưu `K`, OTP đang còn hiệu lực hoặc URI cấp phát chứa secret |
| Reset trạng thái từ backup | Đồng bộ trạng thái bền vững, đánh giá replay khi rollback, quy trình cấp lại khóa |
| Helpdesk bỏ MFA quá dễ | Quy trình recovery xác minh đúng chủ tài khoản, phê duyệt và audit |

### 10.1. Vì sao giới hạn thử quan trọng?

Mã 6 chữ số có khoảng **một triệu khả năng**. Nếu một dịch vụ cho phép thử không giới hạn, đối thủ có thể khai thác không gian mã nhỏ dù không biết khóa HMAC.

Một đánh giá rủi ro phải xét **cùng lúc**:

- Độ dài mã.
- Cửa sổ counter được chấp nhận.
- Số lần đoán bị cho phép trong một khoảng thời gian.
- Khả năng thử trên nhiều tài khoản, phiên hoặc kênh khác nhau.
- Cách hệ thống phản hồi sau các lần sai (giới hạn, tạm khóa, yêu cầu xác minh khác).
- Ảnh hưởng tới người dùng hợp lệ khi bị kẻ khác cố tình gây khóa tài khoản.

Chỉ tăng mã lên 8 chữ số mà không kiểm soát việc thử cũng không phải thiết kế an toàn hoàn chỉnh.

### 10.2. Khi so sánh mã, phải bảo vệ cả định dạng và thời gian

Nên xem OTP là **chuỗi có độ dài xác định**, không phải số nguyên tùy ý. Dịch vụ cần từ chối chuỗi sai định dạng và không chấp nhận các dạng biểu diễn khác nhau một cách bất ngờ.

Trong triển khai thực tế, có thể dùng cơ chế so sánh có thời gian thực thi ổn định để tránh lộ thông tin qua so sánh từng ký tự; đồng thời không tiết lộ **khóa, vị trí counter hoặc ứng viên nào khớp** trong thông báo lỗi. Tuy nhiên, phòng thủ quan trọng nhất trước thử mã tự động vẫn là **giới hạn thử và kiểm soát trạng thái hợp lệ**.

## 11. Vòng đời khóa `K` và đăng ký authenticator

Tạo mã đúng nhưng cấp phát khóa sai có thể làm hệ thống mất an toàn ngay từ ban đầu.

### 11.1. Đăng ký lần đầu

Một quy trình cấp phát điển hình:

1. Hệ thống xác định tài khoản được phép đăng ký authenticator.
2. Sinh `K` ngẫu nhiên mạnh, thiết lập giá trị bộ đếm khởi tạo.
3. Chuyển thông tin cấp phát qua kênh được bảo vệ tới **đúng phương tiện của đúng chủ tài khoản**.
4. Người dùng xác minh việc đăng ký bằng một mã thử theo chính sách; hệ thống xác nhận cùng `K` và trạng thái counter.
5. Kích hoạt credential và ghi audit về việc đăng ký, không ghi khóa rõ.
6. Hướng dẫn sử dụng và quy trình dự phòng khi mất phương tiện.

Một số hệ sinh thái biểu diễn `K` ở dạng Base32 trong URI hoặc mã QR để ứng dụng có thể nhận cấu hình. **Base32 chỉ là mã hóa biểu diễn, không phải mã hóa bí mật**. Ai đọc được dữ liệu cấp phát có thể có đủ thông tin để tạo cùng dãy HOTP.

Vì vậy không đăng QR chứa khóa thật vào tài liệu, ticket hỗ trợ, ảnh chụp màn hình, log, công cụ phân tích hay bản sao lưu không được kiểm soát.

### 11.2. Mỗi phương tiện nên có trạng thái riêng

Nếu một người đăng ký hai thiết bị, nên cấp **`K` riêng và counter riêng** cho mỗi thiết bị thay vì sao chép cùng bí mật và kỳ vọng bộ đếm luôn đồng bộ.

Việc sử dụng cùng `K` trên nhiều thiết bị có thể dẫn đến:

- Hai thiết bị hiển thị cùng mã tại cùng counter.
- Bộ đếm tiến khác nhau, gây lỗi xác minh khó giải thích.
- Không thể thu hồi một thiết bị độc lập mà không ảnh hưởng thiết bị còn lại.
- Khó biết credential nào đã được dùng khi điều tra.

Hệ thống nên có danh sách authenticator gắn với tài khoản và khả năng **thu hồi từng credential** theo chính sách.

### 11.3. Khi nào cần thay khóa?

Khi thiết bị bị mất hoặc bị chiếm, khóa cấp phát bị rò rỉ, dữ liệu provisioning bị lộ, có bằng chứng một credential được sao chép hoặc không thể xác định trạng thái bộ đếm đáng tin, cần đánh giá **thu hồi và cấp lại**.

Thay mật khẩu đăng nhập **không tự thay `K` HOTP**. Nếu kẻ khác có `K`, họ có thể tạo mã tương ứng trong tương lai cho đến khi credential bị thu hồi hoặc được thay.

## 12. HOTP và TOTP: cùng họ OTP nhưng nguồn biến động khác nhau

| Tiêu chí | HOTP | TOTP |
| --- | --- | --- |
| Tham số biến đổi | Bộ đếm sự kiện `C` | Bộ đếm bước thời gian được suy ra từ đồng hồ |
| Khi tạo mã mới | Theo hành động hoặc sự kiện tăng counter | Theo thời gian, thường mỗi khoảng xác định |
| Cần đồng hồ đồng bộ | Không | Có, cần kiểm soát sai lệch thời gian |
| Cần quản lý đồng bộ | Counter giữa phương tiện và dịch vụ | Thời gian/bước thời gian giữa hai phía |
| Rủi ro đặc thù | Bấm tạo nhiều mã gây lệch counter | Đồng hồ lệch, mã hết hạn theo thời gian |
| Chống dùng lại | Tiêu thụ và tiến counter phía dịch vụ | Cần chính sách không chấp nhận dùng lại OTP trong bước thời gian đã tiêu thụ |
| Phishing | Mã có thể bị lừa nhập/chuyển tiếp | Mã cũng có thể bị lừa nhập/chuyển tiếp |

**TOTP (RFC 6238)** kế thừa ý tưởng OTP từ HMAC và phép rút gọn, nhưng dùng **giá trị theo bước thời gian** làm đầu vào thay vì bộ đếm sự kiện tăng theo thao tác. Không nên mô tả HOTP là “mã hết hạn sau 30 giây”: đó là hình dung thường gặp của TOTP, **không phải quy tắc tự nhiên của HOTP**.

Một mã HOTP được tạo ra và chưa được sử dụng có thể vẫn được chấp nhận khi dịch vụ còn cho phép vị trí counter của nó, tùy chính sách và trạng thái. Có thể có giới hạn phiên hoặc thời hạn yêu cầu ở lớp ứng dụng, nhưng đó là kiểm soát **bổ sung**, không phải vì HOTP tự mang đồng hồ.

## 13. HOTP có chống phishing không?

**Không nên coi HOTP là phương thức chống phishing theo nghĩa ràng buộc với tên miền.** HOTP không đưa origin/tên dịch vụ vào phép tính chuẩn theo cách một phương thức khóa công khai có thể làm.

Một trang giả có thể yêu cầu người dùng nhập mã HOTP vừa tạo và tìm cách **chuyển tiếp mã còn hợp lệ** tới dịch vụ thật. Nếu kẻ tấn công hoàn tất bước xác minh trước người dùng và dịch vụ không có kiểm soát bổ sung, một lần đăng nhập trái phép có thể xảy ra.

Các rủi ro vẫn tồn tại dù HMAC không bị phá:

- Người dùng bị lừa đọc và nhập mã lên trang giả.
- Malware đọc mã trên màn hình hoặc can thiệp luồng sử dụng.
- Quy trình recovery cho phép xóa HOTP bằng kênh yếu.
- Kẻ tấn công chiếm session/token sau khi người dùng đã hoàn tất HOTP.
- Dịch vụ xác thực mạnh nhưng **phân quyền sai**, để lộ tài nguyên ngoài phạm vi.

Với tài khoản quản trị hoặc giao dịch rủi ro cao, nên cân nhắc **phương thức xác thực mật mã chống phishing như FIDO2/WebAuthn**, phù hợp chính sách và khả năng hỗ trợ người dùng. HOTP vẫn có giá trị ở những môi trường cần token theo sự kiện hoặc khả năng hoạt động ngoại tuyến, miễn các giới hạn được hiểu rõ.

## 14. Kịch bản vận hành và cách xử lý sự cố

### Kịch bản A — Người dùng bấm token quá nhiều lần

**Triệu chứng:** mã đúng theo màn hình token nhưng dịch vụ liên tục từ chối.

**Nguyên nhân có thể:** bộ đếm phương tiện đã tiến quá cửa sổ kiểm tra phía dịch vụ.

**Hướng xử lý:** xác nhận tài khoản và phương tiện đúng, kiểm tra chính sách giới hạn thử, dùng quy trình đồng bộ lại được bảo vệ nếu có. Không mở rộng cửa sổ vô hạn và không reset về counter cũ với cùng khóa.

### Kịch bản B — Mã đã dùng được chấp nhận lần nữa

**Triệu chứng:** hai yêu cầu gần nhau cùng được chấp nhận cho một vị trí counter.

**Nguyên nhân có thể:** trạng thái không được tiêu thụ nguyên tử, dữ liệu chưa lưu bền vững, hoặc nhiều phiên xử lý kiểm tra cùng counter cũ.

**Hướng xử lý:** kiểm tra cơ chế đồng bộ cập nhật trạng thái và lưu bền vững, audit việc chấp nhận, đánh giá rủi ro replay và cách khôi phục trạng thái. Không chỉ sửa giao diện để ẩn nút xác nhận.

### Kịch bản C — Mã luôn sai ngay sau đăng ký

**Nguyên nhân có thể:** khóa `K` khác nhau, mã hóa/giải mã secret sai, counter khởi tạo khác nhau, số chữ số hoặc thuật toán không thống nhất.

**Hướng xử lý:** đối chiếu **test vector công khai và metadata không nhạy cảm** trước, rồi xác minh quy trình provisioning qua kênh an toàn. Không yêu cầu người dùng gửi ảnh QR chứa bí mật thật vào kênh hỗ trợ công khai.

### Kịch bản D — Người dùng mất phương tiện

Đây là bài toán **thu hồi và khôi phục tài khoản**, không đơn thuần là “đồng bộ lại counter”. Cần xác minh chủ tài khoản theo quy trình tương xứng, thu hồi credential mất, cấp phương tiện mới và xem xét các phiên đang mở.

### Kịch bản E — Mã HOTP đúng nhưng tài khoản vẫn bị từ chối

Một bằng chứng HOTP đúng chưa bảo đảm **mọi điều kiện xác thực và phân quyền** đã thỏa mãn. Tài khoản có thể bị khóa, phiên đăng nhập không hợp lệ, giao dịch yêu cầu xác thực bổ sung hoặc người dùng không có quyền. Phải chẩn đoán rõ **xác minh OTP**, **chính sách đăng nhập** và **quyết định phân quyền**, thay vì gộp mọi lỗi thành “HOTP sai”.

## 15. Bài thực hành tư duy và test vector

Các hoạt động dưới đây dùng **dữ liệu kiểm thử công khai**, không yêu cầu cung cấp mã OTP hoặc bí mật của tài khoản thật.

### Bài 1 — Giải thích một phép tính

Với khóa test `"12345678901234567890"`, counter `0` và 6 chữ số, hãy mô tả từng bước từ biểu diễn 8 byte, HMAC, offset, rút gọn 31 bit tới mã `755224`. Nêu rõ vì sao `offset` bằng 0.

### Bài 2 — Kiểm tra tính tương thích

Đối chiếu các mã của `C=0` đến `C=9` ở mục 5. Nếu một hệ thống cho ra mã khác, liệt kê thứ tự kiểm tra: biểu diễn counter, khóa, HMAC, dynamic truncation, modulo, cách hiển thị số 0 đầu và số chữ số.

### Bài 3 — Mô hình đồng bộ

Dịch vụ dự kiến `C_server=50` và cho phép nhìn trước 5 bước. Phương tiện đã tạo hai mã chưa gửi, sau đó người dùng nhập mã ở counter `52`. Hãy cho biết cửa sổ kiểm tra và counter phải lưu sau khi chấp nhận. **Đáp án tự kiểm:** kiểm tra từ 50 tới 55; nếu mã khớp 52 thì counter tiếp theo là **53**.

### Bài 4 — Chống replay

Giả sử hai yêu cầu gần như đồng thời mang cùng mã HOTP tại counter 200. Mô tả vì sao hai yêu cầu cùng được chấp nhận là một lỗi, và trạng thái cần được cập nhật nguyên tử ở đâu.

### Bài 5 — Đánh giá cửa sổ lớn

Một dịch vụ dùng mã 6 chữ số và cửa sổ 100 vị trí nhưng không giới hạn thử. Hãy giải thích rủi ro xác suất đoán đúng tăng, vì sao không thể chỉ dựa vào HMAC để bảo vệ và biện pháp vận hành cần ưu tiên.

### Bài 6 — Tách hai phương tiện

Một người có token phần cứng và ứng dụng HOTP trên điện thoại. Đề xuất cách quản lý khóa, counter và thu hồi từng phương tiện để mất điện thoại không buộc phải vô hiệu hóa token phần cứng.

### Bài 7 — Phân biệt HOTP/TOTP

Phân loại các tình huống “bấm nút để hiện mã mới”, “mã tự đổi theo mỗi bước thời gian”, “token bị lệch sau nhiều lần bấm”, “thiết bị lệch đồng hồ”. Giải thích cơ chế liên quan thay vì chỉ nêu tên sản phẩm.

### Bài 8 — Threat model ngắn

Với một hệ thống dùng mật khẩu + HOTP, xác định tài sản và điểm tấn công tại: cấp khóa bằng QR, nhập mã trên trang giả, thử mã tự động, mất thiết bị, đặt lại MFA qua helpdesk và đánh cắp session. Đề xuất một kiểm soát chính cho mỗi điểm.

### Câu hỏi tự đánh giá

1. HOTP khác TOTP ở tham số biến đổi nào?
2. Vì sao `C` được biểu diễn thành 8 byte big-endian thay vì chuỗi thập phân?
3. HMAC khác một phép băm ghép chuỗi tùy ý thế nào?
4. HMAC-SHA-1 trong RFC 4226 trả bao nhiêu byte?
5. Vì sao offset trong dynamic truncation nằm từ 0 đến 15?
6. Phép `AND 0x7F` ở byte đầu nhằm mục đích gì?
7. Vì sao phải bổ sung số `0` đầu của mã?
8. Khi chấp nhận mã tại counter 103, bộ đếm dự kiến tiếp theo là bao nhiêu?
9. Hai mã ở hai counter khác nhau có thể trùng chuỗi 6 chữ số không?
10. Vì sao cần kiểm tra và cập nhật counter một cách nguyên tử?
11. Mở rộng look-ahead window làm tăng rủi ro gì?
12. Vì sao không nên đặt lại counter về 0 với cùng khóa sau khi đã sử dụng?
13. Khóa bí mật bị lộ có được khắc phục chỉ bằng đổi mật khẩu tài khoản không?
14. HOTP có tự bảo vệ khỏi trang phishing chuyển tiếp mã không?
15. Tại sao mã HOTP đúng không đồng nghĩa người dùng có quyền truy cập mọi tài nguyên?

## 16. Checklist thiết kế và đánh giá HOTP

- [ ] Khóa `K` được sinh ngẫu nhiên mạnh và bảo vệ ở cả phương tiện lẫn dịch vụ.
- [ ] Mỗi authenticator có `K` và counter riêng để quản lý, đồng bộ và thu hồi.
- [ ] Thông điệp `C` được mã hóa **8 byte big-endian** và cùng thuật toán HMAC ở hai phía.
- [ ] Phép rút gọn dùng **nibble thấp của byte cuối**, ghép bốn byte, bỏ bit cao và lấy modulo đúng.
- [ ] Mã đầu ra được xử lý như **chuỗi đủ số chữ số**, không mất số 0 đầu.
- [ ] Test vector công khai của RFC 4226 được kiểm tra trước khi tích hợp.
- [ ] Dịch vụ chỉ chấp nhận các counter trong **cửa sổ giới hạn** và có cơ chế resynchronization riêng.
- [ ] Mã đã được chấp nhận không được dùng lại tại cùng counter; cập nhật trạng thái **nguyên tử và bền vững**.
- [ ] Có giới hạn thử, giám sát tấn công đoán mã và xử lý khóa/tạm dừng phù hợp.
- [ ] Quy trình cấp phát `K`, đăng ký, thay phương tiện, mất thiết bị và recovery được bảo vệ.
- [ ] Log, hỗ trợ và artifact không làm lộ `K`, mã còn hiệu lực hoặc dữ liệu cấp phát.
- [ ] Session/token và phân quyền tiếp tục được bảo vệ sau khi bước HOTP thành công.
- [ ] Người dùng được hiểu rằng **HOTP có thể bị phishing** và có đường báo cáo sự cố đáng tin cậy.

## 17. Ghi nhớ

- **HOTP = HMAC với khóa bí mật và bộ đếm, sau đó rút gọn động và lấy modulo** để tạo mã ngắn có số chữ số cố định.
- **HMAC-SHA-1** trong RFC 4226 tạo 20 byte; **dynamic truncation** lấy offset từ 4 bit thấp của byte cuối, ghép 4 byte thành số không âm 31 bit.
- **Counter là trạng thái bảo mật.** Đăng nhập thành công phải tiêu thụ counter phù hợp và chuyển tới vị trí tiếp theo; trạng thái phải được lưu chắc chắn, chống dùng lại và chống yêu cầu đồng thời.
- **Look-ahead** giúp xử lý khi người dùng tạo vài mã chưa nhập nhưng phải giới hạn vì mở rộng số mã được chấp nhận làm tăng cơ hội đoán.
- **Không cần đồng bộ đồng hồ**, nhưng phải kiểm soát đồng bộ counter; lệch quá xa cần resynchronization hoặc cấp lại phương tiện an toàn.
- **Giữ kín khóa `K` từ lúc cấp phát đến khi thu hồi**; QR/URI chứa secret là dữ liệu nhạy cảm, không phải ảnh hướng dẫn vô hại.
- **HOTP không tự chống phishing và không tự tạo MFA.** Tính an toàn phụ thuộc yếu tố kết hợp, giới hạn thử, quản lý phương tiện, bảo vệ phiên và phân quyền.
