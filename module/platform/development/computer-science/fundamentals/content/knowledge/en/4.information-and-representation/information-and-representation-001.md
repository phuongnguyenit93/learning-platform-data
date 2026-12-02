# Phân biệt dữ liệu, thông tin, ý nghĩa và ngữ cảnh diễn giải

Một chương trình nhận được con số `350`. Con số này đang biểu diễn điều gì? Nó có thể là 350 mili giây phản hồi của máy chủ, 350 sản phẩm trong kho, 350 đồng, hoặc một mã định danh. Nếu chương trình chỉ lưu các chữ số, nó chưa có đủ cơ sở để trả lời «350 là tốt hay xấu?», «có cần cảnh báo không?» hay thậm chí «350 thuộc đơn vị nào?».

Trong khoa học máy tính, máy tính lưu trữ và xử lý **biểu diễn của dữ liệu**: bit, byte, chuỗi, số, bản ghi, bảng và nhiều cấu trúc khác. Muốn biến các biểu diễn đó thành kết luận hữu ích, người thiết kế hệ thống phải xác định **dữ liệu nói về điều gì**, **các quy tắc diễn giải** và **bối cảnh sử dụng**. Phân biệt rõ **dữ liệu**, **thông tin**, **ý nghĩa** và **ngữ cảnh** giúp tránh sai lầm ngay từ bước biểu diễn thông tin, xây dựng thuật toán, thiết kế API và truy vấn cơ sở dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt bốn khái niệm bằng định nghĩa thực dụng và một ví dụ xuyên suốt.
2. Giải thích vì sao cùng một dãy bit hoặc chuỗi ký tự có thể được diễn giải thành những giá trị và kết luận khác nhau.
3. Xác định những thông tin ngữ cảnh tối thiểu: kiểu, đơn vị, nguồn, thời điểm, quy tắc nghiệp vụ và phạm vi áp dụng.
4. Phân tích một bản ghi từ hệ thống thực tế thành dữ liệu gốc, kết quả xử lý, ý nghĩa và giới hạn của kết luận.
5. Thiết kế hợp đồng dữ liệu và kiểm tra các lỗi như thiếu dữ liệu, sai đơn vị, nhầm mã trạng thái hoặc suy luận quá mức từ một quan sát.

## 1. Bốn khái niệm khác nhau ở đâu?

Trong phạm vi thiết kế hệ thống thông tin, có thể sử dụng các định nghĩa làm việc sau:

| Khái niệm | Câu hỏi cốt lõi | Ví dụ |
| --- | --- | --- |
| **Dữ liệu** (*data*) | Những giá trị hoặc biểu diễn nào được ghi nhận, truyền hoặc lưu trữ? | `350`, `200`, `"2026-11-29T09:00:00Z"` |
| **Thông tin** (*information*) | Dữ liệu, sau khi được đặt vào cấu trúc và xử lý, cho biết điều gì về một đối tượng hoặc sự kiện? | Một yêu cầu API trả HTTP 200 và mất 350 ms |
| **Ý nghĩa** (*meaning/semantics*) | Giá trị, nhãn hoặc kết quả đó **được hiểu là gì** theo quy ước và quy tắc của miền bài toán? | HTTP 200 biểu thị yêu cầu được xử lý thành công ở cấp giao thức; 350 ms là độ trễ quan sát được |
| **Ngữ cảnh diễn giải** (*context*) | Những điều kiện nào xác định hoặc giới hạn cách hiểu và kết luận? | Đơn vị là ms; đây là một lượt gọi tới dịch vụ cụ thể; ngưỡng cảnh báo là 300 ms; thời điểm đo và phạm vi của chỉ số |

Trong cách dùng hằng ngày, «dữ liệu» và «thông tin» đôi khi được dùng gần như đồng nghĩa. Ở đây ta **phân biệt theo vai trò trong quá trình xử lý** để thiết kế chương trình rõ ràng hơn. Không có quy tắc phổ quát rằng dữ liệu luôn «chưa có ý nghĩa»: một bản ghi có tên trường và đơn vị đã chứa nhiều thông tin ngữ nghĩa. Ngược lại, một kết quả tính toán vẫn có thể vô ích nếu thiếu nguồn gốc hoặc bị diễn giải sai.

### Ví dụ đọc cùng một giá trị qua bốn lớp

Giả sử hệ thống giám sát ghi một sự kiện:

```json
{
  "service": "catalog-api",
  "route": "/tim-kiem",
  "latency_ms": 350,
  "http_status": 200,
  "observed_at": "2026-11-29T09:00:00Z"
}
```

- **Dữ liệu:** đối tượng JSON có năm cặp khóa–giá trị, trong đó `latency_ms` có giá trị số `350`.
- **Thông tin rút ra:** một yêu cầu được ghi nhận tại thời điểm nêu trên, phản hồi với mã HTTP 200 và độ trễ 350 ms.
- **Ý nghĩa theo quy ước:** `http_status: 200` có ý nghĩa «OK» theo mã trạng thái HTTP; `latency_ms` là thời gian theo mili giây, khác với số lượng bản ghi hoặc dung lượng dữ liệu.
- **Ngữ cảnh để đánh giá:** với **quy tắc minh họa** «quá 300 ms thì đánh dấu chậm», yêu cầu này bị đánh dấu chậm; nếu ngưỡng là 500 ms thì nó không bị đánh dấu chậm. Một yêu cầu đơn lẻ không đủ để khẳng định *toàn bộ dịch vụ* đang chậm.

