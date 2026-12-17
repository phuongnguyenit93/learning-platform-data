# Đồng chi trả, phần vượt quyền lợi và dịch vụ do người bệnh tự chi trả

> **Trọng tâm bài học:** Tách đồng chi trả, chênh lệch ngoài cơ sở, vượt giới hạn và tự chi trả toàn bộ để giải thích đúng phần NB/BH trên từng dòng dịch vụ. **Nguyên tắc cốt lõi:** Chỉ phân bổ từ đầu vào đã phê duyệt, giữ phiên bản có thể tái hiện và đối chiếu số phân bổ độc lập với số đã thu hoặc hoàn.

## Mục tiêu học tập

- Phân loại đúng bốn thành phần NB chịu và gắn mỗi thành phần với căn cứ đầu vào.
- Tính bảng phân bổ từng dòng, tổng NB/BH và số dư cuối; kiểm chứng đủ ba nhóm đẳng thức ở mục 4.
- Thiết kế ảnh chụp phân bổ có định danh dòng, quyết định, thứ tự và phiên bản số dư để tái hiện kết quả.
- Đối chiếu thay đổi khi hủy một dòng dùng chung giới hạn, phân biệt chênh lệch cần hoàn với khoản hoàn thành công.
- Viết tiêu chí nghiệm thu cho gửi lại sự kiện, gộp hồ sơ, sửa kết quả và truy cập ngoài quyền mà không tự quyết định quyền lợi thực tế.

## Phạm vi bài học

Trong phân tích vận hành cơ sở y tế, một dòng dịch vụ có thể được phân bổ cho nhiều bên. Nếu hệ thống chỉ lưu hai cột “bảo hiểm” và “người bệnh”, nhân viên khó giải thích vì sao người bệnh có phần tự trả, phần nào thay đổi khi hủy dịch vụ và số nào mới chỉ là kết quả phân bổ.

Bài này tập trung vào **mô hình dữ liệu, luồng xử lý và đối soát của một bài toán phân bổ giả lập**. Kiến thức BA nền tảng đã được trình bày ở BUSINESS_ANALYSIS nên không nhắc lại cách viết yêu cầu hay kỹ thuật khai thác yêu cầu chung.

> Tất cả mã, số tiền, tỷ lệ, giới hạn, thứ tự phân bổ và quyết định trong bài là dữ liệu học tập hư cấu. Trong tình huống mô phỏng, chúng đã được đầu mối có thẩm quyền bên ngoài bộ máy phân bổ phê duyệt trước và truyền vào dưới dạng dữ liệu đầu vào. Bài không xác định người nào đủ điều kiện bảo hiểm, không diễn giải quyền lợi pháp lý, không hướng dẫn lập hóa đơn thực tế, thu tiền thực tế, chẩn đoán hay điều trị. Không dùng kết quả phân bổ hoặc trạng thái thanh toán để quyết định việc cung cấp chăm sóc.

Sau khi học, người đọc cần phân biệt được nguyên nhân của từng khoản phân bổ, truy lại phiên bản đầu vào và giải thích được thay đổi khi một dòng dịch vụ được điều chỉnh trong bộ dữ liệu mô phỏng.

## 1. Vì sao cần tách các phần người bệnh chịu?

Một tổng “người bệnh tự trả 400.000 đồng giả lập” có thể gồm:

- Một phần đồng chi trả trên cơ sở phân bổ đã được phê duyệt.
- Một phần chênh lệch giữa giá trị dòng dịch vụ và cơ sở phân bổ.
- Một phần vượt số dư giới hạn phân bổ còn lại.
- Một dịch vụ được đầu vào chỉ định là tự chi trả toàn bộ.

Các nguyên nhân này khác nhau. Chúng cần mã lý do, căn cứ và cách điều chỉnh riêng. Không được gán toàn bộ phần ngoài bên chi trả thành “đồng chi trả”, cũng không được coi mọi phần ngoài cơ sở phân bổ là “vượt hạn mức”.

Trong bài, dùng hai nhãn:

- **NB:** bên người bệnh trong dữ liệu mô phỏng.
- **BH:** bên chi trả giả lập trong dữ liệu mô phỏng, không đại diện một chương trình bảo hiểm thực tế.

Nếu có thêm bên bảo lãnh hoặc bên chi trả khác, phải mở rộng mô hình theo đầu vào đã được phê duyệt. Không cộng thêm một bên thứ ba vào các công thức hai bên của bài.

### 1.1. Bốn thành phần cần giải thích

| Thành phần | Ý nghĩa trong mô hình giả lập | Căn cứ được truyền vào |
|---|---|---|
| Đồng chi trả | Phần NB được phân bổ theo tỷ lệ trên cơ sở đã duyệt | Tỷ lệ và cơ sở phân bổ của đúng phiên bản |
| Chênh lệch ngoài cơ sở | Phần giá trị dòng không nằm trong cơ sở phân bổ, đã được chỉ định phân bổ cho NB | Giá trị dòng, cơ sở và mã lý do |
| Vượt giới hạn còn lại | Phần BH danh nghĩa không thể phân bổ vì số dư giới hạn mô phỏng không đủ; đầu vào đã duyệt quy định phần này sang NB | Loại giới hạn, số dư đầu kỳ phân bổ, thứ tự dòng và quyết định phân bổ |
| Tự chi trả toàn bộ | Toàn bộ giá trị dòng thuộc NB theo quyết định đầu vào | Phân loại dòng và tham chiếu quyết định đã duyệt |

**Quyền lợi chưa dùng** trong bài chỉ là tên hiển thị của số dư giới hạn phân bổ mô phỏng. Số dư đó không phải tiền đã thu, khoản hoàn lại, khoản giảm giá hay cam kết BH sẽ thanh toán.

Thiếu đầu vào không đồng nghĩa với tự chi trả. Khi chưa có quyết định cho một dòng, hệ thống ghi nhận “chưa đủ dữ liệu phân bổ” thay vì mặc định đẩy toàn bộ sang NB.

## 2. Phân biệt đối tượng nghiệp vụ trước khi phân bổ

Không lấy mã lịch hẹn làm khóa duy nhất để chia phần các bên.

| Đối tượng | Vai trò với bài toán |
|---|---|
| Hồ sơ người bệnh | Tham chiếu đúng chủ thể giả lập và quyết định liên quan; không tự chứng minh quyền lợi |
| Lịch hẹn | Phục vụ sắp xếp thời gian; lịch hẹn trùng không tự tạo thêm dòng phân bổ |
| Lượt khám | Nhóm các hoạt động vận hành của một lượt; một hồ sơ có thể có nhiều lượt |
| Chỉ định dịch vụ | Tham chiếu nhu cầu dịch vụ và từng dòng có thể được phân bổ |
| Kết quả | Sản phẩm được quản lý phiên bản riêng; chỉnh kết quả không tự thay đổi phần các bên |
| Dòng giá trị dịch vụ | Đầu vào số lượng, đơn vị và giá trị đã duyệt của một dịch vụ trong tình huống |
| Phiên bản phân bổ | Ảnh chụp đầu vào và kết quả chia phần cho các bên |
| Bản ghi thu/hoàn mô phỏng | Mô tả dòng tiền giả lập độc lập với phiên bản phân bổ |

