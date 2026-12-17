# Chuẩn hóa kiểu dữ liệu, đơn vị đo và quy tắc xử lý giá trị lỗi

## Mục tiêu học tập

Trong chương **Tiền xử lý dữ liệu** của module **AI_MACHINE_LEARNING**, trước khi xây dựng đặc trưng và huấn luyện mô hình, cần bảo đảm dữ liệu có **kiểu, đơn vị và ý nghĩa nhất quán**. Một cột trông giống số có thể thực ra là mã định danh; một giá trị có thể hợp lệ về cú pháp nhưng sai đơn vị; một ô trống có thể khác hoàn toàn với giá trị 0 hoặc một mã lỗi.

Sau bài học, bạn có thể:

1. Phân biệt **kiểu lưu trữ** (storage type) với **kiểu ngữ nghĩa** (semantic type) và chọn kiểu phù hợp cho số đo, định danh, danh mục, boolean và thời gian.
2. Phân tích định dạng số theo **locale**, dấu thập phân, dấu phân tách hàng nghìn, mã hóa và giá trị thiếu trước khi chuyển kiểu.
3. Chuẩn hóa các đại lượng về **đơn vị chuẩn có khai báo**, phân biệt chuyển đổi đơn vị vật lý với chuyển đổi tiền tệ.
4. Phân loại giá trị thành **hợp lệ, thiếu, sai định dạng, ngoài miền, sentinel hoặc ngoại lệ cần rà soát**; không tự động xóa mọi giá trị cực đoan.
5. Xây dựng quy tắc kiểm tra miền giá trị, tính nhất quán giữa cột và thời điểm sẵn có của dữ liệu.
6. Tạo pipeline tiền xử lý có thể tái lập, giữ dữ liệu gốc, ghi cờ chất lượng và tránh rò rỉ thông tin giữa train/validation/test.
7. Kiểm thử quy tắc chuyển đổi và báo cáo rõ số bản ghi bị chuyển đổi, thiếu, loại trừ hoặc cần kiểm tra thủ công.

Bài học tập trung vào bước chuẩn hóa trước khi xây dựng đặc trưng và so sánh các mô hình học máy cổ điển. **Mô hình chỉ có thể học từ ý nghĩa mà dữ liệu đã được mã hóa**: nếu đơn vị, kiểu hoặc quy tắc lỗi sai, thuật toán có thể chạy thành công nhưng kết quả vẫn sai.

## 1. Vì sao cần chuẩn hóa trước khi huấn luyện?

Giả sử một tập dữ liệu giao dịch có các cột:

| Cột | Giá trị quan sát | Câu hỏi cần làm rõ |
| --- | --- | --- |
| `customer_id` | `001245` | Đây là mã định danh hay một đại lượng số? Có cần giữ số 0 đầu không? |
| `amount` | `1.250,50` | Dấu chấm là phân tách hàng nghìn hay dấu thập phân? Đơn vị là VND hay USD? |
| `height` | `170` | Đơn vị cm hay m? |
| `temperature` | `98.6` | Độ C hay độ F? |
| `event_time` | `03/04/2025 08:30` | Ngày 3 tháng 4 hay ngày 4 tháng 3? Múi giờ nào? |
| `is_active` | `Y`, `N`, `unknown` | Các mã này có ý nghĩa gì? |
| `duration` | `-1` | Thời lượng âm hay mã biểu thị thiếu dữ liệu? |

Nếu chuyển mọi cột sang `float` ngay khi đọc:

- Mã `001245` có thể thành `1245.0`, làm mất số 0 đầu.
- Chuỗi `1.250,50` có thể bị đọc sai hoặc thành giá trị thiếu.
- Chiều cao `170 cm` và `1.70 m` có thể bị coi là hai mức rất khác nhau.
- Thời gian có thể bị đảo ngày/tháng.
- `-1` có thể là mã thiếu chứ không phải thời lượng âm.
- `Y`/`N` có thể bị mã hóa không nhất quán với `True`/`False`.

**Chuẩn hóa không đơn giản là ép kiểu.** Nó là quá trình đưa dữ liệu về một hợp đồng thống nhất gồm kiểu, đơn vị, miền giá trị, quy tắc thiếu và cách biểu diễn.

### 1.1. Kiểu lưu trữ và kiểu ngữ nghĩa

| Kiểu ngữ nghĩa | Ví dụ | Kiểu lưu trữ thường dùng | Lưu ý |
| --- | --- | --- | --- |
| Định danh | Mã khách hàng, mã bưu chính, mã sản phẩm | String | Không thực hiện cộng, trừ hoặc lấy trung bình mã. |
| Số đếm | Số lần giao dịch, số sản phẩm | Integer | Cần xác định có thể thiếu hay không. |
| Đại lượng liên tục | Khối lượng, nhiệt độ, thời gian | Float/Decimal | Phải kèm đơn vị và độ chính xác phù hợp. |
| Tiền tệ | Số tiền thanh toán | Decimal hoặc integer theo đơn vị nhỏ nhất | Tránh sai số nhị phân không cần thiết khi tính tiền. |
| Danh mục | Kênh, loại sản phẩm, khu vực | String/category | Mã hóa theo từ điển giá trị đã xác nhận. |
| Boolean | Đang hoạt động hay không | Boolean nullable | Phân biệt `False` với chưa biết. |
| Thời gian | Thời điểm sự kiện, ngày giao dịch | Datetime có múi giờ | Phân biệt ngày lịch với thời điểm tuyệt đối. |
| Thứ tự | Mức ưu tiên thấp/vừa/cao | Ordered category hoặc số thứ tự có định nghĩa | Không phải danh mục nào cũng có khoảng cách số học. |

Một trường có thể lưu bằng số nguyên nhưng vẫn là **danh mục**. Ví dụ `1 = miền Bắc`, `2 = miền Trung`, `3 = miền Nam` không có nghĩa miền Bắc «gần» miền Trung hơn miền Nam. Ngược lại, một trường lưu bằng chuỗi như `"170"` có thể là số đo chiều cao nếu đơn vị và quy tắc được xác nhận.

### 1.2. Xây dựng hợp đồng dữ liệu chuẩn

Trước khi chuyển đổi, định nghĩa schema cho từng trường:

| Tên chuẩn | Kiểu ngữ nghĩa | Kiểu chuẩn | Đơn vị/miền | Quy tắc thiếu |
| --- | --- | --- | --- | --- |
| `customer_id` | Định danh | String | Không rỗng, giữ số 0 đầu | Thiếu thì cách ly hoặc xử lý theo nghiệp vụ |
| `amount_vnd` | Tiền tệ | Decimal | VND, không tự đổi tiền tệ | Null nếu nguồn thiếu; ghi cờ |
| `height_m` | Đại lượng liên tục | Decimal/Float | Mét, lớn hơn 0 trong miền ứng dụng | Null và cờ nếu không hợp lệ |
| `temperature_c` | Đại lượng liên tục | Float | Độ C | Chuyển từ đơn vị nguồn có khai báo |
| `event_time_utc` | Thời điểm | Datetime UTC | Múi giờ UTC | Null và cờ lỗi nếu không parse được |
| `is_active` | Boolean | Boolean nullable | True/False/Unknown | Giữ trạng thái chưa biết |

