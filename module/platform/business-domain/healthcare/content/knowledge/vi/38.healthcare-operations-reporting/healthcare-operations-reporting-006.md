# Chỉ định tồn, kết quả chưa duyệt và báo cáo phải đính chính

> **Trọng tâm bài học:** Đối chiếu ba phép đếm thẻ CD, KQ và báo cáo logic BC bằng đúng cờ giảng viên cấp, giữ riêng danh tính và đơn vị của từng cột. **Nguyên tắc cốt lõi:** Chọn đúng phiên bản BC trước khi đếm và giữ đường lần từ bản nháp sửa về bộ thẻ, quy ước cùng bản nháp bị thay thế; thiếu dữ kiện phải được ghi riêng, không đổi thành số không.

## Mục tiêu học tập

- Phân biệt được ba đơn vị đếm CD, KQ, BC và hai lớp phiên bản đầu vào/bảng nháp.
- Lập được bảng đối chiếu mã được đếm và mã bị loại cho cả ba cột từ một bộ thẻ đóng.
- Kiểm chứng được mỗi mã BC có đúng một phiên bản được chọn, không dựa vào số thứ tự phiên bản.
- Xác định được cột chưa đủ dữ kiện khi cờ bị thiếu hoặc mâu thuẫn, đồng thời giữ nguyên kết luận của cột độc lập hợp lệ.
- Viết được bản nháp thay thế kèm bộ thẻ, quy ước, lý do sửa và liên kết về bản cũ mà không sửa thẻ nguồn.

> **Phạm vi của bài:** Bài học thuộc `BUSINESS_DOMAIN_HEALTHCARE`, chương **Báo cáo vận hành**, chỉ thực hành đếm thẻ giả lập trên giấy và ghi nhãn phiên bản của bảng tổng hợp. Ba cụm từ trong tiêu đề được dùng như **nhãn nguyên khối do giảng viên cấp**, không phải kết luận được người học suy ra từ nội dung y tế. Không mở, đọc hay diễn giải nội dung chỉ định, kết quả hoặc hồ sơ người bệnh; không mô phỏng quyết định chuyên môn, chăm sóc hay thứ tự ưu tiên. Mọi bảng dưới đây là bản nháp học tập, không được phát hành hoặc gửi đi.

## 1. Bài toán cần giải quyết

Một trang tổng hợp có thể đồng thời ghi số thẻ mang nhãn “chỉ định tồn”, số thẻ mang nhãn “kết quả chưa duyệt” và số **báo cáo logic** có phiên bản được chọn mang nhãn “phải đính chính”. Ba con số nhìn giống nhau về hình thức nhưng đơn vị đếm khác nhau. Cộng chúng thành một tổng duy nhất sẽ làm mất nghĩa của bảng.

Bài này không nhắc lại các kỹ thuật BA nền tảng đã có trong `BUSINESS_ANALYSIS`. Trọng tâm là quy ước đếm và lưu vết bản nháp cho đúng ba nhãn báo cáo của miền y tế:

- Đếm theo danh tính của từng loại thẻ, không theo số dòng chép lại.
- Giữ riêng nhãn của ba loại đối tượng.
- Phân biệt báo cáo logic với từng phiên bản của báo cáo đó.
- Gắn kết quả đếm với bộ thẻ và quy ước đã dùng.
- Khi sửa bảng nháp, giữ bản cũ, ghi rõ bản thay thế và phần thay đổi.

Sau bài học, người học có thể tự đối chiếu ba số đếm từ một bộ thẻ đóng, giải thích vì sao một dòng bị loại khỏi phép đếm và lập một chuỗi hai bản nháp có thể lần lại được.

## 2. Ranh giới đối tượng: không gom các danh tính khác nhau

Trong toàn module, hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả là các loại đối tượng khác nhau. Chúng không thay thế danh tính cho nhau. Riêng bài thực hành này **chỉ cung cấp ba loại thẻ** dưới đây; không cung cấp hồ sơ người bệnh, lịch hẹn hay lượt khám để tính toán.

| Loại thẻ | Khóa dùng trong bài | Nhãn duy nhất được dùng để chọn thẻ | Đơn vị đếm |
|---|---|---|---|
| `CD` | `ma_cd` | `ton` | Một mã thẻ CD khác nhau |
| `KQ` | `ma_kq` | `chua_duyet` | Một mã thẻ KQ khác nhau |
| `BC` | `ma_bc` cùng nhãn phiên bản | `phai_dinh_chinh` trên phiên bản được chọn | Một mã báo cáo logic khác nhau |

Các trường nhãn có giá trị `1` hoặc `0`, đều do giảng viên cho sẵn:

- `1`: thuộc nhóm được đếm trong đúng cột đang xét.
- `0`: không thuộc nhóm được đếm trong cột đó.
- Trống, khác `0/1`, hoặc có hai giá trị xung đột: chưa đủ dữ kiện để hoàn tất phép đếm liên quan.

Không diễn giải `ton=1` thành một trạng thái y tế khác. Không giải thích `chua_duyet=1` bằng nội dung kết quả. Không tự kết luận `phai_dinh_chinh=1` từ một dấu hiệu ngoài bộ thẻ. Người học chỉ đọc **cờ đã cấp**, tương tự việc chọn các thẻ có một màu quy ước.

Một mã `CD-01` và một mã `KQ-01` vẫn là hai đối tượng khác loại. Kể cả giảng viên cho một liên kết giữa chúng, liên kết đó cũng không biến một thẻ CD thành thẻ KQ và không quyết định nhãn của thẻ còn lại.

## 3. Tờ quy ước phải có trước khi đếm

Bộ thẻ chỉ có nghĩa khi đi cùng một tờ quy ước cố định. Với bài mẫu, tờ đó có tên `Q-UOC-A`:

| Nội dung | Quy ước của bài mẫu |
|---|---|
| Bộ đầu vào | `BO-THE-A`, các dòng được liệt kê đầy đủ ở mục 6 |
| Phạm vi | Chỉ các mã có mặt trong bộ thẻ này |
| CD và KQ | Mỗi mã xuất hiện đúng một dòng hợp lệ |
| BC | Một mã có thể có nhiều phiên bản nhưng chỉ một phiên bản được giảng viên đánh dấu `duoc_chon=1` |
| Nhãn được đếm | Chỉ giá trị `1` của đúng trường tương ứng |
| Dòng trống hoặc mâu thuẫn | Ghi là vướng mắc của dữ kiện; không tự điền |
| Quan hệ giữa ba nhóm | Không suy nhãn nhóm này từ nhóm khác; không cộng ba số đếm |
| Đầu ra | Một bảng nháp học tập ghi riêng ba đơn vị |

`BO-THE-A` là tên một tập thẻ đóng, không phải một nguồn đang thay đổi. Nếu giảng viên đưa bộ thẻ khác, người học phải ghi tên bộ mới; không âm thầm thay vài dòng rồi tiếp tục gọi đó là cùng một đầu vào.

Không dùng ngày tháng để suy ra nhãn “tồn”, không dùng mức độ hay nội dung kết quả để suy ra “chưa duyệt”, không đặt ngưỡng hoặc đánh giá chất lượng hoạt động từ các số đếm của bài. Các con số chỉ mô tả việc có bao nhiêu thẻ thỏa quy ước đã cho.

## 4. Ba phép đếm độc lập

### Sơ đồ đối chiếu trên giấy

```mermaid
flowchart TD
  A["Bộ thẻ đóng và tờ quy ước"] --> B["Tách CD, KQ và BC"]
  B --> C["CD: kiểm cờ ton và mã khác nhau"]
  B --> D["KQ: kiểm cờ chua_duyet và mã khác nhau"]
  B --> E["BC: kiểm đúng một bản được chọn cho mỗi mã"]
  C --> F["Ghi số CD hoặc thiếu dữ kiện CD"]
  D --> G["Ghi số KQ hoặc thiếu dữ kiện KQ"]
  E --> H["Xét cờ trên bản chọn: ghi số BC hoặc vướng mắc BC"]
  F --> I["Bảng nháp: ba cột và ba đơn vị riêng"]
  G --> I
  H --> I
  I --> J["Đối chiếu từng mã với bộ thẻ gốc"]
  J --> K{"Bảng nháp có lỗi?"}
  K -->|Có| L["Giữ bản cũ, lập bản nháp thay thế và lý do"]
  K -->|Không| M["Ghi sổ theo dõi bản nháp"]
  L --> M
```

Sơ đồ chỉ mô tả các bước làm bài trên giấy. Một cột vướng dữ kiện không làm cột khác tự đổi cờ hoặc mất đơn vị; ghi rõ tình trạng của từng cột thay vì ép cả bảng thành ba số.

### 4.1. Nhóm CD

Chọn tất cả thẻ CD hợp lệ trong bộ đầu vào, lấy những thẻ có `ton=1`, rồi đếm số `ma_cd` khác nhau.

Ví dụ chỉ có `CD-A` với `ton=1` thì số đếm là một thẻ CD, dù người học đã chép thẻ đó ra hai dòng nháp. Dòng chép lặp không tạo thêm một đối tượng.

Nếu cùng mã nhưng có hai giá trị nhãn khác nhau trong đầu vào, đó không phải một trường hợp để tự chọn giá trị thuận tiện. Phép đếm CD chưa có kết luận cuối cho đến khi giảng viên cung cấp dữ kiện thống nhất.

### 4.2. Nhóm KQ

Tương tự, chọn thẻ KQ có `chua_duyet=1` và đếm số `ma_kq` khác nhau. Chỉ dùng cờ `chua_duyet`; không mở hoặc tưởng tượng nội dung phía sau thẻ.

Một thẻ CD có `ton=1` không bắt buộc đi cùng một thẻ KQ có `chua_duyet=1`, và ngược lại. Bài không đưa quy tắc chuyển đổi giữa hai loại đối tượng.

### 4.3. Nhóm BC

Nhóm BC cần hai bước riêng:

1. Với mỗi `ma_bc`, lấy đúng phiên bản có `duoc_chon=1` do giảng viên cấp.
2. Trong các phiên bản đã chọn, đếm số `ma_bc` có `phai_dinh_chinh=1`.

Không đếm tất cả các phiên bản mang cờ `1`. Một phiên bản cũ được giữ lại để nhìn thấy lịch sử, không tự trở thành một báo cáo logic bổ sung trong bảng hiện tại.

Không tự chọn phiên bản có số lớn nhất. Các nhãn `v1`, `v2`, `v3` chỉ giúp phân biệt bản. Quyết định bản nào thuộc phép đếm đã nằm trong trường `duoc_chon` của đề bài.

Nếu một `ma_bc` có không hoặc có hơn một phiên bản được chọn, phép đếm BC bị vướng. Không coi trường hợp thiếu bản chọn là `phai_dinh_chinh=0`.

## 5. Hai loại phiên bản không được lẫn nhau

Trong bài có hai lớp nhãn phiên bản:

| Lớp | Ví dụ | Mục đích |
|---|---|---|
| Phiên bản trên thẻ BC đầu vào | `BC-01/v1`, `BC-01/v2` | Phân biệt các bản của cùng báo cáo logic trong bộ thẻ giảng viên cung cấp |
| Phiên bản của bảng nháp do người học lập | `NHAP-A/r1`, `NHAP-A/r2` | Theo dõi việc người học sửa bảng tổng hợp trên giấy |

