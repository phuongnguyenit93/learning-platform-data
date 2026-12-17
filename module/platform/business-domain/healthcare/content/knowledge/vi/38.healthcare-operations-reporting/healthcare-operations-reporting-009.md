# Công nợ người bệnh, bảo hiểm và bảo lãnh theo tuổi nợ

> **Trọng tâm bài học:** Đặc tả một bảng phân bố thẻ học tập theo nhóm gán sẵn và khoảng tick tương đối, sao cho mỗi ô có thể truy về các dòng đóng góp. **Nguyên tắc cốt lõi:** Chốt đơn vị, phiên bản và quy tắc nhận dòng trước khi tổng hợp; tổng đúng về số học vẫn chưa đủ nếu đếm sai thẻ, che dữ liệu thiếu hoặc trộn phạm vi lọc.

## Mục tiêu học tập

- Chốt đơn vị của một dòng đầu vào và một ô báo cáo, tránh đếm nhầm đối tượng.
- Tính chênh lệch tick và xếp vào đúng một khoảng do đề bài quy định.
- Tổng hợp số thẻ, điểm và các dòng bị loại mà vẫn giữ được đường giải thích.
- Phân biệt thay đổi dữ liệu bài tập với thay đổi cách trình bày báo cáo.
- Viết tiêu chí nghiệm thu cho dòng lặp, dữ liệu thiếu, giá trị tại biên và phạm vi lọc.
- Kiểm chứng hai chiều rằng các tổng hàng, tổng cột và chi tiết dùng cùng phiên bản bài tập.

## 1. Phạm vi của bài học

Bài thuộc chương **Báo cáo vận hành** của module phân tích nghiệp vụ y tế. Mục tiêu là mô tả một báo cáo học tập có thể tính lại, giải thích được từng ô và đối chiếu được với đầu vào, thay vì ôn lại toàn bộ kiến thức BA cơ bản.

> **Quy ước bắt buộc:** Trong bài này, các cụm “công nợ”, “người bệnh”, “bảo hiểm”, “bảo lãnh” và “tuổi nợ” chỉ là nhãn ngữ cảnh của một bài tập. Ba nhóm được giảng viên gán sẵn cho các thẻ học tập tĩnh. Giá trị tổng hợp là **điểm bài tập không quy đổi**, không phải tiền, khoản phải trả, nghĩa vụ hay trách nhiệm của bất cứ ai. “Tuổi” được biểu diễn bằng chênh lệch tick tương đối trong tập dữ liệu giả lập, không phải ngày hoặc thời hạn thực tế.

Báo cáo không xác lập khoản nợ, không phân chia viện phí, không xác định quyền lợi bảo hiểm hay hiệu lực bảo lãnh. Không đưa tên, dữ liệu hoặc mã của người, cơ sở hay bên chi trả có thật vào bài tập. Không kết nối hệ thống tài chính, xử lý giao dịch, ghi sổ, thu hồi khoản phải thu hoặc sử dụng kết quả để ra quyết định tài chính, pháp lý hay lâm sàng.

## 2. Chốt ý nghĩa của ba nhãn nhóm

Bảng sau là **từ điển nhãn của lớp học**, không phải danh sách bên chịu trách nhiệm trong đời thực.

| Mã nhóm | Nhãn hiển thị theo đề bài | Ý nghĩa được phép sử dụng |
|---|---|---|
| `G_NB` | người bệnh | Một tập thẻ do giảng viên chỉ định sẵn |
| `G_BH` | bảo hiểm | Một tập thẻ khác do giảng viên chỉ định sẵn |
| `G_BL` | bảo lãnh | Tập thẻ thứ ba do giảng viên chỉ định sẵn |

Mỗi thẻ trong một phiên bản dữ liệu chỉ có một mã nhóm. Người học không tự chọn nhóm theo tình trạng, thông tin hay suy đoán về người bệnh. Không có phép tính nào trong bài suy ra ai phải thanh toán, phần nào được bảo hiểm chấp nhận hoặc bên nào bảo lãnh.

Ví dụ, một thẻ mang `G_BH` và 11 điểm chỉ có nghĩa “thẻ học tập này thuộc tập `G_BH` và có trọng số 11 điểm”. Không được diễn giải thành một khoản tiền hoặc một nghĩa vụ của tổ chức bảo hiểm.

### 2.1. Tách đối tượng y tế khỏi đơn vị đếm của báo cáo

Trong phân tích vận hành, cần phân biệt các khái niệm sau để mô tả yêu cầu rõ ràng:

| Khái niệm | Câu hỏi dùng để phân biệt trong mô hình nghiệp vụ |
|---|---|
| Hồ sơ người bệnh | Bộ thông tin nào đang đại diện cho một người trong mô hình? |
| Lịch hẹn | Sắp xếp dự kiến nào đang được ghi nhận? |
| Lượt khám | Lần tiếp nhận hoặc lần tham gia quy trình nào đang được theo dõi? |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ nào đang được quản lý? |
| Kết quả | Thông tin đầu ra và phiên bản đầu ra nào đang được tham chiếu? |

