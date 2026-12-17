# Tách, ghép, chuyển cột thành dòng và chuẩn hóa cấu trúc bảng

## 1. Vì sao cấu trúc bảng ảnh hưởng đến chất lượng BI?

Trong một dự án **Business Intelligence (BI)**, dữ liệu có thể đúng ở từng ô nhưng vẫn khó dùng để tính KPI hoặc dựng dashboard. Chẳng hạn, file bán hàng có mỗi tháng là một cột, tên cửa hàng và mã cửa hàng nằm chung một ô, còn khu vực được lưu trong bảng khác. Nếu cộng hoặc ghép tùy tiện, báo cáo có thể thiếu kỳ, nhân đôi doanh thu hoặc tổng hợp tỷ lệ sai.

**Làm sạch cấu trúc bảng** là quá trình biến đổi cách tổ chức cột và dòng sao cho một giá trị có ý nghĩa rõ, mỗi dòng đại diện cho đúng một đối tượng/sự kiện và các bảng có thể liên kết bằng khóa kiểm soát được. Bốn nhóm thao tác thường gặp là **tách**, **ghép**, **chuyển cột thành dòng (unpivot)** và **chuẩn hóa cấu trúc**.

Bài thuộc chương **Làm sạch dữ liệu** của module `BUSINESS_INTELLIGENCE`. Các nguyên tắc áp dụng khi chuẩn bị dữ liệu cho bảng tính, mô hình dữ liệu và bảng điều khiển trong **Excel, Power BI, Tableau hoặc Looker**. Công cụ có thể khác nhau, nhưng yêu cầu về **độ hạt, khóa, kiểu dữ liệu và đối soát** phải nhất quán.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tách cột**, **tách giá trị thành nhiều dòng**, **ghép cột**, **join bảng**, **append bảng**, **unpivot** và **pivot**.
2. Chọn cấu trúc **bảng rộng** hoặc **bảng dài** phù hợp với mục tiêu phân tích, và xác định độ hạt đầu ra trước khi thao tác.
3. Tách chuỗi có dấu phân cách, làm sạch khoảng trắng và xử lý trường hợp thiếu hoặc dư thành phần.
4. Chuyển nhóm cột tháng/chỉ số thành các dòng có **kỳ báo cáo, tên phép đo và giá trị**, rồi tái cấu trúc để tính KPI.
5. Ghép danh mục vào dữ liệu giao dịch mà không làm nhân bản dòng hoặc mất bản ghi; kiểm tra bằng khóa và tổng kiểm soát.
6. Thực hiện và kiểm thử quy trình bằng giao diện Power Query, mã M hoặc SQL minh họa.

## 2. Bản đồ các thao tác: cùng chữ “ghép” nhưng khác bản chất

| Thao tác | Đầu vào | Đầu ra | Ví dụ | Rủi ro chính |
|---|---|---|---|---|
| **Tách cột** (*split column*) | Một cột chứa nhiều thành phần có quy tắc phân cách | Hai hoặc nhiều cột riêng | `CH01 :: Hà Nội` → mã cửa hàng, thành phố | Tách sai khi dấu phân cách xuất hiện trong dữ liệu hoặc thiếu thành phần. |
| **Tách thành dòng** (*split into rows*) | Một ô chứa danh sách nhiều giá trị | Nhiều dòng cho cùng khóa gốc | `Online;Ưu tiên` → hai nhãn | Chỉ số tiền của dòng gốc bị lặp và cộng hai lần. |
| **Ghép cột** (*concatenate/merge columns*) | Nhiều cột của **cùng một dòng** | Một cột chuỗi hoặc giá trị kết hợp | Mã vùng và mã cửa hàng → mã hiển thị | Mất nghĩa hoặc tạo chuỗi khó tách ngược. |
| **Ghép bảng** (*join/merge queries*) | Hai bảng liên kết bằng khóa | Cột bổ sung, có thể thêm/mất dòng tùy quan hệ và loại join | Bảng doanh thu + danh mục vùng | Khóa trùng ở bảng tra cứu làm **fanout**, tăng tổng tiền. |
| **Nối bảng** (*append/union*) | Nhiều bảng có các dòng cùng ý nghĩa | Thêm dòng theo chiều dọc | Doanh số tháng 1 + doanh số tháng 2 | Trùng kỳ, lệch kiểu cột, cùng dữ liệu bị nạp lặp. |
| **Unpivot** | Nhiều cột thuộc tính/kỳ cùng loại | Cột nhãn thuộc tính + cột giá trị và nhiều dòng | `dt_2026_01`, `dt_2026_02` → tháng và doanh thu | Lẫn loại chỉ số, mất cột định danh hoặc gộp sai dữ liệu. |
| **Pivot** | Cột nhãn thuộc tính và giá trị | Các nhãn thành nhiều cột | `metric=dt/don` → cột doanh thu và số đơn | Cùng khóa có nhiều giá trị nên cần quy tắc tổng hợp hoặc kiểm tra lỗi. |

**Unpivot thay đổi hình dạng bảng**, không tự làm sạch dữ liệu sai. **Join thêm thông tin từ bảng khác**, không phải nối hai chuỗi. **Append thêm dòng**, không tự kiểm tra trùng lặp. Việc gọi đúng thao tác giúp xác định được kỳ vọng số dòng và cách kiểm thử.

## 3. Thiết kế trước khi biến đổi: độ hạt, khóa và kiểu dữ liệu

### 3.1. Độ hạt (*grain*) là hợp đồng của mỗi dòng

Hãy hỏi: **“Một dòng sau khi làm sạch đại diện cho điều gì?”** Ví dụ:

- **Nguồn rộng:** một dòng cho **một cửa hàng**, chứa nhiều tháng.
- **Bảng dài đích:** một dòng cho **một cửa hàng × một tháng**.
- **Bảng danh mục:** một dòng cho **một cửa hàng** với tên và vùng được chuẩn hóa.
- **Bảng giao dịch chi tiết:** một dòng cho **một dòng sản phẩm trong đơn**; không được coi là cùng độ hạt với một dòng đơn hàng.

Nếu một dòng đầu ra cần chứa `MaCH` và `Ky`, tổ hợp hai trường phải **duy nhất** trong phạm vi dữ liệu đã chốt (trừ khi có chiều bổ sung được định nghĩa rõ). Tên hiển thị như “Hà Nội” không phải khóa ổn định thay cho mã cửa hàng.

### 3.2. Đặt tiêu chuẩn cấu trúc và chất lượng trước khi sửa