Sửa `NHAP-A/r1` thành `NHAP-A/r2` không có nghĩa người học được đổi cờ trên `BC-01/v1` hoặc chọn lại `BC-01/v2`. Đầu vào vẫn là đầu vào. Lỗi chép hay lỗi đếm ở bảng nháp phải được sửa ở một bản nháp mới, giữ nguyên bộ thẻ nguồn.

Một bản nháp tối thiểu ghi:

```text
ma_bang_nhap
phien_ban_nhap
bo_the
quy_uoc
ba_so_dem_va_don_vi
bang_doi_chieu_ma_duoc_dem
thay_the_ban_nhap_nao
ly_do_sua
```

`thay_the_ban_nhap_nao` để trống ở bản đầu. Ở bản sau, ghi đầy đủ mã và phiên bản được thay thế. Đây là ghi chú trong vở bài tập, không phải quy trình phát hành hay gửi thông báo thực tế.

## 6. Bộ thẻ giả lập đầy đủ

Tất cả mã dưới đây chỉ là mã thẻ của bài. Không có nội dung chỉ định hoặc kết quả ẩn cần được diễn giải.

### 6.1. Thẻ CD của `BO-THE-A`

| `ma_cd` | `ton` |
|---|---:|
| CD-01 | 1 |
| CD-02 | 0 |
| CD-03 | 1 |
| CD-04 | 1 |

### 6.2. Thẻ KQ của `BO-THE-A`

| `ma_kq` | `chua_duyet` |
|---|---:|
| KQ-01 | 1 |
| KQ-02 | 0 |
| KQ-03 | 1 |
| KQ-04 | 0 |

### 6.3. Thẻ BC của `BO-THE-A`

| `ma_bc` | Phiên bản đầu vào | `duoc_chon` | `phai_dinh_chinh` |
|---|---|---:|---:|
| BC-01 | v1 | 0 | 1 |
| BC-01 | v2 | 1 | 0 |
| BC-02 | v1 | 1 | 1 |
| BC-03 | v3 | 1 | 0 |

Ở đây có bốn dòng phiên bản BC nhưng chỉ có ba mã báo cáo logic. Riêng `BC-01/v1` mang cờ đính chính `1` nhưng không được chọn, nên không nằm trong phép đếm BC hiện tại. Không cần và không được suy đoán điều gì đã diễn ra giữa `v1` và `v2`.

## 7. Sản phẩm mẫu: thực hiện từ đầu đến cuối

### Bước 1 — Chốt đầu vào trên tờ nháp

Ghi `bo_the=BO-THE-A` và `quy_uoc=Q-UOC-A`. Chép ba tiêu đề cột cùng đơn vị, không viết một cột chung tên “tổng tồn”.

### Bước 2 — Kiểm tra điều kiện đếm

- Bốn mã CD khác nhau; mọi cờ `ton` là `0` hoặc `1`.
- Bốn mã KQ khác nhau; mọi cờ `chua_duyet` là `0` hoặc `1`.
- Mỗi mã BC có đúng một phiên bản được chọn.
- Mọi cờ của các phiên bản BC được chọn đều là `0` hoặc `1`.

Bộ thẻ đạt các điều kiện này nên có thể ghi kết quả hoàn chỉnh của phép đếm trên giấy.

### Bước 3 — Lập bảng đối chiếu

| Cột | Mã thực sự được đếm | Số đếm | Đơn vị |
|---|---|---:|---|
| Chỉ định tồn | CD-01, CD-03, CD-04 | 3 | Thẻ CD khác mã |
| Kết quả chưa duyệt | KQ-01, KQ-03 | 2 | Thẻ KQ khác mã |
| Báo cáo phải đính chính | BC-02, dùng phiên bản v1 | 1 | Báo cáo logic khác mã |

Giữ thêm lý do loại các dòng không được đếm:

| Dòng bị loại | Lý do theo quy ước |
|---|---|
| CD-02 | `ton=0` |
| KQ-02, KQ-04 | `chua_duyet=0` |
| BC-01/v1 | `duoc_chon=0` |
| BC-01/v2, BC-03/v3 | Được chọn nhưng `phai_dinh_chinh=0` |

Không ghi “không còn vấn đề” cho các dòng cờ `0`. Giá trị `0` chỉ nói rằng dòng đó không thuộc phép đếm đang xét.

### Bước 4 — Điền bảng nháp

```text
BẢNG NHÁP HỌC TẬP — KHÔNG PHÁT HÀNH
Mã: NHAP-A
Phiên bản: r2
Đầu vào: BO-THE-A
Quy ước: Q-UOC-A

Chỉ định tồn: 3 thẻ CD khác mã
Kết quả chưa duyệt: 2 thẻ KQ khác mã
Báo cáo phải đính chính: 1 báo cáo logic khác mã

Thay thế: NHAP-A/r1
Lý do: Bản r1 đã đếm cả BC-01/v1, vốn không được chọn.
Đối chiếu: CD-01, CD-03, CD-04; KQ-01, KQ-03; BC-02/v1.
```

Ba số `3`, `2`, `1` được giữ riêng. Không tạo thêm dòng `3+2+1=6` rồi gọi là sáu trường hợp cùng loại. Chúng không có chung đơn vị nghiệp vụ.

### Bước 5 — Giữ bản cũ cùng dấu vết sửa

Giả sử bản nháp `NHAP-A/r1` trước đó ghi `3; 2; 2` vì người học đếm cả `BC-01/v1` lẫn `BC-02/v1`. Đây là **lỗi chọn dòng của người học**, không phải dữ kiện mới về các đối tượng.