Schema nên được thống nhất giữa người phụ trách dữ liệu, chuyên gia nghiệp vụ và người xây dựng mô hình. Đừng suy ra đơn vị hoặc ý nghĩa từ tên cột đơn lẻ.

## 2. Đọc đúng định dạng số và kiểu dữ liệu

### 2.1. Locale quyết định cách hiểu dấu chấm và dấu phẩy

Hai cách viết sau có thể biểu diễn cùng một số:

- Theo quy ước thường gặp ở Việt Nam: `1.234,56` nghĩa là một nghìn hai trăm ba mươi tư phẩy năm sáu.
- Theo quy ước thường gặp ở Hoa Kỳ: `1,234.56` có cùng giá trị.

Nhưng nếu parser dùng quy tắc Việt Nam để đọc chuỗi Hoa Kỳ, hoặc ngược lại, kết quả có thể sai mà không phát sinh lỗi.

Ví dụ với quy tắc Việt Nam đã được xác nhận:

\[
\texttt{"1.234,56"}\longrightarrow 1234{,}56.
\]

Với quy tắc Hoa Kỳ:

\[
\texttt{"1,234.56"}\longrightarrow 1234.56.
\]

**Không xóa toàn bộ dấu phẩy và dấu chấm theo cảm tính.** Trước khi parse, cần biết nguồn dùng locale nào, có dùng dấu cách hoặc dấu nháy để nhóm hàng nghìn không, có ký hiệu tiền tệ hay phần trăm trong chuỗi không.

Chuỗi `1.234` đặc biệt dễ mơ hồ: theo một quy ước có thể là 1234, theo quy ước khác là 1.234. Nếu metadata nguồn không nói rõ, phải giữ trạng thái chưa xác định và yêu cầu xác minh.

### 2.2. Kiểu số nguyên, số thực và số tiền

- **Integer:** dùng cho số đếm hoặc giá trị nguyên có ý nghĩa. Nếu có giá trị thiếu, kiểu nullable integer như `Int64` trong pandas tránh phải chuyển cả cột thành float.
- **Float:** phù hợp với nhiều phép đo và mô hình số học; số thực máy tính có sai số biểu diễn hữu hạn.
- **Decimal:** hữu ích cho tiền và phép tính thập phân cần quy tắc làm tròn rõ ràng. Phải xác định độ chính xác và thời điểm làm tròn.
- **Integer theo đơn vị nhỏ nhất:** có thể lưu tiền VND bằng đồng hoặc một loại tiền khác bằng đơn vị nhỏ nhất theo quy ước. Cần ghi rõ đơn vị và không trộn các đồng tiền.

Ví dụ, nếu số tiền là VND và nguồn có hai chữ số thập phân, không nên tự làm tròn hoặc cắt phần lẻ trước khi biết quy tắc nghiệp vụ. Nếu hệ thống thanh toán chỉ chấp nhận đồng nguyên, quy tắc làm tròn cần được ghi rõ.

### 2.3. Định danh phải được giữ như chuỗi

Mã khách hàng `000123`, số điện thoại, mã bưu chính và mã sản phẩm thường là **định danh**, không phải số đo.

Khi đọc CSV bằng pandas, có thể khai báo rõ:

```python
import pandas as pd

df = pd.read_csv(
    "records.csv",
    dtype={
        "customer_id": "string",
        "postal_code": "string",
        "product_code": "string",
    },
    keep_default_na=False,
)
```

`keep_default_na=False` giữ nguyên các token có thể bị pandas tự hiểu là missing; đổi lại, nhóm phải tự định nghĩa rõ những chuỗi nào biểu thị thiếu. Cách này hữu ích khi một mã hợp lệ tình cờ giống token mặc định như `"NA"`.

Không nên đọc mã thành số rồi cố khôi phục số 0 đầu bằng cách thêm độ dài giả định, trừ khi có quy tắc độ dài mã chính thức.

## 3. Parse giá trị số theo quy tắc đã khai báo

### 3.1. Phân biệt missing và invalid

Khi chuyển một cột số, ít nhất cần ba trạng thái:

- **Valid:** parse thành công và giá trị phù hợp kiểu số.
- **Missing:** nguồn không cung cấp giá trị, hoặc dùng một token thiếu đã được xác nhận.
- **Invalid:** có dữ liệu nhưng không thể diễn giải theo định dạng đã khai báo.

Ví dụ:

| Giá trị nguồn | Trạng thái | Giá trị chuẩn |
| --- | --- | ---: |
| `1.234,56` | Valid theo locale Việt Nam | 1234,56 |
| `0` | Valid nếu miền nghiệp vụ cho phép | 0 |
| Chuỗi rỗng | Missing nếu hợp đồng quy định | Null |
| `N/A` | Missing nếu được khai báo là token thiếu | Null |
| `mười hai` | Invalid trong trường số | Null + cờ lỗi |
| `Infinity` | Invalid nếu yêu cầu số hữu hạn | Null + cờ lỗi |
| `-999` | Chưa kết luận; có thể là sentinel hoặc số thật | Cần quy tắc nguồn |

**Không gom invalid và missing thành một trạng thái duy nhất.** Missing có thể là một phần tự nhiên của dữ liệu; invalid có thể cho thấy lỗi export, locale, schema hoặc nhập liệu cần được điều tra.

### 3.2. Ví dụ parser cho nguồn dùng định dạng Việt Nam

Đoạn mã sau cố ý nhận **một quy ước cụ thể**: dấu chấm phân tách hàng nghìn, dấu phẩy là dấu thập phân. Nó không phải parser tự nhận diện mọi locale.

```python
from decimal import Decimal, InvalidOperation
import pandas as pd

MISSING_TOKENS = {"", "na", "n/a", "null", "none", "không rõ"}


def parse_vietnamese_decimal(value):
    if value is None or pd.isna(value):
        return None, "missing"

    if isinstance(value, bool):
        return None, "invalid"

    if isinstance(value, (int, float, Decimal)):
        text = str(value)
    else:
        text = str(value).strip()
        if text.casefold() in MISSING_TOKENS:
            return None, "missing"

        # Quy uoc nguon: "." la tach hang nghin,
        # "," la dau thap phan.
        text = text.replace(".", "").replace(",", ".")

    try:
        number = Decimal(text)
    except InvalidOperation:
        return None, "invalid"

    if not number.is_finite():
        return None, "invalid"

    return number, "valid"


raw = pd.Series(
    ["1.234,56", "0", "", "N/A", "mười hai", "-999"],
    dtype="string",
)

parsed = raw.map(parse_vietnamese_decimal)
amount = pd.Series(
    [item[0] for item in parsed],
    index=raw.index,
    dtype="object",
)
status = pd.Series(
    [item[1] for item in parsed],
    index=raw.index,
    dtype="string",
)

print(pd.DataFrame({
    "raw": raw,
    "amount": amount,
    "status": status,
}))
```

