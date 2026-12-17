# Chọn khóa tra cứu và kiểm tra tính duy nhất bằng COUNTIF

Một báo cáo bán hàng có thể cộng đúng tiền từ các giao dịch nhưng gắn **sai nhóm sản phẩm** nếu bảng danh mục chứa mã trùng, hoặc một phép ghép có thể **nhân đôi doanh thu** khi cùng một mã tìm thấy nhiều dòng ở bảng tra cứu. Để tránh sai số, người làm **Business Intelligence (BI)** cần trả lời hai câu hỏi trước khi dùng VLOOKUP, XLOOKUP hoặc Power Query Merge: **“Dòng giao dịch đang tham chiếu đến đối tượng nào?”** và **“Khóa tra cứu có xác định được đúng một dòng trong phạm vi cần dùng không?”**.

Trong chương **Tra cứu và đối chiếu Excel**, bài này hướng dẫn chọn khóa theo độ hạt và phạm vi nghiệp vụ, dùng **COUNTIF/COUNTIFS** để kiểm tra tính duy nhất, xử lý trường hợp không tìm thấy hoặc nhiều kết quả, rồi đối soát số dòng và tổng tiền trước khi đưa dữ liệu vào Excel, Power BI, Tableau hoặc Looker.

> **Nguyên tắc:** **Có kết quả tra cứu** không có nghĩa kết quả đó **đúng**. Chỉ tra cứu để gán thuộc tính khi khóa của bảng tham chiếu **đủ thông tin, hợp lệ và duy nhất theo quy tắc nghiệp vụ** tại thời điểm cần tra cứu.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **khóa giao dịch**, **khóa tra cứu**, **khóa nghiệp vụ**, **khóa ghép** và **độ hạt (grain)** của hai bảng.
2. Dùng **COUNTIF** phát hiện mã lặp trong một cột và biết vì sao mã lặp chưa chắc là lỗi.
3. Dùng **COUNTIFS** kiểm tra một tổ hợp như **hệ thống nguồn + mã sản phẩm**, thay vì chỉ nhìn mã đơn lẻ.
4. Phân loại kết quả tra cứu thành **khớp một dòng, không tìm thấy, nhiều dòng và thiếu khóa**.
5. Chỉ thực hiện XLOOKUP/Merge sau khi kiểm tra khóa, giữ lại ngoại lệ để xử lý và đối soát số tiền.
6. Nhận biết các bẫy của Excel: ô trống, dữ liệu dạng text/số, mã có số 0 đầu, dấu đại diện, so sánh không phân biệt hoa–thường và danh mục lịch sử.

## 2. Trước khi tra cứu: xác định khóa theo nghiệp vụ

**Khóa tra cứu (lookup key)** là một hoặc nhiều trường giúp xác định bản ghi cần lấy thông tin từ **bảng tham chiếu**. Chẳng hạn, một dòng bán hàng có mã sản phẩm nguồn và cần lấy mã sản phẩm chuẩn để phân tích nhóm hàng.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Khóa dòng giao dịch** | Định danh duy nhất một dòng ở bảng dữ liệu cần báo cáo. | `MaDong` của mỗi dòng bán. |
| **Khóa đơn hàng** | Định danh đơn, có thể xuất hiện nhiều lần nếu đơn có nhiều mặt hàng. | `MaDon` O01 ở cả hai dòng bán. |
| **Khóa nghiệp vụ nguồn** | Mã do hệ thống phát sinh quản lý. | `MaSPNguon` = 0012. |
| **Khóa tra cứu ghép** | Nhiều trường tạo ra định danh phù hợp để tìm bảng tham chiếu. | `HeThongNguon + MaSPNguon`. |
| **Khóa sản phẩm doanh nghiệp** | Mã chuẩn sau khi đối chiếu các nguồn. | `MaSPChuan` = P01. |
| **Độ hạt** | Một dòng của mỗi bảng đại diện cho điều gì. | Một dòng bán hàng so với một ánh xạ mã nguồn → mã chuẩn. |

Một khóa được coi là **duy nhất** chỉ khi mỗi giá trị (hoặc tổ hợp giá trị) xác định **không quá một dòng** trong phạm vi đã thỏa thuận. Nhưng để tra cứu thành công, còn cần **đúng một dòng tồn tại**.

### 2.1. Tại sao mã nhìn giống nhau chưa chắc là cùng một đối tượng?

Giả sử hai hệ thống đều tạo mã **0012**:

- POS dùng **0012** cho *Bình giữ nhiệt*.
- WEB dùng **0012** cho *Áo khoác*.

Nếu tìm sản phẩm chỉ bằng **0012**, không thể biết đó là sản phẩm nào. Nhưng theo cặp **(POS, 0012)** và **(WEB, 0012)**, mỗi mã có thể được xác định chính xác. Việc **0012 lặp hai lần** trên toàn danh mục vì vậy **không tự động là lỗi trùng**.

Ngược lại, hai dòng **(POS, 0013)** cùng đang có hiệu lực nhưng ánh xạ đến **hai sản phẩm chuẩn khác nhau** mới là trường hợp mâu thuẫn cần xử lý.

### 2.2. Các câu hỏi để quyết định khóa

1. **Một dòng bảng tra cứu đại diện cho gì?** Một sản phẩm hiện hành, một phiên bản sản phẩm hay một mã nguồn trong một cửa hàng?
2. **Mã có duy nhất trên toàn doanh nghiệp không?** Hay chỉ trong nguồn, chi nhánh, công ty hoặc kỳ?
3. **Mã có thể đổi/tái sử dụng không?** Có cần ngày hiệu lực hoặc số phiên bản?
4. **Khóa có rỗng hoặc nhập bằng tay không?** Có bị chuyển từ chuỗi "0012" thành số 12?
5. **Khóa nào đang có ở bảng giao dịch?** Nếu bảng giao dịch không có `HeThongNguon`, không thể tự suy ra đúng sản phẩm từ `MaSPNguon` bị trùng giữa các nguồn.
6. **Có ai sở hữu quy tắc ánh xạ?** Một mã sai phải được đối chiếu với dữ liệu nguồn có thẩm quyền, không được gán theo phỏng đoán.

## 3. Ví dụ dữ liệu: hai nguồn và một danh mục ánh xạ

