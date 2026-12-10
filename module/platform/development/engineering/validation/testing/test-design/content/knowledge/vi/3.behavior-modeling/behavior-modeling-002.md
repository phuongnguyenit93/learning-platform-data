# Mô hình miền dữ liệu, khoảng giá trị và quan hệ giữa các trường

Một test case chỉ có giá trị khi dữ liệu đầu vào đại diện đúng cho hành vi cần kiểm tra. Nếu chỉ chọn vài giá trị có vẻ hợp lý, nhóm dễ bỏ sót dữ liệu ở ranh giới, giá trị không hợp lệ và những mâu thuẫn giữa các trường. Mô hình hóa hành vi dữ liệu giúp biến quy tắc nghiệp vụ thành miền giá trị, ràng buộc và quan hệ có thể kiểm tra được.

Trong thiết kế test, mô hình dữ liệu không chỉ là cấu trúc bảng trong cơ sở dữ liệu. Nó mô tả ý nghĩa của từng trường, tập giá trị được phép, cách biểu diễn, điều kiện bắt buộc và các quy tắc liên quan đến trường khác. Từ mô hình đó, người thiết kế có thể chọn dữ liệu đại diện, xác định giá trị biên, tạo tổ hợp có chủ đích và giải thích vì sao mỗi test case cần tồn tại.

## 1. Bắt đầu từ ý nghĩa nghiệp vụ của dữ liệu

Một trường dữ liệu cần được hiểu theo hai góc độ:

- **Kiểu kỹ thuật:** hệ thống lưu hoặc truyền giá trị dưới dạng gì, chẳng hạn integer, decimal, string, date, timestamp, boolean hay một cấu trúc lồng nhau.
- **Miền nghiệp vụ:** giá trị đó có ý nghĩa gì và được phép nhận những giá trị nào trong sản phẩm.

Ví dụ, `age` có thể được lưu dưới dạng số nguyên, nhưng miền nghiệp vụ có thể là số năm tuổi từ 0 đến 120. Trường `status` có thể là chuỗi, nhưng miền giá trị chỉ gồm `DRAFT`, `ACTIVE`, `SUSPENDED` và `CLOSED`. Kiểu dữ liệu hợp lệ về mặt cú pháp chưa chắc hợp lệ về mặt nghiệp vụ.

Khi mô hình hóa một trường, hãy ghi nhận tối thiểu các thuộc tính sau:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Tên và ý nghĩa | Trường đại diện cho khái niệm nghiệp vụ nào? |
| Kiểu và định dạng | Số nguyên, số thập phân, chuỗi, ngày, thời điểm hay danh sách? |
| Đơn vị và độ chính xác | Đồng, phần trăm, kg, số chữ số thập phân hay độ phân giải thời gian? |
| Miền giá trị | Có giới hạn dưới/trên, tập enum hoặc mẫu định dạng nào? |
| Tính bắt buộc | Bắt buộc, tùy chọn hay chỉ bắt buộc trong một điều kiện? |
| Giá trị mặc định | Khi không gửi trường, hệ thống có tự gán giá trị không? |
| Chuẩn hóa | Có cắt khoảng trắng, đổi chữ hoa/thường hoặc chuẩn hóa Unicode không? |
| Nguồn và quyền sửa | Người dùng, hệ thống ngoài hay dịch vụ nội bộ tạo và cập nhật giá trị? |
| Ràng buộc liên quan | Giá trị có phụ thuộc vào trường hoặc bản ghi khác không? |

Không phải dự án nào cũng cần ghi tất cả thuộc tính vào một tài liệu riêng. Điều quan trọng là những thuộc tính ảnh hưởng đến hành vi kiểm thử phải được xác định từ yêu cầu, hợp đồng API, quy tắc nghiệp vụ hoặc người có thẩm quyền xác nhận.

### Phân biệt thiếu, null và giá trị rỗng

Với dữ liệu dạng API hoặc biểu mẫu, cần phân biệt các trường hợp thường bị gộp chung:

| Trạng thái đầu vào | Ví dụ JSON | Ý nghĩa có thể có |
|---|---|---|
| Không có thuộc tính | `{}` | Không gửi trường; hệ thống có thể giữ nguyên hoặc dùng mặc định |
| Có thuộc tính với null | `{"email": null}` | Người gửi chủ động biểu thị không có giá trị |
| Chuỗi rỗng | `{"email": ""}` | Có trường nhưng nội dung dài 0 |
| Chỉ có khoảng trắng | `{"email": "   "}` | Nội dung có ký tự nhưng có thể rỗng sau chuẩn hóa |
| Giá trị 0 | `{"quantity": 0}` | Một giá trị số cụ thể, không phải dữ liệu thiếu |
| Giá trị false | `{"enabled": false}` | Một giá trị boolean hợp lệ, không phải dữ liệu thiếu |

