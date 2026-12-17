# Một khoản bảo hiểm thanh toán cho nhiều hồ sơ trong cùng kỳ

> **Trọng tâm bài học:** Phân tích một thông báo giả lập có nhiều dòng tham chiếu tới các phiên bản hồ sơ trong cùng kỳ, kiểm tra cả tổng điểm lẫn từng liên kết. **Nguyên tắc cốt lõi:** Tổng khớp không thay thế bằng chứng về đúng đích, đúng phạm vi và đúng phiên bản; dòng chưa đủ căn cứ phải được giữ chờ làm rõ, không tự phân chia để hoàn tất.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt thông báo, dòng nguồn, hồ sơ đối soát, lượt khám và phiên bản kết quả trong sơ đồ liên kết.
2. Kiểm chứng ba lớp độc lập: tổng nguồn duy nhất, độ phủ liên kết và nhãn đầu vào của từng phiên bản hồ sơ.
3. Tính đúng các tổng điểm mô phỏng 99, 81 và 18, đồng thời chỉ ra vì sao chưa được xác nhận khi còn thiếu ánh xạ.
4. Thiết kế tiêu chí nghiệm thu cho nạp lại, sai kỳ, xung đột nguồn và thay đổi phiên bản mà không ghi đè lịch sử.
5. Giới hạn màn hình và nhật ký theo vai trò, không để quyền xem một hồ sơ làm lộ các hồ sơ khác trong thông báo.

## 1. Phạm vi của tình huống

Trong bài này, cụm “khoản bảo hiểm thanh toán” ở tiêu đề là **tên của một đối tượng giả lập trong lớp học**: một thông báo có tổng điểm và nhiều dòng liên kết tới các hồ sơ đối soát cùng kỳ. Người học phân tích cách giữ đúng quan hệ giữa thông báo, dòng chi tiết, hồ sơ và phiên bản nguồn khi một thông báo bao phủ nhiều hồ sơ.

Toàn bộ mã, kỳ, trạng thái và số liệu dưới đây được đặt riêng cho bài học. Đơn vị là **điểm mô phỏng nguyên, không quy đổi thành tiền, quyền lợi, công nợ hoặc tài sản**. Các nhãn `BH`, `NB` và giá trị phân chia được giảng viên cung cấp như đầu vào bất khả suy diễn: không dùng chúng để xác định quyền lợi, trách nhiệm thanh toán hay nghĩa vụ thật của bất kỳ bên nào.

Bài học chỉ thiết kế việc liên kết, kiểm tra nhất quán và lưu vết trong một hệ thống lớp học. Không có hồ sơ yêu cầu chi trả thật, kết nối ngân hàng, gửi dữ liệu bảo hiểm, thu tiền, hoàn tiền hoặc hạch toán. Không xây dựng mức hưởng, biểu giá, điều kiện chi trả, hướng dẫn pháp lý, tài chính, chẩn đoán hay điều trị.

Vấn đề cốt lõi là: **một tổng điểm khớp chưa đủ chứng minh từng hồ sơ được liên kết đúng**. Nếu thông báo ghi 99 điểm và hệ thống gắn đủ 99 điểm vào các hồ sơ, vẫn có thể có lỗi gắn nhầm hồ sơ, nhầm kỳ, dùng phiên bản cũ hoặc đếm một dòng hai lần.

## 2. Phân biệt các đối tượng trước khi đối soát

Trong mô hình lớp học, hồ sơ đối soát là tập tham chiếu để kiểm tra việc liên kết các dòng giả lập; nó không thay thế hồ sơ người bệnh hay lượt khám.

| Đối tượng | Câu hỏi nó trả lời trong bài | Không được suy ra từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Các sự kiện đang tham chiếu đến định danh giả lập nào? | Mỗi người chỉ có một lượt khám hoặc một hồ sơ đối soát |
| Lịch hẹn | Sự kiện đặt lịch nào đã được giữ, đổi hoặc hủy trong fixture? | Đã phát sinh lượt khám hoặc dịch vụ chỉ vì lịch tồn tại |
| Lượt khám | Sự kiện tiếp nhận giả lập nào là ngữ cảnh của hồ sơ? | Hai lượt của cùng người là cùng một hồ sơ |
| Chỉ định dịch vụ | Tham chiếu nghiệp vụ nào thuộc lượt khám đó? | Đã có kết quả hoặc đã được chấp nhận trong đối soát |
| Kết quả và phiên bản | Tài liệu nguồn giả lập nào đang được tham chiếu? | Nội dung chuyên môn, kết luận lâm sàng hoặc quyết định chi trả |
| Hồ sơ đối soát và phiên bản | Tập tham chiếu nào, kỳ nào, nhãn đầu vào nào đang được kiểm tra? | Quyền lợi hoặc trách nhiệm thật của người bệnh và bên bảo hiểm |
| Thông báo giả lập | Một tổng điểm nguồn được chia thành những dòng nào? | Mọi hồ sơ cùng người hoặc cùng kỳ đều nằm trong thông báo |
| Dòng thông báo | Bao nhiêu điểm nguồn đang được gắn với tham chiếu nào? | Có thể tự chia điểm cho các hồ sơ còn thiếu dữ liệu |
| Liên kết đối soát | Dòng nguồn nào đang gắn tới phiên bản hồ sơ nào? | Một giao dịch tài chính đã xảy ra |

Ví dụ, `HS-A@3` và `HS-B@1` cùng tham chiếu `NB-L01`, nhưng thuộc hai lượt khám khác nhau. Chúng vẫn là hai đích đối soát riêng. Gộp định danh người bệnh không tự gộp lượt khám, chỉ định, kết quả hoặc các dòng đối soát.

## 3. “Cùng kỳ” phải là một khóa rõ ràng

Bài tập dùng khóa kỳ `KY-LAB-A`. Đây là mã phân nhóm của fixture, không phải tháng quyết toán hay thời hạn theo quy định ngoài đời.

Mỗi thông báo và mỗi phiên bản hồ sơ được chọn phải có cùng bộ khóa:

```text
đơn_vị_giả_lập + bên_giả_lập + khóa_kỳ + đơn_vị_điểm
```

Trong tình huống này, bộ khóa là:

```text
CS-LAB-A | BH-LAB-A | KY-LAB-A | DIEM_LOP_HOC
```

