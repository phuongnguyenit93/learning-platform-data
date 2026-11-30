# Tách dữ liệu đầu vào, quy tắc xử lý và kết quả đầu ra

Một chương trình máy tính thường được mô tả bằng câu ngắn gọn: **nhận dữ liệu, xử lý dữ liệu và tạo ra kết quả**. Nhưng khi bắt đầu giải một bài toán thực tế, người học rất dễ trộn lẫn ba phần này: vừa đọc dữ liệu vừa tính toán, cài quy tắc nghiệp vụ ngay trong giao diện, hoặc in ra một thông báo trước khi xác định chính xác điều gì khiến kết quả đó đúng.

Trong **tư duy tính toán**, việc tách **đầu vào (Input)**, **quy tắc xử lý (Process)** và **đầu ra (Output)** giúp biến yêu cầu bằng ngôn ngữ tự nhiên thành một bài toán có thể mô hình hóa, lập trình, kiểm thử và thay đổi có kiểm soát. Đây cũng là một điểm nối giữa tư duy giải quyết vấn đề với biểu diễn dữ liệu, logic, thuật toán, cấu trúc dữ liệu và cách chương trình làm việc với hệ điều hành, mạng và cơ sở dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định đầu vào, quy tắc xử lý và đầu ra của một tình huống, kể cả khi đề bài chưa mô tả rõ.
2. Phân biệt **dữ liệu đầu vào**, **ràng buộc dữ liệu**, **quy tắc nghiệp vụ** và **cách trình bày kết quả**.
3. Tạo một hợp đồng xử lý rõ ràng: kiểu dữ liệu, giả định, trường hợp lỗi và ý nghĩa từng đầu ra.
4. Cài đặt ví dụ bằng hàm Python, tách phần đọc/ghi dữ liệu khỏi phần quyết định kết quả.
5. Nhận biết các đầu vào ẩn như thời gian, trạng thái cơ sở dữ liệu hoặc cấu hình, và kiểm tra những trường hợp biên.

## 1. Khung Input – Process – Output (IPO)

Mô hình **IPO** mô tả một đơn vị xử lý ở mức khái niệm:

```mermaid
flowchart LR
    A["INPUT\nDữ liệu và điều kiện ban đầu"] --> B["PROCESS\nQuy tắc và các bước xử lý"]
    B --> C["OUTPUT\nKết quả theo hợp đồng"]
    D["Ràng buộc và giả định"] -. "chi phối" .-> A
    D -. "chi phối" .-> B
```

Ta có thể viết gọn:

```text
Kết quả = Xử_lý(Đầu_vào)
O = P(I)
```

Ký hiệu này hữu ích khi **đầu vào đã chứa đủ thông tin cần thiết** và cách xử lý được xác định. Nếu kết quả còn phụ thuộc trạng thái hệ thống, thời điểm, cấu hình hoặc dữ liệu ở nơi khác, những yếu tố đó cũng cần được tính vào phạm vi đầu vào của bài toán, thay vì mặc nhiên bỏ qua.

| Thành phần | Câu hỏi cần trả lời | Ví dụ trong ứng dụng học tập |
| --- | --- | --- |
| **Input** | Chương trình cần biết những giá trị nào? | Điểm quá trình, điểm cuối kỳ |
| **Process** | Những điều kiện, phép tính, bước quyết định nào được áp dụng? | Tính điểm theo trọng số, kiểm tra ngưỡng đạt |
| **Output** | Kết quả cần có dạng gì và mang ý nghĩa gì? | Điểm tổng kết, đạt/không đạt, lý do |
| **Ràng buộc** | Giá trị nào hợp lệ và quy tắc áp dụng trong phạm vi nào? | Điểm nguyên từ 0 đến 100; trọng số đã được xác định |

Ví dụ khác: một ứng dụng tìm đường nhận điểm xuất phát, điểm đích và mạng đường (**input**); chạy thuật toán tìm đường theo một tiêu chí cụ thể (**process**); trả về tuyến đường hoặc thông báo không tìm thấy (**output**). Nếu tiêu chí chuyển từ «ít chặng nhất» sang «ít thời gian nhất», mô hình dữ liệu và thuật toán cũng có thể phải thay đổi.

**Lưu ý về thuật ngữ:** Input/Output trong bài này chỉ **vai trò của dữ liệu trong một phép xử lý**. Trong hệ điều hành, *I/O* còn chỉ các thao tác vào/ra với tệp, thiết bị và mạng. Việc đọc một tệp là thao tác I/O; nội dung đọc được sau đó có thể trở thành input của thuật toán. Hai cách dùng có liên quan nhưng không đồng nhất.