| Thành phần | Quy tắc cần chốt | Ví dụ |
|---|---|---|
| Khóa nghiệp vụ | Bắt buộc, ổn định và duy nhất ở đúng độ hạt | `MaCH` cho danh mục; `MaCH + Ky` cho bảng tháng. |
| Cột định danh | Không bị unpivot hoặc làm mất khi tách | Mã cửa hàng, thành phố, mã nguồn. |
| Kỳ và múi giờ | Kỳ tháng có kiểu dữ liệu nhất quán | `2026-01-01` là ngày đầu tháng, không phải chuỗi tùy ý. |
| Giá trị tiền | Số, đơn vị và dấu đúng quy tắc | Doanh thu minh họa dùng VND, không phải nghìn VND. |
| Số lượng | Kiểu nguyên nếu là số đơn | 240 đơn; không thể có 240,5 đơn. |
| Giá trị trống | Phân biệt chưa có dữ liệu với thực tế bằng 0 | `null` không đồng nghĩa 0 doanh thu. |
| Dữ liệu nguồn | Có thể truy vết phiên bản/tệp, kỳ nhận và phép biến đổi | Tên tệp, `run_id`, thời điểm chốt. |
| Tổng hợp | Có phép kiểm chứng trước/sau | Tổng doanh thu theo đúng tập cửa hàng và tháng không đổi khi chỉ reshape. |

**Quy tắc vàng:** giữ một bản dữ liệu nguồn hoặc vùng staging có thể tái lập, biến đổi theo các bước đặt tên rõ ràng và ghi lại quyết định sửa/loại. Không sửa tay những ô “trông có vẻ sai” mà không có quy tắc hoặc bằng chứng.

## 4. Tình huống xuyên suốt: file doanh số dạng rộng

Một nhóm bán lẻ giả định gửi bảng Excel tổng hợp số liệu tháng 01 và 02 năm 2026. Mỗi dòng là một cửa hàng; thông tin điểm bán nằm trong một ô; các cột doanh thu và số đơn lặp lại theo tháng.

**Bảng A — doanh số nguồn** (doanh thu tính bằng **VND**):

| DiemBan | dt_2026_01 | dt_2026_02 | don_2026_01 | don_2026_02 |
|---|---:|---:|---:|---:|
| CH01 :: Hà Nội | 120.000.000 | 150.000.000 | 240 | 250 |
| CH02 :: Đà Nẵng | 80.000.000 | 90.000.000 | 160 | 150 |

**Bảng B — danh mục vùng**:

| MaCH | Vung |
|---|---|
| CH01 | Bắc |
| CH02 | Trung |

Giả định đầu vào đã được kiểm tra đủ kỳ, không có dòng cửa hàng trùng, số tiền là giá trị vận hành đã thống nhất giữa các nhóm (không tự động là doanh thu kế toán), và mỗi cột tháng tương ứng đúng một kỳ lịch. Dấu phân cách **`::`** là quy ước được xác nhận của trường `DiemBan`.

### 4.1. Đích cần đạt

Nhóm BI muốn tính **doanh thu theo tháng/cửa hàng**, **số đơn theo tháng/cửa hàng** và **giá trị trung bình mỗi đơn**. Bảng số liệu đích cần có:

| MaCH | Ky | DoanhThuVND | SoDon |
|---|---|---:|---:|
| CH01 | 2026-01 | 120.000.000 | 240 |
| CH01 | 2026-02 | 150.000.000 | 250 |
| CH02 | 2026-01 | 80.000.000 | 160 |
| CH02 | 2026-02 | 90.000.000 | 150 |

Độ hạt đích là **một cửa hàng × một tháng**. Bảng danh mục vẫn giữ một dòng cho mỗi `MaCH`:

| MaCH | ThanhPho | Vung |
|---|---|---|
| CH01 | Hà Nội | Bắc |
| CH02 | Đà Nẵng | Trung |

Trong mô hình BI dạng **star schema**, bảng số liệu tháng (fact) thường giữ `MaCH` làm khóa liên kết, còn tên cửa hàng/thành phố/vùng nằm ở bảng chiều (dimension) để tránh nhập lại nhãn nhiều lần. Một bảng ghép phẳng vẫn có thể hữu ích cho tác vụ xuất Excel đơn giản, nhưng cần kiểm soát trùng khóa và lịch sử danh mục.

### 4.2. Các con số kiểm soát trước khi thao tác

```text
Doanh thu tháng 01 = 120.000.000 + 80.000.000 = 200.000.000 VND
Doanh thu tháng 02 = 150.000.000 + 90.000.000 = 240.000.000 VND
Tổng doanh thu 2 tháng = 440.000.000 VND

Số đơn tháng 01 = 240 + 160 = 400
Số đơn tháng 02 = 250 + 150 = 400
Tổng số đơn 2 tháng = 800

Giá trị trung bình mỗi đơn toàn kỳ = 440.000.000 / 800 = 550.000 VND/đơn
```

Những tổng trên là **giá trị kỳ vọng bất biến** qua thao tác tách, unpivot và ghép danh mục, vì ví dụ không có biến đổi nghiệp vụ làm tăng/giảm doanh thu hoặc số đơn.

## 5. Tách cột: từ một ô thành các thành phần có nghĩa

### 5.1. Tách trường `DiemBan`

Quy tắc minh họa:

1. Tìm dấu phân cách **`::`**.
2. Lấy phần **bên trái** làm mã cửa hàng `MaCH`.
3. Lấy phần **bên phải** làm `ThanhPho`.
4. Loại bỏ khoảng trắng ở đầu/cuối hai giá trị (*trim*).
5. Kiểm tra mã không rỗng, phù hợp định dạng mong đợi và mỗi cửa hàng có một mã ổn định.

| Trước tách | MaCH sau trim | ThanhPho sau trim |
|---|---|---|
| CH01 :: Hà Nội | CH01 | Hà Nội |
| CH02 :: Đà Nẵng | CH02 | Đà Nẵng |

Trong **Excel Power Query**, chọn cột → **Split Column → By Delimiter** → chọn dấu `::`, đặt **split at left-most delimiter** nếu chỉ được phép một dấu; sau đó áp dụng **Transform → Format → Trim** và đổi tên cột. Tên nút có thể khác nhẹ theo phiên bản công cụ, nhưng quy tắc phân tách phải được giữ cố định.

### 5.2. Các ngoại lệ cần kiểm soát