Như vậy, cùng một giá trị 350 có thể góp phần tạo ra những **kết luận khác nhau** khi mục đích đánh giá thay đổi. Ngữ cảnh không phải «phần trang trí» bổ sung sau khi tính xong; nó thường là điều kiện để hiểu đúng dữ liệu ngay từ đầu.

## 2. Từ bit đến thông tin: những tầng biểu diễn

Máy tính hoạt động với các trạng thái nhị phân và biểu diễn dữ liệu thành bit. **Bit** mang giá trị 0 hoặc 1; **byte** thường gồm 8 bit. Bản thân một dãy bit không chỉ định duy nhất nó đang là chữ, số, ảnh, âm thanh hay một phần của cấu trúc phức tạp hơn.

```mermaid
flowchart TD
    A["Bit/byte được lưu hoặc truyền"] --> B["Quy ước mã hóa và kiểu dữ liệu"]
    B --> C["Giá trị có cấu trúc: số, chuỗi, bản ghi"]
    C --> D["Lược đồ, đơn vị và quy tắc miền"]
    D --> E["Thông tin về đối tượng hoặc sự kiện"]
    E --> F["Diễn giải theo mục tiêu và bối cảnh"]
    F --> G["Kết luận hoặc quyết định có giới hạn"]
```

Sơ đồ thể hiện **một luồng diễn giải phổ biến**, không phải việc mỗi tầng tự động biến dữ liệu thành sự thật. Thực tế, các giả định tại mỗi bước đều có thể sai: đọc nhầm kiểu dữ liệu, giải mã sai văn bản, dùng nhầm đơn vị, hoặc gán mã trạng thái sai ý nghĩa.

### 2.1. Cùng một byte, nhiều cách hiểu

Dãy bit `01000001` có giá trị số **65** khi xem là một số nguyên nhị phân không dấu 8 bit. Nếu diễn giải theo mã ASCII, byte đó biểu diễn ký tự **`A`**:

| Biểu diễn | Quy ước áp dụng | Giá trị được diễn giải |
| --- | --- | --- |
| `01000001` | Số nguyên nhị phân không dấu 8 bit | 65 |
| `0x41` | Cách viết byte ở hệ thập lục phân | 65, cũng là cùng byte trên |
| Byte `0x41` | Bảng mã ASCII | Ký tự `A` |
| Chuỗi văn bản `"65"` | Ký tự chữ số trong một tệp | Hai ký tự `6` và `5`, chưa phải kiểu số nguyên |

Giá trị số 65 và chữ `A` **không phải cùng một kiểu thông tin** dù có thể xuất phát từ cùng byte. Chương trình cần một **quy ước giải mã**, rồi mới xử lý đúng.

Ví dụ, trong UTF-8, ký tự `A` được mã hóa bằng byte `0x41`; ký tự `á` (U+00E1, dạng dựng sẵn) được mã hóa bằng hai byte `C3 A1`. Đếm số byte không luôn tương đương đếm số ký tự người dùng nhìn thấy. Cùng một ký tự hiển thị cũng có thể được biểu diễn bằng các chuỗi mã Unicode khác nhau, vì vậy xử lý văn bản, độ dài và so khớp có thể cần quy tắc chuẩn hóa phù hợp.

### 2.2. Kiểu dữ liệu cũng là một phần ngữ cảnh

So sánh các giá trị sau:

```text
42       số nguyên
42.0     số thực theo cách biểu diễn thường gặp
"42"     chuỗi gồm hai ký tự
true     giá trị logic
"true"   chuỗi gồm bốn ký tự
```

Đổi kiểu có thể đổi **các phép toán hợp lệ** và **ý nghĩa xử lý**. Chẳng hạn `"4" + "2"` trong nhiều ngôn ngữ là nối chuỗi thành `"42"`, còn `4 + 2` là phép cộng số học thành `6`. Vì vậy, ngoài giá trị nhìn thấy, đặc tả phải nói rõ hệ thống kỳ vọng **kiểu nào**.

Một số giá trị trông giống số nhưng thực chất là **định danh**: mã bưu chính `"00123"`, mã lớp `"007"` hoặc số điện thoại. Ép chúng thành số nguyên có thể làm mất các số 0 ở đầu hoặc khiến chương trình áp dụng phép toán không có ý nghĩa. Với mã định danh, kiểu chuỗi thường phù hợp hơn.

### 2.3. Cấu trúc dữ liệu bổ sung mối quan hệ

Hai giá trị rời rạc `200` và `350` không cho biết chúng liên quan gì. Khi đặt vào bản ghi:

```json
{
  "http_status": 200,
  "latency_ms": 350
}
```

Tên trường và cấu trúc đã thêm thông tin: một giá trị là mã HTTP, giá trị còn lại là độ trễ. Nếu các bản ghi được gắn với từng `request_id`, ta còn biết những giá trị nào thuộc **cùng một yêu cầu**. Nếu có bảng quan hệ giữa yêu cầu, người dùng và dịch vụ, cấu trúc dữ liệu lại mô tả thêm các mối liên hệ; nhưng việc thiết kế quan hệ không tự bảo đảm nội dung ghi nhận là đúng thực tế.

## 3. Ý nghĩa hình thành từ quy ước, miền bài toán và mục đích