Một chỉ định có nhiều dòng thì mỗi dòng cần định danh ổn định. Khi cùng thông điệp được gửi lại, hệ thống nhận ra đó là bản gửi lại chứ không coi là một dịch vụ mới.

Khi hai hồ sơ được xác nhận trùng và được người có thẩm quyền phê duyệt liên kết/gộp, giữ mã cũ trong lịch sử và tham chiếu tới mã hợp nhất. Không tự cộng hoặc làm mới số dư giới hạn chỉ vì thay đổi mã hồ sơ; việc liên kết nguồn số dư cũng phải có quyết định được duyệt.

## 3. Hợp đồng đầu vào của bộ máy phân bổ mô phỏng

Bộ máy trong bài chỉ thực hiện phép phân bổ theo dữ liệu đã duyệt. Nó **không quyết định** dịch vụ có được bảo hiểm hay không, không suy tỷ lệ từ loại thẻ, tên người bệnh, tuổi hoặc kết quả chuyên môn.

### 3.1. Dữ liệu tối thiểu

| Nhóm | Trường minh họa | Điểm phải làm rõ |
|---|---|---|
| Định danh | patientRef, encounterRef, orderLineId | Liên kết đúng hồ sơ, lượt và dòng chỉ định |
| Giá trị dòng | quantity, unit, lineAmount, currency | Đơn vị nhất quán; bài dùng số nguyên đồng giả lập |
| Phân loại đã duyệt | allocationMode, decisionRef | Phân bổ hai bên hay tự trả; phải có nguồn quyết định |
| Cơ sở | approvedBaseAmount, differenceReason | Không tự suy cơ sở từ giá trị dòng |
| Đồng chi trả | approvedCopayRate | Tỷ lệ áp dụng trên cơ sở nào, trước hay sau giới hạn |
| Giới hạn | limitPoolRef, openingAvailableAmount | Giới hạn tính trên phần BH hay tổng giá trị; phạm vi dùng chung |
| Thứ tự | approvedPriority | Dòng nào sử dụng số dư trước; không lấy thứ tự màn hình làm quy tắc ngầm |
| Phiên bản | decisionVersion, snapshotVersion | Kết quả phải truy lại đúng bộ đầu vào |
| Điều chỉnh | cancellationRef, replacementOf | Quyết định nào cho phép đảo và phân bổ lại |
| Kiểm soát | sourceEventId, expectedVersion | Chống xử lý lặp và ghi đè phiên bản mới |

Trong bộ dữ liệu của bài:

1. Chỉ có một nhóm giới hạn dùng chung cho các dòng được phân bổ hai bên.
2. Giới hạn được đo trên **phần BH sau khi tính đồng chi trả**, không phải trên tổng giá trị dịch vụ.
3. Đồng chi trả được tính trên cơ sở đã duyệt, **trước** bước giới hạn BH.
4. Chênh lệch ngoài cơ sở và phần BH danh nghĩa vượt giới hạn được quyết định đầu vào phân bổ cho NB.
5. Dòng tự trả toàn bộ không sử dụng số dư giới hạn.
6. Thứ tự phân bổ đã được duyệt là A rồi B; không phụ thuộc thời điểm người dùng bấm xem.
7. Khi có một hủy hợp lệ và được phê duyệt, nhóm phân bổ được tính lại theo cùng thứ tự trên tập dòng còn hiệu lực. Phiên bản cũ được giữ lại.
8. Dữ liệu có số nguyên, mọi phép tính trong ví dụ đều ra số nguyên. Không cần áp dụng quy tắc làm tròn.

Đây là **bộ giả định riêng của bài tập**, không phải thứ tự tính của một loại bảo hiểm ngoài đời. Nếu đầu vào dùng giới hạn trên tổng giá trị, nhiều nhóm giới hạn hoặc cách làm tròn khác, phải có mô hình và phép kiểm chứng riêng; không dùng lại công thức dưới đây bằng cách đổi nhãn.

### 3.2. Dữ liệu chưa đủ thì xử lý thế nào?

- Có tỷ lệ nhưng thiếu cơ sở: ghi rõ thiếu cơ sở; không nhân tỷ lệ với toàn bộ giá trị dòng.
- Có số dư nhưng không rõ giới hạn đo trên khoản nào: yêu cầu nguồn có thẩm quyền bổ sung dữ liệu; chưa phát hành phân bổ.
- Phân loại tự trả nhưng không có tham chiếu quyết định: giữ trạng thái chưa đủ căn cứ; không coi sự im lặng là chấp thuận.
- Hai phản hồi có phiên bản khác nhau: giữ cả hai, xác định phiên bản áp dụng theo quy trình đã duyệt, không tự chọn số có lợi hơn hoặc mới đến hơn.
- Hai lượt cùng dùng một nhóm giới hạn: cần điều phối số dư theo phiên bản; không cho cả hai cùng tiêu thụ một ảnh chụp số dư cũ.

Những trạng thái trên chỉ tạm dừng **luồng phân bổ mô phỏng**. Chúng không phải trạng thái được phép dùng để chặn tiếp nhận hay chăm sóc.

## 4. Công thức của bộ dữ liệu giả lập

Với dòng phân bổ hai bên thứ `i`, đặt:

- `G_i`: giá trị dòng.
- `B_i`: cơ sở phân bổ đã duyệt, với `0 <= B_i <= G_i`.
- `r_i`: tỷ lệ đồng chi trả đã duyệt, trong khoảng từ 0 đến 1.
- `R_i`: số dư giới hạn BH khả dụng trước dòng, không âm.
- `C_i = B_i * r_i`: đồng chi trả.
- `D_i = G_i - B_i`: chênh lệch ngoài cơ sở.
- `H_i = B_i - C_i`: phần BH danh nghĩa trước giới hạn.
- `P_i = min(H_i, R_i)`: phần được phân bổ cho BH.
- `E_i = H_i - P_i`: phần vượt giới hạn, theo đầu vào của bài chuyển sang NB.
- `N_i = C_i + D_i + E_i`: tổng phân bổ cho NB.
- `R_next = R_i - P_i`: số dư sau dòng.

Để tránh nhầm cách hiển thị công thức, có thể đọc cùng nội dung bằng ký hiệu thuần văn bản:

```text
dong_chi_tra = co_so_da_duyet * ty_le_da_duyet
chenh_lech = gia_tri_dong - co_so_da_duyet
BH_danh_nghia = co_so_da_duyet - dong_chi_tra
BH_phan_bo = min(BH_danh_nghia, so_du_truoc_dong)
vuot_gioi_han = BH_danh_nghia - BH_phan_bo
NB_phan_bo = dong_chi_tra + chenh_lech + vuot_gioi_han
so_du_sau_dong = so_du_truoc_dong - BH_phan_bo
```