| Dữ liệu nguồn | Vấn đề | Cách xử lý có kiểm soát |
|---|---|---|
| `CH01::Hà Nội` | Không có khoảng trắng | Trim vẫn cho đúng giá trị. |
| `CH01 ::` | Thiếu tên thành phố | Tách được mã; đánh dấu thiếu thuộc tính, không tự điền “Hà Nội”. |
| `:: Đà Nẵng` | Thiếu mã cửa hàng | Không dùng làm khóa join; cách ly để đối soát. |
| `CH01 :: Hà Nội :: CN A` | Thừa dấu phân cách | Phải có quy tắc rõ: chỉ tách dấu đầu, hay ba thành phần? Không đoán. |
| `CH01 - Hà Nội` | Sai mẫu định dạng | Đánh dấu ngoại lệ định dạng hoặc dùng mapping được chủ dữ liệu duyệt. |
| Giá trị `null` | Không có dữ liệu | Giữ `null`/trạng thái thiếu, tránh chuỗi “null” giả. |

Nếu dữ liệu CSV có dấu phân cách nằm **bên trong chuỗi được trích dẫn**, phải dùng bộ đọc CSV tuân thủ quy tắc quote/escape, thay vì tách đơn giản mọi dấu phẩy. Với dữ liệu gồm số điện thoại, ngày tháng hoặc số thập phân theo locale, cần phân biệt dấu phân cách dữ liệu với ký hiệu thuộc giá trị.

### 5.3. Ghép cột trở lại khi cần tạo nhãn hiển thị

Đôi lúc báo cáo cần nhãn “CH01 — Hà Nội”. Có thể kết hợp `MaCH` và `ThanhPho` thành một cột **chỉ để hiển thị**, nhưng nên **giữ nguyên hai cột gốc**. Ghép thiếu dấu phân cách hoặc không xử lý `null` có thể tạo giá trị mơ hồ:

```text
MaCH + " — " + ThanhPho
CH01 + " — " + Hà Nội => "CH01 — Hà Nội"
```

Không dùng nhãn ghép làm khóa chính nếu hai thành phần có thể thay đổi hoặc dấu phân cách xuất hiện trong chính dữ liệu. Trường hợp cần khóa kỹ thuật, phải thiết kế cơ chế tạo khóa ổn định và không va chạm; nối chuỗi tùy tiện không đủ bảo đảm duy nhất.

## 6. Tách một ô thành nhiều dòng: tránh nhân đôi số tiền

Ngoài tách **cột**, một file có thể lưu **danh sách giá trị trong cùng một ô**. Ví dụ:

| DonHang | Nhan | DoanhThuVND |
|---|---|---:|
| DH01 | Online;Ưu tiên | 1.200.000 |
| DH02 | Cửa hàng | 800.000 |

Nếu tách `Nhan` theo dấu **`;`** thành **nhiều dòng**, ta được:

| DonHang | Nhan | DoanhThuVND |
|---|---|---:|
| DH01 | Online | 1.200.000 |
| DH01 | Ưu tiên | 1.200.000 |
| DH02 | Cửa hàng | 800.000 |

Số dòng tăng từ **2 lên 3**. Nếu cộng `DoanhThuVND` trên bảng đã mở rộng, kết quả là **3.200.000 VND**, trong khi doanh thu theo **đơn duy nhất** ở nguồn là **2.000.000 VND**. Lỗi không nằm ở phép cộng mà ở việc thay đổi **độ hạt**: một dòng mới đại diện cho **một cặp đơn–nhãn**, chứ không còn là một đơn.

### 6.1. Cách thiết kế đúng với thuộc tính nhiều giá trị

Giữ bảng đơn ở độ hạt **một dòng/đơn** và đưa nhãn vào bảng quan hệ riêng:

**fact_order**

| DonHang | DoanhThuVND |
|---|---:|
| DH01 | 1.200.000 |
| DH02 | 800.000 |

**bridge_order_tag**

| DonHang | Nhan |
|---|---|
| DH01 | Online |
| DH01 | Ưu tiên |
| DH02 | Cửa hàng |

Nếu cần báo cáo doanh thu theo nhãn, phải giải thích rõ: một đơn có thể xuất hiện ở **nhiều nhãn**, vì vậy cộng doanh thu các nhãn không nhất thiết bằng doanh thu toàn công ty. Nếu yêu cầu các phần phải cộng lại đúng tổng, cần **quy tắc phân bổ** (ví dụ trọng số hợp lệ có tổng bằng 1 cho mỗi đơn), được nghiệp vụ phê duyệt trước khi áp dụng; không tự chia đều vì thuận tiện.

## 7. Ghép bảng: join khác với append

### 7.1. Ghép để bổ sung thuộc tính bằng khóa (*join*)

Để thêm vùng vào bảng tháng, ghép theo `MaCH` với danh mục. Các kiểu phổ biến:

| Loại join | Kết quả | Tình huống |
|---|---|---|
| **Left outer** | Giữ mọi dòng bên trái; thêm thuộc tính bên phải nếu tìm được khóa. | Bảo toàn các dòng doanh số để kiểm tra danh mục thiếu. |
| **Inner** | Chỉ giữ những dòng khớp ở cả hai phía. | Khi đã xác nhận mọi khóa phải khớp và loại ngoài phạm vi là chủ đích. |
| **Full outer** | Giữ dòng từ cả hai phía, có thể có giá trị `null` khi không khớp. | Đối soát khóa chưa có danh mục và danh mục chưa có giao dịch. |
| **Anti join** | Giữ những dòng **không tìm được** khóa khớp. | Tạo danh sách `MaCH` thiếu trong bảng danh mục. |

**Chọn left join không tự bảo đảm số dòng giữ nguyên**. Nếu danh mục chứa **hai dòng có cùng `MaCH=CH01`**, mỗi dòng fact của CH01 có thể khớp cả hai, làm doanh thu CH01 bị nhân đôi khi tổng hợp.

Trong ví dụ, CH01 có **270.000.000 VND** qua hai tháng, CH02 có **170.000.000 VND**. Nếu join danh mục có hai dòng CH01 và một dòng CH02, bảng phẳng sau join có thể tăng từ **4 lên 6 dòng** và tổng doanh thu thành:

```text
270.000.000 × 2 + 170.000.000 = 710.000.000 VND (SAI)
Đúng trước/sau join phải là       440.000.000 VND
Phần bị nhân thừa là               270.000.000 VND
```

Vì vậy, trước khi join cần:

1. Xác minh bảng danh mục có **khóa duy nhất** ở độ hạt cần ghép.
2. Kiểm tra tỉ lệ khóa khớp, khóa không khớp, khóa trống và bản ghi nhiều-kết-quả.
3. Đo **số dòng, số khóa và tổng tiền** trước/sau ghép.
4. Nếu danh mục quản lý **lịch sử thay đổi theo thời gian**, join bằng khóa và **khoảng hiệu lực** phù hợp kỳ báo cáo; không tự lấy dòng bất kỳ.
5. Chỉ chấp nhận trường hợp nhiều-nhiều nếu mô hình có **bảng cầu nối/định nghĩa phân bổ** được duyệt.

