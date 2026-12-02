# Entropy detection

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **entropy detection** (phát hiện bằng độ hỗn loạn/thông tin của chuỗi) và vai trò của nó trong **phân loại dữ liệu tự động**, đặc biệt khi tìm chuỗi có vẻ ngẫu nhiên như API key, token, credential hay secret.
- Tính **Shannon entropy** của chuỗi, hiểu đơn vị bit/ký tự và các giới hạn khi áp dụng trên mẫu ngắn, văn bản tiếng Việt, bảng chữ cái khác nhau, dữ liệu nén và mã hóa.
- Phân biệt **entropy cao** với **dữ liệu nhạy cảm**, **độ mạnh của mật khẩu**, **khả năng ẩn danh**, **encryption** và **tính hợp lệ của token**.
- Thiết kế pipeline kết hợp entropy với **schema, từ khóa ngữ cảnh, dấu hiệu định dạng, bộ kiểm tra đặc thù, lineage, mục đích xử lý và sự tham gia của người rà soát**.
- Đặt ngưỡng theo từng họ dữ liệu, đánh giá **false positive/false negative**, xử lý dữ liệu chưa chắc chắn và tránh ghi chính secret vào log của công cụ phát hiện.
- Biến kết quả phát hiện thành **nhãn phân loại, quyền truy cập, masking/redaction, giới hạn chia sẻ, retention và xử lý bản sao** ở mức phù hợp.
- Thực hành kiểm thử với chuỗi giả và xác minh bộ phát hiện không bỏ sót dữ liệu có entropy thấp nhưng cần bảo vệ.

Bài thuộc chương **Phân loại tự động** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu chung là kiểm kê, gắn nhãn, xác định mục đích, giảm thu thập không cần thiết và bảo vệ dữ liệu qua API, log, bản sao, dữ liệu thử nghiệm, retention và xóa. Entropy detection là **một kỹ thuật bổ trợ** trong hệ thống đó, không phải một bộ quyết định tính hợp pháp hoặc cấp nhãn hoàn chỉnh.

## 1. Entropy detection là gì?

Trong ngữ cảnh quét dữ liệu, **entropy detection** đánh giá mức độ phân bố và khó dự đoán *quan sát được* của các ký tự trong một chuỗi. Nó thường được dùng để **gợi ý rằng một chuỗi có thể là dữ liệu sinh ngẫu nhiên**, ví dụ một số loại token, API key, session secret, giá trị nhị phân mã hóa dạng text hoặc chuỗi định danh dài.

Ví dụ:

- `AAAAAAAAAAAAAAAAAAAAAAAA` có cấu trúc lặp rõ ràng nên entropy ký tự rất thấp.
- `ABABABABABABABABABABABAB` có hai ký tự xuất hiện đều nhau; entropy ký tự vẫn thấp dù chuỗi dài.
- Một chuỗi giả dài chứa nhiều ký tự phân bố khá đều có thể có entropy cao hơn, nhưng **chưa chứng minh** đó là token bí mật.
- Hash của một file công khai cũng có thể trông ngẫu nhiên. Hash **không tự** là credential.
- Số giấy tờ định danh có định dạng chặt, số điện thoại và địa chỉ email có thể có entropy thấp hơn nhưng vẫn là dữ liệu cần phân loại và bảo vệ.

Điểm cốt lõi:

> **Entropy cao là tín hiệu cần điều tra; entropy thấp không phải bằng chứng dữ liệu an toàn.** Máy quét nên xuất một *candidate finding* kèm lý do và độ tin cậy thay vì biến một con số thành quyết định cho phép chia sẻ.

### Ví dụ mục tiêu nghiệp vụ

Đội phát triển muốn biết một thay đổi mã nguồn hoặc cấu hình có vô tình để lộ API key vào repository, CI log hoặc bộ dữ liệu kiểm thử không. Detector dùng:

1. Từ khóa trường như `api_key`, `secret`, `access_token`.
2. Đặc trưng định dạng/prefix của các token đã biết khi có detector chuyên biệt.
3. Entropy của phần giá trị trong ngữ cảnh.
4. Những loại trừ hợp lệ như placeholder giả, checksum hoặc test fixture đã đăng ký.
5. Quyết định kiểm tra tiếp theo: **chặn đường xuất khi rủi ro đủ cao**, chuyển review, hoặc tiếp tục phân tích mà không ghi lại raw secret.

Detector là **một mắt xích** của quản trị dữ liệu, không thay cho kiểm soát secret trong vault, IAM, rotation, review bảo mật hoặc phân loại theo mục đích.

## 2. Shannon entropy: công thức và cách hiểu

Với chuỗi gồm các ký hiệu thuộc bảng chữ cái đang xét, gọi `p(c)` là tỷ lệ xuất hiện của ký tự `c`. **Shannon entropy thực nghiệm theo ký tự** được ước lượng:

\[
H(X)=-\sum_{c\in\mathcal A} p(c)\log_2 p(c)
\]

Trong đó:

- `\mathcal A` là tập các ký tự khác nhau quan sát trong chuỗi;
- `p(c) = count(c)/N`, với `N` là tổng số ký tự;
- logarithm cơ số 2 giúp giá trị có đơn vị **bit/ký tự** (*bits per character*);
- các ký tự không xuất hiện có xác suất bằng 0 và không đóng góp vào tổng.

### Ví dụ tính tay

| Chuỗi | Tần suất ký tự | Entropy thực nghiệm | Điều có thể kết luận |
| --- | --- | --- | --- |
| `AAAA` | A: 4/4 | `0` bit/ký tự | Không có biến thiên ký tự trong mẫu |
| `ABAB` | A: 2/4, B: 2/4 | `1` bit/ký tự | Hai ký tự xuất hiện đều |
| `AABC` | A: 2/4, B: 1/4, C: 1/4 | `1,5` bit/ký tự | Phân bố ít đều hơn bốn ký tự khác nhau |
| `ABCD` | A/B/C/D: mỗi ký tự 1/4 | `2` bit/ký tự | Cả bốn ký tự xuất hiện đều; chưa chứng minh nguồn sinh ngẫu nhiên |

Với `AABC`:

\[
H=-\left(\frac12\log_2\frac12 + 2\cdot\frac14\log_2\frac14\right)
=1{,}5\text{ bit/ký tự}
\]

**Lưu ý:** đây là entropy **ước lượng từ tần suất ký tự của một mẫu**, không phải phép đo trực tiếp số bit bí mật của giá trị. Chuỗi `ABCD` có H = 2 bit/ký tự, nhưng nếu attacker biết chính xác chuỗi là “ABCD”, giá trị đó không còn bất định hay khả năng bảo mật nào.

### Giới hạn theo bảng chữ cái

Nếu ký tự được chọn trong bảng gồm `K` phần tử và phân bố đều lý tưởng, entropy tối đa theo ký tự là:

\[
H_{max}=\log_2 K
\]

| Bảng ký tự giả định | `K` | Entropy tối đa lý tưởng | Ghi chú |
| --- | ---: | ---: | --- |
| Chữ số thập phân | 10 | `log₂(10) ≈ 3,32` bit/ký tự | Chuỗi số dài không mặc nhiên là secret |
| Ký tự hex | 16 | `4` bit/ký tự | Nhiều digest/checksum cũng có phân bố gần đều |
| Base64 cổ điển, bỏ qua padding | 64 | `6` bit/ký tự | Padding và dữ liệu nguồn ảnh hưởng phân bố |
| Hai ký tự A/B | 2 | `1` bit/ký tự | Độ dài không tăng H nếu cấu trúc lặp |