Hợp đồng sản phẩm phải xác định hệ thống xử lý các trường hợp này như thế nào. Ví dụ, API cập nhật hồ sơ có thể hiểu thuộc tính bị bỏ qua là “giữ nguyên”, `null` là “xóa giá trị”, còn chuỗi rỗng là không hợp lệ. API tạo mới có thể áp dụng quy tắc khác. Không nên tự suy ra rằng `null`, `""` và trường không xuất hiện là tương đương.

## 2. Mô hình hóa miền giá trị của từng trường

Miền giá trị (*data domain*) là tập hợp các giá trị mà trường có thể nhận theo quy tắc đã xác định. Có thể chia miền dữ liệu thành một số dạng phổ biến.

### 2.1. Miền rời rạc và tập giá trị liệt kê

Miền rời rạc gồm các giá trị tách biệt, thường gặp ở số đếm, mã trạng thái, loại tài khoản hoặc lựa chọn cấu hình.

Ví dụ:

| Trường | Miền hợp lệ | Ví dụ không hợp lệ |
|---|---|---|
| `party_size` | Số nguyên từ 1 đến 12 | 0, -1, 1.5, 13 |
| `status` | `DRAFT`, `ACTIVE`, `CLOSED` | `UNKNOWN`, `active` nếu phân biệt hoa/thường |
| `priority` | `LOW`, `NORMAL`, `HIGH` | `URGENT` nếu không được định nghĩa |

Với enum, cần kiểm tra cả giá trị hợp lệ, giá trị ngoài tập, cách viết khác nhau, giá trị cũ sau khi hệ thống nâng cấp và giá trị chưa biết từ hệ thống tích hợp. Nếu API phân biệt chữ hoa/thường, `ACTIVE` và `active` là hai đầu vào khác nhau. Nếu API chuẩn hóa, kết quả chuẩn hóa phải được nêu rõ.

### 2.2. Miền liên tục hoặc miền số có độ chính xác

Số tiền, trọng lượng, tỷ lệ và kích thước thường có miền số. Ngoài giới hạn, cần xác định đơn vị nhỏ nhất và quy tắc làm tròn.

Ví dụ, số tiền thanh toán có thể được biểu diễn bằng số thập phân với hai chữ số sau dấu thập phân. Các giá trị `10`, `10.0` và `10.00` có thể bằng nhau về giá trị số nhưng khác nhau về định dạng truyền nhận hoặc hiển thị. Test cần xác minh cả giá trị tính toán lẫn quy tắc định dạng nếu chúng là yêu cầu.

Với phần trăm, phải xác định miền là 0–100 hay 0–1, có chấp nhận số âm không, và kết quả có được lưu theo phần trăm hay tỷ lệ. Không nên so sánh hai trường chỉ vì tên hoặc kiểu kỹ thuật giống nhau.

### 2.3. Miền chuỗi và định dạng

Với chuỗi, miền giá trị có thể bị giới hạn bởi:

- Độ dài tối thiểu và tối đa.
- Tập ký tự được chấp nhận, ví dụ chữ số, chữ cái, dấu gạch nối hoặc Unicode.
- Cấu trúc, ví dụ email, mã bưu chính, mã định danh hoặc số điện thoại.
- Quy tắc khoảng trắng đầu/cuối, nhiều khoảng trắng liên tiếp và ký tự xuống dòng.
- Quy tắc chuẩn hóa chữ hoa/thường và dấu tiếng Việt.

Một chuỗi có độ dài hợp lệ vẫn có thể sai định dạng. Ngược lại, một chuỗi đúng định dạng vẫn có thể vượt giới hạn độ dài. Hãy thiết kế test riêng cho các thuộc tính này thay vì dùng một chuỗi “đẹp” để đại diện cho tất cả.

Khi kiểm thử Unicode, cần phân biệt số byte, số đơn vị mã và số ký tự mà sản phẩm dùng để tính độ dài. Một ký tự hiển thị có thể được tạo bởi nhiều code point. Nếu giới hạn độ dài là quy tắc nghiệp vụ, tài liệu cần xác định cách đếm để kết quả kỳ vọng không mơ hồ.