### 7.2. Append để cộng thêm các kỳ theo chiều dọc

Nếu nhận hai bảng **cùng cấu trúc**:

| Nguồn | MaCH | Ky | DoanhThuVND |
|---|---|---|---:|
| Tệp 01/2026 | CH01 | 2026-01 | 120.000.000 |
| Tệp 02/2026 | CH01 | 2026-02 | 150.000.000 |

Ta có thể dùng **Append Queries** hoặc SQL `UNION ALL` để nối các dòng. Cần chuẩn hóa **tên cột, kiểu dữ liệu, tiền tệ, độ hạt, đơn vị và quy tắc kỳ** trước khi append. Nếu cùng tệp được nạp hai lần hoặc một kỳ xuất hiện ở hai nguồn, `UNION ALL` sẽ không tự loại trùng.

**Join** thường thêm cột theo khóa; **append** thường thêm dòng theo cùng cấu trúc. Hai phép này không thể thay thế cho nhau.

## 8. Unpivot: chuyển bảng rộng thành bảng dài

### 8.1. Vì sao bảng rộng khó bảo trì?

Bảng nguồn có cột `dt_2026_01`, `dt_2026_02` rồi tháng 03 lại thêm `dt_2026_03`. Khi tháng mới xuất hiện, nhiều biểu đồ và công thức phải sửa để chọn cột. Việc lọc **theo tháng** hoặc so xu hướng trên cùng một trục thời gian cũng khó hơn vì tháng nằm trong **tên cột**, không phải giá trị của một trường.

**Unpivot** đưa tên cột vào một cột thuộc tính (*attribute*) và giá trị tương ứng vào một cột giá trị (*value*). Các cột định danh giữ nguyên.

### 8.2. Bước 1 — Unpivot bốn cột phép đo theo tháng

Sau khi tách `DiemBan` thành `MaCH` và `ThanhPho`, chọn bốn cột doanh thu/số đơn để unpivot; giữ hai cột định danh:

| MaCH | ThuocTinh | GiaTri |
|---|---|---:|
| CH01 | dt_2026_01 | 120.000.000 |
| CH01 | dt_2026_02 | 150.000.000 |
| CH01 | don_2026_01 | 240 |
| CH01 | don_2026_02 | 250 |
| CH02 | dt_2026_01 | 80.000.000 |
| CH02 | dt_2026_02 | 90.000.000 |
| CH02 | don_2026_01 | 160 |
| CH02 | don_2026_02 | 150 |

Hai dòng cửa hàng × bốn cột được chọn tạo ra **tám dòng thuộc tính–giá trị**. Không suy ra rằng có tám đơn hàng hoặc tám giao dịch: **mỗi dòng lúc này là một cửa hàng × tên phép đo × kỳ**.

### 8.3. Bước 2 — Tách tên thuộc tính thành loại chỉ số và kỳ

Quy ước nguồn trong ví dụ: `dt_YYYY_MM` và `don_YYYY_MM`. Dùng phép tách theo dấu **`_` đầu tiên** để được:

| ThuocTinh | LoaiChiSo | Ky |
|---|---|---|
| dt_2026_01 | dt | 2026-01 |
| don_2026_01 | don | 2026-01 |
| dt_2026_02 | dt | 2026-02 |
| don_2026_02 | don | 2026-02 |

**Không tách tất cả dấu gạch dưới rồi bỏ mất một phần kỳ.** Với quy ước cụ thể này, `dt` và `don` là mã chỉ số, còn `2026_01` là một chuỗi cấu thành kỳ cần đổi sang kiểu **date** tương ứng ngày đầu tháng (ví dụ 01/01/2026). Nếu nguồn có tên chỉ số chứa dấu gạch dưới, cần một quy tắc phân tích tên cột khác được ghi thành tài liệu.

### 8.4. Bước 3 — Pivot loại chỉ số thành hai cột giá trị

Sau unpivot và tách nhãn, ta có một dòng cho mỗi `MaCH × Ky × LoaiChiSo`. **Pivot** `LoaiChiSo` thành hai cột **DoanhThuVND** và **SoDon**, với khóa dòng là `MaCH × Ky`:

| MaCH | Ky | DoanhThuVND | SoDon |
|---|---|---:|---:|
| CH01 | 2026-01 | 120.000.000 | 240 |
| CH01 | 2026-02 | 150.000.000 | 250 |
| CH02 | 2026-01 | 80.000.000 | 160 |
| CH02 | 2026-02 | 90.000.000 | 150 |

Số dòng chuyển từ **8 dòng attribute/value** về **4 dòng cửa hàng–tháng**; số tiền và số đơn phải giữ nguyên. Trong Power Query, có thể dùng **Transform → Pivot Column** chọn `LoaiChiSo`, giá trị `GiaTri`. Nếu một cặp `MaCH, Ky, LoaiChiSo` có nhiều dòng, hãy **phát hiện trùng và tìm nguyên nhân trước khi chọn hàm Sum**; cộng tự động có thể che việc nạp lặp.

### 8.5. Con đường thay thế: unpivot hai nhóm rồi join

Cũng có thể unpivot riêng **các cột doanh thu** thành `MaCH, Ky, DoanhThuVND` và riêng **các cột số đơn** thành `MaCH, Ky, SoDon`, sau đó join **một-một** theo `MaCH + Ky`. Cách này dễ giữ kiểu số tiền và kiểu số lượng riêng, nhưng phải kiểm tra:

- Hai nhóm đều có đúng tập cửa hàng và kỳ mong đợi.
- Mỗi nhóm có duy nhất một dòng cho mỗi `MaCH + Ky`.
- Dùng loại join phù hợp để phát hiện kỳ thiếu; **inner join** có thể lặng lẽ loại một kỳ chỉ có ở một phía.
- Không lấy số 0 thay cho giá trị bị thiếu nếu chưa có quy tắc được phê duyệt.

Hai cách làm là **các phương án thay thế**, không thực hiện chồng cả hai lên cùng bảng.

## 9. Thực hiện bằng Power Query (Excel hoặc Power BI)

### 9.1. Các bước thao tác trên giao diện

