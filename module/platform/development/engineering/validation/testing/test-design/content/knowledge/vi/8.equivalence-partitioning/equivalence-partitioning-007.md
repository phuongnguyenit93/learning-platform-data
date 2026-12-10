# Xử lý null, thiếu trường, chuỗi rỗng và khoảng trắng

## Mục tiêu và phạm vi

Khi kiểm thử đầu vào, các giá trị có vẻ “không có dữ liệu” thường bị gom chung thành một nhóm. Cách gom này dễ che giấu lỗi vì **trường bị thiếu**, **giá trị null**, **chuỗi rỗng** và **chuỗi chỉ chứa khoảng trắng** có thể mang ý nghĩa nghiệp vụ khác nhau. Hệ thống có thể áp dụng giá trị mặc định khi trường bị bỏ qua, xóa dữ liệu khi nhận null, từ chối chuỗi rỗng hoặc chuẩn hóa khoảng trắng trước khi lưu.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học này áp dụng kỹ thuật phân lớp tương đương để phân biệt các dạng đầu vào đó. Mục tiêu là xác định lớp đầu vào có cùng hành vi theo hợp đồng, chọn dữ liệu đại diện và kiểm tra kết quả mong đợi ở cả giao diện, API, tầng xử lý và dữ liệu lưu trữ.

Sau bài học, người học có thể:

- Phân biệt trường không xuất hiện, null, chuỗi rỗng, chuỗi chỉ có khoảng trắng và chuỗi có nội dung.
- Giải thích vì sao cùng một giá trị có thể có ý nghĩa khác nhau khi tạo mới, cập nhật hoặc xóa dữ liệu.
- Xác định quy tắc required, optional, nullable và blank cho từng trường.
- Thiết kế các lớp tương đương và chọn giá trị đại diện phù hợp.
- Kiểm tra khoảng trắng đầu, cuối, ở giữa và các ký tự khoảng trắng Unicode.
- Xác minh quy tắc chuẩn hóa, lưu trữ, phản hồi và tính nhất quán dữ liệu.
- Phát hiện lỗi khi dữ liệu đi qua biểu mẫu, API, bộ tuần tự hóa, tầng nghiệp vụ và cơ sở dữ liệu.
- Ghi rõ expected result và liên kết test case với quy tắc nguồn.

## 1. Vì sao phải phân biệt các dạng “không có dữ liệu”?

Một trường dữ liệu có thể không mang giá trị theo nhiều cách. Những cách này không đồng nghĩa:

| Dạng đầu vào | Ý nghĩa phổ biến | Ví dụ JSON |
|---|---|---|
| Thiếu trường (missing / absent) | Không gửi thuộc tính trong thông điệp. | Object rỗng: {} |
| Null | Có gửi thuộc tính và giá trị của nó là null. | Thuộc tính middleName có giá trị null |
| Chuỗi rỗng (empty string) | Có gửi chuỗi có độ dài bằng 0. | middleName là chuỗi "" |
| Chỉ có khoảng trắng (whitespace-only) | Chuỗi có ký tự nhưng sau khi bỏ khoảng trắng không còn nội dung. | middleName là chuỗi gồm ba dấu cách |
| Chuỗi có nội dung | Có ký tự không phải khoảng trắng theo quy tắc đã chọn. | middleName là "An" |

Một vài dạng khác cũng cần phân biệt khi hợp đồng có liên quan:

- Chuỗi chứa khoảng trắng ở đầu hoặc cuối, ví dụ **" An "**.
- Chuỗi có khoảng trắng ở giữa, ví dụ **"Nguyen Van An"**.
- Chuỗi chứa tab hoặc xuống dòng.
- Chuỗi chứa khoảng trắng Unicode, ví dụ dấu cách không ngắt dòng.
- Chuỗi ký tự **"null"** hoặc **"undefined"**; đây là chuỗi văn bản, không phải giá trị null hay trường bị thiếu.
- Giá trị sai kiểu như số, boolean, mảng hoặc object khi trường yêu cầu chuỗi.

Nếu API nhận một thuộc tính middleName có giá trị null, tầng xử lý có thể hiểu là người dùng muốn xóa tên đệm. Nếu API không có thuộc tính middleName, hệ thống có thể hiểu là không yêu cầu thay đổi. Nếu gửi chuỗi rỗng, hệ thống có thể từ chối hoặc lưu một giá trị rỗng theo hợp đồng. Gộp ba trường hợp này vào một lớp sẽ làm mất khả năng kiểm tra các quy tắc quan trọng.

## 2. Phân biệt required, optional, nullable và blank

Các thuộc tính này thường bị nhầm lẫn. Chúng trả lời những câu hỏi khác nhau:

- **Required:** thuộc tính có bắt buộc phải xuất hiện trong yêu cầu hay không?
- **Optional:** thuộc tính có thể không xuất hiện hay không?
- **Nullable:** nếu thuộc tính xuất hiện, giá trị null có được chấp nhận hay không?
- **Blank allowed:** chuỗi rỗng hoặc chỉ có khoảng trắng có được chấp nhận hay không?

Một trường optional không tự động nullable. Một trường required cũng có thể nullable nếu hợp đồng cho phép thuộc tính phải xuất hiện nhưng giá trị null hợp lệ. Một chuỗi không null vẫn có thể rỗng hoặc chỉ chứa khoảng trắng.

### 2.1. Ma trận các quy tắc

| Quy tắc | Thiếu trường | Null | Chuỗi rỗng | Chỉ khoảng trắng | Chuỗi có nội dung |
|---|---|---|---|---|---|
| Required, non-null, non-blank | Từ chối | Từ chối | Từ chối | Từ chối | Chấp nhận nếu các ràng buộc khác đạt |
| Optional, non-null, non-blank | Chấp nhận theo mặc định hoặc không thay đổi | Từ chối | Từ chối | Từ chối | Chấp nhận |
| Required, nullable | Từ chối | Chấp nhận | Theo quy tắc riêng | Theo quy tắc riêng | Chấp nhận |
| Optional, nullable | Chấp nhận | Chấp nhận | Theo quy tắc riêng | Theo quy tắc riêng | Chấp nhận |
| Optional, blank allowed | Chấp nhận | Tùy quy tắc nullable | Chấp nhận | Chấp nhận hoặc chuẩn hóa theo hợp đồng | Chấp nhận |

Bảng này mô tả các chiều độc lập, không phải một tiêu chuẩn áp dụng giống nhau cho mọi sản phẩm. Với trường kiểu số, boolean, ngày hoặc object, khái niệm chuỗi rỗng và khoảng trắng không áp dụng trực tiếp. Cần xác định quy tắc theo kiểu dữ liệu.