### 2.4. Miền ngày và thời điểm

Ngày lịch (*date*) và thời điểm (*timestamp*) không phải cùng một khái niệm. Ngày sinh thường là ngày không gắn múi giờ; thời điểm đặt lịch cần một mốc thời gian xác định và có thể kèm múi giờ.

Các yếu tố cần mô hình hóa gồm:

- Định dạng được chấp nhận, ví dụ `YYYY-MM-DD` hoặc timestamp ISO 8601.
- Mốc sớm nhất và muộn nhất.
- Có chấp nhận ngày nhuận hay không, và cách xử lý ngày không tồn tại.
- Múi giờ dùng để nhập, lưu trữ, hiển thị và so sánh.
- Quy tắc khi thời điểm nằm đúng đầu hoặc cuối khoảng cho phép.
- Hành vi khi thời gian địa phương bị lặp hoặc không tồn tại do chuyển đổi giờ mùa hè, nếu hệ thống phục vụ vùng có áp dụng quy tắc này.

Đối với hệ thống chỉ phục vụ một vùng giờ, vẫn cần ghi rõ múi giờ nghiệp vụ và cách chuyển đổi. Một timestamp thiếu offset có thể bị diễn giải khác nhau giữa máy khách, máy chủ và cơ sở dữ liệu.

## 3. Xác định khoảng giá trị và ranh giới

Khoảng giá trị mô tả miền theo giới hạn dưới và giới hạn trên. Cần xác định rõ mỗi đầu mút có được chấp nhận hay không.

| Ký hiệu | Diễn giải | Ví dụ |
|---|---|---|
| `[a, b]` | Bao gồm cả hai đầu | `1 ≤ x ≤ 12` |
| `(a, b)` | Không bao gồm hai đầu | `0 < x < 100` |
| `[a, b)` | Bao gồm đầu dưới, loại đầu trên | `0 ≤ x < 24` |
| `(a, b]` | Loại đầu dưới, bao gồm đầu trên | `0 < x ≤ 100` |

Với miền rời rạc, các giá trị ngay trước và sau ranh giới phụ thuộc vào bước hợp lệ. Nếu số lượng chỉ nhận số nguyên, quanh giới hạn 1 có thể chọn 0, 1 và 2. Với số tiền có độ chính xác đến 0,01 đồng, giá trị ngay dưới 300.000,00 đồng là 299.999,99 đồng. Không nên mặc định “ngay dưới” luôn là trừ 1 nếu đơn vị nhỏ nhất khác 1.

### Chọn dữ liệu biên theo miền

Ví dụ trường `party_size` cho phép số nguyên từ 1 đến 12:

| Dữ liệu | Vị trí | Kết quả mong đợi |
|---:|---|---|
| 0 | Ngay dưới giới hạn dưới | Từ chối |
| 1 | Đúng giới hạn dưới | Chấp nhận |
| 2 | Ngay trên giới hạn dưới | Chấp nhận |
| 11 | Ngay dưới giới hạn trên | Chấp nhận |
| 12 | Đúng giới hạn trên | Chấp nhận |
| 13 | Ngay trên giới hạn trên | Từ chối |

Đối với chuỗi có độ dài từ 3 đến 40 ký tự, có thể chọn độ dài 2, 3, 4, 39, 40 và 41. Ngoài độ dài, cần có dữ liệu đúng/sai định dạng để kiểm tra hai quy tắc độc lập.

Đối với ngày được phép từ ngày hiện tại đến 90 ngày sau đó, hãy xác định “ngày hiện tại” theo múi giờ nào và tại thời điểm nào. Một tập biên có thể gồm ngày hôm qua, hôm nay, ngày thứ 90 và ngày thứ 91. Nếu quy tắc dùng thời điểm thay vì ngày lịch, cần kiểm tra cả giờ, phút và độ chính xác của timestamp.

### Phân biệt biên của trường với biên của quy tắc

Giới hạn của một trường có thể khác với giới hạn phát sinh từ quan hệ giữa nhiều trường. Ví dụ `child_count` có thể nhận số nguyên từ 0 đến 12 khi xét riêng, nhưng trong một bản đặt chỗ cụ thể, số trẻ không được vượt `party_size`. Khi `party_size = 2`, giá trị `child_count = 3` vi phạm quan hệ dù vẫn nằm trong miền riêng 0–12.