1. **Get Data** từ tệp Excel/CSV đã được phép sử dụng; chọn bảng dữ liệu nguồn và đặt tên query.
2. Kiểm tra tiêu đề cột, kiểu số và đơn vị; lưu/đối chiếu số lượng dòng cùng tổng tiền từng cột tháng.
3. **Split Column → By Delimiter** trên `DiemBan` theo `::`, tạo `MaCH` và `ThanhPho`.
4. **Trim/Clean** khoảng trắng, kiểm tra mã cửa hàng không rỗng và không bị tách nhiều thành phần ngoài dự kiến.
5. Chọn rõ **bốn cột phép đo** và chạy **Unpivot Columns**. Giữ `MaCH`, `ThanhPho` là cột định danh.
6. Từ `ThuocTinh`, tạo **LoaiChiSo** (dt/don) và **Ky** (kiểu ngày). Kiểm tra mã chỉ số và định dạng kỳ hợp lệ.
7. **Pivot Column** `LoaiChiSo` để có cột doanh thu và số đơn; đảm bảo không trùng tổ hợp khóa.
8. Đổi tên, đặt đúng kiểu số VND/nguyên cho số đơn và kiểm tra **4 dòng, 2 cửa hàng, 2 kỳ**.
9. **Merge Queries** với danh mục vùng theo `MaCH` đã chuẩn hóa; kiểm tra bảng danh mục duy nhất và các mã không khớp.
10. **Close & Load** vào bảng tính hoặc mô hình Power BI sau khi số đếm/tổng tiền đạt; hiển thị kỳ dữ liệu và thời điểm làm mới.

Trong Power Query, **Unpivot Other Columns** phù hợp khi các cột định danh được định nghĩa chắc chắn và mọi cột mới còn lại đều là phép đo; nếu nguồn bất ngờ thêm cột `GhiChu`, cách này có thể biến ghi chú thành dữ liệu chỉ số. Với luồng sản xuất, cần quy tắc kiểm tra schema hoặc danh sách cột phép đo dựa trên mẫu tên được duyệt.

### 9.2. Ví dụ mã Power Query M có thể tái tạo

Đoạn mã dùng **dữ liệu minh họa tự tạo**, không cần kết nối tệp bên ngoài. Trong Excel/Power BI Power Query, tạo query trống và mở **Advanced Editor** để kiểm tra. Khi thay bằng dữ liệu thật, phải dùng đúng tên cột, quy tắc khóa và kiểu dữ liệu của nguồn.

~~~powerquery
let
    Nguon = #table(
        {"DiemBan", "dt_2026_01", "dt_2026_02",
         "don_2026_01", "don_2026_02"},
        {
            {"CH01 :: Hà Nội", 120000000, 150000000, 240, 250},
            {"CH02 :: Đà Nẵng", 80000000, 90000000, 160, 150}
        }
    ),

    TachDiemBan = Table.SplitColumn(
        Nguon,
        "DiemBan",
        Splitter.SplitTextByDelimiter("::", QuoteStyle.Csv),
        {"MaCH", "ThanhPho"}
    ),
    ChuanHoaChu = Table.TransformColumns(
        TachDiemBan,
        {{"MaCH", Text.Trim, type text},
         {"ThanhPho", Text.Trim, type text}}
    ),

    CotChiSo = {"dt_2026_01", "dt_2026_02",
                "don_2026_01", "don_2026_02"},
    Dai = Table.Unpivot(ChuanHoaChu, CotChiSo,
                        "ThuocTinh", "GiaTri"),
    ThemLoai = Table.AddColumn(
        Dai, "LoaiChiSo",
        each Text.BeforeDelimiter([ThuocTinh], "_"), type text
    ),
    ThemKy = Table.AddColumn(
        ThemLoai, "Ky",
        each let
            p = Text.Split(Text.AfterDelimiter([ThuocTinh], "_"), "_")
        in #date(Number.FromText(p{0}), Number.FromText(p{1}), 1),
        type date
    ),
    BoThuocTinh = Table.RemoveColumns(ThemKy, {"ThuocTinh"}),

    // Chỉ pivot khi mỗi MaCH + Ky + LoaiChiSo là duy nhất.
    RongTheoChiSo = Table.Pivot(
        BoThuocTinh, {"dt", "don"}, "LoaiChiSo", "GiaTri"
    ),
    DoiTen = Table.RenameColumns(
        RongTheoChiSo,
        {{"dt", "DoanhThuVND"}, {"don", "SoDon"}}
    ),
    DoiKieu = Table.TransformColumnTypes(
        DoiTen,
        {{"DoanhThuVND", type number}, {"SoDon", Int64.Type}}
    ),

    DanhMucVung = #table(
        {"MaCH", "Vung"},
        {{"CH01", "Bắc"}, {"CH02", "Trung"}}
    ),
    GhepVung = Table.NestedJoin(
        DoiKieu, {"MaCH"}, DanhMucVung, {"MaCH"},
        "DanhMuc", JoinKind.LeftOuter
    ),
    MoRongVung = Table.ExpandTableColumn(
        GhepVung, "DanhMuc", {"Vung"}, {"Vung"}
    )
in
    MoRongVung
~~~

Kết quả của query minh họa có **4 dòng**, cột `MaCH`, `ThanhPho`, `Ky` (date), `DoanhThuVND`, `SoDon` và `Vung`. Cột vùng lặp theo tháng vì đầu ra đang là **bảng phẳng để minh họa phép merge**. Nếu xây mô hình sao trong Power BI, có thể giữ bảng fact không chứa `ThanhPho`, `Vung`, rồi tạo bảng chiều cửa hàng và quan hệ một-nhiều trên khóa `MaCH`.

**Giới hạn của đoạn mã:** danh sách cột tháng được ghi tường minh, chưa có cơ chế kiểm tra schema mới, dữ liệu thiếu kỳ, mốc cập nhật hay bảng danh mục bị trùng. Power Query có thể bỏ qua một số giá trị `null` khi unpivot tùy cách thức và bước xử lý; vì vậy không nên dùng **số dòng sau unpivot** làm bằng chứng đầy đủ nếu chưa so tập cặp cửa hàng–kỳ và danh sách kỳ yêu cầu. Với dữ liệu thật, kiểm tra ngoại lệ trước khi công bố.

## 10. Cách viết tương đương bằng SQL

Trong kho dữ liệu đã có các trường được tách `MaCH` và `ThanhPho`, nếu chỉ có hai tháng cố định, có thể dùng **`UNION ALL`** để tạo bảng dài thay cho unpivot theo tên thuộc tính. Ví dụ cú pháp **PostgreSQL** (giả định bảng `sales_wide_clean` đã có kiểu số đúng):

~~~sql
WITH sales_monthly AS (
    SELECT
        MaCH,
        DATE '2026-01-01' AS Ky,
        dt_2026_01 AS DoanhThuVND,
        don_2026_01 AS SoDon
    FROM sales_wide_clean

    UNION ALL

    SELECT
        MaCH,
        DATE '2026-02-01' AS Ky,
        dt_2026_02 AS DoanhThuVND,
        don_2026_02 AS SoDon
    FROM sales_wide_clean
)
SELECT
    MaCH, Ky, DoanhThuVND, SoDon