Một dòng chỉ có cùng `khóa_kỳ` nhưng khác đơn vị giả lập hoặc bên giả lập vẫn chưa đủ điều kiện liên kết. Cũng không lấy ngày đặt lịch, ngày lượt khám, ngày cập nhật kết quả hay ngày nạp fixture để tự thay khóa kỳ.

Nếu một tham chiếu trỏ đến hồ sơ thuộc `KY-LAB-B`, hệ thống giữ dòng ở trạng thái chờ làm rõ. Muốn xử lý trong bài tập phải có đầu vào đính chính do giảng viên cấp, chỉ rõ phiên bản và phạm vi thay thế. Người chuẩn bị không sửa kỳ để làm cho tổng khớp.

## 4. Một đầu thông báo, nhiều dòng, nhiều hồ sơ

Với phạm vi bài này:

- Một phiên bản thông báo có nhiều dòng nguồn.
- Mỗi dòng nguồn có một mã dòng ổn định và một giá trị điểm nguyên.
- Mỗi dòng được xác nhận chỉ trỏ đến **một phiên bản hồ sơ**.
- Một thông báo có thể liên kết nhiều hồ sơ khác nhau trong cùng kỳ.
- Một hồ sơ có thể có nhiều dòng, nhưng từng dòng phải truy được về nguồn và không bị đếm lặp.

```mermaid
erDiagram
    THONG_BAO_PHIEN_BAN ||--|{ DONG_NGUON : gom
    DONG_NGUON ||--o| LIEN_KET_HIEU_LUC : duoc_gan
    HO_SO_PHIEN_BAN ||--o{ LIEN_KET_HIEU_LUC : la_dich
    HO_SO_PHIEN_BAN }o--|| LUOT_KHAM : tham_chieu
    LUOT_KHAM }o--|| HO_SO_NGUOI_BENH : thuoc_dinh_danh
```

Sơ đồ mô tả trạng thái hiệu lực hiện tại. Lịch sử đề xuất, từ chối và thay thế liên kết được lưu riêng, không xóa khi liên kết không còn hiệu lực.

Nếu fixture đưa một dòng tổng nhưng yêu cầu chia cho nhiều hồ sơ, người học chưa được tự phân chia. Cần bộ dòng con do giảng viên cung cấp, có mã riêng, tham chiếu đích và tổng điểm bằng dòng cha. Khi đó phải quy định rõ chỉ cộng dòng con hoặc dòng cha trong từng góc nhìn, không cộng cả hai. Ví dụ chính bên dưới không dùng phân rã dòng để giữ trọng tâm vào quan hệ một thông báo với nhiều hồ sơ.

### 4.1. Dữ liệu tối thiểu cần giữ

| Nhóm dữ liệu | Trường trong mô hình | Ý nghĩa kiểm tra |
|---|---|---|
| Nguồn thông báo | `nguon_id`, `thong_bao_id`, `phien_ban` | Phân biệt lần nạp lại với nguồn mới hoặc bản đính chính |
| Phạm vi | `don_vi_id`, `ben_id`, `ky_id`, `don_vi_diem` | Chặn liên kết nhầm phạm vi |
| Tổng nguồn | `tong_diem_nguon` | So sánh với tổng các dòng nguồn duy nhất |
| Dòng nguồn | `dong_id`, `tham_chieu_ngoai`, `diem` | Giữ định danh và giá trị gốc của từng dòng |
| Đích liên kết | `ho_so_id`, `ho_so_phien_ban` | Không để tham chiếu trôi theo bản “mới nhất” |
| Căn cứ ánh xạ | `bang_anh_xa_id`, `bang_anh_xa_phien_ban` | Giải thích vì sao tham chiếu ngoài trỏ đến đích đó |
| Kết quả kiểm tra | `trang_thai`, `ma_vuong_mac` | Tách đã khớp khỏi chưa rõ, xung đột hoặc sai kỳ |
| Lưu vết | người thao tác giả lập, phiên bản trước, lý do | Dựng lại lịch sử kiểm tra và xác nhận nội bộ |

Tên trường là quy ước của bài học, không phải chuẩn dữ liệu bảo hiểm hoặc mẫu kê khai thật.

### 4.2. Không lấy tổng để suy ra đích

Giả sử hai hồ sơ đều có nhãn `BH_đầu_vào = 18`. Một dòng 18 điểm chưa có tham chiếu đầy đủ không được gắn vào hồ sơ nào chỉ vì “vừa đủ”. Giá trị điểm là điều kiện so sánh sau khi đã xác định đích, không phải bằng chứng định danh đích.

Tương tự, không chia tổng 99 theo tỷ lệ số hồ sơ, số lượt khám hoặc nhãn NB. Những phép chia đó tạo ra dữ liệu mới mà nguồn không cung cấp.

## 5. Các phép kiểm tra độc lập

Có ba lớp kiểm tra; bài tập yêu cầu giữ kết quả riêng của từng lớp.

### 5.1. Kiểm tra cấu trúc nguồn

Tổng điểm đầu thông báo phải bằng tổng điểm của các dòng nguồn duy nhất thuộc đúng phiên bản:

```text
T_nguồn = tổng điểm các dòng nguồn duy nhất
```

Nạp lại cùng một dòng không làm nó trở thành hai dòng. Nếu đầu thông báo là 99 nhưng tổng ba dòng là 98, lỗi nằm ở tính nhất quán của fixture. Không tự thêm một dòng 1 điểm để cân bằng.

### 5.2. Kiểm tra độ phủ liên kết

Trong góc nhìn hiện tại, mỗi dòng nguồn được xếp đúng một nhóm:

```text
T_nguồn = T_đã_khớp + T_chưa_xác_định
```

Ở đây `chưa_xác_định` bao gồm dòng thiếu ánh xạ, sai kỳ hoặc có xung đột. Mã vướng mắc có thể nhiều, nhưng một dòng chỉ đóng góp điểm một lần vào nhóm chưa xác định. Không cộng số điểm theo từng mã lỗi vì một dòng có thể mang nhiều lỗi cùng lúc.

Hai đại lượng trên chỉ đo mức độ liên kết dữ liệu trong lớp học. `T_chưa_xác_định` không phải khoản phải thu, khoản thiếu chi trả hoặc phần chuyển cho người bệnh.

### 5.3. Kiểm tra ở từng hồ sơ