Một token hex dài không thể có entropy ký tự lớn hơn 4 bit/ký tự trong mô hình chỉ gồm 16 ký tự hex. Do đó, **ngưỡng 4,8 bit/ký tự áp cho mọi loại chuỗi sẽ bỏ sót toàn bộ họ hex**, dù token được sinh ngẫu nhiên thật.

## 3. Những điều entropy không chứng minh được

### 3.1. Không chứng minh chuỗi là secret

Các đối tượng sau có thể có entropy cao nhưng không phải secret:

- Hash/checksum công khai của file hoặc commit.
- UUID, mã đối tượng dài hoặc mã sản phẩm được sinh tự động.
- Base64 của ảnh, tài liệu công khai hoặc dữ liệu nén.
- Một tập ký tự do bộ sinh dữ liệu kiểm thử tạo ra.
- Chuỗi rút gọn từ nội dung đã được mã hóa theo một định dạng có thể công khai.

Nếu tự động gắn `RESTRICTED` cho tất cả, hệ thống sẽ sinh nhiều **false positive**, tốn công review hoặc chặn nhầm quy trình hợp lệ.

### 3.2. Không chứng minh dữ liệu có entropy thấp là an toàn

Mật khẩu yếu như `password123` là một **credential** dù có entropy ký tự thấp và dễ đoán. Số điện thoại, ID cá nhân, tên, ngày sinh, địa chỉ hay số tài khoản có thể có mẫu định dạng rõ ràng nhưng vẫn là dữ liệu có khả năng định danh hoặc gây hại nếu tiết lộ.

Do đó, **PII/identity detection** phải kết hợp data category, schema, regex có ngữ cảnh, validator và đánh giá nghiệp vụ. Entropy là một tín hiệu bổ trợ, không thay thế các detector riêng của dữ liệu định danh, tài chính hoặc nội dung nhạy cảm.

### 3.3. Không đo trực tiếp độ an toàn mật mã

**Độ mạnh của secret** phụ thuộc nguồn sinh, độ dài, entropy của *quá trình sinh*, khả năng dự đoán, phạm vi sử dụng và cách bảo vệ khóa. Một chuỗi có phân bố ký tự gần đều vẫn có thể được sinh bằng thuật toán đoán được hoặc trích từ một danh sách nhỏ.

Ngược lại, một chuỗi ciphertext/digest có entropy ký tự cao không chứng minh thuật toán mã hóa, quản lý khóa hay hệ thống xác thực an toàn. DLP không nên dùng `H > t` như “kiểm định mật mã”.

### 3.4. Không biến dữ liệu thành anonymous

Hash hoặc token có vẻ ngẫu nhiên có thể **liên kết các bản ghi về cùng một người**. Bảng mapping giữa mã giả và danh tính thật hoặc khả năng đối chiếu với nguồn khác có thể tồn tại. Một giá trị `H = 5` bit/ký tự không có ý nghĩa chứng minh rằng dữ liệu đã ẩn danh.

Trong quyết định phân loại, phải xét **mục đích, khả năng tái định danh, quyền, ngữ cảnh và dữ liệu dẫn xuất**, không suy ra trực tiếp từ entropy.

## 4. Đo entropy trên đơn vị nào?

Một tài liệu dài có thể chứa hàng nghìn ký tự tiếng Việt bình thường và **một token bí mật dài 40 ký tự**. Nếu tính entropy cho toàn bộ tài liệu, điểm của token bị trộn với nội dung khác và có thể không nổi bật.

Các độ hạt cần lựa chọn:

| Cấp tính | Lợi ích | Hạn chế |
| --- | --- | --- |
| **Toàn file/document** | Có thể phát hiện file có cấu trúc tổng thể khác thường | Bỏ sót secret ngắn nằm trong text; file nén thường nhiễu |
| **Một trường JSON/YAML/DB** | Có tên trường và schema giúp hiểu ngữ cảnh | Text chứa nhiều token khác nhau cần phân tích sâu hơn |
| **Candidate token** | Phù hợp phát hiện key, access token, secret nằm trong văn bản | Candidate extraction có thể bỏ sót định dạng lạ |
| **Sliding window** | Tìm đoạn ngẫu nhiên trong chuỗi dài | Nhiều cửa sổ, dễ tăng false positive; mất ngữ cảnh |
| **Chunk/trang OCR** | Phát hiện giá trị trong tài liệu phi cấu trúc | OCR sai ký tự, nối dòng hoặc thêm khoảng trắng |
| **Dòng log/event** | Gắn với field name, service, endpoint, loại sự kiện | Log có thể chứa nhiều thuộc tính không cùng loại |

**Thực hành hợp lý:** bắt đầu từ schema hoặc token candidate; dùng sliding window trong một số nguồn khó parse khi có căn cứ và giới hạn tài nguyên. Tránh kết luận từ entropy của toàn bộ file mà bỏ qua cấp trường.

### Chuẩn hóa và mã hóa cần thận trọng

Phải chỉ rõ đang tính entropy trên:

- **Ký tự Unicode**: ví dụ văn bản tiếng Việt với dấu có thể được biểu diễn bằng nhiều code point.
- **UTF-8 bytes**: một ký tự có dấu có thể chiếm nhiều byte; kết quả bit/byte **không trực tiếp so sánh** với bit/ký tự.
- **Chuỗi sau decode Base64/hex**: cần biết dữ liệu đầu ra là văn bản, bytes nén hay cấu trúc khác.
- **Chuỗi đã loại padding/whitespace**: thay đổi dữ liệu đầu vào nên ảnh hưởng phép đo.

Ví dụ `"ế"` có thể được biểu diễn theo các dạng Unicode khác nhau. Nếu detector đặt ngưỡng trên byte UTF-8 nhưng so với cấu hình dùng cho ký tự ASCII, kết quả dễ bị hiểu sai. Khi chuẩn hóa, cần lưu **phiên bản và quy tắc xử lý**; không làm mất giá trị gốc khi đối chiếu, và tuyệt đối không đưa raw secret vào bằng chứng báo cáo.

## 5. Candidate extraction trước khi tính entropy

**Candidate extraction** là bước chọn những đoạn đáng đánh giá. Một bộ phát hiện tốt không tính H mù cho mọi chuỗi trong hệ thống; nó kết hợp tín hiệu từ **vị trí, loại field, mẫu định dạng và ngữ cảnh**.

### Nguồn candidate

1. **Tên trường:** `api_key`, `secret`, `client_secret`, `authorization`, `session_token`, `private_key`, `password`.
2. **Dấu hiệu định dạng:** token có prefix/suffix đặc thù, chuỗi hex dài, Base64/Base64URL, bearer token hoặc cấu trúc secret của provider được hỗ trợ.
3. **Vị trí xuất hiện:** tệp cấu hình, biến môi trường, CI/CD output, source code, log, HTTP header, body hoặc file đính kèm.
4. **Kiểu dữ liệu/schema:** field được khai là `credential`, `token`, `identity_number` hoặc nhãn phân loại đã gắn.
5. **Ngữ cảnh xung quanh:** chuỗi ngay sau `Authorization:`, cặp key-value hoặc thông báo lỗi chứa cấu hình kết nối.
6. **Nguồn gốc:** giá trị đến từ secret manager, công cụ tạo token, tài liệu công khai hay tập fixture được phê duyệt.