Do đó, thiết kế test cần có hai lớp kiểm tra:

1. **Biên đơn trường:** kiểm tra miền giá trị riêng của từng trường.
2. **Biên quan hệ:** kiểm tra các cặp hoặc nhóm trường ở đúng giới hạn của quy tắc kết hợp.

## 4. Mô hình hóa quan hệ và ràng buộc giữa các trường

Một bản ghi thường hợp lệ nhờ nhiều trường phối hợp với nhau. Ràng buộc liên trường (*cross-field constraint*) mô tả điều kiện mà một giá trị chỉ hợp lệ khi xét cùng giá trị khác.

Các dạng quan hệ phổ biến gồm:

### 4.1. Quan hệ thứ tự

Hai trường ngày hoặc số có thể phải tuân theo thứ tự. Ví dụ ngày kết thúc phải sau ngày bắt đầu:

\[
start\_at < end\_at
\]

Các trường hợp quan trọng gồm kết thúc trước khi bắt đầu, bằng đúng thời điểm bắt đầu và sau thời điểm bắt đầu. Nếu yêu cầu cho phép hai mốc bằng nhau, toán tử cần là `≤`; đừng suy ra điều đó từ tên trường.

### 4.2. Quan hệ phụ thuộc có điều kiện

Một trường chỉ bắt buộc hoặc chỉ có miền hợp lệ khi trường khác nhận một giá trị nhất định. Ví dụ:

```text
Nếu contact_method = EMAIL:
    email phải có và đúng định dạng
    phone phải vắng mặt theo chính sách ví dụ

Nếu contact_method = SMS:
    phone phải có và đúng định dạng
    email phải vắng mặt theo chính sách ví dụ
```

Quan hệ này có thể được biểu diễn bằng bảng quyết định:

| contact_method | email | phone | Kết quả |
|---|---|---|---|
| EMAIL | Hợp lệ | Vắng mặt | Chấp nhận |
| EMAIL | Thiếu hoặc sai định dạng | Vắng mặt | Từ chối |
| EMAIL | Hợp lệ | Có giá trị | Từ chối theo chính sách ví dụ |
| SMS | Vắng mặt | Hợp lệ | Chấp nhận |
| SMS | Vắng mặt | Thiếu hoặc sai định dạng | Từ chối |
| SMS | Có giá trị | Hợp lệ | Từ chối theo chính sách ví dụ |
| Giá trị khác | Bất kỳ | Bất kỳ | Từ chối |

Đây là chính sách giả định để minh họa. Sản phẩm thực tế có thể cho phép lưu cả email và số điện thoại dù chỉ chọn một kênh liên hệ. Khi đó, bảng và kết quả kỳ vọng phải phản ánh đúng quy tắc đã xác nhận.

### 4.3. Quan hệ bao hàm và loại trừ

Một trường có thể phải nằm trong phạm vi của trường khác, hoặc hai lựa chọn không được xuất hiện đồng thời.

Ví dụ:

\[
0 \le child\_count \le party\_size
\]

Hoặc hai trường `individual_tax_id` và `business_tax_id` không được cùng có giá trị trong một loại hồ sơ. Những quy tắc này cần test cả trường hợp hợp lệ ở ranh giới và trường hợp vượt ranh giới.

### 4.4. Quan hệ số học và tính nhất quán

Các trường tổng, thành phần, thuế, giảm giá hoặc số dư thường có quan hệ tính toán:

\[
total = subtotal - discount + tax + shipping\_fee
\]

Nếu công thức là quy tắc sản phẩm, cần kiểm tra từng thành phần và kết quả cuối. Hãy xác định rõ thứ tự làm tròn, độ chính xác trung gian, cách xử lý giá trị âm và giới hạn giảm giá. Hai phép tính dùng cùng công thức nhưng làm tròn ở thời điểm khác nhau có thể tạo kết quả khác nhau.

Ví dụ, nếu giảm giá không được vượt quá tiền hàng:

\[
0 \le discount \le subtotal
\]

Test cần bao gồm giảm giá bằng 0, bằng đúng subtotal và lớn hơn subtotal; đồng thời kiểm tra `subtotal` âm hoặc thiếu theo miền của chính trường đó.

### 4.5. Quan hệ tổng hợp và tham chiếu

Một bản ghi có thể hợp lệ khi tổng các phần tử thỏa điều kiện, hoặc khi mã tham chiếu tồn tại ở thực thể khác.