FROM sales_monthly
ORDER BY MaCH, Ky;
~~~

`UNION ALL` **giữ các dòng**, không tự loại trùng; nó cũng không thay thế việc chuẩn hóa tên cột nguồn. Nếu dữ liệu trải qua hàng trăm tháng, cách viết tường minh phải cập nhật liên tục và dễ bị quên kỳ. Khi đó nên ưu tiên cấu trúc nguồn dạng dài, quá trình tự động hóa có kiểm soát schema hoặc tính năng unpivot được hỗ trợ bởi nền tảng đích.

Trong một mô hình lớn, tránh làm lại các phép split/unpivot khác nhau ở nhiều dashboard. Nên thực hiện tại **tầng chuẩn hóa dữ liệu hoặc semantic model dùng chung**, lưu phiên bản và kiểm thử để Excel, Power BI, Tableau và Looker có cùng ý nghĩa.

## 11. “Chuẩn hóa cấu trúc bảng” cần hiểu đúng ở hai lớp

### 11.1. Chuẩn hóa dữ liệu dạng ô và bảng (*tidy structure*)

Một bảng thuận tiện cho phân tích thường có:

1. **Mỗi cột là một biến**: `MaCH`, `Ky`, `DoanhThuVND`, `SoDon`.
2. **Mỗi dòng là một quan sát ở độ hạt thống nhất**: một cửa hàng × một tháng.
3. **Mỗi ô chứa một giá trị cho biến đó**: không đưa danh sách mã/nhiều tháng vào cùng ô nếu còn cần phân tích từng phần.
4. **Cột có kiểu và đơn vị nhất quán**: không trộn VND với triệu VND hoặc ngày với chuỗi tự do.

Không phải bảng rộng luôn “sai”: bảng rộng phù hợp cho **trình bày** hoặc một số tính toán. Nhưng để làm nguồn cho trục thời gian và các chiều lọc trong BI, bảng dài có kỳ rõ ràng thường dễ mở rộng hơn.

### 11.2. Chuẩn hóa quan hệ và mô hình phân tích

Khi nói về **normalization** trong cơ sở dữ liệu quan hệ, mục tiêu còn là giảm phụ thuộc và dư thừa không cần thiết, tránh bất nhất khi cập nhật. Ví dụ, nếu tên thành phố và vùng lặp ở mỗi dòng doanh thu tháng, một lần chuyển vùng của cửa hàng có thể khiến nhiều dòng cũ bị sửa không thống nhất.

Đối với BI, thiết kế phổ biến là **mô hình sao**:

~~~mermaid
flowchart LR
    A["dim_store: MaCH, ThanhPho, Vung"] --> C["fact_store_month: MaCH, Ky, DoanhThuVND, SoDon"]
    B["dim_date: Ky, Thang, Nam"] --> C
    C --> D["Semantic measures & KPI"]
    D --> E["Excel / Power BI / Tableau / Looker"]
~~~

**fact_store_month** giữ các giá trị cộng được theo cửa hàng và kỳ; **dim_store** giữ thuộc tính để lọc/nhóm; **dim_date** có thể chuẩn hóa lịch, năm tài chính, quý và các kỳ. Đây là mô hình khái niệm, không bắt buộc phải tạo bảng ngày riêng cho mọi tập dữ liệu nhỏ.

Mô hình sao **không đồng nghĩa chuẩn hóa quan hệ đến dạng chuẩn cao nhất**: bảng chiều trong BI đôi khi cố ý gộp nhiều thuộc tính để truy vấn dễ hiểu và hiệu quả hơn. Chọn cấu trúc theo nhu cầu phân tích, bảo đảm khóa, lịch sử thay đổi và quy tắc dữ liệu rõ ràng.

### 11.3. Trường hợp danh mục đổi vùng theo thời gian

Nếu CH01 chuyển từ vùng Bắc sang vùng khác vào tháng 02, phải xác định KPI theo **vùng hiện tại** hay **vùng tại thời điểm phát sinh**. Join bảng chiều chỉ theo `MaCH` sẽ lấy một vùng hiện tại và có thể làm báo cáo tháng cũ đổi nhóm. Với báo cáo lịch sử theo vùng tại thời điểm phát sinh, cần bảng chiều lưu lịch sử có **ngày hiệu lực** và phép nối theo khóa + kỳ phù hợp.

Đây là vấn đề mô hình hóa lịch sử, không thể giải quyết chỉ bằng cách trim hoặc unpivot.

## 12. Kiểm tra kết quả và khả năng truy vết

### 12.1. Bộ kiểm thử tối thiểu cho tình huống

| Kiểm tra | Kỳ vọng | Nếu sai nên kiểm tra |
|---|---|---|
| Số cửa hàng nguồn | **2** | Dòng rỗng, mã trùng, thiếu hoặc tách sai. |
| Số kỳ được hỗ trợ | **2**: 2026-01 và 2026-02 | Tên cột mới hoặc thiếu kỳ, lỗi phân tích ngày. |
| Dòng fact sau chuyển đổi | **4** | Thừa/trùng cửa hàng–tháng, bỏ kỳ khi unpivot/pivot. |
| Khóa fact duy nhất | **4 cặp MaCH–Ky khác nhau** | Pivot gộp dữ liệu, join nhiều-nhiều hoặc nguồn trùng. |
| Tổng doanh thu tháng 01 | **200.000.000 VND** | Lấy sai cột, đổi đơn vị, rơi/nhân dòng. |
| Tổng doanh thu tháng 02 | **240.000.000 VND** | Lấy sai cột, đổi đơn vị, rơi/nhân dòng. |
| Tổng doanh thu toàn kỳ | **440.000.000 VND** | Join fanout, append trùng hoặc thiếu dòng. |
| Tổng số đơn | **800** | Gộp sai chỉ số hoặc nhân dòng khi join. |
| Giá trị đơn trung bình toàn kỳ | **550.000 VND/đơn** | Lấy trung bình các tỷ lệ hoặc các mức trung bình nhóm sai trọng số. |
| Khóa danh mục `MaCH` | Duy nhất, **không có mã fact chưa khớp** | Danh mục thiếu/trùng hoặc chuỗi khóa chưa trim/chuẩn hóa. |

Chỉ số **giá trị trung bình mỗi đơn** phải tính từ hai số đo thành phần:

```text
AOV toàn kỳ = SUM(DoanhThuVND) / SUM(SoDon)
             = 440.000.000 / 800
             = 550.000 VND/đơn
```