Không cho rằng chuỗi gần từ `key` chắc chắn là bí mật: `primary_key` trong database thường mô tả khóa dữ liệu, `keyboard` không liên quan credential. Ngược lại, key có thể bị bỏ sót nếu được đặt dưới tên `value` hoặc nằm trong một văn bản phi cấu trúc.

### Những cấu trúc cần bộ nhận diện riêng

- **Private key/PEM**: cấu trúc và delimiter đáng tin hơn entropy đơn thuần.
- **Token theo định dạng provider**: nếu có tài liệu về prefix/độ dài/đặc trưng, detector chuyên biệt có thể tốt hơn ngưỡng chung.
- **JWT**: thường có cấu trúc segment; một JWT **không mặc nhiên là secret**, song bearer token có thể mang quyền sử dụng. Phải đánh giá theo ngữ cảnh, không ghi nguyên token khi điều tra.
- **Password field**: phải bảo vệ theo chức năng ngay cả khi giá trị ngắn hoặc dự đoán được.
- **Mã định danh cá nhân**: dùng schema và validator định dạng phù hợp; entropy thường không phải tín hiệu chính.
- **Ảnh/PDF/scan**: cần parser/OCR để tìm candidate trong nội dung; parser thất bại không có nghĩa dữ liệu an toàn.

## 6. Ngưỡng entropy không nên dùng một giá trị toàn cục

Một sai lầm phổ biến là cấu hình `entropy > 4.0` cho mọi chuỗi rồi kết luận “đã tìm đủ secret”. Ngưỡng phải được thiết kế theo **họ candidate, độ dài, bảng ký tự và nguồn**.

Ví dụ khung thử nghiệm:

| Họ candidate | Tín hiệu cần xét | Rủi ro khi dùng ngưỡng chung |
| --- | --- | --- |
| Hex dài | Độ dài, `0-9a-f`, ngữ cảnh field, checksum vs key | Entropy tối đa hex chỉ khoảng 4 bit/ký tự |
| Base64/Base64URL | Ký tự được phép, độ dài, padding, cấu trúc, bối cảnh | File nén/ảnh mã Base64 dễ bị gắn nhầm |
| Chữ-số-ký hiệu hỗn hợp | Độ dài, cấu trúc token, context | Build artifact hoặc chuỗi giả có thể giống secret |
| UUID/hash | Format và mục đích sử dụng | Nhiều ID/hash có entropy cao nhưng không cấp quyền |
| Mật khẩu do người dùng tạo | Chức năng của field, loại secret | Entropy theo ký tự không đáng tin để xác định độ mạnh/nhạy cảm |
| Identity number | Schema, country/context, checksum khi có | Entropy thấp vẫn cần bảo vệ và áp chính sách |
| OCR/free text | Vùng, độ tin cậy parser, ngôn ngữ, cấu trúc | Dính dấu/khoảng trắng, lỗi OCR làm biến dạng candidate |

Các con số như **3,5 bit/ký tự cho hex dài** hoặc **4,3 bit/ký tự cho Base64 dài** đôi khi được sử dụng làm điểm khởi đầu thử nghiệm trong mã minh họa, nhưng **không phải ngưỡng chuẩn hay khuyến nghị áp thẳng vào production**. Cần lấy tập dữ liệu giả/đã được phép dùng, có nhãn thực tế, rồi đo precision/recall và độ ổn định theo nguồn.

### Ngưỡng tương quan với độ dài

Entropy ký tự ước lượng từ chuỗi 4 ký tự kém ổn định hơn từ chuỗi 40 ký tự. Với `N` ký tự, số ký tự phân biệt quan sát được tối đa là `N`, nên H thực nghiệm bị giới hạn bởi `log₂(N)`, ngay cả khi bảng ký tự nguồn lớn. Ví dụ chuỗi 4 ký tự không thể có H thực nghiệm trên 2 bit/ký tự.

Bởi vậy, detector nên:

- Đặt **độ dài tối thiểu** cho từng họ candidate, trừ các cấu trúc đặc thù có bằng chứng riêng.
- Phân tích độ dài bên cạnh entropy; không dùng duy nhất H.
- Tránh so sánh thẳng bit/ký tự với bit/byte.
- Đối chiếu test set có cả short token, non-ASCII, prefix, padding, mã lặp và nội dung nén.
- Theo dõi khi nhà cung cấp đổi định dạng token hoặc ứng dụng đổi schema.

## 7. Chấm điểm nhiều tín hiệu thay vì quy tắc đơn

Một thiết kế thực tế có thể dùng **score hoặc policy kết hợp**:

| Tín hiệu | Ví dụ | Giá trị khi phân loại |
| --- | --- | --- |
| `context` | Field `client_secret`, HTTP Authorization header | Có thể rất mạnh dù entropy thấp |
| `format` | Prefix provider hợp lệ hoặc cấu trúc private key | Giảm false positive khi kết hợp ngữ cảnh |
| `entropy` | Candidate có phân bố ký tự cao đối với họ của nó | Bổ trợ phát hiện chuỗi ngẫu nhiên không có prefix |
| `length` | Candidate đủ dài | Tránh kết luận từ mẫu quá ngắn |
| `schema_label` | Field được khai là credential/PII | Tăng độ tin cậy dựa trên metadata có thẩm quyền |
| `source` | Secret manager, config, CI log, fixture | Điều chỉnh ưu tiên và rủi ro xuất |
| `validator` | Bộ kiểm tra định dạng hoặc tính hợp lệ | Có thể xác nhận cấu trúc, không nên thử token thật với dịch vụ bên ngoài không được phép |
| `allowlist` | Giá trị giả/tập test đã đăng ký chính thức | Giảm cảnh báo thừa, cần chống lạm dụng |
| `lineage` | Output từ trường nguồn đã phân loại | Tránh hạ nhãn khi chuỗi bị đổi dạng |

Không được biến **allowlist** thành “bỏ qua mọi chuỗi của repository X”. Một thay đổi trong test fixture hoặc một file công khai vẫn có thể chứa secret thật. Chỉ loại trừ theo **phạm vi nhỏ, lý do, người duyệt và hiệu lực**, đồng thời giữ các detector mạnh khác.

### Gợi ý luồng quyết định

- **Confirmed sensitive by schema/context:** áp bảo vệ phù hợp ngay cả khi entropy thấp; nếu có nguy cơ rò rỉ, kích hoạt quy trình xử lý.
- **High-confidence candidate:** ngăn xuất/publish theo chính sách và yêu cầu xác minh an toàn.
- **Medium-confidence candidate:** gắn `REVIEW_REQUIRED`, hạn chế xuất dữ liệu, không tự công khai.
- **Low-confidence artifact:** có thể ghi metadata thống kê để cải tiến detector, nhưng không tự hạ nhãn nguồn.
- **Parser error/missing label:** đưa vào kênh kiểm tra bổ sung theo mức rủi ro; không suy “không tìm thấy” thành “không có dữ liệu nhạy cảm”.