Với dòng được duyệt tự chi trả toàn bộ:

```text
NB_tu_tra_toan_bo = gia_tri_dong
BH_phan_bo = 0
dong_chi_tra = 0
chenh_lech = 0
vuot_gioi_han = 0
so_du_sau_dong = so_du_truoc_dong
```

Không ghi thêm cùng giá trị đó vào cột chênh lệch. Một đồng giá trị chỉ thuộc một thành phần giải thích trong cùng phiên bản.

### Các đẳng thức cần giữ

```text
Với từng dòng:
gia_tri_dong = BH_phan_bo + NB_phan_bo

Với cả nhóm:
tong_gia_tri = tong_BH + tong_NB
tong_NB = tong_dong_chi_tra
        + tong_chenh_lech
        + tong_vuot_gioi_han
        + tong_tu_tra_toan_bo

Với giới hạn:
so_du_dau = tong_BH_phan_bo + so_du_cuoi
```

Đẳng thức cuối chỉ áp dụng cho ảnh chụp của nhóm trong bài, khi không có khoản giữ chỗ khác hoặc lượt khác cùng dùng số dư. Nếu có giữ chỗ ngoài nhóm, cần biểu diễn riêng để tránh trừ hai lần.

## 5. Sản phẩm mẫu: ba dòng dịch vụ và một giới hạn chung

### 5.1. Dữ kiện đã được phê duyệt trong tình huống

- Hồ sơ giả lập: NB-M07.
- Lượt giả lập: LK-M07.
- Phiên bản quyết định đầu vào: QD-M07-v1.
- Nhóm giới hạn: POOL-M07; số dư mở đầu 600.000 đồng giả lập.
- Tiền tệ hiển thị: VND giả lập; không có giảm giá, thuế, tiền đặt trước hay bên chi trả thứ ba.
- Thứ tự được duyệt: A trước B; C không tham gia nhóm giới hạn.
- Tỷ lệ đồng chi trả của A và B: 20% trên cơ sở đã duyệt.
- Các dịch vụ dùng mã trung tính, không mô tả chỉ định chuyên môn.

| Dòng | Giá trị dòng | Cơ sở đã duyệt | Phân loại đã duyệt |
|---|---:|---:|---|
| A / DV-MA | 1.000.000 | 800.000 | Phân bổ hai bên |
| B / DV-MB | 600.000 | 600.000 | Phân bổ hai bên |
| C / DV-MC | 250.000 | Không áp dụng | Tự chi trả toàn bộ |

### 5.2. Phân bổ dòng A

- Đồng chi trả: 800.000 × 20% = **160.000**.
- Chênh lệch ngoài cơ sở: 1.000.000 − 800.000 = **200.000**.
- BH danh nghĩa: 800.000 − 160.000 = **640.000**.
- BH được phân bổ: min(640.000; 600.000) = **600.000**.
- Phần vượt giới hạn: 640.000 − 600.000 = **40.000**.
- NB được phân bổ: 160.000 + 200.000 + 40.000 = **400.000**.
- Số dư giới hạn sau A: **0**.

Khoản 40.000 là phần vượt giới hạn theo định nghĩa bộ dữ liệu. Khoản 200.000 là chênh lệch ngoài cơ sở. Gộp hai khoản này thành một lý do sẽ làm mất căn cứ đối chiếu.

### 5.3. Phân bổ dòng B và C

Dòng B có đồng chi trả 120.000, BH danh nghĩa 480.000 nhưng số dư còn lại bằng 0. Vì vậy BH được phân bổ 0; phần vượt giới hạn là 480.000; tổng phần NB là 600.000.

Dòng C phân bổ 250.000 cho NB theo quyết định tự trả toàn bộ. Không ghi 250.000 này thành đồng chi trả hay vượt giới hạn.

### 5.4. Bảng kết quả của phiên bản PB-M07-v1

Đơn vị: đồng giả lập.

| Dòng | Giá trị | Đồng chi trả | Chênh lệch | Vượt giới hạn | Tự trả toàn bộ | Tổng NB | BH |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 1.000.000 | 160.000 | 200.000 | 40.000 | 0 | 400.000 | 600.000 |
| B | 600.000 | 120.000 | 0 | 480.000 | 0 | 600.000 | 0 |
| C | 250.000 | 0 | 0 | 0 | 250.000 | 250.000 | 0 |
| **Tổng** | **1.850.000** | **280.000** | **200.000** | **520.000** | **250.000** | **1.250.000** | **600.000** |

Đối chiếu:

```text
1.250.000 + 600.000 = 1.850.000
280.000 + 200.000 + 520.000 + 250.000 = 1.250.000
600.000 số dư đầu = 600.000 BH phân bổ + 0 số dư cuối
```

Phiên bản phân bổ phải lưu QD-M07-v1, ảnh chụp số dư đầu, thứ tự A/B, danh sách dòng và mã lý do của các thành phần. Chỉ lưu bảng tổng cuối cùng sẽ không đủ để tái hiện phép phân bổ.

### 5.5. Số dư quyền lợi chưa dùng

Xét **một ca độc lập**, vẫn ba dòng như trên nhưng quyết định đầu vào khác đã duyệt số dư mở đầu **1.500.000**:

- A được phân bổ BH 640.000, NB 360.000.
- B được phân bổ BH 480.000, NB 120.000.
- C được phân bổ NB 250.000.
- Tổng BH: **1.120.000**.
- Tổng NB: **730.000**.
- Số dư giới hạn cuối: **380.000**.

Không đem 380.000 trừ tiếp vào phần NB. Theo bộ đầu vào của ca này, số dư chỉ phục vụ giới hạn BH; không có quyết định dùng nó để xóa đồng chi trả, chênh lệch hoặc dịch vụ tự trả.

Hai ca số dư 600.000 và 1.500.000 là hai bài toán độc lập, không cộng dồn và không cập nhật cùng một lịch sử số dư.

### 5.6. Hồ sơ đầu ra và tiêu chí nghiệm thu đầu-cuối

Với ca số dư **600.000**, sản phẩm bàn giao gồm bảng từng dòng ở mục 5.4, ảnh chụp PB-M07-v1 và bộ tiêu chí dưới đây. Mục 8 nối tiếp ca này bằng nhánh hủy đã duyệt; không ghép sổ BH nhận 200.000 ở mục 7 vào nhánh hủy.