## 2. Xác định đầu vào: đủ thông tin, đúng ý nghĩa

Đầu vào không chỉ là «những ô mà người dùng gõ». Nó có thể đến từ:

- **Người dùng:** số lượng sản phẩm, điểm số, địa chỉ cần tìm.
- **Tệp hoặc cơ sở dữ liệu:** danh sách học viên, hàng tồn kho, các quan hệ giữa đối tượng.
- **Dịch vụ khác:** tỷ giá, tình trạng giao hàng, phản hồi API.
- **Ngữ cảnh thực thi:** thời điểm hiện tại, múi giờ, cấu hình, quyền của người thực hiện.
- **Trạng thái trước đó:** giỏ hàng hiện tại, số chỗ còn lại, phiên đăng nhập.

Mỗi trường dữ liệu nên có **tên, kiểu, đơn vị, miền giá trị và ý nghĩa**. Ví dụ «điểm» là số nguyên từ 0 đến 100 khác với điểm trên thang 10; «giá» có thể là giá trước hoặc sau thuế; «ngày» phải xác định múi giờ khi ảnh hưởng hạn chót.

### 2.1. Đầu vào thô và đầu vào đã chuẩn hóa

Hãy phân biệt hai lớp:

| Dữ liệu thô tại ranh giới hệ thống | Dữ liệu đã chuẩn hóa dùng để xử lý |
| --- | --- |
| Chuỗi `"75"` từ biểu mẫu | Số nguyên `75` |
| Chuỗi `"  abc123  "` | Mã `"abc123"` nếu quy tắc cho phép bỏ khoảng trắng |
| Ngày `"29/11/2026"` | Giá trị ngày đã được phân tích theo định dạng quy định |
| Số tiền `"100000"` | Giá trị số kèm đơn vị tiền tệ đã được xác định |

Bước **phân tích và chuẩn hóa** chuyển biểu diễn bên ngoài thành dạng mà thuật toán hiểu thống nhất. Bước **kiểm tra hợp lệ** tiếp theo bảo đảm các giá trị tuân thủ hợp đồng. Không nên tùy ý ép mọi đầu vào thành giá trị hợp lệ: chẳng hạn, tự biến điểm `105` thành `100` sẽ che mất lỗi nhập liệu nếu đặc tả không cho phép làm vậy.

### 2.2. Đầu vào bị thiếu, sai kiểu và không hợp lệ

Ba trường hợp có thể cần phản hồi khác nhau:

1. **Thiếu dữ liệu:** không gửi `diem_cuoi_ky`.
2. **Sai kiểu/định dạng:** gửi `"mười"` thay vì một con số.
3. **Ngoài miền hợp lệ:** gửi số `120` trên thang 0–100.

Tách chúng ra giúp thông báo lỗi rõ ràng, tránh cho thuật toán nhận dữ liệu không phù hợp và cho phép kiểm thử từng điều kiện.

## 3. Xác định quy tắc xử lý: từ yêu cầu tự nhiên đến các bước chính xác

**Process** là phần biến đầu vào thành kết quả. Nó có thể gồm phép toán, điều kiện logic, vòng lặp, tìm kiếm, sắp xếp, cập nhật trạng thái hoặc phối hợp nhiều bước.

Một cách phân tích hiệu quả là tách:

1. **Quy tắc kiểm tra đầu vào:** dữ liệu phải đúng định dạng và nằm trong phạm vi cho phép.
2. **Quy tắc nghiệp vụ:** hệ thống quyết định điều gì được tính, được phép hoặc được coi là đạt.
3. **Thuật toán:** trình tự thao tác cụ thể để áp dụng quy tắc một cách hiệu quả.
4. **Quy tắc xử lý lỗi:** khi đầu vào không hợp lệ hoặc một phụ thuộc bên ngoài gặp sự cố, hệ thống phản hồi như thế nào.

Ví dụ, quy tắc «đơn hàng được miễn phí vận chuyển nếu tổng tiền hàng đạt từ 500.000 đồng» là **quy tắc nghiệp vụ**. Một thuật toán thực hiện quy tắc đó có thể cộng tiền các dòng hàng rồi so sánh với ngưỡng. Kiểm tra số lượng từng dòng là số nguyên không âm thuộc về **kiểm tra đầu vào**. Quyết định hiển thị dòng chữ màu xanh hay màu đỏ thuộc về **trình bày kết quả**.

### Quy tắc phải có ranh giới rõ