Với fixture của bài này, giảng viên quy định: sau khi liên kết hoàn tất, tổng điểm các dòng hiệu lực vào mỗi hồ sơ phải bằng nhãn `BH_đầu_vào` của đúng phiên bản hồ sơ đó.

```text
điểm liên kết vào HS-A@3 = BH_đầu_vào của HS-A@3
```

Đây là điều kiện kiểm tra riêng của bộ đề, không phải quy tắc quyền lợi thật. Bài chỉ có một thông báo giả lập; nhiều hồ sơ là các đích tham chiếu nội bộ, không phải nhiều thông báo. Phải xem toàn bộ tập dòng hiệu lực thuộc phạm vi kiểm tra trước khi kết luận, không xác nhận các nhóm dòng tách rời rồi vô tình dùng cùng một phần đầu vào hai lần.

Nhãn `NB_đầu_vào` được hiển thị tách biệt và giữ nguyên theo fixture. Thông báo thiếu liên kết không làm nhãn NB tăng lên. Bài học không suy diễn ai phải chịu chênh lệch.

## 6. Sản phẩm mẫu: 99 điểm cho ba hồ sơ

### 6.1. Đầu vào hồ sơ đã được đóng phiên bản

Tất cả hồ sơ bên dưới thuộc `CS-LAB-A`, `BH-LAB-A`, `KY-LAB-A`, đơn vị `DIEM_LOP_HOC`. Các giá trị là đầu vào giảng viên đã gắn nhãn, không được người học tính lại theo chính sách nào.

| Phiên bản hồ sơ | Định danh người bệnh giả lập | Lượt khám | Tham chiếu nguồn nghiệp vụ | Tổng điểm fixture | BH_đầu_vào | NB_đầu_vào |
|---|---|---|---|---:|---:|---:|
| `HS-A@3` | `NB-L01` | `LK-11` | `CD-11`, `KQ-11@2` | 60 | 45 | 15 |
| `HS-B@1` | `NB-L01` | `LK-12` | `CD-12`, `KQ-12@1` | 48 | 36 | 12 |
| `HS-C@2` | `NB-L02` | `LK-13` | `CD-13`, `KQ-13@1` | 24 | 18 | 6 |

`CD` là mã chỉ định giả lập, `KQ` chỉ là tham chiếu phiên bản kết quả. Không có nội dung kết quả hoặc thông tin điều trị trong bài.

Các cặp nhãn đầu vào đã cho là `45/15`, `36/12`, `18/6`. Tổng hai nhãn theo từng dòng lần lượt khớp 60, 48 và 24. Việc kiểm tra phép cộng không xác nhận quyền lợi hay trách nhiệm thật.

### 6.2. Thông báo và các dòng nguồn

Đầu thông báo `TB-LAB-01@1` có:

```text
nguồn: NGUON-LOP-A
phạm vi: CS-LAB-A | BH-LAB-A | KY-LAB-A | DIEM_LOP_HOC
tổng điểm nguồn: 99
```

| Mã dòng | Tham chiếu ngoài | Điểm nguồn | Ánh xạ ban đầu |
|---|---|---:|---|
| `D-01` | `EXT-A` | 45 | `MAP-01@1` trỏ đến `HS-A@3` |
| `D-02` | `EXT-B` | 36 | `MAP-02@1` trỏ đến `HS-B@1` |
| `D-03` | `EXT-C` | 18 | Chưa có ánh xạ |

Tổng nguồn đúng về số học: `45 + 36 + 18 = 99`. Tuy vậy, đích của `D-03` chưa có căn cứ trong tập đầu vào hiện hành. Không được dùng bảng hồ sơ để đoán rằng dòng này “chắc là HS-C”.

### 6.3. Lần kiểm tra thứ nhất

Người chuẩn bị kiểm tra bộ khóa phạm vi, định danh các dòng và phiên bản đích:

| Dòng | Kết quả | Điểm tính vào đã khớp | Điểm tính vào chưa xác định |
|---|---|---:|---:|
| `D-01` | Khớp `HS-A@3` bằng `MAP-01@1` | 45 | 0 |
| `D-02` | Khớp `HS-B@1` bằng `MAP-02@1` | 36 | 0 |
| `D-03` | `THIEU_ANH_XA` | 0 | 18 |
| **Tổng** | | **81** | **18** |

Kết luận ở lần này:

- Cấu trúc nguồn: đạt, vì tổng ba dòng là 99.
- Độ phủ liên kết: chưa đủ, vì `81 + 18 = 99`, còn một dòng chưa xác định đích.
- `HS-A@3` và `HS-B@1`: đã có liên kết tương ứng với nhãn BH đầu vào trong phạm vi đang xét.
- `HS-C@2`: chưa có liên kết được xác nhận; không lấy dòng chưa rõ để cập nhật hồ sơ này.
- Toàn thông báo: `CHO_LAM_RO`, không ghi “đã hoàn tất” chỉ vì tổng nguồn hợp lệ.

### 6.4. Bổ sung đầu vào lớp học

Giảng viên cung cấp fixture `MAP-03@1`:

```text
EXT-C -> HS-C@2
phạm vi: CS-LAB-A | BH-LAB-A | KY-LAB-A | DIEM_LOP_HOC
áp dụng cho: TB-LAB-01@1 / D-03
```

Đây là đầu vào được bổ sung trong bài, không phải yêu cầu người học liên hệ bên ngoài hoặc tự tìm dữ liệu. Hệ thống giữ nguyên dòng `D-03`, thêm tham chiếu tới ánh xạ mới và chạy lại kiểm tra. Người rà soát độc lập kiểm tra cả nguồn, đích và phạm vi áp dụng.

### 6.5. Kết quả lần hai

| Hồ sơ đích | Dòng hiệu lực | Điểm đã liên kết | BH_đầu_vào để so sánh | NB_đầu_vào giữ nguyên |
|---|---|---:|---:|---:|
| `HS-A@3` | `D-01` | 45 | 45 | 15 |
| `HS-B@1` | `D-02` | 36 | 36 | 12 |
| `HS-C@2` | `D-03` | 18 | 18 | 6 |
| **Tổng** | **3 dòng duy nhất** | **99** | **99** | **33** |

Kiểm tra chéo: tổng điểm fixture là `60 + 48 + 24 = 132`; các nhãn đầu vào cho `99 + 33 = 132`. Hai phép cộng phục vụ kiểm tra nhất quán dữ liệu, không tính mức hưởng và không tạo lệnh thu hoặc chi.