### 2.2. Ví dụ ma trận cho từng trường

Giả sử API hồ sơ người dùng có ba trường:

- **displayName:** khi tạo hồ sơ là bắt buộc, không null, không rỗng; khoảng trắng đầu và cuối được loại bỏ.
- **middleName:** khi cập nhật là optional và nullable; thiếu nghĩa là giữ nguyên, null nghĩa là xóa, chuỗi có nội dung nghĩa là thay thế; chuỗi rỗng và chỉ khoảng trắng bị từ chối.
- **marketingConsent:** optional, không nullable; thiếu nghĩa là giữ nguyên, true hoặc false là giá trị hợp lệ.

| Trường | Thiếu | Null | Rỗng / khoảng trắng | Giá trị hợp lệ |
|---|---|---|---|---|
| displayName khi tạo | Từ chối | Từ chối | Từ chối sau chuẩn hóa | Chuỗi có nội dung |
| middleName khi PATCH | Giữ nguyên | Xóa giá trị | Từ chối | Thay bằng chuỗi mới |
| marketingConsent khi PATCH | Giữ nguyên | Từ chối | Không áp dụng | Boolean true hoặc false |

Ví dụ này minh họa rằng quy tắc thuộc về từng trường và từng thao tác. Không nên tạo một quy tắc “mọi trường rỗng đều giống nhau” cho toàn bộ API.

## 3. Ngữ nghĩa phụ thuộc vào thao tác tạo, cập nhật và thay thế

Cùng một payload có thể tạo kết quả khác nhau tùy loại thao tác.

### 3.1. Tạo mới (create)

Khi tạo mới, trường bị thiếu có thể:

- Bị từ chối vì là trường bắt buộc.
- Nhận giá trị mặc định do nghiệp vụ quy định.
- Được lưu là không có giá trị.
- Được tính từ trường khác hoặc từ cấu hình.

Null có thể bị từ chối hoặc được chấp nhận nếu trường nullable. Chuỗi rỗng có thể không hợp lệ dù trường optional.

Ví dụ tạo hồ sơ:

~~~http
POST /profiles
Content-Type: application/json

{
  "displayName": "Lan"
}
~~~

Nếu middleName là optional, việc không gửi trường có thể tạo hồ sơ với tên đệm chưa có. Nếu gửi middleName có giá trị null, kết quả phụ thuộc vào hợp đồng nullable. Nếu gửi chuỗi rỗng, hệ thống có thể từ chối để tránh lưu dữ liệu không có ý nghĩa.

### 3.2. Cập nhật từng phần (PATCH)

Trong nhiều hợp đồng PATCH, thiếu trường có nghĩa là giữ nguyên giá trị hiện tại. Null có thể có nghĩa là xóa giá trị; chuỗi rỗng có thể là dữ liệu rỗng hoặc bị từ chối.

Ví dụ hồ sơ hiện có tên đệm là “Minh”:

| Payload | Ý nghĩa mong đợi trong hợp đồng minh họa |
|---|---|
| Object rỗng | Giữ nguyên tên đệm “Minh”. |
| middleName = null | Xóa tên đệm. |
| middleName = chuỗi rỗng | Từ chối vì chuỗi rỗng không hợp lệ. |
| middleName = ba dấu cách | Từ chối vì chỉ có khoảng trắng. |
| middleName = "An" | Thay tên đệm bằng “An”. |

Đây là quy ước ví dụ, không phải ý nghĩa bắt buộc của mọi API PATCH. Một API có thể quy định null là không thay đổi, chuỗi rỗng là xóa, hoặc có hành vi khác. Oracle phải đến từ hợp đồng cụ thể.

### 3.3. Thay thế toàn bộ (PUT)

PUT thường được dùng để gửi biểu diễn đầy đủ của tài nguyên, nhưng cách xử lý trường bị thiếu vẫn phụ thuộc hợp đồng API. Có hệ thống coi trường bị thiếu là lỗi; có hệ thống áp dụng giá trị mặc định hoặc xóa giá trị hiện tại.

Không được suy luận rằng PATCH và PUT có cùng ngữ nghĩa. Cần thiết kế test riêng cho từng thao tác nếu hợp đồng quy định khác nhau.

### 3.4. Xóa dữ liệu

Xóa có thể được thực hiện qua một endpoint riêng, một lệnh nghiệp vụ hoặc một giá trị null trong PATCH. Cần xác định rõ:

- Xóa mềm hay xóa vật lý?
- Có cho phép xóa trường bắt buộc không?
- Null có nghĩa là xóa hay là giá trị thực sự được lưu?
- Có cần ghi audit log không?
- Giá trị mặc định có được áp dụng lại không?
- Các trường liên quan có bị thay đổi không?

Không dùng chuỗi rỗng làm tín hiệu xóa nếu hợp đồng chưa quy định điều đó.

## 4. Ngữ nghĩa ở các tầng dữ liệu khác nhau

Một giá trị có thể bị biến đổi trước khi đến logic nghiệp vụ. Khi thiết kế test, cần hiểu điểm nào chịu trách nhiệm phân biệt và chuẩn hóa dữ liệu.

### 4.1. JSON

Trong JSON:

- Thuộc tính không xuất hiện khác với thuộc tính có giá trị null.
- Chuỗi rỗng là một chuỗi hợp lệ về cú pháp JSON.
- Chuỗi "null" là văn bản, không phải null.
- JSON không có giá trị undefined.
- Thuộc tính có giá trị undefined trong một số bộ tuần tự hóa phía ứng dụng có thể bị loại khỏi JSON khi tạo thông điệp.

Ví dụ:

~~~json
{}
{"name": null}
{"name": ""}
{"name": "   "}
{"name": "null"}
~~~

Năm payload trên cần được xem là năm lớp đầu vào riêng khi hợp đồng quy định cách xử lý khác nhau.

### 4.2. Form HTML và dữ liệu biểu mẫu

Dữ liệu từ trình duyệt có thể có ngữ nghĩa khác JSON:

- Ô nhập văn bản được để trống thường gửi giá trị chuỗi rỗng nếu trường được gửi.
- Checkbox không được chọn thường không xuất hiện trong dữ liệu gửi đi.
- Control bị disable thường không được gửi.
- Một select có option rỗng có thể gửi chuỗi rỗng.
- Form không tự biểu diễn null theo cùng cách JSON; tầng chuyển đổi cần có quy tắc riêng.

Vì vậy, kiểm thử giao diện cần quan sát payload thực tế. Một ô hiển thị trống không chứng minh API nhận trường bị thiếu; nó có thể nhận chuỗi rỗng.

### 4.3. Query parameter và URL

Cần phân biệt:

- Không có tham số: /search
- Tham số có giá trị rỗng: /search?q=
- Tham số có khoảng trắng được mã hóa: /search?q=%20%20
- Tham số có văn bản null: /search?q=null

Framework hoặc reverse proxy có thể giải mã và chuẩn hóa dữ liệu trước khi ứng dụng xử lý. Test nên kiểm tra ở ranh giới mà hợp đồng quy định, đồng thời xác minh giá trị thực tế đến logic nghiệp vụ.

### 4.4. Cơ sở dữ liệu

Ở tầng cơ sở dữ liệu, cần phân biệt:

- SQL NULL: không có giá trị theo mô hình dữ liệu.
- Chuỗi rỗng: một giá trị văn bản có độ dài bằng 0 trong các hệ quản trị lưu riêng biệt.
- Chuỗi chỉ có khoảng trắng: giá trị văn bản có ký tự.
- Giá trị mặc định: được áp dụng khi câu lệnh insert bỏ qua cột hoặc dùng từ khóa DEFAULT theo quy tắc của hệ quản trị.

Thông thường, bỏ qua một cột khi INSERT có thể khiến cơ sở dữ liệu áp dụng DEFAULT; truyền NULL tường minh sẽ lưu NULL nếu cột cho phép. Tuy nhiên, chi tiết phụ thuộc hệ quản trị, schema và câu lệnh thực tế. Một số hệ quản trị có cách xử lý chuỗi rỗng khác biệt; ví dụ Oracle coi chuỗi ký tự có độ dài bằng 0 là NULL trong kiểu ký tự thông thường. Cần kiểm tra hành vi của nền tảng dữ liệu đang dùng.

Không suy ra dữ liệu lưu trữ chỉ từ phản hồi API. Nếu yêu cầu cần phân biệt missing, null và empty, test nên xác minh cả giá trị được ghi nhận và cách nó được trả lại ở lần đọc sau.

### 4.5. ORM và bộ chuyển đổi dữ liệu

ORM hoặc serializer có thể biến đổi giá trị:

- Bỏ qua thuộc tính undefined.
- Chuyển null thành SQL NULL.
- Gán giá trị mặc định khi trường không có mặt.
- Trim chuỗi trước khi lưu.
- Chuyển chuỗi rỗng thành null.
- Bỏ qua trường không được phép cập nhật.

Các hành vi này cần được kiểm tra theo cấu hình và phiên bản thực tế. Một test unit cho validator có thể pass trong khi serializer đã biến đổi payload trước khi validator nhận dữ liệu.

## 5. Phân lớp tương đương cho null, missing, empty và whitespace

Phân lớp tương đương chia miền đầu vào thành các lớp mà các giá trị trong cùng lớp được kỳ vọng tạo ra hành vi tương tự. Với trường văn bản, không nên chỉ chia thành “có dữ liệu” và “không có dữ liệu”.

### 5.1. Các lớp đầu vào thường gặp

Với một trường chuỗi, có thể bắt đầu bằng các lớp sau:

| Lớp | Ví dụ | Câu hỏi kiểm thử |
|---|---|---|
| E1 – Thiếu trường | Không có thuộc tính | Có giá trị mặc định, giữ nguyên hay báo lỗi? |
| E2 – Null | null | Có nullable không? Có nghĩa là xóa không? |
| E3 – Chuỗi rỗng | Chuỗi "" | Có được chấp nhận hay bị từ chối? |
| E4 – Chỉ có khoảng trắng ASCII | Ba dấu cách | Có bị trim thành rỗng không? |
| E5 – Tab / xuống dòng | Tab hoặc newline | Validator có nhận diện là whitespace không? |
| E6 – Khoảng trắng Unicode | NBSP, EM SPACE, IDEOGRAPHIC SPACE | Quy tắc trim có bao phủ các ký tự được hỗ trợ không? |
| E7 – Chuỗi có khoảng trắng đầu/cuối | " Lan " | Có chuẩn hóa trước khi lưu hoặc so sánh không? |
| E8 – Chuỗi có khoảng trắng giữa | "Nguyen Van An" | Có giữ nguyên khoảng trắng nội bộ không? |
| E9 – Chuỗi có nội dung bình thường | "Lan" | Có được chấp nhận không? |
| E10 – Chuỗi giống từ khóa null | "null" | Có bị nhầm với giá trị null không? |
| E11 – Sai kiểu dữ liệu | 42, true, [] | Có trả lỗi kiểu dữ liệu đúng không? |

Đây là tập lớp khởi đầu. Không phải mọi trường đều cần kiểm tra tất cả lớp. Cần dựa trên kiểu dữ liệu, hợp đồng và rủi ro.

### 5.2. Xác định lớp tương đương dựa trên hành vi

Hai giá trị chỉ nên ở cùng một lớp nếu chúng được kỳ vọng có cùng cách xử lý theo hợp đồng.

Ví dụ, nếu quy tắc nói mọi chuỗi sau khi trim đều rỗng sẽ bị từ chối, chuỗi rỗng, chuỗi có dấu cách và chuỗi chỉ chứa tab có thể cùng thuộc lớp “blank bị từ chối” ở tầng nghiệp vụ. Tuy vậy, vẫn cần ít nhất một số ví dụ đại diện khác nhau để xác minh bộ trim nhận diện đúng các ký tự.

Ngược lại, missing và null không nên gộp nếu missing có nghĩa giữ nguyên còn null có nghĩa xóa. Chúng có thể cùng dẫn đến một giá trị hiển thị rỗng nhưng có tác động khác nhau lên dữ liệu.

### 5.3. Lớp hợp lệ và lớp không hợp lệ

Với trường displayName theo ví dụ:

| Lớp | Giá trị đại diện | Hợp lệ? | Kết quả |
|---|---|---|---|
| Thiếu | Không gửi | Không hợp lệ khi tạo | Báo lỗi trường bắt buộc |
| Null | null | Không hợp lệ | Báo lỗi kiểu hoặc giá trị null |
| Empty | Chuỗi "" | Không hợp lệ | Báo lỗi không được để trống |
| Blank | Ba dấu cách | Không hợp lệ | Sau trim không còn nội dung |
| Leading/trailing spaces | " Lan " | Hợp lệ sau chuẩn hóa | Lưu hoặc trả về "Lan" |
| Normal string | "Lan" | Hợp lệ | Chấp nhận |
| Wrong type | 42 | Không hợp lệ | Báo lỗi kiểu dữ liệu |
| Literal null text | "null" | Theo quy tắc tên | Không tự chuyển thành null |

Chuỗi "null" không tự động là tên hợp lệ hay không hợp lệ; điều đó phụ thuộc chính sách nội dung. Điểm quan trọng là không được diễn giải nó thành JSON null chỉ vì hai giá trị có cách viết gần giống.

