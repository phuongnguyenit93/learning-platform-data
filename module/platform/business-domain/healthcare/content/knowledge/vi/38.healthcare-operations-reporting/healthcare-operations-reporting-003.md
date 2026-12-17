# Công suất phòng, thiết bị và mức sử dụng chỗ đã mở

> **Trọng tâm:** Tỷ lệ chỉ có nghĩa khi tử số và mẫu số đếm cùng một loại ô, trong cùng tập thẻ và cùng phiên bản dữ liệu. **Nguyên tắc cốt lõi:** “Chỗ đã mở” là tập ô được công bố trong bộ bài tập, không phải số ô còn trống sau khi đã gắn lịch.

## Mục tiêu học tập

- Phân biệt tổng ô của lưới minh họa, ô đã mở, ô đã gắn lịch và ô có cờ sử dụng giả lập.
- Chọn đúng mẫu số, khử đếm trùng theo mã ô mà không tự ý xóa dữ liệu nguồn.
- Tính tỷ lệ cho từng thẻ, từng nhóm và toàn tập mà không lấy trung bình sai.
- Giải thích vì sao thay đổi tập ô hoặc sửa phiên bản có thể làm tỷ lệ thay đổi dù tử số không đổi.
- Phân loại và ghi nhãn báo cáo có mẫu số bằng không, sự kiện lặp và liên kết sai phạm vi.

## 1. Phạm vi và cách đọc tên bài

Trong chương **Báo cáo vận hành** của BUSINESS_DOMAIN_HEALTHCARE, bài này giải thích cách kiểm tra phép tính mức sử dụng trên một bộ dữ liệu học tập. Hai từ “phòng” và “thiết bị” trong tên bài chỉ là **nhãn phân nhóm của các thẻ tài nguyên giả lập, không mô tả bất kỳ tài nguyên thật nào**. Các thẻ không có địa điểm, cấu hình, đặc tính vật lý, yêu cầu nhân sự hay quan hệ với dịch vụ chăm sóc. Mỗi “chỗ” chỉ là một ô có mã trong bảng bài tập, không phải một chỗ phục vụ người bệnh ngoài đời.

Bài học không xác định năng lực phục vụ thực tế, không đưa ra ngưỡng tốt/xấu, không đề xuất thay đổi phòng, thiết bị, lịch nhân sự, cách tiếp nhận hay điều kiện chăm sóc. Không dùng các con số bên dưới làm chỉ số lâm sàng hoặc bằng chứng về hiệu năng an toàn của một cơ sở. Nội dung cũng không xử lý thanh toán, dữ liệu riêng tư, chẩn đoán hay điều trị.

## 2. Phân biệt đối tượng trước khi đếm

Một bộ dữ liệu nghiệp vụ y tế có thể chứa nhiều đối tượng khác nhau. Chúng không được coi là các đơn vị đếm thay thế nhau:

| Đối tượng | Ý nghĩa phân biệt trong mô hình học tập | Không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Một định danh hồ sơ giả lập; bài này chỉ dùng mã vô nghĩa nếu cần kiểm tra liên kết | Một mã hồ sơ không đồng nghĩa một lịch hẹn hay một ô |
| Lịch hẹn | Bản ghi dự kiến, có mã riêng và liên kết đến ô minh họa | Số bản ghi lịch không mặc nhiên bằng số ô được gắn lịch |
| Lượt khám | Một đối tượng nghiệp vụ khác lịch hẹn, không phải đơn vị đo của bài này | Không suy số lượt khám từ số ô hoặc số lịch |
| Chỉ định dịch vụ | Một đối tượng yêu cầu dịch vụ riêng biệt, không được đưa vào tử số của bài này | Nhiều chỉ định không tạo thêm ô |
| Kết quả | Một đối tượng có thể có phiên bản riêng, không chứa trong bảng ô | Sửa phiên bản kết quả không phải thêm một lần sử dụng ô |
| Thẻ tài nguyên giả lập | Một mã thẻ bất định như R-A; chỉ có nhóm nhãn P hoặc T | Không biểu diễn khả năng phục vụ hay cách vận hành tài nguyên thật |
| Ô giả lập | Một phần tử duy nhất của lưới học tập, khóa bằng mã thẻ và mã ô | Không suy ra số người, số lượt, thời lượng hoặc khối lượng chăm sóc |

Trong bài, nhãn **P** chỉ gợi lại nhóm tên “phòng”, nhãn **T** chỉ gợi lại nhóm tên “thiết bị”. Mọi phép cộng đều diễn ra trên thẻ và ô giả lập, không dựa vào tính chất của hai nhãn đó.

Nếu cần đọc quan hệ giữa các bảng, hãy bắt đầu từ khóa ô. Không nối lịch, chỉ định và kết quả thành một bảng rồi đếm số dòng: một quan hệ một-nhiều có thể nhân số dòng nhưng không làm phát sinh ô mới. Cách kiểm tra ở đây là tạo tập khóa ô riêng cho từng tử số, rồi mới đối chiếu với tập ô đã mở.

## 3. Hợp đồng đo lường của bộ bài tập

### 3.1. Bốn tập dữ liệu phải được đặt tên riêng

Với một lần chụp dữ liệu, gọi:

- **G**: toàn bộ ô có trong lưới minh họa được chọn.
- **O**: tập ô được đánh dấu **đã mở** trong lần chụp đó.
- **B**: tập ô đã mở có ít nhất một liên kết lịch giả lập còn hiệu lực theo quy ước của đề.
- **U**: tập ô đã mở có cờ **đã dùng giả lập**. Đây chỉ là cờ dữ liệu của bài tập, không chứng thực một hoạt động vật lý hoặc hoạt động chăm sóc đã xảy ra.

Bài này quy định `U ⊆ B ⊆ O ⊆ G`. Đây là ràng buộc để kiểm tra bộ bài tập, **không phải tuyên bố mọi hệ thống y tế phải có cùng quy trình**. Bản ghi vi phạm được ghi thành ngoại lệ dữ liệu; không được tự thêm lịch hoặc tự mở ô để làm cho tỷ lệ trông hợp lệ.

Một ô đã mở và đã gắn lịch vẫn thuộc O. Một ô đã mở nhưng chưa có lịch cũng thuộc O. Vì vậy:

```text
Ô đã mở ≠ ô đang chưa có lịch
Ô đã mở = ô có lịch + ô chưa có lịch
```

Đẳng thức trên dùng số lượng phần tử duy nhất của các tập. Nó không dùng số dòng sự kiện hay số dòng lịch.