Đơn vị của bài này là **thẻ học tập**, không phải một trong năm đối tượng trên. Các thẻ không chứa mã liên kết tới những đối tượng đó. Một dòng lặp trong tệp bài tập không phải bằng chứng có người bệnh trùng hồ sơ, lịch hẹn trùng hay kết quả bị ghi lặp.

Nếu thảo luận các tình huống đặt trùng lịch, gộp hồ sơ trùng, hủy dịch vụ sau khi đã thu tiền hoặc điều chỉnh kết quả có lưu vết, phải giữ chúng là các bối cảnh giả lập riêng. Không lấy nhãn của tình huống để tự tăng, giảm hoặc chuyển điểm của thẻ. Trong phạm vi bài này không thực hiện các quy trình đó, không lập giao dịch hoàn tiền và không cung cấp hướng dẫn chẩn đoán hay điều trị.

## 3. Hợp đồng dữ liệu của một phiên bản bài tập

Đề bài cần chốt rõ các trường sau trước khi tính toán.

| Trường | Ý nghĩa trong lớp học | Ràng buộc của bộ đề này |
|---|---|---|
| `fixture_version` | Phiên bản tập thẻ tĩnh | Cố định là `LAB-RPT-009-v1` |
| `row_id` | Mã dòng nhập để truy dấu | Không dùng làm mã thẻ |
| `card_id` | Mã thẻ giả lập | Một thẻ hợp lệ chỉ đóng góp một lần |
| `group_code` | Nhóm giảng viên đã gán | Chỉ nhận ba mã trong từ điển |
| `anchor_tick` | Mốc tick giả lập của thẻ | Số nguyên trong miền của đề bài |
| `points` | Điểm bài tập không quy đổi | Số nguyên không âm, bắt buộc có |
| `view_tick` | Mốc dùng chung khi tính chênh lệch | Cố định bằng `12` trong lần tính này |
| `band_version` | Phiên bản các khoảng tick | Cố định là `BAND-DEMO-v1` |

`anchor_tick` không đại diện cho ngày phát sinh khoản phải thu, ngày tiếp nhận hay ngày thực hiện dịch vụ. `view_tick` không phải ngày báo cáo thực tế. Không chuyển tick sang lịch, ngày đến hạn hoặc kỳ kế toán.

**Hạt dữ liệu đầu vào:** một dòng khai báo thẻ trong một tập bài tập đã đóng băng. Tệp có thể cố ý chứa dòng sai hoặc dòng lặp để người học kiểm tra.

**Hạt dữ liệu đầu ra:** một cặp `(group_code, tick_band)` trong cùng phiên bản tập thẻ, mốc tính và phiên bản khoảng. Một ô gồm hai chỉ tiêu riêng: số thẻ hợp lệ và tổng điểm bài tập.

### 3.1. Quy tắc nhận hoặc loại dòng

Áp dụng theo thứ tự để một dòng không bị tính vào hai lý do khác nhau:

1. Kiểm tra trường bắt buộc và kiểu giá trị. Thiếu điểm phải ghi nhận là thiếu, không tự thay bằng 0.
2. Kiểm tra mã nhóm có trong từ điển đã chốt.
3. Tính `delta_tick = view_tick - anchor_tick`; kiểm tra `0 <= delta_tick <= 12`.
4. Kiểm tra trùng `card_id` trong cùng phiên bản tập thẻ.
5. Gán đúng một khoảng tick cho các thẻ được nhận.

Bộ đề quy định: nếu cùng `card_id` và tất cả trường nội dung giống nhau, giữ dòng có `row_id` nhỏ hơn theo thứ tự đã nêu trong đề; đánh dấu dòng còn lại là bản lặp đầu vào. Đây chỉ là khử dòng nhập lặp của tập bài tập, không phải gộp hồ sơ người bệnh.

Nếu cùng `card_id` nhưng nội dung khác nhau, đánh dấu toàn bộ các dòng của mã đó là xung đột, tạm loại khỏi bảng điểm và chờ giảng viên phát hành tập thẻ đã sửa. Không tự chọn bản có nhiều điểm hơn, tick cũ hơn hoặc một nhãn nhóm được ưu tiên.

## 4. Khoảng tick tương đối và các chỉ tiêu

Với bộ đề này:

```text
delta_tick = 12 - anchor_tick

D0: 0 <= delta_tick < 3
D1: 3 <= delta_tick < 7
D2: 7 <= delta_tick <= 12
```

Các khoảng trên chỉ là lựa chọn tùy ý của giảng viên cho bài thực hành. Chúng không mô phỏng chính sách tuổi nợ, thời hạn thanh toán hoặc mức độ ưu tiên xử lý trong thực tế. Giá trị ngoài miền không được tự dồn vào `D2`.

| `delta_tick` | Khoảng đúng | Điểm cần chú ý |
|---:|---|---|
| 0 | `D0` | Nhận đầu miền |
| 2 | `D0` | Giá trị nguyên cuối trước biên 3 |
| 3 | `D1` | Chỉ thuộc `D1`, không thuộc `D0` |
| 6 | `D1` | Giá trị nguyên cuối trước biên 7 |
| 7 | `D2` | Chỉ thuộc `D2` |
| 12 | `D2` | Nhận cuối miền |
| -1 hoặc 13 | Không hợp lệ | Nằm ngoài miền của đề |