## 6. Phân tích khoảng trắng chi tiết

Khoảng trắng không chỉ là dấu cách ASCII. Các ngôn ngữ, thư viện và môi trường có thể định nghĩa tập ký tự whitespace khác nhau.

### 6.1. Khoảng trắng đầu, cuối và ở giữa

Với chuỗi "  Nguyen Van An  ":

- Khoảng trắng đầu chuỗi có thể được loại bỏ.
- Khoảng trắng cuối chuỗi có thể được loại bỏ.
- Khoảng trắng giữa các từ thường cần được giữ nguyên.
- Một số sản phẩm có thể quy định gộp nhiều khoảng trắng nội bộ thành một; chỉ thực hiện nếu có yêu cầu.

Phân biệt các phép biến đổi:

| Phép biến đổi | Ví dụ | Tác động |
|---|---|---|
| Trim đầu/cuối | " Lan " → "Lan" | Bỏ khoảng trắng ở hai đầu |
| Collapse whitespace | "Nguyen   Van" → "Nguyen Van" | Gộp chuỗi khoảng trắng liên tiếp |
| Remove all whitespace | "Nguyen Van" → "NguyenVan" | Xóa cả khoảng trắng nội bộ |
| Preserve exactly | " Lan " → " Lan " | Giữ nguyên dữ liệu gốc |

Không thay thế lẫn nhau các chính sách này. Với tên người, địa chỉ hoặc nội dung tự do, xóa toàn bộ khoảng trắng có thể làm thay đổi ý nghĩa.

### 6.2. Các ký tự whitespace thường cần xem xét

| Ký tự | Mã Unicode | Mô tả |
|---|---|---|
| Space | U+0020 | Dấu cách ASCII |
| Tab | U+0009 | Tab ngang |
| Line feed | U+000A | Xuống dòng |
| Carriage return | U+000D | Hồi vị đầu dòng |
| No-break space | U+00A0 | Dấu cách không ngắt dòng |
| En space | U+2002 | Khoảng trắng độ rộng en |
| Em space | U+2003 | Khoảng trắng độ rộng em |
| Ideographic space | U+3000 | Dấu cách kiểu chữ tượng hình |

Danh sách này là ví dụ các ký tự phổ biến, không phải toàn bộ tập Unicode White_Space. Hãy chọn tập ký tự dựa trên hợp đồng và thư viện xử lý được sử dụng.

Ký tự zero-width space U+200B thường được dùng để định dạng văn bản và không thuộc tập Unicode White_Space theo định nghĩa phổ biến. Không nên mặc nhiên coi nó giống dấu cách; nếu sản phẩm cần loại bỏ hoặc từ chối ký tự này, phải nêu rõ trong quy tắc và test riêng.

### 6.3. Chuỗi chỉ có whitespace

Một validator có thể kiểm tra chuỗi có độ dài lớn hơn 0, nhưng vẫn chấp nhận ba dấu cách vì chuỗi này có ba ký tự. Nếu yêu cầu là “không được để trống”, cần xác định blank theo quy tắc trim cụ thể, không chỉ kiểm tra length > 0.

Ví dụ:

~~~text
Input             Raw length    Length after trim
""                0             0
" "               1             0
"   "             3             0
"\t"              1             0
" Lan "           5             3
"Lan"             3             3
~~~

Bảng này giả định trim nhận diện dấu cách và tab. Nếu thư viện không xử lý Unicode whitespace, kết quả có thể khác. Vì vậy cần xác định tập ký tự mà validator phải nhận diện.

### 6.4. Chuẩn hóa Unicode không giống trim

Hai chuỗi có thể trông giống nhau nhưng có cách mã hóa khác nhau. Ví dụ, một ký tự có dấu có thể được biểu diễn bằng ký tự dựng sẵn hoặc bằng ký tự cơ sở cộng dấu kết hợp. Đây là vấn đề chuẩn hóa Unicode (NFC/NFD), khác với xử lý khoảng trắng.

Nếu hệ thống so sánh tên, mã định danh hoặc chuỗi tìm kiếm, cần xác định có chuẩn hóa Unicode hay không. Không nên tự động coi mọi chuỗi nhìn giống nhau là cùng giá trị nếu hợp đồng chưa quy định.

## 7. Chọn dữ liệu đại diện cho từng lớp

Sau khi xác định lớp, chọn dữ liệu đại diện để kiểm tra cả hành vi nghiệp vụ và cách dữ liệu được truyền qua hệ thống.

### 7.1. Tập dữ liệu tối thiểu

Với trường văn bản optional, nullable và có quy tắc trim, một tập kiểm tra khởi đầu có thể gồm:

| ID | Payload | Mục tiêu |
|---|---|---|
| TC-FLD-001 | Không gửi trường | Kiểm tra semantics của missing |
| TC-FLD-002 | Giá trị null | Kiểm tra nullable / clear |
| TC-FLD-003 | Chuỗi rỗng | Kiểm tra empty |
| TC-FLD-004 | Một dấu cách | Kiểm tra blank |
| TC-FLD-005 | Nhiều dấu cách | Kiểm tra blank có độ dài khác |
| TC-FLD-006 | Tab | Kiểm tra whitespace control |
| TC-FLD-007 | NBSP | Kiểm tra whitespace Unicode |
| TC-FLD-008 | Khoảng trắng đầu/cuối quanh nội dung | Kiểm tra trim |
| TC-FLD-009 | Khoảng trắng giữa từ | Kiểm tra bảo toàn nội dung |
| TC-FLD-010 | Chuỗi "null" | Kiểm tra không nhầm chuỗi với null |
| TC-FLD-011 | Số hoặc boolean | Kiểm tra kiểu dữ liệu |

Tập này không phải danh sách bắt buộc cho mọi trường. Có thể giảm hoặc mở rộng theo hợp đồng. Ví dụ, trường mật khẩu có chính sách giữ nguyên khoảng trắng thì cần test khác với trường tên hiển thị được trim.

### 7.2. Chọn đại diện theo rủi ro

Ưu tiên các lớp có khả năng gây hậu quả đáng kể:

- Missing có thể kích hoạt giá trị mặc định sai hoặc bỏ qua cập nhật.
- Null có thể xóa nhầm dữ liệu.
- Empty có thể vượt qua validator chỉ kiểm tra trường có mặt.
- Whitespace có thể vượt qua validator chỉ kiểm tra độ dài.
- Unicode whitespace có thể tạo dữ liệu trùng nhìn thấy được nhưng khác khi so sánh.
- Sai kiểu có thể làm lỗi xử lý hoặc bỏ qua validation.
- Chuỗi "null" có thể bị chuyển đổi sai bởi tầng tích hợp.