Sau khi người rà soát xác nhận nội bộ trong môi trường lớp học, hệ thống lưu một ảnh chụp đối soát chứa đủ ba đích phiên bản, ba dòng nguồn, ba ánh xạ và kết quả kiểm tra. Trạng thái là `DA_XAC_NHAN_MO_PHONG`. Nhãn này chỉ có nghĩa “liên kết dữ liệu trong bộ đề đã được rà soát”, không có nghĩa đã thanh toán ngoài đời.

Ảnh chụp hoàn chỉnh của nhánh thành công có thể được biểu diễn bằng bản ghi lớp học sau; ba hàng liên kết không thay thế hay nhân bản ba dòng nguồn:

```text
anh_chup: AC-LAB-01@1
thong_bao: NGUON-LOP-A / TB-LAB-01@1
pham_vi: CS-LAB-A | BH-LAB-A | KY-LAB-A | DIEM_LOP_HOC
lien_ket_1: D-01 | MAP-01@1 | HS-A@3 | 45
lien_ket_2: D-02 | MAP-02@1 | HS-B@1 | 36
lien_ket_3: D-03 | MAP-03@1 | HS-C@2 | 18
kiem_tra: tong_nguon=99; da_khop=99; chua_xac_dinh=0
doi_chieu_tung_ho_so: HS-A@3=DAT; HS-B@1=DAT; HS-C@2=DAT
nguoi_chuan_bi: VAI-LAB-01
nguoi_ra_soat: VAI-LAB-02
su_kien_xac_nhan: SK-LAB-05
luu_noi_bo: HOAN_TAT
trang_thai: DA_XAC_NHAN_MO_PHONG
```

### 6.6. Quyết định thiết kế và tiêu chí nghiệm thu

Sản phẩm đầu ra là ảnh chụp liên kết ở mục 6.5 cùng bộ quy tắc dưới đây; đây là đặc tả ứng dụng lớp học, không phải mẫu gửi cho bên bảo hiểm.

- **Tách đầu thông báo khỏi dòng nguồn:** Một đầu `TB-LAB-01@1` giữ tổng 99, ba dòng giữ bằng chứng riêng. Nhờ đó có thể chỉ ra dòng nào chưa rõ thay vì phủ lỗi bằng một cờ “đúng tổng”.
- **Khóa đích theo phiên bản:** `D-01` trỏ tới `HS-A@3`, không chỉ `HS-A`. Thiết kế này giữ được đường tới `KQ-11@2` ngay cả khi có kết quả kế nhiệm.
- **Ánh xạ là bằng chứng độc lập với điểm:** `MAP-03@1` bổ sung căn cứ cho `D-03`; số 18 không tự tạo ra căn cứ ấy. Tách hai dữ kiện ngăn chọn nhầm một hồ sơ có cùng điểm.
- **Tách đề xuất và rà soát:** Người chuẩn bị không tự xác nhận bản mình lập. Ảnh chụp chỉ xuất hiện khi toàn bộ điều kiện đã đạt và người rà soát độc lập chấp nhận; nhãn BH/NB không thay đổi theo tiến độ liên kết.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| `AC-01` | Ba dòng duy nhất có điểm 45, 36, 18 | Kiểm tra đầu thông báo 99 | Cấu trúc nguồn đạt vì `45 + 36 + 18 = 99`; chưa suy ra độ phủ |
| `AC-02` | Chỉ có `MAP-01@1`, `MAP-02@1` | Kiểm tra cả ba dòng | Đã khớp 81, chưa xác định 18; `D-03` có mã `THIEU_ANH_XA`, thông báo là `CHO_LAM_RO` |
| `AC-03` | Giảng viên cấp đúng `MAP-03@1` ở mục 6.4 | Kiểm tra lại phạm vi, phiên bản, điểm từng hồ sơ | Ba liên kết lần lượt 45, 36, 18; chưa xác định bằng 0; nhãn NB vẫn là 15, 12, 6 |
| `AC-04` | Mọi kiểm tra đạt, người rà soát khác người chuẩn bị | Rà soát chấp nhận và lưu nội bộ hoàn tất | Lưu một ảnh chụp chứa ba dòng, ba đích phiên bản, ba ánh xạ, bộ khóa phạm vi, người rà soát và kết quả; trạng thái `DA_XAC_NHAN_MO_PHONG` |
| `AC-05` | Độc lập với nhánh bổ sung đúng: ánh xạ của `D-03` trỏ tới `KY-LAB-B` | Kiểm tra bộ khóa | Giữ `D-03` chưa xác định, ghi `SAI_PHAM_VI_KY`, thông báo không được xác nhận dù tổng nguồn vẫn là 99 |
| `AC-06` | Ba dòng đã được nạp nguyên vẹn | Nạp lại đúng khóa và nội dung | Vẫn ba dòng đóng góp 99; chỉ thêm sự kiện thử nạp, không thêm liên kết hoặc cộng thành 198 |

Nhánh ngoại lệ `AC-05` bắt đầu lại từ đầu vào ban đầu, không nối tiếp `AC-03`. Nhánh thành công kết thúc bằng ảnh chụp chỉ đọc; nhánh ngoại lệ kết thúc ở chờ làm rõ với bằng chứng được giữ nguyên, không tạo đối tượng thu, chi hoặc nghĩa vụ thật.

## 7. Trạng thái của thông báo và trạng thái của từng dòng

Một thông báo có thể có dòng đã khớp và dòng còn vướng. Cần giữ cả trạng thái tổng thể lẫn trạng thái chi tiết.

```mermaid
flowchart TD
    A["MOI: nạp fixture"] --> B{"Nguồn nhất quán?"}
    B -- Không --> C["CHO_LAM_RO: lỗi nguồn"]
    B -- Có --> D["Kiểm tra từng dòng và phiên bản đích"]
    D --> E{"Có dòng chưa xác định?"}
    E -- Có --> F["CHO_LAM_RO: giữ các mã vướng mắc"]
    E -- Không --> G["SAN_SANG: chờ rà soát độc lập"]
    G --> H{"Rà soát chấp nhận?"}
    H -- Không --> F
    H -- Có --> I["DA_XAC_NHAN_MO_PHONG: lưu ảnh chụp"]
```

`SAN_SANG` chỉ được dùng khi mọi điều kiện đã định trong fixture đều đạt: tổng nguồn, phạm vi, tính duy nhất, phiên bản đích và kiểm tra từng hồ sơ. Không dùng một trường “đã khớp tổng” để thay cho toàn bộ các điều kiện đó.