Hai chỉ tiêu cơ bản cho nhóm `g` và khoảng `d`:

```text
so_the(g, d) = số card_id được nhận thuộc g và d

tong_diem(g, d) = tổng points của các thẻ được nhận thuộc g và d
```

Báo cáo phải ghi rõ đơn vị. `so_the = 2` và `tong_diem = 18` là hai đại lượng khác nhau, không ghi chung thành “18 trường hợp”. Một ô không có thẻ hợp lệ có thể hiển thị `0 thẻ / 0 điểm`; trường hợp thiếu dữ liệu phải hiển thị riêng, không ngầm coi là một ô rỗng bình thường.

## 5. Sản phẩm mẫu: tính và nghiệm thu một bảng điểm tĩnh

Giảng viên cung cấp duy nhất bộ thẻ `LAB-RPT-009-v1` dưới đây. Tất cả mã đều là mã bài tập; không đại diện người, dịch vụ, cơ sở hay bên chi trả. Các dòng dùng chung `view_tick = 12` và `band_version = BAND-DEMO-v1`.

| Dòng | `card_id` | Nhóm gán sẵn | `anchor_tick` | Điểm bài tập |
|---|---|---|---:|---:|
| `R01` | `C01` | `G_NB` | 12 | 7 |
| `R02` | `C02` | `G_BH` | 10 | 11 |
| `R03` | `C03` | `G_BL` | 9 | 5 |
| `R04` | `C04` | `G_NB` | 6 | 13 |
| `R05` | `C05` | `G_BH` | 5 | 17 |
| `R06` | `C06` | `G_BL` | 0 | 19 |
| `R07` | `C04` | `G_NB` | 6 | 13 |
| `R08` | `C08` | `G_X` | 8 | 3 |
| `R09` | `C09` | `G_NB` | 13 | 2 |
| `R10` | `C10` | `G_BL` | 4 | thiếu |

Trước khi xem phần diễn giải tiếp theo, hãy xác định dòng nào được nhận, mỗi thẻ thuộc khoảng nào, tổng điểm của từng nhóm và cách giải thích phần chênh giữa đầu vào với đầu ra.

### 5.1. Phân loại dòng và giữ lý do

| Dòng | `delta_tick` | Kết quả | Lý do |
|---|---:|---|---|
| `R01` | 0 | Nhận, `D0` | Đủ dữ liệu và nằm trong miền |
| `R02` | 2 | Nhận, `D0` | Đủ dữ liệu và nằm trong miền |
| `R03` | 3 | Nhận, `D1` | Nằm đúng đầu khoảng `D1` |
| `R04` | 6 | Nhận, `D1` | Bản được giữ của thẻ `C04` |
| `R05` | 7 | Nhận, `D2` | Nằm đúng đầu khoảng `D2` |
| `R06` | 12 | Nhận, `D2` | Nằm đúng cuối miền |
| `R07` | 6 | Loại bản lặp | Trùng hoàn toàn nội dung thẻ `C04` tại `R04` |
| `R08` | Không cần phân khoảng | Loại nhóm không hợp lệ | `G_X` không có trong từ điển |
| `R09` | -1 | Loại ngoài miền | `anchor_tick` lớn hơn mốc dùng chung |
| `R10` | Không tính tiếp | Loại thiếu trường | Không có `points` |

`R08` không được chuyển sang `G_BL` vì “có vẻ phù hợp”. `R09` không được sửa mốc để vừa khoảng. `R10` không được thay thiếu bằng 0. Các lựa chọn đó đều làm mất ranh giới giữa kiểm tra bài tập và tự ý sửa đầu vào.

### 5.2. Ma trận kết quả

Mỗi ô trình bày theo dạng **số thẻ / điểm bài tập**.

| Nhãn nhóm | `D0` | `D1` | `D2` | Tổng nhóm |
|---|---:|---:|---:|---:|
| người bệnh (`G_NB`) | 1 / 7 | 1 / 13 | 0 / 0 | 2 / 20 |
| bảo hiểm (`G_BH`) | 1 / 11 | 0 / 0 | 1 / 17 | 2 / 28 |
| bảo lãnh (`G_BL`) | 0 / 0 | 1 / 5 | 1 / 19 | 2 / 24 |
| **Tổng** | **2 / 18** | **2 / 18** | **2 / 36** | **6 / 72** |

Từ bảng này chỉ được kết luận về phân bố của sáu thẻ hợp lệ trong bài tập. Không được nhận xét nhóm nào “nợ nhiều”, bên nào có rủi ro hoặc cần được liên hệ. Nhãn `D2` không tạo thứ tự ưu tiên hành động đối với bất kỳ người hay tổ chức nào.

### 5.3. Đối chiếu số dòng và điểm đã biết

Đối chiếu số dòng:

```text
10 dòng đầu vào
= 6 dòng được nhận
+ 1 dòng lặp hoàn toàn
+ 1 dòng sai nhóm
+ 1 dòng ngoài miền tick
+ 1 dòng thiếu điểm
```

Đối chiếu **phần điểm đã biết**:

```text
90 điểm đã biết trong tệp
= 72 điểm ở các dòng được nhận
+ 13 điểm ở dòng lặp
+ 3 điểm ở dòng sai nhóm
+ 2 điểm ở dòng ngoài miền
```