Nếu một trường có ảnh hưởng đến quyền, định danh, tiền, dữ liệu cá nhân hoặc khóa tìm kiếm, cần xem xét kiểm tra sâu hơn.

### 7.3. Phân biệt giá trị đại diện và kiểm tra biên

Phân lớp tương đương chọn một hoặc vài giá trị đại diện từ mỗi lớp. Phân tích giá trị biên kiểm tra điểm sát giới hạn, chẳng hạn:

- Chuỗi tối thiểu một ký tự có nội dung.
- Chuỗi có độ dài tối đa.
- Chuỗi gồm khoảng trắng ở độ dài tối đa.
- Chuỗi có một ký tự hợp lệ sau nhiều khoảng trắng.
- Trường hợp trim làm độ dài giảm xuống dưới giới hạn.

Ví dụ, nếu displayName phải dài từ 1 đến 50 ký tự sau trim, cần kiểm tra độ dài sau chuẩn hóa, không chỉ độ dài chuỗi thô. Các giá trị 0, 1, 50 và 51 ký tự sau chuẩn hóa có thể tạo các lớp hoặc biên quan trọng.

## 8. Thiết kế test theo hợp đồng của trường

Trước khi viết test case, tạo một bảng quy tắc cho mỗi trường hoặc nhóm trường có cùng ngữ nghĩa.

Ví dụ hợp đồng minh họa cho endpoint PATCH hồ sơ:

| Trường | Có thể bỏ qua? | Cho phép null? | Cho phép blank? | Chuẩn hóa | Kết quả khi thiếu |
|---|---|---|---|---|---|
| displayName | Có | Không | Không | Trim hai đầu | Giữ nguyên |
| middleName | Có | Có | Không | Trim hai đầu | Giữ nguyên |
| marketingConsent | Có | Không | Không áp dụng | Không | Giữ nguyên |
| biography | Có | Có | Có | Giữ nguyên | Giữ nguyên |

Các kết quả cụ thể:

- displayName thiếu: không cập nhật.
- displayName null: từ chối.
- displayName empty hoặc whitespace-only: từ chối.
- displayName có nội dung kèm khoảng trắng hai đầu: trim rồi cập nhật.
- middleName thiếu: giữ nguyên.
- middleName null: xóa.
- middleName empty hoặc whitespace-only: từ chối.
- marketingConsent thiếu: giữ nguyên.
- marketingConsent null: từ chối.
- marketingConsent false: cập nhật thành false, không được hiểu là thiếu.
- biography null: xóa.
- biography empty: lưu chuỗi rỗng nếu hợp đồng cho phép.
- biography whitespace: giữ nguyên chính xác nếu chính sách không trim.

Bảng này là ví dụ chính sách. Trong sản phẩm thật, mỗi quy tắc phải có nguồn yêu cầu hoặc quyết định nghiệp vụ. Không lấy bảng minh họa làm mặc định cho mọi API.

### 8.1. Bảng quyết định cho một trường PATCH

Với trường middleName theo ví dụ:

| Thuộc tính có trong payload? | Giá trị | Hành động mong đợi |
|---|---|---|
| Không | Không áp dụng | Giữ nguyên |
| Có | null | Xóa |
| Có | Chuỗi rỗng | Từ chối |
| Có | Chỉ khoảng trắng | Từ chối |
| Có | Chuỗi hợp lệ | Cập nhật sau trim |
| Có | Sai kiểu | Từ chối |

Bảng quyết định giúp tránh nhầm lẫn giữa “không có thuộc tính” và “có thuộc tính nhưng không có nội dung”. Mỗi cột hoặc dòng có thể chuyển thành test condition hoặc test case.

### 8.2. Kết quả lỗi phải cụ thể

Không chỉ ghi “validation failed”. Expected result nên xác định theo hợp đồng:

- Mã phản hồi hoặc mã lỗi.
- Tên trường được báo lỗi.
- Loại lỗi: required, null-not-allowed, blank-not-allowed hay invalid-type.
- Thông báo có thể quan sát được nếu nội dung thông báo thuộc yêu cầu.
- Dữ liệu hiện tại có được giữ nguyên không?
- Có phát sinh audit event hoặc side effect không?

Không yêu cầu một HTTP status hoặc thông báo cụ thể nếu hợp đồng chưa quy định. Trong thời gian chờ xác nhận, đánh dấu test case pending clarification đối với thuộc tính chưa rõ.

## 9. Ví dụ thực hành: cập nhật hồ sơ người dùng

Giả sử hồ sơ hiện có:

~~~json
{
  "displayName": "Lan",
  "middleName": "Minh",
  "marketingConsent": true,
  "biography": "Thích đọc sách"
}
~~~

API PATCH có chính sách minh họa:

- Trường bị thiếu: giữ nguyên.
- displayName: không nullable, không blank; trim khoảng trắng đầu/cuối.
- middleName: nullable; null xóa; chuỗi rỗng và whitespace-only bị từ chối.
- marketingConsent: chỉ nhận boolean; false là giá trị hợp lệ.
- biography: nullable; null xóa; chuỗi rỗng được phép; khoảng trắng được giữ nguyên.

### 9.1. Test case đại diện

| Test case ID | Payload | Kết quả mong đợi |
|---|---|---|
| TC-PROF-001 | Object rỗng | Không thay đổi hồ sơ. |
| TC-PROF-002 | middleName = null | middleName được xóa; trường khác giữ nguyên. |
| TC-PROF-003 | middleName = chuỗi rỗng | Từ chối; hồ sơ không thay đổi. |
| TC-PROF-004 | middleName = ba dấu cách | Từ chối sau kiểm tra blank; hồ sơ không thay đổi. |
| TC-PROF-005 | middleName = " An " | middleName được cập nhật thành "An". |
| TC-PROF-006 | displayName = " Lan " | displayName được cập nhật thành "Lan". |
| TC-PROF-007 | displayName = null | Từ chối vì displayName không nullable. |
| TC-PROF-008 | displayName = ba dấu cách | Từ chối vì sau trim không còn nội dung. |
| TC-PROF-009 | marketingConsent = false | Cập nhật thành false; không coi false là thiếu. |
| TC-PROF-010 | marketingConsent = null | Từ chối vì trường không nullable. |
| TC-PROF-011 | biography = chuỗi rỗng | Lưu chuỗi rỗng theo chính sách minh họa. |
| TC-PROF-012 | biography = null | Xóa biography. |

### 9.2. Những điểm cần quan sát

Mỗi test case nên kiểm tra nhiều lớp nếu thuộc phạm vi:

1. **Request:** payload gửi thực tế có đúng sự khác biệt giữa missing, null và empty không?
2. **Response:** API trả mã và nội dung phù hợp với hợp đồng không?
3. **Persisted state:** dữ liệu được lưu đúng như kết quả mong đợi không?
4. **Read-back:** truy vấn lại tài nguyên có trả về đúng giá trị không?
5. **Side effects:** có phát sự kiện, ghi audit hoặc cập nhật trường khác ngoài ý muốn không?

Ví dụ TC-PROF-001 không chỉ kiểm tra API trả thành công. Nó cần xác minh middleName vẫn là “Minh”, marketingConsent vẫn là true và các trường khác không bị xóa do serializer gửi giá trị mặc định.

### 9.3. Phân biệt false, zero và empty

Một lỗi phổ biến là dùng kiểm tra truthy/falsy chung cho mọi kiểu dữ liệu. Điều này có thể khiến:

- false bị xem như không gửi.
- 0 bị xem như không có giá trị.
- Chuỗi rỗng bị xem như null.
- Mảng rỗng hoặc object rỗng bị xử lý sai.

Cần kiểm tra sự hiện diện của thuộc tính và kiểu dữ liệu riêng. Với marketingConsent, false là một giá trị nghiệp vụ hợp lệ; với số lượng, 0 có thể hợp lệ hoặc không tùy quy tắc, nhưng không được coi là missing chỉ vì giá trị bằng 0.

## 10. Kiểm thử khoảng trắng và chuẩn hóa trong các loại trường

Không nên áp dụng trim cho mọi trường. Quy tắc phải phù hợp với ý nghĩa dữ liệu.

| Loại trường | Cách xử lý có thể phù hợp | Rủi ro cần kiểm tra |
|---|---|---|
| Tên hiển thị | Trim hai đầu; có thể giữ khoảng trắng giữa từ | Chuỗi chỉ khoảng trắng, Unicode, độ dài sau trim |
| Email | Có thể trim khoảng trắng ngoài theo chính sách; chuẩn hóa chữ hoa/thường theo quy tắc xác định | Không làm thay đổi phần định danh ngoài chính sách |
| Mật khẩu | Thường phải giữ nguyên chính xác theo hợp đồng xác thực | Trim có thể làm thay đổi mật khẩu người dùng nhập |
| Mã OTP | Quy định rõ có chấp nhận khoảng trắng do sao chép hay không | Mất số 0 đầu, ký tự Unicode, độ dài |
| Mã sản phẩm | Có thể loại bỏ khoảng trắng ngoài hoặc chuẩn hóa theo quy ước mã | Mã phân biệt chữ hoa/thường, dấu gạch và khoảng trắng nội bộ |
| Địa chỉ | Có thể trim và chuẩn hóa khoảng trắng theo chính sách | Không xóa thành phần hoặc dấu câu có ý nghĩa |
| Nội dung tự do | Thường giữ nội dung người dùng nhập | Mất xuống dòng hoặc định dạng |
| Số điện thoại | Có quy tắc chuẩn hóa dấu cách, dấu cộng và ký tự phân cách | Thay đổi mã quốc gia hoặc số 0 đầu |

Các cách xử lý trong bảng chỉ là lựa chọn thiết kế thường gặp. Yêu cầu của sản phẩm mới quyết định hành vi mong đợi. Đặc biệt, không trim mật khẩu hoặc nội dung ký số nếu hợp đồng yêu cầu giữ nguyên byte hoặc ký tự.

### 10.1. Kiểm tra khoảng trắng đầu và cuối

Ví dụ dữ liệu:

| Đầu vào | Kỳ vọng nếu trim hai đầu |
|---|---|
| "Lan" | "Lan" |
| " Lan" | "Lan" |
| "Lan " | "Lan" |
| "  Lan  " | "Lan" |
| "Nguyen Van" | "Nguyen Van" |
| "Nguyen  Van" | Giữ hai dấu cách hoặc gộp một theo chính sách |

### 10.2. Kiểm tra Unicode whitespace

Nên có test đại diện cho các ký tự được hợp đồng hỗ trợ, ví dụ NBSP hoặc EM SPACE. Kiểm tra cả hai vị trí:

- Chỉ chứa ký tự whitespace.
- Có ký tự whitespace ở đầu và cuối quanh nội dung.
- Có ký tự whitespace ở giữa nội dung.
- Trộn ASCII space với Unicode whitespace.

Kết quả có thể khác nhau giữa validator, runtime và database. Cần kiểm tra ở ranh giới xử lý thực tế thay vì giả định mọi thư viện trim giống nhau.

### 10.3. Ký tự điều khiển và ký tự vô hình

Tab, CR và LF có thể được xem là whitespace; một số ký tự định dạng vô hình không thuộc cùng tập. Cần xác định có cho phép xuống dòng trong trường hay không. Với tên, mã định danh hoặc trường một dòng, ký tự điều khiển có thể phải bị từ chối.

Đừng dùng một test “chuỗi trắng” duy nhất để kết luận mọi ký tự vô hình đã được xử lý. Chọn các giá trị đại diện từ tập ký tự và chính sách cụ thể.

## 11. Tổ chức test case theo phân lớp tương đương

Một bảng test case tốt cần cho thấy lớp nào được kiểm tra và vì sao.

### 11.1. Bảng phân lớp cho trường optional nullable

| Lớp | Dữ liệu | Mục tiêu | Kết quả minh họa |
|---|---|---|---|
| E1 | Missing | Xác minh không cập nhật | Giữ nguyên |
| E2 | Null | Xác minh yêu cầu xóa | Xóa giá trị |
| E3 | Empty | Xác minh chuỗi rỗng | Từ chối |
| E4 | Whitespace | Xác minh blank | Từ chối |
| E5 | Unicode whitespace | Xác minh tập trim | Từ chối nếu thuộc tập blank |
| E6 | Valid string | Xác minh cập nhật | Trim và lưu |
| E7 | Wrong type | Xác minh kiểu dữ liệu | Từ chối |
| E8 | Literal "null" | Xác minh chuỗi văn bản | Xử lý như chuỗi theo quy tắc nội dung |

### 11.2. Tránh nhân bản test case không cần thiết

Nếu nhiều trường có cùng hợp đồng, có thể tái sử dụng một bộ test theo tham số hoặc data-driven. Tuy nhiên, cần xác nhận chúng thực sự có cùng:

- Kiểu dữ liệu.
- Quy tắc nullable và blank.
- Hành vi khi thiếu.
- Chuẩn hóa.
- Kết quả lưu trữ.
- Tác động phụ.

Không gộp trường có ý nghĩa khác nhau chỉ vì đều là kiểu string. Một trường password và một trường displayName có thể cùng kiểu dữ liệu nhưng quy tắc khoảng trắng hoàn toàn khác nhau.

