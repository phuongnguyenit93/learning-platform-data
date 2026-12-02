# Breakpoint, quan sát biến, stack trace và lần theo luồng thực thi

## 1. Từ triệu chứng đến nguyên nhân của lỗi

Trong chương **Kiểm thử và gỡ lỗi**, kiểm thử cho biết chương trình có tạo ra kết quả đúng hay không; **gỡ lỗi (debugging)** giúp tìm hiểu *vì sao* chương trình tạo ra kết quả sai, rồi xác minh cách sửa. Khi chạy một chương trình, máy tính lần lượt thực thi các lệnh, gọi hàm, tạo và thay đổi dữ liệu, truy cập bộ nhớ và giao tiếp với hệ điều hành hoặc các dịch vụ khác. Nhìn vào mã nguồn thôi đôi khi chưa đủ để biết **nhánh nào thật sự được đi qua**, **biến đang mang giá trị gì** và **hàm nào đã dẫn tới điểm lỗi**.

Bốn công cụ và kỹ thuật cốt lõi của quá trình này là:

- **Breakpoint (điểm dừng):** yêu cầu trình gỡ lỗi tạm dừng chương trình ở vị trí hoặc điều kiện quan tâm.
- **Quan sát biến (variable inspection):** kiểm tra giá trị, kiểu dữ liệu, cấu trúc và phạm vi sống của dữ liệu tại thời điểm chương trình dừng.
- **Stack trace (dấu vết ngăn xếp lời gọi):** cho biết chuỗi hàm và vị trí mã nguồn đã dẫn đến điểm đang xét hoặc nơi phát sinh ngoại lệ.
- **Lần theo luồng thực thi (execution tracing):** theo dõi thứ tự các thao tác và thay đổi trạng thái để xác định bước đầu tiên khiến kết quả lệch khỏi kỳ vọng.

Bài học sử dụng Python để minh họa vì có trình gỡ lỗi `pdb` đi kèm thư viện chuẩn. Các nguyên lý tương tự áp dụng trong Java, JavaScript, C/C++, IDE và các công cụ gỡ lỗi khác, dù tên nút hoặc lệnh có thể khác nhau.

### 1.1. Ví dụ xuyên suốt: giảm giá sai khi đặt hàng

Giả sử cửa hàng quy định mã `SALE10` giảm **10% tiền hàng**. Với đơn giá 100.000 đồng và số lượng 2, tổng ban đầu là 200.000 đồng và số tiền phải trả đúng là **180.000 đồng**.

Tạo file `don_hang.py` với nội dung:

```python
def tinh_tien_hang(don_gia: int, so_luong: int) -> int:
    return don_gia * so_luong


def ap_dung_ma(tong: int, ma: str) -> int:
    if ma == "SALE10":
        return tong - 10
    return tong


def dat_hang(don_gia: int, so_luong: int, ma: str) -> int:
    tien_hang = tinh_tien_hang(don_gia, so_luong)
    return ap_dung_ma(tien_hang, ma)


if __name__ == "__main__":
    print(dat_hang(100_000, 2, "SALE10"))
```

Khi chạy `python don_hang.py`, chương trình in **199990** thay vì **180000**. Ta đã có ba thông tin để gỡ lỗi: đầu vào cụ thể, kết quả thực tế và kết quả mong đợi. Chưa nên thay đổi mã tùy ý; trước hết cần tìm **bước đầu tiên** tạo ra giá trị không đúng.

## 2. Hiểu trạng thái thực thi trước khi đặt breakpoint

Khi `dat_hang(...)` được gọi, chương trình tạo một **stack frame (khung ngăn xếp)** cho lời gọi đó. Trong mô hình đơn giản, frame giữ thông tin như vị trí chương trình sẽ tiếp tục, tham số và biến cục bộ của lời gọi. Khi `dat_hang` gọi `tinh_tien_hang`, một frame mới xuất hiện; hàm này trả về thì frame của nó kết thúc, chương trình tiếp tục trong `dat_hang`.

```mermaid
sequenceDiagram
    participant M as Chương trình chính
    participant D as dat_hang()
    participant T as tinh_tien_hang()
    participant G as ap_dung_ma()
    M->>D: (100000, 2, SALE10)
    D->>T: (100000, 2)
    T-->>D: 200000
    D->>G: (200000, SALE10)
    G-->>D: 199990 (sai)
    D-->>M: 199990
```

Trình gỡ lỗi không cần đợi chương trình gặp ngoại lệ mới hoạt động. Ta có thể chủ động dừng tại thời điểm ngay trước phép tính nghi ngờ rồi xem các giá trị đang tồn tại.