Giả sử doanh nghiệp A có một bảng ánh xạ **Excel Table** tên **tblDanhMuc**. Mỗi dòng là **một ánh xạ sản phẩm nguồn sang mã chuẩn**; tất cả các dòng bên dưới được giả định cùng nằm trong **bảng hiện hành**, chưa xét lịch sử nhiều phiên bản. **Mọi mã sản phẩm có số 0 đầu đều được lưu dưới dạng TEXT**.

| STT | HeThongNguon | MaSPNguon | MaSPChuan | TenSPChuan | Ghi chú |
|---:|---|---|---|---|---|
| 1 | POS | 0012 | P01 | Bình giữ nhiệt | Hợp lệ |
| 2 | POS | 0013 | P02 | Tai nghe | Cần kiểm tra trùng khóa |
| 3 | WEB | 0012 | P03 | Áo khoác | Hợp lệ, cùng chuỗi mã nhưng khác nguồn |
| 4 | WEB | 0014 | P02 | Tai nghe | Hợp lệ |
| 5 | POS | 0013 | P99 | Sản phẩm chưa xác nhận | **Mâu thuẫn với dòng 2** |
| 6 | ERP | 0015 | P04 | Balo | Hợp lệ |
| 7 | WEB | *(trống)* | P05 | Sản phẩm chưa xác nhận | **Thiếu mã nguồn** |

Trong bảng này:

- **POS + 0012** có đúng **1** dòng và **WEB + 0012** có đúng **1** dòng: cả hai đều có thể tra cứu đúng theo khóa ghép.
- **POS + 0013** có **2** dòng trong danh mục hiện hành và hai đích **P02/P99** khác nhau: chưa thể chọn sản phẩm đúng.
- **WEB + mã trống** là dữ liệu thiếu khóa; không được coi là một ánh xạ hợp lệ chỉ vì chưa có dòng trống thứ hai.
- **MaSPChuan** có thể được dùng ở nhiều dòng ánh xạ: POS/0013 và WEB/0014 có thể cùng trỏ đến P02 sau khi nguồn được xác nhận. **Không yêu cầu MaSPChuan duy nhất ở bảng ánh xạ mã nguồn** khi một sản phẩm chuẩn có nhiều mã ở các hệ thống.

### 3.1. Bảng giao dịch cần tra cứu

Bảng Excel Table thứ hai tên **tblBanHang**, có độ hạt **một dòng hàng bán**, gồm những giao dịch **đã hoàn tất** trong cùng một kỳ báo cáo giả định. Số lượng là **chiếc**, tiền là **VND**; không có điều kiện lọc kỳ hoặc tiền tệ bổ sung trong bài tập này.

| MaDong | MaDon | HeThongNguon | MaSPNguon | SoLuong | DonGiaVND | TienDongVND |
|---|---|---|---|---:|---:|---:|
| L01 | O01 | POS | 0012 | 2 | 100.000 | **200.000** |
| L02 | O01 | POS | 0013 | 1 | 250.000 | **250.000** |
| L03 | O02 | WEB | 0012 | 1 | 300.000 | **300.000** |
| L04 | O03 | WEB | 0014 | 2 | 250.000 | **500.000** |
| L05 | O04 | POS | 0099 | 1 | 120.000 | **120.000** |
| L06 | O05 | WEB | 0014 | 1 | 250.000 | **250.000** |

Nếu TienDongVND chưa có, thêm một **calculated column** trong tblBanHang:

~~~excel
=[@SoLuong]*[@DonGiaVND]
~~~

**Tổng tiền nguồn:** `200.000 + 250.000 + 300.000 + 500.000 + 120.000 + 250.000 = 1.620.000 VND`, trên **6 dòng bán** của **5 đơn phân biệt**. `O01` có hai dòng hàng và **WEB/0014** có hai dòng giao dịch **L04, L06**; cả hai hiện tượng lặp là **hợp lệ ở bảng fact**, không phải lý do xóa dòng.

> Dữ liệu hoàn toàn giả định để học và đối chiếu. **Không gộp bảng giao dịch với bảng danh mục thành một Table** trước khi hiểu quan hệ giữa hai bảng: một sản phẩm được bán nhiều lần là bình thường, nhưng một khóa tra cứu ở bảng danh mục hiện hành có nhiều dòng có thể nhân dữ liệu khi ghép.

## 4. Tạo Excel Table để công thức bền vững

Đối với từng bộ dữ liệu:

1. Giữ **một hàng tiêu đề**, không gộp ô, không đặt dòng tổng xen giữa dữ liệu.
2. Chọn vùng chứa danh mục rồi nhấn **Ctrl+T** hoặc **Insert → Table** và xác nhận vùng có tiêu đề; đặt **Table Name = tblDanhMuc**.
3. Làm tương tự với giao dịch, đặt **Table Name = tblBanHang**.
4. Kiểm tra `MaSPNguon` ở **cả hai bảng** thật sự là chuỗi (Text), có giữ số 0 đầu, không chỉ là số được định dạng thành bốn chữ số.
5. Đảm bảo các cột khóa có tên thống nhất; xác nhận sau khi thêm dòng mới thì Table mở rộng đúng.

Đối với dữ liệu nhập từ CSV/Power Query, nên **chỉ định kiểu Text ngay khi nhập cột mã**. Nếu Excel đã chuyển "0012" thành số 12, đổi định dạng hiển thị về Text **không tự khôi phục thông tin đã mất** nếu số chữ số của mã không có quy tắc cố định; cần đối chiếu lại nguồn.

**Dùng cú pháp có cấu trúc:** Trong cùng một Table, **[@MaSPNguon]** nghĩa là mã sản phẩm nguồn của **dòng hiện tại**; **tblDanhMuc[MaSPNguon]** nghĩa là **toàn bộ cột mã** của bảng danh mục. Đây là sự khác nhau quan trọng giữa **tra cứu một dòng** và **đếm trên cả cột**.

## 5. COUNTIF: phát hiện mã lặp trong một cột

**COUNTIF(range, criteria)** đếm số ô trong một phạm vi thỏa điều kiện. Ở cột mới **SoLanMa** trong tblDanhMuc, nhập:

~~~excel
=COUNTIF(tblDanhMuc[MaSPNguon],[@MaSPNguon])
~~~

Khi Excel điền công thức xuống calculated column, mỗi dòng so **mã hiện tại** với **toàn cột**.

Ví dụ:

| Dòng danh mục | Mã nguồn | COUNTIF trên toàn cột MaSPNguon | Giải thích |
|---:|---|---:|---|
| 1 | 0012 | **2** | POS/0012 và WEB/0012. |
| 2 | 0013 | **2** | Có hai dòng POS/0013. |
| 3 | 0012 | **2** | Cùng mã 0012 với hệ thống khác. |
| 4 | 0014 | **1** | Chỉ xuất hiện một lần. |
| 5 | 0013 | **2** | Hai dòng cùng POS/0013. |
| 6 | 0015 | **1** | Chỉ xuất hiện một lần. |

**Đừng kết luận mọi ô có COUNTIF > 1 đều sai.** Cả POS/0012 và WEB/0012 bị báo lặp nếu đếm một cột, nhưng hai mã có thể cùng tồn tại hợp lệ ở hai hệ thống khác nhau. COUNTIF ở bước này là **cảnh báo để kiểm tra phạm vi khóa**, chưa phải phán quyết bản ghi cần xóa.

### 5.1. Bỏ qua khóa rỗng trước khi đếm

Ô rỗng không phải khóa hợp lệ, kể cả khi nó chỉ xuất hiện một lần. Công thức đánh dấu sơ bộ:

~~~excel
=IF(
    [@MaSPNguon]="",
    "THIEU_MA",
    IF(
        COUNTIF(tblDanhMuc[MaSPNguon],[@MaSPNguon])>1,
        "MA_LAP_CAN_XAC_MINH",
        "CHI_XUAT_HIEN_1_LAN"
    )
)
~~~

Đây vẫn **chưa phải công thức kết luận tính duy nhất**, vì chưa xét HeThongNguon. Các ô chứa toàn khoảng trắng cũng cần được kiểm tra/chuẩn hóa theo quy tắc nguồn; đừng cho rằng `"   "` là mã hợp lệ.

## 6. COUNTIFS: xác định tính duy nhất của khóa ghép

Với danh mục ví dụ, **khóa đúng được chọn là (HeThongNguon, MaSPNguon)**. Hàm **COUNTIFS** đếm những dòng thỏa **đồng thời nhiều điều kiện**:

~~~excel
=COUNTIFS(
    tblDanhMuc[HeThongNguon],[@HeThongNguon],
    tblDanhMuc[MaSPNguon],[@MaSPNguon]
)
~~~

Thêm cột **SoBanGhiCungKhoa** vào tblDanhMuc rồi nhập công thức trên.

| Dòng danh mục | HeThongNguon | MaSPNguon | COUNTIFS khóa ghép |
|---:|---|---|---:|
| 1 | POS | 0012 | **1** |
| 2 | POS | 0013 | **2** |
| 3 | WEB | 0012 | **1** |
| 4 | WEB | 0014 | **1** |
| 5 | POS | 0013 | **2** |
| 6 | ERP | 0015 | **1** |
| 7 | WEB | *(trống)* | Không đánh giá là khóa hợp lệ. |

Kết quả làm rõ sự khác biệt:

- **0012** lặp khi đếm **toàn cột** nhưng **không trùng theo khóa ghép**.
- **POS/0013** lặp cả **hai trường khóa**, vì vậy hai dòng này cần được cách ly để xác minh.
- Mã rỗng phải được đánh dấu **THIEU_KHOA**, không tự kết luận duy nhất.

### 6.1. Công thức đánh dấu trạng thái duy nhất ở bảng danh mục

Thêm cột **TrangThaiKhoa**:

~~~excel
=IF(
    OR([@HeThongNguon]="",[@MaSPNguon]=""),
    "THIEU_KHOA",
    IF(
        [@SoBanGhiCungKhoa]=1,
        "DUY_NHAT",
        "TRUNG_KHOA"
    )
)
~~~

Sau khi xác nhận các trường không rỗng và mã được chuẩn hóa:

| Trạng thái | Số dòng trong tblDanhMuc | Cách hiểu |
|---|---:|---|
| **DUY_NHAT** | **4** | POS/0012, WEB/0012, WEB/0014, ERP/0015. |
| **TRUNG_KHOA** | **2** | Hai dòng POS/0013, cùng khóa tra cứu trong bảng hiện hành. |
| **THIEU_KHOA** | **1** | Dòng WEB không có MaSPNguon. |
| **Tổng** | **7** | Mọi dòng được phân loại, không bỏ quên ngoại lệ. |

**Phân biệt số dòng lỗi và số nhóm khóa lỗi:** Có **hai dòng** nằm trong **một nhóm khóa trùng (POS,0013)**. Báo cáo “có 2 khóa trùng” sẽ không đúng nếu muốn đo **số nhóm khóa**; phải ghi rõ đang đếm dòng, số khóa phân biệt bị ảnh hưởng hay số cặp trùng.

### 6.2. COUNTIF và COUNTIFS khác COUNT(DISTINCT)

- **COUNTIF/COUNTIFS** kiểm tra **có bao nhiêu dòng cùng một giá trị/tổ hợp khóa**.
- **COUNT/COUNTA** đếm ô có giá trị theo cách riêng của hàm, không chứng minh khóa duy nhất.
- **Số khóa duy nhất (distinct keys)** là đại lượng khác với **số dòng có khóa duy nhất**. Trong ví dụ, có **5 tổ hợp khóa không rỗng phân biệt**: POS/0012, POS/0013, WEB/0012, WEB/0014, ERP/0015; nhưng **chỉ 4 trong 5 tổ hợp có đúng một dòng**.

Đừng xóa bản ghi chỉ để `COUNTIFS=1` khi chưa xác định tính đúng đắn của nội dung và phạm vi thời gian.

### 6.3. Khóa ghép có cần tạo cột nối chuỗi không?

Không bắt buộc. **COUNTIFS** có thể kiểm tra nhiều cột mà không cần ghép chúng. Điều này còn tránh lỗi khi tạo khóa nối không có dấu phân cách rõ ràng:

- `("AB","12")` và `("A","B12")` cùng tạo chuỗi **AB12** nếu nối trực tiếp.
- Ngay cả khi dùng dấu `|`, vẫn phải kiểm soát trường hợp dữ liệu nguồn **chứa chính dấu phân cách đó**.

Nếu thực sự cần một khóa dạng chuỗi để liên kết hệ thống khác, nên thiết kế **quy tắc mã hóa/escape rõ ràng**, hoặc dùng khóa kỹ thuật có thẩm quyền. Với kiểm tra duy nhất trong Excel, nhiều trường trong COUNTIFS thường trực quan và ít rủi ro hơn.