| Thành phần bàn giao | Nội dung bắt buộc của ca |
|---|---|
| Ảnh chụp đầu vào | NB-M07, LK-M07, các dòng A/B/C, QD-M07-v1, POOL-M07, số dư đầu 600.000, thứ tự A/B, đơn vị đồng giả lập |
| Bản phân bổ phát hành | PB-M07-v1: NB 1.250.000; BH 600.000; bốn thành phần NB đúng bảng mục 5.4; số dư cuối 0; người rà soát và trạng thái phát hành |
| Bảng giải thích cho NB | Chỉ dữ liệu thuộc phạm vi được xem: từng thành phần NB, phần BH, phiên bản, căn cứ giải thích được phép hiển thị; không kèm nhật ký thô |
| Chuỗi điều chỉnh của nhánh hủy | HUY-M07-v1, PB-M07-v2 thay thế v1: B/C còn hiệu lực; NB 370.000; BH 480.000; số dư cuối 120.000; yêu cầu hoàn riêng 880.000 chờ phê duyệt/xử lý |
| Dấu vết | Người thao tác, vai trò, phiên bản nguồn/đích, sự kiện nguồn, quyết định, thời điểm và kết quả; v1 không bị ghi đè |

| Mã | Given — Dữ kiện | When — Thao tác | Then — Kết quả cần kiểm chứng |
|---|---|---|---|
| NT-01 | Đủ đầu vào mục 5.1, số dư 600.000, thứ tự A/B | Lập và rà soát bản phân bổ | Kết quả từng dòng khớp mục 5.4; tổng NB + BH = 1.850.000; phát hành theo quyền |
| NT-02 | Có tỷ lệ 20% nhưng thiếu cơ sở đã duyệt của A | Yêu cầu lập bản phân bổ | Ghi rõ thiếu cơ sở, chưa phát hành; không mặc định A tự trả và không dùng trạng thái này chặn chăm sóc |
| NT-03 | PB-M07-v1 đã phát hành, cùng sự kiện nguồn được gửi lại | Tiếp nhận lần nữa | Nhận ra sự kiện đã xử lý, trả tham chiếu kết quả cũ; không tạo thêm dòng hay tiêu thụ thêm số dư |
| NT-04 | Nhánh hủy mục 8: thu NB 1.250.000, chưa nhận BH; HUY-M07-v1 đã duyệt | Phát hành PB-M07-v2 | NB còn 370.000, BH 480.000; chênh lệch thừa NB 880.000; chưa tự coi là đã hoàn |
| NT-05 | Yêu cầu hoàn 880.000 của nhánh hủy đã có và chưa rõ kết quả | Nhận lại cùng mã hủy và phiên bản đích | Tra cứu yêu cầu cũ, không tạo thêm yêu cầu; giữ thu ròng 1.250.000 cho tới khi xác nhận thành công, khi đó mới còn 370.000 |
| NT-06 | Ảnh chụp nguồn của một lệnh không còn là phiên bản hiện hành | Cố phát hành từ ảnh chụp cũ | Báo xung đột phiên bản, không ghi đè hoặc tiêu thụ số dư lần nữa; tải nguồn hiện hành và rà soát lại trước khi phát hành |

**Ba lựa chọn thiết kế cần giải thích:**

1. **Lưu các thành phần, không chỉ tổng NB:** 400.000 của A gồm ba nguyên nhân khác nhau. Nhờ tách chúng, bảng giải thích và phép điều chỉnh không mất căn cứ.
2. **Chụp cả nhóm giới hạn và thứ tự:** A sử dụng số dư trước B; khi hủy A, phần NB của B cũng thay đổi. Ảnh chụp cấp nhóm giúp tái hiện cả ảnh hưởng chéo thay vì chỉ đảo một dòng.
3. **Tách phát hành phân bổ khỏi ghi nhận tiền:** PB-M07-v2 làm rõ chênh lệch 880.000 nhưng không chứng minh giao dịch hoàn thành công. Hai vòng đời riêng tránh sửa số thu chỉ để bảng đối chiếu trông như đã khớp.

## 6. Luồng vận hành và ranh giới trách nhiệm

```mermaid
flowchart TD
    A["Nhận gói đầu vào đã phê duyệt"] --> B{"Đủ khóa, phiên bản và đơn vị?"}
    B -- "Không" --> X["Ghi vấn đề dữ liệu phân bổ"]
    B -- "Có" --> C["Chụp dòng dịch vụ và số dư"]
    C --> D["Phân bổ theo thứ tự đã duyệt"]
    D --> E{"Các tổng đối chiếu khớp?"}
    E -- "Không" --> X
    E -- "Có" --> F["Lưu phiên bản và căn cứ từng thành phần"]
    F --> G["Rà soát, phê duyệt phiên bản theo phân quyền"]
    G --> H["Phát hành bảng giải thích mô phỏng"]
    H --> I["Đối chiếu riêng bản ghi thu và hoàn giả lập"]
    X --> J["Chờ nguồn có thẩm quyền bổ sung hoặc thay thế"]
```

Sơ đồ chỉ biểu diễn phân bổ. Nó không có nhánh “từ chối chăm sóc”, “được khám” hay “được điều trị”.

### Các điểm BA cần xác định rõ

1. **Điểm chụp dữ liệu:** phiên bản dùng bộ dòng và số dư nào, không lấy lẫn dữ liệu đang thay đổi.
2. **Điểm phê duyệt:** ai được duyệt đầu vào, ai được duyệt phát hành kết quả; hai việc có thể thuộc hai vai trò khác nhau.
3. **Điểm hiển thị:** bảng đang là bản nháp, đã rà soát hay đã bị thay thế.
4. **Điểm xử lý thay đổi:** thay đổi dòng hoặc quyết định tạo phiên bản mới; không ghi đè bản đã phát hành.
5. **Điểm bàn giao:** bảng giải thích và bản ghi thu/hoàn tham chiếu cùng phiên bản, nhưng có trạng thái riêng.
6. **Điểm xử lý tranh chấp dữ liệu:** chuyển yêu cầu về nguồn phê duyệt, không cho nhân viên vận hành tự quyết định lại tỷ lệ hay trách nhiệm trả.

## 7. Phân bổ khác với đã thu và đã nhận

Ở PB-M07-v1, BH được phân bổ 600.000. Con số đó không có nghĩa đã nhận được 600.000 từ BH.

Giả sử sổ mô phỏng ghi:

| Bên | Được phân bổ | Thu/nhận thành công | Đã hoàn | Thu ròng | Phần còn thiếu để khớp phân bổ |
|---|---:|---:|---:|---:|---:|
| NB | 1.250.000 | 1.250.000 | 0 | 1.250.000 | 0 |
| BH | 600.000 | 200.000 | 0 | 200.000 | 400.000 |

Số thu ròng toàn nhóm là 1.450.000, khác tổng giá trị 1.850.000 vì còn 400.000 chưa được ghi nhận nhận từ BH trong sổ giả lập. Không tự chuyển 400.000 đó sang NB để làm cho cột còn thiếu về 0.

Cần tách tối thiểu:

- Trạng thái phân bổ: chưa đủ dữ liệu, nháp, đã duyệt, bị thay thế.
- Trạng thái thu/hoàn giả lập: chờ xử lý, thành công, thất bại, chưa rõ kết quả.
- Trạng thái đối chiếu: khớp, thiếu, thừa hoặc cần xác minh.