Một hệ thống có thể đọc đúng byte, phân tích đúng JSON mà vẫn **hiểu sai nghiệp vụ**. Nguyên nhân là giá trị cần được ánh xạ vào một miền ý nghĩa đã thống nhất.

### 3.1. Cùng nhãn, nghĩa khác nhau

| Dữ liệu quan sát | Cách hiểu thứ nhất | Cách hiểu thứ hai | Điều cần nêu thêm |
| --- | --- | --- | --- |
| `"M"` | Cỡ áo M | Mã phân loại trong một danh mục | Tên trường, bảng mã, miền sử dụng |
| `7.5` | Điểm trên thang 10 | Điểm trên thang 100 | Thang điểm, quy chế đánh giá |
| `30` | 30 °C | 30 °F | Đơn vị nhiệt độ |
| `0` | Số lượng bằng không | Mã trạng thái 0 quy ước là «bình thường» | Kiểu trường và bảng ý nghĩa các mã |
| `200` | Mã phản hồi HTTP thành công | Một ngưỡng thời gian 200 ms | Loại sự kiện và tên trường |

Với nhiệt độ, **30 °C** và **30 °F** là hai trạng thái vật lý khác nhau; 30 °F tương đương khoảng **−1,11 °C**. Nếu chương trình chỉ giữ `30` mà bỏ đơn vị, không thể khôi phục chắc chắn giá trị nhiệt độ thực từ con số đã lưu.

### 3.2. Cú pháp, ngữ nghĩa và cách sử dụng

Có thể phân biệt ba câu hỏi liên quan:

- **Cú pháp (syntax):** biểu diễn có tuân thủ cấu trúc mong đợi không? Ví dụ một chuỗi có phải JSON hợp lệ?
- **Ngữ nghĩa (semantics):** các trường và giá trị có ý nghĩa gì? Ví dụ `latency_ms` là độ trễ mili giây và `http_status` là mã trạng thái HTTP.
- **Cách dùng trong ngữ cảnh (pragmatics):** với mục tiêu và chính sách cụ thể, nên rút ra kết luận hoặc hành động nào? Ví dụ cảnh báo khi độ trễ vượt ngưỡng của một dịch vụ.

Một chuỗi JSON có thể **hợp lệ về cú pháp** nhưng **không hợp lệ về ngữ nghĩa**:

```json
{
  "latency_ms": -350,
  "http_status": 999
}
```

JSON ở trên phân tích được, nhưng độ trễ âm không phù hợp với định nghĩa thời gian phản hồi thông thường, còn 999 nằm ngoài phạm vi mã trạng thái HTTP chuẩn (100–599). Vì vậy hệ thống phải kiểm tra **giới hạn giá trị** chứ không chỉ kiểm tra cú pháp.

### 3.3. «Đúng giá trị» chưa có nghĩa «đúng kết luận»

Giả sử một lượt gọi API nhận HTTP 200. Ta có thể kết luận **máy chủ trả mã 200**. Nhưng chỉ từ dữ liệu đó chưa đủ để kết luận:

- Người dùng đã nhận được kết quả đúng theo nhu cầu.
- Mọi thành phần phụ thuộc đều khỏe mạnh.
- Hệ thống có độ trễ thấp trong cả ngày.
- Không có lỗi nghiệp vụ ẩn trong nội dung phản hồi.

Ý nghĩa của một mã phải được giới hạn theo **điều nó thực sự xác nhận**. Dữ liệu có thể đúng nhưng một kết luận vượt phạm vi vẫn sai.

## 4. Ngữ cảnh diễn giải gồm những gì?

Ngữ cảnh là tập điều kiện cho biết **ai** ghi nhận, **khi nào**, **ở đâu**, **bằng quy tắc nào** và **cho mục đích nào**. Không phải hệ thống nào cũng cần lưu mọi yếu tố; điều cần thiết phụ thuộc câu hỏi phải trả lời.

| Thành phần ngữ cảnh | Câu hỏi cần làm rõ | Sai sót nếu thiếu |
| --- | --- | --- |
| **Đơn vị và thang đo** | ms hay s, °C hay °F, điểm /10 hay /100? | So sánh sai cỡ đại lượng hoặc ngưỡng |
| **Kiểu và lược đồ (schema)** | Trường thuộc kiểu gì, có bắt buộc không, quan hệ với trường khác ra sao? | Đọc nhầm chuỗi thành số hoặc gắn nhầm giá trị |
| **Nguồn và cách thu thập** | Dữ liệu từ cảm biến, người nhập, tệp, API hay phép tính? | Tin nhầm dữ liệu chưa kiểm chứng hoặc đo theo phương pháp khác |
| **Thời điểm và múi giờ** | Dữ liệu phản ánh thời điểm nào, còn mới không? | Kết luận từ trạng thái cũ, lệch hạn chót |
| **Định nghĩa mã và phiên bản** | Mã 1/0 hay các trạng thái có nghĩa gì trong phiên bản quy tắc nào? | Đổi quy ước nhưng vẫn dùng logic cũ |
| **Phạm vi và độ chi tiết** | Một sự kiện, một người dùng, một giờ hay cả hệ thống? | Khái quát hóa từ một quan sát đơn lẻ |
| **Mục tiêu và ngưỡng đánh giá** | Đang xét tính hợp lệ, tốc độ hay khả dụng? Ngưỡng là bao nhiêu? | «Đạt»/«không đạt» tùy tiện |
| **Quyền truy cập và bảo mật** | Ai có quyền xem hoặc sử dụng giá trị? | Diễn giải đúng nhưng đưa dữ liệu tới người không có quyền |