`R10` có điểm chưa biết, vì thế 90 không phải tổng đầy đủ của toàn tệp và không được dùng để tính tỷ lệ điểm hợp lệ. Báo cáo nên ghi đồng thời “90 điểm đã biết” và “1 dòng thiếu điểm”. Đây là cách giữ nguyên ý nghĩa của dữ liệu thiếu, không phải thao tác điều chỉnh một số dư.

Hai cách kiểm tra chéo của phần được nhận:

- Theo nhóm: `20 + 28 + 24 = 72` điểm; `2 + 2 + 2 = 6` thẻ.
- Theo khoảng: `18 + 18 + 36 = 72` điểm; `2 + 2 + 2 = 6` thẻ.

### 5.4. Đường giải thích một ô

Khi người học chọn ô `G_NB / D1`, phần chi tiết của bài tập phải cho thấy:

```text
fixture_version: LAB-RPT-009-v1
band_version: BAND-DEMO-v1
view_tick: 12
group_code: G_NB
tick_band: D1
accepted_rows: R04
accepted_cards: C04
count: 1
points: 13
excluded_related_row: R07, duplicate of R04
```

Chi tiết này đủ để tính lại ô mà không cần bổ sung hồ sơ người bệnh hay dữ liệu dịch vụ. `R07` được giải thích trong phần loại, không xuất hiện lần nữa trong danh sách thẻ được nhận.

### 5.5. Bộ đặc tả bàn giao đầu-cuối

**Kịch bản:** Giảng viên công bố v1, người học tính bảng, sau đó người phản biện cần tái hiện một ô và giải thích vì sao 10 dòng không tạo thành 10 thẻ được nhận. Sản phẩm bàn giao gồm ma trận ở mục 5.2, bảng phân loại ở mục 5.1, các đối chiếu ở mục 5.3 và phần đầu báo cáo sau:

| Thuộc tính công bố | Giá trị của sản phẩm mẫu |
|---|---|
| Phiên bản tập thẻ / khoảng | `LAB-RPT-009-v1` / `BAND-DEMO-v1` |
| Mốc tính / đơn vị chênh lệch | `view_tick = 12` / tick bài tập tương đối |
| Phạm vi bản mẫu | Cả ba nhóm; người phản biện được giao xem toàn bộ thẻ của bộ đề |
| Đơn vị hai chỉ tiêu | Số thẻ hợp lệ / điểm bài tập không quy đổi |
| Phần được nhận | 6 thẻ / 72 điểm |
| Tình trạng đầu vào | 10 dòng; 1 lặp, 1 sai nhóm, 1 ngoài miền, 1 thiếu điểm |
| Phần điểm xác định được | 90 điểm đã biết; không có tổng điểm đầy đủ do `R10` thiếu điểm |
| Chi tiết tái hiện | Mã dòng, mã thẻ, nhóm, khoảng và điểm của dòng được nhận; dòng loại nằm riêng |
| Giới hạn diễn giải | Chỉ mô tả phân bố thẻ trong lớp học, không suy ra nghĩa vụ từ nhãn nhóm |

**Các điểm phân tích thiết kế:**

1. **Tách dòng nhập khỏi thẻ:** `row_id` phục vụ giải thích lỗi, còn `card_id` là đơn vị đếm sau kiểm tra. Vì vậy `R07` vẫn có mặt trong bảng phân loại nhưng không làm ô `G_NB / D1` tăng từ 1 lên 2 thẻ.
2. **Công bố đồng thời số thẻ và điểm:** hai thẻ ở `D0` và hai thẻ ở `D2` có tổng điểm khác nhau. Không dùng một chỉ tiêu thay cho chỉ tiêu còn lại hoặc đổi đơn vị khi chuyển sang màn hình chi tiết.
3. **Giữ thiếu dữ liệu là một kết quả kiểm tra:** tách 90 điểm đã biết khỏi dòng thiếu giúp người phản biện thấy giới hạn của tổng, thay vì diễn giải thiếu thành 0 để tạo cảm giác dữ liệu đầy đủ.
4. **Đóng gói lần tính với phạm vi xem:** phiên bản tập thẻ, mốc tick và phiên bản khoảng là ba thông tin để tính lại; bộ lọc và phạm vi được giao xem phải đi kèm khi trình bày. Đổi bộ lọc không tự sửa dữ kiện của thẻ.

**Bộ tiêu chí nghiệm thu Given–When–Then của sản phẩm:**