## 7. Kiểm tra từ phía giao dịch: tìm đúng một ánh xạ

Tại bảng giao dịch, một mã nguồn xuất hiện nhiều lần vì sản phẩm được bán nhiều lần là điều bình thường. Mục tiêu của tra cứu không phải **MaSPNguon có duy nhất trong tblBanHang không**, mà là **tổ hợp khóa mỗi dòng bán tìm được bao nhiêu dòng trong tblDanhMuc**.

Thêm cột **SoKhopDanhMuc** vào tblBanHang:

~~~excel
=COUNTIFS(
    tblDanhMuc[HeThongNguon],[@HeThongNguon],
    tblDanhMuc[MaSPNguon],[@MaSPNguon]
)
~~~

Sau đó thêm **TinhTrangTraCuu**:

~~~excel
=IF(
    OR([@HeThongNguon]="",[@MaSPNguon]=""),
    "THIEU_KHOA",
    IF(
        [@SoKhopDanhMuc]=0,
        "KHONG_TIM_THAY",
        IF([@SoKhopDanhMuc]=1,"KHOP_1","NHIEU_BAN_GHI")
    )
)
~~~

**Kết quả ở bảng bán hàng:**

| Dòng | Khóa tra cứu | SoKhopDanhMuc | TinhTrangTraCuu | Tiền dòng |
|---|---|---:|---|---:|
| L01 | POS/0012 | **1** | KHOP_1 | 200.000 |
| L02 | POS/0013 | **2** | NHIEU_BAN_GHI | 250.000 |
| L03 | WEB/0012 | **1** | KHOP_1 | 300.000 |
| L04 | WEB/0014 | **1** | KHOP_1 | 500.000 |
| L05 | POS/0099 | **0** | KHONG_TIM_THAY | 120.000 |
| L06 | WEB/0014 | **1** | KHOP_1 | 250.000 |

**Đối soát phân loại:**

- **KHOP_1:** 4 dòng, **1.250.000 VND**.
- **NHIEU_BAN_GHI:** 1 dòng, **250.000 VND**.
- **KHONG_TIM_THAY:** 1 dòng, **120.000 VND**.
- **Tổng:** `4 + 1 + 1 = 6 dòng`; `1.250.000 + 250.000 + 120.000 = 1.620.000 VND`.

Như vậy **370.000 VND** chưa thể phân loại sản phẩm đáng tin (**250.000 VND mơ hồ + 120.000 VND không tìm thấy**). Con số này **không đồng nghĩa doanh thu cần xóa**. Báo cáo tổng tiền bán phải bảo toàn các dòng giao dịch hợp lệ, đồng thời phân biệt khoản chưa gán được sản phẩm.

### 7.1. Tạo bảng cảnh báo theo trạng thái

Với hai Excel Tables đã nêu, có thể đặt các công thức tổng hợp **ngoài Table**:

~~~excel
=COUNTIF(tblBanHang[TinhTrangTraCuu],"KHOP_1")

=COUNTIF(tblBanHang[TinhTrangTraCuu],"NHIEU_BAN_GHI")

=COUNTIF(tblBanHang[TinhTrangTraCuu],"KHONG_TIM_THAY")
~~~

Để tổng tiền theo trạng thái:

~~~excel
=SUMIFS(
    tblBanHang[TienDongVND],
    tblBanHang[TinhTrangTraCuu],
    "KHOP_1"
)
~~~

Thay `"KHOP_1"` bằng những trạng thái còn lại để lấy tổng tiền ngoại lệ. **SUMIFS** tính theo điều kiện được nêu, **không tự bỏ qua các dòng đang bị ẩn bằng bộ lọc**. Nếu chỉ muốn tổng các dòng hiện ra trên màn hình, cần xác định rõ cách tổng hợp theo bộ lọc thay vì hiểu nhầm SUMIFS với SUBTOTAL.

## 8. Chỉ tra cứu thuộc tính sau khi biết khóa khớp đúng một dòng

**XLOOKUP** trả về một giá trị khi tìm thấy kết quả, nhưng bản thân nó **không chứng minh khóa là duy nhất**. Nếu khóa (POS,0013) xuất hiện hai lần và bạn tra cứu mà không kiểm tra trước, công thức có thể lấy **một trong các dòng theo thứ tự tìm kiếm**, chẳng hạn P02 ở dòng 2, dù dữ liệu đang mâu thuẫn với P99 ở dòng 5.

Với phiên bản Excel có **XLOOKUP** và hỗ trợ biểu thức mảng phù hợp, có thể tạo cột **MaSPChuanKetQua** trong tblBanHang:

~~~excel
=IF(
    [@TinhTrangTraCuu]<>"KHOP_1",
    "",
    XLOOKUP(
        1,
        (tblDanhMuc[HeThongNguon]=[@HeThongNguon])*
        (tblDanhMuc[MaSPNguon]=[@MaSPNguon]),
        tblDanhMuc[MaSPChuan],
        "KHONG_TIM_THAY",
        0
    )
)
~~~

Công thức minh họa cách tra **hai điều kiện đồng thời** bằng mảng `1/0`; chỉ chạy sau khi **TinhTrangTraCuu = KHOP_1**. Có thể cần điều chỉnh theo phiên bản Excel và dấu phân cách đối số đang dùng. Các trường mã đã được giả định là Text có cùng quy tắc chuẩn hóa.

**Vì sao vẫn giữ cột trạng thái?** Kết quả mã chuẩn rỗng trong công thức trên là **không đủ điều kiện để gán**, không phải sản phẩm thật không có tên. Cột **TinhTrangTraCuu** cho biết cụ thể lý do, tránh nhập nhằng **KHONG_TIM_THAY**, **NHIEU_BAN_GHI** và **THIEU_KHOA**.

| Dòng bán | MaSPChuanKetQua sau kiểm tra | Diễn giải |
|---|---|---|
| L01 | P01 | Tìm thấy duy nhất POS/0012. |
| L02 | *(để trống và giữ NHIEU_BAN_GHI)* | Không chọn ngẫu nhiên P02 hay P99. |
| L03 | P03 | Tìm thấy duy nhất WEB/0012. |
| L04 | P02 | Tìm thấy duy nhất WEB/0014. |
| L05 | *(để trống và giữ KHONG_TIM_THAY)* | POS/0099 chưa có ánh xạ. |
| L06 | P02 | Hợp lệ: cùng mã WEB/0014 có nhiều giao dịch bán. |

