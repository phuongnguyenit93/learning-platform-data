# Quản lý định dạng password hash

Định dạng password hash quy định cách lưu thuật toán, phiên bản, tham số chi phí, salt và kết quả băm để ứng dụng có thể xác minh mật khẩu về sau. Một định dạng được quản lý tốt giúp hệ thống nhận biết hash được tạo bằng cấu hình nào, hỗ trợ nhiều thế hệ thuật toán trong thời gian chuyển đổi và nâng cấp hash khi người dùng đăng nhập.

Nếu chỉ lưu một chuỗi digest mà không có metadata, ứng dụng có thể không biết cách xác minh nó sau khi thư viện hoặc chính sách thay đổi. Nếu lưu metadata rời rạc nhưng không có quy ước phiên bản và kiểm tra dữ liệu, các thành phần khác nhau có thể diễn giải cùng một bản ghi theo cách khác nhau. Vì vậy, cần xem định dạng hash là một phần của giao diện dữ liệu lâu dài giữa ứng dụng, thư viện KDF và kho credential.

## 1. Định dạng hash cần chứa thông tin gì?

Một bản ghi password hash thường cần đủ thông tin để xác minh mật khẩu mà không phải lưu mật khẩu rõ:

- **Định danh thuật toán:** Argon2id, bcrypt, scrypt hoặc PBKDF2 cùng biến thể cụ thể.
- **Phiên bản thuật toán/định dạng:** cho biết cách diễn giải và xác minh dữ liệu.
- **Tham số chi phí:** memory cost, time cost, parallelism, work factor, số vòng lặp và PRF tùy thuật toán.
- **Salt:** giá trị ngẫu nhiên riêng cho bản ghi mật khẩu.
- **Digest:** đầu ra của hàm băm mật khẩu.
- **Metadata mở rộng khi cần:** phiên bản pepper hoặc mã chính sách, nếu được thiết kế và lưu an toàn.

Định dạng tự mô tả thường đóng gói thuật toán, tham số, salt và digest trong cùng một chuỗi. Khi đăng nhập, thư viện đọc metadata đó để xác minh. Cách này giúp mỗi bản ghi giữ được cấu hình tại thời điểm nó được tạo, ngay cả khi cấu hình mặc định của ứng dụng đã thay đổi.

Ví dụ minh họa cấu trúc PHC string của Argon2id:

```text
$argon2id$v=19$m=65536,t=3,p=4$<salt-base64>$<digest-base64>
```

Trong ví dụ, `argon2id` là định danh thuật toán, `v=19` là phiên bản Argon2 được mã hóa, `m` là memory cost tính theo KiB, `t` là số vòng lặp và `p` là parallelism. Hai trường cuối lần lượt chứa salt và digest đã mã hóa. Các giá trị tham số ở đây chỉ minh họa cú pháp; cấu hình thực tế phải được benchmark và phê duyệt theo phần cứng, tải và chính sách của hệ thống.

Định dạng tự mô tả không tự làm cho hash an toàn. Nó chỉ mô tả cách xác minh. Độ an toàn vẫn phụ thuộc thuật toán, tham số, cách tạo salt, quản lý pepper nếu có và bảo vệ kho dữ liệu.

## 2. Các định dạng thường gặp

Mỗi thuật toán có quy ước lưu trữ và khả năng tương thích khác nhau. Không nên giả định mọi thư viện đều dùng cùng một chuỗi định dạng cho cùng một thuật toán.

| Thuật toán | Dạng lưu thường gặp | Metadata quan trọng |
|---|---|---|
| Argon2id | PHC string, thường bắt đầu bằng `$argon2id$` | Phiên bản Argon2, memory cost, time cost, parallelism, salt và digest |
| bcrypt | Modular Crypt Format, thường bắt đầu bằng `$2b$` hoặc prefix tương thích khác | Prefix/phiên bản, cost factor, salt và digest được mã hóa trong chuỗi |
| scrypt | PHC string hoặc định dạng do thư viện quy định | `N`, `r`, `p`, salt và digest; một số dạng biểu diễn `N` dưới dạng log2 |
| PBKDF2 | Định dạng phụ thuộc thư viện hoặc ứng dụng | PRF/hash function, iteration count, salt, độ dài digest và phiên bản bao ngoài nếu có |