| Thuộc tính | NHAP-A/r1 | NHAP-A/r2 |
|---|---|---|
| Bộ thẻ | BO-THE-A | BO-THE-A |
| Quy ước | Q-UOC-A | Q-UOC-A |
| Số thẻ CD | 3 | 3 |
| Số thẻ KQ | 2 | 2 |
| Số báo cáo logic BC | 2, bản ghi sai | 1, bản sửa |
| Ghi chú trong sổ nháp | Được r2 thay thế | Thay thế r1 |

Giữ nguyên nội dung cũ của `r1`; ghi liên kết “được r2 thay thế” ở sổ theo dõi bản nháp, không tẩy số `2` rồi khiến người đọc tưởng `r1` luôn có số `1`. Không thay nhãn của thẻ đầu vào để hợp thức hóa bảng đếm sai.

### Ba điểm phân tích thiết kế

1. **Giữ danh tính báo cáo logic riêng với danh tính phiên bản.** `BC-01/v1` và `BC-01/v2` cùng thuộc `BC-01`; lọc bản chọn trước giúp không biến hai dòng lịch sử thành hai báo cáo logic.
2. **Lưu mã được đếm bên cạnh con số.** Bảng đối chiếu ở bước 3 giải thích được vì sao BC bằng `1`; chỉ có ba số cuối thì không nhận diện được lỗi đếm nhầm `BC-01/v1`.
3. **Tách bản nháp khỏi thẻ nguồn.** `NHAP-A/r2` sửa phép đếm của người học, không sửa `BO-THE-A`; cặp tham chiếu bản cũ/bản mới và lý do sửa giữ nguyên ý nghĩa của cả hai lần ghi.

### Tiêu chí nghiệm thu bảng nháp mẫu

| Mã | Điều kiện cho trước | Khi đối chiếu trên giấy | Đầu ra phải thấy |
|---|---|---|---|
| AC-A1 | Đủ `BO-THE-A` và `Q-UOC-A` như mục 3, 6 | Đếm độc lập theo đúng cờ | CD = 3, KQ = 2, BC = 1, mỗi cột có đơn vị và tập mã ở bước 3 |
| AC-A2 | `BC-01/v1` không được chọn dù cờ đính chính bằng 1 | Xét nhóm BC | Loại v1; xét v2 có cờ bằng 0; không đếm `BC-01` |
| AC-A3 | Bản nháp r1 đã đếm BC bằng 2 | Sửa thành r2 | r2 ghi BC bằng 1, CD/KQ không đổi, tham chiếu r1 cùng lý do; nội dung r1 được giữ |
| AC-A4 | Xét riêng biến thể: `BC-03/v3` thiếu `duoc_chon` | Kiểm tra điều kiện đếm BC | Ghi BC chưa đủ dữ kiện kèm đúng mã/trường; CD vẫn 3 và KQ vẫn 2 |

AC-A4 là **nhánh ngoại lệ độc lập**, không phải thay đổi ngầm của `BO-THE-A` ở sản phẩm mẫu. Trong nhánh này, bảng trên giấy chỉ hoàn tất hai cột CD/KQ; không lấy số BC bằng `1` của đề đủ dữ kiện để điền sang. Chỉ dùng đề được giảng viên làm rõ nếu muốn tiếp tục cột còn vướng.

## 8. Phân biệt ba tình huống hay bị gọi chung là “đính chính”

### 8.1. Cờ BC đã có sẵn trong đề

`BC-02/v1` có `phai_dinh_chinh=1`. Người học đếm thẻ này vì nhãn đã được cấp. Bài không cung cấp lý do của nhãn, không yêu cầu đánh giá lý do đó và không yêu cầu thực hiện đính chính báo cáo BC.

### 8.2. Người học đếm sai trên cùng bộ thẻ

Trường hợp `NHAP-A/r1` đếm sai là lỗi của bảng nháp. Người học giữ bản cũ, tạo `r2`, ghi dòng nào bị chọn sai và số nào thay đổi. Việc này không tự tạo thêm một thẻ BC mang cờ `1` trong `BO-THE-A`.

### 8.3. Giảng viên cấp một bộ thẻ mới

Nếu có `BO-THE-B`, đây là đầu vào khác. Người học ghi tên bộ mới, đếm lại theo quy ước được cấp và lập một bảng nháp gắn với bộ mới. Không trộn vài dòng của `BO-THE-B` vào phép đếm vẫn mang tên `BO-THE-A`.

Ngay cả khi hai bảng có số đếm khác nhau, chỉ có thể nói phép đếm sử dụng đầu vào hoặc quy ước nào. Không từ chênh lệch đó suy ra diễn biến y tế, chất lượng chăm sóc hoặc mức độ khẩn cấp.

## 9. Các nhánh dữ kiện không đủ

Một bài đếm đúng không nhất thiết luôn cho ra đủ ba con số. Khi dữ kiện thiếu, cách biểu diễn sự thiếu cũng phải rõ.

| Tình huống trong bộ thẻ | Cách ghi trên giấy | Điều không được làm |
|---|---|---|
| Một thẻ CD thiếu `ton` | Cột CD: chưa đủ dữ kiện; ghi đúng mã thiếu cờ | Điền `0` vì không thấy `1` |
| Cùng mã KQ có hai cờ khác nhau | Cột KQ: vướng mâu thuẫn nhãn | Chọn một cờ theo phỏng đoán |
| Một BC có hai bản `duoc_chon=1` | Cột BC: chưa xác định được tập bản chọn | Tự lấy số phiên bản lớn hơn |
| Một BC không có bản được chọn | Cột BC: thiếu lựa chọn phiên bản | Bỏ mã đó và báo một tổng như thể hoàn chỉnh |
| Một dòng được chép lại y hệt vào vở | Đánh dấu dòng chép lặp; không tăng số mã | Tính thành hai đối tượng |
| Thiếu hẳn phần thẻ BC của đề | Cột BC: không có đủ đầu vào | Ghi `0 báo cáo phải đính chính` |