Ví dụ:

- Tổng số lượng các dòng hàng phải bằng số lượng tổng trên đơn.
- Tổng tỷ lệ phân bổ phải bằng 100% theo độ chính xác được quy định.
- `customer_id` phải tham chiếu đến khách hàng tồn tại và được phép giao dịch.
- Ngày hiệu lực của hợp đồng phải nằm trong thời hạn của chính sách áp dụng.

Các quan hệ này cần dữ liệu ở nhiều bản ghi hoặc nhiều dịch vụ. Test case phải mô tả trạng thái dữ liệu liên quan trước khi chạy và cách xác minh tính nhất quán sau khi chạy.

## 5. Xây dựng mô hình dữ liệu ví dụ cho thiết kế test

Giả sử một dịch vụ nhận đặt chỗ. Mô hình rút gọn gồm các trường sau:

| Trường | Kiểu / miền riêng | Bắt buộc | Quy tắc liên quan |
|---|---|---|---|
| `start_at` | Thời điểm hợp lệ theo ISO 8601 | Có | Phải trước `end_at` |
| `end_at` | Thời điểm hợp lệ theo ISO 8601 | Có | Phải sau `start_at` |
| `party_size` | Số nguyên 1–12 | Có | Là giới hạn trên của `child_count` |
| `child_count` | Số nguyên 0–12 | Có | Không lớn hơn `party_size` |
| `contact_method` | `EMAIL` hoặc `SMS` | Có | Quyết định trường liên hệ bắt buộc |
| `email` | Chuỗi đúng định dạng email | Có điều kiện | Bắt buộc khi chọn EMAIL |
| `phone` | Chuỗi số điện thoại theo vùng hỗ trợ | Có điều kiện | Bắt buộc khi chọn SMS |

Các quy tắc chính có thể mô tả như sau:

```mermaid
flowchart TD
    A[Đọc dữ liệu đặt chỗ] --> B{Các trường bắt buộc có mặt?}
    B -- Không --> X[Từ chối dữ liệu]
    B -- Có --> C{party_size từ 1 đến 12?}
    C -- Không --> X
    C -- Có --> D{child_count từ 0 và không vượt party_size?}
    D -- Không --> X
    D -- Có --> E{start_at trước end_at?}
    E -- Không --> X
    E -- Có --> F{contact_method?}
    F -- EMAIL --> G{email hợp lệ và phone vắng mặt?}
    F -- SMS --> H{phone hợp lệ và email vắng mặt?}
    G -- Có --> Y[Chấp nhận]
    H -- Có --> Y
    G -- Không --> X
    H -- Không --> X
    F -- Giá trị khác --> X
```

Sơ đồ giả định thứ tự kiểm tra và chính sách chỉ giữ một trường liên hệ như bảng ở phần trước. Nếu hệ thống trả về nhiều lỗi cùng lúc, cần xác định lỗi nào được ưu tiên hoặc có trả danh sách lỗi; không nên mặc định hệ thống dừng ở điều kiện đầu tiên.

### Tạo bộ dữ liệu nền hợp lệ

Trước khi tạo dữ liệu lỗi, hãy xác định một bản ghi nền thỏa mãn tất cả quy tắc. Ví dụ:

```json
{
  "start_at": "2027-01-10T09:00:00+07:00",
  "end_at": "2027-01-10T11:00:00+07:00",
  "party_size": 2,
  "child_count": 1,
  "contact_method": "EMAIL",
  "email": "guest@example.test"
}
```

Đây là dữ liệu giả lập. Múi giờ, định dạng timestamp, miền email và quy tắc liên hệ phải được điều chỉnh theo hợp đồng thực tế. Bộ dữ liệu nền giúp thay đổi từng điều kiện có kiểm soát: khi muốn kiểm tra một quy tắc, giữ các trường còn lại ở trạng thái hợp lệ để kết quả không bị nhiễu bởi lỗi khác.

## 6. Chọn dữ liệu để kiểm tra miền và quan hệ

Một chiến lược thực tế là đi từ đơn giản đến kết hợp.

### Bước 1: Kiểm tra miền riêng của từng trường

Với mỗi trường, chọn ít nhất một giá trị hợp lệ đại diện, các giá trị biên và một số lớp không hợp lệ có ý nghĩa. Ví dụ với `party_size`:

| Test ID | Giá trị | Mục tiêu |
|---|---:|---|
| DM-PS-01 | 1 | Biên dưới hợp lệ |
| DM-PS-02 | 2 | Giá trị hợp lệ gần biên dưới |
| DM-PS-03 | 12 | Biên trên hợp lệ |
| DM-PS-04 | 0 | Dưới miền hợp lệ |
| DM-PS-05 | 13 | Trên miền hợp lệ |
| DM-PS-06 | 1.5 | Sai kiểu/độ nguyên nếu API yêu cầu integer |
| DM-PS-07 | `null` | Kiểm tra khả năng null |
| DM-PS-08 | Thiếu thuộc tính | Kiểm tra quy tắc bắt buộc |

Không phải mọi giá trị đều áp dụng cho mọi giao thức. Ví dụ `1.5` có thể bị từ chối ở lớp phân tích JSON hoặc được ép kiểu; điều cần kiểm tra là hành vi đã quy định trong hợp đồng API.

### Bước 2: Kiểm tra từng quan hệ bằng cách giữ dữ liệu nền ổn định

Với quan hệ `child_count ≤ party_size`, dùng các cặp dữ liệu sau:

| Test ID | party_size | child_count | Mục tiêu |
|---|---:|---:|---|
| REL-CH-01 | 2 | 0 | Biên dưới của số trẻ |
| REL-CH-02 | 2 | 2 | Hai trường bằng nhau tại biên quan hệ |
| REL-CH-03 | 2 | 1 | Quan hệ hợp lệ ở giữa |
| REL-CH-04 | 2 | 3 | Vượt giới hạn do trường cha quy định |
| REL-CH-05 | 1 | 2 | Kiểm tra quan hệ khi trường cha ở biên dưới |

Lưu ý `child_count = 13` có thể vi phạm cả miền riêng và quan hệ. Nếu mục tiêu là xác định riêng lỗi quan hệ, chọn `party_size = 2`, `child_count = 3` để `child_count` vẫn nằm trong miền riêng 0–12 nhưng vi phạm quan hệ. Cách chọn dữ liệu này giúp biết rõ quy tắc nào được kiểm tra.

### Bước 3: Kiểm tra quan hệ thứ tự

Với `start_at < end_at`, có thể dùng:

| Test ID | start_at | end_at | Kết quả mong đợi |
|---|---|---|---|
| REL-DT-01 | 09:00 | 10:00 cùng ngày | Chấp nhận |
| REL-DT-02 | 09:00 | 09:00 cùng ngày | Từ chối vì hai mốc bằng nhau |
| REL-DT-03 | 10:00 | 09:00 cùng ngày | Từ chối vì kết thúc trước bắt đầu |
| REL-DT-04 | 23:30 ngày 10 | 00:30 ngày 11 | Chấp nhận nếu thời lượng qua nửa đêm được phép |

Khi làm việc với timestamp có offset, hãy so sánh thời điểm tuyệt đối theo quy tắc hệ thống. Hai chuỗi có giờ địa phương khác nhau vẫn có thể biểu diễn cùng một thời điểm. Nếu sản phẩm giới hạn thời lượng tối thiểu/tối đa, cần bổ sung kiểm tra biên cho `end_at - start_at`.

### Bước 4: Kiểm tra phụ thuộc có điều kiện

Với `contact_method`, không chỉ kiểm tra từng giá trị enum. Cần kết hợp nó với trường liên hệ:

| Test ID | contact_method | email | phone | Mục tiêu |
|---|---|---|---|---|
| REL-CM-01 | EMAIL | Hợp lệ | Vắng mặt | Tổ hợp hợp lệ |
| REL-CM-02 | EMAIL | Thiếu | Vắng mặt | Thiếu trường phụ thuộc |
| REL-CM-03 | EMAIL | Sai định dạng | Vắng mặt | Sai miền của trường phụ thuộc |
| REL-CM-04 | SMS | Vắng mặt | Hợp lệ | Tổ hợp hợp lệ |
| REL-CM-05 | SMS | Vắng mặt | Thiếu | Thiếu trường phụ thuộc |
| REL-CM-06 | SMS | Vắng mặt | Sai định dạng | Sai miền của trường phụ thuộc |
| REL-CM-07 | EMAIL | Hợp lệ | Có giá trị | Vi phạm quy tắc loại trừ trong ví dụ |
| REL-CM-08 | `FAX` | Vắng mặt | Vắng mặt | Giá trị enum ngoài miền |