### 3.2. Hai tỷ lệ không được trộn tên

| Tên chỉ số trong bài | Tử số | Mẫu số | Ý nghĩa giới hạn |
|---|---|---|---|
| Tỷ lệ ô đã gắn lịch | Số ô trong B | Số ô trong O | Mức bao phủ liên kết lịch trên tập ô đã mở của bảng giả lập |
| Tỷ lệ ô có cờ đã dùng giả lập | Số ô trong U | Số ô trong O | Mức bao phủ cờ dữ liệu trên cùng tập ô đã mở |
| Tỷ lệ ô đã mở của lưới | Số ô trong O | Số ô trong G | Mô tả tập ô được đưa vào mẫu số, không phải mức sử dụng |

Công thức khi `|O| > 0`:

```text
Tỷ lệ ô đã gắn lịch = |B| / |O| × 100%
Tỷ lệ ô có cờ đã dùng giả lập = |U| / |O| × 100%
```

Cụm từ “mức sử dụng” đứng riêng dễ gây hiểu nhầm. Mỗi biểu đồ hoặc bảng phải ghi rõ đang dùng tỷ lệ nào. Không thay tử số B bằng U mà vẫn giữ nguyên tên cột.

### 3.3. Đơn vị và khóa duy nhất

Mọi ô trong ví dụ có trọng số bằng một. Không quy đổi sang phút, giờ, lượt khám hoặc số dịch vụ. Khóa ô trong một lần chụp là:

```text
(snapshot_id, card_id, slot_id)
```

Nếu hai thẻ cùng có mã `S01`, chúng vẫn là hai ô khác nhau. Nếu cùng một ô xuất hiện hai lần do sự kiện lặp, nó vẫn chỉ là một phần tử của tập O. Không cộng hai lần chụp của cùng một lưới rồi gọi đó là tổng mức sử dụng, vì một ô có thể xuất hiện ở cả hai phiên bản.

Nhóm P và T chỉ được tổng hợp chung trong bài vì đề đã quy định cùng đơn vị ô và cùng trọng số. Khi dữ liệu không có quy ước tương đương, phép cộng các đơn vị khác nhau không được định nghĩa. Bài này không đưa ra cách quy đổi giữa các tài nguyên thật.

## 4. Dữ liệu tối thiểu để báo cáo có thể đối chiếu

Tách bảng trạng thái ô khỏi bảng liên kết lịch giúp nhìn thấy cả mẫu số lẫn các dòng có thể gây đếm trùng.

### 4.1. Bảng ô trong một lần chụp

| Trường | Nội dung học tập |
|---|---|
| `snapshot_id` | Mã lần chụp bất biến, ví dụ SNAP-01 |
| `card_id` | Mã thẻ không mang thông tin thực tế |
| `group_label` | P hoặc T, chỉ để phân nhóm |
| `slot_id` | Mã ô cục bộ của thẻ |
| `is_open` | Có thuộc tập O hay không |
| `has_used_flag` | Có cờ đã dùng giả lập hay không |
| `source_revision` | Phiên bản nguồn để tái hiện phép tính |

Mọi ô trong G đều có bản ghi. Ô không mở vẫn tồn tại trong G nhưng không nằm trong O. Không dùng sự vắng mặt của dòng để đồng thời biểu đạt cả “không mở” và “thiếu dữ liệu”. Nếu bộ đầu vào thiếu một ô mà lưới đã khai báo, báo cáo nêu rõ thiếu đầu vào, không lấp bằng giá trị giả định.

### 4.2. Bảng liên kết lịch giả lập

| Trường | Nội dung học tập |
|---|---|
| `booking_link_id` | Mã bản ghi liên kết riêng biệt |
| `snapshot_id`, `card_id`, `slot_id` | Khóa ô mà bản ghi tham chiếu |
| `booking_id` | Mã lịch hẹn giả lập, không chứa tên hay thông tin liên hệ |
| `link_state` | ACTIVE hoặc CANCELLED theo từ điển của đề |
| `event_id` | Mã sự kiện để phát hiện đầu vào bị gửi lặp |
| `source_revision` | Phiên bản nguồn của liên kết |

Quy ước đếm của bài: chỉ liên kết `ACTIVE` đến ô thuộc O mới đóng góp vào B. Một liên kết `CANCELLED` vẫn được giữ để đối chiếu lịch sử nhưng không đóng góp vào B ở lần chụp hiện tại. Việc này chỉ thay tập dữ liệu đo, không hướng dẫn hủy lịch hoặc xử lý nghiệp vụ ngoài đời.

### 4.3. Dòng mô tả báo cáo

Một bảng tỷ lệ nên đi kèm các thông tin đủ để người khác tính lại:

```text
Bộ dữ liệu: SIM-UTIL-01, hoàn toàn giả lập
Lần chụp: SNAP-01; phiên bản nguồn: REV-01
Tập thẻ: R-A, R-B, R-C
Đơn vị: ô giả lập có trọng số bằng một
Mẫu số: ô có is_open = true trong lần chụp được chọn
Tử số 1: ô có ít nhất một liên kết ACTIVE hợp lệ
Tử số 2: ô có has_used_flag = true theo quy ước bài tập
Quy tắc hiển thị: làm tròn tỷ lệ đến hai chữ số thập phân
Ngoại lệ dữ liệu: ghi riêng, không thay đổi âm thầm dữ liệu nguồn
```

## 5. Sản phẩm mẫu: mười ô đã mở trong lưới mười hai ô

### 5.1. Bảng đầu vào đã chuẩn hóa

Bộ SIM-UTIL-01 gồm ba thẻ R-A, R-B, R-C. Mỗi thẻ có đúng bốn ô `S01` đến `S04`. Không gán giờ, địa điểm, công năng hay nhân sự cho bất kỳ ô nào. Dấu “Có” dưới đây là một thuộc tính của dữ liệu giả lập.

| Thẻ | Nhóm | Ô | Đã mở | Có liên kết ACTIVE | Có cờ đã dùng giả lập |
|---|---|---|---|---|---|
| R-A | P | S01 | Có | Có | Có |
| R-A | P | S02 | Có | Có | Có |
| R-A | P | S03 | Có | Có | Không |
| R-A | P | S04 | Có | Không | Không |
| R-B | P | S01 | Có | Có | Có |
| R-B | P | S02 | Có | Có | Có |
| R-B | P | S03 | Có | Có | Có |
| R-B | P | S04 | Có | Có | Không |
| R-C | T | S01 | Có | Có | Có |
| R-C | T | S02 | Có | Không | Không |
| R-C | T | S03 | Không | Không | Không |
| R-C | T | S04 | Không | Không | Không |