**Review state** và **classification label** là hai chiều độc lập: `REVIEW_REQUIRED` không phải nhãn thấp hơn `PUBLIC`.

## 8. Kiến trúc pipeline phát hiện entropy

```mermaid
flowchart TD
  A["Nguồn: repo, DB, API, log, tài liệu, object"] --> B["Xác định activity/purpose, owner, scope"]
  B --> C["Parser và field/token extraction có giới hạn"]
  C --> D["Schema, pattern, prefix, context detectors"]
  C --> E["Entropy detector theo họ candidate"]
  D --> F["Kết hợp tín hiệu + provenance + policy"]
  E --> F
  F --> G{"Đủ cơ sở cho kết luận?"}
  G -- "Known sensitive" --> H["Bảo vệ/label; chặn egress nếu trái policy"]
  G -- "Uncertain" --> I["REVIEW_REQUIRED, giới hạn chia sẻ"]
  G -- "No hit" --> J["Không đổi nhãn nguồn; kiểm tra detector khác"]
  H --> K["Audit metadata không chứa raw secret"]
  I --> K
  J --> K
  K --> L["Metrics, calibration, review và cải tiến detector"]
  H --> M["Masking, retention, bản sao, xóa theo policy"]
  I --> M
```

Một điểm quan trọng: scanner có thể đọc dữ liệu rất nhạy cảm để phân loại. Bản thân **scan job, worker memory, queue, metrics và hệ thống lưu bằng chứng** phải được quản lý như một hoạt động xử lý có mục đích, quyền, nơi nhận và retention rõ ràng.

### Những vị trí triển khai thường gặp

| Vị trí | Mục tiêu | Lưu ý |
| --- | --- | --- |
| Pre-commit/CI | Cảnh báo credential lọt vào source hoặc artifact | Không in raw secret lên build log; có đường xử lý false positive |
| DLP tại API/egress | Ngăn dữ liệu nhạy cảm rời ranh giới trái chính sách | Kiểm tra payload sau transform và trước khi gửi |
| Data catalog/inventory | Gợi ý loại dữ liệu và nhãn cho field/table | Có thể quét metadata/mẫu được phép, không lạm dụng copy dữ liệu thật |
| Object storage/file scan | Phát hiện file hoặc attachment chứa secret | Kiểm soát parser/OCR, chi phí và quyền đọc |
| Log pipeline | Ngăn token xuất hiện trong monitoring | Ưu tiên lọc trước điểm xuất; không dựa vào quét sau thu thập |
| ETL/warehouse | Phát hiện cột ID/token mới sau JOIN/transform | Lineage, field-level checks và kiểm soát bản sao |
| AI/OCR/RAG pipeline | Phát hiện token/PII trong prompt, output, chunk | Kiểm soát dữ liệu gốc, quyền retrieval và việc gửi provider |

Chỉ sử dụng scanner sau khi dữ liệu đã được gửi sang vendor là **quá muộn** để bảo vệ điểm xuất. Nơi thực thi policy phải nằm trước ranh giới cần kiểm soát; scanner ở đích chỉ là biện pháp phát hiện bổ sung.

## 9. Mã Python minh họa tính Shannon entropy

Ví dụ sau chỉ sử dụng **chuỗi giả**, không đọc file thật hoặc tải dữ liệu tới dịch vụ bên ngoài. Đơn vị được đo là **bit trên ký tự Python** (Unicode code point), không phải độ mạnh của secret.

```python
import math
from collections import Counter


def shannon_entropy(text: str) -> float:
    """Entropy thuc nghiem theo ky tu, don vi bit/ky tu."""
    if not text:
        return 0.0

    counts = Counter(text)
    n = len(text)

    return -sum(
        (freq / n) * math.log2(freq / n)
        for freq in counts.values()
    )


samples = (
    "AAAA",
    "ABAB",
    "AABC",
    "ABCD",
)

for value in samples:
    # Chỉ dùng dữ liệu test giả, không in giá trị credential thực.
    print("length=", len(value), "H=", round(shannon_entropy(value), 3))

# Kỳ vọng H lần lượt: 0.0, 1.0, 1.5, 2.0
```

### Những điều phải ghi trong test

- Đơn vị tính (Unicode character hay byte), quy tắc chuẩn hóa và phiên bản thuật toán.
- Cách xác định candidate, xử lý padding/prefix và độ dài tối thiểu.
- Test case có ký tự lặp, bảng chữ cái nhỏ, Base64, hex, Unicode và đoạn rất ngắn.
- Cách đối chiếu dữ liệu thật nếu được cấp phép: giữ quyền, không copy raw secret vào test report.
- Độ chính xác và độ bao phủ theo nguồn/loại dữ liệu, không chỉ kiểm tra bốn ví dụ toán học.

Nếu muốn đánh giá bytes, phải đổi hẳn cách đếm thành từng byte `0..255` và nhãn kết quả `bit/byte`. **Không** giữ ngưỡng ký tự khi đổi sang bytes mà không hiệu chỉnh.

## 10. Ví dụ detector kết hợp entropy và ngữ cảnh

Pseudocode dưới đây nhằm cho thấy **logic phân luồng**, không phải một bộ quét secret đầy đủ. Những ngưỡng trong code là **giá trị minh họa để viết unit test**, không dùng ngay cho dữ liệu production.

```python
import re

SECRET_FIELD_HINTS = (
    "password", "secret", "api_key", "access_token",
    "session_token", "private_key", "credential"
)

HEX = re.compile(r"[0-9a-fA-F]+")
B64 = re.compile(r"[A-Za-z0-9+/]+={0,2}")


def entropy_hint(value: str, family: str) -> bool:
    """Return a review hint, not a final classification."""
    n = len(value)
    h = shannon_entropy(value)

    if family == "hex":
        return n >= 24 and HEX.fullmatch(value) is not None and h >= 3.5

    if family == "base64":
        return n >= 24 and B64.fullmatch(value) is not None and h >= 4.3

    return n >= 24 and h >= 4.0


def assess_field(field_name: str, value: str, family: str) -> dict:
    # Đầu vào đến từ workflow được phép; không gửi giá trị ra log.
    reasons = []

    if any(hint in field_name.lower() for hint in SECRET_FIELD_HINTS):
        reasons.append("SENSITIVE_FIELD_CONTEXT")

    if entropy_hint(value, family):
        reasons.append("ENTROPY_CANDIDATE")

    # Không trả về value hoặc trích dẫn nguyên văn.
    return {
        "status": "REVIEW_REQUIRED" if reasons else "NO_ENTROPY_FLAG",
        "reason_codes": reasons,
        "value_length": len(value),
        "entropy_bits_per_character": round(shannon_entropy(value), 2),
    }


# Chuỗi giả, không phải khóa thật:
example = assess_field("api_key", "DEMO_PLACEHOLDER_VALUE", "generic")
assert example["status"] == "REVIEW_REQUIRED"
```

**Diễn giải:** vì tên trường là `api_key`, detector chuyển review ngay cả khi giá trị là placeholder dễ đoán. Điều đó **không khẳng định placeholder là secret thật**; bước review sẽ phân biệt key thật, test fixture và nhầm tên field. Giá trị `NO_ENTROPY_FLAG` chỉ nói **không có tín hiệu từ hai phép kiểm trong ví dụ**, không phải “an toàn/public”.

