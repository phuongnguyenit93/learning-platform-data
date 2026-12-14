# Phân vùng tương đương để chọn đại diện đầu vào

## 1. Vì sao không thể kiểm thử mọi giá trị đầu vào?

Một API đăng ký tài khoản nhận email, mật khẩu, ngày sinh và mã giới thiệu. Nếu chỉ riêng trường mật khẩu cho phép chuỗi có độ dài từ 8 đến 64 ký tự, số giá trị có thể tạo ra đã rất lớn. Khi kết hợp với email, ngày sinh, mã giới thiệu, trạng thái tài khoản và các quy tắc xác thực khác, không thể kiểm tra mọi tổ hợp bằng cách liệt kê từng giá trị.

Tuy vậy, nhiều đầu vào khác nhau được xử lý theo cùng một quy tắc. Ví dụ, nếu hệ thống chấp nhận mật khẩu có độ dài từ 8 đến 64 ký tự, các chuỗi hợp lệ dài 12, 20 hoặc 40 ký tự có thể đi qua cùng một nhánh xác thực độ dài. Ta có thể chọn một số giá trị đại diện để kiểm tra hành vi của nhóm đó, rồi bổ sung các giá trị ở biên và các điều kiện đặc biệt.

**Phân vùng tương đương (Equivalence Partitioning – EP)** là kỹ thuật thiết kế kiểm thử chia miền đầu vào thành các nhóm mà các giá trị trong cùng nhóm được kỳ vọng có hành vi tương tự theo quy tắc đang xét. Sau đó, người kiểm thử chọn một hoặc một số giá trị đại diện từ mỗi nhóm để giảm số test case mà vẫn giữ được khả năng phát hiện lỗi có ý nghĩa.

Kỹ thuật này dựa trên một giả thuyết cần được xem xét: nếu các giá trị trong một phân vùng thật sự được xử lý theo cùng một quy tắc, một giá trị đại diện có thể cung cấp bằng chứng hữu ích cho cả nhóm. Đây không phải bảo đảm toán học rằng mọi giá trị trong nhóm đều đúng. Nếu phân vùng được xác định quá rộng hoặc có điều kiện ẩn, test đại diện có thể bỏ sót defect.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử từ error, defect và failure đến verification, validation, cấp độ và loại kiểm thử; biết thiết kế test case, chuẩn bị dữ liệu/môi trường, chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá coverage theo rủi ro. Bài học thuộc chương **Tư duy thiết kế ca**, tập trung vào cách phân vùng miền đầu vào và chọn đại diện có căn cứ thay vì chọn dữ liệu tùy ý.

Sau bài học, bạn có thể:

- Giải thích mục tiêu, giả định và giới hạn của equivalence partitioning.
- Xác định miền đầu vào và chia thành các phân vùng hợp lệ/không hợp lệ.
- Chọn đại diện cho từng phân vùng theo quy tắc, rủi ro và khả năng phát hiện lỗi.
- Xử lý đầu vào thiếu, null, rỗng, sai định dạng, sai kiểu và ngoài miền.
- Phân vùng nhiều trường dữ liệu có quan hệ phụ thuộc.
- Kết hợp equivalence partitioning với boundary value analysis và decision table.
- Đánh giá độ bao phủ phân vùng và nhận diện phân vùng quá rộng/quá nhỏ.
- Chuyển các phân vùng thành test condition, test case và dữ liệu có thể tái tạo.

## 2. Miền đầu vào và phân vùng tương đương

### 2.1. Miền đầu vào là gì?

**Miền đầu vào (input domain)** là tập hợp các giá trị mà một chức năng, API, component hoặc hệ thống có thể nhận trong phạm vi đang kiểm thử. Miền này có thể bao gồm:

- Giá trị số: số lượng, giá, tỷ lệ, điểm số, số lần thử.
- Chuỗi: tên, email, mã định danh, nội dung tìm kiếm.
- Ngày giờ: ngày sinh, ngày hết hạn, thời điểm đặt lịch.
- Enum/trạng thái: PENDING, CONFIRMED, CANCELLED.
- Cấu trúc: JSON object, danh sách, file, bản ghi.
- Ngữ cảnh: user role, tenant, locale, cấu hình, feature flag.
- Tổ hợp: nhiều trường có điều kiện ràng buộc lẫn nhau.