Đây là bảng đã gom theo khóa ô. Bảng liên kết lịch thô có thể có nhiều dòng cho một ô; trường “Có liên kết ACTIVE” chỉ biểu thị có hay không, không phải số lượng các dòng đó.

### 5.2. Tính theo từng thẻ

| Thẻ | Số ô của G | Đã mở O | Gắn lịch B | Có cờ U | B/O | U/O |
|---|---:|---:|---:|---:|---:|---:|
| R-A | 4 | 4 | 3 | 2 | 75,00% | 50,00% |
| R-B | 4 | 4 | 4 | 3 | 100,00% | 75,00% |
| R-C | 4 | 2 | 1 | 1 | 50,00% | 50,00% |
| Toàn tập | 12 | 10 | 8 | 6 | 80,00% | 60,00% |

Phép tính toàn tập:

```text
|G| = 4 + 4 + 4 = 12 ô
|O| = 4 + 4 + 2 = 10 ô
|B| = 3 + 4 + 1 = 8 ô
|U| = 2 + 3 + 1 = 6 ô

Tỷ lệ ô đã gắn lịch = 8 / 10 × 100% = 80,00%
Tỷ lệ ô có cờ đã dùng giả lập = 6 / 10 × 100% = 60,00%
Tỷ lệ ô đã mở của lưới = 10 / 12 × 100% ≈ 83,33%
```

Hai ô không mở của R-C không nằm trong mẫu số của B/O hoặc U/O. Nếu chia 6 cho 12, kết quả 50,00% là tỷ lệ trên toàn lưới G, không phải chỉ số U/O đã định nghĩa. Không thể đổi mẫu số rồi vẫn giữ nguyên nhãn.

Có thể đối chiếu O theo ba phần không chồng lấn:

| Phần của O | Các ô | Số ô |
|---|---|---:|
| Đã gắn lịch, có cờ đã dùng | R-A/S01, R-A/S02; R-B/S01, S02, S03; R-C/S01 | 6 |
| Đã gắn lịch, chưa có cờ đã dùng | R-A/S03; R-B/S04 | 2 |
| Chưa gắn lịch, chưa có cờ đã dùng | R-A/S04; R-C/S02 | 2 |
| Tổng | Ba tập rời nhau | 10 |

Bài tập chỉ cho phép kết luận có sáu ô mang cờ, hai ô có lịch nhưng chưa mang cờ và hai ô chưa có liên kết lịch. Không gọi hai nhóm sau là bằng chứng lãng phí, chậm trễ hay chất lượng phục vụ kém.

### 5.3. Tính theo nhóm đúng trọng số

Nhóm P có O = 8, B = 7, U = 5. Nhóm T có O = 2, B = 1, U = 1.

| Nhóm nhãn | B/O | U/O |
|---|---:|---:|
| P | 7/8 = 87,50% | 5/8 = 62,50% |
| T | 1/2 = 50,00% | 1/2 = 50,00% |
| Toàn tập | 8/10 = 80,00% | 6/10 = 60,00% |

Không lấy trung bình đơn giản `50,00%`, `75,00%`, `50,00%` của ba thẻ để tính U/O toàn tập. Trung bình đó khoảng 58,33%, khác 60,00%, vì R-C chỉ đóng góp hai ô mở, còn mỗi thẻ kia đóng góp bốn ô mở. Cách trực tiếp, dễ đối chiếu nhất là cộng các tử số và cộng các mẫu số chưa làm tròn, rồi chia một lần.

### 5.4. Bản báo cáo hoàn chỉnh và quy tắc chấp nhận

Từ bảng đầu vào 5.1, người đối chiếu chọn duy nhất SNAP-01/REV-01, tạo các tập khóa ô, tính theo thẻ ở 5.2 rồi tổng hợp theo nhóm ở 5.3. Sản phẩm cuối là bản REPORT-SIM-01 sau đây; các bảng chi tiết 5.1–5.3 là phần đối chiếu đi kèm, không phải các phiên bản cộng dồn.

| Thành phần của REPORT-SIM-01 | Nội dung đã điền |
|---|---|
| Nguồn và phạm vi | SIM-UTIL-01; SNAP-01; REV-01; thẻ R-A, R-B, R-C |
| Đơn vị và khóa | Ô giả lập đồng trọng số; khóa gồm snapshot, thẻ, ô |
| Quy ước đo | O theo thuộc tính đã mở; B theo ô có ACTIVE; U theo cờ đã dùng giả lập |
| Nhóm P | G = 8; O = 8; B = 7; U = 5; B/O = 87,50%; U/O = 62,50% |
| Nhóm T | G = 4; O = 2; B = 1; U = 1; B/O = 50,00%; U/O = 50,00% |
| Toàn tập | G = 12; O = 10; B = 8; U = 6; B/O = 80,00%; U/O = 60,00%; O/G ≈ 83,33% |
| Đối chiếu O | 6 ô có lịch và có cờ + 2 ô có lịch chưa có cờ + 2 ô chưa có lịch = 10 ô |
| Ngoại lệ của bảng chuẩn hóa | Không có vi phạm quan hệ tập hợp trong đầu vào 5.1; không kết luận về số dòng trùng của bảng thô chưa được cung cấp |
| Hiển thị và diễn giải | Giữ số đếm nguyên, tỷ lệ làm tròn hai chữ số; chỉ mô tả dữ liệu lớp học, không xếp hạng hoặc đề xuất vận hành thật |

**Bốn điểm phân tích thiết kế:**

1. **Khóa có ba thành phần:** S01 trên R-A và S01 trên R-B là hai ô khác nhau. Giữ snapshot trong khóa để không nhập nhầm bản gốc với bản đính chính.
2. **Giữ số đếm cạnh tỷ lệ:** người đọc tính lại được 6/10 thay vì chỉ thấy 60,00%; các nhóm có mẫu số khác nhau vẫn được cộng đúng trọng số.
3. **Tách số đo khỏi ngoại lệ:** lấy khóa ô duy nhất bảo vệ phép đếm, còn danh sách nhiều liên kết bảo vệ khả năng giải thích nguồn. Hai việc không thay thế nhau.
4. **Tách phiên bản khỏi kết luận:** một tỷ lệ tăng do sửa mẫu số chỉ được mô tả là thay đổi dữ kiện. Quy tắc này ngăn bản đính chính bị hiểu nhầm thành thay đổi hoạt động.