Argon2id có định dạng PHC phổ biến, trong đó tham số và salt được lưu cùng digest. bcrypt dùng cấu trúc Modular Crypt Format; cost factor được mã hóa trong chuỗi và cần được thư viện hỗ trợ diễn giải đúng. scrypt và PBKDF2 có nhiều cách biểu diễn giữa các thư viện, vì vậy hệ thống cần chốt một định dạng chuẩn nội bộ hoặc dùng định dạng được thư viện hỗ trợ rõ ràng.

Với PBKDF2, chỉ ghi “PBKDF2” là chưa đủ. Cần biết PRF được dùng, chẳng hạn HMAC-SHA-256, số vòng lặp, độ dài đầu ra và cách mã hóa salt/digest. Tương tự, với scrypt cần lưu đủ `N`, `r`, `p` và giới hạn bộ nhớ liên quan. Nếu thiếu một trong các tham số này, ứng dụng có thể không tái tạo được phép xác minh ban đầu.

Không tự tạo một chuỗi gần giống PHC hoặc Modular Crypt Format rồi cho rằng nó tương thích. Dùng API encode/verify của thư viện đã chọn, ghi lại phiên bản thư viện và kiểm thử chuỗi được tạo có thể được đọc lại sau khi nâng cấp dependency.

## 3. Chọn cách lưu trong cơ sở dữ liệu

Có hai cách tổ chức phổ biến. Chọn một cách làm nguồn dữ liệu chính và tránh lưu cùng một thông tin ở nhiều nơi mà không có quy tắc đồng bộ.

### Lưu chuỗi tự mô tả trong một trường

Ví dụ schema đơn giản:

```sql
CREATE TABLE user_credentials (
    user_id BIGINT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
```

`password_hash` chứa toàn bộ chuỗi tự mô tả do thư viện tạo ra. Cách này giảm nguy cơ ứng dụng quên lưu một tham số và thường thuận tiện khi dùng API verify/needs-rehash của thư viện. Dùng kiểu `TEXT` hoặc giới hạn có đủ dung lượng cho mọi định dạng đang hỗ trợ và dự kiến chuyển đổi; tránh cột có độ dài cố định quá ngắn làm cắt mất chuỗi.

### Lưu metadata ở các trường riêng

Một số hệ thống cần truy vấn hoặc thống kê theo thuật toán và phiên bản. Có thể lưu cấu trúc riêng:

```sql
CREATE TABLE user_credentials (
    user_id BIGINT PRIMARY KEY,
    hash_format_version SMALLINT NOT NULL,
    algorithm_id VARCHAR(32) NOT NULL,
    algorithm_version VARCHAR(16),
    parameters JSON NOT NULL,
    salt VARBINARY(64) NOT NULL,
    digest VARBINARY(128) NOT NULL,
    pepper_key_version VARCHAR(64),
    updated_at TIMESTAMP NOT NULL
);
```

Schema trên chỉ minh họa các thành phần. Kiểu dữ liệu và độ dài phải theo giới hạn của thư viện, định dạng mã hóa và nền tảng cơ sở dữ liệu. Nếu lưu metadata riêng, cần có parser/serializer duy nhất, schema version rõ ràng và kiểm tra tính nhất quán giữa `algorithm_id`, tham số, salt và digest.

Không lưu cả chuỗi PHC đầy đủ lẫn một bộ metadata riêng có thể mâu thuẫn mà không quy định trường nào là nguồn sự thật. Nếu cần metadata rời để phục vụ truy vấn, hãy xác định rõ nó là bản sao được tạo từ chuỗi chuẩn, có kiểm tra đối chiếu và được cập nhật trong cùng transaction.

### Tránh cắt cụt và biến đổi dữ liệu