### Giới hạn cố ý của ví dụ

- Hàm chưa đọc PEM, JWT, token có dấu gạch nối, Base64URL, secret đa dòng hoặc cấu trúc provider riêng.
- Nhận diện `family` ở production cần logic đáng tin cậy; không nên để người gửi dữ liệu tự khai loại để vượt quét.
- Không có validator độ đúng cấu trúc, không phát hiện PII có entropy thấp, chưa đánh giá repeat token, compression hay nguồn công khai.
- Không có timeout, chunking, limit scan, kiểm soát lỗi parser, cơ chế dedup hoặc đánh giá false positive; cần bổ sung khi triển khai thật.
- Phát hiện secret thật cần quy trình **cô lập, hạn chế quyền, thu hồi/rotate khi phù hợp**; không tự “xác minh” bằng cách thử đăng nhập với token.
- Trong production, không nên lưu entropy chi tiết cùng các đặc trưng khác nếu chúng vô tình làm lộ thông tin cấu trúc có thể bị lạm dụng; chỉ giữ metadata cần cho audit và hiệu chỉnh.

## 11. Bảng kiểm thử false positive và false negative

| Đầu vào giả lập | Entropy có thể cho tín hiệu gì? | Cách xử lý đúng |
| --- | --- | --- |
| `AAAAAAAAAAAAAAAAAAAAAAAA` | Thấp | Không kết luận public nếu field là password/secret |
| `ABABABABABABABABABABABAB` | Thấp | Không coi đây là bằng chứng dữ liệu không nhạy cảm |
| Hash công khai của file | Có thể cao | So cấu trúc, nguồn, vai trò; tránh chặn nhầm chỉ vì entropy |
| UUID ngẫu nhiên | Có thể cao | Đánh giá là identifier; có thể liên kết cá nhân nhưng không nhất thiết là secret |
| Base64 của ảnh công khai | Có thể cao | Dùng context, file type và parser; không tự coi là token |
| API key giả trong field `api_key` | Ngữ cảnh rất mạnh, entropy có thể thấp | Review, xác nhận fixture; không công bố giá trị thật nếu phát hiện |
| Mật khẩu yếu trong field `password` | Entropy ký tự có thể thấp | Vẫn là credential, bảo vệ theo loại dữ liệu |
| Số giấy tờ định danh | Có thể thấp/có định dạng | Dùng validator/PII detector, nhãn theo ngữ cảnh |
| OCR chứa token bị tách bởi khoảng trắng | Entropy token bị giảm hoặc candidate bị tách | Cải tiến parser/OCR và detector theo định dạng |
| Secret gắn prefix đặc thù | Có thể vượt hoặc không vượt ngưỡng | Ưu tiên bộ kiểm định format/context chuyên biệt |
| Tập mã giả liên kết với người qua mapping | Có thể cao | Quản lý như dữ liệu liên quan tới cá nhân, không coi anonymous |
| Chuỗi sinh ngẫu nhiên trong test fixture | Có thể cao | Allowlist hạn chế, có duyệt; tránh bỏ qua secret thật ở vùng đó |
| Log lỗi có `Authorization` header | Context mạnh | Cấm raw header tại nguồn, không chờ H cao |
| File PDF parser không đọc được | Không có candidate | Trạng thái không đủ bằng chứng; review hoặc OCR theo policy |

Bộ test cần có **ca âm** (không flag sai một chuỗi hợp lệ), **ca dương** (flag/khống chế đúng loại cần bảo vệ) và ca **không chắc chắn** (yêu cầu review). Không tối ưu để mọi test đều có quyết định nhị phân ngay lập tức.

## 12. Hiệu chỉnh và đo chất lượng detector

### Precision, recall và F1

Giả sử với một tập kiểm thử được gán nhãn đầy đủ, có:

- **TP**: ứng viên thực sự cần phát hiện được flag;
- **FP**: ứng viên không thuộc lớp mục tiêu nhưng bị flag;
- **FN**: ứng viên cần phát hiện nhưng bị bỏ sót;
- **TN**: ứng viên hợp lệ không bị flag.

Các chỉ số:

\[
Precision=\frac{TP}{TP+FP},\qquad
Recall=\frac{TP}{TP+FN}
\]

\[
F1=\frac{2\cdot Precision\cdot Recall}{Precision+Recall}
\]

Ví dụ minh họa, nếu detector flag 50 ứng viên trong đó 40 là đúng và bỏ sót 10 ứng viên khác, thì `Precision = 40/50 = 80%` và `Recall = 40/(40+10) = 80%`. Đây là **số liệu giả**, không phải mức hiệu năng của một sản phẩm cụ thể.

**Cẩn trọng:** định nghĩa “đúng” phải xác định trước (secret có thể dùng để truy cập? credential được đặt ở nơi không phù hợp? định danh cá nhân? dữ liệu có nhãn RESTRICTED?). Nếu thay đổi mục tiêu mà giữ nguyên dataset hoặc metric, kết quả sẽ gây hiểu nhầm.

### Theo dõi chất lượng theo từng họ

Không chỉ báo một precision/recall tổng. Phải phân tách theo:

- Hex, Base64, Base64URL, structured token, PEM và password context.
- Code/config, CI log, database, document, OCR, analytics event và AI prompt.
- Độ dài chuỗi, bảng ký tự và ngôn ngữ.
- Dữ liệu có cấu trúc, phi cấu trúc hoặc parser lỗi.
- Môi trường production, test, public repo và hệ thống nhà cung cấp.
- Dữ liệu gốc, dữ liệu dẫn xuất và các trường đã masking.

Một tỷ lệ false positive thấp trên repository code không có nghĩa scanner đã tốt trên PDF scan tiếng Việt. Cũng không nên giảm ngưỡng toàn hệ thống chỉ để đạt recall trên một tập test có cấu trúc token đơn giản.

### Cost và độ trễ

Quét mọi byte của file lớn hoặc từng message real-time có chi phí. Nên có **giới hạn kích thước, timeout, stream/chunk thích hợp, dedup fingerprint được bảo vệ, sampling ở nơi được phép và xử lý lỗi an toàn**. Với đầu ra nhiều dữ liệu, không đưa tất cả candidate vào hệ thống review rộng quyền; chỉ ghi metadata và liên kết tới tài sản được phân quyền.

## 13. Áp entropy detection vào phân loại dữ liệu

Trong hệ thống phân loại tự động, entropy thường tạo **một phát hiện** chứ không phải nhãn cuối cùng:

```text
Candidate:
  kind: possible_secret
  confidence: medium
  reason_codes: [HIGH_ENTROPY_HEX, CONFIG_FIELD_CONTEXT]
  asset_id: CONFIG-EXAMPLE
  field_path: settings.auth
  raw_value: <không lưu trong báo cáo>

Policy decision:
  review_status: REVIEW_REQUIRED
  provisional_restriction: limit_egress
  owner: application-security
  next_step: verify_and_remediate_securely
```

Nhãn như `CONFIDENTIAL` hay `RESTRICTED` (theo chính sách ví dụ) cần dựa vào **nội dung, khả năng dùng để truy cập, mục đích, rủi ro lộ và bối cảnh**, không chỉ entropy. Nếu detector phát hiện token có khả năng còn hiệu lực trong nơi công khai, ưu tiên xử lý sự cố theo chính sách tổ chức: hạn chế phơi lộ, xác minh an toàn, vô hiệu hóa/rotate khi cần và truy tìm các bản đã sao chép.