Các tiêu chí chấp nhận dưới đây chỉ kiểm tra bản báo cáo bài tập, không đặt điều kiện tiếp nhận, phục vụ hoặc chăm sóc:

| Mã | Given: dữ kiện | When: thao tác đọc bảng | Then: đầu ra mong đợi |
|---|---|---|---|
| AC-01 | Đầu vào 5.1 đầy đủ | Tổng hợp REPORT-SIM-01 | G/O/B/U = 12/10/8/6; tỷ lệ đúng như bảng trên |
| AC-02 | Nhánh độc lập 6.1 có chín dòng ACTIVE | Đếm theo khóa ô | B vẫn 8, B/O = 80,00%; ghi một ô có nhiều liên kết, không ghi nguồn hết trùng |
| AC-03 | Nhánh độc lập 6.2 bỏ đóng góp ACTIVE của R-A/S03 | Tính lại trên O không đổi | O/B/U = 10/7/6; B/O = 70,00%, U/O = 60,00%; vẫn giữ dòng lịch sử |
| AC-04 | Nhánh độc lập 6.3 đính chính R-C/S02 | Xuất SNAP-02 riêng | O/B/U = 9/8/6; B/O ≈ 88,89%, U/O ≈ 66,67%; giữ SNAP-01 và lý do đính chính |
| AC-05 | Bộ riêng ở 6.5 có O = B = U = 0 | Đọc cột tỷ lệ | Cả hai cột ghi “Không áp dụng: mẫu số bằng 0”, không ghi 0,00% |
| AC-06 | Có ACTIVE ngoài O hoặc cờ trong O nhưng ngoài B | Đối chiếu quan hệ tập hợp | Nêu mã ô, loại ngoại lệ, số đếm quan sát được và quy ước; không ghi bộ dữ liệu thỏa U ⊆ B ⊆ O |

**Nhánh ngoại lệ đầu-cuối:** nếu áp dụng riêng dữ kiện AC-02, đầu vào thô có chín dòng ACTIVE; báo cáo vẫn có tám ô trong B, mười ô trong O và tỷ lệ 80,00%. Phần ngoại lệ thêm mã R-A/S02 và ghi “nhiều liên kết ACTIVE”. Người đối chiếu chỉ hoàn thành phép mô tả dữ liệu, không tự chọn lịch, xóa liên kết hoặc quyết định thay đổi bất kỳ tài nguyên nào.

## 6. Các nhánh thay đổi độc lập

Mỗi nhánh sau bắt đầu lại từ SNAP-01 trong mục 5. **Không cộng dồn các nhánh với nhau.** Việc thay đổi chỉ diễn ra trên bộ bảng học tập.

### 6.1. Một ô có hai liên kết lịch ACTIVE

Giả sử dữ liệu thô có hai bản ghi ACTIVE cùng trỏ tới R-A/S02. Bảy ô đã gắn lịch còn lại có mỗi ô một liên kết. Tổng số dòng ACTIVE là chín, nhưng số khóa ô duy nhất trong B vẫn là tám.

```text
Đếm dòng ACTIVE: 9 dòng
Đếm ô có ACTIVE: 8 ô
Mẫu số O: 10 ô
Chỉ số đã định nghĩa B/O: 8/10 = 80,00%
Chỉ số sai do đếm dòng: 9/10 = 90,00%
```

Báo cáo giữ dấu hiệu “R-A/S02 có nhiều liên kết ACTIVE” để đối chiếu nguồn. Phép lấy tập duy nhất chỉ bảo vệ đơn vị đo, **không giải quyết hoặc hợp thức hóa đặt trùng**. Không tự chọn lịch thắng, xóa lịch còn lại hay tạo thêm ô. Bản báo cáo có thể trình bày phép tính kèm ngoại lệ, nhưng không được ghi “không có trùng” chỉ vì kết quả đã được khử trùng.

Nếu cùng `event_id` bị nạp hai lần, đó là sự kiện lặp chứ chưa đủ bằng chứng có hai lịch khác nhau. Cần phân biệt khóa sự kiện, khóa liên kết lịch và khóa ô trước khi ghi nhận loại ngoại lệ.

### 6.2. Một liên kết đổi sang CANCELLED

Trong một bản giả lập riêng, liên kết của R-A/S03 đổi từ ACTIVE sang CANCELLED. Ô này không có cờ đã dùng trong SNAP-01. Không có ô nào khác thay đổi.

- O vẫn là 10: ô R-A/S03 vẫn được đánh dấu đã mở.
- B giảm từ 8 xuống 7: ô này không còn liên kết ACTIVE.
- U vẫn là 6.
- B/O thành 70,00%; U/O vẫn 60,00%.

Dòng CANCELLED còn trong lịch sử không được đếm như một liên kết ACTIVE hiện tại. Không được giảm O chỉ vì lịch không còn đóng góp vào B. Nhánh này không có dữ liệu thanh toán và không suy ra bất kỳ nghĩa vụ tài chính nào.

### 6.3. Sửa nhầm thuộc tính đã mở ở một phiên bản khác

Giả sử bản đính chính SNAP-02 cho biết R-C/S02 không thuộc tập ô đã mở của bộ bài tập. Ô này vốn không có lịch và không có cờ đã dùng. SNAP-02 là bản sửa được gắn lý do và liên kết về SNAP-01, không phải sửa âm thầm nội dung của SNAP-01.

| Phiên bản | O | B | U | B/O | U/O |
|---|---:|---:|---:|---:|---:|
| SNAP-01 | 10 | 8 | 6 | 80,00% | 60,00% |
| SNAP-02, đính chính một ô | 9 | 8 | 6 | 88,89% | 66,67% |

Các tỷ lệ tăng chỉ do mẫu số giảm. Không có thêm ô nào được gắn lịch hoặc thêm cờ sử dụng. Vì thế, không mô tả chênh lệch này là cải thiện hoạt động thực tế. Khi so sánh hai báo cáo, trước hết chỉ ra thay đổi phạm vi và phiên bản.

Nếu ô bị sửa thành không mở lại đang có liên kết ACTIVE hoặc cờ đã dùng, bộ dữ liệu vi phạm quan hệ tập hợp đã quy định. Ghi rõ các bản ghi ngoại lệ và phiên bản liên quan; không tự xóa cờ hoặc sửa thuộc tính để ép số liệu khớp.