Trong ví dụ, `-999` được parse thành số hợp lệ về cú pháp. Nó chỉ được xác định là **sentinel** nếu tài liệu nguồn hoặc quy tắc nghiệp vụ xác nhận như vậy. Parser không nên tự biến một số âm thành missing chỉ vì «trông bất thường».

**Giới hạn:** Parser trên không chấp nhận chuỗi có ký hiệu tiền tệ, khoảng trắng làm phân tách hàng nghìn, dấu ngoặc biểu thị số âm hoặc định dạng trộn locale. Nếu nguồn có những dạng này, cần mở rộng grammar một cách tường minh và kiểm thử; không thêm phép replace tùy tiện.

### 3.3. Kiểm tra miền sau khi parse

Parse thành công chỉ chứng minh chuỗi có thể được chuyển thành số. Nó **không chứng minh giá trị hợp lý**.

Ví dụ, `height_cm = 170000` có thể parse hoàn toàn hợp lệ nhưng có thể do nguồn gửi đơn vị micromet hoặc lỗi nhập. Quy tắc miền cần dựa trên ngữ cảnh:

| Trường | Kiểm tra ví dụ | Cần thận trọng |
| --- | --- | --- |
| Số lượng | Số nguyên không âm | Hàng trả lại hoặc điều chỉnh kho có thể dùng số âm theo nghiệp vụ. |
| Tuổi | Nằm trong miền được xác định cho quần thể | Tuổi rất cao có thể hiếm nhưng vẫn có thật. |
| Chiều cao | Miền hợp lý theo đơn vị và nhóm đo | Không dùng một miền chung cho mọi đối tượng. |
| Nhiệt độ | Miền thiết bị/quy trình cho phép | Nhiệt độ âm có thể hoàn toàn hợp lệ. |
| Thời lượng | Không âm nếu đo thời lượng đã trôi qua | `-1` có thể là mã lỗi; phải xác minh. |
| Số tiền | Miền và quy tắc hoàn tiền/ghi có | Giao dịch âm có thể là hoàn tiền thật. |

Nên tạo **cờ kiểm tra** như `height_out_of_range`, `negative_duration` thay vì lập tức xóa hàng. Sau đó phân loại: sửa được theo nguồn, giữ lại với cảnh báo, cách ly để rà soát hoặc loại khỏi một phân tích có lý do.

## 4. Chuẩn hóa đơn vị đo

### 4.1. Nguyên tắc: một đại lượng, một đơn vị chuẩn

Hai số chỉ có thể so sánh trực tiếp nếu cùng đại lượng và cùng đơn vị (hoặc đã được quy đổi). Nếu một bản ghi chiều cao là 170 cm, bản ghi khác là 1,70 m, không thể tính trung bình trực tiếp trên các con số 170 và 1,70.

Hợp đồng dữ liệu nên quy định:

- Đại lượng vật lý (chiều dài, khối lượng, thời gian, nhiệt độ, tốc độ...).
- Đơn vị nguồn cho từng hệ thống hoặc từng phiên bản nguồn.
- Đơn vị chuẩn lưu trong dataset.
- Công thức chuyển đổi, hệ số và độ chính xác.
- Quy tắc làm tròn và cách xử lý giá trị ngoài miền.
- Cách lưu lại đơn vị gốc và lịch sử chuyển đổi.

### 4.2. Một số chuyển đổi cơ bản

| Đại lượng | Chuyển đổi | Ví dụ |
| --- | --- | --- |
| Chiều dài | $m=cm/100$ | $170\,cm=1{,}70\,m$ |
| Khối lượng | $kg=g/1000$ | $750\,g=0{,}75\,kg$ |
| Thời gian | $s=ms/1000$ | $2500\,ms=2{,}5\,s$ |
| Tốc độ | $m/s=(km/h)/3{,}6$ | $36\,km/h=10\,m/s$ |
| Nhiệt độ | $^\circ C=(^\circ F-32)\times5/9$ | $98{,}6^\circ F=37^\circ C$ |

Nhiệt độ cần chú ý vì chuyển đổi có **độ lệch** 32, không chỉ nhân hệ số. Công thức chuyển đổi phải đúng với thang đo.

Với các đơn vị cùng thứ nguyên, hệ số có thể áp dụng theo từng cột sau khi biết đơn vị nguồn. Với những đại lượng khác thứ nguyên, không có phép quy đổi hợp lệ chỉ bằng cách thay đơn vị.

### 4.3. Tiền tệ không phải phép đổi đơn vị vật lý

VND, USD, EUR là các **đơn vị tiền tệ khác nhau**, tỷ giá thay đổi theo thời gian và nguồn. Không thể đổi USD sang VND bằng một hệ số cố định mà không ghi:

- Nguồn tỷ giá và loại tỷ giá được dùng.
- Thời điểm áp dụng (ngày giao dịch, ngày ghi nhận hoặc thời điểm khác).
- Quy tắc xử lý ngày nghỉ, thiếu tỷ giá, giao dịch hoàn/hủy.
- Phí, thuế hoặc chênh lệch mua/bán có được tính không.
- Quy tắc làm tròn.

Nếu bài toán phân tích giao dịch theo giá trị danh nghĩa, có thể giữ số tiền gốc cùng mã tiền tệ. Nếu cần quy đổi, tạo **cột mới** như `amount_vnd_converted` và giữ `amount_original`, `currency_original`, `fx_rate`, `fx_rate_date`, `fx_source`. Không ghi đè giá trị gốc.

### 4.4. Không đoán đơn vị từ độ lớn đơn lẻ

Giả sử cột chiều dài có giá trị 1,7 và 170. Có thể nghĩ 1,7 là mét và 170 là centimet, nhưng cũng có thể một hàng bị nhập sai hoặc 170 là milimet. Không tự suy luận từng hàng theo ngưỡng nếu nguồn không có trường đơn vị hoặc quy tắc được xác nhận.

Nếu nguồn có nhiều đơn vị, hãy dùng **metadata đơn vị**:

| `height_raw` | `height_unit` | `height_m` sau chuẩn hóa |
| ---: | --- | ---: |
| 170 | cm | 1,70 |
| 1,72 | m | 1,72 |
| 1750 | mm | 1,75 |
| 165 | cm | 1,65 |

Mã chuyển đổi phải kiểm tra `height_unit` thuộc danh sách hỗ trợ. Đơn vị không biết phải gắn cờ hoặc cách ly, không được âm thầm coi là cm.

### 4.5. Ví dụ chuyển đổi theo metadata