### 11.3. Test nhiều trường trong cùng payload

Khi nhiều trường được gửi cùng lúc, cần kiểm tra tương tác:

- Một trường hợp lệ và một trường không hợp lệ: toàn bộ request có bị từ chối nguyên tử không?
- Trường null có xóa dữ liệu trước khi một trường khác gây lỗi không?
- Một trường bị thiếu có vô tình bị reset về default khi cập nhật trường khác không?
- Thứ tự thuộc tính JSON có làm thay đổi kết quả không?
- Có trường không được phép cập nhật bị âm thầm bỏ qua không?

Nếu hợp đồng yêu cầu cập nhật nguyên tử, một request có lỗi không được để lại cập nhật một phần. Nếu hệ thống có xử lý từng trường độc lập, expected result cần phản ánh quy tắc đó.

## 12. Kiểm thử ở nhiều tầng

Một bộ test chỉ kiểm tra validator đơn lẻ có thể bỏ sót lỗi chuyển đổi dữ liệu. Hãy chọn tầng phù hợp với rủi ro.

### 12.1. Unit test cho validator

Kiểm tra hàm validation hoặc normalization với các lớp dữ liệu:

- Missing được biểu diễn thế nào trong code?
- Null có được nhận diện riêng?
- Empty và blank có bị từ chối đúng không?
- Trim có dùng đúng tập whitespace?
- Sai kiểu có được phát hiện trước khi xử lý nghiệp vụ không?

Unit test nhanh và phù hợp để kiểm tra quy tắc thuần. Tuy nhiên, nó không chứng minh payload thực tế được parser và serializer giữ đúng ngữ nghĩa.

### 12.2. API integration test

Gửi payload thật qua endpoint để kiểm tra:

- Parser có phân biệt thuộc tính thiếu và null không?
- Middleware hoặc schema validation có thay đổi giá trị không?
- Mã lỗi và response có đúng không?
- Dữ liệu lưu có đúng không?
- PATCH có giữ nguyên trường bị bỏ qua không?

Đây là tầng quan trọng để phát hiện lỗi giữa JSON parser, DTO, mapper, service và persistence.

### 12.3. UI end-to-end test

Kiểm tra thao tác người dùng:

- Xóa nội dung ô nhập rồi lưu.
- Không tương tác với trường tùy chọn.
- Chọn checkbox false hoặc bỏ chọn.
- Dán chuỗi có khoảng trắng đầu/cuối.
- Nhập chuỗi chỉ có khoảng trắng.
- Quan sát request gửi đi và giá trị sau khi tải lại.

Giao diện có thể chuyển trường trống thành chuỗi rỗng hoặc không gửi thuộc tính. Cần xác minh đúng hợp đồng mà UI và API đã thống nhất.

### 12.4. Kiểm tra persistence và read-back

Đối chiếu dữ liệu sau khi ghi:

- NULL có bị biến thành empty string không?
- Empty string có bị database hoặc ORM chuyển thành NULL không?
- Giá trị mặc định có bị áp dụng sai khi cập nhật?
- Trường bị thiếu có bị reset không?
- Read-back có trả đúng kiểu và giá trị không?

Nếu không thể truy cập trực tiếp database trong môi trường kiểm thử, dùng API đọc hoặc công cụ quan sát có thẩm quyền để xác minh trạng thái bền vững.

## 13. Thiết kế expected result và thông báo lỗi

Kết quả mong đợi cần mô tả chính xác từng thuộc tính, không chỉ ghi “thành công” hoặc “thất bại”.

Một test case có thể xác định:

| Thành phần | Nội dung cần kiểm tra |
|---|---|
| Acceptance / rejection | Request được chấp nhận hay từ chối |
| Error identity | Mã lỗi hoặc loại lỗi theo hợp đồng |
| Field path | Trường gây lỗi |
| Normalized value | Giá trị sau chuẩn hóa nếu chấp nhận |
| Persisted value | Giá trị được lưu |
| Read-back value | Giá trị trả về khi đọc lại |
| Side effects | Sự kiện, audit hoặc cập nhật liên quan |
| Existing state | Dữ liệu cũ được giữ nguyên hay bị thay đổi |

Ví dụ:

~~~text
Test case ID: TC-PROF-004
Mục tiêu: Từ chối middleName chỉ có khoảng trắng.

Tiền điều kiện:
- Hồ sơ hiện tại có middleName = "Minh".

Đầu vào:
- PATCH với middleName = ba dấu cách.

Kết quả mong đợi:
- Request bị từ chối theo quy tắc blank-not-allowed.
- Lỗi tham chiếu đến trường middleName.
- Giá trị middleName hiện tại vẫn là "Minh".
- Không phát sinh cập nhật một phần hoặc sự kiện thay đổi hồ sơ.
~~~

Mã lỗi và cấu trúc cụ thể cần lấy từ hợp đồng API. Nếu thông báo lỗi được phép thay đổi theo ngôn ngữ, nên kiểm tra mã lỗi ổn định và nội dung hiển thị theo bộ tiêu chí riêng.

## 14. Rủi ro và lỗi thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Gộp missing, null và empty thành một lớp | Bỏ sót khác biệt giữa giữ nguyên, xóa và giá trị rỗng | Xác định semantics theo từng thao tác |
| Chỉ kiểm tra độ dài chuỗi lớn hơn 0 | Chuỗi chỉ có khoảng trắng vẫn được chấp nhận | Kiểm tra blank theo tập whitespace được quy định |
| Trim tất cả trường | Làm thay đổi mật khẩu, mã hoặc nội dung người dùng | Xác định normalization theo từng loại trường |
| Coi chuỗi "null" là null | Làm mất dữ liệu văn bản hoặc diễn giải sai payload | Kiểm tra kiểu và giá trị riêng biệt |
| Coi false hoặc 0 là thiếu | Không thể cập nhật giá trị false hoặc zero hợp lệ | Kiểm tra sự hiện diện của thuộc tính, không dựa vào truthiness |
| Không kiểm tra Unicode whitespace | Validator và runtime có thể xử lý không nhất quán | Chọn ký tự Unicode đại diện theo chính sách |
| Chỉ kiểm tra UI hiển thị trống | Không biết request gửi missing hay empty | Quan sát payload và kiểm tra API |
| Chỉ kiểm tra response | Bỏ sót dữ liệu lưu sai hoặc tác động phụ | Kiểm tra persistence, read-back và side effects |
| Dùng chung một validator cho mọi trường string | Áp dụng sai quy tắc giữa password, tên, mã và nội dung tự do | Xác định hợp đồng theo trường |
| Không kiểm tra cập nhật nhiều trường | Có thể xảy ra cập nhật một phần trái hợp đồng | Kiểm tra tính nguyên tử và trạng thái sau lỗi |
| Giả định database xử lý empty string giống nhau | Sai khác giữa môi trường hoặc hệ quản trị | Xác minh đặc tính DB và ORM thực tế |