### Gợi ý ma trận xử lý

| Phát hiện | Trạng thái quản trị | Biện pháp cần cân nhắc |
| --- | --- | --- |
| Field được xác định chắc là secret | `CONFIRMED_SENSITIVE` hoặc trạng thái tương đương | Chặn log/export trái quyền, bảo vệ secret, xem xét rotation nếu đã lộ |
| Candidate entropy cao có context mạnh | `REVIEW_REQUIRED` / mức cảnh báo cao | Hạn chế xuất, review an toàn, giữ bằng chứng metadata |
| Candidate entropy cao ở hash công khai | Có thể `FALSE_POSITIVE` sau review | Ngoại lệ hẹp, có chủ sở hữu, lý do và hiệu lực |
| PII/ID có entropy thấp | Phân loại bằng detector PII riêng | Masking, tối thiểu hóa và quyền theo purpose |
| Parser lỗi hoặc thiếu label | `REVIEW_REQUIRED` | Không tự công khai, dùng phương pháp bổ sung |
| Candidate trong log/test/backup | Cần xác định bản sao và người nhận | Xử lý bản đã phát sinh, giới hạn truy cập và retention |

**Một secret thực sự bị lộ không được “sửa” bằng cách chỉ đổi label trong catalog.** Phải xử lý luồng phát tán, quyền truy cập, vị trí lưu, khả năng thu hồi và vòng đời của giá trị đó.

## 14. Minimization, masking và redaction sau khi phát hiện

Phát hiện token chỉ có giá trị nếu hệ thống có **hành động bảo vệ phù hợp**:

1. **Trước khi thu thập:** loại trường không phục vụ purpose; không đưa raw Authorization header vào log schema.
2. **Khi xử lý:** cấp quyền scan tối thiểu, không nhân bản candidate sang queue/debug file.
3. **Trước điểm xuất:** chặn hoặc redaction giá trị theo policy; không chờ đến khi vendor/processor đã nhận raw data.
4. **Khi hiển thị:** dùng masked view và quyền riêng cho raw/original.
5. **Khi lưu bằng chứng:** giữ `asset_id`, đường dẫn trường, loại phát hiện, mã lý do, thời điểm, policy version; không lưu raw giá trị trong ticket rộng quyền.
6. **Khi sửa và kết thúc:** kiểm kê nơi giá trị đã xuất hiện, log, cache, artifact, backup, test và bản sao của bên thứ ba; thực hiện xử lý theo chính sách.

### Phân biệt kỹ thuật

- **Masking:** che dữ liệu khi hiển thị, có thể vẫn giữ raw ở backend; không bảo vệ nếu API trả nguyên chuỗi.
- **Redaction:** loại bỏ giá trị khỏi bản được chia sẻ; cần kiểm tra text layer/metadata và object nhúng trong PDF/document.
- **Tokenization:** thay giá trị bằng token có mapping; vault/mapping phải bảo vệ và giới hạn mục đích.
- **Pseudonymization:** thay định danh nhưng giữ khả năng liên kết; không tự động anonymous.
- **Encryption:** bảo vệ khi lưu/truyền trong điều kiện phù hợp; người giải mã vẫn có thể đọc nếu được cấp quyền quá rộng.

Với **credential**, cách xử lý ưu tiên thường là **không log**, dùng secret manager/vault và giảm số hệ thống nhận được giá trị. Masking chỉ là lớp bổ sung khi cần biểu diễn trạng thái cho người vận hành.

## 15. Entropy detection trong log, backup và dữ liệu thử nghiệm

### Log và telemetry

Một request có thể chứa `Authorization`, cookie, token reset hoặc trường định danh. Trong quá trình lỗi, thư viện HTTP có thể ghi nguyên header/body. Nếu scanner chỉ hoạt động trên bản log **sau khi đã gửi tới monitoring**, nội dung đã vượt ranh giới.

Thiết kế ưu tiên:

- Xác định **allowlist trường log** tại nguồn: request ID, trạng thái, mã lỗi, thời gian, outcome, policy version.
- Loại bỏ/redact secret và dữ liệu cá nhân dư thừa trước khi đưa vào collector.
- Dùng entropy scanner như **bộ phát hiện thứ cấp** cho đường log ngoài dự kiến, không thay sanitizer.
- Kiểm thử cả debug mode, stack trace, error reporter, retry và tracing.
- Đặt quyền xem, export, retention, processor/subprocessor cho log theo nội dung có thể tồn tại.

### Backup và bản lưu trữ

File cấu hình, cơ sở dữ liệu hoặc log có thể được sao lưu nguyên vẹn, bao gồm candidate bí mật. Nếu cần xử lý một giá trị đã lộ, không giả định xoá trong source đồng nghĩa hết ở snapshot. Phải mô tả khả năng lưu bản sao, quyền restore, chu kỳ giữ, cách xử lý sau khôi phục và giới hạn kỹ thuật đã được phê duyệt.

Nếu phát hiện credential còn hiệu lực trong backup, biện pháp thu hồi/rotate phù hợp có thể giảm rủi ro bị dùng sai, nhưng vẫn cần quản lý bản sao và thực hiện nghĩa vụ lưu/xóa theo policy.

### Dữ liệu test/staging

Tập test nên dùng **synthetic credentials** và giá trị giả được đánh dấu rõ, không dùng API key còn hiệu lực hoặc dữ liệu production. Điều này cho phép hiệu chỉnh detector mà không phải giữ credential thật trong bộ kiểm thử hoặc CI log.

Nếu một test fixture cố ý chứa chuỗi ngẫu nhiên để kiểm tra entropy, nên đăng ký **ngoại lệ hẹp theo asset + phiên bản + mục đích**; tránh tạo một allowlist rộng để bỏ qua tất cả giá trị ngẫu nhiên của thư mục test.

## 16. Derived data và AI/RAG: tín hiệu entropy không đủ

Ở các pipeline dữ liệu dẫn xuất, entropy detection có những trường hợp đặc biệt:

| Luồng | Dữ liệu có thể xuất hiện | Vì sao entropy một mình không đủ |
| --- | --- | --- |
| OCR tài liệu | Số giấy tờ, mã QR, chữ bị nhận sai | Định danh có thể entropy thấp, OCR làm lệch candidate |
| ASR/transcript | Người nói đọc token, số điện thoại hoặc mã hồ sơ | Cần ngữ cảnh, cấu trúc và độ tin cậy nhận dạng |
| Chunking/RAG | Nội dung tài liệu, code snippets, access token | Chunk có thể chia cắt secret và làm mất context |
| Embedding | Vector số từ nội dung nhạy cảm | Không thể phân loại vector chỉ bằng entropy ký tự |
| AI summary | Token, định danh hoặc thông tin suy luận từ nguồn | Có thể tái hiện nội dung nhạy cảm hoặc tạo thông tin mới |
| Prompt/tool call | Dữ liệu gốc gửi tới model/provider | Kiểm tra quyền và giảm dữ liệu **trước** khi gửi |
| AI output/cache | Tóm tắt hoặc câu trả lời có dữ liệu mật | Kiểm tra output/retention, không chia sẻ cache chéo tenant |
| Synthetic test data | Chuỗi giả ngẫu nhiên hoặc gần định dạng key thật | Phân biệt fixture, vẫn kiểm tra nguy cơ key thật bị trộn vào |