Với Excel không có XLOOKUP, có thể dùng Power Query Merge hoặc phương pháp tra cứu phù hợp **sau khi** kiểm soát `COUNTIFS`. Đừng chỉ thay bằng VLOOKUP lấy dòng đầu tiên, vì VLOOKUP cũng không tự phát hiện khóa mơ hồ.

### 8.1. Khi dùng Power Query Merge, nguy cơ nhân doanh thu

Nếu Merge tblBanHang với tblDanhMuc theo **HeThongNguon và MaSPNguon**, một dòng bán **L02 trị giá 250.000 VND** sẽ khớp **hai dòng danh mục**. Khi mở rộng (Expand) bảng kết quả:

- Bảng giao dịch ban đầu: **6 dòng, 1.620.000 VND**.
- Sau **Left Outer Merge + Expand** mà chưa sửa trùng khóa: có thể thành **7 dòng, 1.870.000 VND**.
- Phần tăng **250.000 VND** là do **một dòng L02 được lặp thêm**, **không phải phát sinh doanh thu**.

Nếu thay bằng Inner Join, dòng L05 không khớp sẽ mất, còn L02 vẫn bị nhân. **Không dùng SUM(DISTINCT tiền dòng)** để chữa lỗi: hai giao dịch khác nhau có thể bằng tiền nhau. Cần kiểm tra **khóa ở bảng tham chiếu** và số dòng sau ghép, rồi mới tính tổng.

## 9. Những bẫy của COUNTIF/COUNTIFS cần biết trước khi tin kết quả

### 9.1. Mã là số hay chuỗi?

Mã **0012** là **định danh**, không phải đại lượng để tính toán. Nếu lưu thành số 12, số 0 đầu có thể biến mất. Một bảng lưu chuỗi `"0012"`, bảng kia lưu số `12` có thể cho kết quả tra cứu/đếm khác nhau tùy công thức và cách chuyển kiểu.

**Cách làm đúng:** xác định kiểu **Text ngay lúc nhập**, kiểm tra số 0 đầu bằng dữ liệu nguồn và áp dụng cùng quy tắc chuẩn hóa ở cả hai bảng. Không dùng định dạng ô "0000" để tự suy ra mã gốc khi độ dài mã không được bảo đảm.

### 9.2. COUNTIF thường không phân biệt hoa và thường

Theo cách so khớp thông thường của Excel, **COUNTIF/COUNTIFS không phân biệt chữ hoa–thường**. Nếu hệ thống nguồn coi `ab12` và `AB12` là **hai mã khác nhau**, COUNTIF có thể không đáp ứng định nghĩa tính duy nhất đó.

Phải làm rõ mã **có phân biệt hoa–thường hay không**. Nếu có, cần phương thức so khớp phân biệt chữ như **EXACT** trong một phép kiểm tra phù hợp hoặc quy tắc riêng ở Power Query/SQL; không tự đổi UPPER để gộp hai đối tượng.

### 9.3. Dấu * và ? là ký tự đại diện trong điều kiện

COUNTIF/COUNTIFS dùng **`*`** và **`?`** như wildcard khi chúng xuất hiện trong tiêu chí dạng văn bản:

- `*`: khớp chuỗi ký tự bất kỳ.
- `?`: khớp một ký tự.
- `~`: ký tự escape để so `*`, `?` hoặc chính `~` theo nghĩa chữ thật khi dùng tiêu chí.

Với những mã nguồn có chứa `*` hoặc `?` **như ký tự thực**, việc truyền trực tiếp `[@MaSPNguon]` vào COUNTIF có thể **đếm sai nhiều bản ghi**. Khi đó cần escape tiêu chí hoặc dùng phương thức so sánh chính xác đã được kiểm thử. Ví dụ nguyên tắc tạo tiêu chí literal:

~~~excel
=SUBSTITUTE(
    SUBSTITUTE(
        SUBSTITUTE([@MaSPNguon],"~","~~"),
        "*","~*"
    ),
    "?","~?"
)
~~~

Đây là **biểu thức chuyển mã thành tiêu chí cho COUNTIF**, không phải mã nghiệp vụ mới. Nếu dùng trong COUNTIFS, cần áp dụng tương tự cho các cột khóa có thể chứa ký tự đặc biệt. Kiểm thử trường hợp có dấu `~`, `*`, `?` kết hợp trước khi triển khai rộng.

### 9.4. Khoảng trắng và ký tự vô hình

`"POS"` và `" POS "` có thể là cùng một nguồn theo quy tắc nghiệp vụ, nhưng hai chuỗi chưa chuẩn hóa có thể không khớp. Ngoài khoảng trắng thông thường, dữ liệu sao chép có thể chứa **non-breaking space** (CHAR(160)).

Trong trường hợp owner cho phép chuẩn hóa mã nguồn về chữ hoa và bỏ khoảng trắng thừa, một cột phụ có thể là:

~~~excel
=UPPER(TRIM(SUBSTITUTE([@HeThongNguon],CHAR(160)," ")))
~~~

Không sửa trực tiếp mã nguồn trước khi **lưu bản gốc để truy vết**; và không áp dụng UPPER/TRIM cho `MaSPNguon` khi khoảng trắng hoặc hoa–thường là thành phần có ý nghĩa trong mã.

### 9.5. Mã dài và giới hạn xử lý

Excel có giới hạn độ chính xác với **các số dài**, thường đáng lưu ý khi ID chứa quá nhiều chữ số; COUNTIF còn có những hạn chế thực tế khi tiêu chí là chuỗi rất dài. Nếu mã là số thẻ, mã khách hàng hoặc mã hệ thống dài, cần lưu **Text ngay từ lúc nhập**, không coi mã là phép toán số và kiểm thử **so khớp chính xác** với tập dữ liệu đại diện. Với khóa phức tạp, có thể kiểm tra ở lớp Power Query hoặc cơ sở dữ liệu thay vì cố ép COUNTIF giải quyết mọi trường hợp.

### 9.6. COUNTIFS không tự bỏ dòng bị lọc

Nếu bạn lọc tblDanhMuc chỉ hiển thị hệ thống POS, công thức COUNTIFS có phạm vi là **cả Table** vẫn xét các dòng thuộc các hệ thống khác (dù ẩn bởi AutoFilter). Kết quả tính duy nhất nên dựa trên **phạm vi nghiệp vụ**, không dựa vào những hàng đang hiện trên màn hình.