| Mã | Given — dữ kiện | When — thao tác trong bài tập | Then — đầu ra kiểm chứng được |
|---|---|---|---|
| `AC01` | Toàn bộ v1, mốc 12, bộ khoảng v1 | Nhận dòng và tổng hợp | Chỉ `R01`–`R06` được nhận; ma trận đạt 6 thẻ / 72 điểm; mỗi dòng loại có đúng lý do theo thứ tự kiểm tra |
| `AC02` | `R04` và `R07` giống nội dung, khác `row_id` | Kiểm tra trùng `C04` | Giữ `R04`; `R07` ghi lặp của `R04`; ô `G_NB / D1` chỉ có 1 thẻ / 13 điểm |
| `AC03` | Các giá trị chênh lệch 0, 2, 3, 6, 7, 12 và hai giá trị ngoài miền -1, 13 | Phân khoảng sau kiểm tra dữ liệu | Hai giá trị đầu vào `D0`, hai giá trị tiếp vào `D1`, hai giá trị tiếp vào `D2`; -1 và 13 bị loại, không bị ép vào khoảng |
| `AC04` | `R10` thiếu điểm nhưng các trường khác có giá trị | Kiểm tra trường bắt buộc | Ghi thiếu điểm và dừng nhận dòng đó; không coi đây là thẻ 0 điểm hay gọi 90 là tổng đầy đủ |
| `AC05` | Người học được giao xem `G_NB` và `G_BH` | Chọn hai nhóm này | Tổng trong lựa chọn là 4 thẻ / 48 điểm; không công bố chi tiết `G_BL` hoặc tổng toàn bộ nếu chưa được giao quyền xem |
| `AC06` | Người phản biện được giao toàn bộ v1 | Chọn ô `G_NB / D1` | Hiện đủ thông tin mục 5.4; cộng chi tiết được 1 thẻ / 13 điểm; dòng `R07` chỉ nằm trong phần loại |

**Nhánh ngoại lệ và cách kết thúc:** Nếu người phản biện phát hiện thêm một dòng `C04` có điểm khác 13, không giữ kết quả cũ cho mã thẻ đó và không tự chọn bản thắng. Đưa toàn bộ các dòng của `C04` vào nhóm xung đột theo quy tắc mục 3.1, nêu rõ kết quả tính trên phần được nhận còn lại và chờ giảng viên phát hành phiên bản sửa. Nếu chỉ đổi mốc xem sang 13 theo chỉ định của giảng viên, tạo lần tính mới như mục 6.2; không sửa ma trận v1 ở mốc 12.

## 6. Luồng tạo và xem báo cáo trong môi trường học tập

```mermaid
flowchart TD
    A[Giảng viên công bố tập thẻ tĩnh và bộ khoảng] --> B[Kiểm tra trường bắt buộc và mã nhóm]
    B --> C[Kiểm tra miền tick và thẻ lặp]
    C --> D[Danh sách thẻ được nhận]
    C --> E[Danh sách dòng bị loại và lý do]
    D --> F[Phân khoảng tick tương đối]
    F --> G[Tổng hợp số thẻ và điểm]
    G --> H[Đối chiếu hàng cột và đầu vào]
    E --> H
    H --> I[Xem bảng cùng phiên bản và cảnh báo dữ liệu]
```

Đầu ra của mỗi lần tính gắn với ba thông tin: phiên bản tập thẻ, mốc tick dùng chung và phiên bản các khoảng. Không trộn một ô tính từ bộ khoảng cũ với tổng hàng tính từ bộ khoảng mới.

### 6.1. Bộ lọc chỉ thay đổi tập được xem

Ví dụ, nếu bộ lọc chọn `G_NB` và `G_BH`, phần được xem gồm 4 thẻ, 48 điểm; `G_BL` có 2 thẻ, 24 điểm bị ẩn bởi lựa chọn. Phải ghi “tổng trong lựa chọn: 48 điểm”, không gọi 48 là tổng của toàn bộ thẻ hợp lệ.

Nếu giao diện vẫn hiển thị tổng 72 để đối chiếu, nhãn phải ghi rõ đó là tổng toàn bộ ba nhóm. Không dùng tổng trước lọc làm mẫu số mà không cho người học biết phạm vi.

### 6.2. Thay đổi tham số tạo một lần tính mới

Nếu giảng viên cho phép dùng `view_tick = 13`, đó là lần tính khác, không ghi đè kết quả ở mốc 12. Cần kiểm tra lại toàn bộ dòng theo miền của bộ đề, kể cả các dòng từng hợp lệ. Không giả định số thẻ được nhận hoặc tổng điểm vẫn giữ nguyên.

Tương tự, thay đổi nhãn hiển thị nhưng giữ nguyên mã nhóm có thể chỉ là thay đổi trình bày. Thay đổi thẻ thuộc nhóm nào, số điểm hoặc biên khoảng là thay đổi nội dung bài tập và cần phiên bản mới do giảng viên công bố.

## 7. Quyền xem, sửa và lưu vết trong lớp học

Bài không mô tả cơ chế cấp quyền cho một hệ thống y tế thực. Với môi trường học tập, đặc tả quyền có thể được chốt như sau:

| Vai trò trong bài tập | Được làm | Không được tự làm |
|---|---|---|
| Giảng viên | Công bố tập thẻ, nhóm và khoảng; phát hành phiên bản sửa | Âm thầm sửa dữ kiện mà vẫn giữ cùng phiên bản |
| Người học | Xem bộ đề được giao; tính và giải thích kết quả; báo dòng lỗi | Đổi nhóm, mốc hoặc điểm để làm bảng cân khớp |
| Người phản biện bài | Xem kết quả và các mã thẻ trong phạm vi được giao | Đưa dữ liệu thật vào ví dụ hoặc suy ra nghĩa vụ từ nhãn |