Các phát biểu như «đơn hàng lớn thì giảm giá» hoặc «học viên học tốt thì đạt» chưa đủ để lập trình vì không định nghĩa «lớn», «tốt» và điều kiện ngoại lệ. Hãy viết lại thành các phép so sánh và nhánh quyết định cụ thể; chẳng hạn:

```text
Nếu tổng tiền hàng >= 500_000 đồng:
    phí giao hàng = 0 đồng
Ngược lại:
    phí giao hàng = 25_000 đồng
```

Quy tắc này vẫn cần làm rõ: tổng tiền hàng tính trước hay sau giảm giá; có khu vực ngoại lệ hay không; nếu đơn bị hủy thì thế nào. **Giả định là một phần của đặc tả**, không phải chi tiết tùy ý đoán lúc viết mã.

## 4. Xác định đầu ra: hợp đồng của bài toán

Đầu ra không nhất thiết chỉ là một số. Nó có thể là:

- Một giá trị đơn như tổng tiền, khoảng cách, số lượng.
- Một cấu trúc gồm nhiều trường như `{diem_tong_ket, dat, ly_do}`.
- Một danh sách kết quả, ví dụ các tuyến đường hoặc học viên phù hợp điều kiện.
- Một quyết định kèm lý do, ví dụ cho phép/không cho phép đăng ký.
- Một thông báo lỗi được xác định rõ cho đầu vào sai.

Khi đặc tả đầu ra, cần trả lời: **trường nào bắt buộc, đơn vị là gì, giá trị nào có thể xuất hiện, trường hợp không có kết quả được thể hiện ra sao?**

| Tình huống | Đầu ra hợp lý | Điều cần tránh |
| --- | --- | --- |
| Tính điểm hợp lệ | Điểm tổng kết, trạng thái đạt, lý do | Chỉ in `"OK"` mà không nêu ý nghĩa |
| Tìm kiếm không thấy bản ghi | Giá trị «không tìm thấy» hoặc danh sách rỗng theo hợp đồng | Bịa ra một bản ghi để tránh rỗng |
| Đầu vào sai kiểu | Lỗi xác thực dữ liệu có thể xử lý được | Trả `0` như thể tính toán thành công |
| Dịch vụ ngoài không phản hồi | Trạng thái lỗi phụ thuộc, có thể cho thử lại | Ghi «không đủ điều kiện» khi chưa kiểm tra được |

**Không đạt điều kiện nghiệp vụ** và **dữ liệu không hợp lệ** là hai điều khác nhau. Một học viên điểm hợp lệ nhưng dưới ngưỡng là kết quả tính toán bình thường; còn gửi chữ thay cho điểm là lỗi đầu vào. Nếu gộp cả hai thành `false`, người sử dụng không biết cần sửa dữ liệu hay cần cải thiện kết quả học tập.

## 5. Ví dụ xuyên suốt: xét kết quả học tập

Giả sử một học phần sử dụng quy định **minh họa** sau:

- Điểm quá trình chiếm **40%**, điểm cuối kỳ chiếm **60%**.
- Cả hai điểm là **số nguyên từ 0 đến 100**.
- Học viên **đạt** khi điểm tổng kết **ít nhất 60** *và* điểm cuối kỳ **ít nhất 50**.
- Nếu không đạt, chương trình trả về lý do; nếu đầu vào không hợp lệ, chương trình báo lỗi thay vì tạo kết quả giả.

Các ngưỡng trên được chọn để minh họa cách thiết kế. Một hệ thống thật cần dùng quy chế thực tế của học phần.

### 5.1. Tách đề bài thành Input, Process, Output

| Phần | Đặc tả cụ thể |
| --- | --- |
| Input | `diem_qua_trinh` và `diem_cuoi_ky`, mỗi giá trị nguyên 0–100 |
| Process — kiểm tra | Kiểm tra đúng kiểu và khoảng giá trị |
| Process — tính toán | `diem_tong_ket = (40 × diem_qua_trinh + 60 × diem_cuoi_ky) / 100` |
| Process — quyết định | `dat = (diem_tong_ket >= 60) AND (diem_cuoi_ky >= 50)` |
| Output | Điểm tổng kết, Boolean `dat` và giải thích lý do |
| Lỗi | Đầu vào sai kiểu hoặc ngoài khoảng hợp lệ sẽ bị từ chối với lý do |

Tách rõ từng bước cho thấy những dữ liệu **không cần** trong phép xét này: tên học viên, ảnh đại diện, màu giao diện hoặc vị trí chỗ ngồi. Chúng chỉ trở thành liên quan nếu bài toán đổi phạm vi, ví dụ cần lưu kết quả theo từng tài khoản.