Nếu dữ liệu thay đổi sau xác nhận, tạo phiên bản kiểm tra mới, chỉ rõ phiên bản cũ bị thay thế trong góc nhìn hiện hành. Không sửa ảnh chụp đã xác nhận hoặc đổi toàn bộ lịch sử về một trạng thái mới duy nhất.

## 8. Nạp lại, dòng trùng và hai người thao tác đồng thời

### 8.1. Nạp lại đúng cùng nguồn

Khóa nhận diện dòng của bài là:

```text
nguon_id + thong_bao_id + phien_ban_thong_bao + dong_id
```

Cùng khóa và cùng nội dung được xem là thử nạp lại cùng dòng. Số dòng hiệu lực vẫn là ba và tổng nguồn vẫn là 99. Nhật ký có thể ghi nhận lần thử, nhưng tổng không tăng thành 198.

Cùng khóa nhưng khác giá trị hoặc khác tham chiếu là xung đột nguồn. Hệ thống không tự chọn “bản đến sau” làm đúng. Muốn dùng bản đính chính, fixture phải có phiên bản mới và quan hệ thay thế rõ ràng.

Nếu nguồn cấp một dòng mới có mã khác nhưng có dấu hiệu lặp nội dung, chưa đủ căn cứ để tự xóa hoặc coi đó là dòng hợp lệ. Dòng được giữ chờ làm rõ cùng tham chiếu nghi trùng; không đoán bằng điểm số.

### 8.2. Hai đề xuất cho cùng một dòng

Giả sử người chuẩn bị thứ nhất gắn `D-03` vào `HS-C@2`, người thứ hai đang mở cùng dòng và đề xuất `HS-X@1`. Tại thời điểm lưu, hệ thống phải kiểm tra phiên bản hiện hành của đề xuất. Một dòng không được có hai liên kết hiệu lực đồng thời.

Nếu phiên bản đã thay đổi, lần lưu sau nhận trạng thái xung đột và phải mở lại dữ liệu hiện hành. Không ghi đè âm thầm và không cộng cả hai đề xuất vào tổng.

### 8.3. Không xác nhận dở một nhóm

Khi xác nhận ảnh chụp lớp học, việc lưu trạng thái thông báo, tập liên kết và phiên bản kiểm tra phải thành một kết quả nhất quán. Nếu thao tác lưu nội bộ bị lỗi giữa chừng, thông báo chưa được đánh dấu đã xác nhận. Khi mở lại phải thấy rõ phiên bản nào đã lưu, phiên bản nào vẫn là bản đề xuất.

Đây là yêu cầu nhất quán dữ liệu của bài tập, không phải hướng dẫn thực hiện giao dịch tài chính.

## 9. Những thay đổi nguồn cần giữ vết

### 9.1. Trùng lịch hẹn

Fixture có thể ghi hai lịch cho cùng một nhu cầu và một lịch đã bị hủy. Thông báo không được tự nhân thêm dòng chỉ vì có hai mã lịch. Người học kiểm tra tham chiếu tới lượt khám và hồ sơ đích đã cho, giữ liên kết về lịch bị hủy nếu cần giải thích lịch sử. Nếu chưa xác định được lượt khám đích, dòng chờ làm rõ.

### 9.2. Gộp hồ sơ người bệnh trùng

Nếu `NB-L01` và một định danh cũ được xác nhận là trùng trong fixture, thay đổi ánh xạ định danh phải có phê duyệt thủ công giả lập và nhật ký. Các tham chiếu trước gộp được giữ lại để truy vết.

Việc gộp định danh không cho phép cộng `HS-A@3` với `HS-B@1` thành một đích, xóa một dòng nguồn hoặc giả định hai lượt khám là trùng. Hai hồ sơ có thể hợp lệ trong cùng thông báo dù cùng trỏ tới định danh người bệnh sau gộp.

### 9.3. Hủy dịch vụ có cờ đã thu trong fixture

Cờ `da_thu_trong_fixture = true` chỉ là dữ kiện mô phỏng. Nếu một dịch vụ bị hủy, người học ghi nhận quan hệ giữa sự kiện hủy, chỉ định và phiên bản hồ sơ bị ảnh hưởng. Không tự giảm điểm BH, tăng điểm NB hoặc tạo thao tác hoàn tiền.

Nếu giảng viên cấp một bộ nhãn điều chỉnh và đối tượng hoàn trả giả lập, đó là đầu vào riêng có phiên bản. Người học chỉ phân tích tác động tham chiếu đến đối soát và phần nào cần rà soát lại. Bài học này không phát sinh hành động thu, chi hay hoàn trả.

### 9.4. Điều chỉnh kết quả

Giả sử `KQ-11@2` được thay bằng `KQ-11@3`. Ảnh chụp đã xác nhận vẫn phải truy được về `KQ-11@2` qua `HS-A@3`. Phiên bản kết quả mới không tự sửa đích lịch sử hoặc tự thay giá trị điểm.

Người học ghi nhận rằng nguồn đã đổi và xác định phạm vi kiểm tra lại theo fixture bổ sung. Nếu cần phiên bản hồ sơ mới, giữ quan hệ kế nhiệm và lý do thay đổi. Không suy diễn tác động bảo hiểm từ nội dung kết quả; bài không đọc hoặc đánh giá nội dung lâm sàng.

## 10. Quyền truy cập theo công việc đối soát giả lập

Bảng dưới là thiết kế quyền cho ứng dụng lớp học, không quy định tổ chức nhân sự của một cơ sở thật.

| Vai trò giả lập | Được làm trong bài | Không được làm |
|---|---|---|
| Người nạp dữ liệu | Nạp fixture đã cấp, xem lỗi cấu trúc và nguồn nhập | Sửa giá trị nguồn để cân bằng; xác nhận chính bản mình nạp |
| Người chuẩn bị liên kết | Đề xuất đích theo ánh xạ được cấp, gắn mã vướng mắc | Tự tạo nhãn BH/NB, đổi kỳ, đọc nội dung kết quả không cần thiết |
| Người rà soát | Xem bằng chứng tối thiểu, kiểm tra phạm vi và phiên bản, chấp nhận hoặc trả lại | Xóa nguồn hoặc bỏ qua dòng chưa rõ để hoàn tất |
| Người xem theo hồ sơ | Xem phần liên kết thuộc hồ sơ được cấp quyền | Xem toàn bộ danh sách người bệnh chỉ vì cùng thông báo |
| Người kiểm tra lịch sử | Đọc ảnh chụp, sự kiện thay thế và nhật ký trong phạm vi được giao | Sửa ảnh chụp đã xác nhận |