**Lưu ý về bộ nhớ:** stack frame diễn tả ngữ cảnh lời gọi; không có nghĩa mọi đối tượng đều nằm trực tiếp trên stack. Trong Python, biến thường tham chiếu tới đối tượng, và đối tượng có thể được chia sẻ giữa nhiều frame. Vì vậy, khi quan sát `items`, `order` hoặc một đối tượng có thể thay đổi, cần phân biệt **giá trị đang thấy**, **đối tượng mà biến trỏ tới** và **thời điểm giá trị bị sửa**.

## 3. Breakpoint: dừng đúng chỗ để kiểm tra

### 3.1. Breakpoint hoạt động thế nào?

**Breakpoint** là một yêu cầu đặt với trình gỡ lỗi để tạm dừng thực thi khi đến một dòng lệnh, một hàm, một ngoại lệ hoặc một điều kiện được hỗ trợ. Lúc dừng, trình gỡ lỗi thường cho phép xem mã nguồn, biến, stack frame và điều khiển bước tiếp theo. Breakpoint **không tự sửa lỗi**; nó tạo cơ hội quan sát chương trình ở trạng thái cụ thể.

Ở IDE như VS Code hoặc PyCharm, thường có thể nhấp vào lề trái cạnh dòng mã để đặt điểm dừng. Ví dụ, đặt breakpoint tại dòng:

```python
return tong - 10
```

Sau đó khởi chạy chương trình bằng chế độ **Debug** của IDE. Khi dừng trước khi thực thi dòng này, hãy xem `tong` và `ma`. Trong ví dụ, chúng lần lượt có giá trị `200000` và `"SALE10"`.

Nếu dùng terminal, có thể thêm tạm thời lời gọi `breakpoint()` ở nhánh cần kiểm tra:

```python
def ap_dung_ma(tong: int, ma: str) -> int:
    if ma == "SALE10":
        breakpoint()  # Chỉ dùng khi gỡ lỗi; bỏ trước khi hoàn tất
        return tong - 10
    return tong
```

Với Python được cấu hình mặc định, chạy `python don_hang.py` sẽ vào giao diện `pdb` tại `breakpoint()`. Môi trường có thể thay đổi cách hoạt động của `breakpoint()` qua `PYTHONBREAKPOINT` hoặc cấu hình trình gỡ lỗi, nên ví dụ này giả định không có thay đổi đó.

Một phiên tương tác minh họa:

```text
(Pdb) p tong
200000
(Pdb) p ma
'SALE10'
(Pdb) p tong - 10
199990
(Pdb) p tong * 90 // 100
180000
(Pdb) w
...  # Hiển thị các frame hiện có và vị trí đang dừng
(Pdb) c
199990
```

Các lệnh bắt đầu bằng `(Pdb)` là lệnh nhập vào trình gỡ lỗi, không phải mã Python được ghi vào file. Lệnh `c` tiếp tục thực thi. Giá trị quan sát cho thấy `tong` và `ma` đã đúng, nhưng biểu thức `tong - 10` chỉ trừ **10 đồng**, không giảm **10%**. Đây là nguyên nhân cụ thể của triệu chứng trong ví dụ.

### 3.2. Các loại điểm dừng hữu ích

| Loại | Khi nào hữu ích? | Ví dụ |
| --- | --- | --- |
| **Line breakpoint** | Biết gần đúng dòng xảy ra sai lệch | Dừng ở câu lệnh tính tổng tiền. |
| **Conditional breakpoint** | Lỗi chỉ xuất hiện với một đầu vào hoặc vòng lặp cụ thể | Chỉ dừng khi `ma == "SALE10"` và `tong > 100000`. |
| **Function breakpoint** | Muốn quan sát mọi lần đi vào một hàm | Dừng khi gọi `ap_dung_ma`. |
| **Exception breakpoint** | Chương trình phát sinh hoặc bắt một ngoại lệ khó theo dõi | Dừng ngay khi `KeyError` xuất hiện. |
| **Data breakpoint/watchpoint** | Muốn biết khi nào một vị trí dữ liệu thay đổi | Dừng khi trường trạng thái đơn hàng bị ghi. |
| **Logpoint** | Muốn ghi dữ liệu mà không chủ động dừng chương trình | Ghi tổng tiền mỗi khi đến dòng tính giảm giá. |

Tên, cách dùng và khả năng hỗ trợ của từng loại **phụ thuộc vào ngôn ngữ, trình chạy và trình gỡ lỗi**. Ví dụ, nhiều công cụ chỉ hỗ trợ data breakpoint cho một số kiểu dữ liệu hoặc môi trường cụ thể; không nên giả định Python `pdb` hỗ trợ mọi tính năng trong bảng.