### 6.4. Sự kiện mở ô được gửi lặp

R-C/S02 nhận hai dòng sự kiện cùng thông báo mở, trong khi trạng thái cuối của ô vẫn là đã mở. O vẫn bằng 10, không thành 11. Mẫu số đếm trạng thái của ô duy nhất, không đếm số thông báo “mở”. Bản sao sự kiện có thể được nêu trong phần đối chiếu đầu vào nhưng không tạo thêm phần tử của O.

### 6.5. Không có ô đã mở

Một tập thẻ học tập khác có O = 0. Theo quy ước hợp lệ, B = U = 0. Cả B/O và U/O đều hiển thị **Không áp dụng: mẫu số bằng 0**, không phải 0,00% và cũng không phải 100,00%.

- “0,00%” dùng khi mẫu số dương nhưng tử số bằng không.
- “Không áp dụng” dùng khi phép chia không được xác định vì mẫu số bằng không.
- “Thiếu đầu vào” dùng khi chưa biết đủ O để tính, không đồng nghĩa O bằng không.

Ba trường hợp phải có nhãn phân biệt; dùng chung dấu gạch ngang sẽ che mất lý do.

## 7. Luồng tính toán có thể kiểm tra lại

Luồng sau chỉ là xử lý bảng bài tập, không điều phối người bệnh hoặc tài nguyên thật.

```mermaid
flowchart TD
    A["Chọn một snapshot và tập thẻ"] --> B["Đọc lưới G cùng phiên bản nguồn"]
    B --> C["Tạo tập O từ khóa ô đã mở"]
    C --> D["Gom ACTIVE thành khóa ô duy nhất"]
    D --> E["Đối chiếu với O để tạo B"]
    E --> F["Tạo U từ cờ trong O và đối chiếu B"]
    F --> X["Ghi riêng ngoại lệ, không sửa nguồn"]
    F --> H["Đếm từng thẻ và cộng số đếm theo nhóm"]
    H --> I{"Mẫu số O dương?"}
    I -->|Có| J["Chia và làm tròn khi hiển thị"]
    I -->|Không| K["Ghi không áp dụng vì O bằng 0"]
    J --> L["Xuất số đếm, tỷ lệ và quy ước"]
    K --> L
    X --> L
```

Sơ đồ giả định lưới đầu vào đã đầy đủ để biết O. Nếu thiếu ô so với lưới khai báo, hiển thị “Thiếu đầu vào” thay cho việc tự suy O bằng 0. Mũi tên từ nhánh ngoại lệ chỉ đưa thông tin vào bản báo cáo; không làm thay đổi tập ô nguồn.

Mã giả mô tả tập hợp, không phải chương trình kết nối hệ thống thực:

```text
G := unique(slot_key của lưới trong snapshot được chọn)
O := unique(slot_key trong G có is_open = true)
active_keys := unique(slot_key của liên kết ACTIVE trong snapshot)
used_keys := unique(slot_key có has_used_flag = true trong snapshot)

outside_open_bookings := active_keys trừ O
outside_open_used := used_keys trừ O
used_without_booking := (used_keys giao O) trừ active_keys

B := active_keys giao O
U := used_keys giao O

n_open := count(O)
n_booked := count(B)
n_used := count(U)

Nếu có ngoại lệ quan hệ tập hợp:
    Ghi riêng mã ô và loại ngoại lệ; không sửa nguồn tự động
Nếu n_open = 0:
    Hiển thị tỷ lệ là Không áp dụng
Ngược lại:
    Hiển thị n_booked / n_open và n_used / n_open
```

Trong mã giả, U là tập ô có cờ trong O để việc đối chiếu không làm mất dữ liệu bất thường. Khi `used_without_booking` không rỗng, phải ghi rõ bộ đầu vào không đáp ứng điều kiện `U ⊆ B` của đề. Không lấy `U giao B` rồi bỏ qua phần còn lại để che ngoại lệ.

Các liên kết ngoài O không được âm thầm đưa vào tử số của chỉ số đã định nghĩa. Chúng phải xuất hiện trong phần ngoại lệ với số lượng riêng. Việc tách ngoại lệ không phải chứng nhận dữ liệu nguồn đúng hoặc cho phép báo cáo che mất lỗi đầu vào.

## 8. Đọc báo cáo, quyền truy cập và dấu vết thay đổi

### 8.1. Chỉ diễn giải điều bộ dữ liệu thực sự chứng minh

Một dòng “6/10 = 60,00%” chỉ nói sáu trong mười ô mở có cờ đã dùng giả lập. Nó không trả lời:

- Có bao nhiêu người bệnh, lượt khám, chỉ định hay kết quả.
- Chất lượng, độ an toàn hoặc kết quả chăm sóc là gì.
- Cần bổ sung, giảm bớt hoặc sắp xếp tài nguyên như thế nào.
- Có nghĩa vụ chi trả nào hay không.

Trong phạm vi bài học, hai tỷ lệ 80,00% và 60,00% là hai cách mô tả cùng một tập ô bằng hai tử số khác nhau. Khoảng cách giữa chúng không tự giải thích nguyên nhân và không được gắn nhãn thành vấn đề vận hành thật.

### 8.2. Quyền trong môi trường lớp học

| Vai trò giả lập | Quyền cần cho bài tập | Giới hạn |
|---|---|---|
| Người xem | Xem các bảng tổng hợp, công thức và quy ước | Không sửa ô hoặc liên kết |
| Người đối chiếu | Đọc các mã thẻ, ô, liên kết giả lập và danh sách ngoại lệ | Không cần danh tính hoặc nội dung hồ sơ người bệnh |
| Người quản lý bộ bài tập | Tạo phiên bản đính chính có lý do, giữ bản trước để so sánh | Không ghi đè lịch sử báo cáo đã chốt của bài tập |

Mọi mã trong bài đều được tạo cho lớp học; không lấy bản sao hồ sơ thật rồi coi việc đổi tên là đủ để đưa vào bài. Báo cáo tổng hợp này không cần tên, số giấy tờ, số điện thoại, nội dung kết quả hay dữ liệu thanh toán.

Nếu một bài tập khác đổi ánh xạ giữa hai mã hồ sơ giả lập, báo cáo ô không tự đếm thêm hoặc bớt ô chỉ vì số mã hồ sơ đổi. Nếu một bài tập khác sửa phiên bản kết quả, các phiên bản kết quả cũng không trở thành đơn vị U. Hai lưu ý này bảo vệ ranh giới giữa các đối tượng, không hướng dẫn gộp hồ sơ hoặc điều chỉnh kết quả ngoài đời.