### 5.2. Sơ đồ xử lý

```mermaid
flowchart TD
    I["Nhận hai điểm"] --> V{"Đúng kiểu và trong khoảng 0–100?"}
    V -- "Không" --> ERR["Thông báo lỗi đầu vào"]
    V -- "Có" --> C["Tính điểm tổng kết 40%–60%"]
    C --> E{"Điểm cuối kỳ >= 50?"}
    E -- "Không" --> F1["Không đạt: điểm cuối kỳ thấp"]
    E -- "Có" --> T{"Điểm tổng kết >= 60?"}
    T -- "Không" --> F2["Không đạt: điểm tổng kết thấp"]
    T -- "Có" --> OK["Đạt"]
    F1 --> O["Trả kết quả và lý do"]
    F2 --> O
    OK --> O
```

Chú ý: nhánh «điểm cuối kỳ thấp» được xét trước. Khi một học viên đồng thời không đạt cả hai điều kiện, chương trình chọn thông báo về điểm cuối kỳ làm **lý do chính**. Nếu yêu cầu là trả **tất cả lý do**, hợp đồng đầu ra phải đổi từ một chuỗi `ly_do` thành danh sách các lý do.

### 5.3. Cài đặt phần xử lý bằng một hàm Python

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class KetQua:
    diem_tong_ket: float
    dat: bool
    ly_do: str


def danh_gia(diem_qua_trinh: int, diem_cuoi_ky: int) -> KetQua:
    # Kiểm tra đầu vào trước khi áp dụng quy tắc nghiệp vụ.
    for ten, gia_tri in (
        ("diem_qua_trinh", diem_qua_trinh),
        ("diem_cuoi_ky", diem_cuoi_ky),
    ):
        if type(gia_tri) is not int:
            raise TypeError(f"{ten} phải là số nguyên")
        if not 0 <= gia_tri <= 100:
            raise ValueError(f"{ten} phải nằm trong khoảng 0–100")

    # Dùng số nguyên cho phép so sánh ngưỡng chính xác.
    tong_nhan_100 = 40 * diem_qua_trinh + 60 * diem_cuoi_ky
    diem_tong = tong_nhan_100 / 100

    if diem_cuoi_ky < 50:
        return KetQua(diem_tong, False, "Điểm cuối kỳ dưới 50")
    if tong_nhan_100 < 6000:
        return KetQua(diem_tong, False, "Điểm tổng kết dưới 60")

    return KetQua(diem_tong, True, "Đạt cả hai điều kiện")


print(danh_gia(75, 55))
# KetQua(diem_tong_ket=63.0, dat=True, ly_do='Đạt cả hai điều kiện')