### 3.3. Khi breakpoint không được kích hoạt

Đừng vội kết luận trình gỡ lỗi bị hỏng. Hãy kiểm tra:

1. **Dòng đó có thật sự được chạy?** Nhánh `if`, điều kiện thoát sớm hoặc lỗi trước đó có thể khiến chương trình không tới nơi đặt breakpoint.
2. **Đang gỡ lỗi đúng tiến trình và phiên bản mã?** Ứng dụng có thể chạy từ thư mục khác, bản build cũ hoặc một tiến trình worker riêng.
3. **Điểm dừng có gắn với dòng thực thi?** Dòng trống, chú thích hoặc một số dạng mã tối ưu có thể không tạo được điểm dừng như mong muốn.
4. **Lời gọi có diễn ra ở tiến trình/luồng khác?** Một server có nhiều process/thread hoặc mã bất đồng bộ có thể cần cấu hình debugger thích hợp.
5. **Điều kiện có từng đúng?** Biểu thức conditional breakpoint có thể luôn `False` do sai tên biến hoặc dữ liệu không như dự đoán.

Trong các hệ thống có yêu cầu thời gian, tạm dừng bằng breakpoint có thể làm thay đổi hành vi: request hết hạn, khóa bị giữ lâu, hoặc lỗi tranh chấp không còn tái hiện. Khi đó, log và các phương pháp quan sát ít can thiệp thường phù hợp hơn.

## 4. Quan sát biến: hiểu dữ liệu đang có, không chỉ nhìn tên biến

### 4.1. Những gì cần quan sát

Tại một breakpoint, việc quan sát biến thường trả lời bốn câu hỏi:

1. **Giá trị:** `tong` đang là `200000` hay `0`?
2. **Kiểu dữ liệu:** `so_luong` là số nguyên `2` hay chuỗi `"2"`?
3. **Phạm vi (scope):** biến thuộc frame hiện tại, thuộc đối tượng, hay thuộc phạm vi bên ngoài?
4. **Thay đổi theo thời gian:** giá trị được tạo từ đâu, và lần đầu tiên nó lệch khỏi kỳ vọng là khi nào?

Trong IDE, các ô **Locals/Variables**, **Watch**, **Call Stack** thường được hiển thị cùng lúc. Ô Locals trình bày biến của frame đang chọn; Watch cho phép theo dõi biểu thức do người gỡ lỗi chủ động nhập; Call Stack cho phép chuyển giữa frame hiện tại và các frame gọi nó.

Trong `pdb`, các lệnh có ích gồm:

| Lệnh | Ý nghĩa | Tình huống sử dụng |
| --- | --- | --- |
| `p ten_bien` | In kết quả biểu thức | `p tong` |
| `pp bieu_thuc` | In biểu thức với định dạng dễ đọc hơn | `pp don_hang` |
| `p type(x)` | Xem kiểu đối tượng | `p type(so_luong)` |
| `p locals()` | Xem ánh xạ biến cục bộ trong frame được chọn | Kiểm tra đầu vào của hàm hiện tại. |
| `display bieu_thuc` | Theo dõi biểu thức và báo khi giá trị thay đổi ở điểm dừng sau | `display tong` |
| `w` hoặc `where` | Hiển thị stack của phiên gỡ lỗi | Tìm hàm gọi đến đây. |
| `u` / `d` | Chọn frame phía trên/phía dưới trong stack | Xem biến ở hàm gọi. |

Lệnh `display` thuộc `pdb` của những phiên bản Python hỗ trợ tính năng này. Một số trình gỡ lỗi khác gọi cơ chế tương đương là **Watch expression**. Khi in biểu thức, cẩn trọng với lời gọi hàm có tác dụng phụ: biểu thức quan sát không nên tự ghi database, sửa biến hoặc phát sinh request.

### 4.2. Quan sát đúng frame

Khi dừng trong `ap_dung_ma`, bạn nhìn thấy các biến cục bộ `tong` và `ma`; **không nhất thiết** nhìn trực tiếp được `don_gia` hoặc `so_luong` của `dat_hang`. Chọn frame `dat_hang` trên Call Stack để xem `don_gia`, `so_luong`, `tien_hang` và `ma` tại ngữ cảnh lời gọi tương ứng. Trong `pdb`, dùng `u` để chuyển lên frame gọi, `d` để quay trở xuống.

Điều này giúp lần theo nguồn gốc dữ liệu:

| Vị trí dừng | Dữ liệu cần xác minh | Kết luận trong ví dụ |
| --- | --- | --- |
| Trước `tinh_tien_hang` | `don_gia = 100000`, `so_luong = 2` | Đầu vào phù hợp. |
| Sau `tinh_tien_hang` | `tien_hang = 200000` | Phép nhân đúng. |
| Trong `ap_dung_ma` | `tong = 200000`, `ma = "SALE10"` | Giá trị truyền vào đúng. |
| Ngay trước `return tong - 10` | Giá trị biểu thức bằng `199990` | Công thức giảm giá sai. |

**Đừng nhầm dữ liệu quan sát được với mọi trạng thái của hệ thống.** Cùng một đối tượng có thể bị một thread hoặc một tác vụ khác sửa; một giá trị cache có thể khác database; dữ liệu trong bộ nhớ chưa chắc đã được commit. Khi có nhiều thành phần, hãy ghi rõ *thời điểm* và *nguồn dữ liệu* được quan sát.

### 4.3. Khi một biến có vẻ “tự thay đổi”

Xét ví dụ nhỏ:

```python
gio_hang = {"san_pham": ["A"]}
ban_sao = gio_hang
ban_sao["san_pham"].append("B")

print(gio_hang)  # {'san_pham': ['A', 'B']}
```

Ở đây `ban_sao` và `gio_hang` cùng tham chiếu tới một dictionary; thao tác thêm phần tử qua `ban_sao` làm giá trị quan sát qua `gio_hang` thay đổi. Khi gỡ lỗi, cần kiểm tra **sự chia sẻ tham chiếu** và lệnh làm thay đổi đối tượng, thay vì cho rằng biến luôn có một bản sao dữ liệu riêng. Nếu cần sao chép cấu trúc lồng nhau độc lập, lựa chọn như `copy.deepcopy` có thể phù hợp tùy yêu cầu.

## 5. Lần theo luồng thực thi bằng Step Into, Step Over, Step Out

Khi chương trình đang dừng, trình gỡ lỗi cho phép di chuyển có kiểm soát để nhìn các thao tác kế tiếp.

| Thao tác | Ý nghĩa | Dùng khi nào? |
| --- | --- | --- |
| **Continue/Resume** | Chạy tiếp tới điểm dừng kế hoặc khi chương trình kết thúc/sự cố | Không cần quan sát từng dòng ở đoạn đã tin cậy. |
| **Step Over** | Thực hiện dòng hiện tại rồi dừng tại vị trí kế tiếp trong cùng frame khi có thể; các hàm được gọi vẫn thực thi | Muốn biết hàm con trả giá trị gì mà chưa cần vào trong. |
| **Step Into** | Đi vào lời gọi hàm khi trình gỡ lỗi có thể dừng trong thân hàm đó | Nghi ngờ logic bên trong hàm con. |
| **Step Out** | Chạy cho đến khi thoát khỏi hàm hiện tại, rồi trở lại frame gọi | Đã xác minh hàm con và muốn quay ra ngoài. |
| **Run to Cursor** | Tiếp tục tới vị trí mã chọn trong các điều kiện công cụ hỗ trợ | Muốn bỏ qua một đoạn dài đã hiểu. |

Trong Python `pdb`, các lệnh tương ứng phổ biến là `c` (**continue**), `n` (**next**, gần với Step Over), `s` (**step**, gần với Step Into), `r` (**return**, gần với Step Out). Dùng `l` hoặc `list` để xem vùng mã quanh dòng hiện tại và `q` để kết thúc phiên gỡ lỗi.

### 5.1. Theo dõi lỗi tính tiền từng bước

Giả sử dừng tại câu lệnh đầu tiên trong `dat_hang`:

```python
tien_hang = tinh_tien_hang(don_gia, so_luong)
```

Có thể thực hiện như sau:

1. Xem `don_gia` và `so_luong`: lần lượt là `100000` và `2`.
2. Chọn **Step Into** để vào `tinh_tien_hang`, xác nhận biểu thức `don_gia * so_luong` trả `200000`.
3. Chọn **Step Out** để quay lại `dat_hang`, rồi xem `tien_hang`: là `200000`.
4. Chọn **Step Into** khi thực thi lời gọi `ap_dung_ma`, quan sát điều kiện `ma == "SALE10"` nhận giá trị đúng.
5. Dừng trước `return tong - 10`, đánh giá biểu thức: `199990`. Đây là bước đầu tiên làm kết quả sai.

Thao tác bước có thể hơi khác nhau giữa IDE và `pdb`, đặc biệt tại dòng `return`, biểu thức nhiều lời gọi trên cùng dòng, thư viện chuẩn hoặc mã biên dịch. Điều cần giữ nhất quán là **đặt giả thuyết → dự đoán giá trị → thực thi một bước → so sánh dự đoán với thực tế**.