```python
from decimal import Decimal

LENGTH_TO_METERS = {
    "m": Decimal("1"),
    "cm": Decimal("0.01"),
    "mm": Decimal("0.001"),
}


def length_to_meters(value, source_unit):
    unit = source_unit.strip().casefold()
    if unit not in LENGTH_TO_METERS:
        raise ValueError(f"Unsupported length unit: {source_unit}")
    return Decimal(str(value)) * LENGTH_TO_METERS[unit]


print(length_to_meters("170", "cm"))    # 1.70
print(length_to_meters("1.72", "m"))    # 1.72
print(length_to_meters("1750", "mm"))   # 1.750
```

Ở đây, phép chuyển đổi dựa vào **đơn vị được khai báo**, không dựa vào trị số. Trong hệ thống thật, cần kiểm tra `value` đã parse hợp lệ, hữu hạn và nằm trong miền cho phép trước khi gọi hàm.

## 5. Chuẩn hóa thời gian và múi giờ

### 5.1. Ngày lịch và thời điểm tuyệt đối khác nhau

- **Ngày lịch** (*date*): ví dụ ngày hóa đơn `2025-04-03`, không nhất thiết đại diện một thời điểm cụ thể.
- **Thời điểm** (*timestamp/instant*): ví dụ sự kiện xảy ra lúc `2025-04-03T08:30:00+07:00`.
- **Thời lượng** (*duration*): ví dụ 90 giây, không phải một thời điểm.

Không chuyển mọi trường ngày tháng thành một số epoch mà không giữ ý nghĩa. Cột `birth_date` thường là ngày lịch; cột `event_time` cần xác định thời điểm và múi giờ; cột `elapsed_seconds` là thời lượng.

### 5.2. Ngày/tháng mơ hồ

Chuỗi `03/04/2025` có thể là:

- Ngày 3 tháng 4 năm 2025 theo định dạng ngày/tháng/năm.
- Ngày 4 tháng 3 năm 2025 theo định dạng tháng/ngày/năm.

Nên khai báo `format` cụ thể khi parse, ví dụ `%d/%m/%Y`, thay vì để thư viện tự đoán. Nếu nguồn có nhiều định dạng, phân tách theo nguồn/phiên bản hoặc dùng quy tắc nhận diện có kiểm soát và ghi lại các trường hợp không xác định.

### 5.3. Chuyển timestamp địa phương sang UTC

Nếu nguồn ghi giờ địa phương tại Việt Nam và không có offset, cần biết múi giờ nguồn. Ví dụ:

```python
import pandas as pd

raw_time = pd.Series([
    "03/04/2025 08:30:00",
    "04/04/2025 09:15:00",
    "không rõ",
])

# Nguon da xac nhan format ngay/thang/nam va gio Viet Nam.
local_naive = pd.to_datetime(
    raw_time,
    format="%d/%m/%Y %H:%M:%S",
    errors="coerce",
)

event_time_utc = (
    local_naive
    .dt.tz_localize("Asia/Ho_Chi_Minh")
    .dt.tz_convert("UTC")
)
```

`errors="coerce"` chuyển giá trị parse lỗi thành `NaT`; cần tạo cờ để đếm và điều tra các hàng này. Mã trên giả định mọi timestamp không có offset đều thuộc `Asia/Ho_Chi_Minh`. Nếu nguồn đã chứa offset hoặc timezone, không được `tz_localize` lần nữa; cần parse theo nhánh dữ liệu có timezone và chuyển sang UTC bằng `tz_convert`.

Không tự gắn UTC cho một timestamp không có timezone nếu thực tế nó là giờ địa phương. Điều đó tạo ra sai lệch có hệ thống. Với nguồn có quy tắc daylight saving hoặc thời điểm mơ hồ, cần chính sách xử lý thời gian ambiguous/nonexistent rõ ràng.

### 5.4. Tạo đặc trưng thời gian sau khi chuẩn hóa

Khi thời điểm đã được xác định đúng, có thể tạo:

- Ngày trong tuần.
- Giờ trong ngày theo múi giờ nghiệp vụ.
- Tháng/quý.
- Khoảng thời gian giữa hai sự kiện.
- Cờ ngày nghỉ nếu có lịch chuẩn và phiên bản lịch.

Nếu quyết định nghiệp vụ theo giờ địa phương, hãy chuyển từ UTC sang múi giờ đó **trước khi** lấy giờ/ngày trong tuần. Một sự kiện lúc 17:30 UTC có thể thuộc ngày kế tiếp tại múi giờ khác.

## 6. Danh mục, boolean và giá trị chưa biết

### 6.1. Chuẩn hóa chuỗi danh mục

Các giá trị `"Web"`, `"web "`, `"WEBSITE"` có thể cùng chỉ một kênh, nhưng chỉ khi từ điển nghiệp vụ xác nhận. Có thể chuẩn hóa khoảng trắng và chữ hoa/thường, sau đó ánh xạ alias:

```python
import pandas as pd

channel = pd.Series(
    ["Web", " web ", "WEBSITE", "Phone", "unknown", ""],
    dtype="string",
)

normalized = channel.str.strip().str.casefold()
normalized = normalized.replace({"": pd.NA, "unknown": pd.NA})

aliases = {
    "web": "web",
    "website": "web",
    "phone": "phone",
}

canonical = normalized.map(aliases).astype("category")
unknown_code = normalized.notna() & canonical.isna()

print(canonical)
print("Unmapped values:", int(unknown_code.sum()))
```

Ở ví dụ, `unknown` được coi là token chưa biết theo quy tắc minh họa. Trong hệ thống thực, có thể cần phân biệt **missing**, **unknown có chủ đích** và **giá trị danh mục mới chưa được ánh xạ**. Không gom chúng vào một nhãn nếu chúng có ý nghĩa khác nhau.

### 6.2. Boolean ba trạng thái

Các trường bật/tắt thường có hơn hai dạng biểu diễn:

- `Y`, `Yes`, `1`, `true`.
- `N`, `No`, `0`, `false`.
- `Unknown`, `N/A`, rỗng.

Nếu chuyển `Unknown` thành `False`, mô hình sẽ học rằng «không biết» đồng nghĩa «không». Có thể dùng boolean nullable, trong đó `True`, `False` và `NA` được phân biệt.

Ví dụ quy tắc:

| Giá trị nguồn | Giá trị chuẩn |
| --- | --- |
| `Y`, `yes`, `true`, `1` | `True` |
| `N`, `no`, `false`, `0` | `False` |
| `unknown`, rỗng | `NA` hoặc mã Unknown theo hợp đồng |
| `maybe`, `?` | Invalid/unmapped, cần rà soát |

Quy tắc phải được công bố theo nguồn. Không dùng `astype(bool)` trực tiếp cho chuỗi: trong Python, chuỗi không rỗng như `"False"` vẫn được coi là truthy.

### 6.3. Danh mục thứ bậc và danh mục không thứ bậc

- Mức ưu tiên `low < medium < high` có thứ tự đã xác nhận; có thể mã hóa theo thứ tự đó nếu mô hình cần.
- Khu vực, màu sắc, loại sản phẩm không có thứ tự tự nhiên; không gán số 1, 2, 3 rồi coi khoảng cách giữa chúng có ý nghĩa.
- Mã danh mục mới xuất hiện sau khi triển khai phải có chính sách `unknown`/fallback, đồng thời được ghi nhận để cập nhật từ điển.