Hash được mã hóa thường chứa ký tự `$`, chữ số, chữ cái và ký tự trong bảng mã riêng. Cần kiểm tra kiểu cột, encoding, ORM, API serialization và migration để bảo đảm chuỗi được lưu nguyên vẹn. Không dùng collation không phân biệt hoa/thường nếu nó có thể làm thay đổi phép so sánh hoặc tra cứu định danh định dạng. Không áp dụng trim, URL decode hoặc escape nhiều lần lên chuỗi hash.

## 4. Đọc và xác minh định dạng một cách an toàn

Khi đăng nhập, ứng dụng lấy bản ghi hash và chuyển cho parser/verify API phù hợp. Không nên tự viết parser thuật toán bằng các thao tác tách chuỗi tùy tiện nếu thư viện đã cung cấp parser chính thức.

Luồng xử lý khái quát:

```text
Nhận mật khẩu người dùng
        |
        v
Lấy bản ghi password hash
        |
        v
Kiểm tra định dạng và phiên bản được hỗ trợ
        |
        +---- Không hợp lệ/không hỗ trợ ----> Từ chối an toàn, ghi mã lỗi
        |
        v
Kiểm tra tham số nằm trong giới hạn chính sách
        |
        v
Gọi thư viện verify tương ứng
        |
        +---- Không khớp ----> Trả lỗi đăng nhập chung
        |
        v
Đăng nhập thành công -> Kiểm tra needs_rehash
        |
        +---- Cần nâng cấp ----> Tạo hash mới và cập nhật có kiểm soát
```

### Allowlist thuật toán và phiên bản

Chỉ chấp nhận những thuật toán, phiên bản và định dạng mà ứng dụng chủ động hỗ trợ. Không tự động tải plugin hoặc gọi module bất kỳ dựa trên `algorithm_id` lấy từ cơ sở dữ liệu. Một bản ghi có prefix lạ hoặc phiên bản chưa hỗ trợ phải đi vào luồng lỗi được kiểm soát, không được thử hàng loạt parser tùy ý.

### Giới hạn tham số trước khi chạy KDF

Metadata trong kho dữ liệu cần được xem là đầu vào có thể sai hoặc bị sửa. Một bản ghi bị thay đổi có thể yêu cầu memory cost cực lớn, số vòng lặp quá cao hoặc parallelism vượt khả năng máy chủ. Trước khi chạy KDF, kiểm tra tham số với allowlist và giới hạn vận hành đã phê duyệt. Không chỉ dựa vào việc chuỗi parse được về mặt cú pháp.

Nếu tham số vượt giới hạn, ghi sự kiện an toàn và từ chối xử lý bản ghi đó theo quy trình khôi phục tài khoản. Không âm thầm hạ tham số trong lúc verify vì điều đó làm thay đổi ý nghĩa của hash. Cũng không giảm chi phí chỉ để tránh timeout khi có dữ liệu bất thường.

### Xử lý định dạng lỗi và tài khoản không tồn tại

Định dạng bị hỏng, thiếu metadata hoặc thuật toán không được hỗ trợ cần được xử lý an toàn. Thông báo tới người dùng nên tránh tiết lộ tài khoản có tồn tại hay không; log nội bộ có thể ghi mã lỗi đã chuẩn hóa, phiên bản dịch vụ và correlation ID. Không ghi password, chuỗi hash đầy đủ, salt, pepper hoặc token vào log.

Nếu cần giảm khác biệt thời gian giữa tài khoản tồn tại và không tồn tại, áp dụng chiến lược xác minh giả hoặc cơ chế cân bằng thời gian phù hợp với thiết kế xác thực. Không cố chạy một KDF với tham số do bản ghi lỗi cung cấp chỉ để tạo độ trễ tương tự.

## 5. Phân biệt phiên bản định dạng và phiên bản thuật toán

Hai khái niệm này có liên quan nhưng không giống nhau:

- **Phiên bản định dạng:** quy định cấu trúc dữ liệu, tên trường, cách mã hóa tham số, salt và digest. Ví dụ, ứng dụng có thể có một envelope version riêng để thay đổi schema metadata.
- **Phiên bản thuật toán:** quy định cách KDF tạo hoặc xác minh hash. Ví dụ, Argon2 có trường phiên bản riêng trong PHC string.