print(danh_gia(90, 40))
# KetQua(diem_tong_ket=60.0, dat=False, ly_do='Điểm cuối kỳ dưới 50')
```

**Cấu trúc này có ý nghĩa gì?**

1. **Input** được nêu ngay trong tham số hàm và kiểu dữ liệu. Trong Python, type hint diễn tả ý định; đoạn kiểm tra bên trong mới thực sự từ chối giá trị không phù hợp khi chạy.
2. **Validation** đứng trước phép tính. Dùng `type(...) is int` để từ chối cả `True`/`False`, vì trong Python giá trị Boolean là kiểu con của `int`.
3. **Process** gồm phép tính trọng số và hai điều kiện nghiệp vụ. Việc so sánh ngưỡng dùng `tong_nhan_100` (giá trị nguyên), tránh phải dựa vào biểu diễn số thực để xác định ngưỡng chính xác.
4. **Output** là `KetQua` có ba trường cố định; người gọi có thể dùng để hiển thị, lưu hoặc truyền qua API.
5. Hàm **không đọc tệp, truy cập mạng hay ghi cơ sở dữ liệu**. Với cùng đầu vào hợp lệ và cùng quy tắc, hàm cho cùng kết quả; điều này làm phần xử lý dễ kiểm thử.

`frozen=True` giúp đối tượng kết quả không thể bị gán lại các thuộc tính sau khi tạo theo cơ chế của `dataclass`. Điều đó hỗ trợ xem kết quả như một giá trị đã tính; tuy nhiên không tự động biến mọi kiểu dữ liệu lồng bên trong thành bất biến nếu chúng là đối tượng có thể thay đổi.

### 5.4. Tự đối chiếu kết quả và trường hợp biên

| Điểm quá trình | Điểm cuối kỳ | Tổng kết | Kết quả mong đợi | Giải thích |
| ---: | ---: | ---: | --- | --- |
| 75 | 55 | 63 | Đạt | Cả hai ngưỡng đều đủ |
| 90 | 40 | 60 | Không đạt | Tổng kết đủ nhưng cuối kỳ dưới 50 |
| 40 | 70 | 58 | Không đạt | Cuối kỳ đủ nhưng tổng kết dưới 60 |
| 50 | 50 | 50 | Không đạt | Dưới ngưỡng tổng kết |
| 100 | 100 | 100 | Đạt | Hai giá trị ở biên trên |
| 0 | 0 | 0 | Không đạt | Hai giá trị ở biên dưới |
| 120 | 90 | — | Lỗi dữ liệu | Điểm quá trình ngoài khoảng |
| `"75"` | 55 | — | Lỗi kiểu | Chuỗi phải được phân tích trước khi gọi hàm |

Bảng này đồng thời là tập **trường hợp kiểm thử** ở mức đặc tả. Đừng chỉ kiểm tra đường đi thành công: lỗi đầu vào, ngưỡng bằng đúng giá trị quy định và những trường hợp một điều kiện đạt nhưng điều kiện khác không đạt thường phát hiện sai sót tốt hơn.

### 5.5. Phần nhập/xuất bên ngoài được đặt ở đâu?

Hình dung một giao diện web gửi JSON:

```json
{
  "diem_qua_trinh": 75,
  "diem_cuoi_ky": 55
}
```

Một dịch vụ có thể tổ chức như sau:

```text
HTTP request
  → đọc JSON và kiểm tra trường bắt buộc
  → phân tích/chuẩn hóa giá trị
  → gọi danh_gia(75, 55)
  → chuyển KetQua thành JSON response
  → gửi HTTP response
```

Đầu ra thành công minh họa:

```json
{
  "diem_tong_ket": 63.0,
  "dat": true,
  "ly_do": "Đạt cả hai điều kiện"
}
```

Máy chủ có thể ánh xạ lỗi kiểu hoặc lỗi miền giá trị thành phản hồi HTTP 400 hay 422 tùy hợp đồng API. Việc ánh xạ này nằm ở **lớp giao tiếp HTTP**, còn `danh_gia` chỉ phụ trách quy tắc xét kết quả. Nếu đổi từ giao diện web sang chương trình dòng lệnh, quy tắc tính vẫn tái sử dụng được.

## 6. Phân biệt luồng dữ liệu và luồng điều khiển

**Luồng dữ liệu** cho biết dữ liệu đi từ đâu, được biến đổi như thế nào và được chuyển đến đâu:

```text
Chuỗi nhập → điểm số hợp lệ → điểm tổng kết → kết quả đánh giá
```

**Luồng điều khiển** chỉ ra những bước nào được thực hiện tùy điều kiện:

```text
Nếu dữ liệu sai → báo lỗi
Ngược lại → tính điểm
    Nếu cuối kỳ < 50 → không đạt
    Ngược lại, nếu tổng kết < 60 → không đạt
    Ngược lại → đạt