### 8.3. Lưu vết ở mức báo cáo

Một bản đính chính cần nêu: báo cáo gốc nào, phiên bản nguồn nào, trường nào trong bộ giả lập thay đổi, lý do sửa và ảnh hưởng tới O/B/U. Ví dụ: “SNAP-02 đính chính thuộc tính mở của R-C/S02; O: 10 → 9; B và U không đổi”.

Không sửa một tỷ lệ đã xuất mà không giữ số đếm gốc. Cùng với tỷ lệ hiển thị, các số nguyên O, B, U giúp người học phân biệt lỗi làm tròn với thay đổi dữ kiện.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc hậu quả trong bài tập | Cách sửa cụ thể |
|---|---|---|
| Dùng tổng lưới G thay cho O | Trả lời câu hỏi khác nhưng giữ tên chỉ số cũ | Sai: ghi U/O = 6/12. Đúng: hiện cả G = 12 và O = 10, ghi U/O = 6/10 = 60,00% |
| Trừ ô có lịch khỏi mẫu số đã mở | Mẫu số thành số ô chưa có lịch, không còn là O | Sai: lấy O − B = 2 làm mẫu số. Đúng: giữ O = 10 độc lập với liên kết lịch |
| Đếm số dòng lịch thay số ô | Tử số tăng khi có liên kết trùng | Sai ở 6.1: 9/10. Đúng: gom khóa ô được 8/10 và vẫn ghi một ô nhiều liên kết |
| Chỉ dùng `slot_id` để khử trùng | S01 của ba thẻ bị nhập thành một | Sai: xem mọi S01 là một ô. Đúng: dùng đủ snapshot, thẻ và ô; R-A/S01 khác R-B/S01 |
| Lấy trung bình các tỷ lệ thẻ | Sai khi số ô mở của các thẻ khác nhau | Sai: trung bình U/O ba thẻ ≈ 58,33%. Đúng: cộng tử số 6 và mẫu số 10 rồi chia được 60,00% |
| Làm tròn từng phần rồi mới cộng | Tạo sai khác do hiển thị | Sai: lấy các tỷ lệ hiển thị làm đầu vào tổng hợp. Đúng: giữ số đếm nguyên từng thẻ và chỉ làm tròn tỷ lệ cuối |
| Trộn các lần chụp | Cùng một ô bị tính nhiều phiên bản | Chọn một snapshot cho mỗi bảng và nêu bản so sánh riêng |
| Biến dữ liệu thiếu thành “không mở” | Thu hẹp mẫu số mà không có căn cứ | Hiện “thiếu đầu vào”, không tự điền |
| Xóa liên kết bất thường để số đẹp | Mất khả năng giải thích ngoại lệ | Giữ đầu vào và danh sách ngoại lệ tách biệt |
| Gọi tỷ lệ cao hơn là tốt hơn | Vượt quá điều phép tính chứng minh | Mô tả tử số, mẫu số và phiên bản, không chấm hiệu năng thực |

## Bài thực hành

Mỗi bài dưới đây là một bộ dữ kiện độc lập. Không cộng các bài với nhau hoặc cộng tiếp vào SIM-UTIL-01. Tất cả vẫn chỉ dùng ô và thẻ vô nghĩa trong lớp học.

### Bài 1. Tính tỷ lệ và tổng hợp đúng trọng số

Bộ SIM-UTIL-02 có hai thẻ không mang thông tin vật lý:

| Thẻ | Ô trong lưới G | Ô đã mở O | Ô có ACTIVE duy nhất B | Ô có cờ U |
|---|---:|---:|---:|---:|
| R-X | 5 | 5 | 4 | 3 |
| R-Y | 5 | 3 | 2 | 1 |

Dữ liệu thô có ba liên kết ACTIVE cùng trỏ đến một ô đã gắn lịch của R-X; mỗi ô đã gắn lịch còn lại có đúng một liên kết ACTIVE. Không có liên kết ngoài O. Các cờ U đều thuộc B.

Hãy tự làm trước khi xem phần đối chiếu:

1. Tính B/O và U/O cho từng thẻ và cho toàn tập.
2. Có bao nhiêu dòng liên kết ACTIVE trong dữ liệu thô? Vì sao con số này không phải tử số B?
3. Chứng minh lấy trung bình hai tỷ lệ U/O của từng thẻ không cho U/O toàn tập.
4. Trong một bản sửa độc lập, một ô chưa gắn lịch của R-Y được xác nhận là không mở. Tính lại hai tỷ lệ toàn tập và mô tả đúng nguyên nhân thay đổi.
5. Một tập thẻ khác chỉ có ba ô trong G và không có ô nào mở. Hãy ghi giá trị hiển thị thích hợp cho U/O.

### Bài 2. Phân biệt thay đổi liên kết với thay đổi mẫu số

Bộ SIM-UTIL-03 chỉ có thẻ R-Z với G = 6, O = 4, B = 3, U = 2; dữ liệu đủ và hợp lệ theo quan hệ tập hợp của đề. Một trong ba ô thuộc B chưa có cờ U. Trong bản đính chính của bài tập, liên kết ACTIVE duy nhất của ô đó chuyển sang CANCELLED; thuộc tính đã mở và mọi cờ U đều giữ nguyên.

**Đầu ra:** viết bảng trước/sau gồm O, B, U, B/O và U/O; nêu dòng ghi chú phiên bản. Giải thích vì sao không được trừ một ô khỏi O và vì sao không có kết luận tài chính nào từ đầu vào này.

### Bài 3. Đối chiếu tập khóa và giữ ngoại lệ

Bộ SIM-UTIL-04 có một snapshot và một thẻ R-Q; cả lưới gồm S01–S05, trong đó O = {S01, S02, S03}. Các khóa ô có liên kết ACTIVE là {S01, S02, S04}; các khóa ô có cờ đã dùng là {S01, S03}. Mỗi mã là một ô của R-Q trong cùng snapshot; không có dòng lặp hay dữ liệu thiếu.

**Đầu ra:** liệt kê B, U, ACTIVE ngoài O, cờ ngoài O và cờ trong O nhưng ngoài B; tính hai tỷ lệ trên O kèm cảnh báo thích hợp. Nêu liệu bộ đầu vào có thỏa U ⊆ B ⊆ O không. Không xóa, thêm hoặc đổi thuộc tính ô để ép quan hệ đúng.