Nếu cần kiểm tra **bản hiện hành**, thêm điều kiện trạng thái hoặc tách tập bản ghi hiện hành **theo quy tắc đã xác nhận**; không chỉ dùng bộ lọc hiển thị rồi mặc định COUNTIFS bỏ qua bản lịch sử.

## 10. Khi bảng danh mục có nhiều phiên bản lịch sử

Bài ví dụ đang giả định tblDanhMuc là **danh mục hiện hành**, mỗi khóa ghép hợp lệ có **một ánh xạ đang hoạt động**. Trong dữ liệu thật, cùng mã có thể xuất hiện nhiều lần vì cập nhật lịch sử:

| HeThongNguon | MaSPNguon | MaSPChuan | TuNgay | DenNgay (không gồm) | Phiên bản |
|---|---|---|---|---|---:|
| POS | 0020 | P06 | 01/01/2026 | 01/10/2026 | 1 |
| POS | 0020 | P07 | 01/10/2026 | *(chưa kết thúc)* | 2 |

Ở đây **(POS,0020)** xuất hiện hai dòng **có thể hợp lệ** nếu mã được thay ánh xạ theo thời gian, khoảng hiệu lực không chồng lấn và nghiệp vụ cho phép tái sử dụng/đổi mã.

Để tra một giao dịch ngày **15/09/2026**, chọn **P06**; ngày **15/11/2026**, chọn **P07**. Nếu chỉ kiểm tra `COUNTIFS(HeThongNguon, MaSPNguon)`, kết quả bằng 2 nhưng không có nghĩa hai phiên bản đều hợp lệ tại cùng một thời điểm.

Vì vậy phải xác định phạm vi **as-of date** và kiểm tra điều kiện:

**HeThongNguon khớp AND MaSPNguon khớp AND TuNgay ≤ NgayGiaoDich AND (DenNgay > NgayGiaoDich OR DenNgay trống).**

**Đúng một dòng hợp lệ tại ngày giao dịch** mới có thể gán mã; **0** nghĩa là thiếu ánh xạ theo thời gian, **nhiều hơn 1** nghĩa là khoảng hiệu lực chồng lấn hoặc phạm vi khóa chưa đủ.

Với bảng lịch sử phức tạp, nên dùng **Power Query/SQL hoặc mô hình dữ liệu** có kiểm tra khoảng hiệu lực. Thêm mỗi một điều kiện `TrangThai = "ACTIVE"` vào COUNTIFS chỉ giải quyết cách nhìn **hiện hành**, **không đủ** để tái tính giao dịch quá khứ.

## 11. Quy trình xử lý ngoại lệ và giữ tổng giao dịch

~~~mermaid
flowchart TD
    A["Giao dịch và danh mục nguồn"] --> B["Chốt grain, khóa và kiểu dữ liệu"]
    B --> C["Kiểm tra khóa trống, COUNTIF và COUNTIFS"]
    C --> D{"Số ánh xạ hợp lệ?"}
    D -- "0" --> E["Ghi KHONG_TIM_THAY"]
    D -- ">1" --> F["Ghi NHIEU_BAN_GHI, cách ly xung đột"]
    D -- "1" --> G["Tra cứu mã chuẩn"]
    E --> H["Danh sách ngoại lệ có owner"]
    F --> H
    G --> I["Đối soát dòng và tiền"]
    H --> I
    I --> J{"Dòng và tiền được giải thích?"}
    J -- "Chưa" --> K["Chưa công bố nhóm chi tiết không tin cậy"]
    J -- "Có" --> L["Công bố KPI với cờ ngoại lệ phù hợp"]
~~~

### 11.1. Phương án xử lý theo loại lỗi

| Tình trạng | Hành động khuyến nghị | Tránh làm |
|---|---|---|
| **DUY_NHAT / KHOP_1** | Tra cứu mã và ghi nhận nguồn/phiên bản ánh xạ. | Tự sửa mã chuẩn khác dữ liệu chủ sở hữu. |
| **THIEU_KHOA** | Xác minh trường nguồn, giữ bản gốc, yêu cầu bổ sung. | Dùng giá trị trống để ghép các dòng không liên quan. |
| **KHONG_TIM_THAY** | Kiểm tra đồng bộ danh mục, cách định dạng mã, hệ thống nguồn, ngày hiệu lực. | Xóa giao dịch để báo cáo hết lỗi. |
| **NHIEU_BAN_GHI** | Xác minh khóa có đủ phạm vi chưa, phiên bản hay ánh xạ mâu thuẫn; giao owner xử lý. | Tự lấy kết quả XLOOKUP đầu tiên hoặc Remove Duplicates tùy ý. |
| **Sai kiểu mã** | Nhập lại đúng kiểu từ nguồn, ghi quy tắc chuẩn hóa, đối soát trước/sau. | Xóa số 0 đầu hoặc ép kiểu hàng loạt khi không rõ mã gốc. |

### 11.2. Ghi nhật ký ngoại lệ

Một bảng theo dõi có thể chứa: **MaDong, HeThongNguon, MaSPNguon, SoKhopDanhMuc, TinhTrangTraCuu, TienDongVND, ngay/lan kiem tra, nguoi so huu du lieu, trang thai xu ly, quyet dinh phe duyet**. Với dữ liệu nhạy cảm, áp dụng phân quyền và hạn chế các trường không cần cho xử lý.

**KPI chất lượng nên tách riêng:**

- **Tỷ lệ khớp duy nhất theo dòng** = số dòng `KHOP_1` / số dòng có khóa hợp lệ trong phạm vi đánh giá.
- **Số tiền chưa ánh xạ đáng tin** = tổng tiền thuộc `KHONG_TIM_THAY` + `NHIEU_BAN_GHI` + `THIEU_KHOA` nếu có.
- **Số nhóm khóa bị trùng** không phải số dòng bị trùng; cần nêu cách đếm.

Với ví dụ, **6/6 dòng giao dịch có khóa không rỗng**, **4/6 ≈ 66,67%** khớp một dòng, **2/6 ≈ 33,33%** chưa được phân loại đáng tin, tác động **370.000/1.620.000 ≈ 22,84%** tiền bán. Tỷ lệ theo dòng và tỷ lệ theo tiền trả lời **hai câu hỏi khác nhau**.