### 4.1. Thời gian: cùng thời điểm, hai cách hiển thị

```text
2026-11-29T09:00:00Z
2026-11-29T16:00:00+07:00
```

Hai chuỗi trên chỉ **cùng một thời điểm**. Ký hiệu `Z` biểu thị UTC, còn `+07:00` là chênh lệch bảy giờ so với UTC. Nếu chỉ lưu `"09:00"` mà không có ngày và múi giờ, chương trình không thể xác định duy nhất thời điểm thực tế. Với hạn nộp bài, thời điểm kích hoạt sự kiện, lịch sử giao dịch hay log hệ thống, sự thiếu hụt đó có thể làm kết quả sai.

### 4.2. Định dạng số tùy quy ước địa phương

Chuỗi `"1,234"` có thể được hiểu là **một nghìn hai trăm ba mươi bốn** ở nơi dấu phẩy ngăn nhóm hàng nghìn, hoặc **một phẩy hai ba bốn** ở nơi dấu phẩy là dấu thập phân. Bởi vậy, đầu vào từ tệp CSV, biểu mẫu hay hệ thống nước ngoài cần **quy tắc phân tích định dạng** rõ ràng. Không nên đoán giá trị chỉ bằng cách loại bỏ mọi dấu chấm hoặc dấu phẩy.

Đối với tiền tệ, cả **đơn vị tiền** và **cách làm tròn** đều có thể thay đổi kết quả. Bài toán thanh toán không nên gộp các giá trị `100 USD` và `100 VND` thành cùng một số `100`.

### 4.3. Dữ liệu thiếu khác dữ liệu bằng không

Ví dụ bảng số lượng sản phẩm:

| Giá trị ghi nhận | Cách hiểu có thể có |
| --- | --- |
| `0` | Đã đo và xác nhận số lượng bằng 0 |
| `null` | Không có giá trị tại trường này theo biểu diễn JSON; chưa đủ để biết vì sao |
| Trường hoàn toàn vắng mặt | Nguồn không gửi trường đó; có thể do phiên bản schema hoặc lỗi |
| `""` | Chuỗi rỗng; với trường số lượng thường không hợp lệ nếu chưa có quy tắc chuyển đổi |
| `"N/A"` | Quy ước ký hiệu «không áp dụng» nếu được định nghĩa; nếu không thì chỉ là chuỗi |

**Thiếu**, **không áp dụng**, **chưa đo** và **bằng 0** là các trạng thái khác nhau. Việc tự thay mọi giá trị thiếu bằng 0 có thể khiến báo cáo tồn kho, doanh thu hoặc chỉ số vận hành sai lệch.

## 5. Ví dụ xuyên suốt: biến bản ghi API thành kết luận có điều kiện

Ta phân tích bài toán: **«Một lượt gọi dịch vụ có vượt ngưỡng độ trễ cho phép hay không?»**

Đặc tả minh họa:

- Mỗi bản ghi thuộc **một** yêu cầu tới dịch vụ; bao gồm tên dịch vụ, đường dẫn, độ trễ, mã HTTP và thời điểm.
- `latency_ms` là số nguyên không âm, tính bằng mili giây.
- `http_status` là số nguyên từ 100 đến 599. Mã trong khoảng 200–299 được xếp vào nhóm **2xx**.
- `observed_at` phải là thời gian ISO 8601 có thông tin múi giờ.
- Ngưỡng độ trễ do **người gọi cung cấp**, tính bằng ms; **vượt ngưỡng** nghĩa là `latency_ms > nguong_ms`, còn **bằng ngưỡng** chưa vượt.

Ta cố ý giữ ngưỡng thành tham số thay vì chôn nó trong hàm: nếu dịch vụ có chính sách khác, phần phân tích vẫn sử dụng được. Đây là điểm khác biệt giữa **dữ liệu quan sát**, **quy tắc diễn giải** và **kết quả đánh giá**.

### 5.1. Tách đầu vào, quy tắc và kết quả

| Thành phần | Nội dung |
| --- | --- |
| **Input từ bản ghi** | `service`, `route`, `latency_ms`, `http_status`, `observed_at` |
| **Input ngữ cảnh** | `nguong_ms` và định nghĩa «vượt ngưỡng» |
| **Kiểm tra hợp lệ** | Đúng kiểu, độ trễ không âm, mã HTTP trong phạm vi, thời gian có múi giờ |
| **Quy tắc xử lý** | `thuoc_nhom_2xx = 200 <= http_status < 300`; `cham = latency_ms > nguong_ms` |
| **Output** | Thông tin dịch vụ, thời điểm chuẩn hóa và hai đánh giá riêng: nhóm 2xx, độ trễ vượt ngưỡng |

### 5.2. Cài đặt tham khảo bằng Python