Nếu thông điệp ghi nhận thu bị gửi lại sau lỗi mạng, tra cứu bằng mã giao dịch trước khi ghi thêm. “Chưa rõ kết quả” không được đổi thành “chưa thu” chỉ để thử lại.

## 8. Hủy dịch vụ đã ghi nhận thu: không chỉ trả lại phần NB của dòng bị hủy

Phần này tiếp tục **ca số dư 600.000**, không dùng ca số dư 1.500.000. Đây là nhánh độc lập với sổ minh họa ở mục 7, không kế thừa khoản BH đã nhận 200.000 của mục đó.

### 8.1. Đầu vào điều chỉnh đã được phê duyệt

Giả sử:

- PB-M07-v1 đã phát hành.
- Sổ mô phỏng đã ghi nhận NB nộp 1.250.000; BH chưa có khoản nhận nào trong nhánh này.
- A chưa thực hiện; yêu cầu hủy A đã được đầu mối có thẩm quyền phê duyệt trong quyết định HUY-M07-v1.
- Quyết định đó cho phép đảo phân bổ A và tính lại toàn nhóm trên các dòng còn hiệu lực, dùng lại số dư mở đầu 600.000.
- B và C vẫn còn hiệu lực; quy tắc và giá trị của chúng không đổi.
- Quy trình mô phỏng yêu cầu phê duyệt riêng yêu cầu hoàn, không tự thực hiện hoàn từ một phép tính.

### 8.2. Tính lại phiên bản PB-M07-v2

Sau khi loại A:

- B có cơ sở 600.000, đồng chi trả 120.000 và BH danh nghĩa 480.000.
- Số dư 600.000 đủ cho phần BH của B nên BH được phân bổ 480.000.
- Phần vượt giới hạn của B từ 480.000 về 0.
- NB của B từ 600.000 về 120.000.
- C giữ nguyên NB 250.000.

| Chỉ tiêu | PB-M07-v1 | PB-M07-v2 | Thay đổi |
|---|---:|---:|---:|
| Tổng giá trị còn hiệu lực | 1.850.000 | 850.000 | −1.000.000 |
| Tổng phân bổ BH | 600.000 | 480.000 | −120.000 |
| Tổng phân bổ NB | 1.250.000 | 370.000 | −880.000 |
| Số dư giới hạn cuối | 0 | 120.000 | +120.000 |

Sự giảm 880.000 của NB gồm:

- Bỏ phần NB của A: **400.000**.
- Giảm phần NB của B do phân bổ lại: **480.000**.

Nếu chỉ tạo khoản hoàn giả lập 400.000 theo phần NB cũ của A, sổ sẽ còn thừa 480.000 so với PB-M07-v2. Đây là lý do việc hủy có thể ảnh hưởng các dòng khác dùng chung giới hạn.

### 8.3. Đối chiếu trước và sau yêu cầu hoàn mô phỏng

```text
NB đã thu ròng trước hoàn = 1.250.000
NB phân bổ theo v2        =   370.000
Chênh lệch thừa           =   880.000
```

Ghi một yêu cầu hoàn giả lập 880.000, tham chiếu PB-M07-v1, PB-M07-v2 và HUY-M07-v1. Chỉ khi bản ghi hoàn có trạng thái thành công mới ghi nhận:

```text
NB thu ròng = 1.250.000 - 880.000 = 370.000
BH chưa nhận = 480.000
370.000 + 480.000 = 850.000 giá trị còn hiệu lực
```

Khi hoàn đang chờ hoặc thất bại, giữ trạng thái chênh lệch thừa. Không sửa bản ghi thu ban đầu thành 370.000 để làm sổ trông như đã khớp.

Phải lưu liên kết phiên bản và sự kiện đảo. Nếu hai người đồng thời mở yêu cầu hoàn, cùng một mã hủy và phiên bản đích chỉ được có một yêu cầu đang hiệu lực theo khóa chống trùng của tình huống. Gửi lại cùng sự kiện không tạo thêm khoản hoàn.

Nếu BH đã được ghi nhận nhận tiền trong nhánh khác, cần đầu vào đối chiếu/điều chỉnh riêng đã duyệt. Không suy ra cách xử lý khoản đó từ nhánh BH chưa nhận ở đây.

## 9. Các thay đổi dễ bị xử lý nhầm

### 9.1. Đặt trùng lịch

Hai lịch hẹn giống nhau không đủ chứng minh đã có hai dịch vụ. Đối chiếu lịch hẹn, lượt và mã dòng chỉ định. Nếu chỉ có một dòng còn hiệu lực thì chỉ phân bổ một lần. Nếu có hai dòng thật, chuyển xử lý theo quyết định vận hành được phê duyệt; không tự xóa một dòng theo cảm tính.

### 9.2. Gộp hồ sơ trùng

Quyết định gộp do người có quyền phê duyệt. Giữ tham chiếu hồ sơ trước/sau, các phiên bản phân bổ và nguồn số dư. Không tạo lại hạn mức, không hợp nhất các nhóm giới hạn khác nhau chỉ vì hai hồ sơ cùng tên.

Một lần gộp định danh không tự cho phép gộp bản ghi thu, xóa lịch sử hoặc công khai thông tin của hồ sơ cũ cho mọi người dùng hồ sơ mới.

### 9.3. Điều chỉnh kết quả

Kết quả KQ-M07-v2 có thể thay thế KQ-M07-v1 nhưng vẫn giữ dòng dịch vụ, số lượng và giá trị không đổi. Trong trường hợp đó, lưu chuỗi phiên bản kết quả; không tự tạo thêm giá trị dịch vụ, phân bổ hay khoản hoàn.

Nếu có thay đổi nghiệp vụ liên quan đến dòng dịch vụ, cần quyết định điều chỉnh riêng đã duyệt. Bộ máy phân bổ không đọc nội dung chuyên môn để tự kết luận một dòng cần tăng, giảm hoặc tự trả.

### 9.4. Quyết định đầu vào thay thế

Bản QD-M07-v2 đến sau không làm v1 biến mất. Giữ thời điểm tiếp nhận, phạm vi áp dụng và quan hệ thay thế. Phát hành một phiên bản phân bổ mới sau bước rà soát; các bản ghi thu/hoàn cũ vẫn tham chiếu căn cứ lúc chúng được tạo.

### 9.5. Đổi thứ tự phân bổ

Đổi A/B có thể giữ nguyên tổng BH khi giới hạn đã dùng hết, nhưng làm khác phần NB trên từng dòng và ảnh hưởng cách tính thay đổi khi hủy. Vì vậy thứ tự là dữ liệu nghiệp vụ đã duyệt, không phải chi tiết hiển thị có thể tùy ý sắp xếp lại.

## 10. Quyền truy cập và dấu vết

Mô hình vai trò sau chỉ dùng cho tình huống giả lập:

| Vai trò | Được xem hoặc làm | Không được suy rộng |
|---|---|---|
| Tiếp nhận | Định danh cần thiết, mã lượt và trạng thái có/chưa có bảng giải thích | Không sửa tỷ lệ, giới hạn hoặc quyết định phân bổ |
| Đầu mối dữ liệu phân bổ | Xem căn cứ cần thiết, gắn quyết định đã duyệt và lập bản nháp | Không tự quyết định điều kiện bảo hiểm hoặc đổi quy tắc |
| Người rà soát | Kiểm tra bộ đầu vào và duyệt phát hành theo quyền | Không sửa lặng lẽ phiên bản đã phát hành |
| Vai trò đối chiếu mô phỏng | Xem số phân bổ, bản ghi thu/hoàn và chênh lệch của phạm vi được giao | Không cần toàn bộ nội dung kết quả chuyên môn |
| NB giả lập | Xem bảng giải thích của đúng hồ sơ được phép truy cập | Không xem nhật ký thô, hồ sơ khác hoặc dữ liệu nội bộ không thuộc phạm vi |
| Kiểm tra được phân quyền | Xem lịch sử, phiên bản, người thực hiện và quyết định liên quan | Không dùng quyền xem để sửa/xóa dấu vết |

Mỗi thay đổi cần truy được:

- Chủ thể thực hiện và vai trò.
- Đối tượng, phiên bản trước/sau, sự kiện nguồn.
- Quyết định đầu vào và mã lý do.
- Thời điểm nghiệp vụ và thời điểm hệ thống ghi nhận.
- Kết quả xử lý, kể cả từ chối do thiếu quyền hoặc xung đột phiên bản.

Bảng giải thích dành cho NB nên có phần NB/BH, các thành phần NB, trạng thái phiên bản và trạng thái đối chiếu. Không đưa toàn bộ nhật ký, khóa truy cập, hồ sơ người khác hoặc ghi chú nội bộ lên bảng đó.