Nếu CD và KQ có đủ dữ kiện nhưng BC bị vướng, có thể ghi hai số đếm CD/KQ đã đối chiếu và ghi riêng BC là “chưa đủ dữ kiện”. Không lấy các phần đã đếm được để ước lượng phần còn thiếu, cũng không trình bày bảng như đã hoàn tất cả ba cột.

Với dòng chép lặp, cần phân biệt **lỗi chép vào vở** với **mâu thuẫn trong bộ thẻ nguồn**. Trường hợp đầu có thể nhận diện bằng đối chiếu lại bản đề; trường hợp sau cần giảng viên làm rõ. Không được tự sửa đề gốc.

## 10. Sổ theo dõi bản nháp

Sổ này chỉ ghi việc sửa bài của người học. Nó không chứa danh sách người nhận, lệnh gửi hay thao tác với một hệ thống thật.

| Bản nháp | Dựa trên bộ thẻ | Dựa trên quy ước | Thay thế | Ghi chú thay đổi |
|---|---|---|---|---|
| NHAP-A/r1 | BO-THE-A | Q-UOC-A | Không có | Bản đầu; số BC đã ghi sai là 2 |
| NHAP-A/r2 | BO-THE-A | Q-UOC-A | NHAP-A/r1 | Loại BC-01/v1 khỏi phép đếm vì không được chọn; số BC là 1 |

Sổ cho phép trả lời bốn câu hỏi cụ thể:

1. Con số này được đếm từ bộ thẻ nào?
2. Quy ước chọn dòng nào đã được dùng?
3. Bản nháp nào đã bị thay thế?
4. Bản sau sửa đúng dòng nào, có làm đổi các cột khác không?

Không chỉ ghi “đã cập nhật”. Trong bài mẫu, mô tả có ích là “loại `BC-01/v1` do `duoc_chon=0`, cột BC từ `2` thành `1`, CD và KQ không đổi”. Ghi đúng phạm vi sửa giúp người đối chiếu lần lại được phép đếm mà không cần biết nội dung y tế nào.

## Lỗi thường gặp và cách sửa

### Gộp ba loại thẻ vào một danh sách rồi đếm dòng

**Sai ở đâu:** Dòng phiên bản BC và mã đối tượng CD/KQ có vai trò khác nhau.

**Cách tránh:** Viết đơn vị ở tiêu đề cột trước, đối chiếu mã được đếm sau, cuối cùng mới ghi con số.

**Hệ quả và đối chiếu:** Sai: ghi một tổng chung từ mọi dòng. Đúng: ghi riêng `3 thẻ CD; 2 thẻ KQ; 1 báo cáo logic BC` của bài mẫu, vì các đơn vị không thể thay nhau.

### Suy nhãn KQ từ nhãn CD

**Sai ở đâu:** Đề không cung cấp quy tắc suy diễn đó. Hai cờ độc lập trong bài.

**Cách tránh:** Mỗi cột chỉ dùng đúng cờ của loại thẻ tương ứng; không bổ sung giả định về quan hệ giữa chúng.

**Hệ quả và đối chiếu:** Sai: thấy `CD-01/ton=1` rồi tự đánh dấu `KQ-01/chua_duyet=1`. Đúng: chỉ đọc cờ KQ đã cấp; suy nhãn làm xuất hiện đối tượng bị đếm không có căn cứ.

### Đếm tất cả bản BC có cờ đính chính

**Sai ở đâu:** Bỏ qua điều kiện `duoc_chon=1`, khiến lịch sử phiên bản bị tính thành nhiều báo cáo logic.

**Cách tránh:** Lập một danh sách bản được chọn trước khi xét cờ đính chính.

**Hệ quả và đối chiếu:** Sai: đếm cả `BC-01/v1` và `BC-02/v1` thành BC = 2. Đúng: chỉ `BC-02/v1` được đếm, BC = 1, vì v1 của BC-01 không được chọn.

### Tự chọn bản mang số lớn nhất

**Sai ở đâu:** Nhãn phiên bản không phải quyền tự quyết định bản thuộc phép đếm.

**Cách tránh:** Chỉ dùng lựa chọn giảng viên cung cấp. Thiếu lựa chọn thì ghi vướng mắc.

**Hệ quả và đối chiếu:** Sai: thay lựa chọn giảng viên bằng nhãn phiên bản lớn nhất. Đúng: với cặp `v2/duoc_chon=1` và `v8/duoc_chon=0`, chỉ xét v2; làm khác sẽ đổi tập đầu vào của phép đếm.

### Biến ô thiếu dữ kiện thành số không

**Sai ở đâu:** `0` là kết quả đã xét theo quy ước, còn thiếu dữ kiện là chưa có kết quả đầy đủ.

**Cách tránh:** Dùng nguyên văn “chưa đủ dữ kiện”, kèm mã và trường còn thiếu.

**Hệ quả và đối chiếu:** Sai: thiếu `ton` ở `CD-M` mà vẫn ghi cột CD đã hoàn tất. Đúng: ghi “CD chưa đủ dữ kiện: CD-M thiếu ton”; số không sẽ che mất cột chưa thể kết luận.

### Sửa đè bảng cũ hoặc sửa đầu vào để khớp bảng

**Sai ở đâu:** Không còn phân biệt được con số cũ, con số mới và nguồn của chúng.

**Cách tránh:** Giữ bản nháp cũ, ghi bản thay thế và lý do; không đổi thẻ nguồn.

**Hệ quả và đối chiếu:** Sai: tẩy số BC của r1 rồi ghi lại là 1. Đúng: giữ r1 ghi 2, lập r2 ghi 1 và ghi dòng bị loại; nếu sửa đè sẽ không lần lại được lỗi của lần ghi trước.