### 5.2. Lần theo một đường đi, không phải chỉ đọc từ trên xuống

Luồng thực thi không luôn tuần tự theo thứ tự dòng trong file. Cấu trúc `if`, vòng lặp, ngoại lệ, callback, đệ quy, `async/await` và lời gọi sang thư viện có thể làm luồng di chuyển qua nhiều nơi. Một lần chạy chỉ cho thấy **đường đi của đúng đầu vào và môi trường đó**.

Ví dụ với `for` và `if`, việc chỉ đặt một breakpoint trước vòng lặp không nói lên vòng lặp chạy bao nhiêu lần hoặc điều kiện nào đúng. Trong trường hợp này, conditional breakpoint như `so_luong == 0` hoặc quan sát biến đếm qua từng lần lặp giúp cô lập tình huống hiếm.

Đối với mã chạy đồng thời, nhiều luồng/tác vụ có thể xen kẽ. **Call Stack của một luồng không phải nhật ký đầy đủ của mọi hoạt động toàn hệ thống**. Phải kết hợp với thời điểm, mã request, log, event hoặc distributed trace khi muốn theo dõi tác vụ qua nhiều thành phần.

## 6. Stack trace: đọc đường đi của các lời gọi hàm

### 6.1. Stack trace khác gì với call stack đang chạy?

**Call stack** là chuỗi các frame đang hoạt động của một luồng thực thi tại thời điểm quan sát. **Stack trace/traceback** là bản mô tả chuỗi frame hoặc vị trí lời gọi tại một thời điểm, thường được in khi có ngoại lệ hoặc do trình gỡ lỗi thu thập.

Mỗi frame thường cho biết **tên hàm**, **file**, **số dòng** và đôi khi có **đoạn mã** hoặc vị trí cụ thể. Stack trace giúp trả lời: “Hàm nào gọi hàm nào để cuối cùng đến điểm lỗi?”, nhưng **không tự xác định nguyên nhân gốc**. Dòng bị ném ngoại lệ có thể chỉ là nơi dữ liệu sai bộc lộ; dữ liệu sai có thể đã được tạo từ nhiều bước trước đó.

### 6.2. Ví dụ `KeyError` do thiếu dữ liệu

Lưu mã sau trong file `loi_don.py`:

```python
def doc_gia(sp):
    return sp["gia"]

def thanh_tien(don):
    return doc_gia(don["san_pham"]) * don["so_luong"]

def xu_ly(don):
    return {"tong": thanh_tien(don)}

if __name__ == "__main__":
    print(xu_ly({"san_pham": {}, "so_luong": 2}))
```

Một traceback rút gọn sẽ có dạng:

```text
Traceback (most recent call last):
  File "loi_don.py", line 11, in <module>
    print(xu_ly({"san_pham": {}, "so_luong": 2}))
  File "loi_don.py", line 8, in xu_ly
    return {"tong": thanh_tien(don)}
  File "loi_don.py", line 5, in thanh_tien
    return doc_gia(don["san_pham"]) * don["so_luong"]
  File "loi_don.py", line 2, in doc_gia
    return sp["gia"]
KeyError: 'gia'
```

Trong traceback Python minh họa này, các lời gọi được trình bày từ nơi **gọi ban đầu** tới nơi **ngoại lệ phát sinh**. Dòng cuối chứa loại lỗi `KeyError` và khóa `'gia'` không tồn tại. Cách đọc hữu ích là:

1. **Đọc dòng cuối:** chương trình truy cập một khóa không tồn tại trong dictionary.
2. **Xác định frame xảy ra lỗi:** `doc_gia` dùng `sp["gia"]` ở dòng 2.
3. **Lần ngược về lời gọi:** `thanh_tien` truyền `don["san_pham"]` cho `doc_gia`.
4. **Kiểm tra đầu vào gốc:** trong `xu_ly`, `"san_pham"` là `{}`, nên trường `"gia"` chưa được cung cấp.
5. **Đối chiếu hợp đồng dữ liệu:** trường giá là bắt buộc hay có giá trị mặc định? Việc thiếu trường nên bị chặn ở tầng nào?

Vì dữ liệu đầu vào trong ví dụ thiếu trường bắt buộc, cách sửa cần thống nhất với hợp đồng dữ liệu: bổ sung dữ liệu đầu vào hợp lệ hoặc xác thực và thông báo thiếu trường rõ ràng. Việc thay `sp["gia"]` thành `sp.get("gia", 0)` có thể **che giấu lỗi nhập liệu** và làm tổng tiền sai nếu giá bằng 0 không phải quy tắc nghiệp vụ hợp lệ.