Nếu hệ thống cho phép lưu nhiều kênh liên hệ, hãy thay REL-CM-07 bằng trường hợp đúng theo yêu cầu, chẳng hạn xác minh kênh đã chọn vẫn được dùng làm kênh chính.

### Bước 5: Kiểm tra tương tác giữa nhiều quan hệ

Sau khi từng ràng buộc đã được kiểm tra riêng, hãy xem xét các quy tắc có thể tương tác. Ví dụ một bản ghi có thể đồng thời có:

- `party_size` ở giới hạn trên và `child_count` bằng `party_size`.
- `start_at` ở sát ranh giới giờ hoạt động và `end_at` qua ngày kế tiếp.
- `contact_method = SMS` trong khi số điện thoại thuộc vùng không được hỗ trợ.

Khi số trường và số giá trị tăng, toàn bộ tổ hợp có thể tăng rất nhanh. Không nhất thiết phải thử mọi tổ hợp. Hãy dùng bảng quyết định cho các quy tắc logic nhỏ, chọn tổ hợp theo rủi ro, hoặc dùng kỹ thuật tổ hợp như pairwise khi giả định độc lập phù hợp.

Pairwise cố gắng bảo đảm mọi cặp giá trị giữa các tham số được xuất hiện ít nhất một lần. Nó có thể giảm số test cho những tương tác chủ yếu giữa hai yếu tố, nhưng không bảo đảm phát hiện lỗi chỉ xuất hiện khi ba hoặc nhiều điều kiện cùng kết hợp. Với quy tắc có điều kiện, phải đưa ràng buộc vào quá trình tạo tổ hợp để tránh sinh dữ liệu vô nghĩa hoặc không thể xảy ra.

## 7. Mô tả test case cho ràng buộc liên trường

Test case cho quan hệ dữ liệu cần mô tả đầy đủ cả bản ghi, mục tiêu ràng buộc và cách quan sát kết quả.

Ví dụ kiểm tra `child_count` không được vượt `party_size`:

| Thuộc tính | Giá trị |
|---|---|
| Test case ID | TC-REL-CH-004 |
| Mục tiêu | Từ chối số trẻ lớn hơn tổng số khách |
| Liên kết | REQ-BOOKING-CHILD-02, Constraint `0 ≤ child_count ≤ party_size` |
| Tiền điều kiện | Dịch vụ đặt chỗ hoạt động; các trường bắt buộc khác hợp lệ |
| Dữ liệu | `party_size = 2`, `child_count = 3` |
| Bước thực hiện | Gửi yêu cầu tạo đặt chỗ với dữ liệu trên |
| Kết quả kỳ vọng | Yêu cầu bị từ chối theo lỗi ràng buộc số trẻ; không tạo bản ghi đặt chỗ |
| Bằng chứng | HTTP status/body, mã lỗi nghiệp vụ và truy vấn xác minh không có bản ghi mới |

Kết quả kỳ vọng cần chỉ rõ hệ thống từ chối ở lớp nào nếu điều đó thuộc hợp đồng: validation tại API, dịch vụ nghiệp vụ hay ràng buộc cơ sở dữ liệu. Đồng thời cần xác minh không phát sinh tác động phụ như giữ chỗ hoặc gửi thông báo trước khi yêu cầu bị từ chối.

Với một test kiểm tra quan hệ số học, nên xác minh từng thành phần đầu vào, kết quả tính toán, quy tắc làm tròn và giá trị được lưu. Với quan hệ tham chiếu, cần ghi mã bản ghi liên quan và trạng thái của nó trước khi chạy để test có thể tái hiện.

## 8. Truy vết mô hình dữ liệu đến bộ test

Mỗi ràng buộc nên có định danh để liên kết với yêu cầu và test case. Ví dụ:

| Constraint ID | Quy tắc | Test case minh họa | Bằng chứng cần có |
|---|---|---|---|
| DM-01 | `1 ≤ party_size ≤ 12` | DM-PS-01 đến DM-PS-05 | Kết quả validation |
| REL-01 | `0 ≤ child_count ≤ party_size` | REL-CH-01 đến REL-CH-05 | Phản hồi và trạng thái bản ghi |
| REL-02 | `start_at < end_at` | REL-DT-01 đến REL-DT-04 | Kết quả so sánh thời điểm |
| REL-03 | Kênh liên hệ quyết định trường bắt buộc | REL-CM-01 đến REL-CM-08 | Mã lỗi hoặc dữ liệu được lưu |