```python
from datetime import datetime, timezone


def phan_tich_yc(ban_ghi: dict, nguong_ms: int) -> dict:
    """Diễn giải một bản ghi HTTP theo ngưỡng được cung cấp."""
    if type(nguong_ms) is not int or nguong_ms < 0:
        raise ValueError("nguong_ms phải là số nguyên không âm")
    if not isinstance(ban_ghi, dict):
        raise TypeError("ban_ghi phải là dict")

    for truong in (
        "service", "route", "latency_ms",
        "http_status", "observed_at",
    ):
        if truong not in ban_ghi:
            raise ValueError(f"Thiếu trường bắt buộc: {truong}")

    for truong in ("service", "route"):
        gia_tri = ban_ghi[truong]
        if not isinstance(gia_tri, str) or not gia_tri.strip():
            raise ValueError(f"{truong} phải là chuỗi không rỗng")

    do_tre = ban_ghi["latency_ms"]
    ma_http = ban_ghi["http_status"]
    if type(do_tre) is not int or do_tre < 0:
        raise ValueError("latency_ms phải là số nguyên không âm")
    if type(ma_http) is not int or not 100 <= ma_http <= 599:
        raise ValueError("http_status phải là số nguyên 100–599")

    chuoi_gio = ban_ghi["observed_at"]
    if not isinstance(chuoi_gio, str):
        raise ValueError("observed_at phải là chuỗi ISO 8601")
    try:
        thoi_diem = datetime.fromisoformat(
            chuoi_gio.replace("Z", "+00:00")
        )
    except ValueError as exc:
        raise ValueError("observed_at sai định dạng") from exc
    if thoi_diem.tzinfo is None or thoi_diem.utcoffset() is None:
        raise ValueError("observed_at phải có múi giờ")

    return {
        "service": ban_ghi["service"],
        "route": ban_ghi["route"],
        "observed_at_utc": thoi_diem.astimezone(
            timezone.utc
        ).isoformat(),
        "thuoc_nhom_http_2xx": 200 <= ma_http < 300,
        "vuot_nguong_do_tre": do_tre > nguong_ms,
        "do_tre_ms": do_tre,
        "nguong_ms": nguong_ms,
    }


su_kien = {
    "service": "catalog-api",
    "route": "/tim-kiem",
    "latency_ms": 350,
    "http_status": 200,
    "observed_at": "2026-11-29T09:00:00Z",
}

ket_qua = phan_tich_yc(su_kien, nguong_ms=300)
print(ket_qua["thuoc_nhom_http_2xx"])  # True
print(ket_qua["vuot_nguong_do_tre"])  # True

ket_qua_khac = phan_tich_yc(su_kien, nguong_ms=500)
print(ket_qua_khac["vuot_nguong_do_tre"])  # False
```

Hàm mô tả rõ **đầu vào nào do phép đo cung cấp**, **đầu vào nào là quy tắc đánh giá**, và **kết quả nào được suy ra**. Với cùng bản ghi, chỉ cần đổi `nguong_ms` từ 300 sang 500 là kết luận «vượt ngưỡng» đổi từ đúng sang sai. Điều đó không có nghĩa phép đo 350 ms đã thay đổi.

Kiểm tra `type(x) is int` nhằm từ chối cả `True` và `False` ở những trường đòi hỏi số nguyên; trong Python, `bool` là kiểu con của `int`. Hàm cũng phân biệt bản ghi không hợp lệ với trường hợp hợp lệ nhưng chậm. Để phù hợp sản phẩm thực tế, lớp nhận HTTP/JSON có thể thêm bước chuẩn hóa trước khi gọi hàm, ví dụ đổi thời gian từ giây sang mili giây bằng quy tắc chính xác đã thống nhất.

**Giới hạn cần nhớ:** `thuoc_nhom_http_2xx = True` chỉ nói mã phản hồi thuộc nhóm 2xx; điều đó không tự chứng minh nghiệp vụ người dùng thành công. `vuot_nguong_do_tre = True` chỉ nói **một quan sát** vượt **một ngưỡng**; không chứng minh cả dịch vụ mất khả dụng.

### 5.3. Tại sao không kết luận sức khỏe hệ thống chỉ từ một bản ghi?

Giả sử nhóm vận hành định nghĩa: «Cảnh báo khi **phân vị thứ 95 của độ trễ (p95)** trong cửa sổ năm phút vượt 300 ms, với số mẫu tối thiểu theo chính sách giám sát». Bài toán này khác hoàn toàn việc xét độ trễ của **một yêu cầu**.

Để tính p95 theo chính sách, cần thu thập **tập bản ghi đủ điều kiện**, xác định khoảng thời gian, xử lý bản ghi lỗi/thiếu và lựa chọn cách tính phân vị. Khi đó, **đơn vị phân tích** chuyển từ một sự kiện sang một nhóm sự kiện. Một yêu cầu chậm có thể tồn tại trong hệ thống mà p95 vẫn thấp; ngược lại, nhiều yêu cầu chậm có thể khiến p95 vượt ngưỡng.

Các kết luận phải đi cùng **phạm vi dữ liệu**. Đây là lý do cần phân biệt **sự kiện quan sát** với **chỉ số tổng hợp** và **đánh giá theo chính sách**.

## 6. Chất lượng dữ liệu và độ tin cậy của thông tin

Một giá trị được giải mã chính xác chưa chắc phản ánh đúng thực tế. Dữ liệu đo có thể sai do cảm biến, đồng hồ không đồng bộ, lỗi ghi log, nhập thủ công, mất bản ghi hoặc phương pháp thu thập không phù hợp.

### Các khía cạnh cần kiểm tra