### 6.3. Dùng Call Stack để điều tra sâu hơn

Khi dừng trong `doc_gia` bằng debugger, chọn từng frame:

| Frame | Hàm | Điều cần kiểm tra |
| --- | --- | --- |
| Frame đang dừng | `doc_gia` | `sp == {}`; thao tác nào yêu cầu khóa `gia`? |
| Frame gọi trực tiếp | `thanh_tien` | `don["san_pham"]` có cấu trúc thế nào? |
| Frame bên ngoài | `xu_ly` | Ai tạo `don` và có xác thực dữ liệu trước không? |
| Điểm bắt đầu | `<module>` | Ca chạy hoặc dữ liệu thử nào đã tạo đầu vào thiếu trường? |

Số dòng trong traceback phụ thuộc nội dung file thực tế và có thể khác nếu thêm chú thích hoặc dòng trống. Với phần mềm lớn, cần ưu tiên các frame **thuộc mã dự án** và các ranh giới trao đổi dữ liệu; việc thấy một frame thư viện không đồng nghĩa thư viện là nguyên nhân.

### 6.4. Những giới hạn của stack trace

- Nếu ngoại lệ đã bị `try/except` bắt và xử lý, chương trình có thể không in traceback; cần bật điểm dừng khi ngoại lệ xuất hiện hoặc ghi log phù hợp.
- Trong hệ thống bất đồng bộ, stack trace của một tác vụ có thể không biểu diễn đầy đủ tác vụ đã lên lịch hoặc sự kiện tạo ra nó.
- Khi gọi dịch vụ qua mạng, stack trace phía client thường không chứa stack của server. Phải tra log/trace của cả hai phía bằng cùng mã tương quan.
- Bản build tối ưu, mã minify hoặc thiếu bản đồ nguồn có thể làm vị trí mã ít rõ ràng hơn; trình gỡ lỗi cần cấu hình và ký hiệu phù hợp.

## 7. Lần theo chương trình khi không thể dừng bằng debugger

Không phải lúc nào ta cũng có thể tạm dừng một tiến trình. Khi lỗi xảy ra trên server có nhiều người dùng hoặc một tác vụ chạy ngầm, **logging có cấu trúc** và **tracing** giúp theo dõi chuỗi sự kiện mà không cần điều khiển từng dòng lệnh.

Ví dụ:

```python
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def tinh_don_co_log(ma_don: str, don_gia: int,
                    so_luong: int, ma_giam: str) -> int:
    tong = don_gia * so_luong
    logger.info("order_id=%s stage=before_discount total=%s", ma_don, tong)

    thanh_tien = tong - 10 if ma_giam == "SALE10" else tong
    logger.info("order_id=%s stage=after_discount total=%s",
                ma_don, thanh_tien)
    return thanh_tien


print(tinh_don_co_log("DH-001", 100_000, 2, "SALE10"))
```

Nhờ `order_id`, hai bản ghi có thể được liên kết với cùng một đơn hàng. Bản ghi `before_discount` cho thấy `200000`, còn `after_discount` cho thấy `199990`, giúp khoanh vùng bước phát sinh sai lệch. Log **không phải breakpoint**: chương trình vẫn tiếp tục thực thi, và chỉ các thông tin được ghi mới tồn tại để phân tích.

Đối với hệ thống nhiều dịch vụ, một **distributed trace** thường chứa mã trace, các **span** cho từng thao tác (ví dụ API nhận yêu cầu → dịch vụ đơn hàng → dịch vụ thanh toán), thời gian xử lý và mối quan hệ cha–con giữa các thao tác. Đây là góc nhìn **liên dịch vụ** bổ sung cho call stack của từng tiến trình; trace thường không tự cung cấp toàn bộ giá trị biến cục bộ hoặc nguyên nhân của lỗi logic.

| Công cụ | Khả năng | Giới hạn đáng nhớ |
| --- | --- | --- |
| Breakpoint + debugger | Xem chi tiết giá trị và điều khiển bước thực thi | Làm tạm dừng chương trình; khó dùng trên hệ thống thời gian thực. |
| Stack trace | Thấy đường gọi hàm tới một điểm hoặc một ngoại lệ | Không cho biết đầy đủ các giá trị trước đó hoặc mọi tương tác mạng. |
| Log | Ghi lại diễn biến theo thời gian, hữu ích sau khi lỗi xảy ra | Chỉ quan sát được thông tin đã chọn ghi; có thể gây nhiễu nếu quá nhiều. |
| Distributed trace | Theo dõi một yêu cầu qua các dịch vụ | Cần truyền ngữ cảnh và cấu hình thu thập trace giữa các thành phần. |