```

Hai luồng liên quan nhưng khác nhau. Một sơ đồ dữ liệu có thể làm rõ nơi sản sinh và sử dụng một giá trị; sơ đồ quyết định làm rõ tại sao chương trình chọn một nhánh. Phân biệt chúng giúp phát hiện hai loại lỗi phổ biến: **dữ liệu không đúng** đến một bước xử lý, hoặc **điều kiện sai** khiến bước đúng không bao giờ được chạy.

### Có nên gom tất cả thành một hàm duy nhất?

Đối với ví dụ vài dòng, một hàm có thể đủ. Nhưng khi chương trình lớn hơn, nên có ranh giới trách nhiệm hợp lý:

| Phần xử lý | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| Nhập và chuyển đổi | Nhận biểu diễn bên ngoài, đổi thành dữ liệu nội bộ | Đọc biểu mẫu, JSON, CSV |
| Kiểm tra hợp lệ | Kiểm tra kiểu, miền giá trị, trường bắt buộc | Điểm trong khoảng 0–100 |
| Quy tắc miền nghiệp vụ | Tính toán và quyết định theo quy định | Trọng số 40%–60%, điều kiện đạt |
| Trình bày/kết xuất | Biến kết quả thành định dạng phục vụ người nhận | JSON, bảng, màn hình, báo cáo |
| Lưu trữ/tích hợp | Đọc/ghi trạng thái bền vững hoặc gọi dịch vụ ngoài | SQL, tệp, API |

Không có yêu cầu mỗi hàng tương ứng đúng một tệp hoặc một lớp. Mục tiêu là **trách nhiệm được nhận diện rõ** để thay đổi phần giao diện không buộc phải sửa quy tắc chấm điểm, và thay quy tắc không kéo theo sửa mã đọc tệp ở khắp chương trình.

## 7. Đầu vào ẩn: trạng thái, thời gian và thế giới bên ngoài

Mô hình `O = P(I)` rất dễ hiểu khi `I` đã bao gồm mọi yếu tố quyết định kết quả. Trong hệ thống thực tế, cần chú ý các đầu vào không hiện rõ trong lời gọi hàm.

### 7.1. Ví dụ: đăng ký vào lớp còn chỗ

Giả sử yêu cầu: «Cho phép đăng ký nếu lớp còn chỗ». Hàm chỉ nhận `ma_lop` nhưng tự truy vấn cơ sở dữ liệu để xem còn chỗ hay không. Hai lần gọi với cùng `ma_lop` có thể cho kết quả khác nhau vì **số chỗ còn lại** đã thay đổi.

Để phân tích đầy đủ, phải mô tả:

- **Input:** mã lớp, mã học viên, trạng thái đăng ký và sức chứa ở thời điểm xét, quyền truy cập, quy tắc nghiệp vụ.
- **Process:** xác minh điều kiện; nếu được phép, tạo đăng ký và cập nhật số lượng một cách nhất quán.
- **Output:** đăng ký thành công hoặc lý do không thành công; nếu có ghi dữ liệu, trạng thái sau cập nhật cũng là một kết quả cần quan tâm.

Với tác vụ có trạng thái, ta có thể viết rõ hơn:

```text
(Trạng thái mới, Kết quả trả về)
    = Xử_lý(Trạng thái cũ, Yêu cầu, Quy tắc)
```

Điều này vẫn là tinh thần IPO, nhưng bao gồm **biến đổi trạng thái**, không chỉ giá trị được in ra màn hình. Nếu hai học viên đăng ký đồng thời vào chỗ cuối cùng, chỉ kiểm tra `so_cho_con > 0` rồi cập nhật riêng rẽ có thể dẫn đến vượt sức chứa. Cơ sở dữ liệu cần cơ chế giao dịch/đồng bộ phù hợp để bảo đảm quy tắc. **Tách logic** giúp hiểu bài toán, nhưng không tự bảo đảm tính nguyên tử.

### 7.2. Thời gian và cấu hình là dữ liệu khi chúng làm đổi kết quả

Quy tắc «được nộp bài trước 23:59 ngày hạn chót» cần ngày giờ hiện tại, múi giờ và định nghĩa thời điểm hạn chót. Nếu một hàm ngầm đọc đồng hồ hệ thống, thời gian là **đầu vào ẩn**. Một thiết kế rõ ràng có thể truyền thời điểm cần xét vào hàm:

```python
from datetime import datetime


def con_han_nop(thoi_diem: datetime, han_chot: datetime) -> bool:
    if thoi_diem.tzinfo is None or han_chot.tzinfo is None:
        raise ValueError("Cả hai thời điểm phải có thông tin múi giờ")
    return thoi_diem <= han_chot