## 12. Kiểm tra trước/sau tra cứu và khi cập nhật danh mục

Một phép tra cứu an toàn không nên làm thay đổi **số dòng hoặc số tiền của bảng giao dịch** chỉ vì bổ sung thuộc tính sản phẩm.

| Đại lượng kiểm tra | Trước tra cứu | Sau bổ sung thông tin theo khóa đúng |
|---|---:|---:|
| **Số dòng bán** | 6 | **6** |
| **Tổng TienDongVND** | 1.620.000 | **1.620.000** |
| **Số dòng KHOP_1** | Chưa gắn trạng thái | **4** |
| **Số dòng NHIEU_BAN_GHI** | Chưa gắn trạng thái | **1** |
| **Số dòng KHONG_TIM_THAY** | Chưa gắn trạng thái | **1** |
| **Tiền chưa gán mã đáng tin** | Chưa tính | **370.000** |

Những kiểm tra sau cần thực hiện sau **mỗi lần nạp lại, thêm bản ghi danh mục hoặc đổi quy tắc ánh xạ**:

1. Đếm dòng bán và mã dòng **duy nhất**, phát hiện gửi lại dữ liệu giao dịch.
2. Kiểm tra tblDanhMuc không có **hai ánh xạ đồng thời hợp lệ** cho cùng khóa.
3. Đếm số dòng bán theo **từng trạng thái tra cứu** trước/sau cập nhật; lý giải số lượng thay đổi.
4. Đối soát tổng TienDongVND từ giao dịch nguồn với báo cáo **khi chưa và sau khi gắn thuộc tính**.
5. Ghi nhận **tập dòng được giải quyết** và người phê duyệt mapping, tránh thay âm thầm số liệu phân nhóm đã công bố.

**Nếu cần giữ tổng doanh thu trong dashboard**, có thể hiển thị nhóm **“Chưa ánh xạ”** và theo dõi giá trị của nhóm này thay vì loại dòng. Tuy nhiên, phải phân biệt mã không tìm thấy với khóa trùng/mơ hồ; không trình bày bảng phân tích theo nhóm sản phẩm như đã hoàn chỉnh khi khoản chưa ánh xạ còn đáng kể.

## 13. So sánh COUNTIF/COUNTIFS với các công cụ khác

| Công cụ | Công dụng phù hợp | Điều không tự bảo đảm |
|---|---|---|
| **COUNTIF** | Đếm số lần một mã xuất hiện trong một cột. | Không biết mã có phải khóa duy nhất của nghiệp vụ hay không. |
| **COUNTIFS** | Đếm theo **nhiều trường khóa hoặc điều kiện**. | Không tự chọn phiên bản theo thời gian hay giải quyết mâu thuẫn dữ liệu. |
| **Conditional Formatting – Duplicate Values** | Làm nổi bật dữ liệu giống nhau trong phạm vi được chọn. | Không hiểu khóa ghép, grain hoặc tính hợp lệ của mã lặp. |
| **XLOOKUP** | Lấy giá trị cột khác khi tìm được mã. | Không tự phát hiện khóa không duy nhất theo quy tắc nghiệp vụ. |
| **VLOOKUP** | Tra cứu theo bố cục bảng phù hợp. | Không chứng minh khóa duy nhất; dễ lấy một dòng đầu tiên. |
| **Power Query Merge** | Ghép nhiều bảng và chuẩn hóa nguồn. | Có thể nhân dòng sau Expand khi bảng cha có khóa lặp. |
| **PivotTable / Data Model** | Tổng hợp và phân tích theo chiều; một số chế độ hỗ trợ Distinct Count. | Không thay quy tắc kiểm tra mã có đúng đối tượng hoặc đúng ngày hiệu lực. |
| **SQL UNIQUE/PK/FK, kiểm tra nhóm** | Ràng buộc/kiểm tra khóa và tham chiếu trong hệ thống hỗ trợ. | Không tự xác nhận ý nghĩa nghiệp vụ của mã hoặc chọn đúng lịch sử nếu thiết kế sai. |

**Excel phù hợp kiểm tra và minh họa quy tắc** khi dữ liệu vừa phải. Với hệ thống BI cập nhật định kỳ, nên đưa cùng quy tắc khóa và đối soát vào pipeline, thay vì phụ thuộc vào việc một người nhớ bấm lọc màu trên bảng tính.

## 14. Bài thực hành: chọn khóa, phát hiện mơ hồ và đối soát

**Dữ liệu sử dụng:** hai Table **tblDanhMuc** và **tblBanHang** ở mục 3, gồm 7 dòng danh mục và 6 dòng giao dịch. Tất cả mã nguồn có số 0 đầu được lưu là Text; chưa xử lý xung đột POS/0013.

### Đề bài

1. **Chọn khóa đúng:** Vì sao `MaSPNguon` đơn lẻ không phù hợp để xác định sản phẩm? Tổ hợp cột nào phù hợp với danh mục **hiện hành** trong ví dụ?
2. **COUNTIF và COUNTIFS:** Trong tblDanhMuc, giá trị đếm cho **POS/0012**, **WEB/0012**, **POS/0013** lần lượt bằng bao nhiêu khi đếm chỉ `MaSPNguon` và khi đếm khóa ghép? Dòng nào thiếu khóa?
3. **Kiểm tra từ fact:** Viết công thức trong tblBanHang xác định số dòng danh mục khớp và trạng thái `KHOP_1 / KHONG_TIM_THAY / NHIEU_BAN_GHI / THIEU_KHOA`. Tính số dòng và tiền của từng trạng thái.
4. **Đánh giá rủi ro JOIN:** Nếu Merge rồi Expand không kiểm tra, bảng 6 dòng có thể thành bao nhiêu dòng, tổng tiền bao nhiêu? Giải thích phần chênh.
5. **Dữ liệu mới:** Thêm một dòng bán **L07/O06, WEB/0012, SoLuong = 2, DonGiaVND = 300.000**. Tính tiền dòng, tổng tiền bán mới, số dòng khớp duy nhất và khoản tiền chưa ánh xạ.
6. **Khắc phục có phê duyệt:** Giả sử data owner xác nhận **POS/0013 đúng là P02**, còn bản ánh xạ đến P99 không được dùng trong danh mục hiện hành và được chuyển ra vùng ngoại lệ/lịch sử theo quy tắc. Sau khi đã kiểm tra và cập nhật bảng tham chiếu hiện hành, trạng thái L02 thay đổi thế nào? Với cả L07, tổng tiền khớp duy nhất và tổng tiền còn không tìm thấy là bao nhiêu?