### Ví dụ luồng RAG an toàn

```mermaid
flowchart TD
  DOC["Tài liệu/code có source label và ACL"] --> EXTRACT["Parser / OCR và candidate extraction"]
  EXTRACT --> SCAN["Pattern + context + entropy detectors"]
  SCAN --> CLASS["Review/label; tránh log raw candidate"]
  CLASS --> INDEX["Index: source ID, tenant, policy, version"]
  USER["User + workflow/purpose"] --> AUTH["Xác thực và phân quyền retrieval"]
  AUTH --> FILTER["Lọc chunk theo ACL, tenant và purpose"]
  INDEX --> FILTER
  FILTER --> PROMPT["Prompt tối thiểu tới model/provider được duyệt"]
  PROMPT --> OUT["Kiểm tra output, source và nhãn"]
  OUT --> CACHE["Cache có scope và retention phù hợp"]
  INDEX --> LIFE["Theo dõi sửa/xóa nguồn, reindex và quyền"]
  CACHE --> LIFE
```

Nếu chunk mất metadata quyền, một H thấp hoặc việc không phát hiện secret **không cấp phép cho chunk đó** được đưa vào prompt. Phân quyền dựa trên asset nguồn phải được áp trước retrieval. Khi nguồn bị nâng nhãn, thu hồi quyền hoặc xóa, cần kiểm tra và cập nhật chunk/index/cache liên quan theo lineage.

## 17. Quy trình phản ứng với một phát hiện rủi ro cao

Giả sử CI pipeline báo candidate có vẻ là credential trong file cấu hình được đưa vào artifact công khai. Quy trình nên đảm bảo **giảm rủi ro trước khi thảo luận nội dung chi tiết**:

1. **Xác định bối cảnh:** nơi phát hiện, owner, trường/path, dự án, người nhận, thời điểm và dấu hiệu entropy/context; không chép raw giá trị vào ticket.
2. **Đánh giá bằng chứng an toàn:** kiểm tra trong môi trường và quyền hợp lệ, xác định secret thật, fixture hay mã không cấp quyền; tránh thử credential với dịch vụ ngoài khi chưa có thẩm quyền.
3. **Hạn chế tiếp tục xuất:** chặn publish, sửa code/config/log schema, thu hẹp quyền hoặc dừng tích hợp tùy rủi ro.
4. **Nếu có khả năng lộ credential thật:** phối hợp owner/security xử lý theo quy trình sự cố; thu hồi/rotate hoặc vô hiệu hóa phù hợp, đánh giá dấu hiệu lạm dụng.
5. **Lần theo bản sao:** repository history, artifact, CI log, monitoring, ticket, backup, môi trường test và bản đã gửi provider.
6. **Phân tích nguyên nhân:** vì sao secret xuất hiện trong code/log, detector nào bỏ sót, policy nào chưa cưỡng chế?
7. **Xác nhận khắc phục:** test lại detector, secret scanning, log sanitizer và egress gate bằng dữ liệu giả; cập nhật inventory và retention.
8. **Ghi bằng chứng tối thiểu:** mã finding, scope, owner, hành động, trạng thái, phiên bản rule, kết quả kiểm tra; không giữ raw secret quá mức cần thiết.

Nếu candidate chỉ là hash của file công khai, có thể đóng như false positive **sau khi xác nhận** và ghi lý do, phạm vi ngoại lệ. Không xóa mọi cảnh báo cùng loại hoặc hạ ngưỡng toàn hệ thống chỉ để “dọn dashboard”.

## 18. Governance: nhãn, mục đích, owner và retention

Một finding entropy nên liên kết với **data inventory và processing activity**, không trở thành một bảng cảnh báo tách biệt:

| Metadata | Ví dụ giá trị | Vai trò |
| --- | --- | --- |
| `finding_id` | `ENT-EXAMPLE-001` | Định danh việc phát hiện |
| `asset_ref` | `CONFIG-ASSET-EXAMPLE` | Truy về tài sản/cấp quyền |
| `field_path` | `app.auth.client_secret` | Xác định vị trí mà không ghi raw secret |
| `candidate_family` | `generic_token` hoặc `hex` | Chọn detector/ngưỡng phù hợp |
| `signal_reasons` | `FIELD_CONTEXT`, `ENTROPY_CANDIDATE` | Giải thích được vì sao bị flag |
| `estimated_entropy` | Bit/ký tự, version thuật toán | Bổ trợ hiệu chỉnh, không là nhãn cuối |
| `classification_ref` | Mức nhãn theo chính sách | Kết nối quyền và xử lý dữ liệu |
| `activity_id` | Mục đích đã duyệt | Ngăn dùng dữ liệu ngoài mục đích |
| `review_status` | `REVIEW_REQUIRED` | Trạng thái xử lý cảnh báo |
| `owner` | Nhóm app/security/data | Có người chịu trách nhiệm |
| `egress_impact` | CI artifact, logging, API | Xác định nơi dữ liệu có thể bị lộ |
| `retention_ref` | Chính sách lưu chứng cứ | Ngăn giữ secret trong công cụ quét |
| `rule_version` và `evidence_ref` | Version và ID bằng chứng | Kiểm chứng quyết định khi rule đổi |

Điều cần giữ lại là **bằng chứng về quyết định**, không phải chính giá trị nhạy cảm. Dữ liệu chứa secret phải được tiếp tục phân loại theo rủi ro và mục đích thực tế; việc chuyển alert sang `CLOSED` không tự hạ nhãn file nguồn.

### Ví dụ cấu hình chính sách giả lập

```yaml
detector_policy:
  name: entropy-assisted-secret-review
  version: 1
  candidate_sources:
    - config_fields
    - approved_ci_artifacts
    - authorized_data_catalog_samples

  signal_types:
    - schema_and_context
    - structured_format
    - family_specific_entropy
    - lineage

  # Minima và thresholds phải hiệu chỉnh theo test corpus.
  family_examples:
    hex:
      min_length_for_entropy_hint: 24
      sample_threshold_bits_per_character: 3.5
    base64:
      min_length_for_entropy_hint: 24
      sample_threshold_bits_per_character: 4.3

  decision:
    known_secret_context: "REVIEW_REQUIRED"
    high_confidence_candidate: "LIMIT_EGRESS_AND_REVIEW"
    missing_label_or_parser_error: "REVIEW_REQUIRED"
    no_entropy_flag: "DO_NOT_ASSUME_PUBLIC"

  evidence:
    raw_candidate_in_log: false
    require_owner: true
    require_rule_version: true
    allowlist_requires_approval: true

  lifecycle:
    review_retention_ref: "SECURITY-FINDING-RETENTION"
    linked_asset_retention_ref: "ASSET-SPECIFIC-POLICY"
```

Đây là **mẫu minh họa**, không phải configuration chuẩn của một scanner thương mại. Các ngưỡng không phải chuẩn ngành. Khi triển khai cần đối chiếu thuật toán đếm, corpus, false positive/negative, quyền scanner và tình huống dữ liệu thực tế.