Một thay đổi tên trường hoặc cách đóng gói dữ liệu không nhất thiết có nghĩa thuật toán đã thay đổi. Ngược lại, thay đổi phiên bản thuật toán có thể yêu cầu thư viện xác minh tương thích dù cấu trúc bao ngoài không đổi.

Nếu định dạng nội bộ có version, cần định nghĩa rõ quy tắc parse, tương thích ngược và cách phát hành. Ví dụ:

```json
{
  "format_version": 1,
  "algorithm": "argon2id",
  "encoded_hash": "$argon2id$v=19$m=65536,t=3,p=4$<salt-base64>$<digest-base64>"
}
```

Đây là ví dụ cấu trúc envelope, không phải định dạng tiêu chuẩn bắt buộc. Nếu `encoded_hash` đã tự mô tả đầy đủ, envelope chỉ cần thiết khi ứng dụng có metadata ngoài chuỗi hash hoặc cần quản lý phiên bản schema riêng. Tránh lặp thông tin thuật toán trong nhiều trường mà không có kiểm tra nhất quán.

## 6. Quản lý nhiều thế hệ hash trong thời gian chuyển đổi

Trong thực tế, cơ sở dữ liệu có thể chứa nhiều định dạng cùng lúc. Ví dụ, mật khẩu mới dùng Argon2id, một nhóm tài khoản cũ vẫn dùng bcrypt và một nhóm rất cũ dùng PBKDF2 với tham số thấp. Ứng dụng cần biết cách xác minh từng nhóm trong giai đoạn chuyển đổi.

Quy trình nâng cấp điển hình:

1. Xác định định dạng và chính sách của từng nhóm hash hiện có bằng metadata đáng tin cậy hoặc prefix chuẩn.
2. Duy trì verify tương thích cho các định dạng cũ còn được phép trong thời gian chuyển đổi.
3. Khi người dùng đăng nhập thành công, kiểm tra `needs_rehash` so với thuật toán và tham số hiện hành.
4. Nếu cần nâng cấp, tạo hash mới từ mật khẩu rõ vừa được cung cấp bằng thư viện và cấu hình hiện hành.
5. Cập nhật bản ghi theo cách chống ghi đè thay đổi đồng thời; có thể dùng optimistic locking hoặc điều kiện so sánh hash cũ.
6. Ghi metric tổng hợp về số bản ghi theo định dạng/chính sách, không ghi hash hoặc định danh cá nhân vào nhãn.
7. Khi hết thời hạn tương thích, xử lý tài khoản còn lại theo quy trình đặt lại mật khẩu hoặc khôi phục đã phê duyệt.

Không thể chuyển trực tiếp một password hash cũ sang hash mới nếu không có mật khẩu gốc. Hàm băm được thiết kế một chiều; băm lại chuỗi hash cũ sẽ tạo ra một scheme khác và người dùng sẽ phải nhập hash cũ như mật khẩu để đăng nhập. Cách đúng là xác minh mật khẩu người dùng nhập, sau đó tạo hash mới từ chính mật khẩu đó.

### Cập nhật an toàn khi có đăng nhập đồng thời

Có thể xảy ra trường hợp người dùng đăng nhập trên hai thiết bị hoặc đổi mật khẩu trong lúc một request khác đang nâng cấp hash. Tránh để thao tác rehash cũ ghi đè mật khẩu mới. Một cách phổ biến là cập nhật có điều kiện:

```sql
UPDATE user_credentials
SET password_hash = :new_hash,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND password_hash = :old_hash;
```

Nếu số hàng cập nhật bằng 0, bản ghi đã thay đổi sau khi đọc; không ghi đè. Đọc lại trạng thái và xử lý theo logic xác thực hiện hành. Trong triển khai thực tế, tránh đưa giá trị hash thật vào log truy vấn hoặc trace; dùng tham số bind và kiểm soát logging của driver/ORM.

## 7. Di chuyển từ định dạng legacy

Trước khi loại bỏ định dạng cũ, lập kế hoạch migration có thể kiểm soát và khôi phục:

- **Kiểm kê:** xác định prefix, thuật toán, tham số, phiên bản thư viện và số lượng bản ghi cho mỗi định dạng.
- **Đánh giá:** xác định định dạng nào còn an toàn để verify, định dạng nào cần vô hiệu hóa hoặc buộc đặt lại mật khẩu.
- **Triển khai tương thích:** đưa parser/verify cho định dạng cũ vào allowlist trong khoảng thời gian có giới hạn.
- **Nâng cấp khi đăng nhập:** rehash sang định dạng hiện hành sau khi verify thành công.
- **Theo dõi:** dùng metric theo thuật toán và phiên bản chính sách để quan sát tiến độ giảm hash legacy.
- **Đóng chuyển đổi:** ngừng hỗ trợ định dạng cũ khi số bản ghi còn lại đã được xử lý theo chính sách; giữ lại quy trình khôi phục cho tài khoản không hoạt động.
- **Gỡ mã cũ:** loại bỏ parser, dependency và nhánh xử lý không còn cần thiết sau khi xác nhận không còn bản ghi hợp lệ phụ thuộc chúng.

Nếu định dạng cũ không có salt riêng, dùng hash nhanh hoặc có lỗi thiết kế nghiêm trọng, không nên kéo dài verify chỉ để chờ người dùng đăng nhập. Đánh giá buộc đặt lại mật khẩu cho nhóm bị ảnh hưởng. Khi một hash không thể xác định đáng tin cậy, không đoán thuật toán từ độ dài chuỗi hoặc thử nhiều cách diễn giải; dùng quy trình khôi phục đã được phê duyệt.

## 8. Kiểm thử định dạng và khả năng tương thích

Định dạng lưu cần được kiểm thử qua toàn bộ vòng đời: tạo, lưu, đọc, xác minh, nâng cấp, backup và restore.

| Tình huống | Kết quả mong đợi |
|---|---|
| Tạo hash mới | Chuỗi/record có đủ thuật toán, phiên bản, tham số, salt và digest |
| Tạo hai hash cho cùng mật khẩu | Salt khác nhau tạo ra bản ghi khác nhau; cả hai đều verify đúng |
| Verify mật khẩu đúng | Thư viện xác minh thành công với metadata đã lưu |
| Verify mật khẩu sai | Xác minh thất bại, không làm lộ thông tin nội bộ |
| Đọc hash cũ được hỗ trợ | Parser/verify tương thích trong thời hạn migration |
| Hash có prefix hoặc version không hỗ trợ | Từ chối an toàn và tạo sự kiện điều tra phù hợp |
| Hash bị cắt cụt hoặc sai encoding | Phát hiện lỗi định dạng, không âm thầm sửa dữ liệu |
| Tham số vượt giới hạn chính sách | Không chạy KDF với chi phí vượt mức được phép |
| `needs_rehash` trả về true | Sau verify thành công, hash mới được tạo và cập nhật có điều kiện |
| Hai request cùng nâng cấp hash | Không ghi đè thay đổi mật khẩu mới hoặc bản ghi mới hơn |
| Backup/restore | Chuỗi và metadata vẫn nguyên vẹn, có thể verify bằng phiên bản ứng dụng được hỗ trợ |
| Nâng cấp thư viện | Hash đã tạo trước đó vẫn verify đúng hoặc có lộ trình chuyển đổi rõ ràng |

Nên lưu test vector tổng hợp cho từng định dạng được hỗ trợ. Test vector phải dùng mật khẩu, salt và digest giả lập dành riêng cho kiểm thử, không sao chép bản ghi người dùng production. Khi nâng cấp thư viện, chạy lại bộ test để phát hiện thay đổi hành vi parser, encoding hoặc tương thích.

## 9. Giám sát và quản trị định dạng

Theo dõi phân bố định dạng giúp biết migration có tiến triển và phát hiện bản ghi bất thường. Một số metric có thể dùng:

| Metric | Ý nghĩa |
|---|---|
| `password_hash_records` | Số bản ghi theo thuật toán và phiên bản chính sách |
| `password_hash_parse_failures_total` | Số lỗi parse theo nhóm lỗi đã chuẩn hóa |
| `password_hash_verify_operations_total` | Số lượt verify theo thuật toán và kết quả |
| `password_hash_rehash_operations_total` | Số lượt nâng cấp hash thành công hoặc thất bại |
| `password_hash_legacy_records` | Số bản ghi còn ở định dạng cũ |
| `password_hash_unsupported_format_total` | Số bản ghi có định dạng hoặc phiên bản không được hỗ trợ |

Không dùng user ID, email, hash, salt hoặc token làm nhãn metric. Khi cần điều tra một bản ghi cụ thể, dùng mã sự kiện/correlation ID trong log có kiểm soát truy cập. Cảnh báo khi parse failure tăng đột biến, xuất hiện định dạng không nằm trong allowlist hoặc tỷ lệ hash legacy không giảm theo kế hoạch.

Mọi thay đổi định dạng cần có chủ sở hữu, version, lý do, tương thích ngược, kế hoạch rollout, kiểm thử, phương án rollback và ngày kết thúc hỗ trợ định dạng cũ. Thêm định dạng mới không có nghĩa tự động bật nó cho toàn bộ tài khoản; cần benchmark và triển khai theo giai đoạn.

## 10. Những lỗi thường gặp

- **Chỉ lưu digest:** thiếu thuật toán, salt hoặc tham số nên không thể xác minh ổn định về sau.
- **Tự tạo định dạng không có version:** thay đổi schema khiến ứng dụng mới không đọc được bản ghi cũ.
- **Giả định mọi thư viện dùng cùng format:** chuỗi PBKDF2 hoặc scrypt có thể khác nhau theo thư viện.
- **Cắt chuỗi do cột database quá ngắn:** làm hash không thể parse hoặc verify.
- **Cho phép mọi algorithm ID từ dữ liệu:** mở đường gọi parser hoặc plugin không được kiểm soát.
- **Tin tham số trong database luôn hợp lệ:** giá trị bị sửa có thể làm KDF tiêu tốn tài nguyên quá mức.
- **Băm lại hash cũ thay cho mật khẩu:** không tạo ra hash tương đương và làm người dùng không thể đăng nhập bằng mật khẩu ban đầu.
- **Xóa hỗ trợ legacy quá sớm:** tài khoản chưa đăng nhập để nâng cấp bị mất khả năng xác minh.
- **Giữ legacy vô thời hạn:** làm tăng diện tích mã và kéo dài việc hỗ trợ thuật toán yếu.
- **Lưu secret trong metadata:** pepper hoặc khóa bí mật có thể bị lộ cùng database backup.

## 11. Checklist quản lý định dạng

Trước khi phát hành hoặc thay đổi định dạng password hash, xác nhận:

- Định dạng lưu đủ thuật toán, phiên bản, tham số, salt và digest.
- Có phân biệt phiên bản định dạng với phiên bản thuật toán.
- Parser/verify dùng API thư viện được hỗ trợ và chỉ chấp nhận allowlist.
- Tham số được kiểm tra trong giới hạn chính sách trước khi chạy KDF.
- Database không cắt cụt hoặc biến đổi chuỗi/metadata.
- Không có mật khẩu rõ, pepper, token hoặc secret trong bản ghi hay log ngoài vị trí được thiết kế.
- Có `needs_rehash` và quy trình nâng cấp từ mật khẩu vừa được xác minh.
- Cập nhật rehash không ghi đè thay đổi mật khẩu đồng thời.
- Định dạng legacy có thời hạn hỗ trợ, theo dõi migration và quy trình khôi phục.
- Test vector, backup/restore và tương thích thư viện đã được kiểm thử.
- Thay đổi có phê duyệt, kế hoạch rollout, rollback và chủ sở hữu.

Quản lý định dạng tốt giúp hệ thống tiếp tục xác minh các hash đã tạo trong nhiều giai đoạn mà vẫn nâng cấp được lên chính sách hiện hành. Khi metadata rõ ràng, parser bị giới hạn và migration được kiểm soát, việc thay đổi thuật toán hoặc thư viện không làm mất khả năng đăng nhập và không buộc hệ thống duy trì định dạng cũ lâu hơn cần thiết.