| Khía cạnh | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Độ chính xác** (*accuracy*) | Giá trị có phản ánh đúng đối tượng/sự kiện không? | Bộ đo có tính cả thời gian chờ như định nghĩa «latency» không? |
| **Tính đầy đủ** (*completeness*) | Những trường và bản ghi cần thiết đã có đủ chưa? | Có mất log khi máy chủ quá tải không? |
| **Tính nhất quán** (*consistency*) | Các nguồn và trường có mâu thuẫn không? | Một nguồn ghi ms, nguồn khác ghi s nhưng không chuyển đổi |
| **Tính kịp thời** (*timeliness*) | Dữ liệu có còn phù hợp với thời điểm ra quyết định không? | Tồn kho sáng nay có thể không còn đúng chiều nay |
| **Nguồn gốc** (*provenance*) | Ai/điều gì tạo ra dữ liệu, khi nào, bằng phương pháp nào? | Log do proxy ghi khác với thời gian đo từ trình duyệt |
| **Tính đại diện** (*representativeness*) | Mẫu đo có phản ánh nhóm mà ta muốn suy luận không? | Chỉ đo một vùng mạng nhưng kết luận toàn cầu |

Đôi khi dữ liệu «đã qua xử lý» vẫn thiếu đáng tin cậy hơn dữ liệu thô ban đầu, ví dụ một bảng tổng hợp bị mất điều kiện lọc hoặc áp dụng sai múi giờ. **Xử lý không tự biến dữ liệu thành chân lý.**

### 6.1. Phân biệt sự kiện, suy luận và quyết định

Một quy trình có thể chia thành ba lớp:

1. **Ghi nhận:** «Yêu cầu R mất 350 ms».
2. **Suy luận có điều kiện:** «350 ms vượt ngưỡng 300 ms của cấu hình A».
3. **Quyết định:** «Đánh dấu lượt gọi này để theo dõi» hoặc «mở cảnh báo khi thêm các điều kiện tổng hợp được đáp ứng».

Từ bước 1 đến bước 2 cần có **quy tắc**. Từ bước 2 đến bước 3 cần có **chính sách hành động**. Không nên gộp cả ba thành phát biểu «dịch vụ hỏng» nếu các điều kiện chứng minh chưa đủ.

### 6.2. Thiếu dữ liệu không phải bằng chứng cho một trạng thái

Ví dụ, nếu hệ thống không nhận được bản ghi giám sát nào trong một phút, điều đó có thể do:

- Dịch vụ thực sự không có yêu cầu.
- Bộ ghi log bị lỗi hoặc không kết nối.
- Đường truyền đẩy log bị chậm.
- Bộ lọc làm mất một phần dữ liệu.

Không thể từ «không thấy log» suy ra chắc chắn «không có lỗi». Khi thiếu dữ liệu ảnh hưởng quyết định, đầu ra nên có trạng thái như **«chưa đủ dữ liệu»** hoặc **«không xác định»**, thay vì tự gán giá trị thành công.

## 7. Từ dữ liệu đến chương trình: schema, API và cơ sở dữ liệu

Một **hợp đồng dữ liệu** (*data contract*) cho biết bên tạo dữ liệu và bên sử dụng dữ liệu thống nhất điều gì. Nó thường bao gồm:

- Tên trường, kiểu, tính bắt buộc, đơn vị và tập giá trị hợp lệ.
- Ý nghĩa của mã và quy tắc xử lý `null`, chuỗi rỗng hoặc trường vắng mặt.
- Múi giờ, định dạng ngày giờ và độ chính xác khi đo.
- Nguồn gốc, phiên bản schema và các giả định khi kết hợp nhiều nguồn.
- Quy tắc lỗi và cách phản hồi khi dữ liệu không thỏa hợp đồng.

### 7.1. Ví dụ hợp đồng của một sự kiện đo API

| Trường | Kiểu ví dụ | Ý nghĩa | Điều kiện tối thiểu |
| --- | --- | --- | --- |
| `service` | String | Dịch vụ phát sinh sự kiện | Không rỗng |
| `route` | String | Đường dẫn được ghi nhận | Không rỗng |
| `latency_ms` | Integer | Độ trễ của yêu cầu theo mili giây | Từ 0 trở lên |
| `http_status` | Integer | Mã phản hồi HTTP | Từ 100 đến 599 |
| `observed_at` | String ISO 8601 | Thời điểm quan sát, có múi giờ | Phân tích được thành thời điểm xác định |

Hợp đồng trên **chưa xác định mọi chi tiết** của phép đo độ trễ. Khi hai dịch vụ cùng dùng một trường `latency_ms`, vẫn cần làm rõ nó đo từ phía máy khách, proxy hay máy chủ; có bao gồm thời gian thiết lập kết nối hay không. Nếu định nghĩa khác nhau, so sánh trực tiếp các giá trị có thể gây hiểu lầm.

### 7.2. Chương trình vận hành qua nhiều tầng

```mermaid
flowchart LR
    A["Hệ điều hành / mạng\nnhận byte"] --> B["Giải mã JSON\nvà kiểm tra schema"]
    B --> C["Chuẩn hóa đơn vị\nvà thời điểm"]
    C --> D["Thuật toán, logic\nvà quy tắc nghiệp vụ"]
    D --> E["Thông tin và\nkết quả có điều kiện"]
    E --> F["API / giao diện /\ncơ sở dữ liệu"]
```