```

Hàm xác định ngưỡng bằng dấu `<=`, tức là **bằng đúng hạn chót vẫn được chấp nhận** theo quy tắc minh họa. Python so sánh hai `datetime` có múi giờ hợp lệ trên trục thời gian; hệ thống vẫn phải định nghĩa rõ cách tạo, lưu và hiển thị các thời điểm ấy. Truyền thời gian thành tham số cũng giúp tạo ca kiểm thử trước/trong/sau hạn chót mà không phải chờ đồng hồ thật.

Tương tự, nếu tỷ lệ thuế, ngưỡng khuyến mại hoặc chính sách chấm điểm nằm trong cấu hình có thể thay đổi, cần biết **phiên bản quy tắc** nào áp dụng cho một kết quả đã tính.

### 7.3. Đầu ra có thể là dữ liệu hoặc tác động ra ngoài

Một hàm tính thuần chỉ tạo giá trị trả về. Một quy trình khác có thể đồng thời:

- Trả phản hồi HTTP.
- Ghi đơn hàng vào cơ sở dữ liệu.
- Tạo tệp báo cáo.
- Gửi sự kiện vào hàng đợi.

Những hành động này là **tác động ra ngoài** (*side effects*). Khi mô hình hóa, cần làm rõ hành động nào bắt buộc thành công, điều gì xảy ra khi thất bại giữa chừng, và liệu có được thực hiện lặp lại an toàn không. Đầu ra «thành công» chỉ đáng tin khi các điều kiện hoàn tất tương ứng đã được đáp ứng.

## 8. Mối liên hệ với logic, thuật toán, cấu trúc dữ liệu và hiệu năng

Sau khi tách IPO, các câu hỏi kỹ thuật trở nên cụ thể hơn:

| Hướng kiến thức | Câu hỏi phát sinh từ IPO | Ví dụ |
| --- | --- | --- |
| **Biểu diễn thông tin** | Kiểu dữ liệu và đơn vị nào biểu diễn đầu vào đúng? | Điểm nguyên 0–100; thời điểm có múi giờ |
| **Logic** | Kết quả phụ thuộc những mệnh đề nào? | `tong >= 60 AND cuoi_ky >= 50` |
| **Thuật toán** | Thứ tự và cách áp dụng quy tắc là gì? | Kiểm tra dữ liệu → tính điểm → xét điều kiện |
| **Cấu trúc dữ liệu** | Lưu và truy cập thông tin ra sao? | Danh sách học viên, từ điển theo mã |
| **Độ phức tạp** | Khi dữ liệu lớn, thời gian và bộ nhớ tăng như thế nào? | Xét từng học viên một lần |
| **Hệ điều hành/mạng** | Input và output được truyền qua môi trường nào? | Tệp CSV, yêu cầu HTTP |
| **Cơ sở dữ liệu** | Dữ liệu đầu vào đến từ trạng thái nào và thay đổi thế nào? | Bảng điểm, lịch sử đánh giá |

Ví dụ hàm `danh_gia` xử lý **một học viên** chỉ thực hiện số lượng phép toán cố định nên có thời gian `O(1)` và bộ nhớ phụ `O(1)` theo kích thước đầu vào của bài toán này. Nếu có `n` học viên và áp dụng hàm một lần cho mỗi người, tổng số phép tính chính tăng tuyến tính, tức `O(n)`; việc lưu toàn bộ `n` kết quả cần `O(n)` bộ nhớ nếu giữ chúng cùng lúc. Độ phức tạp này mô tả **bước xét điểm**, chưa bao gồm chi phí đọc tệp, truy vấn cơ sở dữ liệu hay truyền dữ liệu qua mạng.

Như vậy, khung IPO giúp **xác định đúng chức năng phải làm**; thuật toán và cấu trúc dữ liệu giúp thực hiện chức năng ấy với chi phí phù hợp.

## 9. Những lỗi tư duy thường gặp khi tách IPO

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ xét dữ liệu người dùng nhập | Bỏ sót trạng thái, cấu hình, thời gian | Liệt kê mọi yếu tố có thể đổi kết quả |
| Đặt «đầu ra» là một thông báo mơ hồ | Không biết cách sử dụng hoặc kiểm thử | Xác định trường, kiểu, ý nghĩa, đơn vị |
| Trộn kiểm tra hợp lệ với điều kiện đạt | Không phân biệt lỗi dữ liệu và không đạt nghiệp vụ | Thiết kế hai nhóm tình huống riêng |
| Viết quy tắc bằng từ mơ hồ | Người triển khai hiểu khác nhau | Chuyển thành điều kiện, ngưỡng, ngoại lệ cụ thể |
| Đưa toàn bộ xử lý vào giao diện | Khó tái sử dụng và kiểm thử logic | Đặt quy tắc chính vào hàm hoặc dịch vụ có hợp đồng rõ |
| Dùng dữ liệu cũ để quyết định tác vụ có ghi trạng thái | Kết quả sai khi có cạnh tranh đồng thời | Xác định giao dịch và cơ chế bảo đảm tính nhất quán |
| Bỏ qua giá trị biên | Sai tại ngưỡng «bằng» hay «lớn hơn» | Kiểm tra ngay dưới, đúng bằng và ngay trên ngưỡng |

Một cách tự kiểm tra hữu ích là hỏi: **Nếu đổi giao diện, nguồn dữ liệu hoặc nơi lưu kết quả thì công thức/điều kiện nghiệp vụ có còn dùng được không?** Nếu câu trả lời là «không» dù quy định không đổi, mã có thể đã gắn các trách nhiệm vào nhau quá chặt.

## 10. Bài tập thực hành

### Bài 1 — Tách IPO cho máy bán hàng

Đặc tả: «Máy bán nước nhận số tiền người mua đưa vào và giá sản phẩm. Máy chỉ bán khi tiền đủ; nếu bán, trả về số tiền thừa».

Hãy viết **Input, Process, Output và trường hợp lỗi**. Cần xem xét điều gì nếu máy **không có đủ tiền lẻ** để trả lại?

**Gợi ý:** tiền đưa vào và giá là dữ liệu; tính đủ tiền và tiền thừa là quy tắc; kết quả có thể là bán thành công kèm tiền thừa hoặc không bán kèm lý do. Khi xét khả năng trả tiền lẻ, số lượng từng mệnh giá còn trong máy trở thành đầu vào/trạng thái cần giữ. Số tiền đủ chưa bảo đảm giao dịch thực hiện được.

### Bài 2 — Đổi yêu cầu xét điểm

Giữ quy tắc minh họa ở phần 5, bổ sung: «Nếu học viên vắng thi cuối kỳ, kết quả là *Không đủ điều kiện xét*, dù điểm được lưu tạm là 0».

Hãy xác định:

1. Đầu vào mới cần bổ sung.
2. Điều kiện nào phải xét trước.
3. Hợp đồng đầu ra cần thay đổi như thế nào để phân biệt «không đủ điều kiện xét» với «không đạt».

**Gợi ý:** một giá trị `diem_cuoi_ky = 0` chưa đủ phân biệt **có thi và được 0 điểm** với **vắng thi**. Cần bổ sung trạng thái dự thi hoặc mã tình trạng kết quả, rồi định nghĩa trạng thái đầu ra có nhiều hơn hai khả năng.

### Bài 3 — Kiểm tra phản ví dụ

Một hệ thống tính hạn nộp chỉ nhận `han_chot` và ngầm dùng ngày giờ máy chủ. Hãy chỉ ra vì sao hai lần gọi với cùng `han_chot` có thể cho kết quả khác nhau. Viết lại đầu vào của hàm để có thể kiểm thử đúng **trước**, **bằng** và **sau** hạn chót.

**Gợi ý:** đưa `thoi_diem` thành tham số và quy định múi giờ; xác định dấu so sánh tại ngưỡng, chẳng hạn `thoi_diem <= han_chot`.

### Bài 4 — Thiết kế kiểm thử theo hợp đồng

Từ hàm `danh_gia`, lập thêm ít nhất **sáu** trường hợp kiểm thử, trong đó phải có: đúng ngưỡng tổng kết, đúng ngưỡng cuối kỳ, sai kiểu, ngoài khoảng, cả hai điều kiện đều đạt và chỉ một điều kiện đạt.

**Gợi ý:** đối với ngưỡng, kiểm tra giá trị **bằng ngưỡng** để phân biệt toán tử `>=` với `>`. Với lỗi đầu vào, kiểm tra xem chương trình phát sinh loại lỗi mong đợi, thay vì chỉ xem có một kết quả nào đó được trả ra.

## 11. Bảng kiểm trước khi cài đặt

Trước khi bắt tay viết chương trình, hãy trả lời:

1. **Input:** Đã liệt kê tất cả dữ liệu ảnh hưởng kết quả, kể cả trạng thái, thời gian và cấu hình chưa?
2. **Input hợp lệ:** Tên, kiểu, đơn vị, miền giá trị và cách xử lý dữ liệu thiếu/sai đã rõ chưa?
3. **Process:** Công thức, thứ tự xử lý, điều kiện, ngoại lệ và ngưỡng đã đủ chính xác chưa?
4. **Output:** Kết quả thành công, không đạt nghiệp vụ, không tìm thấy và lỗi dữ liệu có được phân biệt không?
5. **Trạng thái:** Nếu có thao tác ghi, trạng thái sau xử lý và yêu cầu nhất quán đã được xác định chưa?
6. **Kiểm thử:** Có trường hợp thông thường, trường hợp biên, phản ví dụ và đầu vào không hợp lệ chưa?
7. **Khả năng thay đổi:** Có thể đổi nơi nhận/trả dữ liệu mà vẫn giữ được phần quy tắc xử lý cốt lõi không?

**Ghi nhớ:** Tách **dữ liệu đầu vào – quy tắc xử lý – kết quả đầu ra** là bước chuyển quan trọng từ mô tả mơ hồ sang bài toán tính toán rõ ràng. Khi mỗi phần có hợp đồng và giới hạn xác định, ta dễ chọn thuật toán, biểu diễn dữ liệu, kiểm thử tính đúng đắn và kết nối chương trình với những hệ thống thực tế.