### Bài 4. Thiết kế bảng báo cáo phân biệt không áp dụng và thiếu đầu vào

Bộ SIM-UTIL-05 dùng thẻ R-N với lưới G khai báo có bốn ô. Ba snapshot độc lập được dùng để kiểm tra cách hiển thị, không phải chuỗi thay đổi cần cộng dồn:

| Snapshot | Độ đầy đủ | O | B | U |
|---|---|---:|---:|---:|
| TEST-A | Đủ bốn ô và hợp lệ | 2 | 1 | 1 |
| TEST-B | Đủ bốn ô và hợp lệ | 0 | 0 | 0 |
| TEST-C | Chỉ có ba trong bốn ô khai báo; ô còn thiếu chưa biết trạng thái | Chưa xác định đầy đủ | Chưa xác định đầy đủ | Chưa xác định đầy đủ |

**Đầu ra:** thiết kế bảng gồm snapshot, đơn vị, số đếm gốc, hai tỷ lệ hoặc lý do không tính và ghi chú độ đầy đủ. Viết ba tiêu chí Given–When–Then kiểm tra ba dòng. Chỉ định người xem và người đối chiếu được đọc gì theo mô hình lớp học ở mục 8; không bổ sung dữ liệu thật hoặc đề xuất sắp xếp nguồn lực.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Đối chiếu lần lượt năm yêu cầu:

1. R-X: B/O = 4/5 = 80,00%; U/O = 3/5 = 60,00%. R-Y: B/O = 2/3 ≈ 66,67%; U/O = 1/3 ≈ 33,33%. Toàn tập: O = 8, B = 6, U = 4; B/O = 75,00%; U/O = 50,00%. Các tổng được lấy từ số đếm nguyên, không phải các tỷ lệ đã làm tròn.
2. Có tám dòng ACTIVE: một ô có ba dòng, năm ô còn lại mỗi ô một dòng. B chỉ có sáu khóa ô duy nhất. Có một ô nhiều liên kết; không được mô tả bộ nguồn là không có trùng, vì đơn vị đo là ô chứ không phải dòng.
3. Trung bình hai tỷ lệ U/O là `(3/5 + 1/3) / 2 ≈ 46,67%`, không bằng `4/8 = 50,00%`. Hai mẫu số là 5 và 3, nên mỗi tỷ lệ không có cùng trọng số trong toàn tập.
4. Bản sửa độc lập có O = 7, B = 6, U = 4. B/O ≈ 85,71%; U/O ≈ 57,14%. Tử số không tăng; mẫu số giảm do đính chính thuộc tính một ô, không phải bằng chứng có thêm hoạt động.
5. Với O = 0, U/O hiển thị “Không áp dụng: mẫu số bằng 0”, vì phép chia không được xác định. Không thay bằng 0,00%, vốn chỉ đúng khi O dương và U bằng 0.

**Bài 2.**

| Bản dữ liệu | O | B | U | B/O | U/O |
|---|---:|---:|---:|---:|---:|
| Trước | 4 | 3 | 2 | 75,00% | 50,00% |
| Sau | 4 | 2 | 2 | 50,00% | 50,00% |

Ghi chú phù hợp: “Bản đính chính giữ bản trước; liên kết của một ô chưa có cờ đổi sang CANCELLED; B: 3 → 2; O và U không đổi”. Ô vẫn có thuộc tính đã mở nên còn trong mẫu số. Không có dữ liệu thu tiền hoặc nghĩa vụ chi trả trong đề, vì vậy không suy ra thanh toán hay hoàn trả.

**Bài 3.** B = {S01, S02}; U = {S01, S03}; ACTIVE ngoài O = {S04}; cờ ngoài O = tập rỗng; cờ trong O nhưng ngoài B = {S03}. Với O = 3, B/O = 2/3 ≈ 66,67% và U/O = 2/3 ≈ 66,67%. Hai tỷ lệ bằng nhau không chứng minh B và U là cùng một tập: S02 và S03 khác nhau. Ghi riêng S04 có liên kết ngoài O và S03 có cờ nhưng không có ACTIVE. Bộ đầu vào không thỏa U ⊆ B; phép giao để định nghĩa B không xóa ngoại lệ ACTIVE ngoài O của dữ liệu nguồn. Các tỷ lệ quan sát phải đi kèm cảnh báo này, không trình bày như bộ dữ liệu đã thỏa toàn bộ quy ước.

**Bài 4.** Một bảng đáp ứng yêu cầu:

| Snapshot | Đơn vị | Số đếm G/O/B/U | B/O | U/O | Độ đầy đủ và ghi chú |
|---|---|---|---|---|---|
| TEST-A | Ô giả lập đồng trọng số | 4/2/1/1 | 50,00% | 50,00% | Đủ, hợp lệ theo đề |
| TEST-B | Ô giả lập đồng trọng số | 4/0/0/0 | Không áp dụng: mẫu số bằng 0 | Không áp dụng: mẫu số bằng 0 | Đủ; không phải thiếu dữ liệu |
| TEST-C | Ô giả lập đồng trọng số | G khai báo = 4; O/B/U chưa xác định đầy đủ | Thiếu đầu vào | Thiếu đầu vào | Thiếu một ô khai báo; không suy thuộc tính của ô đó |

- Given TEST-A đủ dữ kiện, When tính hai tỷ lệ, Then cả hai bằng 50,00% và kèm O/B/U = 2/1/1 để tính lại.
- Given TEST-B đủ dữ kiện và O = 0, When đọc cột tỷ lệ, Then thấy lý do mẫu số bằng 0, không thấy 0,00%.
- Given TEST-C thiếu một ô, When đọc báo cáo, Then thấy “Thiếu đầu vào” cùng ghi chú thiếu một trong bốn ô, không thấy phép chia với mẫu số tự điền.