Không nên tạo cột AOV từng tháng rồi lấy trung bình không trọng số để tính AOV cho vùng hoặc cho toàn kỳ khi số đơn từng nhóm khác nhau. Với tập dữ liệu lớn hơn, kiểm tra tổng tử số và tổng mẫu số theo đúng tập đơn hợp lệ và kỳ.

### 12.2. Kiểm thử tình huống biên

- **Thiếu dữ liệu:** một ô `dt_2026_02` là null. Bảng có thể bị thiếu một dòng trung gian sau unpivot; phải kiểm tra **tập cặp MaCH–Ky mong đợi**, không ngầm biến null thành 0.
- **Tháng bổ sung:** xuất hiện `dt_2026_03` nhưng chưa có `don_2026_03`; cần phát hiện **cặp chỉ số thiếu**, không công bố giả là số đơn 0.
- **Cột sai tên:** `DT-2026-03` khác quy ước `dt_YYYY_MM`; phải chặn hoặc đưa vào danh sách cần xử lý, không unpivot như một ghi chú.
- **Mã cửa hàng trùng:** cùng CH01 xuất hiện hai dòng nguồn; nếu không có chiều hoặc lý do hợp lệ, từ chối pivot bằng Sum tự động.
- **Danh mục trùng:** CH01 có hai dòng; join tạo sáu dòng thay vì bốn và doanh thu 710 triệu thay vì 440 triệu.
- **Sai kiểu/locale:** số `1.200,50` có thể có dấu chấm tách nghìn và dấu phẩy thập phân; phải parse theo locale và đơn vị nguồn.
- **Dữ liệu ngày:** kỳ được ghi là `01/02/2026` có thể mơ hồ giữa ngày/tháng; dùng định dạng hoặc ngày đầu tháng thống nhất.
- **Nhãn nhiều giá trị:** tách tag thành nhiều dòng có thể làm nhân tiền; dùng bảng cầu nối hoặc quy tắc phân bổ hợp lệ.
- **Sửa lại lịch sử:** khi bảng nguồn tháng 01 được điều chỉnh sau lần nạp đầu, phải xác định lịch nạp lại kỳ cũ và cách đối soát.

### 12.3. Ghi nhận dấu vết biến đổi

Tối thiểu mỗi lần làm sạch cần biết:

```text
Nguồn / phiên bản / thời điểm chốt:
Quy tắc split và danh sách cột unpivot:
Độ hạt, khóa đầu vào và đầu ra:
Số dòng đầu vào / số kỳ / số dòng đầu ra:
Số khóa trùng, thiếu, lỗi định dạng và xử lý ngoại lệ:
Control totals theo từng loại phép đo, từng kỳ:
Bảng danh mục đã join, số khóa khớp/không khớp:
Phiên bản quy tắc / người phê duyệt:
Kết quả PASS/FAIL trước khi công bố dashboard:
```

Không được xóa im lặng bản ghi không hợp lệ chỉ để bảng trông gọn. Các bản ghi bị loại hoặc cách ly cần có lý do, số lượng và người chịu trách nhiệm xử lý.

## 13. Áp dụng vào Excel, Power BI, Tableau và Looker

| Công cụ/lớp | Cách dùng phù hợp | Lỗi cần cảnh giác |
|---|---|---|
| **Excel + Power Query** | Tách cột, trim, unpivot, merge/append; tải bảng dài về worksheet hoặc Data Model. | Sao chép và sửa tay bảng đầu ra, lệch kiểu dữ liệu hoặc thiếu tháng mới. |
| **Power BI** | Làm sạch trong Power Query, tạo fact/dimension và measures ở semantic model. | Join không kiểm soát hoặc quan hệ nhiều-nhiều làm nhân số liệu; cột tháng mới không được xử lý. |
| **Tableau** | Chuẩn hóa cấu trúc ở nguồn/Tableau Prep hoặc phép pivot phù hợp; dùng relationships đúng grain. | Join hoặc tính tổng sau khi làm phẳng nhiều bảng ở grain khác nhau. |
| **Looker** | Chuẩn hóa tại kho dữ liệu và mô hình hóa dimensions/measures trong LookML. | Fanout từ join, đếm bản ghi/tổng tiền sai nếu grain và khóa không được khai báo/kiểm chứng. |

Không nhất thiết phải làm sạch toàn bộ trong giao diện dashboard. Khi nhiều công cụ cùng dùng dữ liệu, **tầng chuẩn hóa chung có kiểm thử và phiên bản** giúp tránh mỗi nhóm xây một công thức khác nhau. Chỉ số KPI vẫn phải có định nghĩa nghiệp vụ thống nhất về kỳ, nguồn và đối tượng; thao tác kỹ thuật không quyết định thay chính sách ghi nhận doanh thu.

## 14. Các sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Tách chuỗi chỉ dựa vào vị trí cố định | Mã/tên dài ngắn khác nhau bị cắt sai. | Chọn dấu phân cách có quy ước và kiểm tra số thành phần. |
| Ghép các cột khóa rồi bỏ cột gốc | Mất khả năng truy vết hoặc ghép ngược. | Giữ khóa/thuộc tính riêng, chỉ thêm nhãn hiển thị. |
| Tách danh sách thành dòng rồi cộng lại tiền | Một giao dịch bị tính nhiều lần. | Tách bảng quan hệ nhiều giá trị khỏi fact tiền. |
| Dùng append thay cho join | Dòng doanh số và danh mục bị xếp lẫn nhau. | Chốt mục tiêu: bổ sung **cột theo khóa** hay bổ sung **dòng cùng cấu trúc**. |
| Inner join với danh mục thiếu | Mất dòng doanh thu không tìm được danh mục. | Left/anti join để điều tra mã thiếu và đối soát trước khi quyết định loại. |
| Join danh mục không duy nhất | Doanh thu bị nhân do fanout. | Kiểm tra khóa và quan hệ 1:N đúng grain trước/sau merge. |
| Unpivot luôn cả cột ghi chú | Ghi chú trở thành một loại metric. | Chỉ định danh sách measure hoặc kiểm tra mẫu tên cột mới. |
| Pivot kèm Sum để “hết lỗi” | Gộp âm thầm các bản ghi trùng hoặc nhiều grain. | Kiểm tra duy nhất MaCH–Ky–LoaiChiSo trước khi pivot. |
| Lẫn nhiều chỉ số vào một cột giá trị nhưng mất cột loại | Không thể biết số 240 là đơn hay tiền. | Giữ `LoaiChiSo` và đơn vị; tách cột đo nếu cần tính KPI. |
| Biến null thành 0 mặc định | “Chưa nhận dữ liệu” bị diễn giải thành “không có doanh thu”. | Giữ trạng thái thiếu và quy tắc chất lượng được duyệt. |
| Coi bảng dài đồng nghĩa chuẩn hóa mô hình hoàn chỉnh | Vùng/tên cửa hàng vẫn lặp và sai lịch sử. | Xác định fact/dimension, khóa và thời gian hiệu lực. |
| Không đối soát trước/sau | Phát hành dashboard có số tiền đổi vì reshape/join. | Kiểm tra counts, keys và tổng tiền theo đúng tập dữ liệu. |