Mỗi tầng có thể xảy ra loại lỗi khác nhau:

- **Mạng/hệ điều hành:** byte bị thiếu, luồng bị ngắt, tệp không thể đọc.
- **Biểu diễn:** chuỗi không phải JSON hợp lệ hoặc encoding không khớp.
- **Schema:** trường sai kiểu, thiếu, giá trị nằm ngoài miền.
- **Ngữ nghĩa:** đơn vị sai hoặc tên trường được hiểu theo một định nghĩa khác.
- **Thuật toán:** công thức hoặc điều kiện logic sai.
- **Nghiệp vụ:** ngưỡng đánh giá không còn phù hợp với quy định mới.

Vì vậy, «chương trình chạy không lỗi» chưa đủ chứng minh kết luận đúng. Tính đúng đắn đòi hỏi **đúng byte, đúng cấu trúc, đúng ý nghĩa và đúng quy tắc trong ngữ cảnh**.

### 7.3. Cơ sở dữ liệu lưu giá trị, nhưng ý nghĩa nằm trong thiết kế

Trong cơ sở dữ liệu, đặt tên cột `latency_ms` đã tốt hơn `value` vì gợi rõ đại lượng và đơn vị. Tuy nhiên, **tên cột không thay thế được tài liệu định nghĩa phép đo**, ràng buộc kiểu/miền giá trị và chính sách truy cập.

Khi thêm chỉ số tổng hợp, tránh dùng một trường `avg` mơ hồ. Một trường như `average_latency_ms_5m` giúp người đọc nhận ra đơn vị và cửa sổ thời gian; vẫn cần mô tả cách tính, nguồn và điều kiện chọn mẫu.

Nếu bảng được lưu để đối chiếu về sau, cần chú ý **phiên bản quy tắc**: một sự kiện 350 ms ở thời điểm trước có thể được xếp «chậm» theo ngưỡng 300 ms ngày hôm đó, dù ngưỡng hiện tại đã đổi sang 500 ms. Truy vết kết luận cần biết ngưỡng đã áp dụng khi đánh giá.

## 8. Thông tin không đồng nhất với lượng bit hay độ dài dữ liệu

Trong **lý thuyết thông tin**, các khái niệm như entropy tập trung vào mức độ bất định của nguồn dữ liệu và khả năng mã hóa/truyền tải. Chúng **không tự đo ý nghĩa nghiệp vụ** của một thông điệp.

Ví dụ, một bit duy nhất `0` hoặc `1` có thể biểu thị trạng thái «mở/đóng» của một công tắc; trong bối cảnh hệ thống an toàn, giá trị đó có thể có hậu quả rất lớn. Một tệp log hàng triệu byte có thể ít hữu ích nếu thiếu thời điểm, thiếu định nghĩa trường hoặc chứa dữ liệu sai.

Do đó:

- **Kích thước biểu diễn** cho biết lượng tài nguyên lưu/truyền cần dùng.
- **Tính thông tin theo xác suất** liên quan đến mức độ bất định và quy luật phát sinh ký hiệu.
- **Ý nghĩa và giá trị sử dụng** phụ thuộc quy ước, miền bài toán, độ tin cậy và mục tiêu.

Không nên suy ra «nhiều byte hơn» đồng nghĩa «hiểu đúng hơn» hoặc «ra quyết định tốt hơn».

## 9. Các nhầm lẫn thường gặp

| Nhầm lẫn | Tại sao không chính xác | Cách xử lý |
| --- | --- | --- |
| «Có số là đã có thông tin đầy đủ» | Số thiếu đơn vị, đối tượng hoặc phạm vi | Kèm schema, đơn vị và nguồn |
| «JSON hợp lệ thì dữ liệu đúng» | JSON chỉ xác nhận cú pháp, không xác nhận ngữ nghĩa hay thực tế | Kiểm tra kiểu, miền và quy tắc |
| «HTTP 200 nghĩa là nghiệp vụ luôn thành công» | Mã 2xx mô tả kết quả HTTP; hợp đồng nghiệp vụ cần đánh giá riêng | Kiểm tra cả nội dung, quy tắc và kết quả chức năng |
| «Không có giá trị nghĩa là bằng 0» | Vắng mặt có thể là chưa đo hoặc lỗi thu thập | Phân biệt thiếu, `null`, 0 và không áp dụng |
| «Cùng tên cột thì cùng ý nghĩa» | Các hệ thống có thể đo ở vị trí, đơn vị và thời điểm khác nhau | Thống nhất định nghĩa dữ liệu |
| «Một bản ghi chậm chứng minh toàn hệ thống chậm» | Một mẫu không đại diện cho toàn bộ phân bố | Xác định cửa sổ đo, số lượng mẫu và chỉ số tổng hợp |
| «Kết quả đúng hôm nay luôn đúng ngày mai» | Ngưỡng, cấu hình và trạng thái có thể thay đổi | Lưu thời điểm, phiên bản chính sách và giả định |

## 10. Bài tập tự luyện có gợi ý

### Bài 1 — Một giá trị, bốn lớp

Một hệ thống điểm danh ghi `{"student_id":"S12","status":1}`. Hãy chỉ ra **dữ liệu**, **thông tin**, **ý nghĩa** và **ngữ cảnh** cần có để biết học viên S12 có mặt hay vắng mặt.