Miền đầu vào không chỉ là kiểu dữ liệu mà ngôn ngữ lập trình cho phép. Ví dụ, trường \`quantity\` có kiểu integer nhưng nghiệp vụ chỉ cho phép số nguyên từ 1 đến 20. Giá trị -1 hoặc 0 vẫn là integer hợp lệ về mặt kiểu, nhưng không hợp lệ theo miền nghiệp vụ.

### 2.2. Phân vùng tương đương là gì?

Một **phân vùng tương đương (equivalence partition/class)** là nhóm giá trị được kỳ vọng đi qua cùng quy tắc xử lý hoặc cho cùng loại kết quả theo điều kiện đang xét.

Ví dụ, trường số lượng sản phẩm có quy tắc:

> Số lượng phải là số nguyên từ 1 đến 20.

Có thể chia miền thành:

| Phân vùng | Miền giá trị | Hợp lệ? | Ví dụ đại diện |
| --- | --- | --- | --- |
| EP-QTY-01 | Số nguyên từ 1 đến 20 | Có | 7 |
| EP-QTY-02 | Số nguyên nhỏ hơn 1 | Không | 0 |
| EP-QTY-03 | Số nguyên lớn hơn 20 | Không | 21 |
| EP-QTY-04 | Số thập phân | Không | 2,5 |
| EP-QTY-05 | Chuỗi hoặc kiểu không phải số | Không | \`"abc"\` |
| EP-QTY-06 | Giá trị thiếu/null | Theo contract; ví dụ không hợp lệ | \`null\` |

Đại diện 7 được chọn để kiểm tra phân vùng hợp lệ. Đại diện 0 và 21 đại diện cho hai miền số nguyên không hợp lệ ở hai phía. Các nhóm sai kiểu và thiếu giá trị cần được tách vì hệ thống có thể xử lý chúng ở các bước khác nhau.

### 2.3. Phân vùng phải gắn với một quy tắc cụ thể

Hai giá trị có thể tương đương theo một quy tắc nhưng khác nhau theo quy tắc khác.

Ví dụ, hai email \`a@example.com\` và \`b@example.com\` đều có thể thuộc phân vùng “định dạng email hợp lệ”. Nhưng nếu hệ thống kiểm tra tính duy nhất, một email có thể đã được đăng ký còn email kia chưa tồn tại. Vì vậy:

- Theo quy tắc định dạng, chúng có thể thuộc cùng phân vùng.
- Theo quy tắc tồn tại/duy nhất, chúng thuộc các phân vùng khác nhau.

Không có một bộ phân vùng duy nhất đúng cho mọi mục tiêu. Cần nêu rõ đang phân vùng theo validation rule, nghiệp vụ, trạng thái, quyền, dependency hay một điều kiện khác.

## 3. Phân vùng hợp lệ và không hợp lệ

Thông thường cần xem xét cả hai nhóm:

- **Valid partitions:** đầu vào được chấp nhận theo contract hoặc policy.
- **Invalid partitions:** đầu vào bị từ chối, chuẩn hóa hoặc xử lý theo một quy tắc lỗi cụ thể.

Không nên chỉ kiểm thử dữ liệu hợp lệ. Nhiều defect xuất hiện khi dữ liệu thiếu, sai kiểu, vượt giới hạn hoặc mâu thuẫn.

### 3.1. Ví dụ trường email

Giả sử requirement của ứng dụng quy định:

- Email là trường bắt buộc.
- Phải theo định dạng email được hệ thống hỗ trợ.
- Không phân biệt chữ hoa/chữ thường khi kiểm tra tính duy nhất.
- Một email đã đăng ký không được dùng để tạo tài khoản mới.

Các phân vùng:

| ID | Phân vùng | Ví dụ đại diện | Expected theo quy tắc |
| --- | --- | --- | --- |
| EP-EMAIL-01 | Email có định dạng được chấp nhận và chưa tồn tại | \`linh@example.com\` | Có thể tiếp tục đăng ký |
| EP-EMAIL-02 | Email có định dạng được chấp nhận nhưng đã tồn tại | \`used@example.com\` | Từ chối do trùng |
| EP-EMAIL-03 | Thiếu trường email | Không gửi key \`email\` | Từ chối do thiếu trường |
| EP-EMAIL-04 | Giá trị null | \`email: null\` | Từ chối theo contract |
| EP-EMAIL-05 | Chuỗi rỗng hoặc chỉ có khoảng trắng | \`""\`, \`"   "\` | Từ chối hoặc chuẩn hóa theo policy |
| EP-EMAIL-06 | Sai định dạng | \`"linh-at-example"\` | Từ chối định dạng |
| EP-EMAIL-07 | Sai kiểu dữ liệu | \`email: 123\` | Từ chối kiểu |

Định dạng email trong hệ thống thực tế có thể phức tạp hơn ví dụ. Test oracle phải dựa trên quy tắc xác thực được sản phẩm hỗ trợ, không tự đặt một biểu thức chính quy rồi coi đó là chuẩn phổ quát.

### 3.2. Phân biệt thiếu, null, rỗng và khoảng trắng

Những giá trị này thường bị gộp nhầm thành một phân vùng:

| Dạng đầu vào | Ví dụ JSON | Ý nghĩa có thể có |
| --- | --- | --- |
| Thiếu trường | \`{}\` | Client không gửi thuộc tính |
| Null | \`{"email": null}\` | Client gửi rõ giá trị null |
| Chuỗi rỗng | \`{"email": ""}\` | Có trường nhưng không có ký tự |
| Chỉ khoảng trắng | \`{"email": "   "}\` | Có ký tự whitespace nhưng không có nội dung hữu ích |
| Chuỗi có nội dung | \`{"email": "a@example.com"}\` | Có giá trị để xác thực |

API có thể xử lý các trường hợp này khác nhau, ví dụ PATCH có thể hiểu thiếu trường là “giữ nguyên”, còn null là “xóa giá trị”. Vì vậy, chỉ gộp chúng nếu contract xác nhận hành vi tương đương.

### 3.3. Phân vùng hợp lệ cũng có thể có nhiều nhóm

Không phải mọi đầu vào hợp lệ đều có cùng hành vi. Ví dụ mã giảm giá có thể có:

- Voucher phần trăm.
- Voucher giảm số tiền cố định.
- Voucher miễn phí vận chuyển.

Cả ba đều hợp lệ nhưng công thức và tác dụng khác nhau. Không nên đặt tất cả vào một phân vùng “voucher hợp lệ” nếu mục tiêu là kiểm tra từng loại lợi ích.

## 4. Quy trình phân vùng đầu vào

Một quy trình có thể áp dụng:

1. **Xác định test object và mục tiêu:** chức năng, API hoặc quy tắc nào cần kiểm tra?
2. **Thu thập test basis:** requirement, acceptance criteria, contract, policy, schema và risk.
3. **Liệt kê đầu vào và ngữ cảnh:** trường, kiểu, miền giá trị, trạng thái, quyền và phụ thuộc.
4. **Xác định quy tắc xử lý:** điều kiện nào làm thay đổi kết quả?
5. **Chia miền thành các phân vùng:** mỗi nhóm phải có lý do để tin rằng các giá trị được xử lý tương tự.
6. **Phân loại hợp lệ/không hợp lệ:** theo contract và nghiệp vụ.
7. **Chọn đại diện:** ưu tiên giá trị điển hình, rủi ro và giá trị có thể phát hiện lỗi.
8. **Xem xét biên và tương tác:** bổ sung test tại ranh giới hoặc tổ hợp quan trọng.
9. **Ghi expected result:** mỗi đại diện phải có oracle.
10. **Review phân vùng:** kiểm tra có bỏ sót miền, gộp sai hoặc tạo quá nhiều nhóm không.

### 4.1. Bảng phân vùng nên có gì?

| Trường | Mục đích |
| --- | --- |
| Partition ID | Mã ổn định để truy vết |
| Input/condition | Trường hoặc điều kiện đang phân vùng |
| Partition definition | Miền giá trị được mô tả rõ |
| Validity | Hợp lệ, không hợp lệ hoặc phụ thuộc điều kiện |
| Representative | Giá trị được chọn để kiểm tra |
| Expected behavior | Kết quả mong đợi |
| Source/oracle | Requirement, policy hoặc contract |
| Risk/priority | Mức độ ưu tiên |
| Notes | Giả định, giới hạn hoặc điều kiện phụ thuộc |

Không nhất thiết tạo một tài liệu lớn cho mọi trường. Có thể ghi ngay trong test design hoặc test management tool, miễn là người review hiểu được logic chọn đại diện.

## 5. Chọn giá trị đại diện cho mỗi phân vùng

Mục tiêu là chọn một giá trị có khả năng đại diện tốt cho quy tắc của phân vùng. Không nhất thiết chọn giá trị ở giữa số học; cần xem phân vùng có hình dạng và điều kiện gì.

### 5.1. Chọn giá trị điển hình

Với phân vùng số lượng từ 1 đến 20, giá trị 7 là đại diện điển hình. Giá trị 1 hoặc 20 nằm ở biên và có thể có giá trị phát hiện lỗi cao hơn; vì vậy có thể cần thêm test biên.

Với email hợp lệ, chọn một địa chỉ đơn giản theo định dạng được hỗ trợ. Nếu sản phẩm hỗ trợ Unicode, dấu cộng trong local part hoặc subdomain, các trường hợp đó có thể cần phân vùng riêng theo rủi ro.

### 5.2. Không chọn đại diện tùy tiện

Ví dụ, chọn \`1\` làm đại diện duy nhất cho mọi số lượng hợp lệ có thể bỏ qua lỗi khi số lượng lớn hoặc khi nhân với đơn giá. Chọn một giá trị điển hình giúp kiểm tra quy tắc cơ bản, nhưng phải cân nhắc:

- Biên miền.
- Kiểu dữ liệu.
- Overflow/giới hạn kỹ thuật.
- Điều kiện nghiệp vụ thay đổi theo giá trị.
- Tương tác với các trường khác.

### 5.3. Một phân vùng có thể cần nhiều đại diện

Giả thuyết “một giá trị đại diện đủ cho cả phân vùng” chỉ hợp lý khi các giá trị thực sự được xử lý theo cùng logic. Có thể cần nhiều đại diện nếu:

- Có nhiều nhánh bên trong cùng phân vùng.
- Có rủi ro số học/overflow.
- Dữ liệu có định dạng hoặc encoding khác nhau.
- Có quy tắc theo tenant, locale hoặc vai trò.
- Lịch sử defect cho thấy lỗi tập trung ở một dạng dữ liệu cụ thể.
- Môi trường hoặc dependency xử lý các giá trị không đồng nhất.

Ví dụ, phân vùng “chuỗi hợp lệ” có thể chứa ASCII, Unicode, emoji và ký tự tổ hợp. Nếu hệ thống lưu, chuẩn hóa hoặc đếm độ dài theo cách khác nhau, cần chia nhỏ theo encoding/normalization hoặc chọn thêm đại diện.

### 5.4. Ưu tiên theo rủi ro

Khi nguồn lực hạn chế, ưu tiên:

1. Phân vùng có hậu quả cao nếu xử lý sai.
2. Phân vùng có lịch sử defect.
3. Phân vùng ít được kiểm tra hoặc có nhiều nhánh.
4. Phân vùng ở giao diện với hệ thống ngoài.
5. Phân vùng dễ bị ảnh hưởng bởi thay đổi gần đây.

Một phân vùng hiếm gặp nhưng liên quan quyền truy cập hoặc thanh toán có thể cần test riêng dù xác suất xuất hiện thấp.

## 6. Phân vùng miền số

Miền số thường được xác định bởi min/max, giới hạn nghiệp vụ, dấu, kiểu số, độ chính xác hoặc quan hệ với giá trị khác.

### 6.1. Ví dụ số lượng từ 1 đến 20

| Partition ID | Định nghĩa | Đại diện cơ bản |
| --- | --- | ---: |
| Q-VALID | Integer, 1 ≤ q ≤ 20 | 7 |
| Q-LOW | Integer, q < 1 | 0 |
| Q-HIGH | Integer, q > 20 | 21 |
| Q-FRACTION | Giá trị có phần thập phân | 2,5 |
| Q-STRING | Chuỗi | \`"5"\` |
| Q-NULL | Null | \`null\` |
| Q-MISSING | Không có trường | Không gửi \`quantity\` |

Nếu API tự động chuyển chuỗi \`"5"\` thành số 5, đó là hành vi cần xác định từ contract. Không mặc định sai kiểu luôn bị từ chối.

### 6.2. Phân vùng theo dấu và giới hạn

Với số tiền không âm và giới hạn tối đa:

- Âm.
- Bằng 0.
- Dương trong miền thông thường.
- Đúng giới hạn.
- Vượt giới hạn.
- Sai kiểu hoặc không biểu diễn được.

Các nhóm này có thể được chia thêm nếu quy tắc cho phép 0 nhưng không cho phép giá trị nhỏ hơn mức tối thiểu, hoặc có mức miễn phí khác.

### 6.3. Không nhầm phân vùng với boundary value analysis

Equivalence partitioning chọn đại diện từ các nhóm. Boundary Value Analysis (BVA) tập trung vào các giá trị tại hoặc gần ranh giới giữa các nhóm.

Với miền 1–20:

- EP có thể chọn 7 cho phân vùng hợp lệ, 0 cho phân vùng thấp, 21 cho phân vùng cao.
- BVA bổ sung 1, 2, 19, 20 hoặc các giá trị sát biên theo kỹ thuật/chiến lược đã chọn.

Hai kỹ thuật bổ sung nhau. Không nên nói EP tự động đã kiểm tra đủ biên chỉ vì có đại diện từ mỗi phân vùng.

## 7. Phân vùng chuỗi và dữ liệu có cấu trúc

Chuỗi không chỉ được chia theo “hợp lệ” và “không hợp lệ”. Cần xem quy tắc định dạng, độ dài, encoding, ký tự, chuẩn hóa và ngữ cảnh.

### 7.1. Ví dụ tên hiển thị

Giả sử tên hiển thị:

- Bắt buộc.
- Sau khi trim khoảng trắng, có từ 2 đến 50 ký tự.
- Cho phép chữ cái, khoảng trắng, dấu gạch nối và ký tự tiếng Việt.
- Không cho phép chuỗi chỉ gồm khoảng trắng.

Các phân vùng:

| ID | Phân vùng | Đại diện |
| --- | --- | --- |
| NAME-01 | Hợp lệ, độ dài điển hình và ký tự được phép | \`Nguyễn An\` |
| NAME-02 | Thiếu trường | Không gửi key |
| NAME-03 | Null | \`null\` |
| NAME-04 | Rỗng/whitespace sau trim | \`"   "\` |
| NAME-05 | Dưới độ dài tối thiểu | \`"A"\` |
| NAME-06 | Trên độ dài tối đa | Chuỗi 51 ký tự |
| NAME-07 | Chứa ký tự bị cấm | \`"An@123"\` |
| NAME-08 | Unicode/dấu tổ hợp cần kiểm tra | Một tên dùng ký tự tổ hợp theo cách nhập được hỗ trợ |

Định nghĩa “ký tự” có thể là byte, code point hoặc grapheme cluster. Nếu requirement không nói rõ, cần làm rõ với owner; không tự coi độ dài chuỗi trong một ngôn ngữ lập trình là quy tắc sản phẩm.

### 7.2. File upload

Với chức năng upload tài liệu, có thể phân vùng theo:

- Loại MIME/extension được hỗ trợ.
- Kích thước trong giới hạn, bằng 0, vượt giới hạn.
- File hợp lệ, file bị hỏng, file không đúng nội dung khai báo.
- Tên file có ký tự đặc biệt hoặc đường dẫn không hợp lệ.
- Nội dung chứa macro/script nếu có yêu cầu bảo mật.
- File trùng tên hoặc trùng checksum.

Một file \`.pdf\` có extension đúng nhưng nội dung không phải PDF có thể thuộc phân vùng khác với PDF hợp lệ. Đừng chỉ dựa vào tên file.

## 8. Phân vùng ngày giờ và thời hạn

Miền ngày giờ thường có ranh giới theo ngày hiệu lực, timezone, ngày nghỉ, thời hạn và lịch nghiệp vụ.

Ví dụ voucher có hiệu lực từ 00:00 ngày 1/12 đến trước 00:00 ngày 1/1 theo timezone đã xác định:

| Phân vùng | Đại diện | Hành vi |
| --- | --- | --- |
| Trước ngày bắt đầu | 30/11 23:59:59 | Chưa hiệu lực |
| Trong thời hạn | 15/12 12:00 | Có hiệu lực |
| Đúng thời điểm bắt đầu | 01/12 00:00 | Theo quy tắc inclusive đã xác nhận |
| Đúng thời điểm kết thúc | 01/01 00:00 | Hết hiệu lực nếu end exclusive |
| Sau thời hạn | 01/01 00:00:01 | Hết hiệu lực |
| Sai định dạng/không parse được | \`"31/13/2026"\` | Từ chối theo contract |
| Thiếu/null | Không gửi ngày hoặc gửi null | Theo quy tắc trường bắt buộc/tùy chọn |

Đối với ngày giờ, cần ghi timezone và độ chính xác (giây, millisecond). Hai timestamp có vẻ giống nhau có thể thuộc thời điểm khác nhau nếu một bên dùng UTC, bên kia dùng timezone địa phương.

## 9. Phân vùng enum, trạng thái và vai trò

Với một trường enum, các giá trị có thể được chia theo trạng thái được hỗ trợ, không hỗ trợ, thiếu và sai kiểu. Nhưng trạng thái hợp lệ còn phụ thuộc hành động và trạng thái hiện tại.

### 9.1. Ví dụ trạng thái đơn hàng

Giả sử endpoint cho phép xem chi tiết các đơn ở mọi trạng thái nghiệp vụ:

| Partition | Trạng thái | Expected |
| --- | --- | --- |
| ORDER-01 | PENDING_PAYMENT | Trả chi tiết theo contract |
| ORDER-02 | PAID | Trả chi tiết theo contract |
| ORDER-03 | CANCELLED | Trả chi tiết theo contract |
| ORDER-04 | REFUNDED | Trả chi tiết theo contract |
| ORDER-05 | Enum không hỗ trợ | Từ chối hoặc xử lý dữ liệu cũ theo policy |
| ORDER-06 | Null/thiếu | Từ chối hoặc dùng default theo contract |

Nếu endpoint là “hủy đơn”, các trạng thái không còn tương đương: PENDING_PAYMENT, PAID, CANCELLED và SHIPPED có thể có quyền hủy khác nhau. Khi đó phải phân vùng theo **hành động + trạng thái**, không chỉ theo giá trị enum.

### 9.2. Phân vùng vai trò

Ví dụ chức năng xem báo cáo:

- Admin có quyền xem toàn bộ tenant.
- Manager chỉ xem chi nhánh được phân công.
- Staff chỉ xem báo cáo được cấp.
- Guest không có quyền.

Không nên gộp mọi role “có quyền” vào một phân vùng nếu phạm vi dữ liệu khác nhau. Cần xem cả role, resource ownership, tenant và policy.

## 10. Phân vùng nhiều trường có quan hệ phụ thuộc

Một trong những lỗi phổ biến là phân vùng từng trường độc lập nhưng bỏ qua điều kiện giữa chúng.

Ví dụ API tạo booking nhận:

- \`customer_type\`: MEMBER hoặc GUEST.
- \`membership_id\`: mã thành viên.
- \`slot_status\`: OPEN hoặc CLOSED.
- \`quantity\`: số chỗ đặt.

Nếu MEMBER bắt buộc có membership_id, còn GUEST không được gửi membership_id, thì tính hợp lệ của \`membership_id\` phụ thuộc vào \`customer_type\`.

### 10.1. Bảng quan hệ

| Customer type | Membership ID | Slot status | Expected |
| --- | --- | --- | --- |
| MEMBER | Hợp lệ | OPEN | Có thể tiếp tục |
| MEMBER | Thiếu | OPEN | Từ chối do thiếu membership |
| MEMBER | Không tồn tại | OPEN | Từ chối theo contract |
| GUEST | Thiếu | OPEN | Có thể tiếp tục |
| GUEST | Có giá trị | OPEN | Từ chối hoặc bỏ qua theo policy đã xác nhận |
| MEMBER/GUEST | Theo từng loại | CLOSED | Từ chối do slot đóng |

Một partition của membership ID không thể được đánh giá độc lập mà không biết customer type.

### 10.2. Khi nào cần kết hợp decision table?

Nếu kết quả phụ thuộc nhiều điều kiện, bảng quyết định thường phù hợp hơn việc liệt kê mọi tổ hợp phân vùng một cách máy móc.

Ví dụ quyền hoàn tiền:

| Role | Payment state | Refund window | Kết quả |
| --- | --- | --- | --- |
| Admin | CAPTURED | Trong hạn | Cho phép nếu policy cho phép |
| Staff | CAPTURED | Trong hạn | Chỉ cho phép trong phạm vi quyền |
| Guest | CAPTURED | Trong hạn | Từ chối |
| Admin | REFUNDED | Trong hạn | Không hoàn lần hai |
| Admin | CAPTURED | Ngoài hạn | Từ chối hoặc cần phê duyệt đặc biệt |

Không nhất thiết test mọi tổ hợp role × payment state × time window nếu có tổ hợp không thể xảy ra hoặc không có ý nghĩa. Cần xác định các tổ hợp hợp lệ theo nghiệp vụ.

### 10.3. Giảm tổ hợp nhưng không bỏ sót tương tác quan trọng

Khi có nhiều trường, số tổ hợp tăng rất nhanh. Có thể:

- Kiểm tra từng phân vùng cơ bản trước.
- Dùng decision table cho điều kiện có tương tác.
- Dùng pairwise/combinatorial testing cho các tổ hợp cấu hình phù hợp.
- Ưu tiên tổ hợp rủi ro cao hoặc từng gây defect.
- Loại bỏ tổ hợp bất khả thi theo mô hình nghiệp vụ, nhưng ghi rõ lý do.

EP giúp giảm số giá trị trong từng miền; nó không tự giải quyết toàn bộ bài toán tổ hợp nhiều chiều.

## 11. Chọn số lượng đại diện và coverage phân vùng

### 11.1. Một đại diện cho mỗi phân vùng có đủ không?

Chỉ nên dùng một đại diện khi:

- Các giá trị trong phân vùng thực sự dùng cùng một quy tắc.
- Không có nhánh phụ theo giá trị hoặc ngữ cảnh.
- Rủi ro của biến thể trong phân vùng thấp.
- Không có lịch sử defect cho thấy cần chia nhỏ.
- Các biên đã được xử lý bằng kỹ thuật phù hợp.

Chọn nhiều đại diện khi có:

- Giá trị điển hình và giá trị rủi ro đặc biệt.
- Khác biệt về định dạng/encoding.
- Giới hạn số học hoặc dữ liệu lớn.
- Nhiều phiên bản policy hoặc tenant.
- Phụ thuộc ngoài có thể xử lý khác nhau.

### 11.2. Partition coverage

Một cách đo đơn giản:

\[
\text{Partition Coverage} =
\frac{\text{Số phân vùng đã có ít nhất một test thực thi}}
{\text{Tổng số phân vùng được xác định}}
\times 100\%
\]

Ví dụ có 8 phân vùng, 6 phân vùng đã được kiểm tra thì partition coverage là 75%.

Chỉ số này có giới hạn:

- Không phản ánh số lượng đại diện trong mỗi phân vùng.
- Không đánh giá chất lượng oracle hoặc assertion.
- Không chứng minh mọi giá trị trong phân vùng đúng.
- Không phản ánh đầy đủ tổ hợp giữa nhiều trường.
- Không phân biệt rủi ro nếu mọi partition được tính ngang nhau.

Vì vậy nên báo cáo thêm phân vùng ưu tiên cao đã được kiểm tra chưa, test nào PASS/FAIL/BLOCKED và rủi ro còn lại.

### 11.3. Coverage theo rủi ro

Có thể gắn risk với partition:

| Partition | Rủi ro | Ưu tiên | Trạng thái |
| --- | --- | --- | --- |
| Email đã tồn tại | Tạo tài khoản trùng, ảnh hưởng định danh | High | PASS |
| Email sai định dạng | Dữ liệu không hợp lệ | Medium | PASS |
| Email Unicode | Khác biệt chuẩn hóa và tương thích | Medium | NOT RUN |
| Email thiếu | Bỏ qua trường bắt buộc | High | PASS |

Một partition coverage tổng thể cao vẫn có thể để sót một partition High. Không dùng tỷ lệ tổng để che khoảng trống rủi ro quan trọng.

## 12. Kết hợp EP với boundary value analysis

EP và BVA thường được dùng cùng nhau:

- EP chia miền thành các nhóm tương đương.
- BVA chọn giá trị tại hoặc gần ranh giới giữa các nhóm.

Ví dụ số lượng hợp lệ 1–20:

| Nhóm | Giá trị đại diện EP | Giá trị biên BVA có thể bổ sung |
| --- | ---: | --- |
| Hợp lệ | 7 | 1, 2, 19, 20 |
| Thấp hơn miền | 0 | 0, có thể -1 nếu cần kiểm tra số âm |
| Cao hơn miền | 21 | 21, có thể 22 |

Các bộ giá trị cụ thể tùy kỹ thuật BVA được chọn và rủi ro. EP không thay thế BVA; test đại diện 7 không chứng minh xử lý đúng ở 1 hoặc 20.

### 12.1. Biên có thể nằm giữa hai phân vùng hợp lệ

Không phải mọi biên đều phân chia valid và invalid. Ví dụ mức giảm giá theo hạng:

- Bronze: 0%.
- Silver: 5%.
- Gold: 10%.

Ngưỡng hạng có thể tạo ranh giới giữa hai phân vùng đều hợp lệ. Cần test cả phía dưới, đúng và phía trên ngưỡng nếu cách xác định hạng có điều kiện số học.

## 13. Kết hợp EP với state transition testing

Khi đầu vào bao gồm trạng thái, phân vùng cần gắn với trạng thái hiện tại và hành động.

Ví dụ:

~~~text
Trạng thái hiện tại: PENDING_PAYMENT
Hành động: confirm_payment
Kết quả: PAID

Trạng thái hiện tại: PAID
Hành động: confirm_payment lần nữa
Kết quả: không tạo tác dụng phụ trùng; phản hồi theo idempotency contract

Trạng thái hiện tại: CANCELLED
Hành động: confirm_payment
Kết quả: xử lý callback muộn theo policy; không tự chuyển trạng thái trái quy tắc
~~~

Các giá trị trạng thái không thể được phân vùng chỉ dựa trên tên. Cần mô hình state transition để xác định tổ hợp trạng thái × hành động hợp lệ và không hợp lệ.

## 14. Phân vùng dữ liệu cho API và file

### 14.1. API request

Với một API, xem xét từng trường:

- Có bắt buộc không?
- Có default không?
- Kiểu và miền giá trị?
- Có chuẩn hóa không?
- Có quan hệ với trường khác không?
- Có phụ thuộc quyền hoặc trạng thái tài nguyên không?
- Hệ thống xử lý trường lạ như thế nào?

Ví dụ request:

~~~json
{
  "quantity": 3,
  "coupon_code": "SAVE10",
  "delivery_method": "STANDARD"
}
~~~

Các phân vùng có thể bao gồm quantity hợp lệ/ngoài miền/sai kiểu; coupon hợp lệ/hết hạn/không tồn tại/không áp dụng; delivery method được hỗ trợ/không hỗ trợ. Tuy nhiên, coupon hợp lệ có thể không áp dụng với một delivery method cụ thể. Phải kiểm tra tương tác nếu requirement quy định.

### 14.2. File upload

Với upload, phân vùng theo nhiều chiều:

| Chiều | Các phân vùng ví dụ |
| --- | --- |
| Định dạng | PDF hợp lệ, ảnh được hỗ trợ, MIME không hỗ trợ, extension giả |
| Kích thước | 0 byte, trong giới hạn, đúng max, vượt max |
| Nội dung | File hợp lệ, file hỏng, nội dung không khớp MIME |
| Tên file | Tên bình thường, Unicode, ký tự đặc biệt, đường dẫn bất thường |
| Bảo mật | File sạch, file có macro/script, nội dung cần quét |

Một test đại diện cho “PDF hợp lệ” không chứng minh mọi phiên bản PDF, encoding hoặc cấu trúc file đều được hỗ trợ. Cần xác định phạm vi sản phẩm và ưu tiên rủi ro.

## 15. Sai lầm thường gặp khi phân vùng tương đương

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ chia valid/invalid | Gộp nhiều hành vi khác nhau vào một nhóm | Chia theo quy tắc xử lý và expected result |
| Chọn đại diện ngẫu nhiên | Không kiểm tra rủi ro hoặc dữ liệu điển hình | Chọn theo policy, biên, lịch sử defect và rủi ro |
| Gộp thiếu/null/rỗng | Bỏ sót khác biệt contract | Tách nếu hệ thống xử lý khác nhau |
| Phân vùng từng trường độc lập | Bỏ sót quan hệ giữa các trường | Dùng decision table và condition combination |
| Coi một đại diện chứng minh cả phân vùng | Suy rộng kết luận | Nêu giả định và bổ sung đại diện theo rủi ro |
| Không kiểm tra biên | Bỏ sót lỗi dấu so sánh hoặc rounding | Kết hợp BVA |
| Tạo quá nhiều phân vùng nhỏ | Suite phình to và khó duy trì | Gộp khi có căn cứ cùng quy tắc; giữ phân vùng quan trọng |
| Dùng kiểu dữ liệu thay cho miền nghiệp vụ | Chấp nhận giá trị sai về nghiệp vụ | Phân vùng theo contract và policy |
| Bỏ qua trạng thái | Test cùng input nhưng kết quả khác theo state | Phân vùng theo state × action |
| Coi partition coverage là chất lượng đầy đủ | Không xét oracle, assertion và rủi ro | Kết hợp risk coverage và chất lượng bằng chứng |

## 16. Quy trình thực hành và mẫu bảng phân vùng

### 16.1. Mẫu bảng

~~~text
Feature / API:
Requirement / Policy:
Test objective:

Input field / condition:
Domain:

Partition ID:
Definition:
Valid / Invalid:
Representative value:
Expected behavior:
Boundary cases:
Related partitions / dependencies:
Risk / priority:
Evidence / test case ID:
Assumption / notes:
~~~

### 16.2. Ví dụ rút gọn cho quantity

| Partition ID | Định nghĩa | Representative | Expected | Test ID |
| --- | --- | ---: | --- | --- |
| QTY-01 | Integer 1–20 | 7 | Chấp nhận | TC-QTY-01 |
| QTY-02 | Integer < 1 | 0 | Từ chối | TC-QTY-02 |
| QTY-03 | Integer > 20 | 21 | Từ chối | TC-QTY-03 |
| QTY-04 | Decimal | 2,5 | Từ chối theo contract | TC-QTY-04 |
| QTY-05 | String | \`"3"\` | Từ chối hoặc convert theo contract | TC-QTY-05 |
| QTY-06 | Null/missing | \`null\` / thiếu key | Theo quy tắc trường bắt buộc | TC-QTY-06 |

Nếu yêu cầu có giới hạn khác nhau theo loại khách hoặc mặt hàng, cần bổ sung điều kiện và phân vùng tương tác.

### 16.3. Review trước khi chốt

Hỏi:

- Mỗi phân vùng có định nghĩa không chồng lấn hoặc có giải thích khi chồng lấn không?
- Các phân vùng có bao phủ miền liên quan không?
- Có phân biệt valid và invalid không?
- Có nhóm nào chứa nhiều nhánh xử lý khác nhau không?
- Đại diện có thực sự nằm trong phân vùng không?
- Biên có cần test riêng không?
- Tương tác giữa các trường có được xem xét không?
- Expected có nguồn không?
- Có phân vùng High risk chưa có test không?

## 17. Bài tập thực hành

### Bài 1 — Phân vùng quantity

API đặt hàng yêu cầu \`quantity\` là số nguyên từ 1 đến 20. Hãy xác định ít nhất sáu phân vùng và chọn đại diện.

**Gợi ý:** Integer hợp lệ; integer dưới 1; integer trên 20; decimal; string; null; missing. Chọn giá trị như 7, 0, 21, 2,5, \`"3"\`, null và không gửi trường. Xác nhận contract xử lý kiểu chuỗi.

### Bài 2 — Phân vùng email

Một form đăng ký yêu cầu email bắt buộc, định dạng được hỗ trợ và chưa tồn tại. Hãy tạo phân vùng hợp lệ và không hợp lệ.

**Gợi ý:** Email mới đúng định dạng; email đã tồn tại; missing; null; empty; whitespace; sai định dạng; sai kiểu. Nếu cần kiểm tra Unicode hoặc chuẩn hóa chữ hoa/thường, xem xét phân vùng riêng theo contract.

### Bài 3 — Tìm phân vùng quá rộng

Một tester ghi duy nhất hai phân vùng: “voucher hợp lệ” và “voucher không hợp lệ”. Trong hệ thống có voucher phần trăm, voucher số tiền cố định, voucher miễn phí giao hàng, voucher hết hạn và voucher đã sử dụng.

Hãy đề xuất cách chia lại.

**Gợi ý:** Tách các loại voucher hợp lệ vì hành vi tính toán khác nhau; tách voucher hết hạn, đã dùng, không tồn tại và không áp dụng do điều kiện sản phẩm/khách hàng. Có thể thêm tổ hợp với giá trị đơn.

### Bài 4 — Phân vùng nhiều trường

API nhận \`customer_type\` và \`membership_id\`. MEMBER bắt buộc có ID tồn tại; GUEST không có ID.

Hãy thiết kế bảng phân vùng và expected result.

**Gợi ý:** MEMBER + ID hợp lệ; MEMBER + thiếu/null; MEMBER + ID không tồn tại; GUEST + thiếu; GUEST + có ID (xác định reject/ignore theo policy); customer_type không hỗ trợ.

### Bài 5 — Kết hợp EP và BVA

Một mức phí được miễn nếu tổng tiền từ 400.000 VND trở lên. Hãy nêu phân vùng tương đương và các giá trị biên.

**Gợi ý:** Dưới 400.000; từ 400.000 trở lên; thêm 399.999, 400.000 và 400.001. Xác định đơn vị tiền và quy tắc làm tròn nếu input có phần thập phân.

### Bài 6 — Đánh giá coverage theo rủi ro

Một API có 10 phân vùng, trong đó 3 phân vùng High risk. Bộ test đã chạy 8 phân vùng nhưng còn 1 phân vùng High chưa chạy.

Hãy tính partition coverage và giải thích vì sao chưa thể kết luận phạm vi đã an toàn.

**Gợi ý:** Coverage = 8/10 = 80%. Tuy nhiên còn một phân vùng High risk chưa có bằng chứng; cần nêu rõ trạng thái, lý do và quyết định tiếp theo. Tỷ lệ tổng không thay thế risk coverage.

## 18. Checklist áp dụng equivalence partitioning

- [ ] Test object, mục tiêu và test basis được xác định.
- [ ] Miền đầu vào và điều kiện/ngữ cảnh liên quan được liệt kê.
- [ ] Phân vùng được chia theo hành vi/quy tắc xử lý, không chỉ theo kiểu dữ liệu.
- [ ] Phân vùng hợp lệ và không hợp lệ được xem xét.
- [ ] Missing, null, empty, whitespace và sai kiểu được phân biệt khi cần.
- [ ] Các trường có phụ thuộc hoặc điều kiện tương tác được mô hình hóa.
- [ ] Mỗi phân vùng có đại diện nằm trong miền đã định nghĩa.
- [ ] Đại diện được chọn theo giá trị điển hình, rủi ro và lịch sử defect.
- [ ] Phân vùng có nhiều nhánh được chia nhỏ hoặc có thêm đại diện.
- [ ] Boundary Value Analysis được kết hợp ở các ranh giới quan trọng.
- [ ] Expected result có oracle và nguồn rõ.
- [ ] Partition coverage và risk coverage được báo cáo riêng.
- [ ] Giới hạn của giả thuyết tương đương được ghi nhận.

## 19. Ghi nhớ

**Phân vùng tương đương giúp giảm số lượng test bằng cách nhóm các đầu vào được kỳ vọng có hành vi tương tự và chọn giá trị đại diện cho từng nhóm.** Kỹ thuật này hiệu quả khi phân vùng dựa trên requirement, contract và quy tắc xử lý thực tế; không phải khi gom dữ liệu chỉ vì chúng có cùng kiểu.

Hãy xem xét cả phân vùng hợp lệ và không hợp lệ, phân biệt giá trị thiếu/null/rỗng, phân tích quan hệ giữa nhiều trường và kết hợp BVA tại các ranh giới quan trọng. Một đại diện chỉ cung cấp bằng chứng cho giả thuyết về phân vùng; hãy chọn thêm đại diện khi có nhiều nhánh, rủi ro cao hoặc dữ liệu khác biệt. **Phân vùng tốt giúp test suite gọn hơn mà vẫn giữ được trọng tâm vào hành vi và rủi ro cần kiểm chứng.**