Nếu chỉ được giao xem hai nhóm, người học không được suy ra rằng một tổng toàn bộ đương nhiên được phép công bố. Giảng viên cần quyết định rõ phạm vi được xem của cả chi tiết và tổng hợp trong bài tập. Không thêm thông tin nhận dạng thật để giải thích một ô.

Vết thay đổi tối thiểu của một lần sửa bộ đề gồm: phiên bản cũ, phiên bản mới, mã dòng bị ảnh hưởng, trường đã đổi và lý do học thuật. Bản kết quả cũ vẫn ghi đúng phiên bản nó đã sử dụng. Việc này phục vụ tái hiện bài làm, không phải thiết lập chứng từ hay quy trình phê duyệt tài chính.

## Lỗi thường gặp và cách sửa

| Lỗi | Biểu hiện trong bộ đề | Nguyên nhân hoặc hệ quả | Cách sửa yêu cầu |
|---|---|---|---|
| Không nói rõ đơn vị | 72 bị đọc thành tiền hoặc số người | Số học có thể đúng nhưng người đọc hiểu sai đại lượng | Sai: “72 trường hợp” → Đúng: “6 thẻ / 72 điểm bài tập không quy đổi” |
| Dùng `row_id` để đếm thẻ | `R04` và `R07` cùng được cộng | Nhầm dòng nhập với thẻ làm tăng số thẻ và tăng 13 điểm | Chốt hạt dữ liệu theo `card_id` sau kiểm tra; giữ `R04`, giải thích riêng `R07` |
| Chồng biên khoảng | `delta_tick = 3` vào hai khoảng | Dùng cả hai đầu đóng làm một thẻ xuất hiện ở hai ô | Ghi `D0: 0 <= delta_tick < 3`, `D1: 3 <= delta_tick < 7`; thử riêng 2, 3, 6, 7 |
| Tự dồn ngoài miền | `delta_tick = -1` vẫn vào `D0` | Phân khoảng trước khi kiểm tra miền che lỗi đầu vào | Tách dòng ngoài miền; thử cả -1 và 13, không nắn dữ liệu để vừa khoảng |
| Tự sửa nhóm | `G_X` được gán vào một nhóm có sẵn | Người học thay dữ kiện mà không có phiên bản mới, khiến không tái hiện được | Giữ lý do loại và chờ tập thẻ sửa từ giảng viên; chỉ tính `R08` vào `G_BL` khi có v2 nêu rõ thay đổi |
| Che dữ liệu thiếu | Điểm thiếu bị xem là 0 | Làm mất dấu rằng tổng của toàn tệp chưa xác định | Ghi riêng 1 dòng thiếu; dùng “90 điểm đã biết”, không công bố tổng đầy đủ |
| Tổng và chi tiết khác phạm vi | Bảng lọc hai nhóm nhưng tổng không có nhãn | Người đọc không biết 48 và 72 đang nói tới hai tập thẻ khác nhau | Công bố phạm vi lọc và phạm vi tổng; chỉ hiện tổng toàn bộ nếu người xem được giao quyền tương ứng |
| Trộn các phiên bản | Tổng hàng không tái hiện được từ ô | Ô dùng dữ kiện cũ nhưng tổng dùng dữ kiện mới | Hiển thị đủ phiên bản tập thẻ, mốc tính và phiên bản khoảng; không ghép ô v1 với tổng v2 |
| Diễn giải nhãn thành nghĩa vụ | Dùng bảng để nhận xét bên phải thanh toán | Gán ý nghĩa thực tế mà tập thẻ không chứa và không cho phép suy ra | Loại cách diễn giải đó khỏi phạm vi; chỉ mô tả số thẻ và điểm của nhóm gán sẵn |

## Bài thực hành

Dùng quy tắc ở mục 3–4: mốc xem 12; `D0 = [0,3)`, `D1 = [3,7)`, `D2 = [7,12]`; điểm luôn là điểm bài tập không quy đổi. Mỗi bài dưới đây là một lượt độc lập, không lấy kết quả sửa của bài trước làm đầu vào bài sau.