**Gợi ý:** chưa thể kết luận chắc chắn nếu thiếu bảng mã của `status`. Cần biết 1 có nghĩa «có mặt», «vắng mặt» hay «chưa xác nhận»; sự kiện thuộc buổi học nào và thời điểm nào.

### Bài 2 — Hai cách hiểu của cùng một chuỗi

Hệ thống A gửi `"1,234"` và hệ thống B nhận dữ liệu dưới dạng giá trị số. Hãy mô tả ít nhất hai cách phân tích chuỗi, lỗi có thể xảy ra và cách thiết kế hợp đồng dữ liệu để tránh lỗi.

**Gợi ý:** thống nhất ký hiệu ngăn cách phần nghìn và phần thập phân. Khi trao đổi giữa các hệ thống, có thể dùng số JSON hợp lệ với dấu thập phân dấu chấm và không dùng dấu phân nhóm, đồng thời ghi rõ đơn vị nếu là tiền hoặc đại lượng đo.

### Bài 3 — Đủ dữ liệu để so sánh chưa?

Hai dịch vụ báo độ trễ `350` và `0.2`. Có thể kết luận dịch vụ nào nhanh hơn không? Nếu biết giá trị thứ nhất là 350 ms, thứ hai là 0.2 giây thì sao?

**Gợi ý:** sau khi chuẩn hóa, `0.2` giây bằng **200 ms**, nhỏ hơn 350 ms. Tuy nhiên, muốn kết luận «dịch vụ B nhanh hơn nói chung» còn phải biết hai số được đo cùng cách, cùng phạm vi và có đại diện cho nhiều lượt gọi hay không.

### Bài 4 — Phát hiện suy luận vượt phạm vi

Một báo cáo viết: «Hôm nay có một yêu cầu HTTP 500, vậy toàn bộ hệ thống đã ngừng hoạt động». Phát biểu này sai ở chỗ nào? Hãy viết lại kết luận phù hợp với bằng chứng.

**Gợi ý:** có thể xác nhận **một yêu cầu** nhận phản hồi HTTP 500, biểu thị lỗi phía máy chủ trong trường hợp đó. Muốn kết luận ngừng hoạt động toàn bộ, cần thêm số liệu về phạm vi, thời gian, tỷ lệ lỗi và khả năng truy cập dịch vụ.

### Bài 5 — Thay đổi ngưỡng nhưng giữ nguyên dữ liệu

Dựa trên sự kiện ở phần 5, đánh giá với ba ngưỡng **200 ms, 350 ms và 500 ms**. Chỉ ra kết quả `vuot_nguong_do_tre` theo quy tắc `latency_ms > nguong_ms`.

**Đáp án đối chiếu:** với 350 ms quan sát được, kết quả lần lượt là **True, False, False**. Trường hợp **bằng ngưỡng** không vượt, vì toán tử được đặc tả là `>` chứ không phải `>=`.

### Bài 6 — Thiết kế lược đồ cho tồn kho

Một hệ thống cần cho biết «sản phẩm X còn hàng không?». Đề xuất những trường tối thiểu và giải thích vì sao `so_luong = 0` khác với `so_luong = null`. Sau đó bổ sung yêu cầu «hàng đã được đặt giữ chỗ thì không được bán» và chỉ ra ngữ cảnh mới cần đưa vào.

**Gợi ý:** ít nhất cần mã sản phẩm, số lượng khả dụng và thời điểm phản ánh tồn kho. Khi có giữ chỗ, có thể cần số lượng đã giữ, trạng thái đặt giữ và quy tắc cập nhật đồng thời; tổng lượng trong kho chưa đủ để suy ra lượng có thể bán.

## 11. Bảng kiểm khi thiết kế dữ liệu và diễn giải kết quả

Trước khi viết thuật toán hoặc kết luận từ một nguồn dữ liệu, hãy tự hỏi:

1. **Biểu diễn:** đây là byte, chuỗi, số hay mã định danh? Quy ước mã hóa là gì?
2. **Cấu trúc:** tên trường, kiểu, quan hệ và miền giá trị đã được định nghĩa chưa?
3. **Ngữ nghĩa:** giá trị diễn tả đại lượng hoặc trạng thái nào, theo đơn vị và bảng mã nào?
4. **Ngữ cảnh:** ai ghi nhận, đo vào thời điểm nào, bằng cách nào, trong phạm vi nào?
5. **Chất lượng:** dữ liệu có thiếu, sai, cũ, thiên lệch hoặc không đại diện không?
6. **Quy tắc diễn giải:** thuật toán, ngưỡng, chính sách và phiên bản nào đang được áp dụng?
7. **Giới hạn kết luận:** thông tin cho phép khẳng định điều gì và chưa đủ để khẳng định điều gì?
8. **Khả năng kiểm chứng:** có thể lần từ một kết luận về bản ghi gốc và quy tắc đã sử dụng không?

**Ghi nhớ:** dữ liệu là biểu diễn của giá trị hoặc sự kiện; thông tin là điều có thể biết được từ dữ liệu khi đặt vào cấu trúc và phép xử lý; ý nghĩa cho biết các giá trị và kết quả được hiểu ra sao; còn ngữ cảnh xác định cách hiểu nào phù hợp và giới hạn kết luận. Trong khoa học máy tính, một kết quả đáng tin cần **đúng cách biểu diễn, đúng ngữ nghĩa, đủ ngữ cảnh và đúng quy tắc xử lý**.