## 15. Bài tập tự thực hành

**Tình huống độc lập.** Một tệp báo cáo tháng 03 và 04 năm 2026 (doanh thu VND, số đơn nguyên) có dữ liệu:

| DiemBan | dt_2026_03 | dt_2026_04 | don_2026_03 | don_2026_04 |
|---|---:|---:|---:|---:|
| CH03 :: Huế | 60.000.000 | 75.000.000 | 120 | 125 |
| CH04 :: Cần Thơ | 40.000.000 | 55.000.000 | 100 | 110 |

Danh mục:

| MaCH | Vung |
|---|---|
| CH03 | Trung |
| CH04 | Nam |

Giả sử dữ liệu đầy đủ, không trùng, không có khoản điều chỉnh nghiệp vụ và mọi doanh thu đều cùng đơn vị VND.

**Yêu cầu:**

1. Tách `DiemBan` thành `MaCH` và `ThanhPho`. Nêu độ hạt dữ liệu nguồn và độ hạt bảng đích.
2. Chuyển bốn cột phép đo thành dạng dài; viết bảng đích gồm `MaCH, Ky, DoanhThuVND, SoDon`. Sau unpivot thuần túy có bao nhiêu dòng thuộc tính–giá trị?
3. Tính tổng doanh thu và tổng số đơn tháng 03, tháng 04, toàn hai tháng; tính **AOV toàn kỳ**.
4. Chọn cách join danh mục, nêu hai kiểm tra bảo đảm số tiền không đổi.
5. Nếu danh mục có thêm **một dòng CH03 thứ hai**, bảng phẳng sau left join có thể có bao nhiêu dòng và tổng tiền sai thành bao nhiêu?
6. Nếu cột `dt_2026_05` xuất hiện nhưng `don_2026_05` chưa có, mô tả cách thông báo lỗi cấu trúc/thiếu kỳ thay vì tự coi số đơn bằng 0.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Tách được **CH03 – Huế** và **CH04 – Cần Thơ**. Nguồn có **một dòng/cửa hàng**; đích có **một dòng/cửa hàng–tháng**.
2. Unpivot bốn cột cho hai cửa hàng tạo **8 dòng thuộc tính–giá trị**, sau tách loại chỉ số và pivot `dt`/`don` được **4 dòng**:

   | MaCH | Ky | DoanhThuVND | SoDon |
   |---|---|---:|---:|
   | CH03 | 2026-03 | 60.000.000 | 120 |
   | CH03 | 2026-04 | 75.000.000 | 125 |
   | CH04 | 2026-03 | 40.000.000 | 100 |
   | CH04 | 2026-04 | 55.000.000 | 110 |

3. Tháng 03: **100.000.000 VND**, **220 đơn**. Tháng 04: **130.000.000 VND**, **235 đơn**. Toàn kỳ: **230.000.000 VND**, **455 đơn**. AOV toàn kỳ = 230.000.000 / 455 ≈ **505.494,51 VND/đơn**.
4. Có thể **left join** theo mã cửa hàng để giữ đủ fact. Kiểm tra danh mục duy nhất theo `MaCH`, số dòng fact trước/sau **4 → 4** và tổng tiền trước/sau **230.000.000 VND**; kiểm tra khóa chưa khớp.
5. CH03 có tổng tiền **135.000.000 VND**. Nếu bị khớp hai dòng danh mục, hai dòng CH03 bị nhân đôi: bảng sau join tăng từ **4 lên 6 dòng**, tổng tiền sai thành **365.000.000 VND** (= 230.000.000 + 135.000.000).
6. Phát hiện schema thay đổi và tập `MaCH × Ky × LoaiChiSo` thiếu các cặp số đơn tháng 05; yêu cầu nguồn bổ sung/giải thích, đánh dấu **chưa đủ dữ liệu**, không thay `null` thành 0 hoặc công bố như kỳ đã chốt.

</details>

## 16. Checklist trước khi đưa bảng đã làm sạch vào báo cáo

- [ ] Xác định rõ **một dòng nguồn** và **một dòng đích** đại diện cho điều gì.
- [ ] Xác định khóa nghiệp vụ/khóa kết hợp và kiểm tra tính duy nhất ở đúng độ hạt.
- [ ] Ghi rõ dấu phân cách, quy tắc trim và cách xử lý trường bị thiếu/thừa khi split.
- [ ] Phân biệt **tách cột**, **tách thành dòng**, **ghép cột**, **join**, **append** và **unpivot**.
- [ ] Chỉ unpivot các cột phép đo được duyệt; có kiểm tra khi xuất hiện kỳ/chỉ số mới.
- [ ] Giữ kỳ báo cáo có kiểu ngày chuẩn, tiền có đơn vị thống nhất và số đơn có kiểu nguyên.
- [ ] Kiểm tra duy nhất khóa trước khi pivot hoặc join; không dùng Sum để giấu bản ghi trùng.
- [ ] Kiểm tra khóa danh mục chưa khớp và trường hợp quan hệ một-nhiều gây fanout.
- [ ] Phân biệt **null** với **0**, bản ghi bị lọc theo quy tắc với bản ghi lỗi/chưa nhận.
- [ ] Đối soát **số dòng, số khóa, tập cửa hàng–kỳ và tổng tiền/số lượng** trước/sau.
- [ ] Với KPI tỷ lệ/bình quân, tính lại từ **tổng tử số và tổng mẫu số đúng phạm vi**, không cộng tỷ lệ.
- [ ] Lưu quy tắc, phiên bản nguồn, kết quả kiểm tra, thời điểm cập nhật và ngoại lệ chưa xử lý.
- [ ] Chỉ công bố bảng làm sạch khi đủ tiêu chí và người dùng có thể truy vết nguồn số liệu.

**Ghi nhớ:** Tách giúp biến dữ liệu ghép chung thành những trường có nghĩa, ghép giúp kết nối đúng khóa hoặc bổ sung kỳ, unpivot đưa các kỳ/chỉ số vào cấu trúc thuận tiện cho phân tích, còn chuẩn hóa cấu trúc giữ độ hạt và quan hệ dữ liệu nhất quán. **Một phép biến đổi chỉ thành công khi số liệu đúng được bảo toàn và đủ bằng chứng để kiểm chứng**, không chỉ khi bảng trông gọn hơn.