### Đáp án tự đối chiếu

**1. Khóa:** `MaSPNguon = 0012` tồn tại trong cả POS và WEB nhưng trỏ tới P01 và P03. Cần **(HeThongNguon, MaSPNguon)** để xác định một sản phẩm theo danh mục hiện hành; ngày hiệu lực sẽ cần thêm khi lưu lịch sử.

**2. Kết quả đếm:**

| Khóa mẫu | COUNTIF chỉ MaSPNguon | COUNTIFS HeThongNguon + MaSPNguon |
|---|---:|---:|
| POS/0012 | **2** | **1** |
| WEB/0012 | **2** | **1** |
| POS/0013 | **2** | **2** |

Dòng **WEB/(trống)** thiếu MaSPNguon nên phải là **THIEU_KHOA**, không kết luận hợp lệ chỉ dựa vào số đếm.

**3. Công thức và kết quả:**

~~~excel
=COUNTIFS(
    tblDanhMuc[HeThongNguon],[@HeThongNguon],
    tblDanhMuc[MaSPNguon],[@MaSPNguon]
)
~~~

Sau đó phân loại: **0 → KHONG_TIM_THAY**, **1 → KHOP_1**, **lớn hơn 1 → NHIEU_BAN_GHI**, với **thiếu khóa được kiểm tra trước**. Kết quả: **4 dòng KHOP_1 = 1.250.000 VND**, **1 dòng NHIEU_BAN_GHI = 250.000 VND**, **1 dòng KHONG_TIM_THAY = 120.000 VND**. Tổng vẫn **1.620.000 VND**.

**4. Khi Merge và Expand:** L02 khớp hai dòng POS/0013 nên số dòng có thể tăng từ **6 lên 7**, tổng tiền tăng từ **1.620.000 lên 1.870.000 VND**. **250.000 VND tăng thêm là nhân dòng**, không phải bán hàng mới. Cần sửa khóa tham chiếu hoặc cách ghép, không sửa thủ công tổng.

**5. Sau khi thêm L07:** L07 tiền `2 × 300.000 = 600.000 VND`, khóa **WEB/0012** khớp duy nhất **P03**. Tổng mới **1.620.000 + 600.000 = 2.220.000 VND**, gồm **7 dòng bán**. Dòng khớp duy nhất tăng từ 4 lên **5 dòng**, tiền khớp duy nhất từ **1.250.000 lên 1.850.000 VND**; tiền chưa ánh xạ vẫn **370.000 VND** (L02 + L05).

**6. Sau khi owner xác nhận POS/0013 → P02 và loại mâu thuẫn khỏi tập hiện hành:** L02 chuyển từ **NHIEU_BAN_GHI** sang **KHOP_1**; thêm **250.000 VND** được phân loại đáng tin. Với L07, tổng tiền khớp duy nhất là **2.100.000 VND**, còn **120.000 VND** của L05 (POS/0099) **KHONG_TIM_THAY**. Tổng nguồn vẫn là **2.220.000 VND** và không xóa giao dịch.

### Tự mở rộng

Giả sử `MaSPNguon` có mã ký tự **A*7** và **A17** trong cùng hệ thống. Hãy giải thích vì sao một COUNTIF dùng tiêu chí `"A*7"` có thể trả kết quả không mong muốn; thử escape dấu `*` hoặc sử dụng kiểm tra so sánh chữ thật. Nếu hệ thống phân biệt `ab12` với `AB12`, giải thích vì sao cần giải pháp kiểm tra khác COUNTIF mặc định.

## 15. Checklist trước khi dùng tra cứu Excel cho BI

- [ ] Đã xác định **grain** của bảng dữ liệu và bảng tra cứu; biết mã nào được phép lặp ở mỗi bảng.
- [ ] Khóa tra cứu được chọn theo **phạm vi nghiệp vụ**: nguồn, chi nhánh, đối tượng, ngày hiệu lực khi cần.
- [ ] Các cột mã được nhập là **Text** theo quy tắc, giữ được số 0 đầu và bản gốc để truy vết.
- [ ] Đã kiểm tra **khóa rỗng, chuỗi khoảng trắng, khác kiểu và ký tự đặc biệt** trước khi COUNTIF.
- [ ] Đã dùng **COUNTIF** để khảo sát tần suất và **COUNTIFS** cho khóa ghép, không coi mọi mã lặp đơn cột đều là lỗi.
- [ ] Đã xác định trường hợp **một khóa có nhiều phiên bản lịch sử hợp lệ** và lựa chọn đúng phạm vi tra cứu tại thời điểm cần xem.
- [ ] Có cột **SoKhopDanhMuc** và trạng thái **KHOP_1 / KHONG_TIM_THAY / NHIEU_BAN_GHI / THIEU_KHOA**.
- [ ] XLOOKUP/VLOOKUP chỉ trả kết quả để công bố **khi có đúng một ánh xạ hợp lệ**.
- [ ] Không dùng Remove Duplicates hay gán mã theo cảm tính để che xung đột; có owner phê duyệt.
- [ ] Đã đối soát **số dòng, tổng tiền và số tiền chưa phân loại** trước/sau Merge hoặc đổi danh mục.
- [ ] Các dòng ngoại lệ được lưu, phân công xử lý và kiểm tra lại sau khi bổ sung/sửa ánh xạ.
- [ ] Sau refresh, thay đổi nguồn hoặc phiên bản Excel, đã kiểm tra **công thức, trạng thái và KPI** với bộ dữ liệu mẫu.

**Kết luận:** **COUNTIF** giúp phát hiện một mã xuất hiện bao nhiêu lần, nhưng **chọn đúng khóa** mới cho biết sự lặp đó có thực sự sai không. Trong báo cáo BI, phải xác định **độ hạt và phạm vi khóa**, dùng **COUNTIFS khi cần nhiều trường**, kiểm tra **đúng một kết quả tra cứu**, rồi mới gán thuộc tính và đối soát. Làm đúng các bước này giúp Excel trở thành công cụ kiểm tra và chuẩn hóa đáng tin, tránh việc một mã danh mục mơ hồ làm sai doanh thu hay phân tích sản phẩm trên dashboard.