## 15. Quy trình thực hành

Có thể áp dụng trình tự sau cho mỗi trường đầu vào:

1. **Xác định thao tác:** tạo mới, cập nhật từng phần, thay thế toàn bộ hay xóa.
2. **Xác định kiểu dữ liệu:** string, number, boolean, array, object hoặc kiểu chuyên biệt.
3. **Đọc hợp đồng:** required, optional, nullable, blank allowed và giá trị mặc định.
4. **Làm rõ ngữ nghĩa missing:** từ chối, giữ nguyên, dùng default hay bỏ qua.
5. **Làm rõ ngữ nghĩa null:** không hợp lệ, xóa giá trị hay lưu null.
6. **Làm rõ empty và blank:** chấp nhận, từ chối hay chuẩn hóa.
7. **Xác định tập whitespace:** ASCII, control whitespace và Unicode theo yêu cầu.
8. **Xác định normalization:** trim, collapse, preserve hoặc quy tắc khác.
9. **Chia lớp tương đương:** lập danh sách lớp hợp lệ, không hợp lệ và lớp đặc biệt.
10. **Chọn giá trị đại diện:** bao gồm giá trị điển hình và biên có rủi ro.
11. **Viết expected result:** nêu response, trạng thái, giá trị lưu và side effect.
12. **Chọn tầng kiểm thử:** unit, API integration, UI end-to-end hoặc persistence.
13. **Gắn truy vết:** liên kết với requirement, field rule và test case ID.
14. **Rà soát tương tác:** kiểm tra payload nhiều trường và trường hợp lỗi giữa quá trình cập nhật.

## 16. Mẫu bảng đặc tả trường và test case

### 16.1. Mẫu quy tắc trường

| Trường | Operation | Required | Nullable | Blank policy | Normalization | Missing behavior |
|---|---|---|---|---|---|---|
| fieldName | Create / PATCH / PUT | Yes / No | Yes / No | Reject / Allow / Convert | Trim / Preserve / Other | Reject / Default / Keep / Clear |

Bổ sung nguồn yêu cầu, phiên bản hợp đồng, người xác nhận và rủi ro nếu quy tắc thay đổi.

### 16.2. Mẫu phân lớp tương đương

| Class ID | Lớp | Test data | Validity | Expected behavior | Requirement |
|---|---|---|---|---|---|
| EQ-01 | Missing | Thuộc tính không xuất hiện | Theo hợp đồng | Theo semantics của thao tác | REQ-FIELD-01 |
| EQ-02 | Null | null | Theo nullable | Từ chối / xóa / lưu null | REQ-FIELD-01 |
| EQ-03 | Empty | Chuỗi độ dài 0 | Theo blank policy | Chấp nhận / từ chối | REQ-FIELD-02 |
| EQ-04 | Whitespace | Dấu cách, tab hoặc Unicode | Theo blank policy | Chuẩn hóa / từ chối / giữ nguyên | REQ-FIELD-02 |
| EQ-05 | Valid | Chuỗi có nội dung | Hợp lệ | Cập nhật theo hợp đồng | REQ-FIELD-03 |
| EQ-06 | Wrong type | Number / boolean / array | Không hợp lệ | Lỗi kiểu dữ liệu | API-SCHEMA-01 |

### 16.3. Mẫu test case

| Trường | Nội dung |
|---|---|
| Test case ID | TC-FIELD-001 |
| Title | Từ chối trường bắt buộc khi bị thiếu |
| Requirement ID | REQ-FIELD-01 |
| Preconditions | Tài nguyên và quyền truy cập đã được chuẩn bị |
| Operation | POST / PATCH / PUT |
| Test data | Payload không có thuộc tính cần kiểm tra |
| Steps | Gửi yêu cầu theo hợp đồng |
| Expected response | Mã và cấu trúc phản hồi được quy định |
| Expected state | Dữ liệu không thay đổi hoặc nhận default theo hợp đồng |
| Oracle | Field rule và API contract đã phê duyệt |
| Evidence | Request, response, trạng thái trước/sau và log liên quan |

## 17. Danh sách rà soát trước khi bàn giao

Trước khi hoàn tất thiết kế test cho các trường có thể thiếu hoặc rỗng, hãy xác nhận:

- [ ] Đã phân biệt missing, null, empty, whitespace-only và valid string.
- [ ] Required và optional được định nghĩa riêng với nullable.
- [ ] Blank policy được xác định cho từng trường.
- [ ] Ngữ nghĩa được kiểm tra riêng cho create, PATCH, PUT và delete khi có liên quan.
- [ ] Đã xác định missing có nghĩa là default, giữ nguyên, từ chối hay bỏ qua.
- [ ] Đã xác định null có nghĩa là từ chối, xóa hay lưu null.
- [ ] Chuỗi rỗng và chuỗi chỉ khoảng trắng có expected result rõ.
- [ ] Đã chọn tập whitespace và quy tắc trim cụ thể.
- [ ] Đã xem xét Unicode whitespace và ký tự điều khiển khi phù hợp.
- [ ] Không trim hoặc chuẩn hóa trường cần giữ nguyên dữ liệu.
- [ ] false, zero và các giá trị rỗng của collection được phân biệt với missing.
- [ ] Đã kiểm tra payload thực tế qua parser, validator và serializer.
- [ ] Đã kiểm tra trạng thái lưu và read-back nếu thuộc phạm vi.
- [ ] Đã kiểm tra side effects và tính nguyên tử khi request có nhiều trường.
- [ ] Expected result được lấy từ oracle có thẩm quyền.
- [ ] Test case có ID và liên kết truy vết đến quy tắc nguồn.

## Kết luận

Missing, null, chuỗi rỗng và chuỗi chỉ có khoảng trắng là các lớp đầu vào khác nhau. Ý nghĩa của chúng phụ thuộc vào kiểu dữ liệu, trường cụ thể và thao tác đang thực hiện. Thiết kế kiểm thử cần làm rõ required, optional, nullable, blank và normalization trước khi chọn giá trị đại diện.

Khi phân lớp tương đương dựa trên hành vi thực tế, test case có thể phát hiện lỗi trong validation, chuyển đổi dữ liệu, cập nhật từng phần và lưu trữ. Kiểm tra xuyên suốt từ payload đến trạng thái sau cập nhật giúp bảo đảm hệ thống giữ đúng sự khác biệt giữa “không gửi”, “xóa”, “rỗng” và “có nội dung”.