Khi yêu cầu thay đổi, ví dụ tăng số khách tối đa từ 12 lên 16, nhóm có thể tìm đúng miền dữ liệu, test biên và các quan hệ bị ảnh hưởng. Nếu một trường được đổi từ tùy chọn sang bắt buộc, cần xem lại cả trường hợp thiếu thuộc tính, `null`, chuỗi rỗng và các luồng cập nhật bản ghi cũ.

Không nên chỉ ghi “đã test dữ liệu hợp lệ/không hợp lệ”. Hãy lưu giá trị cụ thể, phiên bản quy tắc, môi trường, kết quả thực tế và bằng chứng. Điều này giúp phân biệt lỗi sản phẩm với dữ liệu kiểm thử được tạo sai.

## 9. Những sai sót thường gặp khi mô hình hóa dữ liệu

- **Chỉ dựa vào kiểu kỹ thuật:** coi mọi chuỗi là hợp lệ vì API nhận string, dù nghiệp vụ yêu cầu enum hoặc định dạng cụ thể.
- **Không xác định đơn vị:** dùng 1 để biểu thị một đơn vị tiền, một phần trăm hoặc một kilogram mà không ghi rõ ý nghĩa.
- **Nhầm thiếu với rỗng:** bỏ qua khác biệt giữa thuộc tính vắng mặt, `null`, chuỗi rỗng, 0 và false.
- **Chỉ kiểm tra biên đơn trường:** các trường đều hợp lệ riêng lẻ nhưng tổ hợp lại vi phạm quy tắc.
- **Bỏ qua độ chính xác:** không kiểm tra làm tròn, số chữ số thập phân hoặc độ phân giải thời gian.
- **Tạo dữ liệu lỗi chồng lấn:** một test cố kiểm tra quan hệ nhưng đồng thời vi phạm nhiều miền khác, khiến khó xác định nguyên nhân.
- **Giả định dữ liệu luôn độc lập:** dùng pairwise hoặc tổ hợp ngẫu nhiên mà không xét các điều kiện phụ thuộc.
- **Không xác minh tác động phụ:** yêu cầu bị từ chối nhưng hệ thống vẫn tạo bản ghi, giữ tài nguyên hoặc gửi thông báo.
- **Không làm rõ quy tắc chưa được đặc tả:** tự chọn cách xử lý cho giá trị biên hoặc trường phụ thuộc rồi xem đó là hành vi chuẩn.

## 10. Quy trình thực hành

Khi nhận một yêu cầu có dữ liệu hoặc biểu mẫu mới, hãy làm theo trình tự:

1. Liệt kê trường dữ liệu và ý nghĩa nghiệp vụ của từng trường.
2. Ghi kiểu, định dạng, đơn vị, độ chính xác, tính bắt buộc, mặc định và quy tắc chuẩn hóa.
3. Xác định miền hợp lệ, các lớp không hợp lệ và giới hạn dưới/trên.
4. Ghi rõ các quan hệ giữa trường: thứ tự, phụ thuộc, bao hàm, loại trừ, công thức, tổng hợp và tham chiếu.
5. Đặt câu hỏi cho những quy tắc chưa rõ, đặc biệt là cách xử lý thiếu, null, rỗng và giá trị đúng tại biên.
6. Tạo một bộ dữ liệu nền hợp lệ, sau đó thay đổi từng trường để kiểm tra miền riêng.
7. Tạo dữ liệu kiểm tra từng quan hệ, giữ các điều kiện khác hợp lệ để cô lập mục tiêu.
8. Bổ sung tổ hợp nhiều trường theo bảng quyết định, rủi ro hoặc pairwise khi phù hợp với giả định.
9. Ghi test case, kết quả kỳ vọng, liên kết yêu cầu và bằng chứng có thể thu thập.
10. Cập nhật mô hình và test khi quy tắc, cấu trúc dữ liệu hoặc hợp đồng tích hợp thay đổi.

Một mô hình dữ liệu tốt giúp nhóm trả lời được ba câu hỏi trước khi chạy test: **mỗi trường được phép nhận những gì, các trường phải phối hợp ra sao, và dữ liệu nào chứng minh hệ thống tuân thủ các quy tắc đó?** Khi miền giá trị và quan hệ được mô tả rõ, bộ test sẽ có dữ liệu đại diện hơn, kết quả kỳ vọng cụ thể hơn và đường truy vết dễ bảo trì hơn.