## 7. Giá trị lỗi, sentinel và ngoại lệ

### 7.1. Phân loại trước khi sửa

Một giá trị bất thường có thể thuộc nhiều nhóm:

| Nhóm | Ví dụ | Xử lý gợi ý |
| --- | --- | --- |
| Missing thật | Ô trống, token thiếu đã thống nhất | Giữ NA và ghi tỷ lệ thiếu. |
| Parse error | `"mười hai"` trong cột số | Giữ raw, tạo cờ invalid, điều tra nguồn. |
| Sentinel | `-1`, `9999`, `1900-01-01` theo quy ước cũ | Chỉ chuyển thành missing nếu tài liệu nguồn xác nhận. |
| Ngoài miền logic | Số lượng âm trong hệ không cho phép âm | Gắn cờ; xác minh có phải hoàn/hủy/điều chỉnh không. |
| Mâu thuẫn giữa cột | `end_time < start_time` | Kiểm tra múi giờ, thứ tự sự kiện và nguồn. |
| Outlier thống kê | Giá trị rất xa phần lớn quan sát | Rà soát, không tự động xóa. |
| Giá trị hiếm hợp lệ | Giao dịch lớn, sự kiện hiếm | Có thể giữ; đánh giá tác động riêng. |

Một giá trị có thể **vừa hợp lệ về kiểu vừa sai về ngữ nghĩa**. Ví dụ `9999` là số nguyên hợp lệ, nhưng có thể là mã biểu thị thiếu trong một hệ thống cũ. Ngược lại, giá trị rất lớn có thể là sự kiện thật, không được loại chỉ vì hiếm.

### 7.2. Sentinel cần được xác nhận theo nguồn

Không có quy tắc phổ quát rằng `-1`, `0`, `999` hoặc `1900-01-01` luôn là giá trị thiếu:

- `0` có thể là số lần lỗi bằng không, giá trị tồn kho bằng không hoặc nhiệt độ hợp lệ.
- `-1` có thể là hoàn tiền, độ lệch so với baseline hoặc mã lỗi.
- `999` có thể là giá trị đo thật hoặc sentinel.
- `1900-01-01` có thể là ngày lịch sử hợp lệ hoặc mặc định do hệ thống cũ.

Data dictionary hoặc tài liệu nguồn phải chỉ rõ sentinel. Nếu chưa biết, giữ giá trị gốc và tạo cờ `needs_review`, không tự thay.

### 7.3. Outlier không đồng nghĩa dữ liệu lỗi

Một số cách phát hiện ngoại lệ thống kê:

- Quy tắc IQR: ngoài $[Q_1-1.5\,IQR,\ Q_3+1.5\,IQR]$.
- Z-score lớn về trị tuyệt đối so với phân phối giả định.
- So với giới hạn kỹ thuật/kinh doanh.
- Phát hiện đa biến khi tổ hợp nhiều trường bất thường.

IQR hoặc z-score chỉ báo **độ khác biệt so với mẫu**, không chứng minh bản ghi sai. Ví dụ doanh thu rất lớn có thể là giao dịch doanh nghiệp hợp lệ. Cần phân biệt:

1. Lỗi đo/nhập liệu có thể sửa từ nguồn.
2. Giá trị ngoài miền được phép theo nghiệp vụ.
3. Giá trị hiếm nhưng hợp lệ.
4. Quan sát có ảnh hưởng lớn cần kiểm tra độ nhạy mô hình.

Nếu winsorize, clip hoặc loại ngoại lệ, phải ghi ngưỡng, lý do, phạm vi fit và ảnh hưởng lên nhóm. Không dùng test set để chọn ngưỡng sau khi xem kết quả.

## 8. Quy tắc kiểm tra chất lượng và tính nhất quán

### 8.1. Kiểm tra đơn cột

Ví dụ:

- `quantity` là số nguyên không âm.
- `amount_vnd` là Decimal hữu hạn.
- `event_time_utc` là timestamp hợp lệ.
- `customer_id` không rỗng và giữ đúng định dạng.
- `is_active` thuộc {True, False, NA}.

### 8.2. Kiểm tra liên cột

Ví dụ:

- `start_time <= end_time`.
- `subtotal + tax - discount` khớp tổng tiền trong dung sai đã quy định.
- `currency` phải tương thích với nguồn giao dịch.
- `resolved_at >= created_at` nếu quy trình không cho phép sửa thời điểm.
- Nếu `unit = cm`, giá trị chuyển đổi phải khớp `height_m` trong dung sai.

Dung sai số học cần dựa trên độ chính xác lưu trữ và nghiệp vụ. Không dùng so sánh float bằng tuyệt đối khi phép tính có sai số làm tròn; có thể dùng `math.isclose` với `rel_tol`/`abs_tol` phù hợp.

### 8.3. Kiểm tra theo thời gian và nguồn

Một quy tắc hợp lệ ở một hệ thống có thể không đúng ở hệ thống khác. Cần phân tầng thống kê:

- Tỷ lệ parse error theo nguồn và phiên bản export.
- Tỷ lệ thiếu theo tháng, trung tâm, kênh.
- Phân bố đơn vị trước và sau chuẩn hóa.
- Số giá trị danh mục mới hoặc không ánh xạ.
- Số timestamp không parse được hoặc có timezone không rõ.
- Số sentinel/outlier theo nhóm.
- Số hàng bị loại và lý do loại.

Tỷ lệ lỗi toàn tập có thể thấp nhưng che giấu một nguồn bị hỏng gần như hoàn toàn. Do đó cần có **mẫu số theo nhóm** và ngưỡng cảnh báo được xác định theo mục đích.

### 8.4. Data quality report tối thiểu

| Chỉ số | Định nghĩa | Ví dụ báo cáo |
| --- | --- | --- |
| Parse success rate | Số giá trị parse thành công / số giá trị không thiếu được gửi parse | 99,2% |
| Missing rate | Số giá trị thiếu / tổng số bản ghi thuộc phạm vi | 3,1% |
| Invalid rate | Số giá trị sai định dạng/miền / tổng số giá trị cần kiểm tra | 0,4% |
| Unknown category rate | Số giá trị không ánh xạ / số giá trị danh mục không thiếu | 0,8% |
| Unit coverage | Số bản ghi có đơn vị xác định / số bản ghi cần đơn vị | 97,5% |
| Duplicate rate | Số bản ghi trùng theo khóa đã định nghĩa / tổng bản ghi | 0,2% |
| Cross-field violation rate | Số bản ghi vi phạm logic liên cột / tổng bản ghi được kiểm tra | 0,1% |

Các tỷ lệ trong bảng chỉ là **số minh họa cách trình bày**, không phải ngưỡng chất lượng mặc định. Với một trường an toàn quan trọng, ngay cả 0,1% sai cũng có thể không chấp nhận được; với trường phụ ít ảnh hưởng, ngưỡng có thể khác.