## 19. Những lỗi phổ biến

1. **Dùng duy nhất ngưỡng H để quyết định dữ liệu có nhạy cảm không.** Có false positive với hash/file nén và false negative với PII/password yếu.
2. **Dùng cùng một ngưỡng cho hex, Base64 và Unicode.** Bảng ký tự có entropy tối đa khác nhau.
3. **Tính entropy toàn bộ file thay vì candidate.** Secret bị hòa vào nội dung lớn.
4. **Không xét độ dài mẫu.** Entropy thực nghiệm trên chuỗi ngắn dễ gây sai lệch.
5. **Nhầm bit/ký tự với bit/byte hoặc độ mạnh mật mã.** Các đơn vị và mục tiêu khác nhau.
6. **Coi hash hoặc token có vẻ ngẫu nhiên là anonymous.** Mapping và dữ liệu liên kết vẫn có thể định danh.
7. **Chỉ dùng detector trên code repository.** Quên log, CI artifact, API, backup, tài liệu scan, DB, OCR và prompt.
8. **Ghi raw secret vào báo cáo phát hiện.** Scanner tạo thêm kho rủi ro.
9. **Dùng allowlist quá rộng.** Bỏ qua một secret thật chỉ vì nó nằm trong thư mục test hoặc có pattern giống fixture.
10. **Không phân biệt trạng thái review với nhãn.** `NO_ENTROPY_FLAG` không phải `PUBLIC`.
11. **Chặn mọi chuỗi entropy cao không có đường review.** Gây gián đoạn do UUID, digest và artifact hợp lệ.
12. **Tin rằng TLS hoặc masking ở đích xử lý rò rỉ.** Raw secret đã rời khỏi ranh giới kiểm soát.
13. **Không định nghĩa purpose và owner cho scanner.** Quét hoặc sao chép dữ liệu rộng quyền mà không có căn cứ nghiệp vụ.
14. **Không tính đường dẫn xuất.** OCR text, RAG chunk, cache và debug log còn dữ liệu nguồn sau khi file bị sửa/xóa.
15. **Không hiệu chỉnh và đo drift.** Định dạng token, schema và nguồn tài liệu thay đổi làm giảm độ bao phủ.
16. **Dùng entropy để đánh giá sức mạnh mật khẩu.** Độ mạnh phải xét cách sinh, khả năng đoán và cơ chế xác thực.
17. **Không xử lý secret đã lộ.** Gắn nhãn không thay thế revoke/rotate và đánh giá phạm vi bản sao.
18. **Không kiểm thử parser lỗi.** File không đọc được bị coi là an toàn hoặc bỏ qua review.

## 20. Bài thực hành: detector cho nền tảng hỗ trợ và CI

Một nhóm phát triển quản lý API hỗ trợ khách hàng, job gửi email, tài liệu đính kèm và công cụ AI/RAG. Họ có những đầu vào **giả lập**:

- **A:** field `api_key` trong tệp cấu hình có một chuỗi placeholder dễ đoán.
- **B:** field `checksum_sha256` chứa một chuỗi hex dài từ file hướng dẫn công khai.
- **C:** HTTP header `Authorization` được ghi nguyên văn vào debug log khi request timeout.
- **D:** bảng `customers` có `phone` và `identity_number` theo một schema đã xác định.
- **E:** file PDF scan có ảnh giấy tờ; OCR tạo bản text và RAG index.
- **F:** CI artifact chứa một chuỗi Base64 dài từ ảnh minh họa công khai.
- **G:** test fixture có một chuỗi ngẫu nhiên dài để kiểm thử scanner.
- **H:** dashboard chỉ cần tổng số ticket theo tuần nhưng ETL xuất cả bản ghi khách hàng và một phần log.

### Yêu cầu

1. Chỉ ra trường hợp nào có khả năng **false positive/false negative** nếu chỉ dựa vào entropy.
2. Phác thảo candidate extraction theo schema/context/format cho A–H.
3. Nêu cách tính H, đơn vị và lý do cần ngưỡng/độ dài khác nhau cho hex và Base64.
4. Thiết kế policy ở những điểm xuất: CI publish, log collector, email, BI và RAG.
5. Đề xuất dữ liệu nên **không thu thập hoặc không gửi** để thực hiện minimization.
6. Tạo bộ test gồm ba ca dương, ba ca âm và hai ca không đủ thông tin cần review.
7. Lập metadata finding không chứa raw value và kế hoạch xử lý khi một secret thật đã xuất hiện trong CI log.

### Gợi ý đáp án

| Trường hợp | Đánh giá | Xử lý |
| --- | --- | --- |
| **A** | Tên trường `api_key` rất đáng chú ý, entropy placeholder có thể thấp | Flag/review theo context; xác minh fixture, không in raw |
| **B** | Hash công khai có thể có entropy cao | Kiểm tra field + nguồn; không coi tự động là credential |
| **C** | Header Authorization có rủi ro cao dù độ dài/entropy thế nào | Không log raw; xử lý những bản log đã gửi, kiểm tra sự cố |
| **D** | Số điện thoại và ID có thể entropy thấp | Dùng detector loại dữ liệu + schema, nhãn và quyền phù hợp |
| **E** | OCR text vẫn có định danh, RAG chunk cần ACL | Phân loại theo nguồn, purpose, tenant, giữ lineage và xóa dẫn xuất |
| **F** | Base64 của ảnh công khai có thể entropy cao | Xác định file type/nguồn; không chặn chỉ vì H cao |
| **G** | Fixture giả có thể giống secret | Ngoại lệ hẹp, versioned, có duyệt; vẫn test detector khác |
| **H** | ETL có dữ liệu vượt mục đích thống kê | Chỉ xuất số đếm/tổng hợp, bỏ raw hồ sơ và log dư |

**Ba test dương:** phát hiện field `client_secret` với placeholder giả và chuyển review; chặn pipeline ghi Authorization header vào log; phân loại trường số định danh theo schema dù entropy thấp. **Ba test âm:** không gắn secret tự động cho hash công khai, Base64 ảnh công khai, fixture đã được xét duyệt theo phạm vi. **Hai test review:** PDF parser lỗi không đọc được; token candidate mới không có format/nguồn đáng tin cậy.

Khi phát hiện credential thật đã lộ trong CI, phải giới hạn quyền, xác minh an toàn, thực hiện thu hồi/rotate khi phù hợp và rà soát repository, build artifact, log, backup cùng processor có liên quan. Không chép lại credential vào ticket hoặc bản báo cáo.

## Ghi nhớ

**Entropy detection là công cụ phát hiện candidate, không phải bằng chứng rằng dữ liệu là secret, an toàn hay ẩn danh.** Shannon entropy giúp mô tả phân bố ký tự, nhưng phải xét **bảng chữ cái, độ dài, ngữ cảnh và nguồn**. Một hệ thống phân loại tốt kết hợp entropy với schema, pattern, validator, lineage và human review; xử lý thiếu thông tin theo chính sách thay vì tự gắn `PUBLIC`. Mọi phát hiện cần dẫn tới **quyền và mục đích phù hợp, data minimization, masking/redaction, kiểm soát egress, retention và xử lý bản sao** ở log, backup, test, processor và AI/RAG. Không lưu nguyên raw secret vào chính công cụ phát hiện.