### Xem số đếm như kết luận về hoạt động y tế

**Sai ở đâu:** Bài chỉ có các nhãn nguyên khối, không có cơ sở cho kết luận đó.

**Cách tránh:** Dừng ở mô tả tập mã và phép đếm; không suy luận về nội dung, mức độ hay quyết định chuyên môn.

**Hệ quả và đối chiếu:** Sai: từ cờ 0 kết luận “không còn vấn đề”. Đúng: viết “không thuộc phép đếm này”; diễn giải thêm vượt dữ kiện và vượt phạm vi bài học.

## Bài thực hành

Bốn bài dưới đây độc lập, không chuyển cờ, số đếm hay bản nháp từ bài này sang bài khác. Mọi cờ đều do giảng viên cấp; chỉ lập bảng trong vở.

### Bài 1. Đếm cơ bản với bộ thẻ nhỏ

**Đầu vào:** `BO-THE-COBAN`, quy ước `Q-UOC-COBAN`: đếm mã khác nhau có cờ tương ứng bằng 1; BC chỉ xét đúng một bản được chọn; giữ riêng ba đơn vị.

| Loại | Mã | Phiên bản | `duoc_chon` | Cờ tương ứng |
|---|---|---|---|---|
| CD | CD-C1 | Không áp dụng | Không áp dụng | `ton=1` |
| CD | CD-C2 | Không áp dụng | Không áp dụng | `ton=0` |
| KQ | KQ-C1 | Không áp dụng | Không áp dụng | `chua_duyet=0` |
| KQ | KQ-C2 | Không áp dụng | Không áp dụng | `chua_duyet=0` |
| BC | BC-C1 | v1 | 1 | `phai_dinh_chinh=1` |

**Đầu ra:** Một bảng ba cột có số đếm, đơn vị, tập mã được đếm; ghi tên bộ thẻ và quy ước. Giải thích một câu vì sao số KQ bằng không vẫn là kết luận đầy đủ trong bài này.

### Bài 2. Đối chiếu đủ ba cột và sửa bản nháp

Dùng `BO-THE-TAP-1` và các quy ước giống `Q-UOC-A`, trừ tên bộ đầu vào. Giảng viên đã cấp toàn bộ cờ như sau:

**Thẻ CD**

| Mã | `ton` |
|---|---:|
| CD-X | 0 |
| CD-Y | 1 |
| CD-Z | 1 |

**Thẻ KQ**

| Mã | `chua_duyet` |
|---|---:|
| KQ-X | 1 |
| KQ-Y | 0 |
| KQ-Z | 1 |

**Thẻ BC**

| Mã | Phiên bản | `duoc_chon` | `phai_dinh_chinh` |
|---|---|---:|---:|
| BC-X | v1 | 0 | 1 |
| BC-X | v2 | 1 | 0 |
| BC-Y | v1 | 1 | 1 |
| BC-Z | v4 | 1 | 1 |

Thực hiện bốn yêu cầu, không bổ sung dữ kiện:

1. Lập ba số đếm, kèm đơn vị và danh sách mã được đếm.
2. Một bản nháp ghi số BC là `3` vì tính cả `BC-X/v1`. Viết một ghi chú sửa bản nháp đủ để lần lại sai sót.
3. Xét riêng một biến thể của đề: ô `duoc_chon` của `BC-Z/v4` bị để trống. Khi đó cột nào chưa thể hoàn tất? Không cộng dồn biến thể này vào đề gốc.
4. Xét riêng một biến thể khác: `KQ-Z` bị chép hai lần y hệt trong vở, trong khi bản đề chỉ có một dòng. Số đếm KQ có thay đổi không? Giải thích bằng đơn vị đếm.

### Bài 3. Giữ cột hợp lệ khi hai cột còn vướng

**Đầu vào:** `BO-THE-VUONG`, `Q-UOC-VUONG`. Quy ước: CD/KQ đếm mã khác nhau có cờ bằng 1; mỗi mã BC phải có đúng một bản được chọn trước khi xét cờ đính chính. Cờ thiếu hoặc lựa chọn mâu thuẫn khiến đúng cột liên quan chưa thể hoàn tất.

| Loại | Mã | Phiên bản | `duoc_chon` | Cờ tương ứng |
|---|---|---|---|---|
| CD | CD-M1 | Không áp dụng | Không áp dụng | `ton=1` |
| CD | CD-M2 | Không áp dụng | Không áp dụng | `ton` để trống |
| KQ | KQ-M1 | Không áp dụng | Không áp dụng | `chua_duyet=0` |
| KQ | KQ-M2 | Không áp dụng | Không áp dụng | `chua_duyet=1` |
| BC | BC-M1 | v1 | 1 | `phai_dinh_chinh=1` |
| BC | BC-M1 | v2 | 1 | `phai_dinh_chinh=0` |

**Đầu ra:** Bảng ghi tình trạng của cả ba cột, số và tập mã của cột đếm đủ; danh sách đúng mã/trường gây vướng ở hai cột khác. Viết hai điều cần được làm rõ trong đề, không tự điền cờ hoặc chọn phiên bản.

### Bài 4. Lập bộ bản nháp có thể lần lại

**Đầu vào độc lập:** `BO-THE-TONGHOP`, `Q-UOC-U`. Đếm mã khác nhau có cờ 1, chọn BC bằng `duoc_chon=1` chứ không bằng số phiên bản; mỗi mã BC phải có đúng một bản chọn. Không cộng ba cột.