Về mô hình trao đổi dữ liệu, HL7 FHIR R4 phân biệt phản hồi xử lý yêu cầu bằng ClaimResponse với bản tổng hợp giải thích cho người nhận bằng ExplanationOfBenefit. Đây là tham khảo cấu trúc, không phải nguồn để suy ra tỷ lệ hoặc giới hạn ở Việt Nam. [ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html), [ExplanationOfBenefit](https://hl7.org/fhir/R4/explanationofbenefit.html).

FHIR R4 Provenance hỗ trợ biểu diễn nguồn gốc và hoạt động tạo/sửa một phiên bản; AuditEvent phục vụ ghi nhận sự kiện kiểm tra, đặc biệt trong bảo mật. Thiết kế cụ thể của bài dùng hai hướng tham khảo đó để tách “bản này được tạo từ đâu” với “ai đã truy cập hoặc thao tác”. [Provenance](https://hl7.org/fhir/R4/provenance.html), [AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Tên trường trong bài không phải một hồ sơ triển khai FHIR hoàn chỉnh. Không gửi dữ liệu thật hoặc tuyên bố tuân thủ FHIR chỉ vì có các tên trường tương tự.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả trong mô phỏng | Cách biểu diễn đúng |
|---|---|---|
| Nhân 20% với toàn bộ 1.000.000 của A | Ra 200.000 thay vì 160.000 đồng chi trả | Dùng cơ sở đã duyệt 800.000 |
| Tính 20% sau khi trừ giới hạn | Thay đổi nghĩa của tỷ lệ so với đầu vào | Tính C = 800.000 × 20% = 160.000 trước, rồi mới giới hạn phần BH danh nghĩa 640.000 |
| Gộp chênh lệch và vượt giới hạn | Không giải thích được nguyên nhân tự trả | Tách A thành chênh lệch 200.000 và vượt giới hạn 40.000, mỗi thành phần có mã lý do riêng |
| Thiếu phản hồi nên chuyển sang tự trả | Biến thiếu dữ liệu thành quyết định mới | Ghi chưa đủ dữ liệu phân bổ, nêu trường thiếu và chờ căn cứ đã duyệt trước phát hành |
| Dùng số dư chưa dùng để giảm mọi phần NB | Áp dụng thêm quy tắc chưa được duyệt | Chỉ dùng số dư cho phần BH theo đầu vào; ở ca mục 5.5 giữ NB 730.000 và số dư 380.000 riêng |
| BH chưa chuyển tiền nên tăng phần NB | Nhầm đối chiếu thu với trách nhiệm phân bổ | Giữ BH phân bổ 600.000, ghi riêng đã nhận 200.000 và còn thiếu 400.000 như mục 7 |
| Hủy A chỉ xem A | Bỏ sót thay đổi 480.000 của B | Tính lại đúng phạm vi nhóm đã duyệt: NB của B từ 600.000 về 120.000 ở nhánh mục 8 |
| Ghi đè v1 bằng v2 | Không giải thích được khoản thu cũ | Giữ v1, tạo v2 có replacementOf trỏ v1 và giữ khoản thu cũ tham chiếu căn cứ ban đầu |
| Gộp hồ sơ rồi cấp lại số dư | Phân bổ vượt số dư nguồn | Liên kết nguồn số dư theo phê duyệt, giữ lịch sử sử dụng; không khởi tạo lại POOL-M07 vì đổi mã hồ sơ |
| Sửa kết quả tự sinh thêm phân bổ | Đếm đôi giá trị cùng dòng dịch vụ | KQ-M07-v2 thay thế v1 nhưng cùng dòng B; giữ vòng đời kết quả riêng, chỉ đổi phân bổ khi có đầu vào điều chỉnh liên quan đã duyệt |

## Bài thực hành

Các bài dưới đây độc lập, dùng lại quy tắc đã duyệt ở mục 3. Không cộng số dư hay bản ghi thu giữa các bài.

### Bài 1: số dư 900.000

Giữ A, B, C như mục 5. Số dư đầu được phê duyệt là 900.000, thứ tự A trước B.

Tự lập bảng gồm đồng chi trả, chênh lệch, vượt giới hạn, tự trả toàn bộ, NB và BH. Sau đó xác định số dư cuối.

### Bài 2: yêu cầu hoàn chưa thành công

Ca độc lập có PB-M07-v1 như mục 5.4, sổ đã thu NB 1.250.000 và chưa nhận BH. Sau HUY-M07-v1 đã duyệt, A bị hủy và PB-M07-v2 được phát hành với NB 370.000, BH 480.000. Hệ thống có yêu cầu hoàn giả lập 880.000 nhưng chưa rõ kết quả. Một người dùng gửi lại cùng sự kiện.

Hãy xác định:

1. Phiên bản phân bổ hiện hành.
2. Số NB đã thu ròng được phép hiển thị khi chưa có xác nhận hoàn thành công.
3. Vì sao không tạo một yêu cầu hoàn thứ hai.
4. Những tham chiếu cần dùng để tra cứu.

### Bài 3: chỉnh kết quả nhưng không chỉnh dòng giá trị

KQ-M07-v2 thay thế KQ-M07-v1. Dòng B, số lượng, giá trị và quyết định đầu vào không thay đổi.

Giải thích vì sao cần lưu cả hai phiên bản kết quả nhưng không tự tạo phiên bản phân bổ mới chỉ vì nội dung kết quả đổi. Nếu có yêu cầu thay đổi dòng giá trị, hãy chỉ ra loại quyết định đầu vào nào còn thiếu, không tự đưa ra quyết định thay người có thẩm quyền.

Đầu ra cần có: bảng liên kết dòng B với KQ-M07-v1/v2 và quan hệ thay thế; kết luận có/không đổi phân bổ; danh sách căn cứ cần bổ sung nếu muốn sửa dòng giá trị. Không mô tả nội dung chuyên môn của kết quả.

### Bài 4: thiết kế kiểm soát sau gộp hồ sơ và trùng lịch

Trong một ca kiểm thử độc lập, người có quyền đã duyệt gộp NB-OLD-M07 vào NB-M07. Quyết định giữ nguyên nguồn POOL-M07 và không cấp thêm số dư. Hai lịch LH-M07-1/LH-M07-2 cùng tham chiếu LK-M07 và duy nhất dòng B/DV-MB còn hiệu lực; không có dòng dịch vụ thứ hai. Dòng B vẫn dùng quyết định đã duyệt: giá trị/cơ sở 600.000, tỷ lệ 20%. Người dùng vai trò tiếp nhận yêu cầu đổi tỷ lệ thành 0%, không có quyết định thay thế và không có quyền sửa tỷ lệ.

Thiết kế ba tiêu chí Given–When–Then cho: nhận hai lịch cùng dòng, xử lý quan hệ hồ sơ sau gộp và yêu cầu đổi tỷ lệ trái quyền. Kèm danh sách dữ liệu tiếp nhận được xem và dấu vết cần ghi. Không tính lại phân bổ từ một số dư tự đặt, không tạo quyền lợi hoặc xóa lịch sử do gộp hồ sơ.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Bảng đối chiếu, đơn vị đồng giả lập:

| Dòng | Đồng chi trả | Chênh lệch | Vượt giới hạn | Tự trả toàn bộ | NB | BH | Số dư sau dòng |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 160.000 | 200.000 | 0 | 0 | 360.000 | 640.000 | 260.000 |
| B | 120.000 | 0 | 220.000 | 0 | 340.000 | 260.000 | 0 |
| C | 0 | 0 | 0 | 250.000 | 250.000 | 0 | 0 |
| Tổng | 280.000 | 200.000 | 220.000 | 250.000 | 950.000 | 900.000 | 0 |

A nhận đủ phần BH danh nghĩa 640.000, nên B chỉ còn số dư 260.000 cho phần BH danh nghĩa 480.000. Vì vậy B vượt 220.000. Kiểm chứng: NB 950.000 + BH 900.000 = 1.850.000; bốn thành phần NB cộng thành 950.000; số dư đầu 900.000 = BH 900.000 + số dư cuối 0. Dòng “Tổng” của số dư biểu thị số dư cuối, không cộng số dư trung gian.

**Bài 2.** Phân bổ hiện hành là PB-M07-v2 với NB 370.000, BH 480.000. Thu ròng NB vẫn hiển thị 1.250.000 vì chưa có xác nhận hoàn thành công; chênh lệch thừa 880.000 được theo dõi riêng. Tra cứu yêu cầu hiện hữu theo sự kiện nguồn, mã HUY-M07-v1, phiên bản đích PB-M07-v2 và mã yêu cầu/giao dịch hoàn đã lưu; liên kết PB-M07-v1 để giải thích số thu ban đầu. Gửi lại cùng sự kiện không tạo yêu cầu thứ hai vì có thể gây hoàn trùng. Chỉ khi xác nhận thành công mới giảm thu ròng xuống 370.000; nếu thất bại thì giữ số thu ròng và chuyển xử lý theo quy trình.

**Bài 3.** Bảng quan hệ tối thiểu:

| Dòng dịch vụ | Phiên bản kết quả | Quan hệ | Tác động phân bổ |
|---|---|---|---|
| B/DV-MB | KQ-M07-v1 | Đã bị KQ-M07-v2 thay thế, giữ lịch sử | Không tự tạo dòng giá trị mới |
| B/DV-MB | KQ-M07-v2 | Tham chiếu thay thế KQ-M07-v1 | Không đổi phân bổ khi dòng, số lượng, giá trị và quyết định giữ nguyên |

Lưu nguồn sửa, người thực hiện, thẩm quyền, thời điểm và quan hệ phiên bản theo phạm vi truy cập. Không cần tạo bản phân bổ mới chỉ do kết quả đổi, vì toàn bộ đầu vào tính phân bổ không đổi. Nếu muốn thay đổi giá trị, cần quyết định điều chỉnh dòng được duyệt nêu rõ nội dung thay đổi, phạm vi áp dụng và việc có phải tính lại nhóm hay không; không suy quyết định đó từ nội dung kết quả.

**Bài 4.** Ba tiêu chí đáp ứng dữ kiện:

- **Given** hai lịch cùng LK-M07 và dòng B duy nhất, **When** tiếp nhận dữ liệu lịch, **Then** chỉ liên kết tới một dòng B, không sinh dòng phân bổ thứ hai; lịch và dòng dịch vụ là hai loại đối tượng khác nhau.
- **Given** quyết định gộp đã duyệt, **When** tra cứu NB-OLD-M07, **Then** giữ liên kết tới NB-M07 cùng lịch sử mã cũ, POOL-M07 và các phiên bản liên quan; không cấp lại số dư vì gộp định danh không phải quyết định tăng giới hạn.
- **Given** tiếp nhận không có quyền sửa tỷ lệ, **When** yêu cầu đổi 20% thành 0%, **Then** từ chối thay đổi và ghi sự kiện kiểm tra quyền; giữ quyết định hiện hành, không coi một yêu cầu giao diện là phê duyệt mới.

Tiếp nhận chỉ cần định danh cần thiết, mã lượt/lịch và trạng thái có/chưa có bảng giải thích theo phạm vi được cấp. Không hiển thị nội dung kết quả chuyên môn, nhật ký thô hay toàn bộ căn cứ nội bộ. Dấu vết chứa chủ thể/vai trò, đối tượng và phiên bản, quyết định gộp, sự kiện nguồn, thời điểm và kết quả cho phép/từ chối. Các kiểm soát này không tạo nhánh chặn chăm sóc vì phân bổ hoặc tiền.

</details>

## Câu hỏi tự kiểm tra

1. Đồng chi trả và chênh lệch ngoài cơ sở khác nhau ở căn cứ tính nào?
2. Vì sao số dư quyền lợi chưa dùng 380.000 ở ca độc lập mục 5.5 không được tự trừ vào NB 730.000?
3. Nếu đảo thứ tự A/B mà tổng BH vẫn bằng 600.000, có thể kết luận hai phiên bản tương đương hoàn toàn không? Vì sao?
4. Khi BH được phân bổ nhưng chưa có bản ghi nhận tiền, có thể ghi là “đã thanh toán” hoặc chuyển phần thiếu sang NB không?
5. Hai lượt đồng thời lấy cùng một ảnh chụp số dư có thể gây sai lệch gì; chỉ kiểm tra tổng NB + BH có đủ phát hiện không?
6. Nguồn gốc phiên bản và nhật ký truy cập trả lời hai câu hỏi khác nhau nào; vì sao NB không cần thấy toàn bộ nhật ký thô?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Đồng chi trả dùng **cơ sở đã duyệt × tỷ lệ đã duyệt**; chênh lệch dùng **giá trị dòng − cơ sở** theo đầu vào phân bổ cho NB. Hai khoản có nguyên nhân và mã lý do khác nhau, không thể thay tên cho nhau chỉ vì cùng thuộc NB.
2. Số dư 380.000 chỉ giới hạn phần BH trong ca đó, không phải tiền thu, tín dụng hay khoản giảm NB. NB 730.000 đã gồm các thành phần theo quyết định; trừ tiếp là thêm một quy tắc chưa được phê duyệt.
3. Không. Thứ tự quyết định dòng nào dùng số dư trước nên có thể đổi phần NB/BH từng dòng dù tổng nhóm như nhau. Điều đó thay đổi giải thích và ảnh hưởng khi hủy; phải giữ thứ tự làm dữ liệu phiên bản chứ không coi là tùy chọn hiển thị.
4. Không. Phân bổ không chứng minh có tiền về; phải giữ trạng thái đối chiếu riêng. Chuyển sang NB chỉ để hết thiếu là tự thay trách nhiệm đã duyệt, không phải sửa một sai lệch ghi nhận.
5. Hai lượt có thể cùng tiêu thụ một số dư và làm tổng dùng chung vượt nguồn. Từng lượt vẫn có thể cân NB + BH = giá trị, nên còn phải kiểm soát phiên bản/điều phối số dư dùng chung và xử lý xung đột trước phát hành.
6. Nguồn gốc cho biết bản phân bổ được tạo từ quyết định, ảnh chụp và hoạt động nào; nhật ký cho biết ai truy cập hoặc thao tác gì, vào lúc nào, có được phép và thành công không. NB cần bảng giải thích thuộc phạm vi được xem, không phải toàn bộ nhật ký có thể chứa dữ liệu nội bộ hoặc thông tin của chủ thể khác. Cách phân biệt này tham khảo [FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) và [AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng phân bổ có mã dòng dịch vụ ổn định, liên kết hồ sơ/lượt riêng với lịch hẹn và kết quả.
- [ ] Phân loại, cơ sở, tỷ lệ, phạm vi giới hạn và thứ tự đều truy được quyết định đầu vào đã duyệt; thiếu dữ liệu không mặc định tự trả.
- [ ] Bốn thành phần NB tách riêng, không có cùng một giá trị bị ghi đồng thời vào hai thành phần.
- [ ] Từng dòng cân NB + BH = giá trị; tổng NB khớp bốn thành phần; số dư đầu khớp BH phân bổ + số dư cuối trong đúng phạm vi bài.
- [ ] PB-M07-v1 của ca 600.000 tái hiện được NB 1.250.000/BH 600.000; không ghép với ca số dư 1.500.000.
- [ ] Hủy A theo nhánh mục 8 tạo v2 giữ v1, tính lại cả B và theo dõi chênh lệch thừa 880.000; không chỉ đảo 400.000 của A.
- [ ] Số thu ròng chỉ giảm khi hoàn được xác nhận thành công; thiếu tiền BH không tự tăng phân bổ NB.
- [ ] Gửi lại sự kiện, mở hoàn trùng và dùng phiên bản nguồn cũ đều có kiểm soát; không tiêu thụ số dư hoặc tạo hoàn hai lần.
- [ ] Gộp hồ sơ giữ quan hệ mã cũ/mới và nguồn giới hạn; sửa kết quả giữ chuỗi thay thế mà không tự sinh giá trị dịch vụ mới.
- [ ] Kiểm thử vai trò tiếp nhận không sửa tỷ lệ; bảng NB không lộ hồ sơ khác, nội dung không cần thiết hoặc nhật ký thô.
- [ ] Dấu vết nối được chủ thể, quyết định, phiên bản và sự kiện nguồn; trạng thái phân bổ/đối chiếu không được dùng làm điều kiện cung cấp chăm sóc.

## Kết luận

Một mô hình phân bổ có thể giải thích được phải tách rõ đồng chi trả, chênh lệch ngoài cơ sở, phần vượt giới hạn và dịch vụ tự chi trả toàn bộ. Kết quả cần gắn với dòng dịch vụ, quyết định đã duyệt, thứ tự phân bổ và phiên bản số dư.

Trong vận hành, giá trị được phân bổ, số đã thu và số đã hoàn là ba nhóm thông tin khác nhau. Hủy dịch vụ có thể làm thay đổi các dòng dùng chung giới hạn; gộp hồ sơ hoặc chỉnh kết quả không tự cho phép thay đổi phân bổ. Mọi nội dung ở đây chỉ phục vụ phân tích hệ thống bằng dữ liệu giả lập, không xác định quyền lợi thực tế hoặc quyết định việc chăm sóc.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây thuộc bản **FHIR R4 v4.0.1**, dùng tham khảo mô hình thông tin. Chúng không xác định công thức, tỷ lệ, giới hạn hay quyền lợi thực tế của bài; quy tắc số học chỉ thuộc bộ dữ liệu hư cấu đã nêu.

1. [HL7 FHIR R4 — ExplanationOfBenefit](https://hl7.org/fhir/R4/explanationofbenefit.html): Tra cứu mục Scope and Usage và Boundaries and Relationships để thiết kế bản giải thích tổng hợp cho NB, tách khỏi phản hồi xử lý yêu cầu và thông tin nội bộ không phù hợp chia sẻ.
2. [HL7 FHIR R4 — ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html): Tra cứu phản hồi xử lý Claim và quan hệ với ExplanationOfBenefit; giúp phân biệt dữ liệu kết quả xử lý yêu cầu với bản trình bày cho người nhận.
3. [HL7 FHIR R4 — CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html): Tra cứu cấu trúc phản hồi thông tin phạm vi/quyền lợi và quan hệ với ClaimResponse; không dùng tên trường để tự suy ra một dịch vụ thực tế được chi trả.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu cách biểu diễn hoạt động tạo/sửa phiên bản, nguồn đầu vào và chủ thể tham gia để tham khảo dấu vết nguồn gốc bản phân bổ.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu mục đích nhật ký bảo mật, sự kiện truy cập/thao tác và giới hạn người xem; hỗ trợ thiết kế kiểm tra quyền tách khỏi bảng giải thích NB.