## 9. Thứ tự tiền xử lý và tránh rò rỉ dữ liệu

### 9.1. Phân biệt quy tắc xác định trước với tham số học từ dữ liệu

Một số chuyển đổi dựa trên **hợp đồng nguồn cố định**:

- `cm` sang `m` theo hệ số 100.
- Parse ngày theo format đã khai báo.
- Mã `Y` thành `True` theo từ điển nguồn đã xác nhận.

Những quy tắc này có thể áp dụng nhất quán cho các tập sau khi schema đã được xác định. Nhưng một số bước **học tham số từ dữ liệu**:

- Điền thiếu bằng median/mean/mode.
- Chuẩn hóa z-score bằng trung bình và độ lệch chuẩn.
- Chọn ngưỡng outlier từ phân phối.
- Chọn danh mục dựa trên những giá trị xuất hiện.
- Chọn đặc trưng dựa trên tương quan hoặc nhãn.

Những bước học tham số phải được **fit chỉ trên train** trong mỗi lần chia/cross-validation, rồi dùng tham số đó transform validation/test. Nếu tính median trên toàn bộ dữ liệu trước khi chia, thông tin từ test đã ảnh hưởng đến pipeline.

### 9.2. Pipeline khuyến nghị

```mermaid
flowchart TD
    A["Dữ liệu thô + schema/đơn vị nguồn"] --> B["Giữ bản gốc, kiểm tra cấu trúc"]
    B --> C["Parse theo locale, kiểu và timezone đã khai báo"]
    C --> D["Chuẩn hóa đơn vị, mã danh mục và sentinel đã xác nhận"]
    D --> E["Gắn cờ missing / invalid / out-of-domain"]
    E --> F["Tách train / validation / test đúng mục tiêu"]
    F --> G["Fit imputer / scaler / encoder trên train"]
    G --> H["Transform validation và test bằng tham số train"]
    H --> I["Kiểm tra chất lượng, leakage và đánh giá mô hình"]
    I --> J["Lưu schema, quy tắc, version và data quality report"]
```

Nếu bước parse và chuẩn hóa phụ thuộc vào **thông tin chỉ được suy ra từ toàn bộ dataset**, cần xem lại: liệu đó là metadata nguồn cố định hay một tham số được học? Ví dụ, tự phát hiện một cột có thể là cm hay m bằng cách xem phân phối toàn bộ dữ liệu là một dạng suy luận không chắc chắn; phải xác nhận nguồn và lưu quyết định trước khi đánh giá.

### 9.3. Không sửa dữ liệu gốc tại chỗ

Nên giữ:

- Giá trị raw hoặc snapshot bất biến.
- Giá trị chuẩn hóa.
- Đơn vị nguồn và đơn vị đích.
- Trạng thái parse/chất lượng.
- Quy tắc hoặc phiên bản code chuyển đổi.

Ví dụ `height_raw = "170"` và `height_unit = "cm"` được giữ, đồng thời tạo `height_m = 1.70`. Khi phát hiện nguồn thực ra gửi mm, nhóm có thể sửa quy tắc và tái tạo giá trị chuẩn từ raw thay vì phải đoán xem số 1.70 cũ được tạo ra thế nào.

## 10. Ví dụ pipeline pandas: parse, chuẩn hóa và tạo cờ lỗi

Ví dụ sau minh họa một quy trình nhỏ. Giả sử nguồn dữ liệu đã xác nhận:

- `ticket_id` là mã chuỗi.
- `amount_raw` dùng định dạng số Việt Nam.
- `height_raw` là centimet.
- `event_time_raw` dùng định dạng ngày/tháng/năm, giờ địa phương Việt Nam.
- `active_raw` dùng các mã `Y/N`; token `unknown` biểu thị chưa biết.

```python
from decimal import Decimal, InvalidOperation
import pandas as pd


MISSING = {"", "na", "n/a", "null", "none"}


def parse_vn_decimal(value):
    if value is None or pd.isna(value):
        return None, "missing"
    if isinstance(value, bool):
        return None, "invalid"

    text = str(value).strip()
    if text.casefold() in MISSING:
        return None, "missing"

    # Chi ap dung khi nguon da xac nhan locale Viet Nam.
    normalized = text.replace(".", "").replace(",", ".")
    try:
        number = Decimal(normalized)
    except InvalidOperation:
        return None, "invalid"

    if not number.is_finite():
        return None, "invalid"
    return number, "valid"


def parse_active(value):
    if value is None or pd.isna(value):
        return pd.NA, "missing"

    text = str(value).strip().casefold()
    if text in {"y", "yes", "true", "1"}:
        return True, "valid"
    if text in {"n", "no", "false", "0"}:
        return False, "valid"
    if text in {"", "unknown", "n/a"}:
        return pd.NA, "missing"
    return pd.NA, "invalid"


# Doc ma dinh danh nhu chuoi de giu so 0 dau.
df = pd.read_csv(
    "tickets.csv",
    dtype={"ticket_id": "string"},
    keep_default_na=False,
)

# 1) Parse so tien va giu trang thai.
amount_results = df["amount_raw"].map(parse_vn_decimal)
df["amount_vnd"] = pd.Series(
    [item[0] for item in amount_results],
    index=df.index,
    dtype="object",
)
df["amount_status"] = pd.Series(
    [item[1] for item in amount_results],
    index=df.index,
    dtype="string",
)

# 2) Chieu cao nguon la centimet; tao cot chuan la met.
height_results = df["height_raw"].map(parse_vn_decimal)
height_cm = [item[0] for item in height_results]
df["height_status"] = pd.Series(
    [item[1] for item in height_results],
    index=df.index,
    dtype="string",
)
df["height_m"] = pd.Series(
    [
        value / Decimal("100") if value is not None else None
        for value in height_cm
    ],
    index=df.index,
    dtype="object",
)

# 3) Parse timestamp theo format va timezone da xac nhan.
local_time = pd.to_datetime(
    df["event_time_raw"],
    format="%d/%m/%Y %H:%M:%S",
    errors="coerce",
)
df["event_time_parse_error"] = (
    df["event_time_raw"].ne("")
    & local_time.isna()
)
df["event_time_utc"] = (
    local_time.dt.tz_localize("Asia/Ho_Chi_Minh")
    .dt.tz_convert("UTC")
)

# 4) Parse boolean ba trang thai.
active_results = df["active_raw"].map(parse_active)
df["is_active"] = pd.array(
    [item[0] for item in active_results],
    dtype="boolean",
)
df["active_status"] = pd.Series(
    [item[1] for item in active_results],
    index=df.index,
    dtype="string",
)

# 5) Tao co mien gia tri; chua tu dong xoa hang.
df["height_out_of_range"] = df["height_m"].map(
    lambda value: (
        value is not None
        and not (Decimal("0.5") <= value <= Decimal("2.7"))
    )
)

# 6) Bao cao trang thai parse.
print(df[[
    "ticket_id",
    "amount_vnd",
    "amount_status",
    "height_m",
    "height_status",
    "event_time_utc",
    "event_time_parse_error",
    "is_active",
    "active_status",
    "height_out_of_range",
]].head())

print(df[[
    "amount_status",
    "height_status",
    "active_status",
]].apply(lambda column: column.value_counts(dropna=False)))
```