| Loại | Mã | Phiên bản | `duoc_chon` | Cờ tương ứng |
|---|---|---|---|---|
| CD | CD-U1 | Không áp dụng | Không áp dụng | `ton=1` |
| CD | CD-U2 | Không áp dụng | Không áp dụng | `ton=0` |
| KQ | KQ-U1 | Không áp dụng | Không áp dụng | `chua_duyet=0` |
| KQ | KQ-U2 | Không áp dụng | Không áp dụng | `chua_duyet=1` |
| BC | BC-U1 | v2 | 1 | `phai_dinh_chinh=1` |
| BC | BC-U1 | v8 | 0 | `phai_dinh_chinh=0` |
| BC | BC-U2 | v1 | 1 | `phai_dinh_chinh=0` |

Bản `NHAP-U/r1` cùng dựa trên bộ thẻ/quy ước trên, ghi CD = 1, KQ = 1, BC = 0 vì người học tự lấy `BC-U1/v8`.

**Đầu ra:** Viết đủ bảng `NHAP-U/r2`: bộ thẻ, quy ước, ba số/đơn vị, mã được đếm, bản bị thay thế và lý do sửa. Thêm hai dòng sổ theo dõi r1/r2 và ba tiêu chí nghiệm thu trên giấy để kiểm chứng chọn bản, không đổi đầu vào và giữ được bản cũ.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bốn bài thực hành sau khi tự làm</summary>

### Đáp án bài 1

| Cột | Số đếm | Đơn vị | Mã được đếm |
|---|---:|---|---|
| CD | 1 | Thẻ CD khác mã | CD-C1 |
| KQ | 0 | Thẻ KQ khác mã | Tập rỗng |
| BC | 1 | Báo cáo logic khác mã | BC-C1, dùng v1 |

Ghi `BO-THE-COBAN` và `Q-UOC-COBAN`. KQ bằng 0 vì cả hai thẻ đều có cờ hợp lệ bằng 0, không có cờ trống hay mâu thuẫn; đây không phải trường hợp thiếu đầu vào.

### Đáp án bài 2

1. CD: **2 thẻ**, gồm `CD-Y`, `CD-Z`. KQ: **2 thẻ**, gồm `KQ-X`, `KQ-Z`. BC: **2 báo cáo logic**, gồm `BC-Y/v1`, `BC-Z/v4`. `BC-X/v1` không được chọn, còn bản được chọn `BC-X/v2` có cờ đính chính bằng `0`.
2. Ví dụ ghi chú: “Bản `NHAP-TAP/r2` thay thế `NHAP-TAP/r1`, cùng dựa trên `BO-THE-TAP-1`; loại `BC-X/v1` do `duoc_chon=0`; số BC từ `3` thành `2`; CD và KQ giữ nguyên `2`. Giữ nội dung bản r1 để đối chiếu.” Không đổi cờ trên thẻ BC.
3. Cột BC chưa thể hoàn tất vì chưa có lựa chọn rõ cho `BC-Z`. Hai cột CD và KQ vẫn đếm được từ phần dữ kiện hợp lệ. Không ghi BC bằng `1` hoặc `2` như một kết luận hoàn chỉnh.
4. Không đổi: vẫn **2 thẻ KQ khác mã**. Dòng chép lại không tạo thêm mã `KQ-Z` mới. Đối chiếu bản đề để nhận diện đây là lỗi chép vào vở, không phải một thẻ nguồn khác.

### Đáp án bài 3

| Cột | Tình trạng và nội dung được ghi |
|---|---|
| CD | Chưa đủ dữ kiện: `CD-M2` thiếu `ton`; không ghi số CD cuối |
| KQ | Hoàn tất: 1 thẻ KQ khác mã, tập mã `KQ-M2` |
| BC | Chưa đủ dữ kiện: `BC-M1/v1` và `BC-M1/v2` đều có `duoc_chon=1` |

Hai điểm cần làm rõ trong đề là cờ `ton` của `CD-M2` và lựa chọn duy nhất cho `BC-M1`. Không dùng cờ đính chính để quyết định bản chọn, vì hai bước có vai trò khác nhau. Cột KQ độc lập và đủ cờ nên không bị chuyển thành “chưa đủ dữ kiện” theo hai cột còn vướng.

### Đáp án bài 4

Bản r2 trên giấy có thể ghi:

```text
Mã bảng nháp: NHAP-U
Phiên bản nháp: r2
Bộ thẻ: BO-THE-TONGHOP
Quy ước: Q-UOC-U
CD: 1 thẻ CD khác mã — CD-U1
KQ: 1 thẻ KQ khác mã — KQ-U2
BC: 1 báo cáo logic khác mã — BC-U1, dùng v2
Thay thế: NHAP-U/r1
Lý do: r1 tự lấy BC-U1/v8 dù duoc_chon=0.
Sửa: dùng BC-U1/v2 có duoc_chon=1 và phai_dinh_chinh=1;
cột BC từ 0 thành 1; CD và KQ không đổi.
```

| Bản | Bộ thẻ / quy ước | Thay thế | Ghi chú |
|---|---|---|---|
| NHAP-U/r1 | BO-THE-TONGHOP / Q-UOC-U | Không có | Giữ nội dung cũ: 1; 1; 0; được r2 thay thế |
| NHAP-U/r2 | BO-THE-TONGHOP / Q-UOC-U | NHAP-U/r1 | 1; 1; 1; sửa riêng lựa chọn BC-U1 |