Màn hình đối soát chỉ cần mã giả lập, trạng thái tham chiếu và phiên bản. Không cần họ tên thật, số định danh, địa chỉ hoặc nội dung kết quả. Một người có quyền xem một hồ sơ không mặc nhiên có quyền xem mọi hồ sơ khác trong thông báo tổng.

Nhật ký cần trả lời được: ai đề xuất liên kết; dựa trên ánh xạ nào; ai rà soát; phiên bản trước là gì; thay đổi vì lý do nào; ảnh chụp nào hiện được dùng. Nhật ký không lưu lại dữ liệu lâm sàng chỉ để “cho đủ bằng chứng”.

## 11. Màn hình và báo cáo tránh gây hiểu nhầm

Một góc nhìn tổng có thể trình bày:

```text
TB-LAB-01@1 / KY-LAB-A
Đơn vị: DIEM_LOP_HOC, không quy đổi
Tổng nguồn: 99
Đã khớp liên kết: 81
Chưa xác định liên kết: 18
Dòng đã khớp: 2/3
Trạng thái: CHO_LAM_RO
Vướng mắc: D-03 / THIEU_ANH_XA
```

Báo cáo phải cho mở chi tiết từ tổng đến dòng nguồn, ánh xạ và phiên bản hồ sơ. Người xem cần thấy rõ bộ lọc phạm vi và thời điểm phiên bản được dựng. Nếu bảng chỉ hiển thị hai hồ sơ người dùng được phép xem, tổng trên màn hình phải được ghi rõ là tổng của phạm vi được phép, không giả vờ là toàn bộ thông báo.

Tránh các nhãn “bảo hiểm đã trả đủ”, “người bệnh còn nợ” hoặc “đã thu xong”. Trong mô hình lớp học, dữ liệu chỉ chứng minh mức độ khớp liên kết. Nhãn BH và NB được trình bày như đầu vào được gắn sẵn, không phải kết luận về bên phải chịu viện phí.

Khi có phiên bản thay thế, báo cáo cho biết đang xem bản hiện hành hay bản lịch sử. Không cộng điểm của hai phiên bản của cùng một dòng vào một tổng hiện hành.

## Lỗi thường gặp và cách sửa

Tám lỗi dưới đây có thể bị che bởi tổng khớp. Mỗi cách sửa phải bảo toàn nguồn và chỉ dùng dữ kiện lớp học đã cấp.

| Biểu hiện sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gắn `D-01` sang hồ sơ khác cũng có 45 điểm | Lấy giá trị bằng nhau làm định danh; tổng đúng nhưng hồ sơ nhận sai liên kết | Chỉ chấp nhận ánh xạ có phạm vi và phiên bản đích; thiếu ánh xạ thì giữ chờ |
| Gắn vào hồ sơ khác kỳ | Tổng điểm không chứa thông tin kỳ; dòng lọt sang nhóm không thuộc thông báo | Kiểm tra đủ bộ khóa phạm vi ở từng đích, ghi mã sai kỳ thay vì sửa kỳ nguồn |
| Nạp lại rồi xóa thủ công một dòng bất kỳ | Cố cân bằng tổng bằng xóa dữ liệu; mất nguồn gốc và có thể xóa nhầm dòng đúng | Nhận diện nạp lại bằng khóa nguồn và nội dung; giữ ba dòng duy nhất cùng nhật ký các lần thử |
| Tự chia dòng chưa rõ cho các hồ sơ | Coi tổng là căn cứ phân chia; tạo dữ liệu đích không có bằng chứng | Giữ chờ làm rõ đến khi có ánh xạ hoặc bộ dòng con do giảng viên cấp, không chia theo tỷ lệ tự chọn |
| Chuyển điểm chưa rõ sang nhãn NB | Nhầm độ phủ liên kết với nhãn đầu vào; hai cột có thể cộng đúng nhưng nhãn bị sửa sai | Giữ nguyên NB là 15, 12, 6 trong bộ gốc; hiển thị riêng 18 điểm chưa xác định |
| Chỉ cập nhật đích sang phiên bản mới nhất | Cho rằng điểm không đổi thì bằng chứng không đổi; mất đường truy lại kết quả cũ | Khóa phiên bản đích `HS-A@3`, giữ ảnh chụp cũ và tạo bản kiểm tra kế nhiệm khi có đủ đầu vào |
| Gộp hai hồ sơ vì cùng định danh người bệnh | Nhầm người bệnh với lượt khám; tổng gộp vẫn đúng nhưng mất hai đích độc lập | Giữ riêng `HS-A@3`, `HS-B@1` và lượt khám; gộp định danh chỉ theo phê duyệt giả lập có lưu vết |
| Cộng cả bản cũ và bản thay thế | Báo cáo lịch sử bị lẫn với hiện hành; cùng dòng bị đếm hai lần | Lọc theo quan hệ hiệu lực của phiên bản và mục đích góc nhìn, không xóa lịch sử |

## Bài thực hành

Các nhánh dưới đây **độc lập**, mỗi nhánh bắt đầu lại từ bộ dữ liệu gốc của mục 6. Không cộng dồn thay đổi giữa các nhánh.