**Cách đọc ví dụ:**

- Mỗi trường có cột trạng thái riêng để phân biệt thiếu với sai định dạng.
- Cột raw vẫn được giữ để truy vết và tái xử lý.
- `height_m` là cột mới, được tạo theo đơn vị nguồn đã xác nhận.
- Miền chiều cao 0,5–2,7 m là **giới hạn minh họa cần thay bằng miền nghiệp vụ đã xác nhận**; không nên áp dụng mặc định cho mọi quần thể.
- Cột timestamp được chuyển từ giờ địa phương Việt Nam sang UTC. Nếu dữ liệu đã có offset hoặc chứa nhiều timezone, cần một nhánh parse riêng.
- `unknown` trong `active_raw` được giữ là trạng thái thiếu theo quy ước ví dụ; nếu nghiệp vụ cần phân biệt `Unknown` với missing, hãy dùng một mã riêng.
- Đoạn mã minh họa, không chạy trên dữ liệu thật trong bài này; cần bổ sung kiểm thử schema, miền, đơn vị và các trường hợp ngoại lệ trước khi đưa vào pipeline sản xuất.

## 11. Kiểm thử quy tắc chuẩn hóa

Một quy tắc tiền xử lý cần được kiểm thử như mã nghiệp vụ, không chỉ xem vài dòng đầu.

### 11.1. Kiểm thử ví dụ chuẩn

| Đầu vào | Quy tắc | Kết quả mong đợi |
| --- | --- | --- |
| `170` cm | Chuyển cm sang m | 1,70 m |
| `1,72` m theo locale Việt Nam | Parse rồi giữ m | 1,72 m |
| `1.234,56` VND theo locale Việt Nam | Parse Decimal | 1234,56 |
| `98.6` °F | Chuyển sang °C | 37 °C |
| `001245` | Giữ định danh chuỗi | `001245` |
| `N/A` | Missing nếu token đã khai báo | NA + status missing |
| `mười hai` trong trường số | Parse error | NA + status invalid |
| `-1` trong thời lượng | Chưa tự động đổi | Giữ raw, kiểm tra sentinel/miền |

### 11.2. Kiểm thử biên và tính chất

- Giá trị ngay dưới, đúng tại và ngay trên giới hạn miền.
- Chuỗi rỗng, khoảng trắng, Unicode, ký hiệu phân tách hàng nghìn.
- Số âm, số 0, số rất lớn, số thập phân nhiều chữ số.
- `NaN`, `Infinity`, `-Infinity` và các token đặc biệt.
- Timestamp thiếu, ngày không tồn tại, format khác, timezone/offset khác.
- Mã danh mục viết hoa/thường, alias, mã mới và mã không hợp lệ.
- Chuyển đổi đơn vị hai chiều: chuyển về đơn vị gốc phải khớp trong dung sai đã quy định.
- Tính lặp lại: chạy cùng quy tắc hai lần không tạo chuyển đổi chồng lên dữ liệu đã chuẩn hóa.

### 11.3. Kiểm thử bất biến (invariants)

Một số bất biến có thể tự động xác minh:

\[
\text{height\_m}=\frac{\text{height\_cm}}{100}
\]

với mọi hàng có giá trị và đơn vị đã xác nhận;

\[
\text{amount\_status}=\text{valid}
\Rightarrow \text{amount\_vnd là Decimal hữu hạn};
\]

\[
\text{is\_active}=\text{True}
\Rightarrow \text{active\_status}=\text{valid}.
\]

Ngoài ra, cần kiểm tra:

- Số hàng trước/sau chuyển đổi, số hàng bị cách ly và lý do.
- ID không bị thay đổi hoặc mất số 0 đầu.
- Tổng số lượng hoặc tổng tiền trước/sau có thể đối soát trong các phép chuyển đổi không làm thay đổi giá trị.
- Những cột gốc không bị ghi đè.
- Tỷ lệ lỗi theo nguồn không vượt ngưỡng cảnh báo đã chốt.

## 12. Khi nào nên sửa, giữ, cách ly hoặc loại dữ liệu?

Không phải lỗi nào cũng có cùng hành động. Có thể dùng bảng quyết định:

| Trường hợp | Hành động | Điều kiện |
| --- | --- | --- |
| Chuỗi số sai locale nhưng biết chắc locale nguồn | Parse lại theo locale đúng | Có bằng chứng từ hợp đồng nguồn hoặc định dạng export. |
| Đơn vị nguồn được khai báo rõ | Quy đổi sang đơn vị chuẩn | Có công thức và kiểm thử. |
| Sentinel đã được tài liệu nguồn xác nhận | Chuyển thành missing và ghi cờ | Giữ raw và số lượng bị chuyển. |
| Giá trị invalid không thể khôi phục | Cách ly hoặc giữ NA với cờ | Phải ghi lý do và ảnh hưởng đến mẫu. |
| Outlier có thể là sự kiện thật | Giữ và phân tích riêng | Không xóa chỉ vì hiếm. |
| ID thiếu hoặc trùng khóa chính | Cách ly/đối soát nguồn | Không tự tạo ID giả nếu chưa có quy tắc. |
| Timestamp không rõ timezone | Chưa dùng cho phép tính thời gian | Xác minh nguồn trước khi gắn timezone. |
| Danh mục mới chưa ánh xạ | Giữ mã raw, gắn cờ unknown | Cập nhật từ điển sau khi được xác nhận. |

Nếu phải loại hàng, data card hoặc báo cáo chất lượng cần ghi **số lượng, tỷ lệ, lý do và nhóm bị ảnh hưởng**. Loại 2% toàn tập có thể tập trung gần hết vào một trung tâm hoặc nhóm đối tượng, tạo thêm selection bias.

## 13. Bài tập tự kiểm tra

### Bài 1. Phân biệt định danh và số đo

Một cột `postal_code` có giá trị `00120`, `01230`, `70000`.

**Câu hỏi:** Có nên chuyển thành float để chuẩn hóa như một đại lượng liên tục không?

**Tự đối chiếu:** Không. Đây là mã định danh/danh mục địa lý, không phải khoảng cách số học. Nên giữ string để bảo toàn số 0 đầu và dùng cách mã hóa phù hợp với mục tiêu.

### Bài 2. Parse theo locale

Nguồn đã xác nhận dùng dấu chấm nhóm hàng nghìn và dấu phẩy thập phân. Hãy diễn giải `12.345,70`.

**Tự đối chiếu:** Giá trị là 12.345,70 theo cách viết Việt Nam, tương đương số thập phân 12345.70. Nếu không biết locale nguồn, chuỗi vẫn mơ hồ và không nên tự đoán.