Ba tiêu chí nghiệm thu: (1) tập BC chỉ xét `BC-U1/v2`, `BC-U2/v1` và chỉ đếm mã thứ nhất; (2) mọi cờ, mã, nhãn phiên bản của bộ thẻ vẫn đúng như đề; (3) còn bản r1 với số BC cũ và đường tham chiếu r2 về r1 kèm lý do. Chọn v2 không phải ngoại lệ của quy ước: v2 được cấp cờ chọn, còn v8 thì không.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một dòng phiên bản BC không tự tương đương với một báo cáo logic mới?
2. Cờ bằng 0 khác với cờ để trống ở điểm nào đối với phép đếm?
3. Vì sao không thể dùng một liên kết giữa CD và KQ để suy cờ của thẻ còn lại?
4. Hai bảng có ba số giống nhau nhưng dựa trên hai bộ thẻ khác nhau có thể coi là cùng một bảng đối chiếu không? Vì sao?
5. Điều gì xảy ra nếu sửa nhãn phiên bản nháp nhưng không giữ tham chiếu về bản cũ và lý do sửa?
6. Số phiên bản đầu vào lớn nhất có đủ để chọn bản BC không? Ai cung cấp lựa chọn dùng trong bài?

<details>
<summary>Mở đáp án sáu câu tự kiểm tra</summary>

1. Một mã BC có thể có nhiều dòng phiên bản nhưng vẫn là một báo cáo logic; chỉ phiên bản được chọn góp cờ vào phép đếm hiện tại. Đếm dòng sẽ lẫn lịch sử với danh tính logic.
2. Cờ 0 là giá trị hợp lệ đã cho, nghĩa là không thuộc nhóm được đếm; cờ trống là thiếu thông tin nên chưa thể hoàn tất cột liên quan. Không được dùng 0 thay cho điều chưa biết.
3. Mỗi thẻ có cờ do giảng viên cấp riêng; liên kết không phải quy tắc chuyển cờ. Suy cờ sẽ tạo thêm giả định ngoài bộ thẻ.
4. Không. Bộ thẻ và quy ước là một phần căn cứ của bảng; cùng con số chưa chứng minh cùng tập mã hoặc cùng lựa chọn phiên bản.
5. Không lần lại được bản nào bị thay thế và vì sao số thay đổi. Nhãn r2 chỉ phân biệt tên bản, còn tham chiếu r1 và lý do mới nối được đường đối chiếu việc sửa.
6. Không. Trong bài, giảng viên cấp lựa chọn bằng `duoc_chon`; thứ tự nhãn phiên bản không thay cho cờ này. Thiếu hoặc có nhiều bản chọn thì ghi vướng mắc.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng tên bộ thẻ đóng và tờ quy ước ở đầu bảng nháp.
- [ ] Giữ đúng ba loại danh tính; không đưa hồ sơ, lịch hẹn hoặc lượt khám vào tập thẻ của bài.
- [ ] Đối chiếu mã CD/KQ khác nhau, không tăng số vì dòng chép lặp trong vở.
- [ ] Chỉ dùng đúng cờ của từng loại thẻ, không suy cờ từ một liên kết hay nhãn khác.
- [ ] Kiểm tra mỗi mã BC có đúng một bản được chọn trước khi xét cờ đính chính.
- [ ] Ghi được mã và phiên bản BC thực sự được xét, kể cả bản không mang số lớn nhất.
- [ ] Giữ riêng ba số cùng đơn vị; không tạo một tổng chung của ba loại đối tượng.
- [ ] Ghi đúng mã/trường còn thiếu hoặc mâu thuẫn thay vì tự điền 0 hay tự chọn bản.
- [ ] Lưu cả tập mã được đếm và lý do loại những dòng dễ nhầm để lần lại phép đếm.
- [ ] Khi sửa lỗi bảng nháp, còn bản cũ, mã bản thay thế, lý do và cột thay đổi; thẻ nguồn không đổi.
- [ ] Không gọi bảng hoàn tất ba cột khi còn cột chưa đủ dữ kiện.
- [ ] Toàn bộ sản phẩm dừng ở bài tập giấy, không có nội dung y tế, dữ liệu thật hoặc thao tác phát hành/liên lạc.

## 11. Kết luận

Ba nhãn trong bài là ba đầu vào phân loại độc lập do giảng viên cung cấp. Với CD và KQ, đếm mã thẻ khác nhau mang đúng cờ; với BC, chọn đúng phiên bản được cấp trước rồi đếm báo cáo logic mang cờ đính chính. Giữ riêng ba đơn vị, ghi bộ thẻ và quy ước, không biến dữ kiện thiếu thành số không.

Một bảng nháp sửa đúng còn phải để lại đường lần về bản cũ: bản nào bị thay thế, dòng nào bị chọn sai và số nào đã đổi. Toàn bộ việc thực hành dừng ở bảng nháp giấy và nhãn phiên bản, không diễn giải nội dung y tế hoặc thực hiện phát hành, liên lạc hay thao tác trên dữ liệu thật.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây dùng đối chiếu khái niệm nguồn gốc, danh tính và phiên bản của bảng tổng hợp. Quy ước thẻ CD/KQ/BC là quy ước học tập do giảng viên cấp, không phải quy tắc y tế lấy từ các nguồn này; bài không triển khai công nghệ hoặc phát hành dữ liệu.

1. [W3C — Data on the Web Best Practices](https://www.w3.org/TR/dwbp/): Tra Best Practice 5, 7 và 8 về ghi nguồn gốc, nhãn phiên bản và mô tả thay đổi giữa các bản, tương ứng các ô bộ thẻ/phiên bản/lý do sửa của sổ nháp.
2. [W3C — PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/): Tra mục 5.2.2 “Revision” để phân biệt một bản sửa với bản gốc và quan hệ giữa chúng; chỉ dùng cách phân biệt khái niệm khi đối chiếu r1/r2 trên giấy.
3. [Dublin Core Metadata Initiative — DCMI Metadata Terms](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/): Tra các thuật ngữ `source`, `isVersionOf`, `replaces`, `isReplacedBy` để phân biệt nguồn, quan hệ phiên bản và hai chiều thay thế trong ghi chú bảng nháp.