1. **Nạp lại cùng nguồn:** Nạp mới nguyên vẹn `TB-LAB-01@1` một lần, sau đó thử nạp lại nguyên vẹn hai lần, chưa có `MAP-03@1`. Mô tả số dòng hiệu lực, tổng nguồn và thông tin nhật ký cần giữ. Phân biệt số lần thử nạp với số dòng đóng góp điểm. **Đầu ra:** bảng số lần tiếp nhận, số dòng duy nhất, tổng nguồn, đã khớp, chưa xác định và trạng thái thông báo.
2. **Đích khác kỳ:** Giữ nguyên ba giá trị 45, 36, 18 nhưng ánh xạ `EXT-C` trỏ tới một hồ sơ thuộc `KY-LAB-B`; hai ánh xạ đầu giữ nguyên. Chỉ ra phép kiểm tra nào vẫn đạt, phép nào thất bại và vì sao không thể xác nhận thông báo. **Đầu ra:** bảng ba lớp kiểm tra, tổng độ phủ, mã vướng mắc của `D-03` và các nhãn không được sửa.
3. **Xung đột không có bản đính chính:** Nguồn đưa lại cùng khóa `D-02` nhưng giá trị là 35 thay vì 36, không có phiên bản đính chính; vẫn chưa có ánh xạ cho `D-03`. Xác định dữ liệu nào được giữ, vướng mắc nào cần ghi và vì sao không sửa nhãn NB để cân bằng. **Đầu ra:** quy tắc chặn ghi đè, bảng trạng thái từng dòng trong góc nhìn kiểm tra đang mở, tổng hai nhóm và hai tiêu chí nghiệm thu cho việc giữ phiên bản cũ.
4. **Thiết kế kiểm tra kế nhiệm:** Sau khi ảnh chụp đã được xác nhận trong lớp học, xuất hiện `KQ-11@3`; chưa có phiên bản hồ sơ hoặc nhãn đầu vào kế nhiệm. Vẽ đường tham chiếu lịch sử từ `D-01` tới phiên bản kết quả cũ, rồi chỉ ra cần thêm đầu vào nào trước khi đánh giá một bản đối soát kế nhiệm. **Đầu ra:** sơ đồ tham chiếu, danh sách đầu vào còn thiếu và ba tiêu chí nghiệm thu phủ lịch sử, quyền sửa, phạm vi kiểm tra lại.

Mỗi câu trả lời cần nêu được dòng nguồn, phiên bản hồ sơ, trạng thái kiểm tra và dữ liệu không được tự suy diễn. Không đưa ra đề nghị gửi hồ sơ thật, thực hiện thanh toán hoặc xác định nghĩa vụ của bên nào.

## Câu hỏi tự kiểm tra

1. Vì sao cùng định danh `NB-L01` không làm `HS-A@3` và `HS-B@1` trở thành một đích đối soát?
2. Bộ khóa phạm vi có những thành phần nào? Cùng `ky_id` đã đủ chưa?
3. Một dòng có hai mã vướng mắc được cộng vào nhóm chưa xác định mấy lần? Vì sao?
4. `SAN_SANG` khác `DA_XAC_NHAN_MO_PHONG` ở bằng chứng nào, dù tổng điểm giống nhau?
5. Khi 18 điểm chưa xác định được làm rõ, nhãn NB có tự giảm không? Việc đó cho phép kết luận gì về quyền lợi thật?
6. Người chỉ có quyền xem `HS-A@3` có được xem đủ ba hồ sơ và tổng của cả thông báo không? Cần ghi nhãn tổng như thế nào?

## Đáp án gợi ý

<details>
<summary>Đáp án 4 bài thực hành</summary>

1. **Nạp lại cùng nguồn:** Có ba lần tiếp nhận gồm một lần đầu và hai lần thử lại, nhưng chỉ ba dòng duy nhất đóng góp `45 + 36 + 18 = 99`. Đã khớp vẫn là 81, chưa xác định vẫn là 18 vì chưa có `MAP-03@1`; thông báo là `CHO_LAM_RO`. Nhật ký phân biệt lần thử, người nạp giả lập, khóa nguồn, phiên bản và kết quả “trùng nội dung, không tạo dòng mới”. Đếm số lần thử như số bộ dòng sẽ cho 297 điểm, sai bản chất nhận diện nguồn; hai lần nhận cùng nội dung riêng lẻ cũng không được cộng thành 198.
2. **Đích khác kỳ:** Cấu trúc nguồn đạt với 99. Độ phủ được bảo toàn theo `81 + 18 = 99` nhưng chưa đầy đủ; `D-03` mang mã `SAI_PHAM_VI_KY` và không có liên kết được chấp nhận vào đích khác kỳ. Kiểm tra từng hồ sơ: `HS-A@3` có 45/45, `HS-B@1` có 36/36; `HS-C@2` chưa có dòng đúng căn cứ, không được coi là đạt. Trạng thái là `CHO_LAM_RO`; giữ nguyên kỳ nguồn, BH là 45, 36, 18 và NB là 15, 12, 6. Điểm bằng nhau không hợp thức hóa đích ngoài phạm vi.
3. **Xung đột không có bản đính chính:** Không ghi đè 36 bằng 35, không thêm một dòng mới cùng khóa, không bỏ dữ liệu nạp lại khỏi lịch sử. Giữ dòng nguồn 36 và bản nhập xung đột làm bằng chứng có giới hạn quyền xem. Trong góc nhìn kiểm tra đang mở, `D-01` khớp 45, `D-02` có mã `XUNG_DOT_NGUON` nên 36 được chuyển sang chưa xác định, `D-03` thiếu ánh xạ nên 18 cũng chưa xác định; tổng là `45 + 54 = 99`. Không tính 35 vào tổng hiệu lực, cũng không cộng cả 35 và 36. Thông báo là `CHO_LAM_RO`; nhãn NB không thay đổi vì xung đột nguồn không tạo nhãn mới. Tiêu chí thứ nhất: khi nhận cùng khóa khác nội dung, dòng gốc vẫn là 36 và sự kiện xung đột truy được. Tiêu chí thứ hai: khi chưa có bản đính chính được cấp, thao tác xác nhận bị chặn và không có bản nguồn 35 tự thay thế. Nếu có ảnh chụp lịch sử ở một nhánh khác, ảnh chụp đó không bị viết lại theo trạng thái kiểm tra hiện tại.
4. **Thiết kế kiểm tra kế nhiệm:** Đường lịch sử là `TB-LAB-01@1 / D-01 → MAP-01@1 → HS-A@3 → CD-11 / KQ-11@2`. Kết quả `KQ-11@3` không tự thay thế nút cuối của đường đã chụp. Cần đầu vào giảng viên xác định quan hệ kế nhiệm của kết quả, phạm vi tác động, phiên bản hồ sơ mới nếu có, ánh xạ áp dụng, bộ nhãn BH/NB và bộ khóa phạm vi dùng cho bản kiểm tra mới; chưa được suy ra điểm từ kết quả mới. Ba tiêu chí: ảnh chụp cũ luôn mở lại đúng `KQ-11@2`; người chuẩn bị chỉ tạo đề xuất kế nhiệm và không sửa lịch sử hay tự xác nhận; khi thiếu đầu vào tác động thì bản kiểm tra mới chờ làm rõ, còn khi đủ thì kiểm tra lại các đích bị ảnh hưởng và giữ các đích không bị ảnh hưởng theo phạm vi đã cấp. Nhờ vậy thay đổi nguồn được nhìn thấy nhưng không biến thành kết luận lâm sàng hoặc tài chính.