1. **Đọc một ô:** Cho ba dòng thuộc `G_BL`: `R03/C03` có `anchor_tick = 9`, 5 điểm; `R06/C06` có mốc 0, 19 điểm; `R10/C10` có mốc 4, thiếu điểm. Viết đặc tả của ô `G_BL / D2`: các dòng đóng góp, số thẻ và điểm. Nêu vì sao `R03` và `R10` không tham gia ô này.
2. **Phạm vi lọc:** Bản v1 có tổng toàn bộ 6 thẻ / 72 điểm. Hai thẻ của `G_NB` là `C01` (mốc 12, 7 điểm) và `C04` (mốc 6, 13 điểm). Khi chỉ xem `G_NB`, viết tổng trong lựa chọn và chú thích phân biệt với tổng toàn bộ. Tổng toàn bộ thẻ hợp lệ có đổi không? Giả sử người xem đã được giao quyền xem cả hai tổng.
3. **Sửa có phiên bản:** Giảng viên phát hành `LAB-RPT-009-v2`, chỉ sửa `R08/C08` từ `G_X` thành `G_BL`; mốc 8, 3 điểm giữ nguyên. Các dòng khác của v1 không đổi. Biết v1 có 6 thẻ / 72 điểm; ô `G_BL / D1` là 1 thẻ / 5 điểm, tổng `G_BL` là 2 thẻ / 24 điểm và tổng `D1` là 2 thẻ / 18 điểm. Tính lại số thẻ và điểm được nhận, ô thay đổi, tổng hàng và tổng cột liên quan; nêu các nhóm dòng bị loại còn lại. Không trộn v1 với v2.
4. **Kiểm tra chú thích chất lượng:** Một bản nộp ghi “90 điểm là tổng toàn bộ dữ liệu, trong đó 72 điểm hợp lệ”. Dữ kiện xác nhận gồm 9 dòng có điểm, tổng 90; 1 dòng thiếu điểm; trong phần điểm đã biết có 13 điểm dòng lặp, 3 điểm sai nhóm và 2 điểm ngoài miền. Chỉ ra phần nào chưa đủ căn cứ, viết lại chú thích và giải thích vì sao không suy ra tỷ lệ điểm hợp lệ trên toàn tệp.
5. **Xung đột và thiết kế kiểm thử:** Trong một biến thể độc lập của v1, thêm `R11/C04`, nhóm `G_NB`, mốc 6, **14 điểm**. Hai dòng cũ `R04/C04` và `R07/C04` vẫn đều có 13 điểm; năm thẻ hợp lệ khác cộng được 59 điểm. Viết cách xử lý cả ba dòng `C04`, tổng phần còn được nhận và một tiêu chí Given–When–Then kiểm tra việc không tự chọn bản cao điểm hơn. Không dùng v2 của bài 3.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Ô `G_BL / D2` chỉ có `R06/C06`, tương ứng 1 thẻ và 19 điểm vì `12 - 0 = 12` thuộc `D2`. `R03` có chênh lệch 3 nên thuộc `D1`; `R10` thiếu điểm nên bị loại trước khi phân khoảng, dù mốc 4 sẽ cho chênh lệch 8 nếu chỉ xét tick.
2. Lựa chọn `G_NB` có 2 thẻ, `7 + 13 = 20` điểm. Chú thích: “Tổng trong lựa chọn G_NB: 2 thẻ / 20 điểm; tổng toàn bộ v1: 6 thẻ / 72 điểm”. Tổng toàn bộ không đổi vì lọc chỉ thay phần được xem, không sửa dữ kiện hay quy tắc nhận dòng.
3. `R08` của v2 có `delta_tick = 4`, thuộc `G_BL / D1`. Ô này thành 2 thẻ / 8 điểm; tổng `G_BL` thành 3 thẻ / 27 điểm; tổng `D1` thành 3 thẻ / 21 điểm. Toàn bộ phần được nhận thành 7 thẻ / 75 điểm. `R09` ngoài miền, `R10` thiếu điểm và `R07` lặp vẫn được giải thích riêng; không còn dòng sai nhóm. Chỉ thêm 1 thẻ / 3 điểm vào ô, hàng và cột liên quan vì chỉ một dòng đổi tình trạng nhận.
4. Chỉ có thể gọi 90 là tổng **điểm đã biết**; còn 1 dòng thiếu điểm. Chú thích đúng: “90 điểm đã biết trên 9 dòng; 72 điểm ở các dòng được nhận, 18 điểm ở các dòng bị loại có điểm xác định; 1 dòng còn thiếu điểm”. Chưa có mẫu số tổng điểm đầy đủ, nên không được gọi `72/90` là tỷ lệ điểm hợp lệ của toàn tệp.
5. Đưa `R04`, `R07`, `R11` vào nhóm xung đột của `C04` và chờ giảng viên phát hành dữ liệu sửa; phần còn được nhận là 5 thẻ / 59 điểm. Quy tắc giữ dòng lặp chỉ áp dụng khi nội dung giống hoàn toàn, trong khi 14 khác 13. Tiêu chí: **Given** ba dòng `C04` trên, **When** kiểm tra trùng mã, **Then** cả ba được giải thích là xung đột, không dòng nào đóng góp vào ma trận và không tự chọn `R11` chỉ vì điểm cao hơn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “một ô bằng 2 / 18” phải kèm cả tên và đơn vị của hai chỉ tiêu?
2. Điều gì khác nhau giữa khử dòng thẻ lặp và gộp hồ sơ người bệnh?
3. Một thẻ hợp lệ có 0 điểm khác gì một dòng thiếu điểm?
4. Vì sao không thể suy ra bên nào chịu một nghĩa vụ từ nhãn `G_BH` hoặc khoảng `D2`?
5. Nếu giảng viên đổi `view_tick` từ 12 sang 13, vì sao phải kiểm tra lại cả các dòng trước đó bị loại và được nhận?
6. Tại sao quyền xem chi tiết của hai nhóm không tự cho phép xem tổng của cả ba nhóm?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Hai đại lượng không thể thay thế nhau: 2 là số thẻ, 18 là điểm bài tập không quy đổi. Không ghi đơn vị sẽ khiến số điểm bị đọc nhầm thành số thẻ hoặc một đại lượng không có trong bài.
2. Bài tập chỉ khử dòng nhập lặp theo `card_id` và nội dung tĩnh. Thẻ không liên kết tới người bệnh; do đó thao tác đó không xác minh cùng người hay hợp nhất hồ sơ, cũng không cho phép suy ra hồ sơ thật bị trùng.
3. Điểm 0 là giá trị đã biết, hợp lệ nếu các kiểm tra khác đều đạt: thẻ đó đóng góp 1 vào số thẻ và 0 vào tổng điểm. Điểm thiếu chưa xác định nên dòng không được nhận và phải được đếm trong cảnh báo chất lượng.
4. Nhóm do giảng viên gán, khoảng chỉ mô tả chênh lệch tick của đề. Không trường nào mang thông tin xác lập nghĩa vụ, quyền lợi, thời hạn hay mức độ ưu tiên; kết luận như vậy sẽ vượt quá dữ kiện.
5. Với mốc 13, dòng có `anchor_tick = 0` sẽ có chênh lệch 13 và ra ngoài miền; dòng có `anchor_tick = 13` sẽ có chênh lệch 0 và có thể được nhận nếu đạt các kiểm tra khác. Vì thế không giữ nguyên tập thẻ hợp lệ và phải ghi riêng lần tính mới.
6. Tổng có thể cho biết thông tin về nhóm chưa được giao xem khi kết hợp với phần đã biết. Giảng viên phải xác định phạm vi xem tổng và chi tiết riêng, không mặc định tổng luôn được công bố.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận đầu bài ghi rõ thẻ tĩnh, nhóm gán sẵn, điểm không quy đổi và tick không gắn lịch thực tế.
- [ ] Ghi đầy đủ phiên bản tập thẻ, mốc xem và phiên bản khoảng trên cả bảng lẫn chi tiết.
- [ ] Tách `row_id` truy dấu khỏi `card_id` dùng đếm sau kiểm tra.
- [ ] Thử đủ các biên 0, 2, 3, 6, 7, 12; xác nhận -1 và 13 bị loại chứ không bị ép khoảng.
- [ ] Xác nhận `R07` không tăng số thẻ hay điểm; thử riêng một mã thẻ có nội dung xung đột.
- [ ] Giữ dòng thiếu điểm riêng và phân biệt nó với thẻ có điểm bằng 0.
- [ ] Tính lại ma trận v1 đạt 6 thẻ / 72 điểm theo cả hàng và cột.
- [ ] Đối chiếu được 10 dòng đầu vào và 90 điểm đã biết; chú thích rõ 1 dòng thiếu điểm.
- [ ] Chọn một ô và cộng được các dòng chi tiết về đúng số thẻ, điểm của ô trong cùng lần tính.
- [ ] Ghi rõ tổng trong lựa chọn khác tổng toàn bộ; chỉ hiển thị mỗi tổng trong phạm vi được giao xem.
- [ ] Khi đổi mốc hay sửa bộ thẻ, tạo lần tính hoặc phiên bản tương ứng, giữ nguyên khả năng tái hiện bản cũ.
- [ ] Kiểm tra không có dữ liệu người thật, kết nối tài chính, suy diễn nghĩa vụ hoặc hướng dẫn pháp lý, tài chính, lâm sàng.