Không nên ghi mật khẩu, token, dữ liệu thẻ thanh toán hoặc thông tin cá nhân nhạy cảm vào log hay ảnh chụp debugger. Chỉ ghi những trường cần thiết để xác định vấn đề; quản lý quyền truy cập và thời gian lưu dữ liệu theo yêu cầu hệ thống.

## 8. Quy trình gỡ lỗi có hệ thống

Một quy trình thực hành đáng tin cậy có thể triển khai như sau:

1. **Tái hiện lỗi:** ghi lại đầu vào, thao tác, phiên bản phần mềm, môi trường, kết quả mong đợi và kết quả thực tế. Nếu lỗi xảy ra ngẫu nhiên, thu thập thêm thời gian và log tương ứng.
2. **Thu hẹp phạm vi:** xác định dữ liệu cuối cùng còn đúng, bước đầu tiên bắt đầu sai. Dùng test nhỏ, log hoặc breakpoint gần ranh giới nghi ngờ.
3. **Lập giả thuyết có thể kiểm tra:** ví dụ “`tinh_tien_hang` trả sai” hoặc “`ap_dung_ma` dùng sai công thức phần trăm”.
4. **Quan sát để bác bỏ/xác nhận:** kiểm tra giá trị biến, kiểu dữ liệu, frame gọi và thứ tự bước thực thi. Tránh sửa nhiều nơi trước khi có bằng chứng.
5. **Sửa nguyên nhân:** trong ví dụ giảm giá, sửa quy tắc thành phép nhân với 90% theo chính sách đã thống nhất.
6. **Xác minh lại:** chạy đúng ca lỗi ban đầu, thêm ca thử đầu vào biên và các kiểm thử hồi quy liên quan.
7. **Dọn công cụ tạm:** bỏ `breakpoint()` và các bản ghi debug tạm không còn cần thiết, giữ lại log vận hành có giá trị khi phù hợp.

Đối với tiền bằng số nguyên đồng và quy tắc giảm đúng 10%, có thể sửa ví dụ thành:

```python
def ap_dung_ma(tong: int, ma: str) -> int:
    if ma == "SALE10":
        return tong * 90 // 100
    return tong


assert ap_dung_ma(200_000, "SALE10") == 180_000
assert ap_dung_ma(200_000, "KHONG_CO") == 200_000
```

Công thức sử dụng phép chia nguyên `//` nên có quy tắc làm tròn xuống đối với kết quả không chia hết. Đây là **lựa chọn minh họa**, không phải mặc định cho mọi hệ thống tiền tệ. Với sản phẩm thật, cần xác nhận quy tắc làm tròn, phạm vi áp mã và điều kiện hợp lệ; kiểm thử thêm những trường hợp đó. Việc một `assert` đạt không chứng minh mọi quy tắc đã đúng, chỉ xác nhận các trường hợp vừa kiểm tra.

### 8.1. Khung ghi chép khi gỡ lỗi

| Nội dung | Ghi chép mẫu |
| --- | --- |
| Triệu chứng | `dat_hang(100000, 2, "SALE10")` trả `199990`. |
| Kỳ vọng | Đơn giá × số lượng = 200000; sau giảm 10% còn 180000. |
| Điểm dừng | Trong `ap_dung_ma`, trước `return`. |
| Giá trị quan sát | `tong=200000`, `ma="SALE10"`. |
| Nguyên nhân | Trừ 10 đơn vị thay vì giảm 10 phần trăm. |
| Thay đổi | Tính theo 90% tổng tiền trong ví dụ. |
| Xác minh | Trường hợp có và không có mã giảm giá đạt kỳ vọng. |

Cách ghi này đặc biệt hữu ích khi trao đổi kết quả với đồng đội: người khác có thể hiểu **bằng chứng** và kiểm tra lại cách sửa mà không phải đoán từ ảnh màn hình debug.

## 9. Những sai lầm thường gặp

**Đặt breakpoint quá nhiều:** dừng ở mọi dòng khiến khó tìm bước quan trọng. Hãy bắt đầu từ ranh giới đầu vào/đầu ra, rồi thu hẹp dần vùng nghi ngờ.

**Chỉ nhìn giá trị hiện tại:** một biến đúng tại thời điểm đầu có thể bị thay đổi bởi thao tác về sau. Theo dõi thời điểm gán, thay đổi đối tượng và nguồn dữ liệu.