</details>

<details>
<summary>Đáp án 6 câu hỏi tự kiểm tra</summary>

1. `HS-A@3` gắn `LK-11`, `HS-B@1` gắn `LK-12`; định danh người bệnh giống nhau không xóa hai ngữ cảnh sự kiện riêng. Vì vậy hai dòng và hai đích phải truy vết độc lập, kể cả sau gộp định danh.
2. Bộ khóa gồm đơn vị giả lập, bên giả lập, khóa kỳ và đơn vị điểm. Chỉ cùng kỳ là chưa đủ vì có thể lẫn dữ liệu của bên hoặc đơn vị khác.
3. Chỉ cộng một lần theo khóa dòng duy nhất. Mã lỗi dùng giải thích nguyên nhân, không phải đơn vị đóng góp điểm; cộng theo số lỗi sẽ phá phương trình độ phủ.
4. `SAN_SANG` có nghĩa các kiểm tra đã đạt nhưng chưa có kết quả rà soát và lưu ảnh chụp hoàn chỉnh. `DA_XAC_NHAN_MO_PHONG` cần thêm người rà soát độc lập cùng bằng chứng lưu thành công, không chỉ cần tổng bằng 99.
5. Không: NB là đầu vào bất khả suy diễn, không phải phần bù của độ phủ. Làm rõ dòng chỉ đổi tình trạng liên kết; không cho phép kết luận về quyền lợi, trách nhiệm hay tiền thật.
6. Không, quyền theo hồ sơ không tự mở rộng theo thông báo. Màn hình chỉ trình bày dữ liệu được phép với nhãn “Tổng trong phạm vi hồ sơ được cấp quyền”, không hiển thị tổng toàn thông báo nếu chưa được cấp quyền vì con số đó cũng có thể làm lộ dữ liệu ngoài phạm vi.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ đơn vị `DIEM_LOP_HOC` không quy đổi và giữ BH/NB như nhãn đầu vào, không như nghĩa vụ thật.
- [ ] Chỉ có một thông báo giả lập; các dòng nguồn và các hồ sơ đích có định danh riêng, không gộp vì cùng người bệnh.
- [ ] Mỗi liên kết được chấp nhận có đủ bộ khóa phạm vi, phiên bản hồ sơ và ánh xạ áp dụng cho đúng dòng.
- [ ] Tổng ba dòng duy nhất là 99; nạp lại cùng khóa, cùng nội dung không tăng số dòng hoặc tổng.
- [ ] Trước khi cấp `MAP-03@1`, màn hình thể hiện đúng 81 đã khớp, 18 chưa xác định và `CHO_LAM_RO`.
- [ ] Sau ánh xạ đúng và rà soát độc lập, ba đích nhận đúng 45, 36, 18; NB giữ nguyên 15, 12, 6.
- [ ] Nhánh sai kỳ và xung đột nguồn đều chặn xác nhận; nhiều mã lỗi của một dòng không nhân số điểm chưa xác định.
- [ ] Ảnh chụp lưu đủ dòng, ánh xạ, đích phiên bản, phạm vi và người rà soát; lỗi lưu không để lại cờ đã xác nhận dở.
- [ ] Đường lịch sử từ `D-01` vẫn tới `HS-A@3` và `KQ-11@2` khi xuất hiện kết quả kế nhiệm.
- [ ] Quyền xem một hồ sơ không làm lộ các hồ sơ khác hoặc tổng toàn thông báo; nhật ký không chứa nội dung kết quả không cần thiết.
- [ ] Bốn bài thực hành và sáu câu tự kiểm tra đều có đáp án tương ứng trong khối ẩn; sơ đồ và bảng không bị cắt.

## 12. Kết luận nghiệp vụ

Một thông báo bao phủ nhiều hồ sơ cần được kiểm tra theo cả chiều tổng và chiều từng dòng. Bộ khóa phạm vi giữ đúng kỳ; ánh xạ giữ đúng đích; phiên bản giữ đúng bằng chứng tại thời điểm kiểm tra; khóa nguồn ngăn đếm lặp; quyền truy cập và lịch sử thay thế giúp giải thích kết quả mà không mở rộng dữ liệu không cần thiết.

Với bộ đề 99 điểm, trạng thái ban đầu là 81 điểm đã khớp và 18 điểm chưa xác định. Chỉ khi fixture ánh xạ `MAP-03@1` được cấp và việc rà soát độc lập hoàn tất, ứng dụng lớp học mới ghi nhận ba liên kết đủ 99 điểm. Kết quả đó chỉ xác nhận tính nhất quán của mô hình giả lập, không xác nhận chi trả, quyền lợi hay trách nhiệm tài chính ngoài đời.

## Tài liệu tham khảo

Các trang chính thức dưới đây dùng để tra cứu khái niệm mô hình dữ liệu và lưu vết. Bộ đề điểm, tên trường và trạng thái trong bài là thiết kế sư phạm riêng, không phải tài nguyên FHIR hợp chuẩn, biểu mẫu bảo hiểm hoặc hướng dẫn triển khai thanh toán.

1. [HL7 FHIR R4 — PaymentReconciliation, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/paymentreconciliation.html): Tra cứu cách chuẩn phân biệt đối tượng tổng và các chi tiết tham chiếu; bài chỉ mượn góc nhìn quan hệ một đầu với nhiều chi tiết, không dùng trường tiền tệ hay quy trình chi trả của chuẩn.
2. [HL7 FHIR R4 — Provenance, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): Tra cứu nguồn gốc tạo/sửa dữ liệu, các tác nhân và tham chiếu tới phiên bản cụ thể; hỗ trợ lý giải vì sao ảnh chụp cần giữ đúng bằng chứng cũ.
3. [HL7 FHIR R4 — AuditEvent, Scope and Usage; Background and Context](https://hl7.org/fhir/R4/auditevent.html): Tra cứu nhật ký sự kiện, kiểm soát truy cập và bảo vệ tính toàn vẹn bản ghi; hỗ trợ tách lịch sử thao tác khỏi bản thân liên kết nghiệp vụ.