## Chốt đặc tả trước khi bàn giao bài làm

Một đặc tả rõ ràng cần trả lời được: đang đếm gì, dùng phiên bản nào, điểm có nghĩa gì, tick được tính từ đâu, biên khoảng ở đâu, dòng nào bị loại và mỗi tổng đối chiếu với phạm vi nào.

Với v1 của bài này, kết quả nền để tái hiện là **6 thẻ hợp lệ, 72 điểm bài tập**, kèm 1 dòng lặp và 3 dòng không hợp lệ. Các nhãn ngữ cảnh không làm thay đổi bản chất của phép tổng hợp: đây là bài kiểm tra dữ liệu tĩnh trong lớp học, không phải một báo cáo công nợ thực tế hoặc căn cứ xác định phần viện phí bất kỳ bên nào phải chịu.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng cho khía cạnh mô hình bảng và báo cáo phân nhóm của bài học. Chúng không quy định ba nhãn nhóm, các khoảng tick, chính sách tuổi nợ hay trách nhiệm của bất kỳ bên nào; các dữ kiện đó không được suy diễn từ tài liệu kỹ thuật.

1. [W3C — Model for Tabular Data and Metadata on the Web](https://www.w3.org/TR/tabular-data-model/): tra cứu mô hình hàng, cột, ô và việc kiểm tra bảng ở mục 4 và 6.6, làm cơ sở phân biệt dòng nhập với đơn vị được mô tả.
2. [W3C — Metadata Vocabulary for Tabular Data](https://www.w3.org/TR/tabular-metadata/): tra cứu schema, cột và kiểu dữ liệu ở mục 5.5, 5.6 và 5.11 để mô tả trường bắt buộc và cách diễn giải dữ liệu đầu vào; quy tắc nhận hoặc loại cụ thể vẫn là quy ước của bộ đề.
3. [W3C — The RDF Data Cube Vocabulary](https://www.w3.org/TR/vocab-data-cube/): tra cứu chiều phân loại, chỉ tiêu, thuộc tính đơn vị và lát cắt ở mục 5.2–5.3 để phân biệt nhóm, khoảng, số thẻ, điểm và phạm vi chọn xem; bài không yêu cầu triển khai RDF hay kết nối hệ thống thực tế.