Người xem đọc bảng tổng hợp, công thức và quy ước, không sửa bảng ô. Người đối chiếu đọc thêm mã ô/thẻ, liên kết và ngoại lệ giả lập để giải thích số đếm, không cần danh tính hay hồ sơ thật. Cách tách quyền này đủ cho việc tính lại mà không mở rộng phạm vi bài tập.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một ô đã mở và đã gắn lịch vẫn thuộc mẫu số O?
2. Khóa ô và khóa sự kiện trả lời hai câu hỏi đếm khác nhau như thế nào?
3. Nếu B/O và U/O bằng nhau trong một bộ dữ liệu có ngoại lệ, có thể kết luận B = U không? Vì sao?
4. Điều gì khiến cùng một tử số cho ra hai tỷ lệ khác nhau ở hai bản báo cáo?
5. Vì sao không cộng hoặc lấy trung bình đơn giản các tỷ lệ đã làm tròn để tạo tỷ lệ toàn tập?
6. Một bảng đã khử trùng khóa ô có đủ căn cứ để khẳng định bảng lịch thô không có trùng không?
7. Tại sao phải phân biệt 0,00%, “Không áp dụng” và “Thiếu đầu vào” thay vì dùng chung một dấu gạch ngang?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. O được xác định bằng thuộc tính đã mở, độc lập với việc có liên kết. Loại ô đã gắn lịch khỏi O sẽ biến mẫu số thành tập ô chưa có lịch và đổi nghĩa chỉ số.
2. Khóa ô xác định phần tử để đếm O/B/U; khóa sự kiện nhận diện một thông báo đầu vào. Nhiều thông báo có thể nói về cùng một ô, nên số sự kiện không thay cho số ô.
3. Không. Hai tập có thể cùng số phần tử nhưng chứa các khóa khác nhau. Chỉ khi đã kiểm chứng quan hệ U ⊆ B và cùng lực lượng hữu hạn mới suy ra hai tập bằng nhau.
4. Mẫu số hoặc phạm vi phiên bản có thể đổi. Phải đọc lại snapshot, tập thẻ và định nghĩa O trước khi giải thích chênh lệch; tử số không đổi không bảo đảm tỷ lệ không đổi.
5. Mỗi nhóm có thể có số ô mở khác nhau, còn làm tròn làm mất độ chính xác. Cộng tử số và mẫu số nguyên rồi chia một lần giữ đúng đóng góp của từng nhóm.
6. Không. Bảng theo khóa ô chỉ thể hiện mỗi ô một lần; nó không cho biết nguồn có bao nhiêu dòng cùng ô. Phải giữ phần đối chiếu liên kết hoặc sự kiện riêng để biết loại ngoại lệ.
7. 0,00% là phép chia có mẫu số dương và tử số bằng 0; “Không áp dụng” ở đây là O = 0 đã biết chắc; “Thiếu đầu vào” là chưa xác định đủ số đếm. Gộp ba nhãn sẽ làm người đọc hiểu sai mức độ xác định của báo cáo.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ thẻ và ô là dữ liệu lớp học; không gắn địa điểm, đặc tính vật lý, nhân sự hoặc hướng dẫn chăm sóc.
- [ ] Khai báo đúng một snapshot, phiên bản nguồn và tập thẻ cho mỗi bảng tổng hợp.
- [ ] Đối chiếu số ô đã khai báo trong G với đầu vào; nếu thiếu thì dùng nhãn “Thiếu đầu vào”, không tự điền.
- [ ] Giữ riêng G/O/B/U và dùng khóa snapshot–thẻ–ô cho mỗi phần tử duy nhất.
- [ ] Kiểm tra U ⊆ B ⊆ O ⊆ G; ghi mã và loại ngoại lệ khi đầu vào không thỏa, không sửa nguồn để ép khớp.
- [ ] Tách sự kiện lặp khỏi nhiều liên kết ACTIVE; khử đếm trùng không được xóa danh sách ngoại lệ.
- [ ] Đặt tên đúng cho B/O và U/O, không dùng O trừ B làm mẫu số “đã mở”.
- [ ] Cộng số đếm nguyên trước khi chia; giữ số đếm cạnh tỷ lệ và chỉ làm tròn ở bước hiển thị.
- [ ] Thử riêng trường hợp O dương/tử số bằng 0, O = 0 và thiếu đầu vào để kiểm tra ba nhãn khác nhau.
- [ ] Lưu bản đính chính cùng lý do và tác động lên O/B/U; không cộng dồn các nhánh độc lập hoặc ghi đè bản trước.
- [ ] Kiểm tra người xem và người đối chiếu chỉ đọc phạm vi giả lập cần thiết, không đưa dữ liệu cá nhân hoặc thanh toán thật vào bảng.
- [ ] Giữ kết luận ở mức phép mô tả bảng; không thêm ngưỡng hiệu năng, xếp hạng, chỉ số lâm sàng hoặc khuyến nghị nguồn lực thực tế.

## 9. Kết luận

Trong bài này, “công suất” chỉ được cụ thể hóa thành số ô đã mở của một bộ lưới giả lập. Để kiểm chứng báo cáo, luôn giữ riêng số ô của lưới, số ô mở, số ô có lịch và số ô có cờ sử dụng; đếm theo khóa ô duy nhất; tổng hợp từ số đếm; nêu rõ phiên bản và ngoại lệ. Kết quả là một phép mô tả dữ liệu lớp học có thể tính lại, không phải khuyến nghị về cơ sở y tế, nguồn lực hay hoạt động chăm sóc.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ cách mô tả, tính và tái hiện báo cáo dữ liệu. Quy ước U ⊆ B ⊆ O, hai nhóm P/T và mọi số liệu trong bài do bộ bài tập định nghĩa, không được quy cho các nguồn này hoặc coi là chuẩn vận hành y tế.

1. [W3C — The RDF Data Cube Vocabulary](https://www.w3.org/TR/vocab-data-cube/): tra mục 5.2 về chiều, thuộc tính và đại lượng; mục 11.1, IC-11/IC-12 về đủ chiều và không trùng tổ hợp chiều. Bài học vận dụng ý tưởng tách khóa và số đo khi trình bày bảng ô, không yêu cầu triển khai RDF.
2. [NIST — DATAPLOT Reference Manual: Weighted Mean](https://www.itl.nist.gov/div898/software/dataplot/refman2/ch2/weigmean.pdf): tra công thức trung bình có trọng số. Khi các tỷ lệ thẻ cùng đơn vị, lấy O làm trọng số cho tỷ lệ chưa làm tròn sẽ cho kết quả bằng tổng tử số chia tổng mẫu số; đây là phép đối chiếu toán học, không phải quy đổi tài nguyên thật.
3. [W3C — Data on the Web Best Practices](https://www.w3.org/TR/dwbp/): tra Best Practices 5–8 về nguồn gốc, thông tin chất lượng, chỉ báo phiên bản và lịch sử thay đổi. Dùng để đối chiếu phần metadata và giải thích bản đính chính báo cáo; bài này không hướng dẫn công khai hoặc kết nối dữ liệu thật.