**Nhìn dòng cuối stack trace rồi sửa ngay:** vị trí ngoại lệ có thể chỉ phát hiện một hợp đồng dữ liệu bị vi phạm từ bước trước. Lần ngược qua các frame và tìm nơi dữ liệu được tạo.

**Lẫn lộn Step Over với bỏ qua thực thi:** Step Over vẫn chạy hàm được gọi; chỉ không bước vào từng dòng của hàm đó trong quá trình quan sát.

**Thêm print liên tục mà không có ngữ cảnh:** log thiếu thời gian, request ID hoặc tên bước khó ghép lại thành một câu chuyện. Dùng thông tin tương quan phù hợp.

**Thấy lỗi biến mất khi debug rồi cho rằng đã sửa:** breakpoint có thể thay đổi timing của chương trình đồng thời. Với lỗi tranh chấp hoặc timeout, cần kiểm tra trong điều kiện sát thực tế hơn.

**Sửa dữ liệu trực tiếp trong debugger rồi quên kiểm thử lại:** việc thay đổi giá trị trong phiên debug có thể chứng minh giả thuyết, nhưng không thay thế việc sửa mã và chạy kiểm thử hồi quy.

## 10. Bài tập thực hành

### Bài 1 — Tìm sai lệch bằng breakpoint

Với chương trình `don_hang.py` ở mục 1, hãy đặt breakpoint trong `ap_dung_ma`, ghi lại `tong`, `ma`, giá trị `tong - 10` và giá trị đúng theo quy tắc 10%. Sau đó thay đổi mã, chạy lại trường hợp `SALE10` và trường hợp không có mã.

*Gợi ý:* Dữ liệu đi vào hàm đã đúng; lỗi nằm ở công thức tính mức giảm. Đừng quên xác nhận chính sách làm tròn nếu mở rộng ví dụ.

### Bài 2 — Chọn lệnh điều khiển luồng

Bạn đang dừng ở `dat_hang` tại dòng gọi `tinh_tien_hang`. Bạn muốn (a) xem chi tiết phép nhân bên trong hàm; (b) chạy hết hàm con mà không xem từng dòng; (c) quay về hàm gọi sau khi đã hiểu hàm con. Hãy chọn Step Into, Step Over, Step Out thích hợp cho từng mục tiêu.

*Đáp án tham khảo:* (a) Step Into; (b) Step Over; (c) Step Out.

### Bài 3 — Đọc traceback

Chạy `loi_don.py` ở mục 6. Hãy xác định loại ngoại lệ, frame phát sinh ngoại lệ, frame tạo đầu vào thiếu trường, và đề xuất một nơi hợp lý để kiểm tra cấu trúc dữ liệu.

*Gợi ý:* `KeyError: 'gia'` trong `doc_gia`; đầu vào `"san_pham": {}` được tạo ở lời gọi `xu_ly`. Hãy xác định hợp đồng dữ liệu trước khi quyết định báo lỗi hay cung cấp mặc định.

### Bài 4 — Biến dùng chung

Vì sao `gio_hang` thay đổi sau thao tác `ban_sao["san_pham"].append("B")` ở mục 4? Hãy dùng debugger xem nội dung hai biến trước và sau lệnh `append`.

*Gợi ý:* Hai tên cùng tham chiếu tới một đối tượng dictionary và danh sách bên trong nó.

### Bài 5 — Chọn công cụ phù hợp

Một lỗi chỉ xuất hiện khi có hàng trăm yêu cầu đặt hàng đồng thời trên server, nhưng lại biến mất khi đặt breakpoint. Bạn sẽ thu thập thông tin gì để điều tra?

*Gợi ý:* Log theo request/order ID, thời gian, kết quả từng bước, trạng thái transaction, thời gian chờ và trace giữa các dịch vụ. Kiểm tra vấn đề đồng thời, retry và trạng thái dùng chung trong môi trường thử nghiệm an toàn.

## 11. Ghi nhớ

**Breakpoint** giúp chọn thời điểm quan sát; **quan sát biến** cho biết chương trình đang xử lý dữ liệu nào; **stack trace** cho thấy chuỗi lời gọi dẫn tới vị trí đang xét; **lần theo luồng thực thi** ghép các quan sát thành diễn biến có nguyên nhân. Sử dụng chúng theo trình tự *tái hiện → giả thuyết → quan sát → khoanh vùng → sửa → kiểm thử lại* sẽ giúp phát hiện lỗi logic, lỗi truyền dữ liệu và lỗi phối hợp giữa các thành phần nhanh hơn, có bằng chứng rõ ràng và dễ trao đổi trong quá trình phát triển phần mềm.