### Bài 3. Phân loại giá trị

Một cột `duration_seconds` có các giá trị `0`, `-1`, `""`, `abc`, `3600`. Tài liệu nguồn xác nhận `-1` nghĩa là «không ghi nhận».

**Câu hỏi:** Phân loại từng giá trị.

**Tự đối chiếu:**

- `0`: hợp lệ nếu thời lượng bằng 0 được phép.
- `-1`: sentinel đã xác nhận, chuyển thành missing có cờ sentinel.
- `""`: missing.
- `abc`: invalid/parse error.
- `3600`: hợp lệ về kiểu; vẫn cần kiểm tra miền nghiệp vụ.

### Bài 4. Chuẩn hóa chiều cao

Một nguồn ghi `170 cm`, nguồn khác ghi `1,75 m`.

**Câu hỏi:** Đơn vị chuẩn là mét. Kết quả của hai bản ghi là gì?

**Tự đối chiếu:** Bản thứ nhất là $170/100=1{,}70$ m; bản thứ hai parse theo locale rồi giữ là $1{,}75$ m. Phải dựa vào cột đơn vị/metadata nguồn, không suy ra đơn vị chỉ từ độ lớn.

### Bài 5. Thời điểm mơ hồ

Chuỗi `04/05/2025 08:00:00` đến từ một hệ thống chưa có tài liệu định dạng.

**Câu hỏi:** Có nên tự parse là ngày 4 tháng 5 không?

**Tự đối chiếu:** Chưa. Có thể là 4/5 hoặc 5/4 tùy format. Cần xác nhận locale/format của nguồn và múi giờ trước khi chuyển đổi; giữ raw và đánh dấu chưa xác định.

### Bài 6. Outlier có phải lỗi?

Một giao dịch có số tiền lớn gấp 100 lần trung vị. Parser thành công, currency là VND và ID giao dịch hợp lệ.

**Câu hỏi:** Có nên xóa hàng ngay?

**Tự đối chiếu:** Không. Đây là outlier cần rà soát, có thể là giao dịch doanh nghiệp hợp lệ. Kiểm tra nguồn, đơn vị, dấu thập phân, nghiệp vụ và tác động phân tích; chỉ sửa/loại khi có căn cứ.

### Bài 7. Tránh rò rỉ khi điền thiếu

Nhóm tính median của cột `income` trên toàn bộ dataset rồi chia train/test.

**Câu hỏi:** Vì sao quy trình có thể gây leakage?

**Tự đối chiếu:** Median đã sử dụng thông tin phân phối của test. Cần chia tập trước, fit median trên train trong từng fold, rồi áp dụng đúng median đó cho validation/test.

### Bài 8. Boolean chưa biết

Nguồn ghi `Y`, `N`, `unknown`, rỗng.

**Câu hỏi:** Tại sao không thể ánh xạ tất cả giá trị khác `Y` thành `False`?

**Tự đối chiếu:** Vì `unknown` và rỗng không chứng minh sự kiện là false. Nên phân biệt `True`, `False`, `Unknown/Missing` hoặc trạng thái invalid theo hợp đồng.

### Bài 9. Chuyển đổi tiền tệ

Một bảng có `amount=100`, `currency=USD`, `event_date=2025-04-03`. Nhóm muốn tạo `amount_vnd`.

**Câu hỏi:** Cần thông tin nào trước khi nhân tỷ giá?

**Tự đối chiếu:** Cần nguồn tỷ giá, loại tỷ giá, ngày/giờ áp dụng, quy tắc ngày nghỉ, phí/chênh lệch và làm tròn. Phải giữ tiền gốc, mã tiền, tỷ giá và ngày áp dụng; không dùng hệ số cố định không rõ nguồn.

### Bài 10. Đánh giá thay đổi pipeline

Sau chuẩn hóa, tỷ lệ bản ghi invalid giảm từ 8% xuống 1%.

**Câu hỏi:** Có thể kết luận chất lượng dữ liệu đã tốt hơn ngay không?

**Tự đối chiếu:** Chưa. Có thể quy tắc mới đã biến một số lỗi thành giá trị hợp lệ giả. Cần kiểm tra mẫu raw, quy tắc chuyển đổi, tỷ lệ theo nguồn/nhóm, tính đúng đơn vị và đối soát với hệ thống gốc. Giảm số invalid không tự chứng minh chuyển đổi đúng.

## 14. Checklist trước khi dùng dữ liệu để xây dựng mô hình

- [ ] Mỗi cột có **ý nghĩa, kiểu ngữ nghĩa, đơn vị và miền hợp lệ** được mô tả.
- [ ] Định danh được giữ dạng chuỗi; không mất số 0 đầu hoặc biến mã thành số đo.
- [ ] Locale số, dấu phân tách, định dạng ngày và timezone của từng nguồn đã được xác nhận.
- [ ] Missing, invalid, sentinel, out-of-domain và outlier được phân biệt.
- [ ] Chuyển đổi đơn vị có nguồn, công thức, metadata và kiểm thử.
- [ ] Tiền tệ có currency, tỷ giá và thời điểm nếu cần quy đổi.
- [ ] Boolean và danh mục phân biệt giá trị false, missing, unknown và mã mới.
- [ ] Timestamp được diễn giải đúng là ngày, thời điểm hay thời lượng; timezone được xử lý nhất quán.
- [ ] Quy tắc miền và liên cột được kiểm tra theo nguồn/thời gian/nhóm.
- [ ] Dữ liệu raw được giữ để truy vết; cột chuẩn hóa và quality flags được ghi riêng.
- [ ] Các bước học tham số như imputation/scaling/selection chỉ fit trên train.
- [ ] Có báo cáo số hàng trước/sau, parse success, missing, invalid, cách ly và loại trừ.
- [ ] Quy tắc đã được kiểm thử biên, bất biến và trường hợp locale/đơn vị sai.
- [ ] Đã xác minh pipeline tạo đặc trưng chỉ dùng thông tin sẵn có tại thời điểm dự đoán.

## Ghi nhớ

**Chuẩn hóa kiểu dữ liệu** bảo đảm con số, mã định danh, danh mục, boolean và thời gian được biểu diễn đúng ý nghĩa. **Chuẩn hóa đơn vị** đưa cùng một đại lượng về một đơn vị thống nhất dựa trên metadata nguồn. **Xử lý giá trị lỗi** phải phân biệt missing, parse error, sentinel, ngoài miền và outlier; không sửa hoặc xóa dữ liệu chỉ vì một giá trị trông bất thường.

Hãy giữ dữ liệu gốc, khai báo quy tắc rõ ràng, tạo cờ chất lượng, kiểm tra theo nhóm và đối soát sau chuyển đổi. Các bước học tham số từ dữ liệu phải fit trên train để tránh leakage. Một pipeline chuẩn hóa tốt giúp đặc trưng có ý nghĩa, mô hình học từ tín hiệu đúng và kết quả đánh giá phản ánh đáng tin hơn khả năng áp dụng vào thực tế.

